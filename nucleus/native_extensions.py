"""Implemented extension boundaries over the existing model and journal.

These contracts do not install arbitrary Python callbacks.  The observer reads
modeled instance state, the evaluator answers one native question, and the
effect applies exact typed deltas in an explicitly chronological episode.
Lexical compositions compile to these same meanings and retain their ordinary
lesson/source dependencies.
"""
from copy import deepcopy
import re

from .model import Atom, Form, Ref, Var, Number, atom, decode, encode


FRAME_CONTRACTS = {
    'can_answer': {
        'roles': {'subject': 'agent', 'content': 'meaning'},
        'effects': [], 'stative': True, 'epistemic_report': True,
        'forms': ['assess', 'assesses', 'assessed', 'assessing'],
        'pattern': ['content'],
    },
    'sense_state': {
        'roles': {'subject': 'agent', 'content': 'meaning'},
        'effects': [], 'stative': True, 'epistemic_report': True,
        'forms': ['sense', 'senses', 'sensed', 'sensing'],
        'pattern': ['content'],
    },
    'adjust_state': {
        'roles': {'subject': 'entity', 'condition': 'meaning'},
        'effects': [], 'forms': ['adjust', 'adjusts', 'adjusted', 'adjusting'],
        'pattern': ['condition'], 'state_delta': ['subject', 'condition'],
        # A read sentence describes a change. Only an explicit host execution
        # boundary may project this native mechanism's actual consequences.
        'host_execution_only': True,
    },
}


def install_seed(seed):
    """Install the current native basis before private lessons are applied."""
    for name, specification in FRAME_CONTRACTS.items():
        if name in seed['frames']:
            raise ValueError('native_extension_contract_collision:' + name)
        seed['frames'][name] = deepcopy(specification)
    seed['completed_forms'].extend(('assessed', 'sensed', 'adjusted'))
    return seed


def inspect_state(inspection, node, content):
    """Sense the actual modeled slot, without accepting an attributed report.

    Reads are bounded to one registered instance and one declared dimension.
    A native observation used by a rule receives a forked, frozen world from
    observation.py; the exact source trace and value are replayed independently.
    No physical device or unregistered instance is implied by this sensor.
    """
    from .world import Gap
    from .transitions import actual_instance, state_value
    from .reasoning import _compatible_sort
    from .grounding import digest
    world = inspection.world
    negative = False
    target = content
    if isinstance(target, Form) and target.op == 'question':
        target = target.args[0]
    if isinstance(target, Atom) and target.predicate == 'qualified':
        fields = dict(target.roles)
        if set(fields) == {'content', 'occurrence'} and fields['occurrence'] is False:
            target = fields['content']
    if isinstance(target, Form) and target.op == 'not':
        target = target.args[0]
        negative = True
    receipt = {'operation': 'sense_state', 'target': encode(content),
               'state': 'unresolved', 'sensor': 'modeled_instance_state',
               'physical_sensor': False, 'facts': [], 'readings': [],
               'absence_based': False, 'search_complete': False}
    def unresolved(reason):
        return inspection.answer(node, 'unknown', {**receipt, 'reason': reason})
    if not isinstance(target, Atom) or target.predicate != 'state':
        return unresolved('sensor_requires_state_selector')
    roles = dict(target.roles)
    if set(roles) != {'subject', 'dimension', 'value'}:
        return unresolved('sensor_state_role_shape')
    bearer, dimension, requested = roles['subject'], roles['dimension'], roles['value']
    if not actual_instance(world, bearer, inspection.at):
        return unresolved('sensor_requires_registered_instance')
    if not isinstance(dimension, str) or (dimension not in world.seed.get('dimensions', {})
            and dimension not in world.seed.get('property_units', {})
            and dimension not in {row[0] for row in world.seed.get('properties', {}).values()}
            and dimension not in {'location', 'owner'}):
        return unresolved('sensor_dimension_unimplemented')
    if not isinstance(requested, Var):
        try:
            requested = state_value(world.seed, dimension, requested)
        except (Gap, TypeError, ValueError):
            return unresolved('sensor_value_type')
    elif negative:
        return unresolved('sensor_negative_selector_unbounded')
    rows = world.values(bearer, dimension, inspection.at)
    if len(rows) > inspection.max_facts or not inspection.spend(len(rows) + 1):
        return unresolved('sensor_reading_budget')
    values = {value for value, _ in rows}
    dependencies = tuple(dict.fromkeys(trace for _, trace in rows))
    receipt.update(bearer=encode(bearer), dimension=dimension,
                   readings=[{'value': encode(value), 'trace': trace} for value, trace in rows],
                   search_complete=bool(inspection.snap_complete and not inspection.exhausted))
    if not values:
        # No reading is unavailable sensing, never a measured zero or False.
        return unresolved('sensor_reading_unavailable')
    bindings = []
    if len(values) > 1:
        status = 'conflict'
    elif isinstance(requested, Var):
        value = next(iter(values))
        if not _compatible_sort(requested.sort, value):
            return unresolved('sensor_selector_type')
        status = 'supported'
        bindings = [{requested.name: encode(value)}]
    else:
        status = 'supported' if (requested in values) != negative else 'denied'
    receipt['state'] = 'conflicted' if status == 'conflict' else 'sensed'
    identifier = 'native_sensor:' + digest([bearer, dimension, inspection.at, rows])[:24]
    evidence = {'projection': {identifier: {'rule': 'native_model_state_sensor',
                                           'dependencies': list(dependencies)}},
                'trace': world.explain_trace(dependencies),
                'premise_derivation_valid': False,
                'dependency_check_complete': True, 'dependency_conflicts': []}
    result = inspection.answer(node, status, receipt, bindings=bindings, rows=[evidence])
    if bindings:
        result['binding_results'] = [{'binding': row, 'status': 'supported',
                                     'query': encode(node), 'opposite_check_complete': True,
                                     'positive_roots': [identifier], 'negative_roots': [],
                                     'projection': evidence['projection'], 'trace': evidence['trace']}
                                    for row in bindings]
    return result


