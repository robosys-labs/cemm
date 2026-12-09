"""Typed relational operands use the existing immutable term algebra.
A contract describes required groundings, not facts about its operands.
Unknown prerequisites remain open; only a fully licensed description projects.
"""
from .model import Atom, Form, Ref, Var, Number, atom, encode


def descriptor(g,words,text,query=False):
    """Bind seeded relational noun roles; values stay native descriptions."""
    if not words:return None
    low=[w.lower() for w in words]
    if low[0] in {'a','an','the'}:words=words[1:];low=low[1:]
    if not low:return None
    from .world import Gap
    descriptors=g.w.seed.get('group_descriptors',{})
    amount=g.number(low[0]) if len(low)>2 and low[1] in descriptors and descriptors[low[1]].get('comparison') else None
    i=1 if amount is not None else 0
    if low[i] in descriptors:
        spec=descriptors[low[i]];noun=low[i+1:]
        if not noun:return None
        plural=g.nominal_head(noun[-1])!=noun[-1]
        mass=' '.join(noun) in g.w.seed.get('mass_nouns',())
        if spec.get('comparison'):
            if not (plural and spec.get('countable') or mass and spec.get('mass')):raise Gap('relative_quantity_domain_unresolved')
            if amount is not None and (not plural or amount<=0):raise Gap('relative_count_requires_positive_integer')
        elif spec.get('plural_only') and not plural:return None
        kind=g.np(words[i+1:],text,query=query,concept=True,as_kind=True,allow_new=False)
        group=atom('described_group',kind=kind,quantity=Ref(spec['quantity'],'quantity'),distinction=Ref(spec['distinction'],'distinction'))
        return atom('measured_group',group=group,count=Number(amount)) if amount is not None else group
    specs=g.w.seed.get('relational_descriptors',{})
    chosen=None;prefix=[];lexical=[]
    from .lexical_reconciliation import rank_labels,MIN_MARGIN,record_selection
    for i in range(min(3,len(low))):
        candidates=rank_labels(low[i],specs,plurals=g.w.seed.get('plurals'))
        if not candidates or len(candidates)>1 and candidates[0]['score']-candidates[1]['score']<MIN_MARGIN:continue
        head=candidates[0];spec=specs[head['target']];qualifiers=[];decisions=[]
        for word in low[:i]:
            choices=rank_labels(word,spec.get('qualifiers',{}),plurals=g.w.seed.get('plurals'))
            if not choices or len(choices)>1 and choices[0]['score']-choices[1]['score']<MIN_MARGIN:break
            qualifiers.append(choices[0]['target'])
            decisions.append({**choices[0],'category':'nominal_qualifier','candidates':choices})
        else:
            chosen=(i,spec);prefix=qualifiers
            lexical=[{**head,'category':'relational_noun','candidates':candidates},*decisions]
            break
    if chosen is None:return None
    i,spec=chosen;tail=words[i+1:];lows=low[i+1:];roles={k:Ref(v['name'],v['sort']) for k,v in spec.get('defaults',{}).items()}
    # A noun can have several valencies (change in X / change of state).
    # The declared separator selects this sense; its head alone does not.
    first=spec['pattern'][0] if spec.get('pattern') else None
    if isinstance(first,list) and (not lows or lows[0] not in first):return None
    for decision in lexical:record_selection(g.w,decision)
    for qualifier in prefix:
        for k,v in spec['qualifiers'][qualifier].items():roles[k]=Ref(v['name'],v['sort'])
    pattern=spec['pattern'];pos=0
    for j,part in enumerate(pattern):
        if isinstance(part,list):
            if pos>=len(tail) or lows[pos] not in part:raise Gap('descriptive_relation_separator')
            pos+=1;continue
        following=pattern[j+1] if j+1<len(pattern) else None
        end=len(tail)
        if isinstance(following,list):
            ends=[k for k in range(pos,len(tail)) if lows[k] in following]
            if len(ends)!=1:raise Gap('descriptive_relation_boundary')
            end=ends[0]
        chunk=tail[pos:end]
        label=' '.join(w.lower() for w in chunk)
        roles[part]=g.np(chunk,text,query=query,as_kind=not g.w.chronological and not g.w.candidates(label),concept=True,allow_new=False)
        pos=end
    if pos!=len(tail):raise Gap('descriptive_relation_unconsumed')
    return atom(spec['predicate'],**roles)


def contract(world, value):
    return world.seed.get('relations', {}).get(value.predicate) if isinstance(value, Atom) else None


def kind_evidence(world, value, expected, at, *, graph=None, provisional_identity=False):
    """Positive, time-bounded category evidence, not discourse expectations."""
    from .nominals import pending_compatibility
    pending=pending_compatibility(value,expected)
    if pending is not NotImplemented:return pending, ()
    if isinstance(value, Var):return None, ()
    if expected=='meaning':return isinstance(value,(Atom,Form)), ()
    if expected=='quantity':
        from .quantities import quantity_unit
        if isinstance(value,Number):return (True if quantity_unit(value) is not None else None), ()
        if isinstance(value,Atom) and value.predicate in {'unresolved_fragment','unresolved_property'}:return None, ()
    if expected=='reference':return isinstance(value,Ref), ()
    if expected.startswith('sort:'):return isinstance(value,Ref) and value.sort==expected[5:], ()
    if not isinstance(value, Ref):return False, ()
    graph=world.kind_edges(at) if graph is None else graph
    if value.sort=='kind':
        paths=world.type_paths(value,at,graph);known={value,*paths}
        registered=value.name in world.seed['kinds'] or bool(paths)
    elif value in world.entities and (not world.entities[value].provisional or provisional_identity):
        paths=world.type_paths(value,at,graph);known=set(paths)
        # A provisional individual can acquire independent classification
        # without acquiring permission to execute an occurrence. Its nominal
        # label and role expectations are not type evidence.
        if world.entities[value].provisional and Ref(expected,'kind') not in paths:return None, ()
        registered=world.traces[world.entities[value].introduction].step<=at
    else:return None, ()
    target=Ref(expected,'kind')
    if not registered:return None, ()
    names={x.name for x in known};wanted={expected,*[r.name for r in world.type_paths(target,at,graph)]}
    if any((a in names and b in wanted) or (b in names and a in wanted) for a,b in world.seed['disjoint']):return False, ()
    # A contradictory classification along a positive ancestry route cannot
    # license the operand. Keep conflicts open, rather than trusting either.
    for step,node,_ in world.assertions:
        if step>at or not isinstance(node,Form) or node.op!='not':continue
        n=node.args[0]
        if isinstance(n,Atom) and n.predicate=='isa':
            r=dict(n.roles);sub=r.get('subject');parent=r.get('kind')
            if isinstance(sub,Ref) and (sub==value or sub in known) and (parent in known or parent in world.type_paths(sub,at,graph)):return None, ()
    if expected=='entity':
        deps=paths.get(target) or next(iter(paths.values()),())
        if value in world.entities:deps=(world.entities[value].introduction,)+deps
        return True, deps
    if target not in known:return None, ()
    return True, paths.get(target,())


def head_relations(world,head):
    return [name for name,spec in world.seed.get('relations',{}).items() if 'head' in spec
            and kind_evidence(world,head,spec['roles'][spec['head']],world.step)[0] is True]


def result_evidence(world,spec,roles,expected,at):
    if expected=='meaning':return True,()
    if spec.get('member_domain'):
        # The group is an operand with individually constrained members, not
        # a manufactured physical individual or an assertion of membership.
        body=roles[spec['member_domain']]
        if not isinstance(body,Form) or body.op not in {'and','or'}:return False,()
        states=[];deps=[]
        for member in body.args:
            if not isinstance(member,Atom) or member.predicate!='member' or set(dict(member.roles))!={'subject'}:return False,()
            value=dict(member.roles)['subject'];nested=contract(world,value)
            state,proof=result_evidence(world,nested,dict(value.roles),expected,at) if nested else kind_evidence(world,value,expected,at)
            states.append(state);deps.extend(proof)
        return (False if False in states else None if None in states else True),tuple(dict.fromkeys(deps))
    if 'returns_from' in spec:
        operand=roles[spec['returns_from']];nested=contract(world,operand)
        if nested:return result_evidence(world,nested,dict(operand.roles),expected,at)
        return kind_evidence(world,operand,expected,at)
    paths=world.type_paths(Ref(spec['returns'],'kind'),at);target=Ref(expected,'kind')
    return expected==spec['returns'] or target in paths,paths.get(target,())


