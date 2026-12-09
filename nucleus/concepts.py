"""Source-local concept handles and native interaction rehearsal.

A handle is not a fact. Its meaning is the accumulated source graph, typed
relationships and open dependencies. No new truth store or world witness.
"""
from .model import Atom, Form, Ref, Number, encode, decode
from .grounding import atoms, constraints
from .acquisition import observation_roles, observational_models
from .reading_replay_dependencies import concept_reader, nominal_reader
from .cognition import epistemic_predicates


def references(node):
    """Exact concept identities, excluding guessed nominal heads and roles."""
    for term in atoms(node):
        roles=dict(term.roles)
        if term.predicate=='unresolved_nominal':
            value=roles.get('identity')
            if isinstance(value,Ref) and value.sort=='kind':yield value
            continue
        for value in roles.values():
            if isinstance(value,Ref) and value.sort=='kind':yield value


@concept_reader
def attestation(world, ref, at=None):
    """Recover a handle from the existing source graph or retained fragment.

    The latter only licenses continued reference; it is never proof evidence.
    """
    at=world.step if at is None else at
    if ref.sort!='kind':return None
    if getattr(world,'active_reading',False):
        from .situations import active_description_view, portable_occurrence
        roots=getattr(world,'active_roots',{})
        attention=getattr(world,'active_attention',None)
        sources=(attention.concept_index.get(ref.name,()) if attention is not None
                 else roots)
        for source in reversed(tuple(sources)):
            record=roots.get(source)
            if not record:continue
            trace=record.get('trace')
            if trace not in world.traces or world.traces[trace].step>at:continue
            view=active_description_view(world,source,record,at=at)
            # This lexical fallback cannot carry a preferred occurrence's
            # guards. Such references use active_concept_reference, which
            # retains their source address and revisable decision instead.
            if view is None or view[3]:continue
            root,prefix,_,_=view
            if any(value==ref and portable_occurrence(record,path)
                   for value,path in owned_concept_occurrences(world,root,prefix)):
                return ('concept_reference:'+trace,trace)
        # Independently admitted prior knowledge can predate active reading.
        # Never re-enter a retained source through its unscoped gap/claim
        # representation after the native occurrence route rejected it.
        for trace,(node,occurrence) in reversed(world.claims.items()):
            receipt=world.traces[trace]
            if occurrence or receipt.step>at or receipt.input_id in roots:continue
            if any(value==ref for value,_ in owned_concept_occurrences(world,node)):
                return ('concept_reference:'+trace,trace)
        return None
    for trace,(node,_) in reversed(world.claims.items()):
        if world.traces[trace].step<=at and ref in references(node):
            return ('concept_reference:'+trace,trace)
    for gap in reversed(world.gaps):
        if gap['step']<=at and ref in references(decode(gap['detail'].get('meaning'))):
            return ('concept_fragment:'+gap['input'],None)
    return None


def attested_nominal_inflections(world, ref, *, exclude_source=None, at=None):
    """Whole-label morphology hypotheses with independent native ownership.

    A later explicit singular can make an earlier plural role computable in
    a conditional view. Neither spelling nor a guessed compound head proves
    identity. The immutable plural occurrence and the independently attested
    singular occurrence are both required by the caller's guarded projection.
    """
    from .language import Grounder
    from .situations import active_description_view,portable_occurrence,native_at
    from .relational import kind_evidence
    if not isinstance(ref,Ref) or ref.sort!='kind' or not getattr(world,'active_reading',False):return ()
    at=world.step if at is None else at
    words=ref.name.split()
    if not words or len(words)>4:return ()
    head=Grounder(world).singular(words[-1])
    if head==words[-1]:return ()
    candidate=Ref(' '.join((*words[:-1],head)),'kind')
    # A separately established exact plural category can denote something
    # else. Retain it until actual identity evidence resolves that conflict.
    if ref.name in world.seed['kinds'] or ref in world.kind_edges(at):return ()
    roots=getattr(world,'active_roots',{});attention=getattr(world,'active_attention',None)
    sources=attention.concept_index.get(candidate.name,()) if attention is not None else roots
    def signed_rows():
        from .situations import descriptive_addresses
        from .nominals import is_pending
        for step,node,_ in world.assertions:
            if step<=at:yield node
        def negative_parts(node,reference=False):
            for _,part in descriptive_addresses(node):
                if (isinstance(part,Atom) and part.predicate=='unresolved_fragment'
                        and dict(part.roles).get('reason')=='concept_reference_open'):
                    yield from negative_parts(dict(part.roles)['content'],True)
                elif isinstance(part,Form) and part.op=='not':yield part,reference
        for record in roots.values():
            trace=record.get('trace')
            if record.get('occurrence') or trace not in world.traces or world.traces[trace].step>at:continue
            for node,reference in negative_parts(record['root']):
                if reference:
                    body=node.args[0]
                    if not isinstance(body,Atom) or body.predicate!='isa':continue
                    owner=dict(body.roles).get('subject')
                    if is_pending(owner):owner=dict(owner.roles).get('identity')
                    if not isinstance(owner,Ref):continue
                    # A direct fully named denial may dispute its old
                    # identity despite a neutral reference wrapper. An
                    # uncertain pronoun or scoped context cannot do so.
                    words=[str(x).lower() for x in Grounder(world).tokens(record['source'])]
                    if words[:1] in (['a'],['an'],['the']):words=words[1:]
                    name=owner.name.split()
                    if words[:len(name)]!=name or words[len(name):len(name)+1] not in (['is'],['are']):continue
                yield node
    denials=tuple(signed_rows())
    rows=[]
    for source in reversed(tuple(sources)):
        if source==exclude_source:continue
        record=roots.get(source);trace=record.get('trace') if record else None
        if (not record or record.get('occurrence') or trace not in world.traces
                or world.traces[trace].step>at):continue
        view=active_description_view(world,source,record,at=at)
        # A preferred reference cannot independently authenticate an earlier
        # spelling. Preserve explicit classification/role occurrences only.
        if view is None or view[3]:continue
        root,prefix,_,_=view
        for value,address in owned_concept_occurrences(world,root,prefix):
            if value!=candidate or not portable_occurrence(record,address):continue
            try:
                if native_at(record['root'],address)!=candidate:continue
            except (KeyError,IndexError,TypeError):continue
            # Signed classification about either complete identity can
            # dispute a proposed reuse. Do not strip the denial's scope.
            disputed=False
            for node in denials:
                if not isinstance(node,Form) or node.op!='not':continue
                body=node.args[0]
                if not isinstance(body,Atom) or body.predicate!='isa':continue
                fields=dict(body.roles);owner=fields.get('subject');kind=fields.get('kind')
                if owner not in {ref,candidate} or not isinstance(kind,Ref):continue
                other=candidate if owner==ref else ref
                if kind_evidence(world,other,kind.name,at)[0] is True:disputed=True;break
            if disputed:continue
            rows.append({'candidate':candidate,'dependencies':(trace,),
                         'source':source,'address':tuple(address),'original':ref,
                         'basis':'attested_whole_label_inflection'})
            break
    return tuple(rows)


@concept_reader
def constituent_attestation(world, label, at=None):
    """An owned whole label or constituent can be independently classified.

    This is source-local identity evidence only, not a category assertion or
    a general license to interpret the modifier as a noun. Use it only when
    a later explicit classification independently establishes that reading.
    """
    at=world.step if at is None else at
    from .nominals import shape
    if getattr(world,'active_reading',False):
        roots=getattr(world,'active_roots',{})
        attention=getattr(world,'active_attention',None)
        sources=attention.concept_index.get(label,()) if attention is not None else roots
        for source in reversed(tuple(sources)):
            record=roots.get(source)
            if not record or record.get('occurrence'):continue
            trace=record.get('trace');root=record.get('root')
            if trace not in world.traces or world.traces[trace].step>at:continue
            # An independently explicit classification may name a complete
            # typed operand even when its earlier relationship remains open.
            # It can also define a constituent from a source-owned parse
            # alternative. This names the retained handle, not its guessed
            # head, and asserts none of that source's propositions.
            if any(ref.name==label for ref,*_ in concept_source_occurrences(world,record)):
                return trace
    for tr,root in reversed(list(retained_sources(world,at))):
        for term in atoms(root):
            if term.predicate!='unresolved_nominal':continue
            r=dict(term.roles);identity=r.get('identity')
            spec=shape(world.seed,identity.name) if isinstance(identity,Ref) else None
            if spec and label in spec['modifiers']:
                return tr
    return None


@concept_reader
def claim_concept_attested(world, ref):
    """Exact prior claim identity; absence does not create a new kind."""
    from .nominals import references
    return any(ref in references(node) for node,_ in world.claims.values())


def role_requirements(world, ref, at=None):
    from .transitions import role_types
    at=world.step if at is None else at
    out={}
    for step,node,trace in world.assertions:
        if step>at or not isinstance(node,Atom):continue
        spec=world.seed['frames'].get(node.predicate)
        if not spec:continue
        for role,value in node.roles:
            expected=role_types(spec).get(role)
            if value==ref and expected and expected not in {'entity','meaning','reference'} and not expected.startswith(('sort:','quantity:')):
                out.setdefault(expected,[]).append(trace)
    return out


def rehearsal_reader(world):
    """Read only justified source state. A partial proof of an older state
    is not automatically a reliable initial condition for prediction."""
    from .model import atom
    from .relational import active_gaps
    from .transitions import actual_instance
    gaps=None;cache={}
    def read(ref,slot):
        nonlocal gaps
        address=(ref,slot)
        if address not in cache:
            values=world.values(ref,slot) if actual_instance(world,ref) else []
            if values and gaps is None:gaps=active_gaps(world)
            if gaps and values:
                for value,_ in values:
                    query=(atom('in' if slot=='location' else 'owner',subject=ref,object=value)
                           if slot in {'location','owner'} else atom('state',subject=ref,dimension=slot,value=value))
                    answer=world.ask(query)
                    if not answer['complete'] or not answer['proof_verified'] or answer['status'] not in {'supported','conflict'}:
                        values=[];break
            cache[address]=values
        return cache[address]
    return read


def interaction(world, node, *, read=None):
    """Rehearse a native frame without admitting a proposition or an event.

    Compatibility is a constraint, never evidence that an interaction has
    happened or that every member of a category can perform it. Effect
    contracts are symbolic until actual grounded participants and inputs exist.
    """
    from .transitions import role_types, role_shape, effects, actual_instance, guard_checks, validated_writes, result_assignments
    from .relational import kind_evidence, contract, report, result_evidence
    from .world import Gap
    if not isinstance(node,Atom) or node.predicate not in world.seed['frames']:
        raise Gap('simulation_requires_native_frame')
    spec=world.seed['frames'][node.predicate];roles=dict(node.roles);types=role_types(spec)
    if not role_shape(spec,roles):raise Gap('simulation_role_shape')
    read=rehearsal_reader(world) if read is None else read
    checks=[]
    for role,value in roles.items():
        expected=types[role];rel=contract(world,value)
        if rel:
            status,proof,_=report(world,value)
            if status is not False:
                compatible,deps=result_evidence(world,rel,dict(value.roles),expected,world.step)
                proof=tuple(dict.fromkeys(proof+deps));status=compatible if status is True or compatible is False else None
        elif isinstance(value,Ref):status,proof=kind_evidence(world,value,expected,world.step)
        else:status,proof=world.compatibility(value,expected),()
        checks.append({'role':role,'operand':encode(value),'expected':expected,
                       'status':'compatible' if status is True else 'incompatible' if status is False else 'unknown',
                       'evidence':list(proof),
                       'contextual_requirements':role_requirements(world,value) if isinstance(value,Ref) and value.sort=='kind' and value.name not in world.seed['kinds'] else {}})
    guards=guard_checks(spec,roles,lambda ref,slot:read(ref,slot) if actual_instance(world,ref) else [])
    invalid=not constraints(world,node) or any(c['status']=='incompatible' for c in checks) or any(g['status']=='violated' for g in guards)
    complete=all(c['status']=='compatible' for c in checks) and all(g['status']=='satisfied' for g in guards)
    result={'meaning':encode(node),'status':'incompatible' if invalid else 'compatible' if complete else 'underdetermined',
            'roles':checks,'guards':guards,'actual_occurrence':False,'committed':False,
            'possible_changes':[], 'conditional_effects':[], 'evaluated_effects':[],
            'effect_status':'not_evaluated'}
    if invalid:return result
    explicit=result_assignments(spec,roles)
    if explicit is not None:
        result['possible_changes'].extend({'bearer':encode(ref),'dimension':slot} for ref,slot,_ in explicit)
    else:
        for role,slots in spec.get('may_change',{}).items():
            if role in roles:result['possible_changes'].extend({'bearer':encode(roles[role]),'dimension':slot} for slot in slots)
    for role,dimension,rhs in spec.get('effects',()):
        value=encode(roles[rhs[1:]]) if isinstance(rhs,str) and rhs.startswith('$') else rhs
        result['conditional_effects'].append({'bearer':encode(roles[role]),'dimension':dimension,'value':value})
    explicit=result_assignments(spec,roles) or ()
    for ref,slot,value in explicit:
        result['conditional_effects'].append({'bearer':encode(ref),'dimension':slot,'value':encode(value)})
    if complete and all(actual_instance(world,roles[role]) for role,_,_ in spec.get('effects',())) and all(actual_instance(world,ref) for ref,_,_ in explicit):
        try:
            writes=effects(world.seed,spec,roles,read)
            writes=validated_writes(world.seed,writes,lambda ref:actual_instance(world,ref),read)
            result['evaluated_effects']=[encode(v) for v in writes]
            result['effect_status']='evaluated'
        except (Gap,TypeError,ValueError,ArithmeticError) as exc:
            reason=str(exc)
            result['effect_status']='unresolved' if reason.startswith('unresolved_effect_input:') else 'rejected'
            result['effect_gap']=reason
            result['status']='underdetermined' if result['effect_status']=='unresolved' else 'incompatible'
    elif complete:
        result['effect_status']='symbolic'
    return result


def source_transition_models(world, categories):
    """Project verified conditional descriptions into finite scenario models.

    Category references are role identities, not quantifiers over every member.
    Multi-participant applications require a coherent scenario binding. A native
    action is a one-shot hypothetical occurrence, not a continuously firing law.
    """
    from .audit import verify_transitions
    from .reasoning import Reasoner, semantic_key
    from .transitions import state_rows, state_value, result_assignments, role_shape
    from .world import Gap
    if not verify_transitions(world)['valid']:raise Gap('simulation_source_audit_failed')
    roots,prov=world.projected();candidates={};omitted=[]
    def unwrap(node):
        for _ in range(16):
            if isinstance(node,Atom) and node.predicate=='qualified':
                r=dict(node.roles)
                if set(r)=={'content','occurrence'} and r['occurrence'] is False:node=r['content'];continue
            return node
        return None
    def explicit_results(node,depth=0):
        if depth>16:return None
        node=unwrap(node)
        if isinstance(node,Form) and node.op=='and':
            children=[explicit_results(a,depth+1) for a in node.args]
            if any(a is None for a in children):return None
            rows=tuple(row for child in children for row in child)
            return rows if len(rows)<=32 and len({(r,s) for r,s,_ in rows})==len(rows) else None
        if not isinstance(node,Atom):return None
        spec=world.seed['frames'].get(node.predicate,{})
        return result_assignments(spec,dict(node.roles))
    for root in roots:
        n=root.node
        if not isinstance(n,Form) or n.op!='if' or not categories.intersection(references(n)):continue
        guard,action=n.args;action=unwrap(action)
        deps=prov[root.id]['dependencies'];trace=world.explain_trace(deps)
        if not any(row['step'] for row in trace.values()):continue
        def omit(reason):omitted.append({'meaning':encode(n),'reason':reason,'source_trace':trace})
        if any(str(v).startswith('provisional:') for t in trace.values() for v in t['interpretation']):
            omit('provisional_source');continue
        guards=state_rows(guard);rows=state_rows(action);native=None;mode='inference'
        spec=world.seed['frames'].get(action.predicate,{}) if isinstance(action,Atom) else {}
        explicit=explicit_results(action)
        if explicit is not None:
            rows=explicit;mode='transition'
        elif rows is None and spec.get('effects') and not spec.get('stative') and role_shape(spec,dict(action.roles)):
            # No arbitrary action synthesis or existential witness selection.
            # Exact action operands must be bound by the scenario or constants.
            from .model import Number
            if all(isinstance(v,Number) or isinstance(v,Ref) and (v.sort=='kind' or role in spec.get('constant_roles',{})) for role,v in action.roles):
                from .model import atom
                from .quantities import canonical
                # Equivalent physical quantities designate the same bound
                # one-shot action, even when their source units differ.
                native=atom(action.predicate,**{k:canonical(v) if isinstance(v,Number) else v for k,v in action.roles});mode='action';rows=()
        try:
            if guards is None or rows is None:raise Gap('unmodeled_condition_or_result')
            guards=tuple((r,slot,state_value(world.seed,slot,value)) for r,slot,value in guards)
            rows=tuple((r,slot,state_value(world.seed,slot,value)) for r,slot,value in rows)
            kinds={r for r,_,_ in (*guards,*rows)}
            if native:kinds.update(v for role,v in native.roles if isinstance(v,Ref) and v.sort=='kind' and role not in spec.get('constant_roles',{}))
            if any(not isinstance(r,Ref) or r.sort!='kind' for r in kinds):raise Gap('unmodeled_participant_scope')
            if not kinds or len(kinds)>8:raise Gap('simulation_model_role_budget')
            if not kinds<=categories:
                omitted.append({'meaning':encode(n),'reason':'missing_model_participants','kinds':encode(sorted(kinds-categories,key=str)),'source_trace':trace});continue
        except (Gap,TypeError,ValueError,ArithmeticError) as exc:
            omit(str(exc));continue
        key=semantic_key(n)
        if key not in candidates:candidates[key]=(root,tuple(sorted(kinds,key=str)),guards,rows,mode,native,trace)
    settled={tr for tr,_,_,_ in recovered_sources(world)}
    for gap in world.gaps:
        detail=gap['detail'];n=decode(detail.get('meaning'))
        if detail.get('retained_trace') in settled:continue
        if isinstance(n,Form) and n.op=='if' and categories.intersection(references(n)):
            omitted.append({'meaning':encode(n),'reason':'source_dependency:'+gap['reason'],'input':gap['input']})
    if len(candidates)>128 or len(omitted)>128:raise Gap('simulation_model_budget')
    if not candidates:return [],omitted
    reasoner=Reasoner.relevant(roots,(row[0].node for row in candidates.values()),
        runtime_self=world.self_ref,runtime_epistemic=epistemic_predicates(world));models=[]
    for root,kinds,guards,rows,mode,native,trace in candidates.values():
        proof=reasoner.query(root.node)
        if proof.status!='supported' or not proof.complete or not proof.proof or not all(reasoner.verify(p) for p in proof.proof):
            omitted.append({'meaning':encode(root.node),'reason':'disputed_source' if proof.status=='conflict' else 'incomplete_reasoning' if not proof.complete else 'unverified_source','source_trace':trace,'reasoning':{'complete':proof.complete,'reasons':proof.reasons,'relevance':getattr(reasoner,'relevance',None)}});continue
        models.append({'id':root.id,'kinds':kinds,'guard':guards,'result':rows,'mode':mode,'action':native,
                       'meaning':root.node,'source_projection':prov[root.id],'source_trace':trace,'source_proof':encode(proof.proof)})
    return models,omitted


def bind_models(world, models, categories, groups):
    """One exact binding per role. No cross-product or implied association.

    A single-role model applies to each imagined member independently. Multiple
    roles require either unique participants or explicit scenario groupings.
    """
    from .model import atom
    pool={}
    for ref,kind in categories.items():pool.setdefault(kind,[]).append(ref)
    bound=[];missing=[]
    for m in models:
        kinds=m['kinds'];maps=[]
        if len(kinds)==1:maps=[{kinds[0]:r} for r in pool[kinds[0]]]
        elif groups:
            maps=[{k:g[k] for k in kinds} for g in groups if all(k in g for k in kinds)]
        elif all(len(pool[k])==1 for k in kinds):maps=[{k:pool[k][0] for k in kinds}]
        if not maps:
            missing.append({'model':m['id'],'reason':'ambiguous_model_binding','roles':[{'kind':encode(k),'candidates':encode(pool[k])} for k in kinds]});continue
        unique=set()
        for mapping in maps:
            key=tuple(mapping.items())
            if key in unique:continue
            unique.add(key)
            action=m['action']
            if action is not None:
                constants=world.seed['frames'][action.predicate].get('constant_roles',{})
                action=atom(action.predicate,**{k:v if k in constants else mapping.get(v,v) for k,v in action.roles})
            bound.append({**m,'binding':tuple(mapping.items()),'guard':tuple((mapping[r],s,v) for r,s,v in m['guard']),
                          'result':tuple((mapping[r],s,v) for r,s,v in m['result']),'action':action})
    return bound,missing


