"""Relate observed magnitudes through CEMM's typed computation terms."""
from collections import defaultdict, deque

from .collections import balance_slot, count_versions
from .model import Atom, Number, Ref, Var, atom, encode
from .reasoning import negate
from .quantities import canonical, calculate


def measured(owner, property_or_item, *, counted=False):
    if counted:
        return atom('cardinality_of', subject=owner, item=property_or_item)
    return atom('property_of', subject=owner, property=property_or_item)


def constraint(left, operation, right):
    return atom('measure_constraint', test=atom('compute:' + operation, left=left, right=right))


def owned_order(left, right, operation):
    """Express a qualitative comparison of two owners' amounts of the same kind."""
    if operation not in {'gt','lt'} or not all(isinstance(v,Atom) and v.predicate == 'cardinality_of'
                                             and set(dict(v.roles)) == {'subject','item'} for v in (left,right)):
        return None
    a, b = dict(left.roles), dict(right.roles)
    if a['item'] != b['item']:
        return None
    def amount(roles):
        return atom('property_of', property=Ref('amount','kind'),
                    subject=atom('possessed', owner=roles['subject'], subject=roles['item']))
    return atom('ordered_comparison', left=amount(a), right=amount(b),
                order=Ref('greater' if operation == 'gt' else 'less','order'))


def discrete_order_constraint(world, relation):
    """Project a strict order onto known count dimensions, retaining both owners."""
    from .relational import owned_count_operands
    owned = owned_count_operands(world.seed, relation)
    if not owned:
        return None
    left, right = [measured(owner, kind, counted=True) for owner,kind in owned]
    order = dict(relation.roles)['order'].name
    return constraint(left, 'gt' if order == 'greater' else 'lt', right)


def address(world, term):
    if not isinstance(term, Atom):
        return None
    roles = dict(term.roles)
    owner = roles.get('subject')
    if owner not in world.entities or world.entities[owner].provisional:
        return None
    if term.predicate == 'cardinality_of' and set(roles) == {'subject', 'item'}:
        item = roles['item']
        if isinstance(item, Ref) and item.sort == 'kind':
            return owner, balance_slot(item), ''
    if term.predicate == 'property_of' and set(roles) == {'subject', 'property'}:
        prop = roles['property']
        if isinstance(prop, Ref) and prop.sort == 'kind':
            unit = world.seed['dimensions'].get(prop.name, {}).get('unit')
            if unit is not None:
                return owner, prop.name, unit
    return None


def operands(world, claim):
    """Recognize a measured comparison, optionally with an exact offset."""
    test = dict(claim.roles).get('test')
    if len(claim.roles) != 1 or not isinstance(test, Atom) or test.predicate not in ('compute:eq','compute:lt','compute:gt'):
        return None
    sides = dict(test.roles)
    if set(sides) != {'left','right'}:
        return None
    left, right = sides['left'], sides['right']
    key = address(world, left)
    if key is None:
        return None
    delta = Number(0, key[2])
    if isinstance(right, Atom) and right.predicate in ('compute:add','compute:sub'):
        if test.predicate != 'compute:eq' or set(dict(right.roles)) != {'left','right'}:
            return None
        rhs = dict(right.roles)
        if not isinstance(rhs['left'], Atom) or not isinstance(rhs['right'], Number):
            return None
        magnitude = canonical(rhs['right'])
        if magnitude.unit != key[2] or magnitude.value < 0:
            return None
        delta = calculate(right.predicate[8:], delta, magnitude)
        right = rhs['left']
    ref = address(world, right)
    if isinstance(right, Number):
        right = canonical(right)
        if right.unit != key[2]:
            return None
    elif ref is None or ref[2] != key[2] or ref == key:
        return None
    if left.predicate == 'cardinality_of' and (delta.value.denominator != 1 or
            isinstance(right, Number) and (right.value.denominator != 1 or right.value < 0)):
        return None
    return left, test.predicate[8:], right, delta


def count_order_equivalent(world, test):
    pair = operands(world, test)
    if pair is None:
        return None
    left, operation, right, _ = pair
    comparison = owned_order(left, right, operation)
    if comparison is None or discrete_order_constraint(world, comparison) != test:
        return None
    return comparison


