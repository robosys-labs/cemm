"""Query-local unresolved ownership, independent of partial-use qualification.

This is a view of existing source roots and answer dependencies, not another
world or a truth/completeness gate. A useful binding can coexist with an open
operation on the same state owner. Other participants and nonasserting scopes
must not make that binding wait for whole-source closure.
"""
from .model import Atom, Form, Ref, encode
from .reasoning import free_vars


def _state_goal(node):
    if isinstance(node, Form) and node.op == 'not' and len(node.args) == 1:
        node = node.args[0]
    if not isinstance(node, Atom):
        return None
    roles = dict(node.roles)
    owner = roles.get('subject')
    if not isinstance(owner, Ref) or owner.sort not in {'kind', 'entity', 'agent'}:
        return None
    if node.predicate == 'state' and isinstance(roles.get('dimension'), str):
        slot = ('state', roles['dimension'])
    elif node.predicate in {'count', 'count_bound', 'has'}:
        operand = roles.get('object', roles.get('kind'))
        if operand is None or free_vars(operand):
            return None
        slot = ('possession', operand)
    elif node.predicate in {'in', 'owner'}:
        slot = (node.predicate,)
    else:
        # Static classifications, requested action roles and arbitrary scoped
        # propositions do not inherit a current-state interference obligation.
        return None
    return owner, slot


def _computation_inputs(node):
    """Exact property operands of a native value goal, not new facts."""
    if not isinstance(node,Atom) or node.predicate!='computation_value':return ()
    from .computation import BINARY_OPERATIONS
    selected=[];todo=[dict(node.roles).get('expression')];work=0
    while todo and work<512:
        value=todo.pop();work+=1
        if not isinstance(value,Atom):continue
        fields=dict(value.roles)
        if value.predicate.startswith('compute:') and value.predicate[8:] in BINARY_OPERATIONS:
            todo.extend(fields.values());continue
        if value.predicate=='property_of':selected.append(value)
    return tuple(dict.fromkeys(selected))


def _selected_state_goals(node):
    """Owned leaves of a computation are state goals, not asserted results."""
    single=_state_goal(node)
    if single is not None:return (single,)
    selected=[]
    for value in _computation_inputs(node):
        fields=dict(value.roles)
        prop,owner=fields.get('property'),fields.get('subject')
        if not isinstance(prop,Ref) or prop.sort!='kind':continue
        if prop.name=='amount' and isinstance(owner,Atom) and owner.predicate=='possessed':
            roles=dict(owner.roles);bearer=roles.get('owner');kind=roles.get('subject')
            if isinstance(bearer,Ref) and isinstance(kind,Ref):selected.append((bearer,('possession',kind)))
        elif isinstance(owner,Ref):selected.append((owner,('state',prop.name)))
    return tuple(dict.fromkeys(selected))


