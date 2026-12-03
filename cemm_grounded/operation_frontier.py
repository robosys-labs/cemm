"""Open action lifecycle on the descriptive consensus frontier.

Reuse the source decoder, native conditional models, type proofs and rehearsal.
No new lexical entry, causal assertion, complete action contract, or actual
state transition is licensed by an explicit source consequence.
"""
from .model import Atom, Form, Ref, atom, encode, decode
from .external_learning import open_action_source, retain_action_model
from .concepts import action_rule_parts, action_rules, simulate_sequence, references
from .acquisition import surface_relation
from .relational import kind_evidence
from .reasoning import WorkLimit
from .world import Gap

ERRORS=(Gap,WorkLimit,ValueError,TypeError,KeyError)


def _positive_open_actions(node):
    """Read owned action holes without crossing a nonasserting scope.

    The native graph owns participants and reference alternatives. Requiring a
    second, context-free decoder to reproduce them loses exactly those roles
    that continuous reading has learned to connect.
    """
    if isinstance(node,Atom) and node.predicate=='unresolved_action':
        yield node
    elif isinstance(node,Atom) and node.predicate=='qualified':
        roles=dict(node.roles)
        if set(roles)=={'content','occurrence'} and roles['occurrence'] is False:
            yield from _positive_open_actions(roles['content'])
    elif isinstance(node,Form) and node.op in {'and','contrast'}:
        for part in node.args:yield from _positive_open_actions(part)


def open_candidate(world,text,gaps,group):
    # Do not turn an unowned source span or a guessed contextual reference
    # into a generic action. Require the same open root in two native paths:
    # the episode reader's retained gap and an independent source decoding.
    # An explicit lexical alternative must remain the graph's responsibility.
    if any(c.lexical for c in group):return None
    try:
        retained={decode(g['detail']['meaning']) for g in gaps
                  if g['reason'].startswith('unknown_action:') and g['detail'].get('meaning')}
        if len(retained)!=1:return None
        node,refs=open_action_source(world,text)
        parts=action_rule_parts(node)
        if parts and any('conditional_participant:'+r.name not in refs for r in references(parts[1])):return None
    except ERRORS:return None
    return node if node in retained else None


def candidate_category(world, ref):
    """Source-owned provisional category, usable only as an assumption.

    Do not substitute a category for a contradictory actual classification or
    manufacture a witness for a category-less identity.
    """
    if not isinstance(ref,Ref):return None
    if ref.sort=='kind':
        return ref if kind_evidence(world,ref,'entity',world.step)[0] is True else None
    ent=world.entities.get(ref)
    if ent is None or not ent.provisional or ent.introduction not in world.traces:return None
    if not ref.name.startswith(world.source+':mention:'):return None
    category=Ref(ent.kind,'kind')
    if kind_evidence(world,category,'entity',world.step)[0] is not True:return None
    for step,node,_ in world.assertions:
        if step<=world.step and isinstance(node,Form) and node.op=='not':
            body=node.args[0]
            if isinstance(body,Atom) and body.predicate=='isa' and dict(body.roles).get('subject')==ref:return None
    return category