def current_constraint(world, claim, step, at, *, phase=0):
    """An assertion about relative state describes the balances at its source."""
    parsed = operands(world, claim)
    if parsed is None:
        return False
    if not world.chronological:
        return True
    for term in (parsed[0], parsed[2]):
        key = address(world, term)
        if key is None:
            continue
        ref, slot, _ = key
        if slot.startswith('count/'):
            versions = count_versions(world, ref, slot, (at, float('inf')))
            if any(point > (step, phase) for point in versions):
                return False
            continue
        if any(step < t <= at for k in ((ref,slot),(ref,'*')) for t,_ in world.invalidations.get(k, ())):
            return False
        values = {v for v,_ in world.values(ref, slot, step)}
        values.update(v for t,v,_ in world.history.get((ref,slot), ()) if step < t <= at)
        if len(values) > 1:
            return False
    return True


def query_measure(world, query):
    if not isinstance(query, Atom):
        return None
    roles = dict(query.roles)
    if query.predicate == 'count' and set(roles) == {'subject','object','count'}:
        return measured(roles['subject'], roles['object'], counted=True), 'count'
    if query.predicate == 'state' and set(roles) == {'subject','dimension','value'} and isinstance(roles['dimension'], str):
        return measured(roles['subject'], Ref(roles['dimension'],'kind')), 'value'
    return None


def observations(world, term, at):
    owner, slot, _ = address(world, term)
    if world.chronological or term.predicate != 'cardinality_of':
        return world.values(owner, slot, at)
    # Unordered prose retains all assertions, including competing counts.
    from .collections import observation
    rows = []
    for step, claim, source in world.assertions:
        count = observation(claim) if step <= at else None
        if count and count[:2] == (owner, slot):
            rows.append((count[2], source))
    return rows


def increasing_path(graph, start, end):
    """Find a source path that includes at least one strict increase."""
    initial = (start, False)
    queue, previous = deque([initial]), {initial: None}
    while queue:
        state = queue.popleft()
        key, increased = state
        if key == end and increased:
            sources = []
            while previous[state] is not None:
                state, source = previous[state]
                sources.append(source)
            return sources
        for other, strict, source in graph.get(key, ()):
            next_state = (other, increased or strict)
            if next_state not in previous:
                previous[next_state] = (state, source)
                queue.append(next_state)
    return []


