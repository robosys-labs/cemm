"""Pure typed effects. Assignment and state-dependent expressions share one contract.

Read only a pre-state supplied by the caller. No expression can mutate it.
The same numerical evaluator serves ordinary computation and effect programs.
"""
from .model import Ref, Var, Number, Atom, Form, atom, decode, encode
from .quantities import canonical
from .computation import evaluate, UnresolvedComputation


def role_types(spec):
    return {**spec['roles'], **{role: item['kind'] for role,item in spec.get('adjuncts',{}).items()}}


def role_shape(spec, roles):
    return set(spec['roles']) <= set(roles) <= set(role_types(spec))


def state_rows(condition, depth=0):
    """Finite typed state constraints, preserving each native bearer.

    Scope is transparent only for a non-occurrence qualification or positive
    conjunction. Negative scalars/enums are exclusions, not assignments.
    """
    if depth>16:return None
    if isinstance(condition,Atom) and condition.predicate=='qualified':
        roles=dict(condition.roles)
        if set(roles)=={'content','occurrence'} and roles['occurrence'] is False:
            return state_rows(roles['content'],depth+1)
        return None
    if isinstance(condition,Form) and condition.op=='and':
        if len(condition.args)>32:return None
        parts=[state_rows(part,depth+1) for part in condition.args]
        if any(part is None for part in parts):return None
        rows=[row for part in parts for row in part]
    else:
        negative=isinstance(condition,Form) and condition.op=='not'
        body=condition.args[0] if negative else condition
        if not isinstance(body,Atom) or body.predicate!='state':return None
        roles=dict(body.roles)
        if set(roles)!={'subject','dimension','value'}:return None
        ref,slot,value=roles['subject'],roles['dimension'],roles['value']
        if not isinstance(ref,(Ref,Var)) or not isinstance(slot,str) or not slot or slot in {'*','location','owner'}:return None
        if negative:
            if type(value) is not bool:return None
            value=not value
        if not isinstance(value,(Number,Ref,bool)):return None
        rows=[(ref,slot,value)]
    if len(rows)>32 or len({(r,s) for r,s,_ in rows})!=len(rows):return None
    return tuple(rows)


def state_literals(condition,bearer,depth=0):
    """Same-bearer view used by the native explicit-result contract."""
    rows=state_rows(condition,depth)
    return None if rows is None or any(r!=bearer for r,_,_ in rows) else tuple((s,v) for _,s,v in rows)


def delta_literals(condition,bearer,depth=0):
    """Finite signed changes are typed payloads, not absolute state readings."""
    if depth>16:return None
    if isinstance(condition,Form) and condition.op=='and':
        parts=[delta_literals(part,bearer,depth+1) for part in condition.args]
        if any(part is None for part in parts):return None
        rows=tuple(row for part in parts for row in part)
    elif isinstance(condition,Atom) and condition.predicate=='state_delta':
        roles=dict(condition.roles)
        if (set(roles)!={'subject','dimension','value'} or roles['subject']!=bearer
                or not isinstance(roles['dimension'],str) or not roles['dimension']
                or not isinstance(roles['value'],(Number,Var))):return None
        rows=((roles['dimension'],roles['value']),)
    else:return None
    return None if len(rows)>32 or len({slot for slot,_ in rows})!=len(rows) else rows


def validate_delta(seed,condition,bearer,*,allow_variables=False):
    from .world import Gap
    from .quantities import difference_unit
    rows=delta_literals(condition,bearer)
    if rows is None:raise Gap('invalid_state_delta_condition')
    for slot,delta in rows:
        unit=seed.get('dimensions',{}).get(slot,{}).get('unit') or seed.get('property_units',{}).get(slot)
        if unit is None:raise Gap('state_delta_dimension_unimplemented')
        if isinstance(delta,Var):
            if not allow_variables or delta.sort not in {'quantity','number','value','any'}:
                raise Gap('state_delta_quantity_type')
        elif canonical(delta).unit!=difference_unit(unit):raise Gap('state_delta_quantity_type')
    return rows


def result_assignments(spec,roles):
    """Only contracts explicitly licensed to assign their result can write it."""
    if not spec.get('assign_result'):return None
    patient,condition=spec['state_complement'];ref=roles.get(patient)
    rows=state_literals(roles.get(condition),ref)
    return None if rows is None else tuple((ref,slot,value) for slot,value in rows)