def model_inferences(world, bound, read, identifier):
    """Reuse the signed proof engine over an ephemeral scenario snapshot.

    Instantiated model rules and observations have hypothetical authority.
    Derived propositions may constrain guards but never become slot writes.
    Rebuild after every transition to avoid carrying stale logical conclusions.
    """
    from .model import Root, atom
    from .reasoning import Reasoner
    rules=[m for m in bound if m['mode']=='inference']
    if not rules:return {},None
    addresses=sorted({(r,s) for m in rules for r,s,_ in (*m['guard'],*m['result'])},key=str)
    if len(addresses)>512:raise ValueError('simulation_model_address_budget')
    def literal(ref,slot,value):return world.normalize(atom('state',subject=ref,dimension=slot,value=value))
    def conjunction(parts):return parts[0] if len(parts)==1 else Form('and',tuple(parts))
    roots=[];basis={};derived={};results=[]
    for ref,slot in addresses:
        rows=read(ref,slot)
        if len({v for v,_ in rows})>1:
            return {},{'id':identifier,'status':'disputed','reason':'disputed_model_input','address':encode((ref,slot)),'values':encode(rows)}
        for value,source in rows:
            key=identifier+':state:'+str(len(roots)+1)
            roots.append(Root(key,'scenario','hypothetical snapshot',literal(ref,slot,value),'assumption'));basis[key]={'basis':source}
    for m in rules:
        key=identifier+':rule:'+str(len(roots)+1)
        body=conjunction([literal(r,s,v) for r,s,v in m['guard']]);head=conjunction([literal(r,s,v) for r,s,v in m['result']])
        roots.append(Root(key,'scenario','conditional application to imagined category member',Form('if',(body,head)),'assumption'))
        basis[key]={'model':m['id'],'binding':encode(m['binding'])}
    reasoner=Reasoner(roots,max_work=16000,hypothetical=True,
        runtime_self=world.self_ref,runtime_epistemic=epistemic_predicates(world))
    status='compatible'
    if not reasoner.complete:status='underdetermined'
    for ref,slot,value in sorted({(r,s,v) for m in rules for r,s,v in m['result']},key=str):
        if status!='compatible':break
        target=literal(ref,slot,value);answer=reasoner.query(target)
        if not answer.complete:status='underdetermined';break
        if answer.status=='conflict':status='disputed';break
        if answer.status!='supported':continue
        if not answer.proof or not all(reasoner.verify(p) for p in answer.proof):status='underdetermined';break
        if value in {v for v,_ in read(ref,slot)}:continue
        key=identifier+':result:'+str(len(results)+1)
        derived.setdefault((ref,slot),[]).append((value,key))
        results.append({'id':key,'subject':encode(ref),'dimension':slot,'value':encode(value),
                        'proof':encode(answer.proof),'proof_verified':True})
    if status=='compatible' and any(len({v for v,_ in [*rows,*read(*address)]})>1 for address,rows in derived.items()):status='disputed'
    return (derived if status=='compatible' else {}),{'id':identifier,'status':status,'roots':encode(roots),'basis':basis,'results':results}


def action_addresses(world,action):
    from .transitions import possible_changes
    spec=world.seed['frames'][action.predicate];roles=dict(action.roles)
    return set(possible_changes(spec,roles)) | {(roles[r],s) for r,s,_ in spec.get('effects',())}


def settle_models(world, bound, read, overlay, *, rounds, inferences, max_rounds, fired):
    """Bounded synchronous convergence with explicitly bound participants.

    State conclusions are idempotent. Native actions are one-shot predictions
    for this scenario, with all their coupled effects validated on one snapshot.
    Overlapping action writes are not silently coalesced as identical values.
    """
    from .transitions import guard_checks, validated_writes, actual_instance, instance_frame
    from .world import Gap
    if not bound:return 'compatible',[]
    addresses={(r,s) for m in bound for r,s,_ in (*m['guard'],*m['result'])}
    for m in bound:
        a=m['action']
        if a is not None:
            spec=world.seed['frames'][a.predicate];roles=dict(a.roles)
            addresses.update(action_addresses(world,a))
            addresses.update((roles[r],s) for r,s,_ in spec.get('guards',()))
    addresses=sorted(addresses,key=str);seen=set()
    while True:
        signature=(tuple((r,s,tuple(sorted({v for v,_ in read(r,s)},key=repr))) for r,s in addresses),frozenset(fired))
        if signature in seen:
            rounds.append({'status':'disputed','reason':'model_cycle','state':encode(signature[0])});return 'disputed',[]
        seen.add(signature)
        derived,receipt=model_inferences(world,bound,read,'model-inference:'+str(len(inferences)+1))
        if receipt is not None:
            inferences.append(receipt)
            if receipt['status']!='compatible':return receipt['status'],[]
        def known(ref,slot):return [*read(ref,slot),*derived.get((ref,slot),())]
        proposed={};pending=[];activated=[];action_writes={};executions=[];questions={}
        def ask(ref,slot,status,required,m):
            address=(ref,slot);row=questions.setdefault(address,{'participant':encode(ref),'dimension':slot,'status':status,'models':[],'required_values':[]})
            if status=='disputed':row['status']='disputed'
            if m['id'] not in row['models']:row['models'].append(m['id'])
            if required not in row['required_values']:row['required_values'].append(required)
        for m in bound:
            action=m['action'];mode=m['mode'];mapping=m['binding']
            if action is not None and action in fired:continue
            checks=[]
            for ref,slot,value in m['guard']:
                check=guard_checks({'guards':[('subject',slot,value)]},{'subject':ref},known)[0]
                checks.append((ref,check))
            if any(c['status']=='violated' for _,c in checks):continue
            if not all(c['status']=='satisfied' for _,c in checks):
                if mode=='action' or any({v for v,_ in (known(r,s) if mode=='inference' else read(r,s))}!={v} for r,s,v in m['result']):
                    pending.append(m)
                    for ref,c in checks:
                        if c['status'] in {'unknown','disputed'}:ask(ref,c['dimension'],c['status'],c['required'],m)
                continue
            activated.append({'binding':encode(mapping),'model':m['id'],'guards':[{'participant':encode(r),**c} for r,c in checks]})
            if mode=='inference':continue
            if mode=='action':
                spec=world.seed['frames'][action.predicate];roles=dict(action.roles)
                result=interaction(world,action,read=read)
                if result['status']!='compatible' or not instance_frame(world,roles,spec):
                    if result['status']=='underdetermined':
                        pending.append(m);found=False
                        for c in result['guards']:
                            if c['status'] in {'unknown','disputed'}:
                                ask(roles[c['role']],c['dimension'],c['status'],c['required'],m);found=True
                        gap=result.get('effect_gap','')
                        if gap.startswith('unresolved_effect_input:'):
                            _,role,slot=gap.split(':',2);ask(roles[role],slot,'unknown',None,m);found=True
                        if not found:
                            rounds.append({'status':'underdetermined','reason':'unresolved_native_action','action':result});return 'underdetermined',[]
                        continue
                    rounds.append({'status':'incompatible','reason':'native_action_precondition','action':result});return 'incompatible',[]
                writes=decode(result['evaluated_effects']);footprint=action_addresses(world,action)
                if result['effect_status']!='evaluated' or not writes or not footprint<={(r,s) for r,s,_,_ in writes}:
                    rounds.append({'status':'underdetermined','reason':'unmodeled_native_action_effect','action':result});return 'underdetermined',[]
                # The same action described by several compatible rules is one
                # hypothetical application, not repeated resource consumption.
                if any(a==action for a,_,_ in executions):continue
                executions.append((action,m,result))
                for r,s,v,_ in writes:
                    action_writes.setdefault((r,s),[]).append(m['id'])
                    proposed.setdefault((r,s),{}).setdefault(v,[]).append(m['id'])
            else:
                for r,s,v in m['result']:proposed.setdefault((r,s),{}).setdefault(v,[]).append(m['id'])
        conflicts=[{'participant':encode(ref),'dimension':slot,'alternatives':[{'value':encode(value),'models':ids} for value,ids in values.items()]}
                   for (ref,slot),values in proposed.items() if len(values)>1 or ((ref,slot) in action_writes and sum(map(len,values.values()))>1)]
        if conflicts:
            rounds.append({'status':'disputed','reason':'competing_results','activated':activated,'conflicts':conflicts});return 'disputed',[]
        def possible(m):
            if m['action'] is not None:
                a=m['action'];return action_addresses(world,a)
            return {(r,s) for r,s,_ in m['result']}
        blocked=any((r,s) in proposed and ((r,s) in action_writes or v not in proposed[r,s])
                    for m in pending if m['mode']=='transition' for r,s,v in m['result'])
        blocked=blocked or any((r,s) in proposed or s=='*' and any(ref==r for ref,_ in proposed)
                               for m in pending if m['mode']=='action' for r,s in possible(m))
        changes=[(r,s,v,'prediction:model:'+str(len(rounds)+1)) for (r,s),vs in proposed.items() for v in vs if {x for x,_ in read(r,s)}!={v}]
        if blocked or not changes and not executions:
            if questions or pending:
                status='disputed' if any(q['status']=='disputed' for q in questions.values()) else 'underdetermined'
                downstream=set().union(*(possible(m) for m in pending))
                ranked=sorted(questions,key=lambda a:(a in downstream,-len(questions[a]['models']),str(a)))
                selected=[questions[a] for a in ranked]
                rounds.append({'status':status,'reason':'open_model_guards','activated':activated,'questions':selected});return status,selected
            return 'compatible',[]
        if len(rounds)>=max_rounds:
            rounds.append({'status':'underdetermined','reason':'model_round_budget'});return 'underdetermined',[]
        try:changes=validated_writes(world.seed,changes,lambda r:actual_instance(world,r),read)
        except Gap as exc:
            rounds.append({'status':'incompatible','reason':str(exc),'activated':activated});return 'incompatible',[]
        for r,s,v,basis in changes:overlay[r,s]=(v,basis)
        fired.update(a for a,_,_ in executions)
        rounds.append({'status':'compatible','activated':activated,'native_actions':[{'model':m['id'],'binding':encode(m['binding']),'receipt':r} for _,m,r in executions],
                       'writes':[{'subject':encode(r),'dimension':s,'value':encode(v),'basis':b,'models':proposed[r,s][v]} for r,s,v,b in changes]})


def simulate_sequence(world, actions, *, participants=None, initial=(), max_steps=32, learned=False, max_rounds=16, question_budget=1, model_groups=None, observed_model=None, open_action_subtypes=False, open_action_variants=False, open_action_morphology=False):
    """Compose native transitions over an isolated, explicit possible world.

    Categories license typed scenario participants, never actual witnesses.
    Predicted state is local and does not enter source claims or proof roots.
    Stop at the first unresolved or incompatible transition rather than invent
    a required guard, quantity, relationship or unchanged outcome.
    """
    from .model import atom
    from .relational import kind_evidence
    from .transitions import actual_instance, instance_frame, possible_changes, validated_writes
    from .reasoning import free_vars, semantic_key, WorkLimit
    from .world import Gap
    if type(max_steps) is not int or not 1<=max_steps<=64:raise Gap('simulation_budget')
    if any(type(v) is not bool for v in (open_action_subtypes,open_action_variants,open_action_morphology)):raise Gap('simulation_open_action_policy')
    if type(learned) is not bool or type(max_rounds) is not int or not 1<=max_rounds<=32 or type(question_budget) is not int or not 0<=question_budget<=16:raise Gap('simulation_budget')
    if not isinstance(actions,(list,tuple)) or not (0 if learned else 1)<=len(actions)<=max_steps:raise Gap('simulation_budget')
    if observed_model is not None and (not isinstance(observed_model,str) or len(observed_model)!=64 or len(actions)!=1 or learned or not isinstance(actions[0],Atom) or actions[0].predicate!='unresolved_action'):
        raise Gap('observed_model_requires_single_hypothetical_action')
    if participants is None:participants={}
    if model_groups is not None and (not learned or not isinstance(model_groups,(list,tuple)) or not 1<=len(model_groups)<=32):raise Gap('simulation_model_groups')
    if not isinstance(participants,dict) or len(participants)>32 or not isinstance(initial,(list,tuple)) or len(initial)>128:raise Gap('simulation_budget')
    # Do not silently turn unreviewed source hypotheses into scenario facts.
    if any(v.get('status')=='tentative' for v in getattr(world,'source_assumptions',{}).values()):
        raise Gap('simulation_requires_reviewed_source')
    trial=world.fork();trial.decoding_observer=None;trial.interpretation_refs=[]
    trial.input_id='hypothetical';trial.step+=1
    forward={};reverse={};assumed_traces={};categories=[]
    for label,kind in sorted(participants.items(),key=lambda item:str(item[0])):
        if not isinstance(label,str) or not 1<=len(label)<=128:raise Gap('simulation_participant_label')
        handle=Ref(label)
        if handle in world.entities:raise Gap('simulation_participant_collision')
        category=Ref(kind,'kind') if isinstance(kind,str) else kind
        if not isinstance(category,Ref) or category.sort!='kind':raise Gap('simulation_participant_kind')
        state,deps=kind_evidence(world,category,'entity',world.step)
        if state is not True:raise Gap('simulation_participant_ungrounded',{'kind':encode(category)})
        ref=trial.introduce(label,category.name,text='hypothetical participant')
        forward[handle]=ref;reverse[ref]=handle
        assumed_traces[trial.entities[ref].introduction]='assumption:participant:'+label
        categories.append({'participant':encode(handle),'kind':encode(category),'kind_evidence':list(deps)})
    def bind(n):
        if isinstance(n,Ref):return forward.get(n,n)
        if isinstance(n,Atom):return atom(n.predicate,**{k:bind(v) for k,v in n.roles})
        if isinstance(n,Form):return Form(n.op,tuple(bind(v) for v in n.args),n.var,bind(n.domain))
        return n
    def present(n):
        # Eliminate ephemeral identity/trace tokens from public results. The
        # source type evidence remains visible separately from assumptions.
        if isinstance(n,dict):
            if n.get('type')=='Ref':return encode(reverse.get(decode(n),decode(n)))
            return {k:present(v) for k,v in n.items()}
        if isinstance(n,(list,tuple)):return [present(v) for v in n]
        return assumed_traces.get(n,n) if isinstance(n,str) else n
    overlay={};invalidated=set();source_read=rehearsal_reader(world)
    def read(ref,slot):
        if (ref,slot) in overlay:return [overlay[ref,slot]]
        if (ref,slot) in invalidated or (ref,'*') in invalidated or ref in reverse:return []
        return source_read(ref,slot)
    registered=lambda r:actual_instance(trial,r)
    start=[]
    for index,row in enumerate(initial):
        if not isinstance(row,(list,tuple)) or len(row)!=3 or not isinstance(row[1],str) or not row[1]:raise Gap('simulation_initial_state')
        ref,slot,value=row
        start.append((bind(ref),slot,bind(value),'assumption:state:'+str(index+1)))
    for ref,slot,value,tr in validated_writes(trial.seed,start,registered,read):overlay[ref,slot]=(value,tr)
    rows=[];status='compatible';rounds=[];inferences=[];questions=[];models=[];omitted=[];bound=[];fired=set();missing=[]
    if learned:
        category_map={forward[decode(c['participant'])]:decode(c['kind']) for c in categories}
        groups=[]
        for group in model_groups or ():
            if not isinstance(group,dict) or not group or len(group)>8:raise Gap('simulation_model_group')
            g={}
            for kind,label in group.items():
                if not isinstance(kind,str) or not isinstance(label,str):raise Gap('simulation_model_group')
                category=Ref(kind,'kind');ref=forward.get(Ref(label))
                if ref is None or category_map[ref]!=category:raise Gap('simulation_model_group_type')
                g[category]=ref
            groups.append(g)
        models,omitted=source_transition_models(world,set(category_map.values()))
        bound,missing=bind_models(world,models,category_map,groups)
        if len(bound)>128 or sum(len(m['guard'])+len(m['result']) for m in bound)>512:raise Gap('simulation_model_budget')
        if missing:status='underdetermined';questions=missing
        elif omitted:
            status='disputed' if any(m['reason']=='disputed_source' for m in omitted) else 'underdetermined'
            questions=[{'reason':m['reason'],'kinds':m['kinds']} for m in omitted if m['reason']=='missing_model_participants']
        elif not bound and not actions:status='underdetermined'
        else:status,questions=settle_models(trial,bound,read,overlay,rounds=rounds,inferences=inferences,max_rounds=max_rounds,fired=fired)
    for index,source in enumerate(actions,1):
        if status!='compatible':break
        if not isinstance(source,Atom):raise Gap('simulation_requires_native_frame')
        try:semantic_key(source)
        except WorkLimit as exc:raise Gap('simulation_meaning_budget') from exc
        if free_vars(source):raise Gap('simulation_unbound_meaning')
        node=bind(source);spec=trial.seed['frames'].get(node.predicate)
        if node.predicate=='unresolved_action':
            category_map={forward[decode(c['participant'])]:decode(c['kind']) for c in categories}
            result=(rehearse_open_action(world,node,category_map,read,trial,subtypes=open_action_subtypes,variants=open_action_variants,morphology=open_action_morphology) if observed_model is None else
                    rehearse_observed_action(world,node,category_map,read,trial,observed_model));result['step']=index
            if result.get('modeled_status')=='compatible':
                # The explicitly described effects are known predictions; all
                # unmodeled participant state may have changed. Stop rather
                # than treating the partial model as a complete transition.
                overlay.clear()
                invalidated.update((ref,'*') for ref in trial.entities)
                for r,slot,value,_ in decode(result['evaluated_effects']):overlay[r,slot]=(value,'prediction:step:'+str(index))
            rows.append(result);status=result['status'];break
        result=interaction(trial,node,read=read);result['step']=index
        if result['status']!='compatible':
            rows.append(result);status=result['status'];break
        if not instance_frame(trial,dict(node.roles),spec):
            result.update(status='underdetermined',effect_gap='simulation_requires_addressable_participants');rows.append(result);status='underdetermined';break
        footprint=possible_changes(spec,dict(node.roles))
        if result['effect_status']!='evaluated' or not result['evaluated_effects'] and not footprint:
            result.update(status='underdetermined',effect_gap='simulation_transition_not_modeled');rows.append(result);status='underdetermined';break
        writes=decode(result['evaluated_effects'])
        addresses={(r,s) for r,s,_,_ in writes}
        # Invalidate possible outcomes before exposing deterministic writes.
        # A wildcard masks every previous state for that bearer, not its type.
        for ref,slot in footprint:
            for address in list(overlay):
                if address[0]==ref and (slot=='*' or address[1]==slot):overlay.pop(address)
            invalidated.add((ref,slot))
        for ref,slot,value,deps in writes:overlay[ref,slot]=(value,'prediction:step:'+str(index))
        rows.append(result)
        if any(slot=='*' or (ref,slot) not in addresses for ref,slot in footprint):
            status='underdetermined';result['status']=status;result['effect_gap']='unknown_possible_outcomes';break
        if learned:status,questions=settle_models(trial,bound,read,overlay,rounds=rounds,inferences=inferences,max_rounds=max_rounds,fired=fired)
    return present({'mode':'hypothetical','committed':False,'actual_occurrence':False,'status':status,
                    'source_step':world.step,'participants':categories,'initial':encode(start),
                    **({'learned_model':{'scope':'role-bound hypothetical application','native_action_policy':'one hypothetical application per distinct bound action per scenario','models':encode(models),'omitted':omitted,'binding_gaps':missing,'bindings':[{'model':m['id'],'roles':encode(m['binding'])} for m in bound],
                                          'rounds':rounds,'inference_receipts':inferences,'open_guards':questions,'questions':questions[:question_budget],
                                          'available':bool(bound),'state_is_final_for_selected_model':status=='compatible' and bool(bound)}} if learned else {}),
                    'steps':rows,'requested_steps':len(actions),'completed_steps':sum(r['status']=='compatible' for r in rows),
                    'state': [{'subject':encode(ref),'dimension':slot,'value':encode(value),'basis':basis} for (ref,slot),(value,basis) in sorted(overlay.items(),key=str)],
                    'uncertain_addresses':[{'subject':encode(ref),'dimension':slot} for ref,slot in sorted(invalidated,key=str) if (ref,slot) not in overlay]})