def typed_operand_needs(world, node, at=None):
    """Exact leaf prerequisites of a positive native description.

    Propagate the parent's required type through the same return contracts
    used by result_evidence. In particular a material collection needs
    substance evidence for *each* member, not just generic entity evidence.
    No assumptions, nominal substitutions, or traversal of arbitrary meaning
    roles. Paths are relative to this native description.
    """
    from .transitions import role_types
    at=world.step if at is None else at
    if not isinstance(node,Atom) or description_report(world,node,at)[0] is False:
        return ()
    needs={};visited=set()
    def typed(value,expected,path,depth):
        if (path,expected) in visited:return
        visited.add((path,expected))
        if depth>16 or expected in {'meaning','reference','quantity'} or expected.startswith('sort:'):return
        spec=contract(world,value)
        if spec:
            if result_evidence(world,spec,dict(value.roles),expected,at)[0] is False:return
            visit(value,path,depth,expected)
        elif (isinstance(value,Ref) and value.sort=='kind' and expected in world.seed['kinds']
                and kind_evidence(world,value,expected,at)[0] is None):
            needs.setdefault((path,value),set()).add(expected)
    def visit(term,path,depth,expected=None):
        if depth>16 or not isinstance(term,Atom):return
        spec=contract(world,term);roles=dict(term.roles)
        if spec and spec.get('member_domain'):
            role=spec['member_domain'];members=roles.get(role)
            if not isinstance(members,Form) or members.op!=spec['member_operator']:return
            for index,member in enumerate(members.args):
                if not isinstance(member,Atom) or member.predicate!='member':return
                visit(member,(*path,role,index),depth+1,expected)
            return
        types=spec['roles'] if spec else role_types(world.seed['frames'].get(term.predicate,{})) if term.predicate in world.seed['frames'] else {}
        for role,value in roles.items():
            kind=types.get(role)
            if kind:typed(value,kind,(*path,role),depth+1)
        if spec and expected and 'returns_from' in spec:
            role=spec['returns_from']
            typed(roles[role],expected,(*path,role),depth+1)
    visit(node,(),0)
    # Prefer the most specific independently required kinds; avoid asking
    # for entity as well as substance when the latter already implies it.
    graph=world.kind_edges(at)
    result=[]
    for (path,value),kinds in needs.items():
        for kind in sorted(kinds):
            if any(other!=kind and (kind=='entity' or Ref(kind,'kind') in world.type_paths(Ref(other,'kind'),at,graph)) for other in kinds):continue
            result.append((path,value,kind))
    return tuple(result)


def material_description_projection(node):
    """The material of an explicitly described physical form is its composition.

    Only a top-level native material-form description is converted. Callers
    must preserve the original guard; a nested nominal is not an independent
    assertion and a hypothesis is not promoted to a fact.
    """
    if isinstance(node,Atom) and node.predicate=='material_form':
        roles=dict(node.roles)
        if set(roles)=={'subject','material'}:
            return atom('composed_of',subject=roles['subject'],content=roles['material'])
    return None


def result_type(world,spec,roles,expected):
    return result_evidence(world,spec,roles,expected,world.step)[0]


def property_dimension(world,value,at=None,depth=0):
    """Follow declared property heads; labels never supply a physical value."""
    if depth>16:return None
    at=world.step if at is None else at
    if isinstance(value,Ref):
        if kind_evidence(world,value,'property dimension',at)[0] is not True:return None
        if value.sort=='kind':return value
        candidates={kind for kind in world.type_paths(value,at) if kind.name!='property dimension'
                    and kind_evidence(world,kind,'property dimension',at)[0] is True}
        specific=[kind for kind in candidates if not any(kind!=other and kind in world.type_paths(other,at) for other in candidates)]
        return specific[0] if len(specific)==1 else None
    spec=contract(world,value)
    role=spec.get('dimension_role') if spec else None
    return property_dimension(world,dict(value.roles).get(role),at,depth+1) if role else None

def property_unit(world,value,at=None):
    """Resolve a unit from licensed quantitative ancestry, not a word suffix."""
    at=world.step if at is None else at
    dimension=property_dimension(world,value,at)
    if dimension is None:return None
    table=world.seed.get('property_units',{})
    units={table[r.name] for r in {dimension,*world.type_paths(dimension,at)} if r.name in table}
    return next(iter(units)) if len(units)==1 else None