def _relational_goal_needs(world,query,answer):
    """Use the *existing* three-valued relational contract as an inquiry source.

    A preferred category description and an independently licensed operand
    have different contracts. A missing type for a retained, goal-matching
    relation remains an exact addressed need even when the category is
    otherwise answerable. Only positive current occurrences are considered;
    candidate relevance is not evidence that a candidate relation is true.
    """
    from .relational import contract,description_report,typed_operand_needs
    from .reasoning import match
    from .situations import active_constituents,native_at
    if not isinstance(query,Atom) or answer.get('native_status',answer.get('status'))!='unknown':return (),0
    inputs=set(_computation_inputs(query))
    if not inputs and not (contract(world,query) or query.predicate in world.seed['frames']):return (),0
    # A supported partial interval already answers the range aspect. Do not
    # seek another lexical or type lesson merely because the exact scalar
    # remains unknown. Multi-input expressions still need each operand.
    if len(inputs)==1 and any(p.get('relation_to_goal')=='reported_interval_not_exact_value'
                              for p in answer.get('partial_consequences',())):return (),0
    def matches(node):
        if not isinstance(node,Atom) or free_vars(node):return False
        if inputs:
            return node.predicate=='property_interval' and dict(node.roles).get('property') in inputs
        return node.predicate==query.predicate and match(query,node) is not None
    needs=[];checks=0;seen=set();attention=getattr(world,'active_attention',None)
    for source,record in getattr(world,'active_roots',{}).items():
        for path,part,_,_,scope in active_constituents(world,source,record):
            if scope is not None:continue
            checks+=1
            # Reuse the current occurrence, not a substituted or retracted
            # candidate. A rebound role needs its own source-ownership path.
            try:
                if native_at(record['root'],path)!=part:continue
            except (KeyError,IndexError,TypeError):continue
            if matches(part):
                state,_,missing=description_report(world,part)
                if state is not None:continue
                for local,value,expected in typed_operand_needs(world,part):
                    address=(*path,*local)
                    key=(source,address,expected)
                    if key in seen:continue
                    seen.add(key)
                    needs.append({'source':source,'address':list(address),'reason':'relational_type_prerequisite',
                                  'value':encode(value),'expected':expected,'relation_address':list(path),
                                  'relation':encode(part)})
            elif attention is not None and isinstance(part,Atom) and part.predicate=='unresolved_action':
                # An explicit retained relational candidate under an open
                # action may be the exact requested relation. Ask about the
                # parent action rather than assuming the candidate or asking
                # for an unrelated noun definition. Only directly owned
                # current candidates (not nested possibilities) qualify.
                for role,operand in part.roles:
                    target=attention.targets.get((source,(*path,role)),{})
                    if (target.get('kind')!='native_relation' or target.get('scope') is not None
                            or target.get('fragment')!=operand or target.get('context_guard')!=operand
                            or not attention._source_current(world,source,(*path,role))):continue
                    candidates=tuple(c for c in target.get('candidates',()) if matches(c))
                    if candidates:
                        needs.append({'source':source,'address':list(path),'reason':'goal_relation_candidate',
                                      'value':encode(part),'candidate_address':list((*path,role)),
                                      'candidates':encode(candidates)})
    return tuple(needs),checks


def _positive_open(node, address=()):
    """Walk only explicit positive ownership, retaining exact native addresses."""
    if isinstance(node, Form):
        if node.op in {'and', 'contrast'}:
            for index, child in enumerate(node.args):
                yield from _positive_open(child, (*address, index))
        elif node.op == 'ongoing' and len(node.args) == 1:
            # A positive current operation can leave the owner's requested
            # state unresolved. This is a need inside the original aspect,
            # not a projection of its body as an event or completed effect.
            yield from _positive_open(node.args[0], (*address, 0))
        return
    if not isinstance(node, Atom):
        return
    roles = dict(node.roles)
    if (node.predicate == 'qualified' and set(roles) == {'content', 'occurrence'}
            and roles['occurrence'] is False):
        yield from _positive_open(roles['content'], (*address, 'content'))
    elif node.predicate in {'unresolved_action', 'unresolved_property'}:
        yield node, address
    elif (node.predicate == 'unresolved_fragment'
            and str(roles.get('reason', '')).startswith('predicate_open:')):
        # This is the constructor's owned unresolved predicate, not an
        # arbitrary token span or an inferred effect of an unfamiliar word.
        yield node, address


def _retained_head(node, target, *, address=(), force=None):
    """Find one owned fragment whose content matches target under explicit force.

    Only modal content, negation and non-occurring qualification are traversed.
    Alternatives, binders, quotation and arbitrary roles remain closed.
    """
    from .reasoning import semantic_key
    force = {} if force is None else force
    if isinstance(node, Form):
        if node.var is None and node.op == 'not' and len(node.args) == 1:
            return _retained_head(node.args[0], target, address=(*address, 0),
                                  force={**force, 'negated': not force.get('negated', False)})
        return None
    if not isinstance(node, Atom):
        return None
    roles = dict(node.roles)
    if node.predicate == 'unresolved_fragment':
        content = roles.get('content')
        if content is not None and semantic_key(content) == semantic_key(target):
            return node, address, force
        return None
    if node.predicate == 'modal_unspecified' and 'content' in roles:
        return _retained_head(roles['content'], target, address=(*address, 'content'),
                              force={**force, 'form': roles.get('form'),
                                     'negated': force.get('negated', False) or roles.get('negated') is True})
    if node.predicate == 'qualified' and roles.get('occurrence') is False and 'content' in roles:
        return _retained_head(roles['content'], target, address=(*address, 'content'), force=force)
    return None


