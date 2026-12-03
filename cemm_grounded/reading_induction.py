"""Bounded acquisition of associations from already constructed reading situations.

Raw, approved documents live in the existing journal. This module derives a
revisable observation frontier, not another truth store or language decoder.
It never admits a rule, registers a form, writes a state, or executes an action.
"""
from collections import defaultdict
from hashlib import sha256
from copy import deepcopy
from .model import Atom, Form, Ref, encode, decode, atom
from .grounding import digest
from .relational import kind_evidence
from .transitions import state_rows, state_value, result_assignments
from .acquisition import contrast_alternatives, surface_relation
from .operation_frontier import candidate_category
from .world import Gap


def _category(world, ref):
    if not isinstance(ref,Ref) or ref.sort!='entity':return None
    ent=world.entities.get(ref)
    if ent is None:return None
    if kind_evidence(world,ref,'entity',world.step)[0] is True:
        kind=Ref(ent.kind,'kind')
        if kind_evidence(world,ref,kind.name,world.step)[0] is True:return kind
    return candidate_category(world,ref)


def _mention_kind(world,ref):
    if not isinstance(ref,Ref) or ref.sort!='entity' or ref not in world.entities:return None
    ent=world.entities[ref]
    if not ref.name.startswith(world.source+':mention:') or ent.introduction not in world.traces:return None
    return Ref(ent.kind,'kind')


def _local_roots(unit):
    """Full-source native roots; speculative nonlexical guesses are not evidence."""
    if unit.get('graph_exhausted'):return ()
    if any(c.get('intention') in {'request','question'} for c in unit.get('alternatives',()) if c['provider'] in {'native_reader','native_open','native_graph'}):return ()
    choices=[c for c in unit.get('alternatives',()) if c['provider']=='native_graph' and not c.get('occurrence')]
    if any(c.get('lexical') and c.get('scope_open') for c in choices):return ()
    roots={decode(c['content']) for c in choices if not c.get('scope_open') and (c.get('lexical') or not c.get('deferred'))}
    return tuple(sorted(roots,key=repr))


def _past(node):
    return node.args[0] if isinstance(node,Form) and node.op=='past' else node


def _rows(world,unit):
    """Project a unique reported state or explicit native result assignment."""
    roots=_local_roots(unit)
    if len(roots)!=1:return {},None
    root=roots[0];body=_past(root);rows=state_rows(body)
    if rows is None and isinstance(body,Atom):
        rows=result_assignments(world.seed['frames'].get(body.predicate,{}),dict(body.roles))
        # The reader may construct a state-valued complement while the graph
        # retains the generic become sense. Join only the same local subject
        # and typed result; never join across distinct source witnesses.
        if rows is None and body.predicate=='become':
            rs=dict(body.roles);ref=rs.get('subject');category=_category(world,ref)
            spec=world.seed['frames'].get('acquire_state',{})
            matches=set()
            for alt in unit['alternatives']:
                if alt['provider']!='native_reader' or alt.get('occurrence'):continue
                n=_past(decode(alt['content']))
                if not isinstance(n,Atom) or n.predicate!='acquire_state':continue
                roles=dict(n.roles)
                if category is None or roles.get('subject')!=category:continue
                result=result_assignments(spec,roles)
                if result and all(r==category for r,_,_ in result):matches.add(tuple((ref,d,v) for _,d,v in result))
            if len(matches)==1:rows=next(iter(matches))
    if rows is None:return {},root
    try:return {(r,s):state_value(world.seed,s,v) for r,s,v in rows if _mention_kind(world,r) is not None},root
    except (Gap,ValueError,TypeError,ArithmeticError):return {},root


