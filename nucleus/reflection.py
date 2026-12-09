"""Reflection over the contracts that construction and evaluation actually use.

These descriptions are derived from the current native basis and its active
lessons. They are observations of an implementation, not source assertions
that the runtime has mastered an action or can perform it in the outside world.
"""
from copy import deepcopy

from .model import Atom, Form, Number, Ref, Var, atom, encode, decode


def _together(terms):
    return terms[0] if len(terms) == 1 else Form('and', tuple(terms))


def _effect_value(value, roles):
    if isinstance(value, str) and value.startswith('$'):
        role = value[1:]
        return Var(role, roles.get(role, 'any'))
    if type(value) is int:
        return Number(value)
    if isinstance(value, (str, bool)):
        return value
    # The full executable declaration remains in specification. Do not invent
    # a symbolic interpretation of an unfamiliar effect-expression language.
    return None


def expression_forms(world, contract):
    """Find active lexical access to one exact composed meaning."""
    expressions = world.seed.get('predicate_expressions', {})
    targets = {surface for surface, spec in expressions.items()
               if spec.get('kind') == 'meaning' and spec.get('id') == contract['id']}
    phrases = world.seed.get('predicate_phrases', {})
    forms = {surface for surface in targets if not surface.startswith('@')}
    forms.update(surface for surface, target in phrases.items() if target in targets)
    return sorted(forms)


def describe_expression(world, contract):
    """Reflect a learned composition itself, rather than its parser frame."""
    from .grounding_contracts import describe_contract
    specification = describe_contract(world, contract)
    parameters = contract['parameters']
    target = Ref(contract['id'], 'operation')
    forms = expression_forms(world, contract)
    dependencies = set(contract.get('dependencies', ()))
    dependencies.update(world.learned_forms[surface] for surface in forms
                        if surface in world.learned_forms)
    mode = contract['mode']
    terms = [atom('operation_mode', subject=target,
                  family=Ref('composition', 'contract_family'),
                  mode=Ref(mode, 'operation_mode')),
             atom('operation_expansion', subject=target,
                  content=decode(contract['template']))]
    for role, parameter in sorted(parameters.items()):
        domains = parameter.get('domains') or [parameter['type']]
        terms.extend(atom('operation_role', subject=target, role=Ref(role, 'role'),
                          domain=Ref(domain, 'type'),
                          accepts_open=bool(parameter.get('accepts_open')))
                     for domain in domains)
    instance_roles = sorted(role for role, parameter in parameters.items()
                            if parameter.get('requires_instance'))
    open_roles = sorted(role for role, parameter in parameters.items()
                        if parameter.get('accepts_open'))
    return {'operation': contract['id'], 'family': 'composition', 'mode': mode,
            'roles': list(parameters),
            'role_types': {role: parameter['type'] for role, parameter in parameters.items()},
            'parameters': deepcopy(parameters), 'modes': list(contract['modes']),
            'accepts_open_target': bool(open_roles), 'open_roles': open_roles,
            'forms': forms, 'specification': specification,
            'expansion': deepcopy(contract['template']),
            'construction': {'requires_role_shape': True,
                             'unknown_concept_does_not_assert_type': True,
                             'expands_native_meaning': True},
            'execution': {'runtime_dispatch': False,
                          'native_operations': True,
                          'physical_effects_require_instances': bool(instance_roles),
                          'required_instance_roles': instance_roles,
                          'external_action_authorized': False},
            'dependencies': sorted(dependencies),
            'meaning': encode(_together(terms)), 'terms': [encode(term) for term in terms]}