def property_transition_check(world,roles,at=None):
    """Three-valued validation of explicitly ordered property endpoints.

    An endpoint is a historical description, not a present-state assignment.
    Property identity and quantitative compatibility are independent of the
    bearer's still-open classification. Unknown endpoints stay unknown; known
    contradictions never become training observations.
    """
    from .relational import property_unit,property_dimension
    from .quantities import quantity_unit,calculate
    from .world import Gap
    if set(roles)!={'property','initial','final','direction'}:return False
    direction=roles['direction']
    if not isinstance(direction,Ref) or direction.sort!='change' or direction.name not in {'increase','decrease','unspecified'}:return False
    initial,final=roles['initial'],roles['final']
    unit=property_unit(world,roles['property'],at)
    a,b=quantity_unit(initial),quantity_unit(final)
    # A known mismatch is invalid even when another operand is unresolved.
    if a is not None and b is not None and a!=b:return False
    if unit is not None and any(v is not None and v!=unit for v in (a,b)):return False
    dimension=property_dimension(world,roles['property'],at)
    try:
        if dimension is not None and (dimension.name in world.seed.get('dimensions',{})
                                      or dimension.name in world.seed.get('property_units',{})):
            for value in (initial,final):
                # A gap in one endpoint does not hide a known contradiction
                # in the other. Unknown unit conversions still remain open.
                if isinstance(value,Number) and quantity_unit(value) is not None:
                    state_value(world.seed,dimension.name,value)
        if unit is None or a is None or b is None or not all(isinstance(v,Number) for v in (initial,final)):return None
        if direction.name=='increase':return calculate('gt',final,initial)
        if direction.name=='decrease':return calculate('lt',final,initial)
        return True
    except (Gap,ValueError,TypeError,ArithmeticError):return False


def property_transition_rows(world,node,at=None):
    """Owned initial/final rows for observation, never ``state_rows`` writes.

    Only the direct property owner is an address. A restricted owner, an
    unknown endpoint or an incompatible direction remains in the source tree
    without being flattened into an individual state observation.
    """
    from .relational import property_dimension
    if not isinstance(node,Atom) or node.predicate!='property_transition':return None
    roles=dict(node.roles)
    if property_transition_check(world,roles,at) is not True:return None
    prop=roles['property']
    if not isinstance(prop,Atom) or prop.predicate!='property_of':return None
    owner=dict(prop.roles).get('subject');dimension=property_dimension(world,prop,at)
    if not isinstance(owner,Ref) or dimension is None:return None
    return ((owner,dimension.name,canonical(roles['initial']),canonical(roles['final'])),)


def possible_changes(spec, roles):
    """Declared possible impacts, distinct from deterministic assignments.
    A wildcard covers all instance state slots, never identity or taxonomy.
    """
    from .world import Gap
    changes=spec.get('may_change',{})
    if spec.get('state_delta'):
        bearer,condition=spec['state_delta']
        rows=delta_literals(roles.get(condition),roles.get(bearer))
        if rows is None:raise Gap('invalid_state_delta_condition')
        return tuple((roles[bearer],slot) for slot,_ in rows)
    explicit=result_assignments(spec,roles)
    if explicit is not None:
        # Replace only the unspecified-result wildcard of this contract.
        # The explicit result supplies its finite, modeled footprint.
        return tuple((ref,slot) for ref,slot,_ in explicit if isinstance(ref,Ref) and ref.sort=='entity')
    if not isinstance(changes,dict) or not set(changes)<=set(role_types(spec)):raise Gap('invalid_possible_effect_contract')
    result=[]
    for role,slots in changes.items():
        if not isinstance(slots,list) or not slots or len(slots)>64 or any(not isinstance(s,str) or not s or len(s)>128 for s in slots):raise Gap('invalid_possible_effect_contract')
        ref=roles.get(role)
        if isinstance(ref,Ref) and ref.sort=='entity':result.extend((ref,s) for s in slots)
    prop=spec.get('property_effect')
    if prop:
        if set(prop)!={'role','relation','subject','dimension'} or prop['role'] not in role_types(spec):raise Gap('invalid_property_effect_contract')
        value=roles.get(prop['role'])
        if isinstance(value,Atom) and value.predicate==prop['relation']:
            parts=dict(value.roles);ref=parts.get(prop['subject']);dimension=parts.get(prop['dimension'])
            if not isinstance(dimension,Ref) or dimension.sort!='kind':raise Gap('invalid_property_effect_dimension')
            if isinstance(ref,Ref) and ref.sort=='entity':result.append((ref,dimension.name))
    return tuple(dict.fromkeys(result))