def rehearse_open_action(world, source, categories, read, trial, *, subtypes=False, variants=False, morphology=False):
    """Evaluate only the explicitly described outcomes of a hypothetical action.

    Source rules are not lexical lessons. The exact participant assignment is
    supplied by the scenario. State conclusions are not physical writes.
    """
    from .audit import verify_transitions
    from .model import Root, atom
    from .reasoning import Reasoner
    from .transitions import validated_writes, actual_instance
    from .world import Gap
    if not verify_transitions(world)['valid']:raise Gap('simulation_source_audit_failed')
    roles=dict(source.roles);surface=roles.pop('surface',None)
    result={'meaning':encode(source),'status':'underdetermined','actual_occurrence':False,'committed':False,
            'complete':False,'mode':'described_action','evaluated_effects':[],'conditional_conclusions':[],
            'source_models':[],'effect_gap':'unknown_action_effects',
            'assumption_scope':'explicit hypothetical occurrence; matching sources are applied under a shared-sense assumption, not lexical equivalence'}
    if not isinstance(surface,str) or set(roles) not in ({'subject'},{'subject','object'}) or len(set(roles.values()))!=len(roles):return result
    if any(ref not in categories or not actual_instance(trial,ref) for ref in roles.values()):return result
    from .relational import kind_evidence
    matches=[];matches_evidence={}
    for m in action_rules(world):
        fit=match_action_model(world,surface,{k:categories[v] for k,v in roles.items()},m,subtypes=subtypes,variants=variants,morphology=morphology)
        if fit is not None:
            matches.append(m);matches_evidence[m['id']]=fit
    if not matches:return result
    if subtypes or variants:
        result['assumption_scope']='explicit hypothetical occurrence; matched source roles (including proven subtypes) and regular form candidates assume a shared sense, not lexical equivalence'
        result['matched_models']=[m['id'] for m in matches]

    # Explicitly supplied trigger is hypothetical evidence, never a source fact.
    roots=[];by_id={};assumption=Root('open-action:assumption','hypothetical','assumed described action',source,'assumption')
    for m in matches:
        mapping={m['roles'][k]:v for k,v in roles.items()}
        content=trial.normalize(bind_action_result(m,mapping));root=Root(m['id'],world.source,world.traces[m['id']].text,Form('if',(source,content)),'assumption')
        roots.append(root);by_id[root.id]=(m,mapping,content)
    reasoner=Reasoner([*roots,assumption],max_work=4096,hypothetical=True,
        runtime_self=world.self_ref,runtime_epistemic=epistemic_predicates(world))
    proposals={};conclusions={};receipts=[]
    for root in roots:
        m,mapping,content=by_id[root.id];proof=reasoner.query(content)
        verified=bool(proof.proof) and all(reasoner.verify(p) for p in proof.proof)
        receipts.append({'model':root.id,'meaning':encode(m['meaning']),'binding':encode(tuple(mapping.items())),
                         'proof':encode(proof.proof),'proof_verified':verified,'proof_status':proof.status,
                         'source_trace':world.explain_trace(tuple(dict.fromkeys((*m['dependencies'],*(t for proof in matches_evidence[m['id']][1].values() for t in proof))))),
                         **({'surface_match':matches_evidence[m['id']][0],
                             'role_type_evidence':{k:list(v) for k,v in matches_evidence[m['id']][1].items()}} if subtypes or variants else {})})
        if proof.status=='conflict':
            result.update(status='disputed',effect_gap='competing_action_results',source_models=receipts);return result
        if proof.status!='supported' or not proof.complete or not verified:
            result.update(effect_gap='unverified_action_consequence',source_models=receipts);return result
        for ref,slot,value in m['rows']:
            address=(mapping[ref],slot)
            target=proposals if m['mode']=='transition' else conclusions
            target.setdefault(address,set()).add(value)
    result['source_models']=receipts
    # Signed scalar/enum alternatives and competing assignments are disputed.
    for address in set(proposals)|set(conclusions):
        if len(proposals.get(address,set())|conclusions.get(address,set()))>1:
            result.update(status='disputed',effect_gap='competing_action_results');return result
    try:writes=validated_writes(trial.seed,[(r,s,next(iter(v)),'prediction:described_action') for (r,s),v in proposals.items()],lambda r:actual_instance(trial,r),read)
    except Gap as exc:result.update(status='incompatible',effect_gap=str(exc));return result
    result.update(modeled_status='compatible',evaluated_effects=encode(writes),
                  conditional_conclusions=encode([(r,s,next(iter(v))) for (r,s),v in conclusions.items()]),
                  effect_gap='unmodeled_action_footprint',question='What other states or resources can this action change?')
    return result


def rehearse_observed_action(world, source, categories, read, trial, model_id):
    """Explicit hypothetical application of one current observational model.

    Derive all effects against the same initial state with the existing exact
    arithmetic and atomic write validator. Association never becomes proof.
    """
    from .audit import verify_transitions
    from .transitions import validated_writes,actual_instance
    from .acquisition import observational_value
    from .world import Gap
    if not verify_transitions(world)['valid']:raise Gap('simulation_source_audit_failed')
    roles=dict(source.roles);surface=roles.pop('surface',None);duration=roles.pop('duration',None)
    from .quantities import canonical
    matches=[m for m in observational_models(world,surface) if m['id']==model_id and m['rehearsal_ready']]
    if len(matches)!=1:raise Gap('stale_or_unresolved_observational_model')
    model=matches[0]
    if bool(model.get('temporal'))!=(duration is not None) or duration is not None and (not isinstance(duration,Number) or canonical(duration).unit!='s' or duration.value<=0):raise Gap('observational_model_duration_mismatch')
    if set(roles)!=set(decode(model['roles'])) or len(set(roles.values()))!=len(roles) or any(categories.get(ref)!=decode(model['roles'])[role] for role,ref in roles.items()):
        raise Gap('observational_model_role_mismatch')
    result={'meaning':encode(source),'status':'underdetermined','actual_occurrence':False,'committed':False,
            'complete':False,'mode':'observational_hypothesis','evaluated_effects':[], 'source_model':model,
            'assumption_scope':'explicit model selection and hypothetical occurrence; no causal proof',
            'effect_gap':'unmodeled_action_footprint','question':model['question']}
    writes=[]
    try:
        for effect in decode(model['effects']):
            ref,slot=roles[effect['role']],effect['dimension'];op=effect['op']
            initial=None
            if op!='assign':
                values={v for v,_ in read(ref,slot)}
                if len(values)!=1:
                    result.update(effect_gap='unresolved_observational_input',question=f"What is the initial {effect['role']} {slot}?");return result
                initial=next(iter(values))
            value=observational_value(effect,initial,duration)
            writes.append((ref,slot,value,'prediction:observational_hypothesis'))
        writes=validated_writes(trial.seed,writes,lambda ref:actual_instance(trial,ref),read)
    except (Gap,ValueError,TypeError,ArithmeticError) as exc:
        result.update(status='incompatible',effect_gap=str(exc));return result
    result.update(modeled_status='compatible',evaluated_effects=encode(writes))
    return result


def rehearse_consequences(world, assumptions, queries, *, max_work=4096, inspect_dependencies=False):
    """Reason over source-acquired rules and explicit suppositions.

    This is logical rehearsal, not execution or counterfactual replacement of
    actual state. Conflicting assumptions remain visible; proof dependencies
    distinguish source evidence from the caller's assumed propositions.
    """
    from .model import Root
    from .reasoning import Reasoner, free_vars, semantic_key, WorkLimit
    from .audit import verify_transitions
    from .relational import active_gaps
    from .language import unresolved
    from .transitions import actual_instance
    from .world import Gap
    if (type(max_work) is not int or not 1<=max_work<=16000 or not isinstance(assumptions,(list,tuple))
            or len(assumptions)>16 or not isinstance(queries,(list,tuple)) or not 1<=len(queries)<=16):raise Gap('rehearsal_budget')
    def valid(node):
        if isinstance(node,Ref) and node.sort=='entity':return actual_instance(world,node)
        if isinstance(node,Atom):return all(valid(v) for _,v in node.roles)
        if isinstance(node,Form):return all(valid(v) for v in node.args) and valid(node.domain)
        return True
    def check(node, assumption=False):
        if not isinstance(node,(Atom,Form)) or unresolved(node) or not valid(node):raise Gap('rehearsal_invalid_meaning')
        if assumption and (free_vars(node) or not constraints(world,node)):raise Gap('rehearsal_invalid_assumption')
        try:semantic_key(node)
        except WorkLimit as exc:raise Gap('rehearsal_meaning_budget') from exc
        return world.normalize(node)
    assumptions=[check(n,True) for n in assumptions];queries=[check(n) for n in queries]
    audit=verify_transitions(world)
    if not audit['valid']:raise Gap('rehearsal_source_audit_failed')
    roots,prov=world.projected()
    # Exclude unreviewed assumptions and provisional references in the source
    # view. They must be supplied explicitly to this rehearsal if desired.
    tentative={v['id'] for v in getattr(world,'source_assumptions',{}).values() if v.get('status')=='tentative'}
    def source_root(root):
        trace=world.explain_trace(prov[root.id]['dependencies'])
        return not any(v in tentative or str(v).startswith('provisional:') for t in trace.values() for v in t['interpretation'])
    roots=[r for r in roots if source_root(r)]
    source_root_ids={r.id for r in roots}
    base=Reasoner(roots,max_work=max_work,max_facts=2048,
        runtime_self=world.self_ref,runtime_epistemic=epistemic_predicates(world))
    assumption_rows=[];added=[]
    for i,node in enumerate(assumptions,1):
        root=Root('hypothesis:'+str(i),'hypothetical','explicit supposition',node,'assumption')
        assessment=base.query(node)
        assumption_rows.append({'id':root.id,'meaning':encode(node),'source_status':assessment.status})
        added.append(root)
    reasoner=Reasoner([*roots,*added],max_work=max_work,hypothetical=True,max_facts=2048,
        runtime_self=world.self_ref,runtime_epistemic=epistemic_predicates(world))
    results=[];dependency_cache={}
    for node in queries:
        answer=reasoner.query(node)
        ids={x['id'] for x in answer.evidence}
        source_ids=sorted(ids&prov.keys());hypothesis_ids=sorted(ids-source_root_ids)
        results.append({'query':encode(node),'status':answer.status,'bindings':answer.bindings,
                        'proof_verified':bool(answer.proof) and all(reasoner.verify(p) for p in answer.proof),
                        'proof':encode(answer.proof),'source_projection':{key:prov[key] for key in source_ids},
                        'source_trace':world.explain_trace(t for key in source_ids for t in prov[key]['dependencies']),
                        'assumptions_used':hypothesis_ids,'search_complete':answer.complete,
                        'reasons':answer.reasons})
        if inspect_dependencies:
            # A positive signed proof can depend on a disputed intermediate
            # fact. Preserve its receipt, but do not report it as undisputed
            # predictive support. The native reasoner remains nonexplosive.
            from .reasoning import proof_dependency_status
            conflicts,complete=proof_dependency_status(reasoner,answer.proof,cache=dependency_cache)
            incomplete=not complete
            results[-1]['dependency_conflicts']=conflicts
            results[-1]['dependency_check_complete']=not incomplete
            if conflicts and results[-1]['status']=='supported':results[-1]['status']='dependent_dispute'
            if incomplete:results[-1]['search_complete']=False
    disputed=any(reasoner.query(n).status=='conflict' for n in assumptions)
    return {'mode':'hypothetical','actual_occurrence':False,'committed':False,'source_step':world.step,
            'assumptions':assumption_rows,'assumptions_disputed':disputed,'results':results,
            'source_open_dependencies':[{'input':g['input'],'reason':g['reason']} for g in active_gaps(world)],
            'status':'disputed' if disputed or any(r['status'] in {'conflict','dependent_dispute'} for r in results) else
                     'underdetermined' if any(r['status']=='unknown' or not r['search_complete'] or not r['proof_verified'] for r in results) else 'conditional_support'}


def functional_models(world, concept, *, discovery=None, max_work=None, max_facts=None):
    """Discover positive source descriptions, not occurrence laws.

    Each role has its own domain and identity, including distinct bound
    variables of the same category. The source proof authenticates the
    description; it does not certify execution or resource sufficiency.
    """
    from .audit import verify_transitions
    from .reasoning import Reasoner,semantic_key,free_vars,SOURCE_REASONING_WORK,SOURCE_REASONING_FACTS
    from .grounding import digest
    from .transitions import role_types,occurrence_bearers
    from .relational import kind_evidence
    from .model import Var,Number,atom
    from .world import Gap
    if not verify_transitions(world)['valid']:raise Gap('simulation_source_audit_failed')
    roots,provenance=world.projected();out={};checks=[];incomplete=[]
    max_work=SOURCE_REASONING_WORK if max_work is None else max_work
    max_facts=SOURCE_REASONING_FACTS if max_facts is None else max_facts
    if type(max_work) is not int or max_work<1 or type(max_facts) is not int or max_facts<1:
        raise ValueError('positive integer reasoning budgets required')
    def unwrap(value):
        if isinstance(value,Atom) and value.predicate=='qualified':
            r=dict(value.roles)
            if set(r)=={'content','occurrence'} and r['occurrence'] is False:return r['content']
            return None
        return value
    for root in roots:
        n=root.node;mode=None;context=None;operation=None;controller=None
        if isinstance(n,Form) and n.op in {'purpose','means'}:
            a,b=map(unwrap,n.args)
            context,operation=(a,b) if n.op=='purpose' else (b,a)
            # The controller must be explicit, not guessed from a target
            # location, object or independently reported proposition.
            if not isinstance(context,Atom) or context.predicate!='use':continue
            controller=dict(context.roles).get('subject');mode=n.op
        elif isinstance(n,Atom) and n.predicate=='function':
            r=dict(n.roles);controller=r.get('subject');operation=unwrap(r.get('content'));mode='function'
        else:continue
        inherited=controller!=concept
        if inherited:
            if not isinstance(controller,Ref) or controller.sort!='kind':continue
            status,category_evidence=kind_evidence(world,concept,controller.name,world.step)
            if status is not True:continue
        else:category_evidence=()
        domains={}
        while isinstance(operation,Form) and operation.op=='exists':
            if operation.var in domains or not isinstance(operation.domain,Ref) or operation.domain.sort!='kind':break
            domains[operation.var]=operation.domain;operation=operation.args[0]
        if not isinstance(operation,Atom) or operation.predicate not in world.seed['frames']:continue
        spec=world.seed['frames'][operation.predicate];roles=dict(operation.roles);types=role_types(spec)
        controlled=roles.get(spec.get('surface_subject','subject'))
        if controlled!=controller or any(v not in domains for v in free_vars(operation)):continue
        if not constraints(world,n):continue
        deps=provenance[root.id]['dependencies'];trace=world.explain_trace(deps)
        if not any(t['step'] and t['rule'] in {'source_meaning','retained_meaning'} for t in trace.values()):continue
        if any(str(v).startswith('provisional:') for t in trace.values() for v in t['interpretation']):continue
        key=semantic_key(n)
        if key in out:continue
        classification=atom('isa',subject=concept,kind=controller) if inherited else None
        reasoner=Reasoner.relevant(roots,[n]+([classification] if inherited else []),
            max_work=max_work,max_facts=max_facts,runtime_self=world.self_ref,
            runtime_epistemic=epistemic_predicates(world))
        proof=reasoner.query(n)
        checks.append({'meaning':n,'complete':proof.complete,'status':proof.status,'reasons':proof.reasons,'partial_proofs':proof.proof,'premise_derivations_valid':bool(proof.proof) and all(reasoner.verify(p) for p in proof.proof),'facts':len(reasoner.facts),'build_work':reasoner.build_work,'relevance':getattr(reasoner,'relevance',None)})
        if not proof.complete:incomplete.append(checks[-1])
        if proof.status!='supported' or not proof.complete or not proof.proof or not all(reasoner.verify(p) for p in proof.proof):continue
        inheritance=None
        if inherited:
            classification=atom('isa',subject=concept,kind=controller)
            category_proof=reasoner.query(classification)
            if not category_proof.complete:incomplete.append({'meaning':classification,'status':category_proof.status,'reasons':category_proof.reasons,'partial_proofs':category_proof.proof,'premise_derivations_valid':bool(category_proof.proof) and all(reasoner.verify(p) for p in category_proof.proof)})
            if category_proof.status!='supported' or not category_proof.complete or not category_proof.proof or not all(reasoner.verify(p) for p in category_proof.proof):continue
            category_trace=world.explain_trace(category_evidence)
            if any(str(v).startswith('provisional:') for t in category_trace.values() for v in t['interpretation']):continue
            inheritance={'source_controller':controller,'candidate_controller':concept,
                         'classification':classification,'classification_proof':category_proof.proof,
                         'classification_trace':category_trace,'status':'hypothesis'}
        addressable={k for k,_ in occurrence_bearers(roles,spec)}
        role_domains={};ready=True
        for role,value in roles.items():
            if isinstance(value,Var):domain=domains[value];required=True
            elif isinstance(value,Ref) and value.sort=='kind':domain=value;required=role in addressable or role not in spec.get('concept_roles',()) and role not in spec.get('constant_roles',{})
            elif isinstance(value,Number) or role in spec.get('constant_roles',{}):continue
            else:ready=False;continue
            # A specialized controller is not a replacement for other roles
            # with the same category. Those keep their original domains.
            if inherited and role==spec.get('surface_subject','subject'):
                domain=concept;required=True
            # Role constraints are requirements, not acquired type evidence.
            status,evidence=kind_evidence(world,domain,types[role],world.step)
            role_domains[role]={'domain':domain,'required':required,'expected':types[role],'grounded':status is True,'evidence':list(evidence),'variable':value if isinstance(value,Var) else None}
            ready &= status is True
        resource=dict(context.roles).get('object') if context is not None else None
        resource_evidence=[];resource_grounded=True
        if resource is not None:
            status,evidence=kind_evidence(world,resource,'entity',world.step);ready &= status is True;resource_grounded=status is True;resource_evidence=list(evidence)
        out[key]={'id':digest([n,concept]) if inherited else digest(n),'mode':mode,'description':n,'operation':operation,'resource':resource,
                  'inheritance':inheritance,'applicability':'hypothesis' if inherited else 'source_description',
                  'role_domains':role_domains,'distinct_roles':spec.get('distinct',[]),'resource_type_evidence':resource_evidence,'resource_grounded':resource_grounded,'grounded':bool(ready),'source_trace':trace,'source_projection':provenance[root.id],
                  'source_proof':proof.proof,'effect_policy':'explicit hypothetical execution only; no inferred rate or enabling law'}
        if len(out)>128:raise Gap('simulation_model_budget')
    if discovery is not None:
        discovery.update(complete=not incomplete,checks=checks,incomplete=incomplete)
    elif incomplete:
        raise Gap('functional_model_discovery_incomplete',{'checks':encode(incomplete),'retained_models':encode(list(out.values()))})
    return list(out.values())


def rehearse_function(world, concept, model_id, *, participants, bindings, initial=(), assume_execution=False, assume_applicability=False):
    """Bind a selected acquired description to a hypothetical execution.

    Calls the existing sequence simulator. Unbound roles or unsupported
    resource/role groundings are questions, not default values.
    """
    from .model import atom
    from .relational import kind_evidence
    from .world import Gap
    if type(assume_execution) is not bool or type(assume_applicability) is not bool or not isinstance(participants,dict) or len(participants)>32 or not isinstance(bindings,dict) or len(bindings)>16:raise Gap('simulation_function_arguments')
    model=next((m for m in functional_models(world,concept) if m['id']==model_id),None)
    if model is None:raise Gap('simulation_function_source_unavailable')
    result={'model':encode(model),'actual_occurrence':False,'committed':False,'execution_assumed':assume_execution,
            'resource_availability':'not_evaluated','status':'underdetermined','questions':[],
            'applicability_assumed':bool(model['inheritance'] and assume_applicability)}
    if not assume_execution:
        result['questions'].append({'reason':'hypothetical_execution_not_selected'});return result
    if model['inheritance'] and not assume_applicability:
        result['questions'].append({'reason':'inherited_function_applicability_unconfirmed',
                                    'classification':encode(model['inheritance']['classification'])});return result
    domains=model['role_domains'];roles=dict(model['operation'].roles);questions=result['questions'];variables={}
    if not set(bindings)<=domains.keys():raise Gap('simulation_function_unknown_role')
    if not model['grounded']:
        if not model['resource_grounded']:questions.append({'reason':'unknown_function_resource','resource':encode(model['resource']),'expected':'entity'})
        for role,d in domains.items():
            if not d['grounded']:questions.append({'reason':'unknown_function_role_domain','role':role,'domain':encode(d['domain']),'expected':d['expected']})
        if not questions:questions.append({'reason':'unresolved_function_grounding'})
        return result
    for role,d in domains.items():
        if role not in bindings:
            if d['required']:questions.append({'reason':'missing_function_role','role':role,'domain':encode(d['domain'])})
            continue
        label=bindings[role]
        if not isinstance(label,str) or label not in participants:raise Gap('simulation_function_missing_participant')
        category=participants[label];category=Ref(category,'kind') if isinstance(category,str) else category
        if not isinstance(category,Ref) or category.sort!='kind' or kind_evidence(world,category,d['domain'].name,world.step)[0] is not True:
            raise Gap('simulation_function_role_type:'+role)
        var=d['variable'];ref=Ref(label)
        if var is not None:
            if var in variables and variables[var]!=ref:raise Gap('simulation_function_role_identity')
            variables[var]=ref
        roles[role]=ref
    if questions:return result
    node=atom(model['operation'].predicate,**roles)
    if not constraints(world,node):result['status']='incompatible';questions.append({'reason':'incompatible_function_roles'});return result
    simulation=simulate_sequence(world,[node],participants=participants,initial=initial)
    result.update(status=simulation['status'],simulation=simulation)
    return result


def profile(world, ref):
    """Inspect evolving meaning from current source evidence, not a cached gloss."""
    from .relational import kind_evidence
    paths=world.type_paths(ref);rows=[];gaps=[]
    for step,node,trace in world.assertions:
        if ref not in references(node) or trace in world.compositions:continue
        row={'input':world.traces[trace].input_id,'trace':trace,'meaning':encode(node)}
        if isinstance(node,Atom) and node.predicate in world.seed['frames']:
            row['rehearsal']=interaction(world,node)
        rows.append(row)
    recovered=[];settled=set()
    for tr,node,leaves,deps in recovered_sources(world):
        settled.add(tr)
        for part in leaves:
            if ref not in references(part):continue
            row={'input':world.traces[tr].input_id,'trace':tr,'meaning':encode(part),
                 'evidence':list(deps),'resolution':'source_graph_recovery'}
            if isinstance(part,Atom) and part.predicate in world.seed['frames']:
                row['rehearsal']=interaction(world,part)
            recovered.append(row)
    from .relational import active_gaps,owned_description_rows,gap_resolved
    from .nominals import grounded_head
    descriptions=[]
    for tr,root in retained_sources(world,world.step):
        for part,deps,_ in owned_description_rows(world,root,(tr,),world.step):
            if ref in references(dict(part.roles)['content']):
                descriptions.append({'input':world.traces[tr].input_id,'meaning':encode(part),'evidence':list(deps)})
    for gap in active_gaps(world):
        if gap['detail'].get('retained_trace') in settled or not gap['detail'].get('retained_trace') and (grounded_head(world,gap) or gap_resolved(world,gap)):continue
        if ref in references(decode(gap['detail'].get('meaning'))):
            gaps.append({'input':gap['input'],'reason':gap['reason'],'detail':gap['detail']})
    gaps.extend({'input':g['input'],'reason':g['reason'],'detail':g['detail']} for _,g in role_conflicts(world) if g['detail']['entity']==ref.name)
    return {'identity':encode(ref),'attested':attestation(world,ref) is not None,
            'types':[{'kind':encode(k),'evidence':list(proof),
                      'status':'supported' if kind_evidence(world,ref,k.name,world.step)[0] is True else 'disputed'} for k,proof in paths.items()],
            'role_requirements':role_requirements(world,ref),
            'source_meanings':rows,'recovered_meanings':recovered,'scoped_descriptions':descriptions,'open_dependencies':gaps,
            'scope':'session-relative','actual_entity':False}