def _lower(world, node, dependencies, stack=(), budget=None, depth=0):
    """Expand a named composition without forgetting its exact prerequisites."""
    from .grounding_contracts import expression_contract, instantiate_contract
    from .world import Gap
    if budget is None:budget=[512]
    budget[0]-=1
    if budget[0]<0 or depth>24 or len(stack) > 24:
        raise Gap('grounding_expression_budget')
    if isinstance(node, Atom):
        expression = expression_contract(world.seed, node.predicate)
        if expression is not None:
            if expression['id'] in stack:
                raise Gap('definition_cycle')
            dependencies.update(expression.get('dependencies', ()))
            if node.predicate in world.learned_forms:
                dependencies.add(world.learned_forms[node.predicate])
            body = instantiate_contract(world, expression, dict(node.roles))
            return _lower(world, body, dependencies, (*stack, expression['id']),budget,depth+1)
        if node.predicate in world.learned_frames:
            dependencies.add(world.learned_frames[node.predicate])
        return atom(node.predicate, **{role: _lower(world, value, dependencies, stack,budget,depth+1)
                                     for role, value in node.roles})
    if isinstance(node, Form):
        return Form(node.op, tuple(_lower(world, value, dependencies, stack,budget,depth+1)
                                  for value in node.args), node.var,
                    _lower(world, node.domain, dependencies, stack,budget,depth+1)
                    if node.domain is not None else None)
    return node


