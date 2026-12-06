"""Open action lifecycle on the descriptive consensus frontier.

Reuse the source decoder, native conditional models, type proofs and rehearsal.
No new lexical entry, causal assertion, complete action contract, or actual
state transition is licensed by an explicit source consequence.
"""
from .model import Atom, Form, Ref, atom, encode, decode
from .external_learning import open_action_source, retain_action_model
from .concepts import action_rule_parts, action_rules, simulate_sequence, related_action_forms, references, conditional_result_ownership
from .relational import kind_evidence
from .reasoning import WorkLimit
from .world import Gap

ERRORS=(Gap,WorkLimit,ValueError,TypeError,KeyError)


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
        if parts and conditional_result_ownership(world,*parts,refs) is None:return None
    except ERRORS:return None
    return node if node in retained else None


def project_operations(rows,consensus,*,limit,scoped=False):
    """Materialize only independently grounded, revalidated source models.

    Model sources are separate from uses. Derive hypothetical consequences for
    positive descriptive uses; preserve even a fully modeled use as open.
    Work is capped separately from graph transitions. Source-relative views
    are disposable and reevaluated when new definitions or disputes arrive.
    """
    selected=[(r,decode(r['open_operation'])) for r in rows if 'open_operation' in r]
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
        if row['index'] in resolution_by_unit:entry['reference_resolution']=resolution_by_unit[row['index']]
        deps.append(entry)
        if not spend():entry['status']='operation_budget';continue
        role_evidence=[(k,*kind_evidence(world,v,'entity',world.step)) for k,v in roles.items()]
        entry['role_evidence']=[{'role':k,'status':state,'proof':list(proof)} for k,state,proof in role_evidence]
        if not all(state is True for _,state,_ in role_evidence):entry['status']='open_role_grounding';continue
        if not parts:uses.append((entry,roles));continue
        try:
            trial=world.fork();trial.step+=1;trial.input_id=f'hypothetical:operation:{row["index"]}'
            trial.interpretation_refs.clear();trial.holes.clear()
            model=retain_action_model(trial,row['text'],node)
            if not model:raise Gap('operation_model_missing')
            rules[model['id']]=row['index'];world=trial
            entry.update(status='partial_operation_model',model_units=[row['index']],
                         mode=model['mode'],outcomes=encode(model['rows']))
        except ERRORS as exc:entry.update(status='open_model_validation',reason=str(exc))
    if not rules:return result
    if result['operation_budget_exhausted']:return result
    # Revalidate after all rule sources are present, with the current type
    # evidence. Never admit an unresolved operation to consensus.closed_world.
    current={m['id']:m for m in action_rules(world) if m['id'] in rules}
    if not current:return result
    result['operation_world']=world
    # A known conditional with an unresolved result may change the same
    # operation's effect model. Preserve its guard rather than silently
    # dropping it. Mere scoped uses (modal, negative, temporal) are not rules.
    resolved_units={rules[t] for t in current}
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
            if isinstance(surface,str) and related_action_forms(entry['surface'],surface,extended=scoped)
            and (expected is None and scoped or expected is not None and set(roles)==set(expected) and all((scoped and isinstance(expected[k],Var)) or (isinstance(expected[k],Ref)
            and kind_evidence(world,roles[k],expected[k].name,world.step)[0] is not False) for k in roles))})
        if unresolved:
            entry.update(status='open_operation_evidence',unresolved_units=unresolved);continue
        key=entry['surface'],tuple(sorted(roles.items()))
        if key not in cache:
            if not spend():entry['status']='operation_budget';continue
            try:
                action=atom('unresolved_action',surface=entry['surface'],**{r:Ref(r) for r in roles})
                prediction=simulate_sequence(world,[action],participants=roles,
                                             open_action_subtypes=True,open_action_variants=True,open_action_morphology=scoped)
                step=prediction['steps'][0]
                units=sorted({rules[t] for t in step.get('matched_models',[]) if t in current})
                cache[key]=(step,units)
            except ERRORS as exc:cache[key]=({'effect_gap':str(exc),'status':'underdetermined'},[])
        step,units=cache[key]
        entry.update(status='partial_operation_reuse' if step.get('modeled_status')=='compatible' and units else
                            'competing_operation_models' if step.get('status')=='disputed' else 'open_operation',
                     model_units=units,rehearsal=step)
    return result
