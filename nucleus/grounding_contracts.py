"""Learned, typed compositions of the existing native meaning algebra.

A definition constructs a meaning; it never installs host code or a new truth
source.  Instantiation lowers its parameters before ordinary admission and
inspection, preserving the same scope, evidence and effect boundaries.
"""
from .model import Atom, Form, Number, Ref, Var, decode, encode
from .world import Gap


MAX_NODES = 512
MAX_DEPTH = 24
_DEFAULTS = {
    'subject': Var('@expression_subject', 'entity'),
    'object': Var('@expression_object', 'entity'),
    'content': Var('@expression_content', 'meaning'),
}


def expression_contract(seed, name):
    """Resolve an active surface or stable composition identity."""
    if not isinstance(name, str):
        return None
    table = seed.get('predicate_expressions', {})
    surface = seed.get('predicate_phrases', {}).get(name, name)
    direct = table.get(surface)
    if direct is not None and direct.get('kind') == 'meaning':
        return direct
    return next((row for row in table.values()
                 if row.get('kind') == 'meaning' and row.get('id') == name), None)


def _parameter_type(variable):
    if variable.sort in {'meaning', 'proposition'}:
        return 'meaning'
    if variable.sort in {'number', 'quantity', 'value', 'boolean', 'text', 'literal'}:
        return 'value'
    return 'reference'


def _bounded_terms(node):
    remaining = MAX_NODES
    def visit(value, depth=0):
        nonlocal remaining
        remaining -= 1
        if remaining < 0 or depth > MAX_DEPTH:
            raise Gap('grounding_expression_budget')
        yield value
        if isinstance(value, Atom):
            for _, child in value.roles:
                yield from visit(child, depth + 1)
        elif isinstance(value, Form):
            for child in value.args:
                yield from visit(child, depth + 1)
            if value.domain is not None:
                yield from visit(value.domain, depth + 1)
    return tuple(visit(node))


def _mode(world, node):
    from .cognition import OPERATIONS, OBSERVATION_FORMS
    if isinstance(node, Atom):
        cognitive = OPERATIONS.get(node.predicate)
        if cognitive is not None:
            return cognitive.mode
        frame = world.seed.get('frames', {}).get(node.predicate)
        if frame and any(frame.get(key) for key in
                         ('effects', 'may_change', 'state_complement', 'property_effect', 'state_delta')):
            return 'model_state' if frame.get('stative') else 'model_event'
        return 'describe'
    if isinstance(node, Form):
        if node.op in OBSERVATION_FORMS:
            return 'inspect' if isinstance(node.args[0], Atom) and node.args[0].predicate in OPERATIONS else 'describe'
        if node.op in {'not', 'and', 'or'}:
            modes = {_mode(world, child) for child in node.args}
            return next(iter(modes)) if len(modes) == 1 else 'compose'
    return 'describe'


def _stative(world, node):
    from .cognition import OPERATIONS, OBSERVATION_FORMS
    if isinstance(node, Atom):
        cognitive = OPERATIONS.get(node.predicate)
        frame = world.seed.get('frames', {}).get(node.predicate)
        return cognitive.mode == 'inspect' if cognitive else bool(frame.get('stative')) if frame else True
    if isinstance(node, Form):
        if node.op in OBSERVATION_FORMS:
            return True
        if node.op in {'not', 'and', 'or'}:
            return all(_stative(world, child) for child in node.args)
    # An explicitly scoped proposition is a description, not a current event.
    return True


def compile_contract(world, template, parameters=None, dependencies=()):
    """Validate a finite parameterized meaning without requiring its truth.

    Parameters are native variables, never sentence entities.  Unknown
    conceptual operands remain legal when their actual operator allows them;
    a definition cannot use an unresolved operator as an implementation.
    """
    from .reasoning import free_vars
    from .native_contracts import operator_shape, builtin_literal_problem
    from .transitions import role_types, occurrence_bearers
    from .grounding import constraints, digest
    if not isinstance(template, (Atom, Form)):
        raise Gap('grounding_expression_requires_meaning')
    terms = _bounded_terms(template)
    free = free_vars(template)
    if parameters is None:
        parameters = {key: value for key, value in _DEFAULTS.items() if value in free}
    if (not isinstance(parameters, dict) or not 1 <= len(parameters) <= 8
            or any(not isinstance(key, str) or not key or not isinstance(value, Var)
                   for key, value in parameters.items())
            or len(set(parameters.values())) != len(parameters)
            or set(parameters.values()) != set(free)):
        raise Gap('grounding_expression_parameter_scope')
    if (not isinstance(dependencies, (tuple, list, set, frozenset))
            or len(dependencies) > 128
            or any(not isinstance(dep, str) or not dep for dep in dependencies)):
        raise Gap('grounding_expression_dependencies')
    records = {role: {'variable': encode(variable), 'type': _parameter_type(variable),
                     'domains': set(), 'accepts_open': True, 'requires_instance': False}
               for role, variable in parameters.items()}
    by_variable = {variable: records[role] for role, variable in parameters.items()}
    modes = set()
    for node in terms:
        if not isinstance(node, Atom):
            continue
        shape = operator_shape(world, node)
        if not shape['known'] or not shape['valid'] or node.predicate.startswith('unresolved_'):
            raise Gap('grounding_expression_native_contract', {'operation': node.predicate})
        problem = builtin_literal_problem(node)
        if problem:
            raise Gap(problem)
        roles = dict(node.roles)
        frame = world.seed.get('frames', {}).get(node.predicate)
        relation = world.seed.get('relations', {}).get(node.predicate)
        if frame and frame.get('derived_expression'):
            raise Gap('grounding_expression_unexpanded_carrier')
        contract = frame or relation or {}
        if frame and frame.get('state_delta'):
            from .transitions import validate_delta
            bearer,condition=frame['state_delta']
            # A meaning parameter is checked when the call supplies it; a
            # concrete payload is validated while compiling the composition.
            if not isinstance(roles[condition],Var):
                validate_delta(world.seed,roles[condition],roles[bearer],allow_variables=True)
        domains = role_types(frame) if frame else contract.get('roles', {})
        effects = frame and any(frame.get(key) for key in
                                ('effects', 'may_change', 'state_complement', 'property_effect', 'state_delta'))
        instances = {value for _, value in occurrence_bearers(roles, frame)} if effects else set()
        modes.add(_mode(world, node))
        for role, value in node.roles:
            record = by_variable.get(value) if isinstance(value, Var) else None
            if record is None:
                continue
            domain = domains.get(role, 'any')
            record['domains'].add(domain)
            if domain in {'meaning', 'proposition'} and record['type'] != 'meaning':
                raise Gap('grounding_expression_parameter_type', {'role': role, 'expected': domain})
            if record['type'] == 'meaning' and domain not in {'meaning', 'proposition', 'any'}:
                raise Gap('grounding_expression_parameter_type', {'role': role, 'expected': domain})
            if record['type'] == 'reference':
                record['accepts_open'] &= role in contract.get('concept_roles', ())
                record['requires_instance'] |= value in instances
    if not constraints(world, template):
        raise Gap('grounding_expression_incompatible_roles')
    for record in records.values():
        record['domains'] = sorted(record['domains'])
    basis = {'template': encode(template), 'parameters': records}
    return {'kind': 'meaning', 'id': '@meaning:' + digest(basis)[:24], **basis,
            'mode': _mode(world, template), 'modes': sorted(modes),
            'stative': _stative(world, template),
            'dependencies': sorted(set(dependencies))}


