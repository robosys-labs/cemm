"""Source-local concept handles and native interaction rehearsal.

A handle is not a fact. Its meaning is the accumulated source graph, typed
relationships and open dependencies. No new truth store or world witness.
"""
from .model import Atom, Form, Ref, Number, encode, decode
from .grounding import atoms, constraints
from .acquisition import observation_roles, observational_models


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


def attestation(world, ref, at=None):
    """Recover a handle from the existing source graph or retained fragment.

    The latter only licenses continued reference; it is never proof evidence.
    """
    at=world.step if at is None else at
    if ref.sort!='kind':return None
    for trace,(node,_) in reversed(world.claims.items()):
        if world.traces[trace].step<=at and ref in references(node):
            return ('concept_reference:'+trace,trace)
    for gap in reversed(world.gaps):
        if gap['step']<=at and ref in references(decode(gap['detail'].get('meaning'))):
            return ('concept_fragment:'+gap['input'],None)
    return None


def constituent_attestation(world, label, at=None):
    """A previously seen modifier can be a newly defined conceptual label.

    This is source-local identity evidence only, not a category assertion or
    a general license to interpret the modifier as a noun. Use it only when
    a later explicit classification independently establishes that reading.
    """
    at=world.step if at is None else at
    from .nominals import shape
    for tr,root in reversed(list(retained_sources(world,at))):
        for term in atoms(root):
            if term.predicate!='unresolved_nominal':continue
            r=dict(term.roles);identity=r.get('identity')
            spec=shape(world.seed,identity.name) if isinstance(identity,Ref) else None
            if spec and label in spec['modifiers']:
                return tr
    return None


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
    reasoner=Reasoner(roots,max_work=16000);models=[]
    for root,kinds,guards,rows,mode,native,trace in candidates.values():
        proof=reasoner.query(root.node)
        if proof.status!='supported' or not proof.complete or not proof.proof or not all(reasoner.verify(p) for p in proof.proof):
            omitted.append({'meaning':encode(root.node),'reason':'disputed_source' if proof.status=='conflict' else 'unverified_source','source_trace':trace});continue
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
    reasoner=Reasoner(roots,max_work=16000,hypothetical=True)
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
            if open_action_subtypes:
                # A retained entity already has a native type graph. Preserve
                # that identity and its source proofs instead of replacing it
                # by an arbitrary category or inventing another participant.
                category_map.update({ref:ref for _,ref in node.roles
                                     if isinstance(ref,Ref) and ref in world.entities})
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
    from .acquisition import surface_relation
    from .reasoning import semantic_key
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
        relation=surface_relation(world,surface,m['surface'],extended=morphology) if variants else None
        form_match='exact_surface' if m['surface']==surface else relation['relation'] if relation else None
        if not form_match or set(m['roles'])!=set(roles):continue
        evidence={};actual={k:categories[v] for k,v in roles.items()}
        for k,expected in m['roles'].items():
            if actual[k]==expected:evidence[k]=()
            elif subtypes:
                state,proof=kind_evidence(world,actual[k],expected.name,world.step)
                if state is not True:break
                evidence[k]=proof
            else:break
        else:
            matches.append(m);matches_evidence[m['id']]=(form_match,evidence,relation or {'relation':'exact_surface','evidence':[],'reviewed':True})
    if not matches:return result
    if subtypes or variants:
        result['assumption_scope']='explicit hypothetical occurrence; matched source roles (including proven subtypes) and regular form candidates assume a shared sense, not lexical equivalence'
        result['matched_models']=[m['id'] for m in matches]

    # Explicitly supplied trigger is hypothetical evidence, never a source fact.
    roots=[];by_id={};assumption=Root('open-action:assumption','hypothetical','assumed described action',source,'assumption')
    for m in matches:
        mapping={m['roles'][k]:v for k,v in roles.items()}
        def bind(n):
            if isinstance(n,Ref):return mapping.get(n,n)
            if isinstance(n,Atom):return atom(n.predicate,**{k:bind(v) for k,v in n.roles})
            if isinstance(n,Form):return Form(n.op,tuple(bind(v) for v in n.args),n.var,bind(n.domain))
            return n
        content=trial.normalize(bind(m['result']));root=Root(m['id'],world.source,world.traces[m['id']].text,Form('if',(source,content)),'assumption')
        roots.append(root);by_id[root.id]=(m,mapping,content)
    reasoner=Reasoner([*roots,assumption],max_work=4096,hypothetical=True)
    proposals={};conclusions={};relations={};receipts=[]
    for root in roots:
        m,mapping,content=by_id[root.id];proof=reasoner.query(content)
        verified=bool(proof.proof) and all(reasoner.verify(p) for p in proof.proof)
        receipts.append({'model':root.id,'meaning':encode(m['meaning']),'binding':encode(tuple(mapping.items())),
                         'proof':encode(proof.proof),'proof_verified':verified,'proof_status':proof.status,
                         'source_trace':world.explain_trace(tuple(dict.fromkeys((*m['dependencies'],*(t for proof in matches_evidence[m['id']][1].values() for t in proof))))),
                         **({'surface_match':matches_evidence[m['id']][0],
                             'surface_relation':matches_evidence[m['id']][2],
                             'role_type_evidence':{k:list(v) for k,v in matches_evidence[m['id']][1].items()}} if subtypes or variants else {})})
        if proof.status=='conflict':
            result.update(status='disputed',effect_gap='competing_action_results',source_models=receipts);return result
        if proof.status!='supported' or not proof.complete or not verified:
            result.update(effect_gap='unverified_action_consequence',source_models=receipts);return result
        if m['mode']=='relation':relations[semantic_key(content)]=content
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
                  conditional_relations=encode(list(relations.values())),
                  effect_gap='unmodeled_action_footprint',question='What other states or resources can this action change?')
    return result


