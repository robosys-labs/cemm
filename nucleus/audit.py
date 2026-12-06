"""Independent checker for the bounded transition profile.

Checks the admitted semantic claims, not the faithfulness of an English parse.
Reconstructs expected slot writes and event occurrences without calling admit,
set_slot, projected, or the transition executor. Source trust is separate.
"""
from .model import Atom, Form, Ref, Number, atom
from .transitions import effects, state_value, state_exclusion, concept_grounded, role_shape, role_types, possible_changes, occurrence_bearers
from .world import Gap


def _check(world, at=None):
    at = world.step if at is None else at
    errors = []
    expected = {}
    expected_events = []
    expected_assertions = []
    expected_invalidations={};expected_footprints={};phases={};position=(0,0)
    used = set()
    unresolved = set()
    by_root={}
    from .situations import plan
    for root,children in world.compositions.items():
        if root not in world.claims:errors.append('missing_composition_root');continue
        leaves,_,_,_,_=plan(*world.claims[root])
        for child,(_,_,phase) in zip(children,leaves):phases[child]=phase
    for key,trace in world.traces.items():
        if trace.rule.startswith('frame_effect:') and trace.dependencies:by_root.setdefault(trace.dependencies[0],[]).append(key)
    def pos(row):return row[0],phases.get(row[-1],0)
    from .open_paths import checked_address
    for gap in world.gaps:
        if (gap['step'] > at or not world.chronological
                or not (gap['detail'].get('possible_location_change') or gap['detail'].get('open_interactions'))):
            continue
        try:
            address = checked_address(world,gap)
        except Gap:
            errors.append('invalid_open_path_receipt')
            continue
        if address is None:
            continue
        trace = gap['detail']['possible_location_change']['trace']
        phases[trace] = world.traces[trace].phase
        expected_invalidations.setdefault(address,[]).append((gap['step'],trace))
    def existed(ref, step):
        # Reconstruct existence at the claim's own time; a later entity or a
        # provisional interpretation cannot repair an earlier event receipt.
        if not isinstance(ref,Ref) or ref.sort!='entity':return False
        entity=world.entities.get(ref)
        if entity is None or entity.provisional:return False
        introduced=world.traces.get(entity.introduction)
        return introduced is not None and introduced.step<=step
    def values(ref,slot,strict=True):
        if world.chronological and slot.startswith('count/'):
            from .collections import count_versions
            versions = count_versions(world, ref, slot, position, history=expected,
                                      invalidations=expected_invalidations, position=pos, before=strict)
            return next(reversed(versions.values()))
        rows=[r for r in expected.get((ref,slot),[]) if pos(r)<position or not strict and pos(r)==position]
        if rows and world.chronological:
            invalid=[r for address in ((ref,slot),(ref,'*')) for r in expected_invalidations.get(address,[]) if pos(r)<position or not strict and pos(r)==position]
            if invalid:
                newest=max(map(pos,invalid));causes={r[-1] for r in invalid if pos(r)==newest}
                rows=[r for r in rows if pos(r)>newest or pos(r)==newest and world.traces[r[-1]].rule.startswith('frame_effect:') and causes==set(world.traces[r[-1]].dependencies[:1])]
            if rows:
                latest=max(map(pos,rows));rows=[r for r in rows if pos(r)==latest]
                excluded=[(t,entry[2],tr) for t,node,tr in expected_assertions
                          for entry in [state_exclusion(world.seed,node)]
                          if entry is not None and entry[:2]==(ref,slot)
                          and (pos((t,tr))<position or not strict and pos((t,tr))==position)]
                rows=[row for row in rows if not any(value==row[1] and pos((t,tr))>pos(row) for t,value,tr in excluded)]
        return [(v,tr) for _,v,tr in rows]
    # Source claims are append ordered, including introductions. Every derived
    # write requires an actual source root, declared rule and exact typed value.
    for root, (node, occurrence) in world.claims.items():
        t = world.traces.get(root)
        if t is None:
            errors.append('missing_claim_trace'); continue
        if t.step > at: continue
        phase=phases.get(root,0);position=(t.step,phase)
        if type(t.phase) is not int or t.phase!=phase:errors.append('invalid_claim_phase')
        if t.dependencies or t.rule not in {'source_meaning','introduce_entity'} or t.source != world.source:
            errors.append('invalid_claim_trace'); continue
        from .grounding import atoms, condition_bearer
        from .model import Var
        for term in atoms(node):
            state=dict(term.roles);dimension=state.get('dimension')
            relation=world.seed.get('relations',{}).get(term.predicate,{})
            if term.predicate=='example_of':
                if (set(state)!={'subject','kind','frequency'} or
                        any(not isinstance(state[k],Ref) or state[k].sort!='kind' for k in ('subject','kind')) or
                        not isinstance(state['frequency'],Ref) or state['frequency'].sort!='frequency' or
                        state['frequency'].name not in relation.get('role_values',{}).get('frequency',())):
                    errors.append('invalid_example_classification')
            # Independently check typed declarative domain invariants, including
            # nested description terms. These are not executable state writes.
            for role,dim in relation.get('enum_roles',{}).items():
                if not isinstance(state.get(role),Var):
                    try:state_value(world.seed,dim,state.get(role))
                    except Gap:errors.append('invalid_relation_enum')
            interval=relation.get('quantity_interval')
            if interval:
                from .relational import property_dimension
                from .quantities import interval_compatible
                dimension=property_dimension(world,state.get(interval['property']),t.step)
                unit=world.seed.get('property_units',{}).get(dimension.name) if dimension else None
                if interval_compatible(unit,state.get(interval['lower']),state.get(interval['upper'])) is False:
                    errors.append('invalid_quantity_interval')
            if term.predicate=='designation':
                ref=state.get('subject')
                if isinstance(ref,Ref) and ref.sort in {'situation','event'}:
                    from .situations import situation_source
                    source=situation_source(world,ref,t.step)
                    if not source or 'meaning_reference:'+source not in t.interpretation:
                        errors.append('invalid_situation_designation')
            # Independently check the structural identity of the described
            # role; a later type lesson cannot repair a misbound receipt.
            binding=relation.get('participant_binding')
            if binding:
                content=state.get(binding['meaning']);slot=state.get(binding['role']);owner=state.get(binding['bearer'])
                schema=world.seed['frames'].get(content.predicate,{}) if isinstance(content,Atom) else {}
                operands=dict(content.roles) if isinstance(content,Atom) else {}
                if (set(state)!=set(relation['roles']) or not schema or not isinstance(slot,Ref)
                        or slot.sort!='role' or slot.name not in schema['roles'] or schema['roles'][slot.name]=='meaning'
                        or operands.get(slot.name)!=owner or not role_shape(schema,operands)):
                    errors.append('invalid_participant_description')
            domain_spec=relation.get('state_domain')
            if domain_spec:
                domain=state.get(domain_spec['role']);owner=state.get(domain_spec['bearer'])
                if not isinstance(domain,Form) or domain.op!='or' or not 2<=len(domain.args)<=16:
                    errors.append('invalid_state_domain')
                else:
                    dims=set();vals=set();valid=True
                    for candidate in domain.args:
                        if not isinstance(candidate,Atom) or candidate.predicate!='state':valid=False;break
                        row=dict(candidate.roles);dim=row.get('dimension')
                        if set(row)!={'subject','dimension','value'} or row.get('subject')!=owner or not isinstance(dim,str) or world.seed.get('dimensions',{}).get(dim,{}).get('type')!='enum':valid=False;break
                        try:vals.add(state_value(world.seed,dim,row['value']));dims.add(dim)
                        except Gap:valid=False;break
                    if not valid or len(dims)!=1 or len(vals)<2:errors.append('invalid_state_domain')
            if relation.get('member_domain'):
                members=state.get(relation['member_domain'])
                if not isinstance(members,Form) or members.op!=relation['member_operator'] or any(not isinstance(member,Atom) or member.predicate!='member' or set(dict(member.roles))!={'subject'} for member in members.args):errors.append('invalid_member_domain')
            complement=world.seed['frames'].get(term.predicate,{}).get('state_complement')
            if complement:
                patient,condition=(state.get(r) for r in complement)
                bearer=condition_bearer(condition)
                if not isinstance(condition,Var) and (bearer is None or not isinstance(patient,Var) and not isinstance(bearer,Var) and bearer!=patient):errors.append('state_condition_bearer_mismatch')
            if (term.predicate=='state' and isinstance(dimension,str)
                    and world.seed.get('dimensions',{}).get(dimension,{}).get('type')=='enum'
                    and not isinstance(state.get('value'),Var)):
                try:state_value(world.seed,dimension,state.get('value'))
                except Gap:errors.append('invalid_categorical_state')
        for ref in t.interpretation:
            if not ref.startswith('designation:'):continue
            key=ref[len('designation:'):];prior=world.claims.get(key)
            valid = (prior and key in world.traces and world.traces[key].step<t.step and isinstance(prior[0],Atom))
            if valid and prior[0].predicate=='pointed_name':
                from .discourse_reference import retained
                valid = any(row and row[1][0]==key and all('meaning_reference:'+dep in t.interpretation for dep in row[1][1:])
                            for row,_ in retained(world,t.step-1))
            else:
                valid = valid and prior[0].predicate=='designation'
            if not valid:errors.append('invalid_designation_dependency')
        negative = isinstance(node, Form) and node.op == 'not' and isinstance(node.args[0], Atom)
        body = node.args[0] if negative else node
        if occurrence and root not in world.compositions:
            event_schema=world.seed['frames'].get(node.predicate) if isinstance(node,Atom) else None
            if (not event_schema or event_schema.get('stative')
                    or not all(existed(value,t.step) for _,value in occurrence_bearers(dict(node.roles),event_schema))):
                errors.append('occurrence_requires_grounded_roles')
        if not isinstance(body, Atom):
            expected_assertions.append((t.step,node,root));continue
        roles = dict(body.roles)
        writes = []
        direct = False
        consumed = False
        is_event = False
        footprint=()
        from .collections import observation
        count = observation(body) if world.chronological and not negative and 'count_transfer' in world.seed['frames'] else None
        if count is not None:
            direct = consumed = True
            writes = [(*count, ())]
        elif body.predicate == 'state' and isinstance(roles.get('subject'), Ref) and roles['subject'].sort != 'kind' and (not negative or type(roles.get('value')) is bool):
            direct = True;consumed=True
            writes = [(roles['subject'], roles['dimension'], state_value(world.seed,roles['dimension'],not roles['value'] if negative else roles['value']),())]
        elif body.predicate == 'in' and not negative and roles['subject'].sort != 'kind':
            direct = True;consumed=True
            writes = [(roles['subject'], 'location', roles['object'],())]
        elif not negative:
            schema = world.seed['frames'].get(body.predicate)
            from .reasoning import free_vars
            from .grounding import atoms
            concrete_property=True
            if schema and schema.get('property_effect'):
                contract=schema['property_effect'];value=roles.get(contract['role'])
                parts=dict(value.roles) if isinstance(value,Atom) and value.predicate==contract['relation'] else {}
                bearer=parts.get(contract['subject']);dimension=parts.get(contract['dimension'])
                concrete_property=(bearer in world.entities and not world.entities[bearer].provisional
                    and world.traces[world.entities[bearer].introduction].step<=t.step
                    and isinstance(dimension,Ref) and dimension.sort=='kind')
            constants=schema.get('constant_roles',{}) if schema else {}
            concrete_bearers=schema and all(existed(value,t.step) for _,value in occurrence_bearers(roles,schema))
            if schema and concrete_bearers and concrete_property and role_shape(schema,roles) and all(isinstance(v,Number) or existed(v,t.step)
                    or role in constants and isinstance(v,Ref) and v.sort==constants[role]['sort'] and v.name in constants[role]['values']
                    or role in schema.get('concept_roles',()) and concept_grounded(world,v)
                    or role_types(schema)[role]=='meaning' and isinstance(v,(Atom,Form)) and not free_vars(v) and all(not isinstance(x,Ref) or x.sort!='entity' or x in world.entities for a in atoms(v) for _,x in a.roles)
                    for role,v in roles.items()):
                if not role_shape(schema,roles):
                    errors.append('role_shape'); continue
                if occurrence and not schema.get('stative'):
                    event_id=Ref(f'{world.source}:{t.input_id}:s{t.step}:event{1+sum(e[2]==t.step for e in expected_events)}','event')
                    expected_events.append((event_id,body,t.step,root));is_event=True
                    expected_assertions.append((t.step,atom('occurred',event=event_id,content=body),root))
                if schema.get('stative') or (occurrence and world.chronological):
                    consumed=bool(schema.get('stative'))
                    from .measurements import effect_reader
                    try:writes=effects(world.seed,schema,roles,effect_reader(world,values,t.step,phase))
                    except Gap as e:
                        if str(e).startswith(('unresolved_effect_input:','effect_constraint:')):unresolved.add((root,str(e)))
                        else:errors.append('invalid_effect_program')
                    if occurrence and world.chronological and not schema.get('stative'):
                        footprint=possible_changes(schema,roles)
                        unknown=tuple(address for address in footprint if address not in {(r,d) for r,d,_,_ in writes})
                        if unknown:
                            unresolved.add((root,'unknown_effect_outcome'));expected_footprints[root]=unknown
        if not consumed:
            expected_assertions.append((t.step,Form('past',(body,)) if is_event else node,root))
        overlay={(subject,slot):value for subject,slot,value,_ in writes}
        for subject, slot, value, dependencies in writes:
            if subject not in world.entities or world.traces[world.entities[subject].introduction].step > t.step:
                errors.append('unregistered_subject')
            if slot in {'location','owner'}:
                if value not in world.entities or world.traces[world.entities[value].introduction].step > t.step:
                    errors.append('unregistered_value')
            else:
                try:state_value(world.seed,slot,value)
                except Gap:errors.append('invalid_slot_type')
            if direct:
                proof = root
            else:
                witnesses = [key for key in by_root.get(root,[]) if key not in used and world.traces[key].rule=='frame_effect:'+body.predicate and world.traces[key].step==t.step and world.traces[key].phase==phase and world.traces[key].source==t.source and world.traces[key].text==t.text and world.traces[key].dependencies==(root,)+dependencies]
                # Multiple writes are allocated in declaration order. All writes
                # are independently compared to their slot values below.
                if not witnesses:
                    errors.append('missing_effect_trace'); continue
                proof = witnesses[0]
            used.add(proof)
            phases[proof]=phase
            if slot == 'location':
                # Read only the reconstructed pre-state. No inferred containment
                # through conflicting parent reports.
                seen = {subject}; current = value
                while current is not None:
                    if current in seen:
                        errors.append('containment_cycle'); break
                    seen.add(current)
                    if (current,'location') in overlay:current=overlay[current,'location'];continue
                    candidates={v for v,_ in values(current,'location',False)}
                    current=next(iter(candidates)) if len(candidates)==1 else None
            expected.setdefault((subject,slot), []).append((t.step,value,proof))
        for address in footprint:expected_invalidations.setdefault(address,[]).append((t.step,root))
    actual = {k: [row for row in rows if row[0] <= at] for k,rows in world.history.items()}
    actual = {k:v for k,v in actual.items() if v}
    from .situations import check_compositions
    if not check_compositions(world,at):errors.append('situation_composition_mismatch')
    from .concepts import validate_retained
    if not validate_retained(world,at):errors.append('retained_source_receipt_mismatch')
    if actual != expected: errors.append('slot_history_mismatch')
    actual_invalidations={k:[r for r in rows if r[0]<=at] for k,rows in world.invalidations.items()}
    if {k:v for k,v in actual_invalidations.items() if v}!={k:sorted(v,key=pos) for k,v in expected_invalidations.items()}:errors.append('uncertain_effect_history_mismatch')
    event_rows = [(e.id,e.meaning,e.step,e.trace) for e in world.events if e.step <= at]
    if event_rows != expected_events: errors.append('event_history_mismatch')
    if [row for row in world.assertions if row[0]<=at]!=expected_assertions:errors.append('assertion_history_mismatch')
    prior=None
    for event in world.events:
        if event.step>at:continue
        if event.delay_seconds is not None:
            expected_time=None if prior is None or prior.elapsed_seconds is None else prior.elapsed_seconds+event.delay_seconds
            if prior is None or event.delay_seconds<0 or event.elapsed_seconds!=expected_time:errors.append('temporal_offset_mismatch')
        prior=event
    effect_traces = {k for k,t in world.traces.items() if t.step <= at and t.rule.startswith('frame_effect:')}
    if not effect_traces <= used: errors.append('orphan_effect_trace')
    recorded={(g.get('detail',{}).get('claim'),g['reason']) for g in world.gaps if g['step']<=at and g.get('detail',{}).get('claim')}
    if unresolved!=recorded:errors.append('effect_gap_mismatch')
    from .model import decode
    for gap in world.gaps:
        if gap['step']>at or gap['reason']!='unknown_effect_outcome':continue
        detail=gap['detail'];root=detail.get('claim')
        footprint=tuple((decode(row['subject']),row['dimension']) for row in detail.get('footprint',[]))
        if footprint!=expected_footprints.get(root) or detail.get('phase')!=phases.get(root,0):errors.append('uncertain_effect_receipt_mismatch')
    return {'valid': not errors, 'errors': sorted(set(errors)), 'claims': sum(world.traces[k].step<=at for k in world.claims if k in world.traces),
            'writes': sum(map(len,expected.values())), 'events':len(expected_events), 'profile':'typed-boolean/reference/scalar/enum-effects'}


def verify_transitions(world, at=None):
    try:return _check(world,at)
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,ArithmeticError):
        return {'valid':False,'errors':['invalid_transition_receipt'],'profile':'typed-boolean/reference/scalar/enum-effects'}