def report(world, value, at=None, depth=0, *, domains=None):
    """Three-valued recursive contract check with evidence and open roles.
    Only declared relational terms are checked here; ordinary propositions
    continue through the existing frame validator and truth algebra.
    """
    at=world.step if at is None else at
    if depth>16:return False, (), [{'role':'depth','expected':'bounded meaning'}]
    from .nominals import is_pending, pending_compatibility
    if is_pending(value):
        state=pending_compatibility(value,'entity')
        return state, (), [{'role':'nominal','operand':encode(value),'expected':'resolved nominal meaning',
                            'status':'incompatible' if state is False else 'unknown'}]
    spec=contract(world,value)
    if not spec:return True, (), []
    roles=dict(value.roles)
    if set(roles)!=set(spec['roles']):return False, (), [{'role':'shape','expected':sorted(spec['roles'])}]
    missing=[];deps=[];invalid=False;role_states={}
    for a,b in spec.get('distinct',()):
        if roles[a]==roles[b]:
            invalid=True;missing.append({'role':a,'expected':'distinct participants','status':'incompatible'})
    if spec.get('member_domain'):
        content=roles[spec['member_domain']]
        if not isinstance(content,Form) or content.op!=spec['member_operator'] or any(not isinstance(m,Atom) or m.predicate!='member' or set(dict(m.roles))!={'subject'} for m in content.args):
            return False,(),[{'role':spec['member_domain'],'expected':'typed nominal members'}]
    for role,expected in spec['roles'].items():
        v=roles[role];nested=contract(world,v)
        if nested:
            state,proof,gaps=report(world,v,at,depth+1,domains=domains)
            if state is not False:
                compatible,return_deps=result_evidence(world,nested,dict(v.roles),expected,at)
                deps.extend(return_deps)
                if compatible is False:state=False
                elif compatible is None and state is True:state=None
            missing.extend(gaps)
        else:
            state,proof=kind_evidence(world,(domains.get(v) or v) if domains and isinstance(v,Var) else v,expected,at)
        deps.extend(proof);role_states[role]=state
        if state is not True:
            invalid|=state is False
            missing.append({'role':role,'operand':encode(v),'expected':expected,'status':'incompatible' if state is False else 'unknown'})
    from .transitions import state_value
    from .world import Gap
    for role,dimension in spec.get('enum_roles',{}).items():
        value=roles[role]
        if isinstance(value,Var):continue
        try:state_value(world.seed,dimension,value)
        except Gap:
            invalid=True;missing.append({'role':role,'operand':encode(value),'expected':dimension,'status':'incompatible'})
    state_condition=spec.get('state_condition')
    if state_condition:
        from .grounding import condition_bearer
        bearer=roles[state_condition['bearer']];condition=roles[state_condition['role']]
        if not isinstance(condition,Var) and condition_bearer(condition)!=bearer:
            invalid=True;missing.append({'role':state_condition['role'],'expected':'state of the same bearer','status':'incompatible'})
    binding=spec.get('participant_binding')
    if binding:
        from .transitions import role_shape, role_types
        body=roles[binding['meaning']];slot=roles[binding['role']];owner=roles[binding['bearer']]
        frame=world.seed['frames'].get(body.predicate,{}) if isinstance(body,Atom) else {}
        operands=dict(body.roles) if isinstance(body,Atom) else {}
        if (not frame or not isinstance(slot,Ref) or slot.sort!='role'
                or slot.name not in frame['roles'] or frame['roles'][slot.name]=='meaning'
                or operands.get(slot.name)!=owner or not role_shape(frame,operands)):
            invalid=True;missing.append({'role':binding['meaning'],'expected':'native frame with the specified bearer in its declared role','status':'incompatible'})
        else:
            for r,expected in role_types(frame).items():
                if r not in operands:continue
                operand=operands[r];nested=contract(world,operand)
                if nested:
                    state,proof=result_evidence(world,nested,dict(operand.roles),expected,at)
                    actual,proof2,_=report(world,operand,at,depth+1);proof+=proof2
                    if actual is False:state=False
                    elif actual is None and state is True:state=None
                else:state,proof=kind_evidence(world,operand,expected,at)
                deps.extend(proof)
                if state is not True:
                    invalid|=state is False
                    missing.append({'role':r,'operand':encode(operand),'expected':expected,'status':'incompatible' if state is False else 'unknown'})
            if any(operands.get(a)==operands.get(b) for a,b in frame.get('distinct',()) if a in operands and b in operands):
                invalid=True;missing.append({'role':binding['meaning'],'expected':'distinct participants','status':'incompatible'})
    state_domain=spec.get('state_domain')
    if state_domain:
        owner=roles[state_domain['bearer']];domain=roles[state_domain['role']]
        try:
            if not isinstance(domain,Form) or domain.op!='or' or len(domain.args)>16:raise Gap('state_domain_shape')
            dimensions=set();values=set()
            for term in domain.args:
                if not isinstance(term,Atom) or term.predicate!='state':raise Gap('state_domain_shape')
                row=dict(term.roles)
                if set(row)!={'subject','dimension','value'} or row['subject']!=owner:raise Gap('state_domain_bearer')
                dim=row['dimension'];value=row['value']
                if not isinstance(dim,str) or world.seed['dimensions'].get(dim,{}).get('type')!='enum':raise Gap('state_domain_dimension')
                dimensions.add(dim);values.add(state_value(world.seed,dim,value))
            if len(dimensions)!=1 or len(values)<2:raise Gap('state_domain_cardinality')
        except Gap:
            invalid=True;missing.append({'role':state_domain['role'],'expected':'distinct valid states of the same bearer and dimension','status':'incompatible'})
    for role,allowed in spec.get('role_values',{}).items():
        value=roles[role]
        if isinstance(value,Var):continue
        if not isinstance(value,Ref) or value.name not in allowed:
            invalid=True;missing.append({'role':role,'operand':encode(value),'expected':allowed,'status':'incompatible'})
    dimensions=[property_dimension(world,roles[role],at) for role in spec.get('same_dimension',())]
    if dimensions:
        if any(d is None for d in dimensions):
            missing.append({'role':'dimension','expected':'grounded property dimensions','status':'unknown'})
        elif len(set(dimensions))!=1:
            invalid=True;missing.append({'role':'dimension','expected':'matching property dimensions','status':'incompatible'})
    interval=spec.get('quantity_interval')
    if interval:
        from .quantities import interval_compatible
        unit=property_unit(world,roles[interval['property']],at)
        state=interval_compatible(unit,roles[interval['lower']],roles[interval['upper']])
        if state is not True:
            invalid|=state is False
            missing.append({'role':'interval','expected':'ordered dimensionally compatible quantity bounds',
                            'status':'incompatible' if state is False else 'unknown'})
    transition=spec.get('quantity_transition')
    if transition:
        from .transitions import property_transition_check
        state=property_transition_check(world,{name:roles[role] for name,role in transition.items()},at)
        if state is not True:
            invalid|=state is False
            missing.append({'role':'transition','expected':'dimensionally compatible ordered state endpoints and direction',
                            'status':'incompatible' if state is False else 'unknown'})
    if spec.get('positive_count'):
        count=roles[spec['positive_count']]
        if not isinstance(count,Number) or count.unit or count.value.denominator!=1 or count.value<=0:
            invalid=True;missing.append({'role':spec['positive_count'],'expected':'positive integer count','status':'incompatible'})
    if spec.get('numeric_power'):
        exponent=roles['right']
        if not isinstance(exponent,Number) or exponent.unit or exponent.value.denominator!=1 or not 1<=exponent.value<=8:
            invalid=True;missing.append({'role':'right','expected':'bounded positive integer power','status':'incompatible'})
    if spec.get('numeric_relation'):
        from .grounding import atoms
        for operand in (roles['left'],roles['right']):
            leaves=[a for a in atoms(operand) if a.predicate=='property_of']
            if not leaves or any(not property_unit(world,a,at) for a in leaves):
                missing.append({'role':'expression','expected':'owned quantitative property','status':'unknown'})
    rate=spec.get('rate_quantity')
    if rate:
        from .quantities import canonical, quantity_unit, difference_unit
        unit=property_unit(world,roles[rate['property']],at)
        delta,duration=roles[rate['delta']],roles[rate['duration']]
        if not unit:missing.append({'role':'property','expected':'grounded quantitative dimension','status':'unknown'})
        elif (not isinstance(delta,Number) or quantity_unit(delta)!=difference_unit(unit) or not delta.value
              or not isinstance(duration,Number) or quantity_unit(duration)!='s' or canonical(duration).value<=0):
            invalid=True;missing.append({'role':'rate','expected':'nonzero dimensionally consistent delta and positive elapsed time','status':'incompatible'})
    ordered=spec.get('ordered_change')
    if ordered and isinstance(roles[ordered['direction']],Ref) and roles[ordered['direction']].name in ordered['values']:
        dimension=property_dimension(world,roles[ordered['property']],at)
        state,proof=kind_evidence(world,dimension,ordered['kind'],at) if dimension else (None,())
        deps.extend(proof)
        if state is not True:
            invalid|=state is False
            missing.append({'role':ordered['property'],'operand':encode(dimension or roles[ordered['property']]),
                            'expected':ordered['kind'],'status':'incompatible' if state is False else 'unknown'})
    for rule in spec.get('conditional_roles',()):
        applies,proof=kind_evidence(world,roles[rule['condition_role']],rule['condition_kind'],at)
        if applies is not True or role_states[rule['role']] is False:continue
        deps.extend(proof);v=roles[rule['role']];expected=rule['expected'];nested=contract(world,v)
        state,proof=result_evidence(world,nested,dict(v.roles),expected,at) if nested else kind_evidence(world,v,expected,at)
        deps.extend(proof)
        if state is not True:
            invalid|=state is False
            missing.append({'role':rule['role'],'operand':encode(v),'expected':expected,'status':'incompatible' if state is False else 'unknown'})
    # Dependent roles constrain composition by the category of one operand
    # and the kind of another. Unknown membership is an open dependency,
    # never evidence against a novel relationship.
    for rule in spec.get('dependent_roles',()):
        trigger=roles[rule['when_operand']]
        if role_states[rule['when_operand']] is False:continue
        # Transparent descriptive wrappers preserve the underlying role constraints.
        for _ in range(16):
            wrapper=contract(world,trigger)
            if not wrapper or 'returns_from' not in wrapper:break
            trigger=dict(trigger.roles).get(wrapper['returns_from'])
        if not isinstance(trigger,Atom) or trigger.predicate!=rule['predicate']:continue
        matched=dict(trigger.roles).get(rule['match_role']);operand=roles[rule['operand_role']]
        licenses=[]
        for category,allowed in rule['allowed_by_category'].items():
            state,proof=kind_evidence(world,operand,category,at)
            if state is not True:continue
            for k in allowed:
                compatible,activity_proof=kind_evidence(world,matched,k,at)
                if compatible is True:licenses.append(proof+activity_proof)
        if licenses:deps.extend(min(licenses,key=lambda p:(len(p),p)))
        elif not any(m.get('operand')==encode(operand) for m in missing):
            missing.append({'role':rule['operand_role'],'operand':encode(operand),'expected':'property compatible with '+getattr(matched,'name','activity'),'status':'unknown'})
    return (False if invalid else None if missing else True),tuple(dict.fromkeys(deps)),missing


def compatibility(world, value, expected):
    from .nominals import pending_compatibility
    pending=pending_compatibility(value,expected)
    if pending is not NotImplemented:return pending
    spec=contract(world,value)
    if not spec:return NotImplemented
    state=report(world,value)[0]
    if state is False:return False
    result=result_type(world,spec,dict(value.roles),expected)
    return False if result is False else None if state is None or result is None else True


def bind(world, head, complement, *, relation=None):
    """Bind the open role of a relational head. No compound dictionary.
    A typed but unresolved candidate is returned to the caller for retention.
    """
    from .world import Gap
    choices=[]
    for name,spec in world.seed.get('relations',{}).items():
        if 'head' not in spec or relation is not None and name!=relation:continue
        h,c=spec['head'],spec['complement']
        node=atom(name,**{h:head,c:complement})
        state,_,_=report(world,node)
        if state is not False:choices.append((state,node))
    grounded=[n for s,n in choices if s is True]
    if len(grounded)==1:return grounded[0]
    if len(grounded)>1 or len(choices)!=1:raise Gap('ambiguous_relational_binding')
    return choices[0][1]


def description_report(world,node,at=None):
    from .grounding import scoped_atoms
    states=[];deps=[];gaps=[]
    for term,domains in scoped_atoms(node,{}):
        if term.predicate=='unresolved_nominal':
            state,proof,missing=report(world,term,at)
            states.append(state);deps.extend(proof);gaps.extend(missing);continue
        if term.predicate in {'unresolved_fragment','unresolved_action','unresolved_property'}:
            states.append(None);gaps.append({'role':'description','operand':encode(term),'expected':'resolved meaning','status':'unknown'});continue
        if not contract(world,term):continue
        # Use binder domains for direct typed spatial roles, never as witnesses.
        # Other relational contracts retain their existing grounding rules.
        state,proof,missing=report(world,term,at,domains=domains if term.predicate in {'spatial_topology','spatial_order'} else None)
        states.append(state);deps.extend(proof);gaps.extend(missing)
    return (False if False in states else None if None in states else True),tuple(dict.fromkeys(deps)),gaps


def deferred(node,world):
    from .grounding import atoms
    if any((contract(world,n) or {}).get('grounding_required') for n in atoms(node)):return True
    if not isinstance(node,Atom):return False
    roles=dict(node.roles);subject=roles.get('subject')
    descriptive=node.predicate in {'function','definition'} or isinstance(subject,Ref) and subject.sort=='kind' and not world.chronological and not world.seed['frames'].get(node.predicate,{}).get('effects')
    return descriptive and any(contract(world,n) and 'head' in contract(world,n) or node.predicate=='definition' and n.predicate in {'unresolved_fragment','unresolved_action','unresolved_nominal'} for n in atoms(node))