def frame_projections(seed,node):
    """Forget optional roles and explicitly identity-preserving descriptors.
    Keep past and positive possibility envelopes. Other nonasserting content
    is opaque; neither a negative nor a permission licenses this weakening.
    """
    if isinstance(node,Form) and node.var is None and node.op in {'past','possible'} and len(node.args)==1:
        return [Form(node.op,(n,)) for n in frame_projections(seed,node.args[0])]
    if not isinstance(node,Atom):return []
    roles=dict(node.roles);spec=seed['frames'].get(node.predicate)
    if spec and role_shape(spec,roles):
        def reference(value):
            for _ in range(8):
                relation=seed.get('relations',{}).get(value.predicate,{}) if isinstance(value,Atom) else {}
                key=relation.get('reference_projection')
                if key is None:break
                value=dict(value.roles)[key]
            return value
        types=role_types(spec)
        plain={k:(v if types.get(k)=='meaning' else reference(v)) for k,v in roles.items()}
        candidates=[atom(node.predicate,**values) for values in (plain,{k:v for k,v in roles.items() if k in spec['roles']},{k:v for k,v in plain.items() if k in spec['roles']})]
        return list(dict.fromkeys(n for n in candidates if n!=node))
    if node.predicate in {'occurred','situation'} and 'content' in roles:
        return [atom(node.predicate,**{**roles,'content':n}) for n in frame_projections(seed,roles['content'])]
    return []


def state_value(seed, dimension, value):
    from .world import Gap
    spec=seed.get('dimensions',{}).get(dimension)
    if spec is None:
        unit=seed.get('property_units',{}).get(dimension)
        if unit is not None:spec={'unit':unit}
    if dimension in ('location','owner'):
        if not isinstance(value,Ref) or value.sort!='entity':raise Gap('state_reference_type')
    elif spec and spec.get('type')=='enum':
        members=spec.get('values');sort=spec.get('sort')
        if (not isinstance(sort,str) or not sort or not isinstance(members,list)
                or not 1<=len(members)<=64 or any(not isinstance(v,str) or not v for v in members)
                or len(set(members))!=len(members) or type(spec.get('functional',False)) is not bool):
            raise Gap('state_enum_contract')
        if not isinstance(value,Ref) or value.sort!=sort or value.name not in members:
            raise Gap('state_enum_type')
    elif spec:
        if not isinstance(value,Number) or canonical(value).unit!=spec['unit']:raise Gap('state_quantity_type')
        value=canonical(value)
        if spec.get('nonnegative') and value.value<0:raise Gap('effect_constraint:nonnegative:'+dimension)
    elif type(value) is not bool:
        raise Gap('state_boolean_type')
    return value


def state_exclusion(seed, node):
    """A direct categorical exclusion, never one nested beneath another scope."""
    if not isinstance(node,Form) or node.op!='not' or not isinstance(node.args[0],Atom):return None
    body=node.args[0];roles=dict(body.roles)
    if body.predicate!='state' or set(roles)!={'subject','dimension','value'}:return None
    dimension=roles['dimension']
    if not isinstance(dimension,str) or seed.get('dimensions',{}).get(dimension,{}).get('type')!='enum':return None
    return roles['subject'],dimension,roles['value']


def concept_grounded(world,value,depth=0):
    """An addressable concept is separate from a physical effect address.

    Kind references have always been usable without a complete taxonomy.
    Explicit open topics and operation identities obey the same construction
    contract. The controller and every state/effect bearer are independently
    checked by occurrence_bearers and actual_instance.
    """
    if depth>16:return False
    if isinstance(value,Ref):return value in world.entities or value.sort in {'kind','topic','operation'}
    from .relational import contract, report
    spec=contract(world,value)
    if spec and spec.get('concept_operand'):
        return report(world,value)[0] is True
    return False