def _relation(world,node, participants, types):
    """Read signed, fully bound native relational observations, not new rules."""
    body=_past(node);negative=isinstance(body,Form) and body.op=='not'
    if negative:body=body.args[0]
    if not isinstance(body,Atom):return None
    inverse={v:k for k,v in participants.items()};roles=dict(body.roles)
    if len(roles)<2 or not all(v in inverse for v in roles.values()):return None
    # Use the same native consequence validator as the existing explicit
    # learner, with source categories as assumptions rather than witnesses.
    from .concepts import _relational_action_result
    generalized=atom(body.predicate,**{k:types[inverse[v]] for k,v in roles.items()})
    grounded=_relational_action_result(world,generalized,world.step) is not None
    if not grounded:
        # Retain the native role shape if it is a licensed descriptive
        # relationship with open type requirements. No positive type proof
        # or role constraint is introduced by this weaker observation.
        spec=world.seed['frames'].get(body.predicate,{})
        from .relational import contract
        native=contract(world,body)
        from .transitions import role_types
        expected=({'subject':'entity','object':'entity'} if body.predicate=='has' else
                  {'subject':'entity','object':'place'} if body.predicate=='in' else
                  role_types(spec) if spec.get('stative') else native.get('roles',{}) if native else {})
        if set(expected)!=set(roles) or any(kind_evidence(world,dict(generalized.roles)[k],t,world.step)[0] is False for k,t in expected.items()):return None
    return body.predicate,tuple(sorted((k,inverse[v]) for k,v in roles.items())),not negative,grounded


def samples_from_reading(report,document):
    """Use native roots and exact source-owned identities; no reparsing here.

    State windows keep open type requirements and intervening operations.
    Open scope, incompatible or nonunique identities are not bridged. A
    post-only relation or intervening operation is weaker evidence.
    """
    units=report['units'];world=report['consensus']['working_world'];out=[]
    source_hash=sha256(document['text'].encode()).hexdigest()
    for i,u in enumerate(units[:-1]):
        roots=_local_roots(u)
        if len(roots)!=1:continue
        raw=roots[0];node=_past(raw)
        if not isinstance(node,Atom) or node.predicate!='unresolved_action':continue
        roles=dict(node.roles);surface=roles.pop('surface',None)
        if not isinstance(surface,str) or set(roles) not in ({'subject'},{'subject','object'}) or len(set(roles.values()))!=len(roles):continue
        types={k:_mention_kind(world,v) for k,v in roles.items()}
        if not all(types.values()):continue
        grounded_types=all(_category(world,v) is not None for v in roles.values())
        before,broot=_rows(world,units[i-1]) if i else ({},None)
        pre_relation=_relation(world,broot,roles,types) if broot is not None else None
        # The first following usable observation may be separated by up to
        # two known, independently retained positive operations. They are
        # alternative explanations, not ignored causal links. Never bridge
        # an unread, ambiguous, nonasserting or unrelated participant root.
        context=[];paired=[];relation=None;aroot=None;end=i
        from .grounding import atoms
        for j in range(i+1,min(len(units),i+4)):
            after,root=_rows(world,units[j])
            if root is None:break
            paired=[{'role':role,'dimension':slot,'before':before[r,slot],'after':after[r,slot]}
                for role,ref in sorted(roles.items()) for r,slot in sorted(before.keys()&after.keys(),key=lambda key:(key[0].name,key[1])) if r==ref]
            relation=_relation(world,root,roles,types)
            if paired or relation is not None:aroot=root;end=j;break
            body=_past(root)
            if not isinstance(body,Atom) or body.predicate not in world.seed['frames'] or not set(roles.values()).intersection(v for a in atoms(body) for _,v in a.roles if isinstance(v,Ref)):break
            if not any(a.get('lexical') and not a.get('scope_open') and decode(a['content'])==root for a in units[j]['alternatives'] if a['provider']=='native_graph'):break
            context.append({'unit':j,'meaning':encode(root)})
        if not paired and relation is None:continue
        used=list(range(i-1 if paired or pre_relation is not None else i,end+1))
        evidence=[{'unit':j,'span':[units[j]['offset'],units[j]['offset']+len(units[j]['text'])],
                   'text':units[j]['text'],'meaning':encode(roots[0] if j==i else broot if j==i-1 else aroot if j==end else decode(next(c['meaning'] for c in context if c['unit']==j))),
                   'native_reader_support':[{'meaning':a['content'],'trace':a.get('trace')} for a in units[j]['alternatives'] if a['provider']=='native_reader' and not a.get('occurrence')],
                   'reference_alternatives':[{'meaning':a['content'],'bindings':a.get('bindings',[]),'deferred':a.get('deferred',[])} for a in units[j]['alternatives'] if a['provider']=='native_graph' and not a.get('scope_open') and not a.get('occurrence')]} for j in used if j>=0]
        # Repeated copies do not count as independent examples. Distinct
        # documents still may not be independent in the real world.
        signature=digest([' '.join(x['text'].casefold().split()) for x in evidence])
        out.append({'surface':surface,'roles':roles,'types':types,'paired':paired,'relation':relation,
                    'pre_relation':pre_relation,'document':document['id'],'document_hash':source_hash,
                    'signature':signature,'source':evidence,'action':encode(raw),'intervening':context,'grounded_types':grounded_types,
                    'provisional_roles':[k for k,v in roles.items() if world.entities[v].provisional]})
    return out