def retained_sources(world, at):
    """A retained source is an attested graph, not a statement of truth."""
    seen=set()
    for gap in world.gaps:
        detail=gap['detail'];trace=detail.get('retained_trace')
        if gap['step']>at or not trace or trace in seen:continue
        t=world.traces.get(trace);meaning=detail.get('meaning')
        if not t or not meaning or t.step!=gap['step'] or t.input_id!=gap['input'] or t.text!=gap['text'] or t.rule!='retained_meaning':continue
        from .grounding import digest
        if 'retained:'+digest(meaning) not in t.interpretation:continue
        seen.add(trace);yield trace,decode(meaning)


def open_operand_sort(value, role, *, instances=True, structured=True, variables=False):
    """The native selector sort of one explicitly owned open operand.

    Entity-bearing controllers and value arguments are different contracts.
    A retained numeric object is usable even while its dimensional meaning is
    open; it cannot become an entity or supply a subject/patient. The legacy
    unstructured observation/model path remains reference-only.
    """
    from .model import Var
    from .reasoning import free_vars
    sorts={'kind','entity'} if instances else {'kind'}
    if isinstance(value,Ref):return value.sort if value.sort in sorts else None
    if isinstance(value,Var):
        allowed=sorts|({'meaning','any'} if structured else set())
        if structured and role=='object':allowed|={'quantity','number','value'}
        return value.sort if variables and value.sort in allowed else None
    if structured and role=='object' and isinstance(value,Number):return 'quantity'
    if structured and isinstance(value,(Atom,Form)) and not free_vars(value):return 'meaning'
    return None


def open_action_parts(node, *, instances=False, structured=False):
    """An unresolved action still owns its explicit native participant roles."""
    if not isinstance(node,Atom) or node.predicate!='unresolved_action':return None
    roles=dict(node.roles);surface=roles.pop('surface',None)
    allowed=({'subject'},{'subject','object'})
    if structured:allowed=(*allowed,{'patient'},{'patient','attachment'})
    if not isinstance(surface,str) or not surface or set(roles) not in allowed:return None
    if (any(open_operand_sort(v,role,instances=instances,structured=structured) is None for role,v in roles.items())
            or len(set(roles.values()))!=len(roles)):return None
    return surface,roles


def open_description_parts(node, *, variables=False):
    """Explicit participants of an open predicate, not a learned sense.

    Actions keep their existing adapter; an unknown property owns its bearer
    without acquiring a dimension, value or effect. Query variables may fill
    participant slots, never the unknown surface or arbitrary metadata.
    """
    if not isinstance(node,Atom):return None
    if node.predicate=='unresolved_action' and not variables:
        return open_action_parts(node,instances=True,structured=True)
    if node.predicate not in {'unresolved_action','unresolved_property'}:return None
    roles=dict(node.roles);surface=roles.pop('surface',None)
    allowed=({'subject'},) if node.predicate=='unresolved_property' else ({'subject'},{'subject','object'},{'patient'},{'patient','attachment'})
    if not isinstance(surface,str) or not surface or set(roles) not in allowed:return None
    return (surface,roles) if all(open_operand_sort(value,role,variables=variables) is not None
                                 for role,value in roles.items()) else None


def guarded_action_view(node, *, instances=False):
    """Expose owned core roles without dropping an unresolved interaction guard.

    This is an active-view adapter, not an admitted action or a lexical alias.
    Extra roles and attachment wrappers remain the exact original context of
    every projected core and consequence. Structured operands remain complete;
    a passive patient remains a patient and never supplies a missing actor.
    """
    from .model import atom
    original=node;path=()
    while isinstance(node,Atom) and node.predicate=='unresolved_fragment':
        fields=dict(node.roles)
        if fields.get('reason') not in {'native_event_attachment_open','event_operand_attachment_open','event_voice_open','passive_method_controller_open'}:return None
        node=fields.get('content');path=(*path,'content')
    if not isinstance(node,Atom) or node.predicate!='unresolved_action':return None
    fields=dict(node.roles)
    owned={'surface','subject','object'} if 'subject' in fields else {'surface','patient','attachment'}
    core=atom('unresolved_action',**{k:v for k,v in fields.items() if k in owned})
    info=open_action_parts(core,instances=instances,structured=True)
    if info is None:return None
    def guard_key(value,address=()):
        # Core morphology is compared separately by the native action
        # matcher. Source offsets and the enclosing interaction's redundant
        # surface are provenance, not different attachment meanings. Keep
        # every actual operand and all still-opaque child surface text.
        if isinstance(value,Atom):
            fields=dict(value.roles);skip={'surface'} if address==path else set()
            from .nominals import pending_semantic_roles
            if pending_semantic_roles(value) is not None:skip|={'start','end'}
            if value.predicate=='unresolved_fragment':
                skip|={'start','end'}
                if fields.get('reason') in {'native_event_attachment_open','event_operand_attachment_open','event_voice_open','passive_method_controller_open'}:skip.add('surface')
            return ('atom',value.predicate,tuple((k,guard_key(v,(*address,k))) for k,v in value.roles if k not in skip))
        if isinstance(value,Form):
            return ('form',value.op,tuple(guard_key(v,(*address,i)) for i,v in enumerate(value.args)),value.var,guard_key(value.domain,(*address,'@domain')))
        return value
    guarded=original!=core or any(isinstance(v,(Atom,Form)) for v in info[1].values()) or 'patient' in info[1]
    return {'core':core,'action':info,'context_guard':original if guarded else None,
            'context_guard_key':guard_key(original) if guarded else None,
            'role_addresses':{role:(*path,role) for role in info[1]}}


class _ConditionalOperand(tuple):
    """Immutable construction ownership survives isolated decoder forks."""
    def __deepcopy__(self,memo):return self


def _conditional_reference_paths(node,path=()):
    if isinstance(node,Ref) and node.sort=='kind':yield path,node
    elif isinstance(node,Atom):
        for role,value in node.roles:yield from _conditional_reference_paths(value,(*path,role))
    elif isinstance(node,Form):
        for i,value in enumerate(node.args):yield from _conditional_reference_paths(value,(*path,i))
        yield from _conditional_reference_paths(node.domain,(*path,'@domain'))


def _conditional_kind_literal(world,result,path):
    """A declared native kind slot owns a label, not a new participant."""
    from .model import Var
    node=result
    for step in path[:-1]:
        if isinstance(node,Atom) and isinstance(step,str):node=dict(node.roles).get(step)
        elif isinstance(node,Form) and type(step) is int:node=node.args[step]
        elif isinstance(node,Form) and step=='@domain':node=node.domain
        else:return False
    return bool(path) and (
        isinstance(node,Atom) and path[-1] in world.seed['frames'].get(node.predicate,{}).get('kind_roles',())
        or isinstance(node,Form) and node.op in {'forall','exists'} and isinstance(node.var,Var)
           and path[-1]=='@domain' and isinstance(node.domain,Ref) and node.domain.sort=='kind')


def record_conditional_operands(world,guard,result,owners):
    """Compile source NP ownership to immutable native consequence paths.

    Object identity is used only during construction to distinguish equal
    kind-valued occurrences. The durable receipt uses native paths and values,
    bound to the exact normalized conditional root, never Python identities.
    """
    import json
    from .grounding import digest
    guard,result=world.normalize(guard),world.normalize(result)
    rows=[]
    for path,ref in _conditional_reference_paths(result):
        mode=next((mode for value,mode in reversed(owners) if value is ref),'open')
        rows.append((path,mode,encode(ref)))
    world.interpretation_refs.append('conditional_operands:'+json.dumps(
        [digest(Form('if',(guard,result))),rows],separators=(',',':')))


def conditional_result_ownership(world,guard,result,interpretation,*,provisional=False,at=None):
    """Return exact bindings and fixed, independently owned result constants.

    Native kind-role labels remain fixed even when their category is unknown;
    such a literal does not establish entity or type evidence for its label.
    """
    import json
    from .grounding import digest
    from .relational import kind_evidence
    guard,result=world.normalize(guard),world.normalize(result)
    wanted=digest(Form('if',(guard,result)));receipt=None;has_receipt=False
    for marker in interpretation:
        if not isinstance(marker,str) or not marker.startswith('conditional_operands:'):continue
        has_receipt=True
        try:root,rows=json.loads(marker[len('conditional_operands:'):])
        except (ValueError,TypeError):continue
        if root==wanted:receipt=rows
    expected=dict(_conditional_reference_paths(result));bound=[];constants=[];deps=[]
    if receipt is None:
        if has_receipt:return None
        # Older independently retained sources already carry explicit binding
        # receipts. Do not infer constant ownership for those old records.
        if any('conditional_participant:'+ref.name not in interpretation for ref in expected.values()):return None
        return {'bindings':tuple(expected),'constants':(),'dependencies':()}
    owned={}
    try:
        for path,mode,value in receipt:
            path=tuple(path)
            if path not in expected or decode(value)!=expected[path] or path in owned:return None
            owned[path]=mode
    except (TypeError,ValueError,KeyError):return None
    if set(owned)!=set(expected):return None
    participants=set(references(guard))
    for path,ref in expected.items():
        if owned[path]=='bound' and ref in participants:bound.append(path)
        elif owned[path]=='constant' and provisional:
            status,proof=kind_evidence(world,ref,'entity',world.step if at is None else at)
            if status is not True and not (status is None and _conditional_kind_literal(world,result,path)):return None
            constants.append(path);deps.extend(proof)
        else:return None
    return {'bindings':tuple(bound),'constants':tuple(constants),'dependencies':tuple(dict.fromkeys(deps))}


def _conditional_result_shape(world,node,depth=0):
    """Retain native consequence constructors without opening their scopes."""
    from .model import Var
    from .reasoning import _literal
    from .native_contracts import operator_shape
    if depth>32:return False
    literal=_literal(node)
    if literal is not None:
        core=literal[0]
        return operator_shape(world,core)['valid'] or open_description_parts(core,variables=True) is not None
    if not isinstance(node,Form):return False
    if node.op in {'forall','exists'}:
        return (len(node.args)==1 and isinstance(node.var,Var)
                and isinstance(node.domain,Ref) and node.domain.sort=='kind'
                and _conditional_result_shape(world,node.args[0],depth+1))
    # Form validates the native constructor/arity. Validate its owned leaves
    # while retaining the complete modal, temporal or negative envelope.
    return all(_conditional_result_shape(world,part,depth+1) for part in node.args)


def owned_conditional_record(world,raw,interpretation):
    """Keep an open property rule in the native conditional lifecycle.

    The guard is an owned symbolic property, not a registered native operator
    or a lexical definition. Explicit universal domains remain requirements;
    they never supply a witness or the type evidence for their own application.
    A later lexical lesson may refine that same guard to a known native atom.
    """
    from .model import Var
    from .reasoning import free_vars,_literal
    from .native_contracts import operator_shape
    if not isinstance(raw,Form) or raw.op not in {'if','forall'}:return None
    node=raw;binders=[]
    while isinstance(node,Form) and node.op=='forall':
        if (len(node.args)!=1 or not isinstance(node.var,Var)
                or not isinstance(node.domain,Ref) or node.domain.sort!='kind'
                or node.var in {var for var,_ in binders}):return None
        binders.append((node.var,node.domain));node=node.args[0]
    if not isinstance(node,Form) or node.op!='if' or len(node.args)!=2:return None
    guard,result=map(world.normalize,node.args)
    literal=_literal(guard);core=literal[0] if literal is not None else None
    property_guard=(isinstance(core,Atom) and (
        core.predicate=='unresolved_property' and open_description_parts(core,variables=True) is not None
        or core.predicate=='state' and operator_shape(world,core)['valid']))
    # A learned property keeps the same bearer adapter after its guard becomes
    # a native state. Other unbound native rules keep their established path.
    if not property_guard and not (binders and isinstance(core,Atom) and operator_shape(world,core)['valid']):return None
    if free_vars(raw) or not constraints(world,raw):return None
    variables={var for var,_ in binders};participants=free_vars(guard)
    if participants!=variables or not free_vars(result)<=participants:return None
    if not _conditional_result_shape(world,result):return None
    ownership=conditional_result_ownership(world,guard,result,interpretation,provisional=True)
    if ownership is None:return None
    return {'guard':guard,'result':result,'binders':tuple(binders),'property_guard':property_guard,
            'result_bindings':ownership['bindings'],'result_constants':ownership['constants'],
            'ownership_dependencies':ownership['dependencies']}


def property_condition_match(world,pattern,actual,*,provisional_identity=False,nominal_world=None):
    """Match one property's bearer without confusing it with an action.

    A different kind needs independent domain evidence. Unknown compatibility
    retains a conditional application and an explicit native type requirement;
    known incompatibility cannot transfer the consequence.
    """
    from .model import atom
    from .reasoning import match,_literal
    from .native_contracts import operator_shape
    wanted,observed=_literal(pattern),_literal(actual)
    if wanted is None or observed is None or wanted[1]!=observed[1]:return None
    pattern,actual=wanted[0],observed[0]
    if pattern.predicate!=actual.predicate:return None
    if pattern.predicate=='unresolved_property':
        left=open_description_parts(pattern,variables=True);right=open_description_parts(actual)
    elif pattern.predicate=='state' and operator_shape(world,pattern)['valid'] and operator_shape(world,actual)['valid']:
        before,after=dict(pattern.roles),dict(actual.roles)
        subject,observed=before.pop('subject'),after.pop('subject')
        if before!=after:return None
        left=('state',{'subject':subject});right=('state',{'subject':observed})
    else:return None
    if not left or not right or left[0]!=right[0]:return None
    exact=match(pattern,actual)
    if exact is not None:return exact,{},'exact_property_guard',(),()
    fit=match_action_bindings(world,right[0],right[1],{'surface':left[0],'roles':left[1]},
                             subtypes=True,provisional_identity=provisional_identity,nominal_world=nominal_world)
    if fit is not None:
        _,evidence,mapping=fit
        return mapping,evidence,'property_shared_bearer',(),()
    expected=left[1]['subject'];observed=right[1]['subject']
    if not isinstance(expected,Ref) or expected.sort!='kind':return None
    status,proof=action_operand_evidence(world,observed,expected.name,world.step,provisional_identity=provisional_identity)
    if status is not None:return None
    requirement=atom('isa',subject=observed,kind=expected)
    obligation={'role':'subject','operand':observed,'expected':expected.name,'status':'unknown'}
    return {expected:observed},{'subject':proof},'property_domain_pending',(requirement,),(obligation,)


def action_rule_parts(node, *, provisional=False):
    """An open action identity and an explicitly stated consequence.

    This is not a definition of the complete action. Exact role/category
    identity is required; do not collapse homonyms, bind missing arguments,
    or infer effects from temporal association, purpose or co-occurrence.
    """
    from .language import unresolved
    if not isinstance(node,Form) or node.op!='if':return None
    guard,result=node.args
    view=guarded_action_view(guard) if provisional else None
    parts=view['action'] if view is not None else open_action_parts(guard)
    if parts is None:return None
    if unresolved(result):
        # Unknown but independently owned symbolic consequences are usable
        # operands in the active world. They are not known states or effects.
        if not provisional:return None
        body=result.args[0] if isinstance(result,Form) and result.op=='not' else result
        if not isinstance(body,Atom):return None
        if body.predicate=='unresolved_action':
            if guarded_action_view(body) is None:return None
        elif body.predicate=='unresolved_property':
            fields=dict(body.roles)
            if set(fields)!={'surface','subject'} or not isinstance(fields['surface'],str) or not isinstance(fields['subject'],Ref):return None
        else:return None
    _,roles=parts
    # Keep the result within the original participant roles, not an unbound
    # third entity or a quantifier whose witness would be fabricated.
    if not provisional and not set(references(result))<=set(roles.values()):return None
    if provisional and any(isinstance(v,Ref) and v.sort=='entity' for a in atoms(result) for _,v in a.roles):return None
    # A single consequence has one explicit bearer reference. Separate
    # source rules may accumulate effects; do not conflate a second
    # indefinite noun in a conjunction with the first definite participant.
    if not isinstance(result,Atom) and not (isinstance(result,Form) and result.op=='not' and isinstance(result.args[0],Atom) and result.args[0].predicate in ({'state','unresolved_property','unresolved_action'} if provisional else {'state'})):return None
    return guard,result


def action_rule_record(world, tr, raw, at=None, *, provisional=False):
    """One explicitly conditional action model, with its original role owners.

    In the active descriptive situation an unknown category is an open
    obligation, not a reason to discard the model. This does not change the
    stricter reviewed/simulation extraction path. No execution takes place.
    """
    from .transitions import state_rows, state_value, result_assignments
    from .relational import kind_evidence, description_report
    from .reasoning import free_vars
    from .world import Gap
    at=world.step if at is None else at
    parts=action_rule_parts(raw,provisional=provisional)
    if parts is None or free_vars(raw) or not constraints(world,raw):return None
    guard,result=parts
    view=guarded_action_view(guard) if provisional else None
    if view is not None:surface,roles=view['action']
    else:roles=dict(guard.roles);surface=roles.pop('surface')
    deps=[tr];obligations=[]
    # Source-local participant identity, not a similar category label, owns
    # a consequence. This check preserves scope rather than certifying truth.
    ownership=conditional_result_ownership(world,guard,result,world.traces[tr].interpretation,provisional=provisional,at=at)
    if ownership is None:return None
    deps.extend(ownership['dependencies'])
    for role,ref in roles.items():
        expected='quantity' if isinstance(ref,Number) else 'entity'
        status,proof=(None,()) if provisional and role=='attachment' else action_operand_evidence(world,ref,expected,at) if provisional else kind_evidence(world,ref,expected,at)
        if status is False or status is None and not provisional:return None
        if status is None:obligations.append({'role':role,'operand':ref,'expected':expected,'status':'unknown'})
        deps.extend(proof)
    state,proof,gaps=description_report(world,result,at)
    if state is False or state is None and not provisional:return None
    deps.extend(proof);obligations.extend(gaps)
    rows=result_assignments(world.seed['frames'].get(result.predicate,{}),dict(result.roles)) if isinstance(result,Atom) else None
    mode='transition'
    if rows is None:rows=state_rows(result);mode='inference'
    if rows is None and provisional:
        # Keep the explicit symbolic consequence, without claiming a state
        # assignment for an unknown property, action or relational meaning.
        body=result.args[0] if isinstance(result,Form) and result.op=='not' else result
        if isinstance(body,Atom) and (body.predicate in {'unresolved_property','unresolved_action'} or body.predicate!='state' and body.predicate in world.seed['frames']):
            rows=();mode='symbolic'
    participants=set(roles.values()) | (set(references(guard)) if provisional else set())
    if rows is None or not rows and mode!='symbolic' or len(rows)>32 or any(r not in participants for r,_,_ in rows):return None
    try:rows=tuple((r,slot,state_value(world.seed,slot,v)) for r,slot,v in rows)
    except (Gap,ValueError,TypeError,ArithmeticError):return None
    if len({(r,slot) for r,slot,_ in rows})!=len(rows):return None
    record={'id':tr,'guard':guard,'result':result,'meaning':raw,'surface':surface,'roles':roles,'mode':mode,'rows':rows,'dependencies':tuple(dict.fromkeys(deps)),
            'result_bindings':ownership['bindings'],'result_constants':ownership['constants']}
    if provisional:
        record.update(status='tentative',obligations=obligations)
        if view is not None:record.update(guard_context=view['context_guard'],guard_context_key=view['context_guard_key'])
    return record


def action_rules(world, at=None):
    """Auditable conditional evidence over exact, still-open action handles."""
    at=world.step if at is None else at
    for tr,raw in retained_sources(world,at):
        record=action_rule_record(world,tr,raw,at)
        if record is not None:yield record


def action_operand_evidence(world,value,expected,at,*,provisional_identity=False):
    """Type a retained operand through its declared native return contract.

    A known head can license conditional model applicability without asserting
    its attached location/restriction or using the expected role as evidence.
    """
    from .relational import contract,kind_evidence,result_evidence,report
    spec=contract(world,value)
    if spec:
        status,proof,_=report(world,value,at)
        if status is False:return False,proof
        result,deps=result_evidence(world,spec,dict(value.roles),expected,at)
        return result,tuple(dict.fromkeys((*proof,*deps)))
    return kind_evidence(world,value,expected,at,provisional_identity=provisional_identity)