def classify(world, subject, operand, *, example_frequency=None):
    """Apply an explicitly owned nominal state to its classified subject.

    Rebind only the condition's bearer role. An identical reference in an
    object or other argument can denote something else and is left intact.
    Other descriptive relations require their own native binding contract.
    """
    from .grounding import condition_bearer
    from .nominals import is_pending
    from .world import Gap
    # Additive class lists distribute classification, but alternatives do not.
    # The same operation works for any lexical adapter supplying a collection.
    if isinstance(subject,Atom) and subject.predicate=='collection':
        body=dict(subject.roles).get('content')
        if not isinstance(body,Form) or body.op!='and' or not all(
                isinstance(m,Atom) and m.predicate=='member' and set(dict(m.roles))=={'subject'} for m in body.args):
            raise Gap('classification_collection_shape')
        members=[dict(m.roles)['subject'] for m in body.args]
        if len(set(members))!=len(members):raise Gap('classification_duplicate_member')
        return Form('and',tuple(classify(world,m,operand,example_frequency=example_frequency) for m in members))
    if example_frequency is not None:
        if not all(isinstance(v,Ref) and v.sort=='kind' for v in (subject,operand)):
            raise Gap('example_category_unresolved')
        return atom('example_of',subject=subject,kind=operand,frequency=example_frequency)
    # A nominal choice describes the same bearer in each alternative.
    # Preserve the choice operator: individual branches are not facts.
    if isinstance(operand,Atom) and operand.predicate=='alternatives':
        body=dict(operand.roles).get('content')
        if not isinstance(body,Form) or body.op!='or' or not all(
                isinstance(m,Atom) and m.predicate=='member' and set(dict(m.roles))=={'subject'}
                and isinstance(dict(m.roles)['subject'],Ref) and dict(m.roles)['subject'].sort=='kind' for m in body.args):
            raise Gap('classification_descriptor_unresolved',{'descriptor':encode(operand)})
        return Form('or',tuple(classify(world,subject,dict(m.roles)['subject']) for m in body.args))
    if is_pending(operand):
        # A direct category assertion supplies identity evidence independently
        # of the category's intrinsic/head composition. Keep the typed hole
        # in the same scoped root; no head edge or world witness is asserted.
        from .nominals import shape,pending_compatibility
        roles=dict(operand.roles)
        identity=roles.get('identity');spec=shape(world.seed,identity.name) if isinstance(identity,Ref) and identity.sort=='kind' else None
        original=atom('isa',subject=subject,kind=operand)
        if (isinstance(subject,Ref) and subject.sort=='kind' and spec and not spec['blocked']
                and pending_compatibility(operand,'entity') is None and roles.get('head')==Ref(spec['head'],'kind')):
            return Form('and',(atom('isa',subject=subject,kind=identity),original))
        return original
    if isinstance(operand,Ref) and operand.sort=='kind':
        return atom('isa',subject=subject,kind=operand)
    spec=contract(world,operand) or {};rule=spec.get('state_condition')
    attribute=spec.get('state_attribute')
    if attribute:
        roles=dict(operand.roles);bearer=roles.get(attribute['bearer'])
        from .transitions import state_value
        from .nominals import owned_head_shape
        shape=owned_head_shape(world.seed,bearer) if is_pending(bearer) else None
        if (set(roles)==set(spec['roles']) and report(world,operand)[0] is not False
                and (isinstance(bearer,Ref) and bearer.sort=='kind' or shape and not shape['blocked'])):
            value=state_value(world.seed,attribute['dimension'],roles[attribute['value']])
            return Form('and',(classify(world,subject,bearer),
                atom('state',subject=subject,dimension=attribute['dimension'],value=value)))
    if isinstance(operand,Atom) and operand.predicate=='restricted':
        roles=dict(operand.roles);bearer=roles.get('subject');body=roles.get('content')
        # Only an explicitly declared intersective relation may be applied.
        # Relative descriptions, quantifiers, and occurrence scopes cannot be
        # flattened by recursively replacing equal references.
        frame=world.seed['frames'].get(body.predicate,{}) if isinstance(body,Atom) else {}
        from .transitions import role_shape,role_types
        if (frame.get('intersective_subject') and isinstance(bearer,Ref) and bearer.sort=='kind'
                and dict(body.roles).get('subject')==bearer and report(world,operand)[0] is True
                and role_shape(frame,dict(body.roles)) and all(
                    kind_evidence(world,v,role_types(frame)[r],world.step)[0] is True
                    for r,v in body.roles)):
            content=atom(body.predicate,**{**dict(body.roles),'subject':subject})
            return Form('and',(classify(world,subject,bearer),content))
    if rule:
        roles=dict(operand.roles);bearer=roles.get(rule['bearer']);condition=roles.get(rule['role'])
        # Retain an unknown noun alongside its explicitly intersective
        # property. Understanding the adjective does not certify the noun's
        # head, but that missing taxonomy must not discard the known state.
        # This is only the declared state_condition constructor; arbitrary
        # restrictive propositions keep their existing stricter boundary.
        from .nominals import pending_compatibility,owned_head_shape
        pending_shape=owned_head_shape(world.seed,bearer) if is_pending(bearer) else None
        partial_bearer=(pending_shape is not None and not pending_shape['blocked']
            and pending_compatibility(bearer,'entity') is None
            and isinstance(condition,Atom) and condition.predicate=='state')
        status=report(world,operand)[0]
        if (set(roles)==set(spec['roles']) and bearer is not None
                and condition_bearer(condition)==bearer
                and (status is True or partial_bearer and status is not False)):
            def rebind(node):
                if isinstance(node,Form) and node.op in {'not','and','or'}:
                    return Form(node.op,tuple(rebind(child) for child in node.args))
                if isinstance(node,Atom) and condition_bearer(node)==bearer:
                    return atom(node.predicate,**{**dict(node.roles),'subject':subject})
                raise Gap('classification_descriptor_unresolved',{'descriptor':encode(operand)})
            return Form('and',(classify(world,subject,bearer),rebind(condition)))
    raise Gap('classification_descriptor_unresolved',{'descriptor':encode(operand)})


def description_parts(body):
    """Only independently described parts. Conditions are retained as
    context, not promoted to effects or universal assertions."""
    if isinstance(body,Form) and body.op=='and':
        for child in body.args:yield from description_parts(child)
    elif isinstance(body,Atom) and body.predicate=='qualified':
        yield from description_parts(dict(body.roles)['content'])
    elif isinstance(body,Form) and body.op in {'because','means'}:
        for child in body.args:yield from description_parts(child)
    elif isinstance(body,Form) and body.op in {'while','during','purpose'}:yield from description_parts(body.args[0])
    elif isinstance(body,Form) and body.op=='if':yield from description_parts(body.args[1])
    else:yield body


def description_operands(world,node,depth=0):
    """Visit typed operands without crossing a proposition's scope.

    A relation may explicitly describe its whole meaning-valued role. That
    does not make subclauses inside negation, reports or modalities available
    as independent descriptions. Only entity-valued operands are transparent.
    """
    if depth>16 or not isinstance(node,Atom):return
    yield node
    spec=contract(world,node) or world.seed['frames'].get(node.predicate,{})
    from .transitions import role_types
    types=role_types(spec) if spec else {}
    for role,value in node.roles:
        expected=types.get(role)
        if expected and expected not in {'meaning','reference'} and not expected.startswith('sort:'):
            yield from description_operands(world,value,depth+1)


def owned_description_rows(world,context,traces,at):
    """Source-backed descriptions of typed roles, not free-standing facts.

    Visit only positive descriptive clauses and their explicitly owned
    operands. The original parent is retained as context even when its
    predicate is unknown; no uncertain action or actual event is projected.
    """
    from .grounding import conceptual_operand
    from .reasoning import free_vars
    from .transitions import role_types
    def leaves(node):
        if isinstance(node,Atom) and node.predicate=='qualified':
            r=dict(node.roles)
            if r.get('occurrence') is False:yield from leaves(r['content'])
        elif isinstance(node,Form) and node.op=='and':
            for child in node.args:yield from leaves(child)
        elif isinstance(node,Atom) and (node.predicate=='unresolved_action' or node.predicate in world.seed['frames']):yield node
    def owned(value,depth=0):
        if depth>16 or not isinstance(value,Atom):return
        spec=contract(world,value) or {};roles=dict(value.roles)
        if value.predicate in {'participant_description','located'} and conceptual_operand(world,value) and not free_vars(value):
            yield value
        if 'returns_from' in spec:yield from owned(roles.get(spec['returns_from']),depth+1)
    seen=set()
    for leaf in leaves(context):
        spec=world.seed['frames'].get(leaf.predicate)
        types=role_types(spec) if spec else {'subject':'entity','object':'entity'}
        for role,value in leaf.roles:
            if role not in types or types[role] in {'meaning','reference'} or types[role].startswith('sort:'):continue
            for term in owned(value):
                if term in seen:continue
                seen.add(term)
                state,deps,_=description_report(world,term,at)
                if state is not True:continue
                # This row means the source describes this participant,
                # not that a predicate in that description is universally true.
                yield atom('described_part',content=term,context=context),tuple(dict.fromkeys(traces+deps)),'owned_source_description'