def _common_types(world, types):
    sets=[{k for k in world.ancestors(t.name) if kind_evidence(world,t,k,world.step)[0] is True} for t in types]
    common=set.intersection(*sets)
    # Never generalize solely to the root entity. Preserve incomparable
    # minimal ancestors as a conjunction rather than arbitrarily choosing one.
    return sorted(k for k in common if k!='entity' and not any(k!=o and k in world.ancestors(o) for o in common))


def induce(world,samples):
    """Contrast comparable native situations using the existing effect algebra."""
    by=defaultdict(list)
    for s in samples:by[(s['surface'],tuple(sorted(s['roles'])))].append(s)
    models=[]
    for (surface,roles),raw in sorted(by.items()):
        group=list({s['signature']:s for s in raw}.values())
        independent_documents=len({s['document_hash'] for s in group})>=2
        independent=any(set(a['roles'].values()).isdisjoint(b['roles'].values()) for i,a in enumerate(group) for b in group[i+1:])
        requirements={k:_common_types(world,[s['types'][k] for s in group]) for k in roles}
        observations=[]
        slots=sorted({(r['role'],r['dimension']) for s in group for r in s['paired']})
        for role,slot in slots:
            pairs=[(r['before'],r['after']) for s in group for r in s['paired'] if (r['role'],r['dimension'])==(role,slot) and not s['intervening'] and s['grounded_types']]
            choices=contrast_alternatives(pairs) if any(a!=b for a,b in pairs) else []
            # Unchanged samples are included; conflicting outcomes cannot be
            # silently dropped in order to recover a preferred explanation.
            observations.append({'role':role,'dimension':slot,'alternatives':encode(choices),
                'observations':len(pairs),'changed':sum(a!=b for a,b in pairs),'covered':len(pairs)==len(group)})
        relational=[]
        for predicate,mapping in sorted({s['relation'][:2] for s in group if s['relation'] is not None}):
            signs=[s['relation'][2] for s in group if s['relation'] is not None and s['relation'][:2]==(predicate,mapping)]
            relational.append({'predicate':predicate,'roles':dict(mapping),'positive':signs.count(True),
                'negative':signs.count(False),'covered':len(signs)==len(group),
                'direct_grounded':all(not s['intervening'] and s['grounded_types'] and s['relation'] is not None and s['relation'][3] for s in group),
                'paired_contrasts':sum(s['pre_relation'] is not None and s['relation'] is not None and s['pre_relation'][:2]==(predicate,mapping)==s['relation'][:2] and s['pre_relation'][2]!=s['relation'][2] for s in group)})
        supported=independent and all(requirements.values()) and (any(o['covered'] and o['alternatives'] for o in observations) or any(o['covered'] and o['direct_grounded'] and not o['negative'] and o['positive']>=2 for o in relational))
        model={'surface':surface,'mode':'observational_hypothesis','status':'hypothesis' if supported else 'underdetermined',
               'role_requirements':requirements,'sample_count':len(group),'confounded_samples':sum(bool(s['intervening']) for s in group),'open_type_samples':sum(not s['grounded_types'] for s in group),'independent_documents':independent_documents,'distinct_participants':independent,
               'outcomes':observations,'relational_outcomes':relational,'observations':encode(group),
               'lexically_resolved':False,'causal_proof':False,'committed':False,'authorizes_action':False,
               'question':'Does the observed relationship follow from the action itself, and does it hold with different starting conditions?',
               'scope':'document-order association; candidate identity and sense assumptions; not a causal or executable rule'}
        model['id']=digest(model);models.append(model)
    return models