def describe_operation(world, name):
    """Describe a registered semantic operator in the current world."""
    from .cognition import OPERATIONS
    from .native_contracts import BUILTIN_ROLES
    from .grounding_contracts import expression_contract
    expression = expression_contract(world.seed, name)
    if expression is not None:
        return describe_expression(world, expression)
    frame = world.seed.get('frames', {}).get(name)
    relation = world.seed.get('relations', {}).get(name)
    cognitive = OPERATIONS.get(name)
    if cognitive is not None:
        family, mode = 'cognition', cognitive.mode
        roles = dict(frame['roles']) if frame else {
            role: 'meaning' if role == 'content' else 'agent' if role == 'subject' else 'reference'
            for role in cognitive.roles}
        spec = frame or {'roles': roles, 'effects': []}
    elif frame is not None:
        family = 'frame'
        modeled_effects = any(frame.get(key) for key in ('effects', 'may_change', 'state_complement', 'property_effect', 'state_delta'))
        mode = ('describe_state' if frame.get('stative') and not modeled_effects
                else 'model_state' if frame.get('stative') else 'model_event')
        roles, spec = frame['roles'], frame
    elif relation is not None:
        family, mode, roles, spec = 'relation', 'describe', relation['roles'], relation
    elif name in BUILTIN_ROLES:
        family = 'computation' if name.startswith('compute:') else 'builtin'
        mode = 'evaluate' if family == 'computation' else 'describe'
        roles = {role: 'any' for role in sorted(BUILTIN_ROLES[name])}
        spec = {'roles': roles}
    else:
        return None
    target = Ref(name, 'operation')
    open_roles = set(spec.get('concept_roles', ()))
    has_effects = any(spec.get(key) for key in ('effects', 'may_change', 'state_complement', 'property_effect', 'state_delta'))
    from .transitions import occurrence_bearers
    instance_roles = [role for role, _ in occurrence_bearers(
        {role: Var(role, domain) for role, domain in roles.items()}, spec)] if family == 'frame' else []
    dependencies = set()
    if name in getattr(world, 'learned_frames', {}):
        dependencies.add(world.learned_frames[name])
    forms = list(spec.get('forms', ()))
    forms.extend(surface for surface, operation in world.seed.get('predicate_phrases', {}).items()
                 if operation == name)
    for surface in forms:
        if surface in world.learned_forms:
            dependencies.add(world.learned_forms[surface])
    terms = [atom('operation_mode', subject=target, family=Ref(family, 'contract_family'),
                  mode=Ref(mode, 'operation_mode'))]
    terms.extend(atom('operation_role', subject=target, role=Ref(role, 'role'),
                      domain=Ref(domain, 'type'), accepts_open=role in open_roles)
                 for role, domain in sorted(roles.items()))
    for field, predicate in (('effects', 'operation_effect'), ('guards', 'operation_guard')):
        for index, row in enumerate(spec.get(field, ())):
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                continue
            role, dimension, raw = row
            value = _effect_value(raw, roles)
            if role not in roles or not isinstance(dimension, str) or value is None:
                continue
            terms.append(atom(predicate, subject=target, index=Number(index),
                              content=atom('state', subject=Var(role, roles[role]),
                                           dimension=dimension, value=value)))
    return {'operation': name, 'family': family, 'mode': mode,
            'roles': list(roles), 'role_types': dict(roles),
            'accepts_open_target': bool(open_roles), 'open_roles': sorted(open_roles),
            'forms': sorted(set(forms)), 'specification': deepcopy(spec),
            'construction': {'requires_role_shape': True,
                             'unknown_concept_does_not_assert_type': True},
            'execution': {'runtime_dispatch': cognitive is not None,
                          'host_execution_only': bool(spec.get('host_execution_only')),
                          'effect_mechanism': 'typed_state_delta' if spec.get('state_delta') else None,
                          'physical_effects_require_instances': bool(has_effects),
                          'required_instance_roles': instance_roles,
                          'external_action_authorized': False},
            'dependencies': sorted(dependencies),
            'meaning': encode(_together(terms)), 'terms': [encode(term) for term in terms]}


def lexical_bindings(world, target, *, limit=32):
    """Active lexical access, separate from content or task competence."""
    if not isinstance(target, Ref):
        return []
    rows = []
    if target.sort == 'operation':
        from .grounding_contracts import expression_contract
        expression = expression_contract(world.seed, target.name)
        spec = world.seed.get('frames', {}).get(target.name, {})
        forms = expression_forms(world, expression) if expression else spec.get('forms', ())
        for surface in forms:
            dep = world.learned_forms.get(surface)
            rows.append({'surface': surface, 'adapter': 'en',
                         'meaning': encode(target), 'dependencies': sorted(
                             set(expression.get('dependencies', ()) if expression else ()) |
                             ({dep} if dep else set()))})
    elif target.sort == 'kind' and target.name in world.seed.get('kinds', {}):
        dep = getattr(world, 'learned_kinds', {}).get(target.name)
        rows.append({'surface': target.name, 'adapter': 'en',
                     'meaning': encode(target), 'dependencies': [dep] if dep else []})
    for surface, entry in getattr(world, 'native_words', {}).items():
        piece = entry['piece']
        candidate = (Ref(piece['frame'], 'operation') if piece['type'] == 'action' else
                     Ref(piece['contract'], 'operation') if piece['type'] == 'expression' else
                     Ref(piece['operation'], 'operation') if piece['type'] == 'cognitive' else
                     Ref(piece['name'], 'kind') if piece['type'] == 'kind' else
                     Ref(piece['name'], 'topic') if piece['type'] == 'topic' else None)
        if candidate == target:
            rows.append({'surface': surface, 'adapter': 'native', 'meaning': encode(target),
                         'dependencies': [entry['id'], *entry.get('schema_dependencies', ())]})
    return sorted(rows, key=lambda row: (row['adapter'], row['surface']))[:limit]


def inspect_operation(view, node, target, selector=None):
    """Expose actual contracts through the ordinary native knowledge lens."""
    contract = describe_operation(view.world, target.name)
    terms = contract['terms'] if contract else []
    bindings = []
    status = 'supported' if contract else 'denied'
    if isinstance(selector, Var):
        bindings = [{selector.name: term} for term in terms[:view.max_facts]]
    elif selector is not None:
        status = 'supported' if encode(selector) in terms else 'unknown'
    result = view.answer(node, status, {
        'operation': node.predicate, 'target': encode(target),
        'state': 'known' if status == 'supported' else 'unfamiliar' if not contract else 'unresolved',
        'facts': [], 'native_contract': contract, 'contract_terms': terms,
        'lexical_bindings': lexical_bindings(view.world, target),
        'evidence_kind': 'native_operation_contract', 'open_dependencies': [],
        'search_complete': len(terms) <= view.max_facts if isinstance(selector, Var) else True,
        'absence_based': contract is None, 'task_competence_assessed': False}, bindings=bindings)
    result['query_learning'] = sorted(set(result.get('query_learning', ())) |
                                      set(contract['dependencies'] if contract else ()))
    return result