def match_action_bindings(world,surface,categories,model,*,subtypes=False,variants=False,morphology=False,provisional_identity=False,nominal_world=None):
    """Native participant matching with shared bindings inside descriptions."""
    form_match='exact_surface' if model['surface']==surface else related_action_forms(surface,model['surface'],extended=morphology) if variants else None
    if not form_match or set(model['roles'])!=set(categories):return None
    from .nominals import is_pending,pending_semantic_roles
    evidence={};mapping={};settlements={};nominal_graph=None
    nominal_world=world if nominal_world is None else nominal_world
    def settled(value):
        nonlocal nominal_graph
        if value not in settlements:
            if nominal_graph is None:nominal_graph=nominal_world.kind_edges()
            selected,proof,_=settle_nominals(nominal_world,value,nominal_graph,nominal_world.step)
            settlements[value]=(selected,proof)
        return settlements[value]
    def bind(expected,actual,proof,depth=0):
        if depth>16:return False
        if is_pending(expected) or is_pending(actual):
            if is_pending(expected) and is_pending(actual):
                # Exact open meaning stays useful without settling its head.
                roles=pending_semantic_roles(expected)
                return roles is not None and roles==pending_semantic_roles(actual)
            pending=expected if is_pending(expected) else actual
            other=actual if is_pending(expected) else expected
            if not isinstance(other,Ref) or pending_semantic_roles(pending) is None:return False
            # Reading order can leave one occurrence open and the other
            # closed. Bridge only through independent nominal settlement,
            # carrying its evidence into this exact model application.
            selected,deps=settled(pending)
            if selected is None:return False
            proof.extend(deps)
            return bind(selected if is_pending(expected) else expected,
                        actual if is_pending(expected) else selected,proof,depth+1)
        if isinstance(expected,Ref):
            if expected in mapping:return mapping[expected]==actual
            if expected!=actual:
                if not subtypes or expected.sort!='kind':return False
                state,deps=action_operand_evidence(world,actual,expected.name,world.step,provisional_identity=provisional_identity)
                if state is not True:return False
                proof.extend(deps)
            mapping[expected]=actual
            return True
        if isinstance(expected,Atom):
            if not isinstance(actual,Atom) or expected.predicate!=actual.predicate:return False
            left,right=dict(expected.roles),dict(actual.roles)
            return set(left)==set(right) and all(bind(v,right[k],proof,depth+1) for k,v in left.items())
        if isinstance(expected,Form):
            # Bindings never escape a nominal quantifier or merge alternatives.
            if expected.var is not None:return expected==actual
            return (isinstance(actual,Form) and actual.var is None and expected.op==actual.op and len(expected.args)==len(actual.args)
                    and bind(expected.domain,actual.domain,proof,depth+1)
                    and all(bind(a,b,proof,depth+1) for a,b in zip(expected.args,actual.args)))
        return expected==actual
    for role,expected in model['roles'].items():
        proof=[]
        if not bind(expected,categories[role],proof):return None
        evidence[role]=tuple(dict.fromkeys(proof))
    return form_match,evidence,mapping


def match_action_model(world, surface, categories, model, *, subtypes=False, variants=False, morphology=False, provisional_identity=False):
    """Pure source-model applicability. A match is a shared-sense hypothesis.

    The same matcher is used by explicit simulation and active comprehension.
    Identity matches need no classification proof; transfer to another type
    needs independent category evidence. No inferred alias or state write.
    """
    fit=match_action_bindings(world,surface,categories,model,subtypes=subtypes,variants=variants,
            morphology=morphology,provisional_identity=provisional_identity)
    return fit[:2] if fit is not None else None


def native_condition_match(world,pattern,actual,*,provisional_identity=False,nominal_world=None):
    """Match one native conditional premise using the shared role matcher.

    A registered predicate is already known; no lexical surface substitution
    is needed. Category transfer still requires independent type evidence and
    keeps complete native operands in the shared participant substitution.
    """
    from .reasoning import match,_literal
    from .native_contracts import operator_shape
    exact=match(pattern,actual)
    if exact is not None:return exact,{},'exact_native_guard'
    wanted,observed=_literal(pattern),_literal(actual)
    if wanted is None or observed is None or wanted[1]!=observed[1]:return None
    pattern,actual=wanted[0],observed[0]
    if (not isinstance(pattern,Atom) or not isinstance(actual,Atom)
            or pattern.predicate!=actual.predicate
            or not operator_shape(world,pattern)['valid'] or not operator_shape(world,actual)['valid']):return None
    fit=match_action_bindings(world,actual.predicate,dict(actual.roles),
                             {'surface':pattern.predicate,'roles':dict(pattern.roles)},
                             subtypes=True,provisional_identity=provisional_identity,nominal_world=nominal_world)
    if fit is None:return None
    _,evidence,mapping=fit
    return mapping,evidence,'native_shared_roles'


def bind_action_participants(node,mapping):
    """Substitute only the already owned native participant references."""
    from .model import atom
    if isinstance(node,Ref):return mapping.get(node,node)
    if isinstance(node,Atom):return atom(node.predicate,**{k:bind_action_participants(v,mapping) for k,v in node.roles})
    if isinstance(node,Form):return Form(node.op,tuple(bind_action_participants(v,mapping) for v in node.args),node.var,bind_action_participants(node.domain,mapping))
    return node


def bind_action_result(model,mapping):
    """Substitute bound result occurrences without rewriting kind constants."""
    from .model import atom
    if 'result_bindings' not in model:return bind_action_participants(model['result'],mapping)
    paths=set(model['result_bindings'])
    def visit(node,path=()):
        if isinstance(node,Ref):return mapping.get(node,node) if path in paths else node
        if isinstance(node,Atom):return atom(node.predicate,**{k:visit(v,(*path,k)) for k,v in node.roles})
        if isinstance(node,Form):return Form(node.op,tuple(visit(v,(*path,i)) for i,v in enumerate(node.args)),node.var,visit(node.domain,(*path,'@domain')))
        return node
    return visit(model['result'])


def action_model_profile(world, surface):
    """Discover accumulated consequence models and compatible native effects.

    A matching footprint is evidence for a question, not equivalence or
    authorization to execute the candidate's other effects and guards.
    """
    from .grounding import contract_action_options
    from .audit import verify_transitions
    from .world import Gap
    if not verify_transitions(world)['valid']:raise Gap('action_model_source_audit_failed')
    groups={}
    for m in action_rules(world):
        if m['surface']==surface:groups.setdefault(tuple(sorted(m['roles'].items())),[]).append(m)
    out=[]
    for key,models in groups.items():
        roles=dict(key);role_for={v:k for k,v in key};writes={};outcomes={}
        for m in models:
            for ref,slot,value in m['rows']:
                address=(role_for[ref],slot);outcomes.setdefault(address,set()).add(value)
                if m['mode']=='transition':writes.setdefault(address,set()).add(value)
        candidates=[]
        disputed=any(len(v)>1 for v in outcomes.values())
        if writes and not disputed:
            required={(r,s,next(iter(v))) for (r,s),v in writes.items()}
            for frame,options in (contract_action_options(world,roles) or {}).items():
                spec=world.seed['frames'][frame]
                effects=spec.get('effects',())
                literals={(r,s,v) for r,s,v in effects if type(v) is bool}
                if not spec.get('stative') and required<=literals and any(o['all_roles_compatible'] for o in options):
                    candidates.append({'frame':frame,'meaning':spec['forms'][0],
                        'exact_literal_effect_match':len(effects)==len(required),
                        'native_guards':spec.get('guards',[])})
        out.append({'surface':surface,'roles':encode(roles),'status':'disputed' if disputed else 'partially_grounded',
                    'models':[{'id':m['id'],'meaning':encode(m['meaning']),'mode':m['mode'],'outcomes':encode(m['rows']),
                               'source_trace':world.explain_trace(m['dependencies'])} for m in models],
                    'candidate_contracts':candidates,'lexically_resolved':False,
                    'scope':'exact role categories; shared sense across sources is a hypothesis'})
    return out+observational_models(world,surface)


def related_action_forms(left,right,*,extended=False):
    """Graded lexical relatedness proposes a sense; it installs no lesson."""
    from .acquisition import regular_forms
    if left==right:return 'exact_surface'
    def bases(word):
        possible={word,word[:-1],word[:-2],word[:-3]+'y'}
        return {b for b in possible if b and b.isalpha() and word in {f for f,_ in regular_forms(b)}}
    regular=bases(left)&bases(right)
    if len(regular)==1:return 'regular_form_candidate'
    # More permissive inflection *hypotheses*, never lexical aliases. Do
    # not extend the reviewed regular_forms() acquisition contract, and do
    # not select one shared base when several are possible.
    if extended:
        from .operation_roles import surface_bases
        matches=surface_bases(left)&surface_bases(right)
        if len(matches)==1:return 'inflection_candidate'
    from .lexical_reconciliation import rank_labels
    candidates=rank_labels(left,[right],limit=1,verbs=True)
    if not candidates:return None
    return ('spelling_form_candidate' if candidates[0]['approximate']
            else 'regular_form_candidate')


def behavior_comparisons(world,surface,*,rules=None):
    """Compare explicit source expectations with bounded observation windows.

    This is a comparison of retained reports, not a verified occurrence or
    causal identification. No mutation, alias, or state assignment is made.
    """
    from .acquisition import observation_samples
    from .audit import verify_transitions
    from .world import Gap
    rules=list(action_rules(world)) if rules is None else rules
    relevant=[(m,related_action_forms(surface,m['surface'])) for m in rules]
    relevant=[(m,link) for m,link in relevant if link]
    if not relevant:return []
    if not verify_transitions(world)['valid']:raise Gap('action_model_source_audit_failed')
    out=[]
    for sample in observation_samples(world,surface):
        if sample['ambiguous_window']:continue
        matches=[(m,link) for m,link in relevant if m['roles']==sample['types']]
        if not matches:continue
        expected={}
        for m,link in matches:
            for ref,slot,value in m['rows']:
                role=next(k for k,v in m['roles'].items() if v==ref)
                expected.setdefault((role,slot),{}).setdefault(value,[]).append(m['id'])
        checks=[];states=set()
        for (role,slot),values in sorted(expected.items()):
            observed=sample['rows'].get((role,slot));status='needs_observation'
            if len(values)>1:status='disputed_sources'
            elif observed is not None:status='consistent' if observed[1] in values else 'discrepancy'
            states.add(status)
            checks.append({'role':role,'dimension':slot,'expected':[{'value':encode(v),'sources':ids} for v,ids in values.items()],
                           'before':encode(observed[0]) if observed else None,'after':encode(observed[1]) if observed else None,
                           'observation_traces':list(observed[2]+observed[3]) if observed else [],'status':status})
        status=next(s for s in ('disputed_sources','discrepancy','needs_observation','consistent') if s in states)
        out.append({'surface':surface,'input':world.traces[sample['trace']].input_id,'report_trace':sample['trace'],
                    'status':status,'roles':encode(sample['types']),'checks':checks,
                    'source_forms':sorted({m['surface'] for m,_ in matches}),
                    'form_scope':'regular_form_candidate' if any(link!='exact_surface' for _,link in matches) else 'exact_surface',
                    'source_trace':world.explain_trace(tuple(dict.fromkeys(t for m,_ in matches for t in m['dependencies']))),
                    'actual_occurrence_verified':False,'causal_law':False,'committed':False})
    return out


def retainable(world, node, at=None):
    """Restrict recovery to conceptual descriptions, never historical effects.

    Quantified variables remain bound; no actual instance or occurrence may be
    manufactured or replayed out of chronological order.
    """
    from .reasoning import free_vars
    if world.chronological and action_rule_parts(node) is None:return observation_roles(world,node,world.step if at is None else at) is not None
    if free_vars(node):return False
    def safe(n):
        if isinstance(n,Ref):return n.sort not in {'entity','event','agent','situation'}
        if isinstance(n,Atom):
            roles=dict(n.roles)
            return (n.predicate not in {'inquiry','goal','occurred'}
                    and (n.predicate!='designation' or attached)
                    and not (n.predicate=='qualified' and roles.get('occurrence'))
                    and all(safe(v) for v in roles.values()))
        if isinstance(n,Form):return n.op not in {'past','request','question'} and all(safe(v) for v in n.args) and safe(n.domain)
        return True
    predicates={a.predicate for a in atoms(node)}
    nominal='unresolved_nominal' in predicates and not predicates.intersection({'unresolved_action','unresolved_fragment','unresolved_property'})
    # Retain a scoped participant graph even when its governing action is
    # unknown. Recovery cannot promote that action; only licensed descriptions
    # of its operands may be projected until the missing relation is resolved.
    attached='unresolved_action' in predicates and bool(predicates.intersection({'participant_description','located'})) and not predicates.intersection({'unresolved_fragment','unresolved_property'})
    # An explicitly conditional description can establish a consequence even
    # while its triggering interaction is lexically unknown. Retain only the
    # original scoped graph; do not project the trigger as an asserted fact.
    conditional=action_rule_parts(node) is not None
    return safe(node) and (nominal or attached or conditional)


def settle_nominals(world, node, graph, at, *, partial=False):
    """Resolve exact concept handles using positive source/seed type paths.

    Candidate head metadata alone can never license a replacement. Rebuild
    only native operands; preserve every scope and binder in the original tree.
    A partial view keeps unrelated open roles instead of requiring closure.
    """
    from .nominals import is_pending, pending_compatibility, specialization
    from .model import atom
    deps=[];specializations=[]
    def visit(n):
        if is_pending(n):
            if pending_compatibility(n,'entity') is False:return n
            r=dict(n.roles);identity=r['identity'];head=r['head']
            paths=world.type_paths(identity,at,graph);proof=paths.get(head)
            if not proof:
                composed=specialization(world,identity.name,graph=graph,at=at)
                if composed:
                    sub,parent,evidence=composed
                    if parent==head:
                        proof=evidence;specializations.append((identity,sub,evidence))
            if not proof:return n
            known={identity,head,*paths}
            if not paths.get(head) and composed:
                known.update({sub,*world.type_paths(sub,at,graph)})
            for step,claim,_ in world.assertions:
                if step>at or not isinstance(claim,Form) or claim.op!='not':continue
                neg=claim.args[0]
                if isinstance(neg,Atom) and neg.predicate=='isa':
                    roles=dict(neg.roles)
                    if roles.get('subject') in known and roles.get('kind') in known:return n
            names={k.name for k in known}
            if any(a in names and b in names for a,b in world.seed['disjoint']):return n
            deps.extend(proof);return identity
        if isinstance(n,Atom):return atom(n.predicate,**{k:visit(v) for k,v in n.roles})
        if isinstance(n,Form):return Form(n.op,tuple(visit(v) for v in n.args),n.var,visit(n.domain))
        return n
    resolved=visit(node)
    from .language import unresolved
    if not partial and unresolved(resolved):return None,(),()
    return resolved,tuple(dict.fromkeys(deps)),tuple(specializations)


def classification_closure(world, at, graph):
    """Monotone, bounded closure over retained *explicit* kind classifications.

    No assumption of synonymy, no inference from frame requirements, and no
    projection of a taxonomy out of nonasserting scopes.
    """
    sources=list(retained_sources(world,at))
    if not sources:return
    def exact_classification(n):
        while isinstance(n,Atom) and n.predicate=='qualified':
            r=dict(n.roles)
            if set(r)!={'content','occurrence'} or r['occurrence']:return None
            n=r['content']
        if isinstance(n,Atom) and n.predicate=='isa':return n
        return None
    candidates=[(tr,n) for tr,raw in sources if (n:=exact_classification(raw)) is not None]
    # A recovered classification may resolve a different retained concept on
    # the next pass. Each new edge consumes finite source evidence.
    for _ in range(len(sources)+1):
        changed=False
        for tr,raw in sources:
            for term in atoms(raw):
                if term.predicate!='unresolved_nominal':continue
                # Resolve the nominal independently of its parent; evidence
                # of subtype composition is lexical/conceptual, not an event.
                _,_,specs=settle_nominals(world,term,graph,at)
                for identity,narrower,evidence in specs:
                    edge=(narrower,tuple(dict.fromkeys((tr,*evidence))))
                    if not any(p==narrower for p,_ in graph.get(identity,())):
                        graph.setdefault(identity,[]).append(edge);changed=True
        for tr,raw in candidates:
            node,deps,specs=settle_nominals(world,raw,graph,at)
            if node is None:continue
            r=dict(node.roles);sub=r.get('subject');parent=r.get('kind')
            if not all(isinstance(v,Ref) and v.sort=='kind' for v in (sub,parent)) or sub==parent:continue
            if sub in world.type_paths(parent,at,graph):continue
            for identity,narrower,evidence in specs:
                edge=(narrower,tuple(dict.fromkeys((tr,*evidence))))
                if edge not in graph.setdefault(identity,[]):graph[identity].append(edge);changed=True
            edge=(parent,tuple(dict.fromkeys((tr,*deps))))
            if not any(p==parent for p,_ in graph.get(sub,())):graph.setdefault(sub,[]).append(edge);changed=True
        if not changed:break



def binding_roles(world,node,step):
    """Native typed operands of a finite frontier, including scoped frames.

    This profile deliberately excludes fresh witnesses, quantifiers and nested
    effect-valued frame arguments. Scope itself is preserved, never projected
    into its children by this function.
    """
    from .reasoning import free_vars
    from .transitions import role_types,role_shape
    def references(n):
        if isinstance(n,Ref):
            if n.sort=='entity':
                e=world.entities.get(n)
                if not e or e.provisional or world.traces[e.introduction].step>=step:return False
            return n.sort not in {'event','situation'}
        if isinstance(n,Atom):return all(references(v) for _,v in n.roles)
        if isinstance(n,Form):return n.var is None and all(references(v) for v in n.args) and references(n.domain)
        return True
    if free_vars(node) or not references(node):return None
    result=[]
    for a in atoms(node):
        spec=world.seed['frames'].get(a.predicate)
        if not spec:continue
        roles=dict(a.roles);types=role_types(spec)
        if (not role_shape(spec,roles) or any(roles[x]==roles[y] for x,y in spec.get('distinct',()) if x in roles and y in roles)
                or any(r not in types or not isinstance(v,Ref) or v.sort!='entity' for r,v in roles.items())):return None
        result.extend((v,types[r]) for r,v in roles.items())
    return tuple(dict.fromkeys(result)) or None


def binding_alternatives(world,detail,step):
    """Validate the original finite substitution frontier and complete roots.

    The local graph where binding failed is not necessarily the source root.
    Every stored root must contain the exact instantiated local graph; no new
    witness, unenumerated binding, or scope erasure can license recovery.
    """
    from .reasoning import free_vars,substitute,semantic_key
    from .grounding import digest
    if type(detail.get('occurrence')) is not bool or detail.get('exhausted') is not False or detail.get('resolution_status')!='ambiguous':return ()
    raw=decode(detail.get('meaning'));alternatives=detail.get('alternatives',[]);domains=detail.get('domains',[])
    if not isinstance(raw,(Atom,Form)) or not 2<=len(alternatives)<=64 or not 1<=len(domains)<=8:return ()
    if digest({k:detail[k] for k in ('meaning','domains','input')})!=detail.get('target'):return ()
    choices={}
    for d in domains:
        v=decode(d['variable']);rows={}
        for item in d['domain']:
            ref=decode(item['ref']);ent=world.entities.get(ref)
            if not ent or ent.provisional or ent.introduction!=item['introduced_by'] or world.traces[ent.introduction].step>=step:return ()
            rows[ref.name]=ref
        choices[v]=rows
    if free_vars(raw)!=set(choices):return ()
    roots=detail.get('source_roots')
    if roots is not None and (not isinstance(roots,list) or len(roots)!=len(alternatives)):return ()
    def contains(root,node):
        if root==node:return True
        if isinstance(root,Atom):return any(contains(v,node) for _,v in root.roles)
        if isinstance(root,Form):return any(contains(v,node) for v in root.args) or contains(root.domain,node)
        return False
    seen=set();out=[]
    for index,item in enumerate(alternatives):
        bindings=item['bindings']
        if set(bindings)!={v.name for v in choices}:return ()
        if any(bindings[v.name] not in rows for v,rows in choices.items()):return ()
        node=decode(item['meaning'])
        if substitute(raw,{v:rows[bindings[v.name]] for v,rows in choices.items()})!=node or not binding_roles(world,node,step):return ()
        root=decode(roots[index]['meaning']) if roots is not None else node
        if not contains(root,node) or not binding_roles(world,root,step):return ()
        if roots is not None and detail.get('native_root') is True:
            # Direct receipts must preserve the exact substituted root, not
            # merely contain it somewhere in a different enclosing scope.
            from .situations import qualified
            if type(detail.get('query_root')) is not bool:return ()
            expected=Form('question',(node,)) if detail['query_root'] else qualified(node,True) if detail['occurrence'] else node
            if root!=expected or detail['query_root'] and roots[index].get('projectable'):return ()
        if roots is not None and (type(roots[index].get('projectable')) is not bool or roots[index]['projectable'] and (world.chronological or detail['occurrence'])):return ()
        key=semantic_key(root)
        if key in seen:return ()
        seen.add(key);out.append(root)
    return tuple(out)