def _approved_documents(engine):
    docs={}
    for scope,row in sorted(engine.support_scopes.items()):
        if not row.get('ordinary_reading'):continue
        for d in row['documents']:
            # A duplicate document in another collection is one source.
            docs[(d['id'],digest(d['text']))]=d
    return list(docs.values())


def frontier(engine):
    """Recompute only changed approved documents; never serialize hypotheses.

    Reopen reconstructs from the same journal. Unchanged document decoding
    is cached per approved knowledge revision, not per question or target.
    """
    docs=_approved_documents(engine)
    if not docs:return {'models':[],'documents':0,'units':0,'samples':0,'document_receipts':[]}
    from .external_learning import export_knowledge,_source_world,_checked_process,_row
    from .continuous_meaning import ContinuousMeaning
    # Only approved portable knowledge can influence induction. Private
    # episode facts and speculative models never train the next iteration.
    key=digest([engine.base_digest,[r for r in engine.records if r.get('external_source') and r['active']],
                [r for r in engine.definitions.values() if r.get('external_source')]])
    cache=getattr(engine,'_reading_induction_cache',None)
    if cache is None or cache['knowledge']!=key:
        portable=export_knowledge(engine);world,_,_=_source_world(engine,portable['action_definitions'])
        for i,p in enumerate(portable['evidence'],1):_checked_process(engine,world,_row(engine,p,i))
        cache={'knowledge':key,'world':world,'documents':{},'frontier':None};engine._reading_induction_cache=cache
    keys=[(d['id'],digest(d['text'])) for d in docs];signature=digest(keys)
    if cache['frontier'] is not None and cache['frontier'][0]==signature:return deepcopy(cache['frontier'][1])
    # Keep only active source revisions in the disposable cache.
    cache['documents']={k:v for k,v in cache['documents'].items() if k in keys}
    all_samples=[];receipts=[];world=cache['world']
    for d,k in zip(docs,keys):
        if k not in cache['documents']:
            reader=ContinuousMeaning(world,situated=True,incremental=True)
            reader._source_namespace='reading:induction:'+digest(k)
            report=reader.append(d['text']);samples=samples_from_reading(report,d)
            cache['documents'][k]=(samples,{'id':d['id'],'sha256':sha256(d['text'].encode()).hexdigest(),'units':len(report['units']),
                'samples':len(samples),'exhausted':any(u['graph_exhausted'] for u in report['units'])})
        samples,receipt=cache['documents'][k];all_samples.extend(samples);receipts.append(receipt)
    result={'models':induce(world,all_samples),'documents':len(docs),'units':sum(r['units'] for r in receipts),
            'samples':len(all_samples),'document_receipts':receipts}
    cache['frontier']=(signature,result)
    return deepcopy(result)