def composition_entries(seed, lessons, declaration):
    """Replay a reviewed typed composition through the ordinary lesson closure."""
    from .acquisition import regular_forms
    from .grounding_contracts import compile_contract, _bounded_terms
    from .world import Gap, World
    source = declaration['native_composition']
    if (not isinstance(source, dict) or set(source) != {'template', 'parameters', 'dependencies'}
            or not isinstance(source['parameters'], dict)):
        raise Gap('invalid_native_composition')
    active = {row['id'] for row in lessons.values()}
    dependencies = set(source['dependencies'])
    if not dependencies <= active:
        return None
    world = World(seed=seed)
    world.learned_forms = {key: row['id'] for key, row in lessons.items()}
    world.learned_frames = {row['frame']: row['id'] for row in lessons.values() if 'schema' in row}
    template = _lower(world, decode(source['template']), dependencies)
    if any(isinstance(term, Ref) and term.sort in {'entity', 'agent', 'event', 'situation'}
           for term in _bounded_terms(template)):
        raise Gap('grounding_definition_situated_content')
    parameters = {role: decode(variable) for role, variable in source['parameters'].items()}
    specification = compile_contract(world, template, parameters, tuple(dependencies))
    surface = declaration['surface']
    existing = {form: name for name, frame in seed['frames'].items() for form in frame['forms']}
    # The carrier owns grammar only. Its full signature is the composition's
    # signature, even when the first native child has a different valency.
    schema = {'roles': {role: 'meaning' if value['type'] == 'meaning' else
                       'any' if value['type'] == 'value' else 'entity'
                       for role, value in specification['parameters'].items()},
              'effects': [], 'forms': [],
              'pattern': [role for role in specification['parameters'] if role != 'subject'],
              'concept_roles': [role for role, value in specification['parameters'].items()
                                if value['accepts_open']],
              'stative': specification['stative'], 'derived_expression': True}
    entries = []
    for form, completed in regular_forms(surface):
        if form in existing:
            raise Gap('conflicting_lesson')
        entries.append({'surface': form, 'frame': specification['id'], 'schema': schema,
                        'expression': specification, 'completed': completed,
                        'base': form == surface, 'id': declaration['id'],
                        'schema_dependencies': sorted(dependencies),
                        'evidence': declaration['text']})
    return entries


def learn_composition(engine, surface, template, *, parameters, dependencies=(), max_units=None):
    """Teach a typed finite composition using the existing definition journal."""
    from .world import Gap
    from .grounding import digest
    if (not isinstance(surface, str) or not re.fullmatch(r'[^\W\d_]+', surface, re.UNICODE)
            or len(surface) > 64):
        raise Gap('composition_surface_required')
    surface = surface.casefold()
    if not isinstance(template, (Atom, Form)) or not isinstance(parameters, dict):
        raise Gap('invalid_native_composition')
    if (not isinstance(dependencies, (list, tuple, set, frozenset)) or len(dependencies) > 128
            or any(not isinstance(value, str) or not value for value in dependencies)):
        raise Gap('grounding_expression_dependencies')
    source = {'template': encode(template),
              'parameters': {role: encode(variable) for role, variable in parameters.items()},
              'dependencies': sorted(set(dependencies))}
    if surface in engine.definitions:
        prior = engine.definitions[surface]
        if prior.get('native_composition') == source:
            return engine.resume(max_units)
        raise Gap('conflicting_lesson')
    if len(engine.definitions) >= 64:
        raise Gap('definition_budget')
    declaration = {'surface': surface, 'known': '@typed:' + digest(source)[:24],
                   'infinitive': True, 'id': f'lesson:{engine.seq + 1}:{surface}',
                   'text': 'Reviewed typed composition: ' + surface,
                   'native_composition': source}
    # Validate the entire contract and every inflection before appending once.
    entries = composition_entries(engine.seed, engine.lessons, declaration)
    if entries is None:
        raise Gap('composition_prerequisite_unavailable')
    # Retain inferred dependencies as well as explicitly supplied prerequisites;
    # later expansion must not silently become independent of its teaching.
    source['dependencies'] = list(entries[0]['expression']['dependencies'])
    engine._append('definition', declaration)
    engine.w = engine._blank()
    result = engine.resume(max_units)
    return {**result, 'composition': deepcopy(entries[0]['expression']),
            'lesson': declaration['id']}


def _execution_leaves(node, depth=0):
    from .world import Gap
    if depth > 16:
        raise Gap('native_execution_budget')
    if isinstance(node, Form) and node.op == 'and':
        result = [leaf for child in node.args for leaf in _execution_leaves(child, depth + 1)]
        if len(result) > 32:
            raise Gap('native_execution_budget')
        return result
    if not isinstance(node, Atom):
        raise Gap('native_execution_requires_positive_effect')
    return [node]