def retain_binding(world,detail,text,record=None,*,decoded_trial=None):
    from .grounding import digest
    from .language import Grounder,unresolved
    from .world import Gap
    nodes=binding_alternatives(world,detail,world.step)
    record=record or {}
    # The direct frontier already contains the whole native root. The
    # legacy local failure path still needs speculative source re-decoding.
    direct=detail.get('native_root') is True
    query=detail.get('query_root',text.endswith('?')) if direct else text.endswith('?')
    if not nodes or len(nodes)>(64 if direct else 8):return detail
    if direct and (decoded_trial is None or decoded_trial.entities.keys()!=world.entities.keys()
                   or decoded_trial.claims!=world.claims or decoded_trial.events!=world.events
                   or decoded_trial.history!=world.history):return detail
    roots=[]
    for item,node in zip(detail['alternatives'],nodes):
        trial=world.fork();trial.holes.clear();trial.interpretation_refs=[]
        trial.decoding_observer=None
        if direct:
            resolved,occ=node,detail['occurrence']
        else:
            trial.confirmations[detail['target']]=item['bindings']
            try:
                for field in ('speaker','addressee'):
                    name=record.get(field)
                    setattr(trial,field,trial.introduce(name,'person',named=True,attributed=True,text=text) if name else None)
                resolved,occ=Grounder(trial).decode(text,query=query)
            except Gap:return detail
        if trial.entities.keys()!=world.entities.keys() or trial.claims!=world.claims or trial.events!=world.events or trial.history!=world.history:return detail
        # Query and completed occurrence roots are computationally retained,
        # never asserted via this retrospective description pathway.
        if query:resolved=Form('question',(resolved,))
        elif occ:
            from .situations import qualified
            resolved=qualified(resolved,True)
        projectable=(not world.chronological and not record.get('speaker') and not record.get('addressee') and not query and not occ and not detail['occurrence']
                     and not unresolved(resolved) and not any(a.predicate=='modal_unspecified' for a in atoms(resolved)))
        if projectable:
            try:trial.admit(resolved,text)
            except Gap:projectable=False
            else:
                projectable=(trial.history==world.history and trial.events==world.events and trial.invalidations==world.invalidations and len(trial.gaps)==len(world.gaps))
        roots.append({'meaning':encode(resolved),'projectable':projectable})
    payload={**detail,'source_roots':roots}
    if not binding_alternatives(world,payload,world.step):return detail
    prior=world.interpretation_refs;world.interpretation_refs=['binding_frontier:'+digest(payload)]
    try:tr=world.trace(text,'retained_binding')
    finally:world.interpretation_refs=prior
    return {**payload,'retained_trace':tr}


def binding_frontiers(world):
    """Index finite retained roots in the existing append-only gap sequence.

    Derived cursor/index, not a knowledge store. Ordinary replay starts cold;
    verification still audits every original receipt independently.
    """
    size,indices=getattr(world,'_derived_frontier_index',(0,()))
    if size>len(world.gaps):size,indices=0,()
    if size<len(world.gaps):
        indices+=tuple(i for i in range(size,len(world.gaps))
                       if getattr(world.traces.get(world.gaps[i]['detail'].get('retained_trace')),'rule',None)=='retained_binding')
        world._derived_frontier_index=(len(world.gaps),indices)
    return (world.gaps[i] for i in indices)


def common_binding_rows(world,at):
    """Expose invariant meaning from an exhaustive, retained native frontier.

    This is not convergence: no alternative is chosen and the binding gap
    remains active. The original source receipt is the sole evidence. Only
    effect-free exact root alternatives participate; no new witnesses or
    current-state writes are introduced.
    """
    from .situations import common_projections
    from .grounding import constraints
    for gap in binding_frontiers(world):
        detail=gap['detail'];tr=detail.get('retained_trace');roots=detail.get('source_roots',())
        if (gap['step']>at or not detail.get('native_root') or detail.get('query_root')
                or not roots or not all(r.get('projectable') is True for r in roots)):continue
        nodes=binding_alternatives(world,detail,gap['step'])
        if not nodes:continue
        # Require the guarantee in the uninstantiated source root as well.
        # Agreement among a list of alternatives alone cannot prove its
        # completeness, and a binding-dependent coincidence is not evidence.
        for node in common_projections((decode(detail['meaning']),*nodes)):
            if constraints(world,node):yield node,(tr,),'binding_common_consequence'


def changed_type_dependencies(world,graph,negative,*,prior=...):
    """Invalidate descendants of changed positive or signed taxonomy edges.

    Reverse ancestry is computed from both graphs so removal and replacement
    are as safe as addition. A changed expected kind also invalidates its
    role evidence. The snapshot is derived solely from the native graph.
    """
    current={k:tuple(v) for k,v in graph.items()};signed={k:tuple(v) for k,v in negative.items()}
    if prior is ...:prior=getattr(world,'_derived_binding_types',None)
    disjoint=tuple(tuple(x) for x in world.seed['disjoint'])
    snapshot=(current,signed,disjoint)
    if prior is None or prior[2]!=disjoint:return None,snapshot
    old,old_signed,_=prior
    changed={k for k in old.keys()|current.keys() if old.get(k)!=current.get(k)}
    changed.update(k for k in old_signed.keys()|signed.keys() if old_signed.get(k)!=signed.get(k))
    if not changed:return changed,snapshot
    reverse={}
    for g in (old,current):
        for child,parents in g.items():
            for parent,_ in parents:reverse.setdefault(parent,set()).add(child)
    queue=list(changed)
    for key in queue:
        for child in reverse.get(key,()):
            if child not in changed:changed.add(child);queue.append(child)
    return changed,snapshot


def converged_bindings(world,at,*,metrics=None):
    """Narrow complete native alternatives against explicit type evidence.

    Role evidence is cached by its exact reachable taxonomy and signed evidence,
    not by the sentence, clock or global revision. New unrelated evidence cannot
    invalidate the operand; changed ancestry, contradiction and provenance can.
    The cache contains no asserted meaning, and replay independently rebuilds it.
    """
    from .relational import kind_evidence
    graph=None;typed={};path_cache={};negative={};affected=None;snapshot=None
    prior=getattr(world,'_derived_binding_cache',{});updated={}
    if metrics is not None:metrics.update(frontiers=0,role_checks=0,reused_roles=0,path_builds=0,unaffected_roles=0)
    for gap in binding_frontiers(world):
        tr=gap['detail'].get('retained_trace')
        if gap['step']>at or not tr or world.traces[tr].rule!='retained_binding':continue
        nodes=binding_alternatives(world,gap['detail'],gap['step'])
        if not nodes:continue
        if not gap['detail'].get('source_roots'):continue
        if metrics is not None:metrics['frontiers']+=1
        if graph is None:
            graph=world.kind_edges(at)
            for t,n,trace in world.assertions:
                if t>at or not isinstance(n,Form) or n.op!='not':continue
                body=n.args[0]
                if isinstance(body,Atom) and body.predicate=='isa':
                    roles=dict(body.roles);negative.setdefault(roles.get('subject'),[]).append((roles.get('kind'),trace))
            affected,snapshot=changed_type_dependencies(world,graph,negative)
        def paths(ref):
            if ref not in path_cache:
                path_cache[ref]=world.type_paths(ref,at,graph)
                if metrics is not None:metrics['path_builds']+=1
            return path_cache[ref]
        def evidence(ref,expected):
            key=(ref,expected)
            if key in typed:return typed[key]
            target=Ref(expected,'kind');ent=world.entities[ref];intro=world.traces[ent.introduction]
            origin=(ent.provisional,ent.introduction,intro.step,intro.step<=at)
            cached=prior.get(key)
            # A reverse-dependency proof of unchanged reachability avoids even
            # rebuilding the operand's signature. Origin checks still run.
            if cached is not None and affected is not None and ref not in affected and target not in affected and cached[0][2:6]==origin:
                updated[key]=cached;typed[key]=cached[1]
                if metrics is not None:metrics['reused_roles']+=1;metrics['unaffected_roles']+=1
                return typed[key]
            p=paths(ref);wanted=paths(target)
            # The positive paths contain the exact selected source receipts.
            # Signed evidence about any reachable ancestor can dispute them.
            relevant=tuple((r,tuple(negative[r])) for r in (ref,*p) if r in negative)
            signature=(tuple(p.items()),tuple(wanted.items()),*origin,tuple(tuple(x) for x in world.seed['disjoint']),relevant)
            if cached is not None and cached[0]==signature:
                result=cached[1]
                if metrics is not None:metrics['reused_roles']+=1
            else:
                status,proof=kind_evidence(world,ref,expected,at,graph=graph);witness=()
                if status is False and target not in p and not any(kind in p for _,rows in relevant for kind,_ in rows):
                    names={expected}|{r.name for r in wanted}
                    witness=next((chain for r,chain in p.items() if chain and any((a==r.name and b in names) or (b==r.name and a in names) for a,b in world.seed['disjoint'])),())
                result=(status,proof,witness)
                if metrics is not None:metrics['role_checks']+=1
            updated[key]=(signature,result);typed[key]=result
            return result
        roots=gap['detail'].get('source_roots');live=[];proofs=[];later=False
        for index,node in enumerate(nodes):
            rejected=False;proven=True;deps=[]
            for ref,expected in binding_roles(world,node,gap['step']):
                status,proof,witness=evidence(ref,expected)
                if status is True:deps.extend(proof);continue
                proven=False
                if witness:
                    rejected=True;deps.extend(witness);later|=any(world.traces[k].step>gap['step'] for k in witness);break
            proofs.extend(deps)
            if not rejected:live.append((node,proven,index))
        if len(live)==1 and live[0][1] and later:
            node,_,index=live[0]
            # Original scoped admission established shape and no state/event
            # writes. Recheck current constraints, or historical contract
            # evidence at the requested frontier, without flattening scope.
            from .relational import description_report
            state,extra,_=description_report(world,node,at)
            if state is False:continue
            valid=constraints(world,node) if at==world.step else not any(a.predicate in world.seed.get('relations',{}) and a.predicate in world.seed['frames'] for a in atoms(node))
            if not valid:continue
            projectable=(state is True and roots[index]['projectable'] and not world.chronological and not gap['detail']['occurrence'])
            yield tr,node,index,projectable,tuple(dict.fromkeys((tr,*proofs,*extra)))
    # Replace, never mutate: speculative forks may share this derived snapshot.
    if snapshot is not None:
        world._derived_binding_cache=updated;world._derived_binding_types=snapshot


def recovered_bindings(world,at,*,metrics=None):
    """Only source-licensed, effect-free converged roots enter proof projection."""
    from .situations import composite,plan
    for tr,node,_,projectable,deps in converged_bindings(world,at,metrics=metrics):
        if not projectable:continue
        rows=[node]
        if composite(node):
            leaves,_,_,_,_=plan(node,False)
            if any(occ for _,occ,_ in leaves):continue
            rows.extend(n for n,_,_ in leaves if n!=node)
        yield tr,node,rows,deps


def recovered_sources(world, at=None):
    """Reconsider unresolved conceptual relations against current evidence.

    The result is a pure, replayable source projection, never a second store
    of truth. Both the original and later supporting evidence are retained.
    """
    from .grounding import constraints
    from .relational import description_report,kind_evidence
    from .transitions import role_types
    from .situations import composite, plan
    at=world.step if at is None else at
    yield from recovered_bindings(world,at)
    sources=list(retained_sources(world,at))
    if not sources:return
    graph=world.kind_edges(at)
    for tr,raw in sources:
        node,deps,_=settle_nominals(world,raw,graph,at)
        if node is None or not constraints(world,node):continue
        # Type conflicts are not repaired by a previously admissible reading.
        # Include evidence for known role compatibility in the proof.
        state,proof,_=description_report(world,node,at)
        if state is not True:continue
        evidence=list(deps+proof);valid=True
        for term in atoms(node):
            spec=world.seed['frames'].get(term.predicate)
            if not spec:continue
            for role,expected in role_types(spec).items():
                value=dict(term.roles).get(role)
                if not isinstance(value,Ref) or value.sort!='kind':continue
                status,paths=kind_evidence(world,value,expected,at)
                if status is False:valid=False;break
                if status is True:evidence.extend(paths)
            if not valid:break
        if not valid:continue
        rows=[node]
        if composite(node):
            leaves,_,_,_,_=plan(node,False)
            if any(occ for _,occ,_ in leaves):continue
            rows=[n for n,_,_ in leaves]
        yield tr,node,rows,tuple(dict.fromkeys((tr,*evidence)))


def recovered_gap(world,gap,at=None):
    tr=gap['detail'].get('retained_trace')
    if not tr:return False
    return any(source==tr for source,_,_,_ in recovered_sources(world,at))


def validate_retained(world,at):
    """Audit nonasserting source receipts separately from event/state history."""
    from .grounding import digest
    seen=set()
    for gap in world.gaps:
        detail=gap['detail'];tr=detail.get('retained_trace')
        if gap['step']>at or not tr:continue
        t=world.traces.get(tr);meaning=detail.get('meaning')
        if t and t.rule=='retained_binding':
            payload={k:v for k,v in detail.items() if k!='retained_trace'}
            if (t.step!=gap['step'] or t.input_id!=gap['input'] or t.text!=gap['text'] or t.source!=world.source or t.dependencies or tr in world.claims or 'binding_frontier:'+digest(payload) not in t.interpretation or not binding_alternatives(world,detail,gap['step'])):return False
            seen.add(tr);continue
        if (not t or not meaning or t.step!=gap['step'] or t.input_id!=gap['input'] or t.text!=gap['text']
                or t.source!=world.source or t.rule!='retained_meaning' or t.dependencies or tr in world.claims
                or 'retained:'+digest(meaning) not in t.interpretation or not retainable(world,decode(meaning),t.step)):return False
        seen.add(tr)
    indexed={g['detail'].get('retained_trace') for g in binding_frontiers(world) if g['step']<=at}
    return (seen=={tr for tr,t in world.traces.items() if t.rule in {'retained_meaning','retained_binding'} and t.step<=at}
            and indexed=={tr for tr in seen if world.traces[tr].rule=='retained_binding'})


def role_conflicts(world,at=None):
    """Later positive type evidence may invalidate an earlier interpretation.

    A conceptual source remains inspectable, but incompatible positive
    interactions must not be projected as supported facts. Scoped negative
    and hypothetical meanings are not actual interactions to invalidate.
    """
    from .relational import kind_evidence
    from .transitions import role_types
    at=world.step if at is None else at
    if world.chronological:return
    for tr,(node,occ) in world.claims.items():
        t=world.traces[tr]
        if t.step>at or occ or not isinstance(node,Atom):continue
        spec=world.seed['frames'].get(node.predicate)
        if not spec:continue
        for role,expected in role_types(spec).items():
            value=dict(node.roles).get(role)
            if not isinstance(value,Ref) or value.sort!='kind' or value.name in world.seed['kinds']:continue
            state,_=kind_evidence(world,value,expected,at)
            if state is False:
                yield tr,{'step':t.step,'input':t.input_id,'text':t.text,'reason':'role_grounding_conflict',
                          'detail':{'meaning':encode(node),'entity':value.name,'role':role,
                                    'expected':expected,'source_trace':tr,
                                    'classification_evidence':[p for path in world.type_paths(value,at).values() for p in path]}}


def rehearse_process(world, concept, *, participant, initial, observed=None):
    """Project a verified process definition into a bounded phase rehearsal.

    Only explicit changes of the same physical bearer are executable here.
    A description is not a sufficient-condition law, and a discrepancy is
    a request for evidence, never an automatic revision of the source.
    """
    from .world import Gap
    from .relational import kind_evidence
    from .transitions import state_value
    from .grounding import digest
    if not isinstance(participant,Ref) or participant.sort!='kind':raise Gap('process_participant_requires_kind')
    for value in (initial,observed):
        if value is not None:state_value(world.seed,'phase',value)
    result={'status':'underdetermined','concept':concept,'participant':participant,'initial':initial,
            'observed':observed,'final':None,'models':[],'questions':[],
            'actual_occurrence':False,'committed':False,'causal_law':False}
    def question(reason,text,**data):
        result['questions'].append({'id':digest([concept,participant,reason,data]),'reason':reason,'question':text,
                                    'concept':concept,'participant':participant,**data})
    roots,provenance=world.projected();models={}
    for root in roots:
        n=root.node
        if not isinstance(n,Atom) or n.predicate!='definition':continue
        roles=dict(n.roles)
        if roles.get('subject')!=concept or roles.get('kind')!=Ref('process','kind'):continue
        body=roles.get('content')
        if not isinstance(body,Atom) or body.predicate!='become':continue
        change=dict(body.roles)
        if set(change)-{'subject','object','direction'}:continue
        a,b=change.get('subject'),change.get('object')
        if not all(isinstance(v,Atom) and v.predicate=='physical_form' for v in (a,b)):continue
        x,y=dict(a.roles),dict(b.roles)
        bearer=x.get('subject');before,after=x.get('form'),y.get('form')
        if not isinstance(bearer,Ref) or bearer.sort!='kind' or y.get('subject')!=bearer or bearer!=participant or before==after:continue
        if not all(isinstance(v,Ref) and v.sort=='phase' for v in (before,after)):continue
        if kind_evidence(world,bearer,'physical',world.step)[0] is not True or not constraints(world,n):continue
        try:
            for v in (before,after):state_value(world.seed,'phase',v)
        except Gap:continue
        trace=world.explain_trace(provenance[root.id]['dependencies'])
        if not any(t['step'] and t['rule'] in {'source_meaning','retained_meaning'} for t in trace.values()):continue
        if any(str(v).startswith('provisional:') for t in trace.values() for v in t['interpretation']):continue
        proof=world.ask(n)
        if not (proof['status']=='supported' and proof['complete'] and proof['proof_verified']):continue
        models[digest(n)]={'definition':n,'initial':before,'final':after,'source_trace':trace,'verified':True}
    result['models']=list(models.values())
    applicable=[m for m in models.values() if m['initial']==initial]
    if initial is None:
        question('initial_state_missing','What is the initial physical phase?')
    elif not models:
        question('definition_missing',f'What physical change does {concept.name} describe for {participant.name}?')
    elif not applicable:
        question('initial_state_mismatch',f'Under what conditions can {concept.name} begin with this phase?',initial=initial)
    elif len({m['final'] for m in applicable})!=1:
        question('competing_outcomes',f'What conditions distinguish the possible outcomes of {concept.name}?',initial=initial)
    else:
        result['final']=applicable[0]['final'];result['status']='compatible'
        if observed is not None and observed!=result['final']:
            result['status']='discrepancy'
            question('prediction_discrepancy',f'What other conditions or interactions explain the observed phase during {concept.name}?',
                     predicted=result['final'],observed=observed,initial=initial)
    return encode(result)


def owned_concept_occurrences(world, node, address=(), *, limit=256):
    """Find referenceable native kind handles in retained *descriptions*.

    This is identity retrieval, not positive projection. Follow native owned
    roles and explicit descriptive containers, rather than walking every Atom
    (which would expose guessed heads, rule variables and alternative worlds).
    Each nested handle carries its exact source occurrence path. No relation,
    type, number, restriction or occurrence is asserted by visiting it.
    """
    from .nominals import is_pending
    from .relational import contract
    from .transitions import role_types
    from .reasoning import free_vars
    remaining=[limit]
    def walk(value,path,depth,*,proposition=False):
        if depth>16 or remaining[0]<=0:return
        remaining[0]-=1
        if isinstance(value,Ref):
            if value.sort=='kind':yield value,path
            return
        if isinstance(value,Form):
            # Historical descriptions still name their participants. This
            # index exports identity addresses, never the property's truth
            # or current state; projections keep the original past wrapper.
            if proposition and value.op=='past' and value.var is None:
                for i,child in enumerate(value.args):
                    yield from walk(child,(*path,i),depth+1,proposition=True)
                return
            # An explicit universal names its domain, not a witness.
            if proposition and value.op=='forall' and isinstance(value.domain,Ref) and value.domain.sort=='kind':
                yield value.domain,(*path,'domain')
                return
            if proposition and value.op=='exists':
                # Fixed conceptual participants remain referable when a
                # different role is existentially bound. The recursive
                # walker exports only Ref/pending identities, never the
                # bound Var or its domain as an individual witness.
                yield from walk(value.args[0],(*path,0),depth+1,proposition=True)
                return
            # No reference export from nonfactive scope or bound witnesses.
            if proposition and value.op=='and' and value.var is None:
                for i,child in enumerate(value.args):yield from walk(child,(*path,i),depth+1,proposition=True)
            return
        if not isinstance(value,Atom):return
        fields=dict(value.roles);pred=value.predicate
        if is_pending(value):
            ref=fields.get('identity')
            if isinstance(ref,Ref) and ref.sort=='kind':yield ref,(*path,'identity')
            return
        if pred=='qualified':
            if proposition and set(fields)=={'content','occurrence'} and fields['occurrence'] is False:
                yield from walk(fields['content'],(*path,'content'),depth+1,proposition=True)
            return
        if pred=='unresolved_fragment':
            # Only the existing recursive nominal attachment owns these
            # operands. Other gaps can contain guesses or unparsed scope.
            if fields.get('reason')=='recursive_nominal_attachment_open':
                for role in ('subject','operand','candidate'):
                    if role in fields:yield from walk(fields[role],(*path,role),depth+1,proposition=role=='candidate')
            return
        if pred=='restricted':
            yield from walk(fields.get('subject'),(*path,'subject'),depth+1)
            # Relative descriptions can introduce a named concept, not a
            # free-standing assertion about it. Block arbitrary logical scope.
            yield from walk(fields.get('content'),(*path,'content'),depth+1,proposition=True)
            return
        if pred=='marked_argument':
            # Its marker already delimits a participant operand. Naming the
            # operand does not settle the open action or assert its relation.
            yield from walk(fields.get('value'),(*path,'value'),depth+1)
            return
        if pred=='collection':
            content=fields.get('content')
            if isinstance(content,Form) and content.op=='and' and all(isinstance(n,Atom) and n.predicate=='member' for n in content.args):
                for i,child in enumerate(content.args):
                    yield from walk(dict(child.roles).get('subject'),(*path,'content',i,'subject'),depth+1)
            return
        if pred in {'qualitative_count','described_group','subtypes_of'}:
            # Reference the named domain, not fabricated members.
            role='kind' if pred=='described_group' else 'subject'
            yield from walk(fields.get(role),(*path,role),depth+1)
            return
        if pred in {'alternatives','definition','function','inquiry','described_part','contextual_meaning',
                    'measured_group','other_kind'}:return
        spec=contract(world,value) or world.seed['frames'].get(pred)
        if spec:
            types=role_types(spec)
            for role,child in value.roles:
                expected=types.get(role,'')
                # A relational head is not the owned referent (temperature
                # is not the temperature of this water). Let the ordinary
                # relational descriptor path resolve it.
                if role==spec.get('head') or expected=='property dimension':continue
                if not expected or expected in {'meaning','quantity'} or expected.startswith('quantity:') or expected.startswith('sort:') and expected!='sort:kind':continue
                yield from walk(child,(*path,role),depth+1)
        elif proposition and pred in {'isa','state','unresolved_action','unresolved_property'}:
            # An explicit classification names its category as well as its
            # subject. Keep that exact kind identity; the enclosing positive
            # ownership walk still blocks modal, negative and bound content.
            roles=('subject','kind') if pred=='isa' else ('subject','object','patient','attachment') if pred=='unresolved_action' else ('subject','object')
            for role in roles:
                if role in fields:yield from walk(fields[role],(*path,role),depth+1)
    if not free_vars(node):yield from walk(node,address,0,proposition=True)