def rehearse_observed_action(world, source, categories, read, trial, model_id):
    """Explicit hypothetical application of one current observational model.

    Derive all effects against the same initial state with the existing exact
    arithmetic and atomic write validator. Association never becomes proof.
    """
    from .audit import verify_transitions
    from .transitions import validated_writes,actual_instance
    from .quantities import calculate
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
            if op=='assign':value=effect['value']
            else:
                values={v for v,_ in read(ref,slot)}
                if len(values)!=1:
                    result.update(effect_gap='unresolved_observational_input',question=f"What is the initial {effect['role']} {slot}?");return result
                initial=next(iter(values))
                if op=='invert':
                    if type(initial) is not bool:raise ValueError('boolean_type')
                    value=not initial
                elif op=='rate':value=calculate('add',initial,calculate('mul',effect['value'],duration))
                else:value=calculate(op,initial,effect['value'])
            writes.append((ref,slot,value,'prediction:observational_hypothesis'))
        writes=validated_writes(trial.seed,writes,lambda ref:actual_instance(trial,ref),read)
    except (Gap,ValueError,TypeError,ArithmeticError) as exc:
        result.update(status='incompatible',effect_gap=str(exc));return result
    result.update(modeled_status='compatible',evaluated_effects=encode(writes))
    return result


def rehearse_consequences(world, assumptions, queries, *, max_work=4096):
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
    base=Reasoner(roots,max_work=max_work)
    assumption_rows=[];added=[]
    for i,node in enumerate(assumptions,1):
        root=Root('hypothesis:'+str(i),'hypothetical','explicit supposition',node,'assumption')
        assessment=base.query(node)
        assumption_rows.append({'id':root.id,'meaning':encode(node),'source_status':assessment.status})
        added.append(root)
    reasoner=Reasoner([*roots,*added],max_work=max_work,hypothetical=True)
    results=[]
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
    disputed=any(reasoner.query(n).status=='conflict' for n in assumptions)
    return {'mode':'hypothetical','actual_occurrence':False,'committed':False,'source_step':world.step,
            'assumptions':assumption_rows,'assumptions_disputed':disputed,'results':results,
            'source_open_dependencies':[{'input':g['input'],'reason':g['reason']} for g in active_gaps(world)],
            'status':'disputed' if disputed or any(r['status']=='conflict' for r in results) else
                     'underdetermined' if any(r['status']=='unknown' or not r['search_complete'] or not r['proof_verified'] for r in results) else 'conditional_support'}


