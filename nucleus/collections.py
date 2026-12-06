"""Cardinality state and conservative transfers of discrete items."""
from urllib.parse import quote, unquote

from .model import Atom, Number, Ref, atom
from .quantities import calculate


def balance_slot(item):
    return 'count/' + quote(item.name, safe='')


def portion_slot(roles):
    return 'portion/' + quote(roles['group'].name, safe='') + '/' + quote(roles['item'].name, safe='')


def observation(node):
    if not isinstance(node, Atom) or node.predicate != 'count':
        return None
    roles = dict(node.roles)
    if set(roles) != {'subject', 'object', 'count'}:
        return None
    owner, item = roles['subject'], roles['object']
    if isinstance(owner, Ref) and owner.sort == 'entity' and isinstance(item, Ref) and item.sort == 'kind':
        return owner, balance_slot(item), roles['count']


def proposition(owner, slot, value):
    if slot.startswith('count/'):
        return atom('count', subject=owner, object=Ref(unquote(slot[6:]), 'kind'), count=value)
    if slot.startswith('portion/'):
        group, item = slot[8:].split('/', 1)
        return atom('equal_portion', source=owner, group=Ref(unquote(group), 'kind'),
                    item=Ref(unquote(item), 'kind'), count=value)


def cardinal(value):
    from .world import Gap
    if (not isinstance(value, Number) or value.unit or value.value < 0
            or value.value.denominator != 1):
        raise Gap('effect_constraint:whole_nonnegative_count')
    return value


def addresses(roles):
    slot = balance_slot(roles['item'])
    rows = [(roles[r], slot) for r in ('source', 'destination') if r in roles]
    if 'group' in roles:
        rows.append((roles['source'], portion_slot(roles)))
    return rows


def collection_effects(roles, read):
    """A missing opening balance stays unknown. Never assume a new owner has zero."""
    from .world import Gap
    slot = balance_slot(roles['item'])
    values = {}
    dependencies = []
    for role in ('source', 'destination'):
        if role in roles:
            rows = list(read(roles[role], slot))
            distinct = {v for v, _ in rows}
            if len(distinct) > 1:
                raise Gap('unresolved_effect_input:disputed_count:' + role)
            if distinct:
                values[role] = cardinal(distinct.pop())
                dependencies.extend(tr for _, tr in rows)
    amount = roles.get('quantity', values.get('source'))
    if amount is None:
        raise Gap('unresolved_effect_input:source:' + slot)
    amount = cardinal(amount)
    writes = []
    for role, operation in [('source', 'sub'), ('destination', 'add')]:
        if role in values:
            result = cardinal(calculate(operation, values[role], amount))
            writes.append((roles[role], slot, result))
    if 'group' in roles:
        members = cardinal(roles['members'])
        if not members.value:
            raise Gap('effect_constraint:empty_recipient_group')
        portion = calculate('div', amount, members)
        if portion.value.denominator != 1:
            raise Gap('effect_constraint:unequal_whole_item_shares')
        writes.append((roles['source'], portion_slot(roles), portion))
    return [(owner, dimension, value, tuple(dict.fromkeys(dependencies)))
            for owner, dimension, value in writes]


def calculation(world, query, at):
    """Derive a requested numerical relation from two visible stock observations."""
    if not isinstance(query, Atom) or query.predicate != 'collection_calculation':
        return None
    roles = dict(query.roles)
    if set(roles) != {'left','right','item','operation','count'}:
        return None
    item = roles['item']
    op = roles['operation']
    if not isinstance(item, Ref) or item.sort != 'kind' or op not in {Ref('add','operation'), Ref('sub','operation')}:
        return None
    if roles['left'] == roles['right']:
        return None
    from .measurements import measured, resolution, scalar, scalar_query
    if any(roles[role] not in world.entities or world.entities[roles[role]].provisional for role in ('left', 'right')):
        return None
    left, right = (measured(roles[role], item, counted=True) for role in ('left','right'))
    difference = None
    if op.name == 'sub':
        difference, issue = resolution(world, scalar_query(world,left), at, relative_to=right)
        if issue:
            return None
    if difference:
        result, evidence, _ = difference
    else:
        a, _ = scalar(world, left, at)
        b, _ = scalar(world, right, at)
        if not a or not b:
            return None
        result = calculate(op.name, a[0], b[0])
        evidence = (*a[1], *b[1])
    if result.value < 0:
        return None
    return atom(query.predicate, **{**roles, 'count':result}), tuple(dict.fromkeys(evidence)), 'collection_calculation'