def project_operations(rows,consensus,*,limit,scoped=False):
    """Materialize only independently grounded, revalidated source models.

    Model sources are separate from uses. Derive hypothetical consequences for
    positive descriptive uses; preserve even a fully modeled use as open.
    Work is capped separately from graph transitions. Source-relative views
    are disposable and reevaluated when new definitions or disputes arrive.
    """
    selected=[]
    for row in rows:
        alternatives={}
        if not row.get('graph_exhausted'):
            for candidate in row.get('alternatives',()):
                if candidate.get('provider')!='native_graph' or candidate.get('occurrence') or candidate.get('scope_open'):continue
                for node in _positive_open_actions(decode(candidate['content'])):
                    roles=dict(node.roles);surface=roles.pop('surface',None)
                    if not isinstance(surface,str) or set(roles) not in ({'subject'},{'subject','object'}):continue
                    alternatives.setdefault(node,{'bindings':candidate.get('bindings',[]),
                        'source_spans':candidate.get('selected',[]),'deferred_spans':candidate.get('deferred',[])})
        for node,metadata in alternatives.items():
            selected.append(({**row,'operation_interpretation':{**metadata,
                'alternatives':len(alternatives),'unknown_alternative':True}},node))
        if 'open_operation' in row:
            node=decode(row['open_operation'])
            # Generic consequence declarations still use the existing source
            # validator. A local use takes its identity from the native graph.
            if action_rule_parts(node) or not alternatives:selected.append((row,node))
    result={'operation_dependencies':[],'operation_checks':0,'operation_budget_exhausted':False}
    if not selected and not scoped:return result
    world=consensus['closed_world'].fork();world.diagnostics=False
    deps=result['operation_dependencies'];uses=[];rules={}
    def spend():
        if result['operation_checks']>=limit:
            result['operation_budget_exhausted']=True;return False
        result['operation_checks']+=1;return True
    resolution_by_unit={}
    if scoped:
        from .operation_roles import resolve_conditional
        for row in rows:
            cs=row.get('scoped_operation',{}).get('candidates',[])
            if len(cs)<2 or any(c['scope']!='if' or c['reading']!='action' for c in cs):continue
            if not spend():break
            resolved=resolve_conditional(world,row)
            if resolved:
                resolution_by_unit[row['index']]=resolved
                selected.append((row,decode(resolved['meaning'])))
        selected.sort(key=lambda pair:pair[0]['index'])
    for row,node in selected:
        parts=action_rule_parts(node);guard=parts[0] if parts else node
        roles=dict(guard.roles);surface=roles.pop('surface')
        entry={'unit':row['index'],'surface':surface,'roles':encode(roles),'meaning':encode(node),
               'status':'open_operation','lexically_resolved':False,'source_complete':False,
               'model_units':[],'role_evidence':[]}
        if row.get('operation_interpretation'):
            entry['interpretation']=row['operation_interpretation']
            entry['conditional_on_interpretation']=True
        if row['index'] in resolution_by_unit:entry['reference_resolution']=resolution_by_unit[row['index']]
        deps.append(entry)
        if not spend():entry['status']='operation_budget';continue
        role_evidence=[(k,*kind_evidence(world,v,'entity',world.step)) for k,v in roles.items()]
        entry['role_evidence']=[{'role':k,'status':state,'proof':list(proof)} for k,state,proof in role_evidence]
        if not all(state is True for _,state,_ in role_evidence):
            assumed={k:candidate_category(world,roles[k]) for k,state,_ in role_evidence if state is None}
            if parts or not row.get('operation_interpretation') or any(state is False for _,state,_ in role_evidence) or not assumed or not all(assumed.values()):
                entry['status']='open_role_grounding';continue
            entry['hypothetical_role_evidence']=[{'role':k,'reference':encode(roles[k]),'category':encode(v),
                'introduction':world.entities[roles[k]].introduction,'status':'assumed_source_category',
                'proof':list(kind_evidence(world,v,'entity',world.step)[1])} for k,v in assumed.items()]
            entry['conditional_on_interpretation']=True
            entry['status']='open_role_grounding'
        if not parts:uses.append((entry,roles));continue
        try:
            trial=world.fork();trial.step+=1;trial.input_id=f'hypothetical:operation:{row["index"]}'
            trial.interpretation_refs.clear();trial.holes.clear()
            model=retain_action_model(trial,row['text'],node)
            if not model:raise Gap('operation_model_missing')
            rules[model['id']]=row['index'];world=trial
            entry.update(status='partial_operation_model',model_units=[row['index']],
                         mode=model['mode'],outcomes=encode(model['rows']),
                         **({'conditional_relation':encode(model['result'])} if model['mode']=='relation' else {}))
        except ERRORS as exc:entry.update(status='open_model_validation',reason=str(exc))
    if result['operation_budget_exhausted']:return result
    # Revalidate local and durable source models together. Only the existing
    # source-admission receipts may supply a durable model to this reader.
    # They are not document unit numbers and never become closed assertions.
    current={m['id']:m for m in action_rules(world) if m['id'] in rules or
             'source_only_learning' in world.traces[m['id']].interpretation}

    if not current:return result
    result['operation_world']=world
    # A known conditional with an unresolved result may change the same
    # operation's effect model. Preserve its guard rather than silently
    # dropping it. Mere scoped uses (modal, negative, temporal) are not rules.
    resolved_units={rules[t] for t in current if t in rules}
    open_guards=[]
    for row in rows:
        if row['index'] in resolved_units:continue
        for gap in row['gaps']:
            if not gap['reason'].startswith('unknown_action:') or not gap['detail'].get('meaning'):continue
            raw=decode(gap['detail']['meaning'])
            if not isinstance(raw,Form) or raw.op!='if':continue
            guard=raw.args[0]
            if isinstance(guard,Atom) and guard.predicate=='unresolved_action':
                roles=dict(guard.roles);surface=roles.pop('surface',None)
                open_guards.append((row['index'],surface,roles))
    if scoped:
        from .operation_roles import open_scope_guards
        from .model import Var
        open_guards.extend((i,s,r) for i,s,r in open_scope_guards(rows) if i not in resolved_units)
    cache={}
    for entry,roles in uses:
        # Withhold a preferred effect if a relevant consequence source has
        # not been validated. An unrelated rule does not block this use.
        unresolved=sorted({i for i,surface,expected in open_guards
            if isinstance(surface,str) and surface_relation(world,entry['surface'],surface,extended=scoped)
            and (expected is None and scoped or expected is not None and set(roles)==set(expected) and all((scoped and isinstance(expected[k],Var)) or (isinstance(expected[k],Ref)
            and kind_evidence(world,roles[k],expected[k].name,world.step)[0] is not False) for k in roles))})
        if unresolved:
            entry.update(status='open_operation_evidence',unresolved_units=unresolved);continue
        key=entry['surface'],tuple(sorted(roles.items()))
        if key not in cache:
            if not spend():entry['status']='operation_budget';continue
            try:
                assumed={r['role']:decode(r['category']) for r in entry.get('hypothetical_role_evidence',[])}
                participants={role:assumed.get(role,value) for role,value in roles.items()
                              if role in assumed or isinstance(value,Ref) and value.sort=='kind'}
                action=atom('unresolved_action',surface=entry['surface'],
                            **{role:Ref(role) if role in participants else value for role,value in roles.items()})
                prediction=simulate_sequence(world,[action],participants=participants,
                                             open_action_subtypes=True,open_action_variants=True,open_action_morphology=scoped)
                step=prediction['steps'][0]
                # The hypothetical simulator returns local handles. Map only
                # provisional role handles back to their original source refs.
                def restore(v):
                    if isinstance(v,dict):
                        if v.get('type')=='Ref' and v.get('sort')=='entity' and v.get('name') in assumed:return encode(roles[v['name']])
                        return {k:restore(x) for k,x in v.items()}
                    if isinstance(v,(list,tuple)):return [restore(x) for x in v]
                    return v
                if assumed:step=restore(step)
                matched=set(step.get('matched_models',[]))
                # The simulator may also see private Engine observations.
                # Do not attribute such an inference to approved source evidence.
                if matched-set(current):
                    step={'status':'underdetermined','effect_gap':'unreviewed_operation_evidence'};matched=set()
                units=sorted({rules[t] for t in matched if t in rules})
                sources=[{'trace':t,'input':world.traces[t].input_id,'text':world.traces[t].text}
                         for t in sorted(matched) if t not in rules]
                cache[key]=(step,units,sources)
            except ERRORS as exc:cache[key]=({'effect_gap':str(exc),'status':'underdetermined'},[],[])
        step,units,sources=cache[key]
        entry.update(status='partial_operation_reuse' if step.get('modeled_status')=='compatible' and (units or sources) else
                            'competing_operation_models' if step.get('status')=='disputed' else 'open_operation',
                     model_units=units,model_sources=sources,rehearsal=step)
    return result