def functional_models(world, concept):
    """Discover positive source descriptions, not occurrence laws.

    Each role has its own domain and identity, including distinct bound
    variables of the same category. The source proof authenticates the
    description; it does not certify execution or resource sufficiency.
    """
    from .audit import verify_transitions
    from .reasoning import Reasoner,semantic_key,free_vars
    from .grounding import digest
    from .transitions import role_types,occurrence_bearers
    from .relational import kind_evidence
    from .model import Var,Number,atom
    from .world import Gap
    if not verify_transitions(world)['valid']:raise Gap('simulation_source_audit_failed')
    roots,provenance=world.projected();out={};reasoner=None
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
        if reasoner is None:reasoner=Reasoner(roots,max_work=16000)
        proof=reasoner.query(n)
        if proof.status!='supported' or not proof.complete or not proof.proof or not all(reasoner.verify(p) for p in proof.proof):continue
        inheritance=None
        if inherited:
            classification=atom('isa',subject=concept,kind=controller)
            category_proof=reasoner.query(classification)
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


def action_rule_parts(node):
    """An open action identity and an explicitly stated consequence.

    This is not a definition of the complete action. Exact role/category
    identity is required; do not collapse homonyms, bind missing arguments,
    or infer effects from temporal association, purpose or co-occurrence.
    """
    from .language import unresolved
    if not isinstance(node,Form) or node.op!='if':return None
    guard,result=node.args
    if not isinstance(guard,Atom) or guard.predicate!='unresolved_action' or unresolved(result):return None
    roles=dict(guard.roles);surface=roles.pop('surface',None)
    if not isinstance(surface,str) or not surface or not set(roles) in ({'subject'},{'subject','object'}):return None
    if any(not isinstance(v,Ref) or v.sort!='kind' for v in roles.values()) or len(set(roles.values()))!=len(roles):return None
    # Keep the result within the original participant roles, not an unbound
    # third entity or a quantifier whose witness would be fabricated.
    if not set(references(result))<=set(roles.values()):return None
    # Each independently owned result is retained separately. The existing
    # per-kind reference markers cannot distinguish repeated indefinites in
    # different conjuncts; do not use them to invent a shared witness.
    if not isinstance(result,Atom) and not (isinstance(result,Form) and result.op=='not' and isinstance(result.args[0],Atom)):return None
    return guard,result


def _relational_action_result(world,node,at):
    """Typed source consequences that are descriptions, never state writes."""
    from .relational import contract,kind_evidence,description_report
    from .transitions import role_types
    if isinstance(node,Form):
        if node.op=='and':
            parts=[_relational_action_result(world,v,at) for v in node.args]
            return tuple(dict.fromkeys(t for proof in parts for t in proof)) if all(p is not None for p in parts) else None
        if node.op=='not' and isinstance(node.args[0],Atom):return _relational_action_result(world,node.args[0],at)
        return None
    if not isinstance(node,Atom):return None
    roles=dict(node.roles);spec=world.seed['frames'].get(node.predicate)
    native=contract(world,node)
    if node.predicate=='has':expected={'subject':'entity','object':'entity'}
    elif node.predicate=='in':expected={'subject':'entity','object':'place'}
    elif spec and spec.get('stative'):expected=role_types(spec)
    elif native:
        status,proof,_=description_report(world,node,at)
        return proof if status is True else None
    else:return None
    if set(roles)!=set(expected):return None
    dependencies=[]
    for role,kind in expected.items():
        status,proof=kind_evidence(world,roles[role],kind,at)
        if status is not True:return None
        dependencies.extend(proof)
    return tuple(dict.fromkeys(dependencies))