def resolution(world, query, at, *, relative_to=None, order=None, before_phase=None):
    """Solve current connected offsets, keeping comparisons without a scale open."""
    target = query_measure(world, query)
    if target is None or address(world, target[0]) is None:
        return None, None
    # A comparison connects the quantities at the time of the statement.
    # A later change starts a new version only on the affected address. The
    # first observation in a version can supply its previously unknown value.
    from bisect import bisect_right
    horizon = (at, float('inf') if before_phase is None else before_phase)
    snapshots = {}

    def snapshot(term):
        if not world.chronological:
            return [], {(0,0): observations(world, term, at)}
        owner, slot, _ = address(world, term)
        if slot.startswith('count/'):
            versions = count_versions(world, owner, slot, horizon, before=before_phase is not None)
            return list(versions), versions
        writes = defaultdict(list)
        boundaries = set()
        for key in ((owner, slot), (owner, '*')):
            for step, trace in world.invalidations.get(key, ()):
                point = step, world.traces[trace].phase
                if point < horizon:
                    boundaries.add(point)
        for step, value, trace in world.history.get((owner,slot), ()):
            point = step, world.traces[trace].phase
            if point < horizon:
                writes[point].append((value, trace))
        measured_values, previous = {}, set()
        start = (0,0)
        for point in sorted(boundaries | writes.keys()):
            rows = writes.get(point, [])
            values = {v for v,_ in rows}
            if point in boundaries or previous and values and previous != values:
                start = point
                boundaries.add(point)
                previous = set()
            if rows:
                previous = values
                measured_values[start] = rows
        return sorted(boundaries), measured_values

    def version(term, position):
        if term not in snapshots:
            snapshots[term] = snapshot(term)
        boundaries, _ = snapshots[term]
        index = bisect_right(boundaries, position)
        return term, boundaries[index-1] if index else (0,0)

    goal, result_role = target
    edges, restrictions, increasing = defaultdict(list), defaultdict(list), defaultdict(list)
    assertions = [row for row in world.assertions if (row[0], world.traces[row[-1]].phase) < horizon]
    denied = {n.args[0] for _,n,_ in assertions if getattr(n,'op',None) == 'not'}
    denied.update(c for n in tuple(denied) for c in (discrete_order_constraint(world,n),) if c is not None)
    for step, claim, trace in assertions:
        if not isinstance(claim, Atom) or claim in denied:
            continue
        measure = claim if claim.predicate == 'measure_constraint' else discrete_order_constraint(world, claim)
        if measure is None or measure in denied:
            continue
        parsed = operands(world, measure)
        if parsed is None:
            continue
        left, op, right, delta = parsed
        point = step, world.traces[trace].phase
        left = version(left, point)
        if isinstance(right, Atom):
            right = version(right, point)
        if op == 'lt' or op == 'eq' and delta.value <= 0:
            increasing[left].append((right, op == 'lt' or delta.value < 0, trace))
        if op == 'gt' or op == 'eq' and delta.value >= 0:
            increasing[right].append((left, op == 'gt' or delta.value > 0, trace))
        if op == 'eq' and not isinstance(right, Number):
            edges[left].append((right, -delta.value, trace))
            edges[right].append((left, delta.value, trace))
        else:
            restrictions[left].append((left, op, right, trace))
            if not isinstance(right, Number):
                restrictions[right].append((left, op, right, trace))
    if not edges and not restrictions and goal.predicate != 'cardinality_of':
        return None, None
    goal_key = version(goal, horizon)
    if goal_key not in edges and goal_key not in restrictions:
        if goal.predicate == 'cardinality_of':
            direct = snapshots[goal][1].get(goal_key[1], ())
            if len({value for value, _ in direct}) > 1:
                return None, {'reason': 'conflicting_measurements', 'evidence': [tr for _, tr in direct]}
        return None, None
    def observed(key):
        term, start = key
        return snapshots[term][1].get(start, ())
    offsets = {goal_key: 0}
    queue, origins, bases = deque([goal_key]), [], set()
    incompatible = False
    while queue:
        key = queue.popleft()
        for value, trace in observed(key):
            if not isinstance(value, Number):
                continue
            bases.add(canonical(value).value - offsets[key])
            origins.append(trace)
        for other, delta, trace in edges[key]:
            origins.append(trace)
            expected = offsets[key] + delta
            if other not in offsets:
                offsets[other] = expected
                queue.append(other)
            elif offsets[other] != expected:
                incompatible = True
    def value_of(key, base):
        if isinstance(key, Number):
            return key.value
        if key in offsets:
            return base + offsets[key] if base is not None else None
        rows = observed(key)
        if rows and len({v for v,_ in rows}) == 1:
            origins.extend(tr for _,tr in rows)
            value = rows[0][0]
            return canonical(value).value if isinstance(value, Number) else None
        return None
    for key in offsets:
        for left, op, right, trace in restrictions[key]:
            origins.append(trace)
            if op == 'eq' and isinstance(right, Number):
                bases.add(right.value - offsets[left])
    base = next(iter(bases)) if len(bases) == 1 else None
    for key in offsets:
        if key[0].predicate == 'cardinality_of' and base is not None and base + offsets[key] < 0:
            incompatible = True
        for left, op, right, _ in restrictions[key]:
            a, b = value_of(left, base), value_of(right, base)
            if left in offsets and right in offsets:
                a, b = offsets[left], offsets[right]
            if a is not None and b is not None and not calculate(op, Number(a), Number(b)):
                incompatible = True
    cycle = increasing_path(increasing, goal_key, goal_key) if restrictions else []
    if cycle:
        incompatible = True
        origins.extend(cycle)
    deps = tuple(dict.fromkeys(origins))
    if incompatible or len(bases) > 1:
        return None, {'reason':'conflicting_measurements','evidence':list(deps)}
    if relative_to is not None:
        reference_key = version(relative_to, horizon)
        if reference_key not in offsets:
            if order in {'lt', 'gt'}:
                for relation, source, destination in [('lt',goal_key,reference_key), ('gt',reference_key,goal_key)]:
                    path = increasing_path(increasing, source, destination)
                    if path:
                        return (relation == order, tuple(path), 'measured_comparison'), None
            return None, None
        difference = Number(-offsets[reference_key], address(world, goal)[2])
        return (difference, deps, 'measured_comparison'), None
    if base is None:
        reference = next((key[0] for key in offsets if key != goal_key and
                          version(key[0], horizon) == key), goal)
        owner, slot, _ = address(world, reference)
        name = world.entities[owner].display or world.entities[owner].label
        question = (f"What is {name}'s count of {dict(reference.roles)['item'].name}?"
                    if reference.predicate == 'cardinality_of' else f"What is the {slot} of {name}?")
        if reference.predicate == 'cardinality_of' and dict(reference.roles)['item'].name.endswith('s'):
            question = f"How many {dict(reference.roles)['item'].name} does {name} have?"
        return None, {'reason':'measurement_missing','reference':encode(reference),'question':question,'evidence':list(deps)}
    result = Number(base, address(world, goal)[2])
    return (atom(query.predicate, **{**dict(query.roles), result_role:result}), deps, 'measured_comparison'), None