def concept_source_occurrences(world, record):
    """Immutable source addresses for the native attention retrieval index.

    Scope envelopes are recorded, not discharged; the caller must validate
    their context and any preferred antecedent before using a candidate.
    """
    from .nominals import is_pending
    from .composition import controlled_subject
    from .situations import descriptive_addresses, portable_occurrence
    from .reasoning import free_vars
    if not record or record.get('occurrence') or not record.get('root'):return ()
    if 'portable_addresses' in record:
        # The native collector below recurses in branch-local coordinates.
        # Apply the mask only after paths refer to the immutable whole source.
        unrestricted={k:v for k,v in record.items() if k!='portable_addresses'}
        return tuple(row for row in concept_source_occurrences(world,unrestricted)
                     if portable_occurrence(record,row[1]))
    root=record['root'];prefix=()
    if isinstance(root,Atom) and root.predicate=='unresolved_fragment' and dict(root.roles).get('reason')=='native_clause_alternatives':
        # Index all source-owned addresses, but the resolver can only consume
        # the current preference. Never export the union as one situation.
        return tuple((ref,('content',i,*path),nested,matrix)
                     for i,branch in enumerate(dict(root.roles)['content'].args)
                     for ref,path,nested,matrix in concept_source_occurrences(world,{**record,'root':branch}))
    def identity(value):
        if is_pending(value):value=dict(value.roles).get('identity')
        return value if isinstance(value,Ref) and value.sort=='kind' else None
    for reason in ('descriptive_context_open','concept_reference_open','native_nominal_preference','native_search_pending','event_voice_open'):
        if isinstance(root,Atom) and root.predicate=='unresolved_fragment' and dict(root.roles).get('reason')==reason:
            root=dict(root.roles)['content'];prefix=(*prefix,'content')
    matrix=identity(controlled_subject(root));rows={}
    # Factive link components retain actual conceptual operands as well as
    # standalone clauses. The shared walker follows purpose/before only into
    # their main clause, and never exports quoted, modal or conditional bodies.
    for address,part in descriptive_addresses(root,prefix,links=True,event_scope=True):
        if isinstance(part,Form) and part.op=='forall' and isinstance(part.domain,Ref) and part.domain.sort=='kind':
            rows.setdefault(part.domain,(part.domain,(*address,'domain'),True,False))
        if isinstance(part,Form) and part.op=='exists':
            for ref,path in owned_concept_occurrences(world,part,address):
                rows.setdefault(ref,(ref,path,True,ref==matrix))
            continue
        if not isinstance(part,Atom) or free_vars(part):continue
        occurrences=[]
        for role,value in part.roles:
            if role not in {'subject','object','owner','source'}:continue
            ref=identity(value)
            if ref is not None:
                occurrences.append((ref,(*address,role,*(['identity'] if is_pending(value) else [])),False))
        direct={(r,p) for r,p,_ in occurrences}
        occurrences.extend((ref,path,True) for ref,path in owned_concept_occurrences(world,part,address) if (ref,path) not in direct)
        for ref,path,nested in occurrences:
            if ref not in rows or rows[ref][2] and not nested:
                rows[ref]=(ref,path,nested,ref==matrix and not nested)
    return tuple(rows.values())


@nominal_reader
def active_concept_reference(grounder, words, expected, *, subject=False, generic=False, query=False):
    """Source-owned conceptual anaphora, independent of taxonomy closure.

    Read the existing active native roots, not the union of their nested
    hypothetical content. Surface morphology proposes identity only; neither
    a matched head nor a role expectation adds a subtype. Bounded recent
    discourse is a retrieval policy, not a claim of exhaustive resolution.
    A definite NP does not turn a classified category into an individual;
    only an explicit generic request may retrieve the category itself.
    """
    from .language import ARTICLE, FUNCTION_WORDS, BE, HAVE, AUX, PRONOUN
    from .nominals import shape, is_pending
    from .relational import kind_evidence
    from .situations import occurrence_guards_at, native_at
    from .world import Gap
    w=grounder.w
    low=[x.lower() for x in words]
    if not low or len(low)>8 or low[0] in {'a','an'}:return None
    if (getattr(w,'conditional_participants',()) or getattr(w,'descriptive_scope',False)
            or getattr(w,'functional_scope',False) or getattr(w,'instructional_scope',False)
            or getattr(w,'inquiry_scope',False) and not query or w.bound_refs):return None
    plural_pronoun=low in (['they'],['them'])
    # A document boundary ends discourse, not the identity of a previously
    # named concept. Pronouns and descriptive heads use the local episode;
    # exact names may still retrieve old source occurrences through the same
    # native index below. Resetting focus alone is insufficient when the
    # retained root collection still contains a previous document's topic.
    episode_start=getattr(w,'active_episode_start',-1)
    # Reconsideration uses current type/branch evidence, but references remain
    # bounded by the source's original discourse horizon. A later identity is
    # never a newly invented antecedent for an earlier pronoun.
    # A source under construction can only refer backwards. A query reads
    # the complete current snapshot, including a source at the current step.
    # Explicit historical/reconsideration horizons retain their own bound.
    horizon=getattr(w,'active_reference_horizon',w.step+(1 if query else 0))
    records=[(uid,rec) for uid,rec in getattr(w,'active_roots',{}).items()
             if rec.get('trace') in w.traces and episode_start<w.traces[rec['trace']].step<horizon][-8:]
    # The established singular topic path remains unchanged except when it
    # would detach a new pronoun from an explicitly tentative antecedent.
    singular_pronoun=False
    if low==['it'] and records:
        uid,rec=records[-1]
        previous_choices=[d for d in w.active_decisions.get(uid,()) if d.get('kind')=='concept_reference' and d.get('matrix') and d.get('reference_open')]
        clause_root=rec.get('root')
        clause_open=(isinstance(clause_root,Atom) and clause_root.predicate=='unresolved_fragment' and dict(clause_root.roles).get('reason')=='native_clause_alternatives')
        singular_pronoun=bool((previous_choices or clause_open) and w.traces[rec['trace']].step==horizon-1)
        # This applies in query mode too: no independent current evidence
        # selects another antecedent, so falling through would expose a
        # withdrawn choice as current instead of reporting it unresolved.
        if singular_pronoun and not all(concept_reference_current(w,d) for d in previous_choices):
            raise Gap('concept_reference_dependency_disputed')
    pronoun_reference=plural_pronoun or singular_pronoun
    determiner=low[0] if low[0] in {'the','these','those','this','that'} else None
    if not pronoun_reference and low[0] in PRONOUN:return None
    bare=low[1:] if determiner else low
    if not bare or not pronoun_reference and any(not x.replace('-','').isalpha() or x in
            FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN|set(w.seed['modal_forms']) for x in bare):return None
    label=' '.join(bare)
    # A surface match against an actual entity must use the ordinary resolver.
    if not pronoun_reference and (w.candidates(label) or w.candidates(' '.join((*bare[:-1],grounder.singular(bare[-1]))))):return None
    # Plural reduction proposes an existing identity, never a new spelling.
    singular=' '.join((*bare[:-1],grounder.singular(bare[-1])))
    labels={label,singular}
    current_context=getattr(w,'active_open_context',None)
    rows={};recent={uid for uid,_ in records};attention=getattr(w,'active_attention',None)
    # Exact labels can reactivate a source after it leaves the short
    # recency window. Only matching identities are read from older sources;
    # this is not an exhaustive category or pronoun search.
    older=set()
    retrieval_labels=set(labels)
    if not pronoun_reference and attention is not None:
        if query and determiner=='the':
            # A source document boundary ends pronoun continuity, but an
            # explicit descriptor can still retrieve its owned compound.
            # Keep the finite actual candidates; suffix evidence selects no
            # identity here and the ordinary resolver checks every guard.
            suffixes=[name for name in attention.concept_index
                      if any(name.endswith(' '+target) for target in labels)]
            if len(suffixes)>128:raise Gap('concept_reference_budget',{'resolution_status':'exhausted','limit':128})
            retrieval_labels.update(suffixes)
        for name in sorted(retrieval_labels):
            eligible=[uid for uid in attention.concept_index.get(name,())
                      if uid in w.active_roots and w.active_roots[uid].get('trace') in w.traces
                      and w.traces[w.active_roots[uid]['trace']].step<horizon]
            older.update(eligible[-8:])
        older-=recent
    sources=getattr(w,'active_roots',{})
    selected_records=[(uid,sources[uid]) for uid in older if uid in sources]+records
    selected_records.sort(key=lambda row:w.traces[row[1]['trace']].step,reverse=True)
    classified_refs=set()
    for uid,rec in selected_records:
        if rec.get('occurrence') or not rec.get('root'):continue
        trace=rec.get('trace')
        if not trace or w.traces[trace].step>=horizon:continue
        root=rec['root']
        if isinstance(root,Atom) and root.predicate=='unresolved_fragment':
            fields=dict(root.roles)
            if fields.get('reason')=='descriptive_context_open':
                if (not current_context or fields.get('context')!=current_context['context']
                        or fields.get('context_source',uid)!=current_context['source']):continue
            elif fields.get('reason')=='reference_alternatives_open':continue
        occurrences=attention.concept_sources.get(uid) if attention is not None else None
        if occurrences is None:occurrences=concept_source_occurrences(w,rec)
        clause_open=(isinstance(root,Atom) and root.predicate=='unresolved_fragment' and dict(root.roles).get('reason')=='native_clause_alternatives')
        clause_choice=attention.clause_choice(uid) if clause_open and attention is not None else None
        nominal_preference=isinstance(root,Atom) and root.predicate=='unresolved_fragment' and dict(root.roles).get('reason') in {'native_nominal_preference','native_search_pending'}
        if clause_open and clause_choice is None:continue
        for ref,path,nested,matrix in occurrences:
            if path and path[-1]=='domain' and (pronoun_reference or ref.name not in labels):continue
            classified=False;classification_address=classification_kind=None
            if path and path[-1]=='kind':
                try:owner=native_at(root,path[:-1])
                except KeyError:owner=None
                if isinstance(owner,Atom) and owner.predicate=='isa':
                    # Naming a category does not make it the local discourse
                    # topic: "the sensor" can still describe the thermistor
                    # just classified. The explicit label remains available
                    # to lexical attestation; a newly learned exact category
                    # can also be retrieved after its document has ended.
                    # A positive classification does name its subject: the
                    # exact owned subject address can retrieve it as a
                    # preferred reference. This installs no taxonomy edge and
                    # admits no isa row; the decision stays reference_open.
                    # A definite NP may not turn the category into an
                    # individual; only an explicit generic request can select
                    # the classified category itself.
                    fields=dict(owner.roles);owner_subject=fields.get('subject')
                    address=(*path[:-1],'subject')
                    if is_pending(owner_subject):
                        owner_subject=dict(owner_subject.roles).get('identity');address=(*address,'identity')
                    if (ref.name not in labels or not isinstance(owner_subject,Ref)
                            or owner_subject.sort=='kind' and not generic
                            or not w.reference_visible(owner_subject)
                            or w.compatibility(owner_subject,expected) is False
                            or _concept_reference_denied(w,owner_subject,ref.name)):
                        continue
                    classification_address=path[:-1];classification_kind=ref
                    ref,path,classified=owner_subject,address,True
                if not classified and (ref.name in w.seed['kinds'] or w.traces[trace].step>episode_start):continue
            guards=occurrence_guards_at(w,uid,rec,path)
            if not all(concept_reference_current(w,d) for d in guards):continue
            # The classification is usable only after its own occurrence
            # guards are current. A stale guard must not mark the subject
            # through an unrelated positive occurrence of the same identity.
            if classified:classified_refs.add(ref)
            if attention is not None:
                ref,_=attention.rebound(uid,path,ref)
                if not isinstance(ref,Ref):continue
            inherited=tuple(dict.fromkeys(d['source'] for d in guards))
            if clause_choice and path[:len(clause_choice[1])]!=clause_choice[1]:continue
            # A new explicitly named subject is independent source evidence;
            # do not require the earlier guessed clause to validate it.
            if (clause_choice or nominal_preference) and not pronoun_reference and not determiner:continue
            if uid in older and ref.name not in retrieval_labels and ref not in classified_refs:continue
            if w.compatibility(ref,expected) is False:continue
            if (ref not in rows or classified and not rows[ref].get('classified_subject')
                    or (not pronoun_reference and not determiner and ref.name in labels
                        and rows[ref]['inherited'] and not inherited)):
                rows[ref]={'ref':ref,'trace':trace,'source':uid,'matrix':matrix,'text':rec['source'],
                           'inherited':inherited,'nested':nested,'address':path,'indexed_older':uid in older,
                           'clause_choice':clause_choice,'nominal_preference':nominal_preference,
                           'classified_subject':classified,
                           'classification_address':classification_address,
                           'classification_kind':classification_kind}
    if not rows:
        if singular_pronoun:raise Gap('concept_reference_dependency_unresolved')
        return None
    # The NP surface owns number; a referent's name does not make a plural
    # definite NP singular.
    plural_surface=plural_pronoun or determiner in {'these','those'} or singular!=label
    if pronoun_reference:
        if not records:return None
        uid,record=records[-1]
        if w.traces[record['trace']].step!=horizon-1:return None
        # A singular generic is not automatically a plural group. Require
        # overt plural antecedent wording or a prior plural reference receipt.
        tokens=[x.lower() for x in grounder.tokens(record['source'])]
        decisions=w.active_decisions.get(uid,())
        previous={decode(d['selected']) for d in decisions if d.get('kind')=='concept_reference' and d.get('number')==('plural' if plural_pronoun else 'singular') and d.get('matrix')}
        candidates=[]
        for ref,row in rows.items():
            if row['source']!=uid or not row['matrix']:continue
            parts=ref.name.split();prefix=tokens[:len(parts)]
            plural=bool(prefix and len(prefix)==len(parts) and prefix[:-1]==parts[:-1]
                        and grounder.singular(prefix[-1])!=prefix[-1]
                        and parts[-1] in {prefix[-1],grounder.singular(prefix[-1])})
            if plural_pronoun and plural or ref in previous or singular_pronoun and row.get('clause_choice') and not plural_pronoun:candidates.append((ref,row,'plural_continuity' if plural_pronoun else 'singular_continuity'))
        if len(candidates)!=1:
            if singular_pronoun:raise Gap('concept_reference_dependency_unresolved')
            return None
    else:
        # Exact label takes precedence. A demonstrative's descriptive head
        # can retrieve independently typed concepts or propose a compound
        # identity on surface evidence; the latter is not type evidence.
        candidates=[(ref,row,'classified_subject' if ref in classified_refs else
                     'exact_identity' if ref.name==label else 'attested_inflection')
                    for ref,row in rows.items() if ref.name in labels or ref in classified_refs]
        # An immediately preceding explicit supplemental member is salient
        # inside its domain. Keep the domain as an alternative; do not assert
        # the ranking, membership, or a universal classification.
        supplemental=[]
        if determiner in {'these','those'} and records:
            last=records[-1][0]
            for ref,row in rows.items():
                if row['source']!=last or w.traces[row['trace']].step!=horizon-1:continue
                try:parent=native_at(sources[last]['root'],row['address'][:-1])
                except (KeyError,IndexError,TypeError):continue
                if (isinstance(parent,Atom) and parent.predicate=='unresolved_fragment'
                        and dict(parent.roles).get('reason')=='quantified_domain_member_open'
                        and len(ref.name.split())>1 and grounder.singular(ref.name.split()[-1])==singular
                        and not _concept_reference_denied(w,ref,singular)):
                    supplemental.append((ref,row,'supplemental_focus'))
        if len(supplemental)==1:
            candidates=supplemental+[c for c in candidates if c[0]!=supplemental[0][0]]
        if not candidates and determiner:
            target=singular
            for ref,row in rows.items():
                status,_=kind_evidence(w,ref,target,w.step)
                spec=shape(w.seed,ref.name)
                ref_words=ref.name.split()
                normalized=' '.join((*ref_words[:-1],grounder.singular(ref_words[-1])))
                suffix=(query and determiner=='the' and normalized.endswith(' '+target)
                        and not any(token in w.seed.get('non_head_modifiers',()) or token.startswith(('non-','pseudo-'))
                                    for token in ref_words[:-len(target.split())]))
                head_match=((determiner in {'these','those','this','that'} or determiner=='the' and row['nested']) and len(ref.name.split())>1 and grounder.singular(ref.name.split()[-1])==target
                            and (spec is None or not spec['blocked']))
                if (status is True or (head_match or suffix) and status is not False) and not _concept_reference_denied(w,ref,target):
                    candidates.append((ref,row,'independent_type' if status is True else
                                       'owned_description_reference' if suffix else 'descriptive_head_hypothesis'))
        if not generic:
            # A definite NP denotes an individual. A category reached by
            # classification or type inference is a referent only under an
            # explicit generic/as_kind request, which the decision records.
            # An explicitly named category keeps its ordinary surface
            # identity, so reading a definite generic NP does not lose it.
            inferred={'classified_subject','independent_type','descriptive_head_hypothesis'}
            candidates=[c for c in candidates
                        if c[0].sort!='kind' or c[2] not in inferred]
        if not candidates:return None
        if query and any(basis=='owned_description_reference' for _,_,basis in candidates):
            if len(candidates)>1:
                raise Gap('concept_reference_ambiguous',{'resolution_status':'ambiguous',
                    'candidates':[encode(ref) for ref,_,_ in candidates],
                    'candidate_sources':[{'candidate':encode(ref),'source':row['source'],
                                          'address':row['address'],'trace':row['trace']}
                                         for ref,row,_ in candidates]})
            from .lexical_reconciliation import record_selection
            record_selection(w,{'source':label,'target':candidates[0][0].name,'category':'kind',
                                'basis':'owned_description_reference','approximate':True,
                                'source_trace':candidates[0][1]['trace']})
        # Without an explicit local focus, several plausible plural
        # antecedents do not establish a unique referent or a collective.
        # A plural definite NP over several classified subjects is the same
        # ambiguity, not one arbitrarily selected member.
        classified_candidates=sum(b=='classified_subject' for _,_,b in candidates)
        if (len(candidates)>1 and (determiner in {'these','those'}
                or plural_surface and classified_candidates>1)
                and len(supplemental)!=1):
            raise Gap('plural_concept_reference_ambiguous',{'candidates':[encode(r) for r,_,_ in candidates]})
    ref,row,basis=candidates[0]
    # Prefer the most recent matrix at equal evidence strength; all explored
    # candidates remain visible. No new category or instance is introduced.
    if len(candidates)>1:
        rank={'supplemental_focus':-1,'exact_identity':0,'classified_subject':1,'attested_inflection':1,'independent_type':2,'descriptive_head_hypothesis':3,'plural_continuity':0,'singular_continuity':0}
        candidates.sort(key=lambda c:(rank[c[2]],-w.traces[c[1]['trace']].step,not c[1]['matrix'],c[0].name))
        ref,row,basis=candidates[0]
    number='plural' if plural_surface else 'singular'
    # A fresh immutable value marks this exact NP use while constructing the
    # tree. Its semantic identity is unchanged. Admission captures occurrence
    # addresses by object identity, never by equality with unrelated mentions.
    ref=Ref(ref.name,ref.sort)
    w.interpretation_refs.append('concept_reference:'+row['trace'])
    target=singular if basis in {'independent_type','descriptive_head_hypothesis','supplemental_focus','classified_subject'} else None
    type_deps=kind_evidence(w,ref,target,w.step)[1] if basis=='independent_type' else ()
    w.active_decisions.setdefault(w.input_id,[]).append({'kind':'concept_reference','source':w.input_id,
        'selected':encode(ref),'alternatives':[{'ref':encode(r),'sources':[v['source']],'basis':b,'trace':v['trace'],
            'address':list(v['address']),'nested':v['nested']} for r,v,b in candidates],
        'basis':basis,'number':number,'matrix':subject,'status':'preferred_hypothesis',
        'dependencies':list(dict.fromkeys((row['trace'],*type_deps,*(row['clause_choice'][2] if row.get('clause_choice') else ())))),'bounded_sources':len(selected_records),
        'indexed_older_source':row['indexed_older'],
        'reference_open':bool(target or len(candidates)>1 or row['inherited'] or row.get('clause_choice') or row.get('nominal_preference') or (row['nested'] or row['indexed_older']) and determiner),
        'source_address':list(row['address']),'nested_source':row['nested'],
        'classification_address':(None if row.get('classification_address') is None
                                  else list(row['classification_address'])),
        'classification_kind':getattr(row.get('classification_kind'),'name',None),
        'generic':bool(generic),
        'target_category':target,'reference_sources':row['inherited'],
        '_construction_ref':ref,'reference_words':[str(token) for token in words],
        'reference_expected':expected,'reference_horizon':horizon,
        'reference_episode_start':episode_start,'reference_context':current_context})
    return ref