def action_rules(world, at=None):
    """Auditable conditional evidence over exact, still-open action handles.

    Direct state results and independently typed relational consequences use
    the same source receipt. Relations never become executable assignments.
    """
    from .transitions import state_rows, state_value, result_assignments
    from .relational import kind_evidence, description_report
    from .reasoning import free_vars
    from .world import Gap
    at=world.step if at is None else at
    def assignments(n):
        return result_assignments(world.seed['frames'].get(n.predicate,{}),dict(n.roles)) if isinstance(n,Atom) else None
    for tr,raw in retained_sources(world,at):
        parts=action_rule_parts(raw)
        if parts is None or free_vars(raw) or not constraints(world,raw):continue
        guard,result=parts;roles=dict(guard.roles);surface=roles.pop('surface');deps=[tr]
        # Concept labels are not individual binders. Require an explicitly
        # resolved local reference for every effect/conclusion bearer.
        if any('conditional_participant:'+ref.name not in world.traces[tr].interpretation for ref in references(result)):continue
        for ref in roles.values():
            status,proof=kind_evidence(world,ref,'entity',at)
            if status is not True:break
            deps.extend(proof)
        else:
            state,proof,_=description_report(world,result,at)
            if state is not True:continue
            deps.extend(proof)
            rows=assignments(result);mode='transition'
            if rows is None:rows=state_rows(result);mode='inference'
            if rows is None:
                relational=_relational_action_result(world,result,at)
                if relational is None:continue
                deps.extend(relational);rows=();mode='relation'
            if len(rows)>32 or any(r not in roles.values() for r,_,_ in rows):continue
            try:rows=tuple((r,slot,state_value(world.seed,slot,v)) for r,slot,v in rows)
            except (Gap,ValueError,TypeError,ArithmeticError):continue
            if len({(r,slot) for r,slot,_ in rows})!=len(rows):continue
            yield {'id':tr,'guard':guard,'result':result,'meaning':raw,'surface':surface,'roles':roles,'mode':mode,'rows':rows,'dependencies':tuple(dict.fromkeys(deps))}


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
        from .reasoning import negate,semantic_key
        relational={semantic_key(m['result']) for m in models if m['mode']=='relation'}
        disputed=any(len(v)>1 for v in outcomes.values()) or any(semantic_key(negate(m['result'])) in relational for m in models if m['mode']=='relation')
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
                               **({'conditional_relation':encode(m['result'])} if m['mode']=='relation' else {}),
                               'source_trace':world.explain_trace(m['dependencies'])} for m in models],
                    'candidate_contracts':candidates,'lexically_resolved':False,
                    'scope':'exact role categories; shared sense across sources is a hypothesis'})
    return out+observational_models(world,surface)


def related_action_forms(left,right,*,extended=False):
    """Conservative regular morphology hypothesis, never a lexical lesson."""
    from .acquisition import regular_forms
    if left==right:return 'exact_surface'
    def bases(word):
        possible={word,word[:-1],word[:-2],word[:-3]+'y'}
        return {b for b in possible if b and b.isalpha() and word in {f for f,_ in regular_forms(b)}}
    regular=bases(left)&bases(right)
    if not extended:return 'regular_form_candidate' if len(regular)==1 else None
    # More permissive inflection *hypotheses*, never lexical aliases. Do
    # not extend the reviewed regular_forms() acquisition contract, and do
    # not select one shared base when several are possible.
    from .operation_roles import surface_bases
    matches=surface_bases(left)&surface_bases(right)
    return ('regular_form_candidate' if matches==regular else 'inflection_candidate') if len(matches)==1 else None


def behavior_comparisons(world,surface,*,rules=None):
    """Compare explicit source expectations with bounded observation windows.

    This is a comparison of retained reports, not a verified occurrence or
    causal identification. No mutation, alias, or state assignment is made.
    """
    from .acquisition import observation_samples,surface_relation
    from .audit import verify_transitions
    from .world import Gap
    rules=list(action_rules(world)) if rules is None else rules
    relevant=[(m,surface_relation(world,surface,m['surface'],extended=False)) for m in rules if m['rows']]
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
                    'form_scope':('exact_surface' if all(link['relation']=='exact_surface' for _,link in matches) else
                                  'reviewed_paradigm' if all(link['reviewed'] for _,link in matches) else 'regular_form_candidate'),
                    'surface_relations':[{'source_surface':m['surface'],**link} for m,link in matches],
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


def settle_nominals(world, node, graph, at):
    """Resolve exact concept handles using positive source/seed type paths.

    Candidate head metadata alone can never license a replacement. Rebuild
    only native operands; preserve every scope and binder in the original tree.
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
    if unresolved(resolved):return None,(),()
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


def changed_type_dependencies(world,graph,negative):
    """Invalidate descendants of changed positive or signed taxonomy edges.

    Reverse ancestry is computed from both graphs so removal and replacement
    are as safe as addition. A changed expected kind also invalidates its
    role evidence. The snapshot is derived solely from the native graph.
    """
    current={k:tuple(v) for k,v in graph.items()};signed={k:tuple(v) for k,v in negative.items()}
    prior=getattr(world,'_derived_binding_types',None)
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