def describe_contract(world, specification):
    """Revalidate the current native basis; metadata cannot supply semantics."""
    if not isinstance(specification, dict) or specification.get('kind') != 'meaning':
        raise Gap('invalid_grounding_expression')
    try:
        variables = {role: decode(row['variable'])
                     for role, row in specification['parameters'].items()}
        actual = compile_contract(world, decode(specification['template']), variables,
                                  specification.get('dependencies', ()))
    except (KeyError, TypeError, ValueError) as exc:
        raise Gap('invalid_grounding_expression') from exc
    if any(actual.get(key) != specification.get(key) for key in
           ('id', 'parameters', 'mode', 'modes', 'stative')):
        raise Gap('grounding_expression_basis_changed')
    return actual


def instantiate_contract(world, specification, bindings):
    """Hygienically lower a typed call, including still-open native variables.

    Proof unification remains grounded-only.  This separate construction step
    supports templates used inside another template or a quantified sentence.
    """
    from .reasoning import free_vars
    from .grounding import constraints
    spec = describe_contract(world, specification)
    if not isinstance(bindings, dict) or set(bindings) != set(spec['parameters']):
        raise Gap('grounding_expression_role_shape')
    replacements = {}
    for role, record in spec['parameters'].items():
        value = bindings[role]
        kind = record['type']
        if kind == 'reference':
            valid = isinstance(value, Ref) or isinstance(value, Var) and _parameter_type(value) == 'reference'
        elif kind == 'meaning':
            valid = isinstance(value, (Atom, Form)) or isinstance(value, Var) and _parameter_type(value) == 'meaning'
        else:
            valid = isinstance(value, (Number, str, bool)) or isinstance(value, Var) and _parameter_type(value) == 'value'
        if not valid:
            raise Gap('grounding_expression_operand_type', {'role': role, 'expected': kind})
        if isinstance(value, Ref):
            if value.sort in {'topic', 'operation'} and not record['accepts_open']:
                raise Gap('grounding_expression_concept_role', {'role': role})
            for domain in record['domains']:
                if domain not in {'any', 'reference'} and world.compatibility(value, domain) is False:
                    raise Gap('grounding_expression_operand_domain', {'role': role, 'expected': domain})
        _bounded_terms(value)
        replacements[decode(record['variable'])] = value
    template = decode(spec['template'])
    occupied = {term for term in _bounded_terms(template) if isinstance(term, Var)}
    occupied.update(term for value in replacements.values()
                    for term in _bounded_terms(value) if isinstance(term, Var))
    serial = 0
    remaining = MAX_NODES
    costs = {key: len(_bounded_terms(value)) for key, value in replacements.items()}
    def visit(value, renames):
        nonlocal serial, remaining
        remaining -= costs.get(value, 1) if isinstance(value, Var) and value not in renames else 1
        if remaining < 0:
            raise Gap('grounding_expression_budget')
        if isinstance(value, Var):
            return renames.get(value, replacements.get(value, value))
        if isinstance(value, Atom):
            return Atom(value.predicate, tuple((role, visit(child, renames))
                                               for role, child in value.roles))
        if isinstance(value, Form):
            inner = renames
            binder = value.var
            if binder is not None:
                while True:
                    serial += 1
                    fresh = Var('@grounding_bound:' + str(serial), binder.sort)
                    if fresh not in occupied:
                        break
                occupied.add(fresh)
                inner = {**renames, binder: fresh}
                binder = fresh
            return Form(value.op, tuple(visit(child, inner) for child in value.args), binder,
                        visit(value.domain, inner) if value.domain is not None else None)
        return value
    result = visit(template, {})
    _bounded_terms(result)
    expected = frozenset().union(*(free_vars(value) for value in replacements.values()))
    if free_vars(result) != expected or not constraints(world, result):
        raise Gap('grounding_expression_incompatible_instantiation')
    return result