def occurrence_bearers(roles, spec):
    """Declared physical event anchors, distinct from conceptual arguments.

    A concept may be used, measured, or discussed. A controller or a bearer
    whose state may change must instead identify an actual local entity.
    This pure contract extraction is also used by the independent auditor.
    """
    required={role for role in ('subject','controller') if role in role_types(spec)}
    required.update(row[0] for row in spec.get('effects',()))
    required.update(spec.get('may_change',{}))
    complement=spec.get('state_complement')
    if complement:required.add(complement[0])
    delta=spec.get('state_delta')
    if delta:required.add(delta[0])
    result=[(role,roles.get(role)) for role in sorted(required)]
    prop=spec.get('property_effect')
    if prop:
        value=roles.get(prop['role'])
        parts=dict(value.roles) if isinstance(value,Atom) and value.predicate==prop['relation'] else {}
        result.append((prop['role']+'.'+prop['subject'],parts.get(prop['subject'])))
    return tuple(result)


def actual_instance(world, value, at=None):
    if not isinstance(value,Ref) or value.sort!='entity':return False
    entity=world.entities.get(value)
    if entity is None or entity.provisional:return False
    trace=world.traces.get(entity.introduction)
    return trace is not None and trace.step<=(world.step if at is None else at)


def instance_frame(world, roles, spec):
    from .reasoning import free_vars
    from .grounding import atoms
    def registered_references(value):
        if isinstance(value,Ref):return value.sort!='entity' or actual_instance(world,value)
        if isinstance(value,Atom):return all(registered_references(v) for _,v in value.roles)
        if isinstance(value,Form):return all(registered_references(v) for v in value.args) and registered_references(value.domain)
        return True
    def grounded_meaning(value):
        return isinstance(value,(Atom,Form)) and not free_vars(value) and all(
            registered_references(v) for a in atoms(value) for _,v in a.roles)
    types=role_types(spec)
    if any(not actual_instance(world,value) for _,value in occurrence_bearers(roles,spec)):return False
    return role_shape(spec,roles) and all((isinstance(value,Number) and world.compatibility(value,types[role]) is True)
               or actual_instance(world,value)
               or role in spec.get('constant_roles',{}) and isinstance(value,Ref)
                  and value.sort==spec['constant_roles'][role]['sort'] and value.name in spec['constant_roles'][role]['values']
               or role in spec.get('concept_roles',()) and concept_grounded(world,value) and registered_references(value)
               or types[role]=='meaning' and grounded_meaning(value)
               for role,value in roles.items())


def reported_completion(world, node, completed):
    """Keep past source meaning when an executable occurrence is unavailable.

    Descriptive language can report what an abstract or runtime agent did.
    Such a report does not create a physical controller or execute a state
    transition. Ordered scenes and direct native occurrence admission retain
    their stricter contracts; only language/source construction uses this
    normalization.
    """
    if completed and not world.chronological and isinstance(node, Atom):
        spec = world.seed['frames'].get(node.predicate)
        if spec and not instance_frame(world, dict(node.roles), spec):
            return Form('past', (node,)), False
    if completed and not world.chronological and isinstance(node, Form):
        # A quantified argument describes an event without supplying an
        # executable witness. Preserve the binder and put the past operator
        # on its native predicate, using the same scope rule as questions.
        # Do not accept an arbitrary modal/conditional program as one event.
        body = node
        while isinstance(body, Form) and body.op in {'exists', 'forall'} and len(body.args) == 1:
            body = body.args[0]
        if body is not node and isinstance(body, Atom) and body.predicate in world.seed['frames']:
            from .composition import completed_query
            return completed_query(world, node), False
    return node, completed


def guard_checks(spec, roles, read):
    """Shared guard evaluation: satisfied, violated, unknown or disputed."""
    rows=[]
    for role,dimension,value in spec.get('guards',()):
        observed=list(read(roles[role],dimension));values={v for v,_ in observed}
        status=('satisfied' if values=={value} else 'disputed' if len(values)>1
                else 'violated' if values else 'unknown')
        rows.append({'role':role,'dimension':dimension,'required':encode(value),
                     'status':status,'evidence':[tr for _,tr in observed]})
    return rows