def validate_projection(world,rows,at):
    """Project typed descriptions only with evidence for their operands.
    Incomplete definitions retain independently known scoped components.
    """
    for content,traces,rule in rows:
        state,deps,_=description_report(world,content,at)
        if state is not False:
            yield from owned_description_rows(world,content,traces,at)
        if state is True:
            yield content,tuple(dict.fromkeys(traces+deps)),rule if not deps else 'grounded_relation:'+rule
            spec=contract(world,content) or {}
            if spec.get('symmetric_roles'):
                a,b=spec['symmetric_roles'];roles=dict(content.roles)
                if roles[a]!=roles[b]:
                    yield atom(content.predicate,**{**roles,a:roles[b],b:roles[a]}),tuple(dict.fromkeys(traces+deps)),'symmetric_relation'
            if spec.get('value_projection'):
                roles=dict(content.roles)
                yield atom(spec['value_projection'],**{k:roles[k] for k in ('subject','value','mode')}),tuple(dict.fromkeys(traces+deps)),'refined_description_value'
            if isinstance(content,Atom):
                source_spec=world.seed['frames'].get(content.predicate,{})
                terms=description_operands(world,content) if source_spec.get('describe_nested') else (content,)
                for term in terms:
                    item=contract(world,term) or {};roles=dict(term.roles)
                    for role in item.get('describes_roles',()):
                        if isinstance(roles[role],(Atom,Form)):
                            yield atom('described_part',content=roles[role],context=content),tuple(dict.fromkeys(traces+deps)),'scoped_description_part'
        if state is not False and isinstance(content,Atom) and content.predicate=='definition':
            r=dict(content.roles);body=r['content']
            for part in description_parts(body):
                grounded,proof,_=description_report(world,part,at)
                if grounded is True:
                    yield atom('definition_part',subject=r['subject'],content=part,context=body),tuple(dict.fromkeys(traces+proof)),'scoped_definition_projection'
                    from .transitions import frame_projections
                    for view in frame_projections(world.seed,part):
                        yield atom('definition_part',subject=r['subject'],content=view,context=body),tuple(dict.fromkeys(traces+proof)),'scoped_argument_projection'
                    if isinstance(part,Atom):
                        roles=dict(part.roles);origin=world.seed['frames'].get(part.predicate,{}).get('transition_origin')
                        if isinstance(roles.get(origin),Ref) and roles[origin].sort=='kind':
                            view=atom(part.predicate,**{k:(roles[origin] if k=='subject' else roles[k]) for k in world.seed['frames'][part.predicate]['roles']})
                            yield atom('definition_part',subject=r['subject'],content=view,context=body),tuple(dict.fromkeys(traces+proof)),'scoped_transition_origin_projection'
        # Projection of an explicitly stated function's known action is safe
        # even if its object is unresolved. Never descend through modal scopes.
        spec=contract(world,content)
        if state is not False and spec and spec.get('action_projection'):
            roles=dict(content.roles);action=roles.get('content')
            if isinstance(action,Atom) and action.predicate in world.seed['frames']:
                projected=atom(spec['action_projection'],subject=roles['subject'],action=Ref(action.predicate,'action'))
                if description_report(world,projected,at)[0] is True:
                    yield projected,traces,'descriptive_action_projection'


def gap_resolved(world,gap,at=None):
    from .model import decode
    return gap['reason']=='open_relational_grounding' and description_report(world,decode(gap['detail']['meaning']),at)[0] is True


def evaluate_property(world, term, inputs):
    """Optional, pure quantitative grounding. The formula is seed knowledge,
    not a prerequisite for understanding a qualitative property expression.
    Inputs are supplied by the caller; no observation is invented or written.
    """
    from .world import Gap
    from .model import decode, Number
    from .quantities import canonical
    from .computation import evaluate
    spec=contract(world,term)
    if not spec or not spec.get('head') or report(world,term)[0] is not True:raise Gap('ungrounded_property_expression')
    head=dict(term.roles)[spec['head']]
    program=world.seed.get('property_programs',{}).get(head.name) if isinstance(head,Ref) else None
    if not program:raise Gap('property_program_missing')
    if not isinstance(inputs,dict) or set(inputs)!=set(program['inputs']):raise Gap('property_program_inputs')
    values={}
    for role,requirement in program['inputs'].items():
        value=inputs[role]
        if not isinstance(value,Number) or canonical(value).unit!=requirement['unit']:raise Gap('property_program_unit:'+role)
        value=canonical(value)
        if requirement.get('positive') and value.value<=0 or requirement.get('nonnegative') and value.value<0:raise Gap('property_program_domain:'+role)
        values[role]=value
    result=evaluate(decode(program['expression']),bindings=values,max_work=128)
    if not isinstance(result,Number) or canonical(result).unit!=program['returns']:raise Gap('property_program_result_type')
    return canonical(result)


def active_gaps(world, at=None):
    from .grounding import digest
    at=world.step if at is None else at
    existing=[g for g in world.gaps if g['step']<=at]
    from .lexical_reconciliation import source_gaps
    existing.extend(source_gaps(world,at))
    from .concepts import role_conflicts
    existing.extend(gap for _,gap in role_conflicts(world,at))
    targets={g['detail'].get('target') for g in existing}
    for tr,(node,_) in world.claims.items():
        # Composite claims are already checked through their admitted scoped
        # children; rechecking the parent would ask twice about one operand.
        if tr in world.compositions:continue
        source=world.traces[tr]
        if source.step>at or not deferred(node,world):continue
        state,_,missing=description_report(world,node,at)
        key=digest([source.input_id,encode(node)])
        if state is not True and key not in targets:
            existing.append({'step':source.step,'input':source.input_id,'text':source.text,
                             'reason':'open_relational_grounding',
                             'detail':{'meaning':encode(node),'missing':missing,'target':key}})
            targets.add(key)
    return existing