def effect_reader(world, read, step, phase):
    """Supply an inferred pre-state with every proof dependency to atomic effects."""
    from .collections import proposition
    def values(owner, slot):
        direct = read(owner, slot)
        counted = slot.startswith('count/')
        if step < 1 or not counted and (phase or 'unit' not in world.seed['dimensions'].get(slot, {})):
            return direct
        key = Var('value', 'number')
        query = proposition(owner, slot, key) or atom('state', subject=owner, dimension=slot, value=key)
        solved, pending = resolution(world, query, step, before_phase=phase)
        if solved:
            node, traces, _ = solved
            value = dict(node.roles)['count' if counted else 'value']
            return [(value, trace) for trace in traces]
        if pending and pending['reason'] == 'conflicting_measurements':
            if counted:
                if len({value for value, _ in direct}) > 1:
                    return direct
                from .world import Gap
                raise Gap('unresolved_effect_input:disputed_count:' + slot)
            return []
        return direct
    return values

def scalar_query(world, term):
    from .collections import proposition
    owner, slot, _ = address(world, term)
    magnitude = Var('amount', 'number')
    return proposition(owner, slot, magnitude) or atom('state', subject=owner, dimension=slot, value=magnitude)


def scalar(world, term, at):
    if isinstance(term, Number):
        return (term, ()), None
    query = scalar_query(world, term)
    derived, issue = resolution(world, query, at)
    if issue:
        return None, issue
    if derived:
        node, origins, _ = derived
        return (dict(node.roles)[query_measure(world, query)[1]], origins), None
    rows = observations(world, term, at)
    values = {v for v,_ in rows}
    if len(values) == 1 and isinstance(rows[0][0], Number):
        return (rows[0][0], tuple(tr for _,tr in rows)), None
    if len(values) > 1:
        return None, {'reason':'conflicting_measurements','evidence':[tr for _,tr in rows]}
    return None, None


def check_comparison(world, query, at):
    """Prove an ordering from the relative difference or from measured values."""
    parsed = operands(world, query)
    if parsed is None:
        return None, None
    left, operation, right, delta = parsed
    if isinstance(right, Atom):
        solved, issue = resolution(world, scalar_query(world, left), at, relative_to=right, order=operation)
        if issue:
            return None, issue
        if solved:
            difference, deps, rule = solved
            truth = difference if isinstance(difference, bool) else calculate(operation, difference, delta)
            return (query if truth else negate(query), deps, rule), None
    a, issue_a = scalar(world, left, at)
    b, issue_b = scalar(world, right, at)
    for issue in (issue_a, issue_b):
        if issue and issue['reason'] == 'conflicting_measurements':
            return None, issue
    if a is None or b is None:
        return None, None
    truth = calculate(operation, a[0], calculate('add', b[0], delta))
    deps = tuple(dict.fromkeys((*a[1], *b[1])))
    return (query if truth else negate(query), deps, 'measured_comparison'), None