def validated_writes(seed, writes, registered, read):
    """Validate atomic state writes against one pre-state (actual or imagined)."""
    from .world import Gap
    overlay={};normalized=[]
    for ref,slot,value,tr in writes:
        if not isinstance(ref,Ref) or not registered(ref):raise Gap('not_registered_instance_state')
        value=state_value(seed,slot,value)
        if slot in {'location','owner'} and not registered(value):raise Gap('not_registered_instance_reference')
        if (ref,slot) in overlay:raise Gap('duplicate_effect_address')
        overlay[ref,slot]=value;normalized.append((ref,slot,value,tr))
    for (ref,slot),value in overlay.items():
        if slot!='location':continue
        seen={ref};node=value
        while True:
            if node in seen:raise Gap('containment_cycle')
            seen.add(node)
            if (node,'location') in overlay:node=overlay[node,'location'];continue
            old={v for v,_ in read(node,'location')}
            if len(old)!=1:break
            node=next(iter(old))
    return normalized


def effects(seed, spec, roles, read):
    """Return exact writes; missing/conflicting inputs are unresolved, not zero.

    The role values and reads are typed. A RHS can be a constant, a role, a
    state read, or a bounded binary expression in the existing computation algebra.
    """
    from .world import Gap
    snapshot={};writes=[];addresses=set();budget=[128];dependencies=[]
    def expression(expr,depth=0):
        budget[0]-=1
        if budget[0]<0 or depth>16:raise Gap('effect_expression_budget')
        if isinstance(expr,str) and expr.startswith('$'):return roles[expr[1:]]
        if type(expr) is bool or isinstance(expr,Number):return expr
        if isinstance(expr,dict) and expr.get('type')=='Number':return decode(expr)
        if isinstance(expr,dict) and set(expr)=={'read'}:
            role,dimension=expr['read'];ref=roles[role];key=f'{ref.name}:{dimension}'
            rows=list(read(ref,dimension));vals={v for v,_ in rows}
            if len(vals)!=1:raise Gap('unresolved_effect_input:'+role+':'+dimension)
            dependencies.extend(tr for _,tr in rows)
            snapshot[key]=next(iter(vals))
            return atom('compute:read',slot=Ref(key,'slot'))
        if isinstance(expr,dict) and set(expr)=={'op','left','right'}:
            return atom('compute:'+expr['op'],left=expression(expr['left'],depth+1),right=expression(expr['right'],depth+1))
        raise Gap('invalid_effect_expression')
    for role,dimension,rhs in spec['effects']:
        subject=roles[role];address=(subject,dimension)
        if address in addresses:raise Gap('duplicate_effect_address')
        addresses.add(address)
        dependencies.clear();term=expression(rhs)
        try:value=term if isinstance(term,Ref) else evaluate(term,snapshot,max_work=128)
        except (ValueError,TypeError,ArithmeticError,UnresolvedComputation) as e:raise Gap('effect_computation:'+str(e)) from e
        writes.append((subject,dimension,state_value(seed,dimension,value),tuple(dict.fromkeys(dependencies))))
    for ref,slot,value in result_assignments(spec,roles) or ():
        if (ref,slot) in addresses:raise Gap('duplicate_effect_address')
        addresses.add((ref,slot));writes.append((ref,slot,state_value(seed,slot,value),()))
    if spec.get('state_delta'):
        bearer,condition=spec['state_delta'];ref=roles.get(bearer)
        rows=validate_delta(seed,roles.get(condition),ref)
        for slot,delta in rows:
            if (ref,slot) in addresses:raise Gap('duplicate_effect_address')
            addresses.add((ref,slot))
            readings=list(read(ref,slot));values={value for value,_ in readings}
            if len(values)!=1:raise Gap('unresolved_effect_input:'+bearer+':'+slot)
            current=next(iter(values))
            try:value=evaluate(atom('compute:add',left=current,right=delta),max_work=128)
            except (ValueError,TypeError,ArithmeticError,UnresolvedComputation) as exc:
                raise Gap('effect_computation:'+str(exc)) from exc
            writes.append((ref,slot,state_value(seed,slot,value),tuple(tr for _,tr in readings)))
    # Atomic admission couples every write to the feasibility of the whole
    # transition. A missing/changed input to any sibling effect can suppress
    # all effects, even when one RHS does not read that input itself.
    all_dependencies=tuple(dict.fromkeys(d for _,_,_,ds in writes for d in ds))
    return [(ref,slot,value,all_dependencies) for ref,slot,value,_ in writes]