def goal_dependencies(world, query, answer):
    """Expose known relevant needs without withdrawing a supported partial.

    The bounded profile covers native state/possession/location goals and
    fixed ungrounded arguments in exactly matched closed frame goals. It does
    not claim exhaustive relevance discovery for arbitrary open syntax. The
    original proof and coverage receipts remain authoritative for their own
    contracts; this receipt only prevents an unrelated grounding threshold
    from terminating inquiry about an explicitly owned unresolved operation.
    """
    result = {'profile': 'owned_state_dependencies', 'pending': [], 'checks': 0}
    # A closed question may repeat a partially understood frame verbatim.
    # Its own ungrounded fixed argument is still a need even when the
    # asserted tree supports the query. Only exact, used source roots (or
    # exact addressed projections) qualify; no unrelated source gaps or
    # unselected WH roles are imported into this inquiry.
    if query is not None and not free_vars(query) and answer.get('native_status',answer.get('status'))=='supported':
        from .comprehension import assess_meaning, _assertion_sources
        from .situations import native_at
        owners=_assertion_sources(answer)
        roots=getattr(world,'active_roots',{})
        matches={(source,()) for source in owners if source in roots and roots[source]['root']==query}
        for projection in answer.get('projection',{}).values():
            owner=projection.get('ownership',{});source=owner.get('source')
            address=tuple(owner.get('address',()))
            if source not in roots:continue
            try:
                if native_at(roots[source]['root'],address)==query:matches.add((source,address))
            except (KeyError,IndexError,TypeError):continue
        if matches:
            metric=assess_meaning(world,query,exclude_sources=owners)
            for row in metric['obligations']:
                result['checks']+=1
                address=tuple(row['address'])
                if row['grounded'] or not address or row.get('role')=='subject':continue
                try:
                    value=native_at(query,address);parent=native_at(query,address[:-1])
                except (KeyError,IndexError,TypeError):continue
                if not (isinstance(value,Ref) and value.sort=='kind' and isinstance(parent,Atom) and parent.predicate in world.seed['frames']):continue
                for source,prefix in sorted(matches,key=repr):
                    result['pending'].append({'source':source,'address':list(prefix+address),
                        'reason':'fixed_goal_operand_unresolved','value':encode(value)})
    # A proved guarded answer still has an unresolved interpretation. Use
    # the actual projection receipt, not a second candidate search, to direct
    # inquiry to its current owned fragment. Its proof cannot settle itself.
    seen_hypotheses=set()
    from .model import decode
    from .situations import native_at
    for partial in answer.get('partial_consequences',()):
        if partial.get('relation_to_goal')!='owned_relation_hypothesis_not_asserted':continue
        for projection in partial.get('projection',{}).values():
            if projection.get('rule') not in {'active_owned_relation_hypothesis','active_nominal_head_hypothesis'}:continue
            owner=projection.get('ownership',{});source=owner.get('source');address=tuple(owner.get('address',()))
            if (source,address) in seen_hypotheses:continue
            try:value=native_at(world.active_roots[source]['root'],address)
            except (KeyError,IndexError,TypeError):continue
            if value!=decode(owner.get('context_guard')):continue
            seen_hypotheses.add((source,address))
            result['pending'].append({'source':source,'address':list(address),'reason':'guarded_relation_confirmation',
                'value':encode(value),'candidate':partial['query']})
            # Ask about an actual typed leaf inside the selected candidate,
            # not the collection as a whole. This is an independent lesson,
            # never confirmation of the guarded interpretation itself.
            from .relational import typed_operand_needs, material_description_projection
            from .reasoning import match
            pattern=dict(decode(partial['query']).roles).get('content')
            raw=dict(value.roles).get('candidate') if isinstance(value,Atom) else None
            if isinstance(raw,Atom) and isinstance(pattern,Atom):
                view=material_description_projection(raw)
                if match(pattern,raw) is not None or view is not None and match(pattern,view) is not None:
                    for local,operand,expected in typed_operand_needs(world,raw):
                        leaf=(*address,'candidate',*local)
                        try:
                            if native_at(world.active_roots[source]['root'],leaf)!=operand:continue
                        except (KeyError,IndexError,TypeError):continue
                        result['pending'].append({'source':source,'address':list(leaf),
                            'reason':'guarded_relational_type_prerequisite','value':encode(operand),
                            'expected':expected,'relation_address':list((*address,'candidate')),
                            'relation':encode(raw)})
    # A context-qualified native proof is useful even when the literal goal
    # remains unknown. Route inquiry to the exact current context opener,
    # not to unrelated category words. This does not authorize scope removal.
    from .situations import context_owner_root
    if answer.get('native_status',answer.get('status'))=='unknown':
        for partial in answer.get('partial_consequences',()):
            if (partial.get('relation_to_goal') not in {'context_qualified_not_unconditional',
                    'context_qualified_exact_nominal_not_unconditional','context_qualified_role_not_occurrence'}
                    or partial.get('native_status')!='supported' or not partial.get('premise_derivation_valid')
                    or not partial.get('dependency_check_complete') or partial.get('dependency_conflicts')):continue
            scoped=decode(partial.get('query'))
            if not isinstance(scoped,Atom) or scoped.predicate!='described_part':continue
            guard=dict(scoped.roles).get('context')
            if not isinstance(guard,Atom) or guard.predicate!='unresolved_fragment':continue
            fields=dict(guard.roles);anchor=fields.get('context_source')
            if fields.get('reason')!='descriptive_context_open' or anchor not in world.active_roots:continue
            root=world.active_roots[anchor]['root']
            if context_owner_root(world.active_roots[anchor])!=guard:continue
            if not any(p.get('rule')=='active_scoped_context_description' for p in partial.get('projection',{}).values()):continue
            if (anchor,()) in seen_hypotheses:continue
            seen_hypotheses.add((anchor,()))
            result['pending'].append({'source':anchor,'address':[],'reason':'descriptive_context_confirmation',
                'value':encode(root),'candidate':partial['query']})
    # A conditional proof from an existing controller assignment is a usable
    # partial, but not evidence that the author intended that assignment.
    # Ask at the exact source-owned choice, only if this proof actually used
    # the branch. Never ask about every ambiguity in the collection.
    if answer.get('native_status',answer.get('status'))=='unknown':
        attention=getattr(world,'active_attention',None)
        for row in answer.get('reading_interpretations',{}).get('conditional_support',()):
            proof=row['answer']
            if (row.get('support_kind')!='native' or proof.get('status')!='supported'
                    or not proof.get('premise_derivation_valid') or not proof.get('dependency_check_complete')
                    or proof.get('dependency_conflicts')):continue
            for assumption in row['assumptions']:
                source=assumption['source'];address=tuple(assumption['address']);branch=tuple(assumption['branch_address'])
                if (source,address) in seen_hypotheses:continue
                target=attention.targets.get((source,address),{}) if attention is not None else {}
                try:
                    root=world.active_roots[source]['root'];candidate=decode(assumption['meaning'])
                    fragment=native_at(root,address)
                    if (not isinstance(fragment,Atom) or fragment.predicate!='unresolved_fragment'
                            or native_at(root,branch)!=candidate):continue
                except (KeyError,IndexError,TypeError):continue
                reason=dict(fragment.roles).get('reason')
                if reason=='reduced_relative_controller_open':
                    if (target.get('kind')!='operand' or target.get('fragment')!=fragment
                            or (source,address) in attention.pending):continue
                    need='attachment_controller_confirmation'
                elif reason=='reference_alternatives_open':
                    if attention is None or not any(path==branch and meaning==candidate
                            for path,meaning in attention._interpretation_candidates(fragment,address)):continue
                    need='reference_binding_confirmation'
                else:continue
                if not any(p.get('ownership',{}).get('source')==source and tuple(p['ownership'].get('address',()))[:len(branch)]==branch
                           for p in proof.get('projection',{}).values()):continue
                seen_hypotheses.add((source,address))
                result['pending'].append({'source':source,'address':list(address),'branch_address':list(branch),'reason':need,
                    'value':encode(fragment),'candidate':encode(candidate),'bindings':proof.get('bindings',[]),
                    **({'reference_assumption':assumption['reference_assumption']}
                       if 'reference_assumption' in assumption else {})})
    relation_needs,checks=_relational_goal_needs(world,query,answer)
    result['pending'].extend(relation_needs);result['checks']+=checks
    # A licensed head retained under an unresolved argument is relevant to the
    # goal when its owned content is the goal's own content. Report the exact
    # remainder as a guard; never project the fragment as an assertion.
    if answer.get('native_status', answer.get('status')) == 'unknown' and query is not None:
        target = dict(query.roles).get('content') if isinstance(query, Atom) and query.predicate == 'modal_unspecified' else query
        if target is not None:
            for source, record in reversed(list(getattr(world, 'active_roots', {}).items())):
                found = _retained_head(record.get('root'), target)
                if found is None:
                    continue
                fragment, address, force = found
                result['pending'].append({'source': source, 'address': list(address),
                                          'reason': 'retained_head_argument_open',
                                          'value': encode(fragment), 'candidate': encode(target),
                                          'force': force})
                break
    selected = _selected_state_goals(query)
    if not selected:
        return result
    if len(selected)==1:
        owner,slot=selected[0]
        result['owner'] = encode(owner)
        result['slot'] = encode(slot)
    else:result['owned_inputs']=[{'owner':encode(owner),'slot':encode(slot)} for owner,slot in selected]
    # An open source actually used by a successful derivation can already
    # supply the requested partial through a separately described consequence.
    # Unknown lexical identity must not erase that legitimate native use.
    used = {(row['ownership']['source'], tuple(row['ownership']['address']))
            for row in answer.get('projection', {}).values()
            if isinstance(row.get('ownership'), dict)
            and 'source' in row['ownership'] and 'address' in row['ownership']}
    ignored = {(row['input'], row['gap'], row.get('target'))
               for row in answer.get('coverage', {}).get('irrelevant', ())}
    blocked = {(row['input'], row['gap'], row.get('target'))
               for row in answer.get('coverage', {}).get('blocking', ())}
    ignored -= blocked
    sources = dict.fromkeys(gap['input'] for gap in world.gaps
                            if (gap['input'], gap['reason'],
                             gap.get('detail', {}).get('target')) not in ignored)
    for source in sources:
        record = getattr(world, 'active_roots', {}).get(source)
        if record is None:
            continue
        for node, address in _positive_open(record['root']):
            result['checks'] += 1
            if (source, address) in used:
                continue
            roles = dict(node.roles)
            if node.predicate == 'unresolved_property':
                # A property sense is not an unbounded operation affecting
                # counts, ownership or location. Its dimension may be open.
                relevant = any(slot[0]=='state' and roles.get('subject')==owner for owner,slot in selected)
            else:
                relevant = any(roles.get(role) == owner for owner,_ in selected
                               for role in ('subject', 'object', 'patient', 'recipient'))
            if relevant:
                result['pending'].append({'source': source, 'address': list(address),
                                          'reason': 'owned_operation_unresolved',
                                          'value': encode(node)})
    return result