def descriptive_operand(g,words,text,*,query,as_kind,allow_new,relation):
    """Bind an implicit activity as the bearer of a measured property.
    Surface patterns expose a candidate; the native head/activity contract
    licenses it or retains missing grounding. No event or participant is instantiated.
    Examples and contextual restrictions remain attached to the operand.
    """
    low=[w.lower() for w in words];seed=g.w.seed
    if low[0] in {'a','an','the'}:words=words[1:];low=low[1:]
    if not low:return None
    from .world import Gap
    # A seeded activity genitive binds the participant role of a nominalized
    # action. No concrete helper, event or source fact is manufactured.
    if len(low)>2 and low[1]=='of' and low[0] in seed.get('activity_genitives',{}):
        kind=seed['activity_genitives'][low[0]]
        bearer=g.np(words[2:],text,query=query,as_kind=True,concept=True,allow_new=False)
        return atom('activity',kind=Ref(kind,'kind'),subject=bearer,aspect=Ref('generic','aspect'))
    # A delimited example attaches to the preceding description, not to an
    # arbitrary subject. Only simple nominal illustrations are supported.
    for i in range(1,len(low)-3):
        if low[i:i+3] not in ([',','such','as'],[',','for','example']):continue
        base=g.np(words[:i],text,query=query,allow_new=allow_new,concept=True,as_kind=as_kind,relation=relation)
        if not isinstance(base,Atom) or base.predicate!='property_of':raise Gap('example_attachment_unresolved')
        chunks=[];start=i+3
        joins={w for w in low[start:] if w in {'and','or'}}
        if len(joins)>1:raise Gap('example_list_scope_ambiguous')
        for j in [k for k in range(start,len(low)) if low[k] in {'and','or',','}]+[len(low)]:
            if j>start:chunks.append(words[start:j])
            start=j+1
        if not chunks or len(chunks)>8:raise Gap('example_budget')
        r=dict(base.roles);bearer=r['subject']
        if not isinstance(bearer,Atom) or bearer.predicate!='activity':raise Gap('example_attachment_unresolved')
        a=dict(bearer.roles);examples=[atom('illustration',subject=Ref(g.kind(chunk),'kind')) for chunk in chunks]
        a['subject']=atom('illustrated',subject=a['subject'],examples=examples[0] if len(examples)==1 else Form('or' if 'or' in joins else 'and',tuple(examples)))
        return atom('property_of',property=r['property'],subject=atom('activity',**a))
    # An activity noun specializes the activity bearer, not the scalar head:
    # rotation speed of a wheel = speed(activity(rotation, wheel)).
    if len(low)>3 and low[0] in seed.get('activity_nouns',{}) and low[2]=='of':
        activity=Ref(seed['activity_nouns'][low[0]],'kind');head=Ref(low[1],'kind')
        if low[3] in {'the','it','he','she','they','you','i'} or words[3][:1].isupper():raise Gap('activity_bearer_reference_unresolved')
        bearer=g.np(words[3:],text,query=query,as_kind=True)
        return bind(g.w,head,atom('activity',kind=activity,subject=bearer,aspect=Ref('generic','aspect')),relation='property_of')
    # Restriction of the bearer: 'blood pressure in humans'. This is not a
    # containment assertion, and cannot escape the descriptive scope.
    if 'in' in low and relation=='property_of' and low.count('in')==1:
        i=low.index('in')
        if i>=2 and i<len(low)-1:
            from copy import deepcopy
            trial=g.w.fork();gg=type(g)(trial)
            base=gg.np(words[:i],text,query=query,allow_new=allow_new,concept=True,as_kind=as_kind,relation=relation)
            if isinstance(base,Atom) and base.predicate=='property_of':
                if low[i+1] in {'the','it','he','she','they','you','i'} or words[i+1][:1].isupper():raise Gap('property_context_reference_unresolved')
                r=dict(base.roles);context=gg.np(words[i+1:],text,query=query,as_kind=True)
                g.w.__dict__.update(trial.__dict__)
                return atom('property_of',property=r['property'],subject=atom('in_context',subject=r['subject'],context=context))
    if len(low)<3:return None
    head=Ref(low[0],'kind');forms=seed.get('activity_forms',{})
    # The surface identifies an open activity relationship, even if the head
    # is unknown. The native contract checks its admissibility (and retains
    # the dependency for later category acquisition).
    if g.w.chronological or low[0] in {'and','or','which','who','that','not','is','was','are','were'} or g.w.compatibility(head,'property dimension') is False:return None
    actor=None;activity=None;aspect='generic'
    if low[1] in forms and low[2]=='by' and len(low)>3 and low[1] in seed.get('activity_participles',()):
        activity=forms[low[1]];actor=words[3:];aspect='completed_extent'
    elif len(low)>3 and low[-2] in {'is','are','was','were'} and low[-1] in forms and low[-1].endswith('ing'):
        activity=forms[low[-1]];actor=words[1:-2];aspect='ongoing' if low[-2] in {'is','are'} else 'past_ongoing'
    elif low[-1] in forms and low[-1] not in seed.get('activity_participles',()) and not low[-1].endswith('ing'):
        activity=forms[low[-1]];actor=words[1:-1]
    if activity is None or not actor:return None
    # Expository kind descriptions, not actual named/definite participants.
    # Keep unsupported reference cases as gaps rather than making new kinds.
    if actor[0].lower() not in {'a','an'} and (actor[0][:1].isupper() or actor[0].lower() in {'the','it','he','she','they','you','i'}):raise Gap('activity_bearer_reference_unresolved')
    subject=g.np(actor,text,query=query,as_kind=True)
    if not isinstance(subject,Ref) or subject.sort!='kind':raise Gap('activity_bearer_unresolved')
    return bind(g.w,head,atom('activity',kind=Ref(activity,'kind'),subject=subject,aspect=Ref(aspect,'aspect')),relation='property_of')


def count_evidence(addresses, roots, provenance, *, queried_bound=None):
    """Shared exact count inputs; never resolve contradictory counts by recency."""
    positives={k:{} for k in addresses};negatives={k:set() for k in addresses};bounds={k:[] for k in addresses}
    for root in roots:
        n=root.node;negative=isinstance(n,Form) and n.op=='not';n=n.args[0] if negative else n
        if not isinstance(n,Atom) or n.predicate not in {'count','count_bound'}:continue
        r=dict(n.roles);key=(r.get('subject'),r.get('object'));count=r.get('count')
        if key not in positives or not isinstance(count,Number) or count.unit or count.value.denominator!=1 or count.value<0:continue
        if n.predicate=='count_bound':
            order=r.get('order')
            if order in {Ref('minimum','order'),Ref('maximum','order')}:bounds[key].append((order,count,negative))
            continue
        if negative:negatives[key].add(count)
        else:positives[key].setdefault(count,provenance[root.id]['dependencies'])
    values=[];deps=[]
    for key in addresses:
        if len(positives[key])!=1:return None
        count,proof=next(iter(positives[key].items()))
        if count in negatives[key]:return None
        # Direct incompatible count bounds also invalidate the exact input.
        if any((count.value>=limit.value if order.name=='minimum' else count.value<=limit.value)==negative
               for order,limit,negative in bounds[key] if (key,order,limit)!=queried_bound):return None
        values.append(count);deps.extend(proof)
    return values,deps



def owned_numeric_index(roots, limit):
    """Index exact current addresses once for a bounded value request."""
    if len(roots)>limit:return None
    from collections import defaultdict
    index=defaultdict(list)
    for root in roots:
        node=root.node
        node=node.args[0] if isinstance(node,Form) and node.op=='not' else node
        if not isinstance(node,Atom):continue
        fields=dict(node.roles);subject=fields.get('subject')
        if node.predicate in {'count','count_bound'}:
            address=atom('property_of',property=Ref('amount','kind'),subject=atom('possessed',owner=subject,subject=fields.get('object')))
        elif node.predicate=='state' and isinstance(fields.get('dimension'),str):
            address=atom('property_of',property=Ref(fields['dimension'],'kind'),subject=subject)
        elif node.predicate=='property_interval':address=fields.get('property')
        else:continue
        if isinstance(address,Atom):index[address].append(root)
    return index


def owned_numeric_input(world, operand, roots, provenance, at):
    """Resolve a native property address without guessing its value or owner.

    Use the same projected evidence that answers state/count queries. Only
    positive unscoped exact operands qualify; conflicts, bounds without an
    exact value, and nonidentical descriptions stay open. This is a read,
    not a state write or a new rule of ownership.
    """
    if not isinstance(operand,Atom) or operand.predicate!='property_of':return None
    fields=dict(operand.roles);head=fields.get('property');owner=fields.get('subject')
    if set(fields)!={'property','subject'} or not isinstance(head,Ref) or head.sort!='kind':return None
    if head==Ref('amount','kind') and isinstance(owner,Atom) and owner.predicate=='possessed':
        r=dict(owner.roles);bearer=r.get('owner');kind=r.get('subject')
        if (set(r)!={'owner','subject'} or not isinstance(bearer,Ref) or bearer.sort not in {'entity','kind'}
                or not isinstance(kind,Ref) or kind.sort!='kind'):return None
        evidence=count_evidence([(bearer,kind)],roots,provenance)
        if evidence is None:return None
        (value,),deps=evidence
        return value,atom('count',subject=bearer,object=kind,count=value),tuple(deps)
    if not isinstance(owner,Ref) or owner.sort not in {'entity','kind'}:return None
    # A quantitative property can be described by the existing state slot.
    # Do not substitute another dimension just because its unit is equal.
    unit=world.seed.get('property_units',{}).get(head.name)
    if unit is None:return None
    from .quantities import canonical,quantity_unit
    positive={};negative=set();intervals=[]
    for root in roots:
        node=root.node;denied=isinstance(node,Form) and node.op=='not'
        node=node.args[0] if denied else node
        if not isinstance(node,Atom):continue
        r=dict(node.roles)
        if node.predicate=='state' and set(r)=={'subject','dimension','value'} and r['subject']==owner and r['dimension']==head.name:
            value=r['value']
            if not isinstance(value,Number) or quantity_unit(value)!=unit:return None
            value=canonical(value)
            if denied:negative.add(value)
            else:positive.setdefault(value,[]).extend(provenance[root.id]['dependencies'])
        elif node.predicate=='property_interval' and r.get('property')==operand:
            lower,upper=r.get('lower'),r.get('upper')
            if not all(isinstance(v,Number) and quantity_unit(v)==unit for v in (lower,upper)):return None
            intervals.append((canonical(lower),canonical(upper),denied))
    if len(positive)!=1:return None
    value,deps=next(iter(positive.items()))
    if value in negative or any((lo.value<=value.value<=hi.value)==denied for lo,hi,denied in intervals):return None
    return value,atom('state',subject=owner,dimension=head.name,value=value),tuple(dict.fromkeys(deps))