def match_model(world,surface,roles,model):
    """The same candidate role evidence serves projection and graph attention."""
    if set(roles)!=set(model['role_requirements']):return None
    form=surface_relation(world,surface,model['surface'],extended=True)
    if not form:return None
    evidence=[]
    for role,expected in model['role_requirements'].items():
        ref=roles[role]
        if not isinstance(ref,Ref):return None
        category=_category(world,ref) if ref.sort=='entity' else candidate_category(world,ref)
        if category is None:
            if model['status']=='hypothesis':return None
            category=_mention_kind(world,ref) if ref.sort=='entity' else ref if ref.sort=='kind' else None
            if category is None:return None
        assumed=ref in world.entities and world.entities[ref].provisional
        checks=[kind_evidence(world,category if assumed else ref,t,world.step) for t in expected]
        if any(state is False for state,_ in checks):return None
        if model['status']=='hypothesis' and not any(state is True for state,_ in checks):return None
        evidence.extend({'role':role,'reference':encode(ref),'expected':t,'status':state,'proof':list(proof),
                         'assumed_category':assumed} for t,(state,proof) in zip(expected,checks))
    return {'model':model['id'],'surface_relation':form,'role_evidence':evidence,
            'applicable':model['status']=='hypothesis' and all(r['status'] is True for r in evidence),'support_level':model['status'],'association_only':True,
            'support_verified':False,'committed':False,'conditional_on_interpretation':True}


def _contrast_result(seed,slot,alternatives,initial):
    """Native arithmetic over alternative effects; keep divergent results open."""
    from .quantities import calculate
    values=set()
    try:
        for a in decode(alternatives):
            if a['op']=='assign':v=a['value']
            elif initial is None:return None
            elif a['op']=='invert':
                if type(initial) is not bool:return None
                v=not initial
            else:v=calculate(a['op'],initial,a['value'])
            values.add(state_value(seed,slot,v))
    except (Gap,ValueError,TypeError,ArithmeticError):return None
    return next(iter(values)) if len(values)==1 else None


def project(report, learned):
    """Attach candidate models to existing native uses, with no proof roots.

    Even agreeing associations are not occurrence, causation, or lexical
    equivalence. Only an immediately preceding, unique state supplies an
    initial value; no later observation is used as a prediction input.
    """
    world=report['consensus']['working_world'];units=report['units']
    for dep in report['consensus'].get('operation_dependencies',()):
        roles=decode(dep['roles']);matches=[]
        if dep.get('status') in {'partial_operation_model','open_model_validation','operation_budget','open_operation_evidence'}:continue
        if not isinstance(decode(dep['meaning']),Atom):continue
        index=dep['unit'];before,broot=_rows(world,units[index-1]) if index else ({},None)
        for model in learned['models']:
            match=match_model(world,dep['surface'],roles,model)
            if match is None:continue
            candidates=[];conditional=[]
            for row in model['outcomes']:
                if model['status']!='hypothesis' or not row['covered'] or not row['alternatives']:continue
                ref=roles[row['role']];slot=row['dimension'];initial=before.get((ref,slot))
                candidates.append({'reference':encode(ref),'dimension':slot,'alternatives':row['alternatives']})
                outcome=_contrast_result(world.seed,slot,row['alternatives'],initial)
                if outcome is not None:
                    conditional.append({'reference':encode(ref),'dimension':slot,'value':encode(outcome),
                                        'initial':encode(initial),'initial_unit':index-1 if initial is not None else None,
                                        'initial_meaning':encode(broot) if initial is not None else None})
            relations=[encode(atom(r['predicate'],**{k:roles[v] for k,v in r['roles'].items()})) for r in model['relational_outcomes'] if model['status']=='hypothesis' and r['covered'] and r['direct_grounded'] and r['positive']>=2 and not r['negative']]
            matches.append({**match,'candidate_effects':candidates,'candidate_relations':relations,
                            'conditional_states':conditional,'source_observations':model['observations'],
                            'question':model['question']})
        if matches:dep['observational_hypotheses']=matches
    return learned