def execution_plan(world, node):
    """Preflight finite simultaneous effects against one current pre-state."""
    from .world import Gap
    from .grounding import constraints
    from .reasoning import free_vars
    from .transitions import (effects, instance_frame, guard_checks, validated_writes,
                              actual_instance)
    if not world.chronological:
        raise Gap('native_execution_requires_chronological_episode')
    if free_vars(node) or not constraints(world, node):
        raise Gap('native_execution_requires_grounded_roles')
    read = lambda ref, dimension: world.values(ref, dimension)
    writes = []
    guards = []
    for leaf in _execution_leaves(node):
        frame = world.check_frame(leaf)
        if (not frame or frame.get('stative') or
                not (frame.get('effects') or frame.get('assign_result') or frame.get('state_delta'))):
            raise Gap('native_execution_requires_implemented_effect')
        roles = dict(leaf.roles)
        if not instance_frame(world, roles, frame):
            raise Gap('native_execution_requires_grounded_roles')
        checks = guard_checks(frame, roles, read)
        if any(row['status'] != 'satisfied' for row in checks):
            raise Gap('native_execution_guard_unresolved', {'guards': checks})
        guards.extend(checks)
        rows = effects(world.seed, frame, roles, read)
        if not rows:
            raise Gap('native_execution_effect_unresolved')
        writes.extend(rows)
    # A conjunction is simultaneous, so two writes to the same address are
    # ambiguous, even if textual order might suggest a sequence to a reader.
    validated_writes(world.seed, [(ref, slot, value, '') for ref, slot, value, _ in writes],
                     lambda ref: actual_instance(world, ref), read)
    inputs=list(dict.fromkeys([*(dependency for _,_,_,dependencies in writes for dependency in dependencies),
                               *(trace for check in guards for trace in check['evidence'])]))
    return {'writes': [{'subject': encode(ref), 'dimension': slot, 'value': encode(value),
                        'dependencies': list(dependencies)}
                       for ref, slot, value, dependencies in writes], 'guards': guards,
            'input_dependencies': inputs}


def replay_execution(world, record):
    """Revalidate a retained host invocation after every evidence revision."""
    from .world import Gap
    from .grounding_contracts import expression_contract
    node = decode(record['meaning'])
    specification = record.get('execution')
    if not isinstance(specification, dict) or specification.get('boundary') != 'native_model_transition':
        raise Gap('invalid_native_execution')
    dependencies = set(specification.get('dependencies', ()))
    if not dependencies <= set(world.learned_forms.values()):
        raise Gap('native_execution_prerequisite_withdrawn')
    if specification.get('surface'):
        contract = expression_contract(world.seed, specification['surface'])
        if contract is None or contract['id'] != specification.get('contract'):
            raise Gap('native_execution_contract_changed')
    plan=execution_plan(world, node)
    prior = getattr(world, 'native_execution', False)
    world.native_execution = True
    world.interpretation_refs.extend(dependencies)
    world.interpretation_refs.append('native_execution:'+record['id'])
    world.interpretation_refs.extend('native_execution_input:'+trace for trace in plan['input_dependencies'])
    try:
        world.admit(node, record['text'], occurrence=True)
    finally:
        world.native_execution = prior


def execute_native(engine, meaning, *, bindings=None, text='Explicit native model transition'):
    """Execute an explicitly requested finite modeled effect, never source prose."""
    from .world import Gap
    from .grounding_contracts import expression_contract, instantiate_contract
    if not isinstance(text, str) or not text or len(text) > 4096:
        raise Gap('invalid_native_input')
    specification = {'boundary': 'native_model_transition', 'dependencies': []}
    if isinstance(meaning, str):
        contract = expression_contract(engine.seed, meaning)
        if contract is None:
            raise Gap('native_expression_contract_unavailable')
        dependencies = set(contract.get('dependencies', ()))
        if meaning in engine.lessons:
            dependencies.add(engine.lessons[meaning]['id'])
        specification.update(surface=meaning, contract=contract['id'],
                             dependencies=sorted(dependencies))
        node = instantiate_contract(engine.w, contract, bindings)
    else:
        if bindings is not None or not isinstance(meaning, (Atom, Form)):
            raise Gap('invalid_native_execution')
        dependencies=set()
        node = _lower(engine.w,meaning,dependencies)
        specification['dependencies']=sorted(dependencies)
    if engine.cursor < len(engine.records):
        raise Gap('replay_pending')
    plan = execution_plan(engine.w, node)
    record = engine._native_record('native_execution', text, meaning=encode(node),
                                   execution=specification, occurrence=True)
    return {**engine.resume(0), 'execution': {
        'boundary': 'native_model_transition', 'committed': True,
        'record': record, 'meaning': encode(node), 'external_action': False,
        'writes': plan['writes'], 'guards': plan['guards'],
        'input_dependencies':plan['input_dependencies'],
        'dependencies': specification['dependencies']}}