def owned_interval_target(world, goal, index):
    """Return a reported interval for an unanswered *single* property goal.

    This is selection of an existing owned native relation, not interval
    arithmetic, a new exact measurement, or promotion of guarded candidates.
    Ambiguous or incompatible observations remain unresolved.
    """
    if not isinstance(goal,Atom) or goal.predicate!='computation_value' or index is None:return None
    fields=dict(goal.roles);operand=fields.get('expression')
    if not isinstance(fields.get('value'),Var) or not isinstance(operand,Atom) or operand.predicate!='property_of':return None
    r=dict(operand.roles);head=r.get('property');owner=r.get('subject')
    if not isinstance(head,Ref) or head.sort!='kind' or not isinstance(owner,Ref) or owner.sort not in {'entity','kind'}:return None
    unit=world.seed.get('property_units',{}).get(head.name)
    if unit is None:return None
    from .quantities import canonical,quantity_unit
    intervals={};denied_intervals=[];values=set();denied_values=set()
    for root in index.get(operand,()):
        node=root.node;denied=isinstance(node,Form) and node.op=='not'
        node=node.args[0] if denied else node
        if not isinstance(node,Atom):continue
        roles=dict(node.roles)
        if node.predicate=='property_interval' and roles.get('property')==operand:
            lo,hi=roles.get('lower'),roles.get('upper')
            if not all(isinstance(v,Number) and quantity_unit(v)==unit for v in (lo,hi)):return None
            lo,hi=canonical(lo),canonical(hi)
            if lo.value>hi.value:return None
            if denied:denied_intervals.append((lo,hi))
            else:intervals.setdefault((lo,hi),node)
        elif node.predicate=='state' and roles.get('subject')==owner and roles.get('dimension')==head.name:
            value=roles.get('value')
            if not isinstance(value,Number) or quantity_unit(value)!=unit:return None
            (denied_values if denied else values).add(canonical(value))
    if len(intervals)!=1 or len(values)>1:return None
    (lo,hi),target=next(iter(intervals.items()))
    if any(l.value<=lo.value and h.value>=hi.value for l,h in denied_intervals):return None
    if any(v in denied_values or not lo.value<=v.value<=hi.value or
           any(l.value<=v.value<=h.value for l,h in denied_intervals) for v in values):return None
    if lo==hi and lo in denied_values:return None
    return target


def _count_interval(claims, denials):
    """One owned count domain, with signed exact and interval evidence.

    Never choose an exact count by recency. Negative bounds are strict and
    cardinalities are discrete. A contradiction leaves the domain open.
    """
    exact={value for order,value in claims if order is None}
    if len(exact)>1:return None
    lo=max((v.value for order,v in claims if order is None or order.name=='minimum'),default=0)
    hi=min((v.value for order,v in claims if order is None or order.name=='maximum'),default=None)
    for order,value in denials:
        if order is None:
            if value in exact:return None
        elif order.name=='minimum':
            if lo>=value.value:return None
            upper=value.value-1;hi=upper if hi is None else min(hi,upper)
        elif order.name=='maximum':
            if hi is not None and hi<=value.value:return None
            # A denial can constrain consistency, but is not a positive
            # cardinality witness for this deduction.
    if hi is not None and lo>hi:return None
    if any(order is not None and order.name=='maximum' and hi is not None and hi<=value.value
           for order,value in denials):return None
    if hi is not None and lo==hi and (None,Number(lo)) in denials:return None
    return lo,hi


def _count_term(node,owner):
    negative=isinstance(node,Form) and node.op=='not'
    node=node.args[0] if negative else node
    if not isinstance(node,Atom) or node.predicate not in {'count','count_bound'}:return None
    r=dict(node.roles);sub=r.get('object');value=r.get('count')
    order=r.get('order') if node.predicate=='count_bound' else None
    if (set(r)!=({'subject','object','count','order'} if node.predicate=='count_bound' else {'subject','object','count'})
            or r['subject']!=owner or not isinstance(sub,Ref) or sub.sort!='kind'
            or not isinstance(value,Number) or value.unit or value.value.denominator!=1 or value.value<0
            or node.predicate=='count_bound' and order not in {Ref('minimum','order'),Ref('maximum','order')}):return None
    return sub,(order,value),negative


def _count_domain_rows(roots,provenance,owner,*,guarded=False):
    """Exact positive and negative count premises, partitioned by guards.

    Only the existing validated whole-label inflection projection can expose
    a guarded count here. Other descriptive, modal, attributed, historical,
    and alternative contexts stay opaque. A guard is never a bare identity.
    """
    groups={}
    for root in roots:
        node=root.node;p=provenance[root.id];contexts=[];original=None
        if guarded and p['rule']=='active_attested_inflection':
            while isinstance(node,Atom) and node.predicate=='described_part':
                fields=dict(node.roles)
                if set(fields)!={'content','context'}:break
                contexts.append(fields['context']);node=fields['content']
            if len(contexts)!=2:continue
            source,hypothesis=contexts
            if not isinstance(hypothesis,Atom) or hypothesis.predicate!='unresolved_fragment':continue
            h=dict(hypothesis.roles);raw=_count_term(source,owner);refined=_count_term(node,owner)
            if (h.get('reason')!='nominal_inflection_hypothesis' or h.get('content')!=source
                    or not raw or not refined or raw[1:]!=refined[1:]
                    or h.get('original')!=raw[0] or h.get('alternative')!=refined[0]):continue
            original=raw[0]
        parsed=_count_term(node,owner)
        if parsed is None:continue
        sub,claim,negative=parsed;key=(tuple(contexts),sub,original)
        group=groups.setdefault(key,({},{}))
        group[negative].setdefault(claim,p)
    return groups


def _count_type_graph(world,roots,provenance,at,*,preferred=False):
    graph=world.kind_edges(at);denied=set();owners={}
    if not preferred:return graph,denied,owners
    # Read the same category projections that answer native classification
    # queries, rather than installing them as independent lexical evidence.
    for root in roots:
        node=root.node;negative=isinstance(node,Form) and node.op=='not'
        node=node.args[0] if negative else node
        if not isinstance(node,Atom) or node.predicate!='isa':continue
        r=dict(node.roles);sub=r.get('subject');parent=r.get('kind')
        if not all(isinstance(v,Ref) and v.sort=='kind' for v in (sub,parent)):continue
        if negative:denied.add((sub,parent));continue
        p=provenance[root.id];owner=p.get('ownership')
        if not owner or owner.get('context_guard') is not None:continue
        deps=tuple(p['dependencies'])
        edge=(parent,deps)
        if edge not in graph.get(sub,[]):graph.setdefault(sub,[]).append(edge)
        owners[deps]=owner
    return graph,denied,owners


def count_lower_bounds(world,owner,kind,roots,provenance,at,*,guarded=False):
    """Proof-bearing cardinal lower bounds from one compatible count domain.

    This is shared native quantity computation, not a lexical head rule. A
    subtype contributes at most its own witnessed lower bound. Neither two
    overlapping categories nor mutually exclusive interpretations are added.
    Every guarded premise produces a conclusion under the identical guards.
    """
    groups=_count_domain_rows(roots,provenance,owner,guarded=guarded)
    if not groups:return
    graph,denied,type_owners=_count_type_graph(world,roots,provenance,at,preferred=guarded)
    for (contexts,sub,original),(claims,denials) in groups.items():
        if not claims:continue
        # Recheck a refined domain against both its immutable source label
        # and any independently available exact canonical domain. The guards
        # are not a reason to ignore contradictory direct evidence.
        merged=dict(claims);opposed=dict(denials)
        for label in dict.fromkeys((sub,original)) if contexts else ():
            positive,negative=groups.get(((),label,None),({},{}))
            merged.update(positive);opposed.update(negative)
        interval=_count_interval(merged,opposed)
        if interval is None:continue
        if sub==kind:
            proof=()
        else:
            if owner.sort!='entity':continue
            compatible,proof=kind_evidence(world,sub,kind.name,at,graph=graph)
            if compatible is not True or not proof:continue
            if denied:
                paths=world.type_paths(sub,at,graph);reachable={sub,*paths}
                if any(a in reachable and b in reachable for a,b in denied):continue
        candidates=[(v,p) for (order,v),p in claims.items()
                    if (order is None or order.name=='minimum') and v.value>0]
        if not candidates:continue
        value,p=max(candidates,key=lambda row:row[0].value)
        # A direct broader count or upper bound can dispute this lower
        # bound. Do not manufacture a seemingly usable partial from it.
        if guarded and sub!=kind:
            positive,negative=groups.get(((),kind,None),({},{}))
            if _count_interval({**positive,(Ref('minimum','order'),value):p},negative) is None:continue
        deps=tuple(dict.fromkeys((*p['dependencies'],*proof)))
        premise_owners=tuple(o for keys,o in type_owners.items() if set(keys)<=set(proof))
        ownership={**p.get('ownership',{}),'counted_kind':encode(sub),
                   'premise_owners':premise_owners,'contexts':[encode(c) for c in contexts]}
        yield value,contexts,deps,ownership,sub


def subtype_count_bound(world,node,roots,provenance,at):
    """A counted subtype witnesses a lower bound of its proven supertype."""
    if not isinstance(node,Atom) or node.predicate!='count_bound':return None
    r=dict(node.roles)
    if set(r)!={'subject','object','count','order'} or r['order']!=Ref('minimum','order'):return None
    owner,kind,limit=r['subject'],r['object'],r['count']
    if not isinstance(owner,Ref) or owner.sort!='entity' or not isinstance(kind,Ref) or kind.sort!='kind' or not isinstance(limit,Number) or limit.unit or limit.value.denominator!=1 or limit.value<=0:return None
    for value,_,deps,_,sub in count_lower_bounds(world,owner,kind,roots,provenance,at):
        if sub!=kind and value.value>=limit.value:return node,deps
    return None