def _concept_reference_denied(world, ref, category):
    from .nominals import is_pending
    from .situations import descriptive_addresses
    def denies(n):
        if not isinstance(n,Form) or n.op!='not':return False
        part=n.args[0]
        if not isinstance(part,Atom) or part.predicate!='isa':return False
        r=dict(part.roles);owner=r.get('subject')
        if is_pending(owner):owner=dict(owner.roles).get('identity')
        return owner==ref and r.get('kind')==Ref(category,'kind')
    # An explicit denial with an unresolved nominal identity challenges the
    # preference even if it cannot yet enter the signed proof taxonomy.
    # Never traverse quoted, modal, conditional or alternative content.
    return any(denies(n) for _,n,_ in world.assertions) or any(
        denies(part) for record in getattr(world,'active_roots',{}).values()
        if not record.get('occurrence') for _,part in descriptive_addresses(record['root']))


def concept_reference_current(world, decision, seen=()):
    """Validate a source-owned preferred identity without accepting its guess
    as type evidence. Earlier tentative references remain explicit dependencies.
    A changed source is rebuilt by the reader's existing prefix checkpoint.
    """
    from .nominals import is_pending
    from .relational import kind_evidence
    from .situations import native_at, portable_occurrence
    if decision.get('reference_pending'):return False
    ref=decode(decision['selected']);target=decision.get('target_category')
    if not isinstance(ref,Ref) or any(t not in world.traces for t in decision.get('dependencies',())):return False
    if 'source_address' in decision:
        selected=next((v for v in decision.get('alternatives',()) if decode(v['ref'])==ref),None)
        record=(getattr(world,'active_roots',{}).get(selected['sources'][0]) if selected else None)
        if not record or record.get('trace')!=selected['trace']:return False
        if not portable_occurrence(record,tuple(decision['source_address'])):return False
        value=record['root']
        if isinstance(value,Atom) and value.predicate=='unresolved_fragment' and dict(value.roles).get('reason')=='native_clause_alternatives':
            attention=getattr(world,'active_attention',None)
            choice=attention.clause_choice(selected['sources'][0]) if attention is not None else None
            if choice is None or tuple(decision['source_address'][:len(choice[1])])!=choice[1]:return False
        try:
            for key in decision['source_address']:
                if isinstance(value,Atom) and isinstance(key,str):value=dict(value.roles)[key]
                elif isinstance(value,Form) and type(key) is int:value=value.args[key]
                elif isinstance(value,Form) and key=='domain':value=value.domain
                else:return False
        except (KeyError,IndexError):return False
        attention=getattr(world,'active_attention',None)
        if attention is not None:
            value,_=attention.rebound(selected['sources'][0],tuple(decision['source_address']),value)
        if value!=ref:return False
        # A classification is a source occurrence, not only a subject name.
        # The exact isa address must remain portable and still own this
        # subject/category; an in-place rewrite invalidates the preference.
        classification=decision.get('classification_address')
        if classification is not None:
            if not portable_occurrence(record,tuple(classification)):return False
            try:part=native_at(record['root'],tuple(classification))
            except KeyError:return False
            if not (isinstance(part,Atom) and part.predicate=='isa'):return False
            fields=dict(part.roles);owner=fields.get('subject')
            if is_pending(owner):owner=dict(owner.roles).get('identity')
            if (owner!=ref or fields.get('kind')!=Ref(decision.get('classification_kind'),'kind')):
                return False
    if target:
        if _concept_reference_denied(world,ref,target):return False
        state,_=kind_evidence(world,ref,target,world.step)
        if state is False or decision['basis']=='independent_type' and state is not True:return False
    for source in decision.get('reference_sources',()):
        if source in seen:return False
        from .situations import occurrence_guards_at
        record=world.active_roots.get(source)
        if not record:return False
        choices=occurrence_guards_at(world,source,record,tuple(decision['source_address'])) if 'source_address' in decision else [d for d in world.active_decisions.get(source,()) if d.get('kind')=='concept_reference' and d.get('reference_open')]
        if not choices or not all(concept_reference_current(world,d,(*seen,source)) for d in choices):return False
    return True


def _owned_operand_key(value):
    """Compare complete owned operands apart from validated source offsets."""
    from .nominals import pending_semantic_roles
    if isinstance(value,Atom):
        fields=pending_semantic_roles(value)
        return ('atom',value.predicate,tuple((role,_owned_operand_key(child)) for role,child in
                (fields if fields is not None else value.roles)))
    if isinstance(value,Form):
        return ('form',value.op,tuple(_owned_operand_key(child) for child in value.args),
                value.var,_owned_operand_key(value.domain))
    return value


def active_symbolic_question(g,words,text):
    """Use a retained native operation's identity/role shape for a question.

    This is a query adapter over existing active occurrences, not a lexical
    binding or a guessed synonym. Only explicit present-tense auxiliary
    questions with an independently decoded participant are eligible. A
    morphology candidate can select a retained source form, never assert it.
    """
    from .world import Gap
    from .model import Var, atom
    from .reasoning import semantic_key,free_vars
    from .reading import event_marked_arguments
    from .situations import native_at
    w=g.w;attention=getattr(w,'active_attention',None)
    if not getattr(w,'active_reading',False) or w.chronological or attention is None:return None
    low=[t.lower() for t in words]
    quantity=low[:3] in (['how','much','does'],['how','much','do'])
    wh=quantity or low[:2] in (['what','does'],['what','do'],['who','does'],['who','do'])
    offset=3 if quantity else 2 if wh else 1
    if not wh and low[:1] not in (['does'],['do']):return None
    if len(words)<offset+2:return None
    current=getattr(w,'active_open_context',None);matches=[]
    if len(attention.action_keys)>128:raise Gap('symbolic_question_budget',{'resolution_status':'exhausted'})
    for key in attention.action_keys:
        target=attention.targets[key]
        if not attention._source_current(w,*key):continue
        scope=target.get('scope')
        if scope is not None and (not current or current['source']!=scope[0]):continue
        if scope is None and current:continue
        surface,roles=target['action']
        if 'subject' not in roles:continue
        if quantity and not isinstance(roles.get('object'),Number):continue
        if wh and low[0]=='who' and isinstance(roles.get('object'),Number):continue
        for i in range(offset+1,len(words)):
            if low[i] in w.forms:continue  # never override a grounded frame
            link=related_action_forms(low[i],surface)
            if link is None or (wh and 'object' not in roles):continue
            if not wh and bool(words[i+1:])!=('object' in roles):continue
            trial=w.fork();gg=type(g)(trial)
            def nominal(chunk,ref):
                if isinstance(ref,Number):
                    # Construct the same typed value, including an explicitly
                    # unresolved unit, without asserting that unit's meaning.
                    value=gg.quantity_operand(chunk,text,'object')
                    if not isinstance(value,Number):raise Gap('symbolic_quantity_query_unresolved')
                    return value
                conceptual=not isinstance(ref,Ref) or ref.sort=='kind'
                return gg.np(chunk,text,query=True,as_kind=conceptual,concept=conceptual,allow_new=False,allow_label=True)
            try:
                subject=nominal(words[offset:i],roles['subject'])
                # Surface-form similarity alone is not enough to choose a
                # different participant's homonymous native action.
                retained_subject=roles['subject']
                from .nominals import is_pending
                if is_pending(retained_subject):
                    identity=dict(retained_subject.roles)['identity']
                    parsed_identity=dict(subject.roles).get('identity') if is_pending(subject) else subject
                    if parsed_identity!=identity:continue
                    # Select the original nominal occurrence, including its
                    # open modifier/type obligations and source positions.
                    # Merely naming it cannot certify its unknown head.
                    subject=retained_subject
                elif _owned_operand_key(subject)!=_owned_operand_key(retained_subject):continue
                tail=words[i+1:];parsed_object=None
                if tail:
                    guard=target.get('context_guard')
                    address=target.get('role_addresses',{}).get('subject',())
                    try:
                        owner=native_at(guard,tuple(address[:-1])) if guard is not None and address else None
                    except (KeyError,IndexError,TypeError,AttributeError):
                        # A role path is meaningful only relative to its
                        # recorded owner. Do not substitute another context
                        # when a retained nested guard has a different root.
                        continue
                    attachment=dict(owner.roles).get('attachment') if isinstance(owner,Atom) else None
                    if wh or attachment is not None:
                        # Fixed marked operands select an existing owned
                        # interaction. Decode the entire span through the
                        # same constructor as the source, without assigning
                        # a guessed destination/agent role or dropping it.
                        if attachment is None:continue
                        try:marked=event_marked_arguments(gg,tail,text)
                        except Gap as exc:
                            from .grounding import blocking_gap
                            if wh or blocking_gap(exc):raise
                            marked={}
                        # A literal inquiry may omit the attachment. Keep
                        # its established typed object decoder and full
                        # owner; an explicit marker must match exactly.
                        if wh or 'attachment' in marked:
                            expected={'attachment'} if wh else {'object','attachment'}
                            if set(marked)!=expected or any(free_vars(v) for v in marked.values()):continue
                            if _owned_operand_key(marked['attachment'])!=_owned_operand_key(attachment):continue
                            parsed_object=marked.get('object')
                fields={'subject':subject,'surface':surface}
                if 'object' in roles:
                    fields['object']=(Var('answer','quantity' if quantity else 'any') if wh else
                                      parsed_object if parsed_object is not None else nominal(tail,roles['object']))
                n=atom('unresolved_action',**fields)
                if target.get('context_guard') is not None:n=atom('described_part',content=n,context=target['context_guard'])
                if scope is not None:n=atom('described_part',content=n,context=scope[1])
                matches.append((link=='exact_surface',n,trial))
            except Gap:continue
    if not matches:return None
    exact=[v for v in matches if v[0]];matches=exact or matches
    if len({semantic_key(n) for _,n,_ in matches})!=1:raise Gap('symbolic_question_ambiguous')
    _,n,trial=matches[0]
    w.interpretation_refs.extend(trial.interpretation_refs)
    return n,False


def active_passive_question(g,words,text):
    """Select an explicit passive role from a retained open interaction.

    This adapts a question to an already owned native shape. The complete
    marked operand and returned context remain in the query; no passive
    sense, agent, event or lexical equivalence is inferred here. A passive
    patient is never promoted to an actor, and an unmentioned modifier or
    marked operand stays in the description guard.
    """
    from .model import Number,Var,atom
    from .reasoning import semantic_key,free_vars
    from .reading import event_marked_arguments,event_marker_inventory,split_event_frequency
    from .nominals import pending_semantic_roles
    from .lexical_reconciliation import rank_labels,record_selection
    from .world import Gap
    w=g.w;attention=getattr(w,'active_attention',None)
    low=[word.lower() for word in words]
    be={'am','is','are','was','were'}
    if (not getattr(w,'active_reading',False) or w.chronological or attention is None
            or len(low)<3):return None
    wh=low[0] in {'who','what'}
    # An active subject question and an explicit passive BY question select
    # the same grammatical participant. Preserve the owned passive carrier:
    # this does not implement the unfamiliar verb, assert an active event or
    # equate BY with another marker. Method operands are excluded below.
    active_subject=wh and low[1] not in be|{'do','does','did','can','may','will','would','should','must'}
    active_polar=not wh and low[0] in {'do','does','did'}
    active_voice=active_subject or active_polar
    if not active_voice and (wh and low[1] not in be or not wh and low[0] not in be):return None
    markers=event_marker_inventory(g)
    def query_operand(value,path=()):
        if isinstance(value,Atom):
            pending=pending_semantic_roles(value) is not None
            return atom(value.predicate,**{role:Var('@source_position:'+':'.join(map(str,(*path,role))),'any')
                        if pending and role in {'start','end'} else query_operand(child,(*path,role))
                        for role,child in value.roles})
        if isinstance(value,Form):
            return Form(value.op,tuple(query_operand(child,(*path,i)) for i,child in enumerate(value.args)),value.var,query_operand(value.domain,(*path,'domain')))
        return value
    def source_is_past(source,address):
        """Whether the exact retained occurrence sits under a past envelope."""
        record=w.active_roots.get(source,{})
        node=record.get('root')
        for step in (None,*address):
            if isinstance(node,Form) and node.op=='past' and node.var is None:return True
            if step is None:continue
            if isinstance(node,Atom) and isinstance(step,str):node=dict(node.roles).get(step)
            elif isinstance(node,Form) and type(step) is int and step<len(node.args):node=node.args[step]
            else:return False
        return False
    def retained_modifier(target):
        for node in (target.get('context_guard'),target.get('fragment')):
            if isinstance(node,Atom):
                value=dict(node.roles).get('modifier')
                if value is not None:return value
        return None
    def question_key(value):
        """Owned operand identity apart from source-position provenance.

        Only unitless numeric ``start``/``end`` metadata is a source offset.
        A semantic interval endpoint or a quantity keeps its role and unit.
        """
        if isinstance(value,Atom):
            fields=[(k,v) for k,v in value.roles
                    if not (k in {'start','end'} and isinstance(v,Number) and not v.unit)]
            return ('atom',value.predicate,tuple((k,question_key(v)) for k,v in fields))
        if isinstance(value,Form):
            return ('form',value.op,tuple(question_key(child) for child in value.args),
                    value.var,question_key(value.domain))
        return value
    def lexical_link(word,surface):
        link=related_action_forms(word,surface,extended=True)
        if link is None:return None
        rows=rank_labels(word,[surface],verbs=True)
        return {**(rows[0] if rows else {'source':word,'target':surface,
                'basis':link,'approximate':link not in {'exact_surface','regular_form_candidate'}}),
                'category':'action','role_conditioned':True}
    current=getattr(w,'active_open_context',None);matches={};visited=0
    question_past=((low[1] in w.seed.get('completed_forms',()) or
                    len(low[1])>4 and low[1].endswith('ed')) if active_subject else
                   low[0]=='did' if active_polar else
                   (low[1] if wh else low[0]) in {'was','were'})
    for key in attention.action_keys:
        target=attention.targets[key]
        scope=target.get('scope')
        if scope is not None and (not current or current['source']!=scope[0]):continue
        if scope is None and current:continue
        surface,original_roles=target['action']
        if ('patient' not in original_roles
                or not set(original_roles)<={'patient','attachment'}):continue
        # Tense is part of the question's meaning. A present question does not
        # select a past occurrence, and a past question does not invent one.
        if source_is_past(key[0],key[1])!=question_past:continue
        shapes=[]
        if active_subject:
            lexical=lexical_link(low[1],surface)
            if lexical is not None:
                shapes.append(('attachment',words[2:],None,'by',lexical))
        elif active_polar:
            for index in range(2,len(low)-1):
                lexical=lexical_link(low[index],surface)
                if lexical is not None:
                    shapes.append(('attachment',words[index+1:],words[1:index],'by',lexical))
        elif wh:
            lexical=lexical_link(low[2],surface)
            if lexical is not None:
                shapes.append(('patient',words[3:],None,
                               low[3] if len(low)>=4 and low[3] in markers else None,lexical))
            if len(low)>=4 and low[-1] in markers:
                lexical=lexical_link(low[-2],surface)
                if lexical is not None:shapes.append(('attachment',words[2:-2],None,low[-1],lexical))
        else:
            # A similar word inside the patient noun is only a boundary
            # proposal. Try every related position through the owned roles;
            # never let the first spelling candidate hide the actual verb.
            for index in range(2,len(low)):
                lexical=lexical_link(low[index],surface)
                if lexical is not None:shapes.append(('patient',words[index+1:],words[1:index],None,lexical))
        if not shapes:continue
        if not attention._source_current(w,*key):continue
        visited+=1
        if visited>128:raise Gap('symbolic_question_budget',{'resolution_status':'exhausted'})
        refined,_=attention.refined(key[0],key[1],target['fragment'])
        view=guarded_action_view(refined,instances=True)
        # One coherent refined view is validated and then used in the query.
        if view is None:continue
        roles=dict(view['action'][1])
        if ('patient' not in roles or not set(roles)<={'patient','attachment'}
                or 'subject' in roles or 'agent' in roles):continue
        retained_patient=roles['patient']
        retained_attachment=roles.get('attachment')
        if retained_attachment is not None and (
                not isinstance(retained_attachment,Atom)
                or retained_attachment.predicate!='marked_argument'):continue
        if active_voice:
            # BY + a controlled action is a means, not an actor. Only a
            # nominal participant can supply the active subject slot.
            attached=dict(retained_attachment.roles) if isinstance(retained_attachment,Atom) else {}
            value=attached.get('value')
            from .relational import contract
            native=contract(w,value) or {}
            nominal=(isinstance(value,Ref) and value.sort in {'entity','kind'} or
                     isinstance(value,Atom) and (value.predicate=='unresolved_nominal'
                        or native.get('returns_from') is not None
                        or native.get('referential_slot')))
            if attached.get('marker')!='by' or not nominal:continue
        for role,chunk,subject_words,requested_marker,lexical in shapes:
            if role=='attachment' and not chunk:continue
            if requested_marker is not None:
                # The requested marker is a constraint, not a hint. A retained
                # TO operand never answers a BY question.
                marker=(dict(retained_attachment.roles).get('marker')
                        if isinstance(retained_attachment,Atom) else None)
                if marker!=requested_marker:continue
            trial=w.fork();gg=type(g)(trial)
            try:
                if not wh and not active_voice:
                    subject=gg.np(subject_words,text,query=True,allow_new=False)
                    if _owned_operand_key(subject)!=_owned_operand_key(retained_patient):continue
                if chunk:
                    if role=='attachment':
                        conceptual=not isinstance(retained_patient,Ref) or retained_patient.sort=='kind'
                        # This is a reference to an already owned patient,
                        # not a request to reconstruct a generic category.
                        # Forcing AS_KIND would reparse an abbreviated name
                        # ("the inner core") as a fresh label, or turn the
                        # retained whole noun's modifier into a new structure.
                        parsed=gg.np(chunk,text,query=True,concept=conceptual,as_kind=False,allow_new=False,allow_label=True)
                        if free_vars(parsed) or question_key(parsed)!=question_key(retained_patient):continue
                    else:
                        split=split_event_frequency(gg,chunk)
                        rest=chunk
                        if split is not None and split[0]==0:
                            retained=retained_modifier(target)
                            if retained is None or question_key(split[1])!=question_key(retained):continue
                            rest=chunk[1:]
                        if rest:
                            marked=event_marked_arguments(gg,rest,text)
                            if set(marked)!={'attachment'}:continue
                            if retained_attachment is None or question_key(marked['attachment'])!=question_key(retained_attachment):continue
                selected_actor=None
                if active_polar:
                    actor=dict(retained_attachment.roles)['value']
                    conceptual=not isinstance(actor,Ref) or actor.sort=='kind'
                    selected_actor=gg.np(subject_words,text,query=True,concept=conceptual,
                                         as_kind=conceptual,allow_new=False,allow_label=True)
                    if free_vars(selected_actor) or question_key(selected_actor)!=question_key(actor):continue
            except Gap:continue
            fields=dict(roles)
            if role=='patient':
                fields['patient']=Var('answer','any') if wh else retained_patient
            else:
                # Keep the requested marker in the query. The value is the only
                # selected part; the retained marker is not silently reused.
                fields['attachment']=atom('marked_argument',marker=requested_marker,
                                          value=selected_actor if active_polar else Var('answer','any'))
            content=atom('unresolved_action',surface=surface,**fields)
            content=query_operand(content)
            # Each binding carries the actual full owner. This also permits all
            # matching patients across independent sources, without choosing one.
            if target.get('context_guard') is not None:
                content=atom('described_part',content=content,context=Var('@context','meaning'))
            if scope is not None:content=atom('described_part',content=content,context=scope[1])
            # Role selection stays inside the retained temporal envelope.
            # Scoped source projections preserve past even for a participant
            # variable; dropping it would ask for a present relationship.
            if source_is_past(key[0],key[1]):content=Form('past',(content,))
            record_selection(trial,lexical)
            if active_voice:
                trial.interpretation_refs.append('query_owned_voice:passive_by_to_active_subject')
            matches.setdefault((semantic_key(content),semantic_key(target.get('context_guard'))),
                               (content,role,tuple(trial.interpretation_refs),lexical))
    if not matches:return None
    exact={key:value for key,value in matches.items() if value[3]['source']==value[3]['target']}
    matches=exact or matches
    if len(matches)!=1:
        for source in {value[3]['source'] for value in matches.values()}:
            alternatives=[value[3] for value in matches.values() if value[3]['source']==source]
            if any(row['source']!=row['target'] for row in alternatives):
                record_selection(w,{'source':source,'target':None,'category':'action',
                    'basis':'competing_forms','approximate':True,'selection':'unresolved',
                    'role_conditioned':True,'candidates':alternatives})
        raise Gap('symbolic_question_ambiguous',{'resolution_status':'ambiguous',
            'candidates':[encode(value[0]) for value in matches.values()]})
    node,role,interpretation,_=next(iter(matches.values()))
    w.interpretation_refs.extend(interpretation)
    w.interpretation_refs.append('query_owned_role:'+role)
    return node,False