def owned_count_consequences(world,query,roots,provenance,at):
    """Select relevant weaker count consequences without replacing the goal.

    Native exact queries remain exact. For an open total, return a witnessed
    lower bound separately, not an exact binding. For a guarded threshold,
    return the same threshold with its complete interpretation envelope.
    """
    if not getattr(world,'active_reading',False) or world.chronological:return []
    contexts=[];body=query
    while isinstance(body,Atom) and body.predicate=='described_part':
        r=dict(body.roles)
        if set(r)!={'content','context'}:return []
        contexts.append(r['context']);body=r['content']
    if not isinstance(body,Atom) or body.predicate not in {'count','count_bound'}:return []
    r=dict(body.roles);owner=r.get('subject');kind=r.get('object');limit=r.get('count')
    if not isinstance(owner,Ref) or owner.sort not in {'entity','kind'} or not isinstance(kind,Ref) or kind.sort!='kind':return []
    selecting=body.predicate=='count' and set(r)=={'subject','object','count'} and isinstance(limit,Var) and limit.sort=='number'
    threshold=(body.predicate=='count_bound' and set(r)=={'subject','object','count','order'} and r['order']==Ref('minimum','order')
               and isinstance(limit,Number) and not limit.unit and limit.value.denominator==1 and limit.value>0)
    if not (selecting or threshold):return []
    results={}
    for value,guards,deps,ownership,sub in count_lower_bounds(world,owner,kind,roots,provenance,at,guarded=True):
        if contexts and tuple(contexts)!=guards:continue
        if threshold and value.value<limit.value:continue
        result=atom('count_bound',subject=owner,object=kind,count=value if selecting else limit,order=Ref('minimum','order'))
        for guard in reversed(guards):result=atom('described_part',content=result,context=guard)
        results.setdefault(result,(result,deps,'owned_count_lower_bound',ownership))
        if len(results)>8:break # caller reports incomplete discovery
    return list(results.values())

def counted_comparison(node, roots, provenance):
    """Query-local computation on explicitly attested counts and thresholds."""
    body=node.args[0] if isinstance(node,Form) and node.op=='not' else node
    if not isinstance(body,Atom):return None
    roles=dict(body.roles);deps=[]
    if body.predicate in {'count_bound','sufficient_count'}:
        expected={'subject','object','count','order'} if body.predicate=='count_bound' else {'subject','object'}
        if set(roles)!=expected:return None
        owner,kind=roles.get('subject'),roles.get('object')
        # An explicitly stated generic count supports arithmetic about that
        # same owner and part. Goal sufficiency remains an actual-owner query.
        owner_sorts={'entity','kind'} if body.predicate=='count_bound' else {'entity'}
        if not isinstance(owner,Ref) or owner.sort not in owner_sorts or not isinstance(kind,Ref) or kind.sort!='kind':return None
        if body.predicate=='sufficient_count':
            # Enough is relative to an actual stated target. Do not supply a
            # default count or choose between independent goals.
            goals={};denials=set()
            for root in roots:
                n=root.node;negative=isinstance(n,Form) and n.op=='not';n=n.args[0] if negative else n
                if not isinstance(n,Atom) or n.predicate!='goal':continue
                r=dict(n.roles);target=r.get('content')
                if r.get('owner')!=owner or not isinstance(target,Atom) or target.predicate!='count_bound':continue
                r=dict(target.roles)
                if r.get('subject')!=owner or r.get('object')!=kind or r.get('order')!=Ref('minimum','order'):continue
                if negative:denials.add(target)
                else:goals.setdefault(target,provenance[root.id]['dependencies'])
            if len(goals)!=1:return None
            target,proof=next(iter(goals.items()))
            if target in denials:return None
            roles=dict(target.roles);deps.extend(proof)
        bound=roles.get('count');order=roles.get('order')
        if not isinstance(bound,Number) or bound.unit or bound.value.denominator!=1 or bound.value<=0 or order not in {Ref('minimum','order'),Ref('maximum','order')}:return None
        result=count_evidence([(owner,kind)],roots,provenance,queried_bound=((owner,kind),order,bound) if body.predicate=='count_bound' else None)
        if result is None:return None
        values,proof=result;deps.extend(proof);values.append(bound)
        op='ge' if order.name=='minimum' else 'le'
    elif body.predicate=='ordered_comparison':
        if set(roles)!={'left','right','order'} or roles['order'] not in {Ref('greater','order'),Ref('less','order')}:return None
        addresses=[]
        for name in ('left','right'):
            operand=roles[name]
            if not isinstance(operand,Atom) or operand.predicate!='property_of':return None
            r=dict(operand.roles);owned=r.get('subject')
            if r.get('property')!=Ref('amount','kind') or not isinstance(owned,Atom) or owned.predicate!='possessed':return None
            r=dict(owned.roles);owner,kind=r.get('owner'),r.get('subject')
            if not isinstance(owner,Ref) or owner.sort!='entity' or not isinstance(kind,Ref) or kind.sort!='kind':return None
            addresses.append((owner,kind))
        if addresses[0][1]!=addresses[1][1]:return None
        result=count_evidence(addresses,roots,provenance)
        if result is None:return None
        values,deps=result;op='gt' if roles['order'].name=='greater' else 'lt'
    else:return None
    from .computation import evaluate
    holds=evaluate(atom('compute:'+op,left=values[0],right=values[1]))
    return (body if holds else Form('not',(body,))),tuple(dict.fromkeys(deps))


def action_pattern_evidence(world,pattern,action,at,mapping=None):
    """Match a generic native action to a concrete one with positive type proof."""
    if not isinstance(pattern,Atom) or not isinstance(action,Atom) or pattern.predicate!=action.predicate:return None
    expected,actual=dict(pattern.roles),dict(action.roles)
    if expected.keys()!=actual.keys():return None
    deps=[];mapping=mapping or {}
    for role,value in expected.items():
        item=actual[role]
        if isinstance(value,Ref) and value.sort=='kind':
            if item not in world.entities or value in mapping and mapping[value]!=item:return None
            state,proof=kind_evidence(world,item,value.name,at)
            if state is not True:return None
            deps.extend(proof)
        elif value!=item:return None
    return tuple(dict.fromkeys(deps))


def contextual_prerequisites(world,query,roots,provenance,at):
    """Query-local specialization of a requirement, not an actual action.

    Keep signed evidence (including competing requirements), type evidence and
    exact participant bindings. No closed-world conclusion for missing rules.
    """
    body=query.args[0] if isinstance(query,Form) and query.op=='not' else query
    if not isinstance(body,Atom) or body.predicate!='prerequisite':return []
    roles=dict(body.roles);resource,action=roles.get('subject'),roles.get('object')
    if set(roles)!={'subject','object'} or not isinstance(resource,Ref) or resource.sort!='kind' or not isinstance(action,Atom):return []
    if kind_evidence(world,resource,'entity',at)[0] is not True:return []
    from .transitions import instance_frame
    spec=world.seed['frames'].get(action.predicate)
    if not spec or spec.get('stative') or not instance_frame(world,dict(action.roles),spec):return []
    seen=set();out=[]
    for root in roots:
        n=root.node;negative=isinstance(n,Form) and n.op=='not';n=n.args[0] if negative else n
        if not isinstance(n,Atom) or n.predicate!='prerequisite' or n==body:continue
        r=dict(n.roles)
        if r.get('subject')!=resource:continue
        evidence=action_pattern_evidence(world,r.get('object'),action,at)
        if evidence is None:continue
        deps=tuple(dict.fromkeys((*provenance[root.id]['dependencies'],*evidence)))
        result=Form('not',(body,)) if negative else body
        if (result,deps) not in seen:out.append((result,deps,'contextual_prerequisite'));seen.add((result,deps))
    return out


def repetition_evidence(world,query,roots,provenance,at):
    """Two distinct positive occurrence identities, never two descriptions."""
    body=query.args[0] if isinstance(query,Form) and query.op=='not' else query
    if not isinstance(body,Atom) or body.predicate!='repeated_action' or set(dict(body.roles))!={'content'}:return None
    content=dict(body.roles)['content'];events={};denied=set()
    if not isinstance(content,Atom) or content.predicate not in world.seed['frames']:return None
    for root in roots:
        n=root.node;negative=isinstance(n,Form) and n.op=='not';n=n.args[0] if negative else n
        if not isinstance(n,Atom) or n.predicate!='occurred':continue
        r=dict(n.roles)
        if r.get('content')!=content:continue
        if negative:denied.add(r.get('event'))
        else:events.setdefault(r.get('event'),provenance[root.id]['dependencies'])
    # The native occurrence ledger already passed its independent audit.
    selected=[ev for ev in world.events if ev.step<=at and ev.meaning==content and ev.id in events and ev.id not in denied]
    if len(selected)<2:return None
    a,b=selected[:2]
    return body,tuple(dict.fromkeys((*events[a.id],*events[b.id]))),'distinct_occurrence_repetition'
