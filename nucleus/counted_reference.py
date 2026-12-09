"""Finite source-owned access to an explicitly counted singleton description.

The query keeps the whole measured group. Its noun is a revisable reference
interpretation, not a rule equating a counted participant with its category.
"""
from .model import Atom, Form, Number, Ref, encode
from .world import Gap


def _participants(seed, node, path=()):
    if isinstance(node, Form):
        if node.op == 'past' and len(node.args) == 1:
            yield from _participants(seed, node.args[0], (*path, 0))
        return
    if not isinstance(node, Atom):
        return
    fields = dict(node.roles)
    if (node.predicate == 'qualified' and fields.get('occurrence') is False
            or node.predicate == 'modal_unspecified' and not fields.get('negated')):
        yield from _participants(seed, fields.get('content'), (*path, 'content'))
        return
    if (node.predicate == 'unresolved_fragment'
            and fields.get('reason') == 'spatial_attachment_ambiguous'):
        # A nominal occurrence shared by both attachment readings is still
        # owned once. A candidate from only one branch is not selected here.
        left = list(_participants(seed, fields.get('content'), (*path, 'content')))
        right = {(role, group) for role, group, _ in
                 _participants(seed, fields.get('alternative'), (*path, 'alternative'))}
        for role, group, address in left:
            if (role, group) in right:
                yield role, group, address
        return
    from .transitions import role_types
    spec = seed['frames'].get(node.predicate) or seed.get('relations', {}).get(node.predicate)
    if not spec:
        return
    types = role_types(spec)
    for role, group in node.roles:
        expected = types.get(role)
        if (expected in {None, 'meaning', 'reference'} or expected.startswith('sort:')
                or not isinstance(group, Atom) or group.predicate != 'measured_group'):
            continue
        measured = dict(group.roles)
        number = measured.get('count')
        if (isinstance(number, Number) and number.value == 1 and not number.unit
                and isinstance(measured.get('group'), Ref)
                and measured['group'].sort == 'kind'):
            yield role, group, (*path, role)


def singleton_operand(g, words, *, expected='entity', query=False, as_kind=False,subject=False):
    if (not query or as_kind and not subject or not getattr(g.w, 'active_reading', False)
            or len(words) < 2 or str(words[0]).casefold() not in {'a', 'an'}):
        return None
    from .language import FUNCTION_WORDS, BE, HAVE, AUX, PRONOUN
    low = [str(word).casefold() for word in words[1:]]
    reserved = FUNCTION_WORDS | BE | HAVE | AUX | PRONOUN | set(g.w.seed['modal_forms'])
    if (len(low) > 8 or set(low) & reserved
            or any(not all(part.isalpha() for part in word.split('-')) for word in low)):
        return None
    from .situations import active_constituents, active_occurrence_dependencies
    from .lexical_reconciliation import rank_labels, record_selection, MIN_MARGIN
    label = ' '.join(low)
    horizon = getattr(g.w, 'active_reference_horizon', g.w.step + 1)
    candidates = []
    seen = set()
    for source, record in getattr(g.w, 'active_roots', {}).items():
        trace = g.w.traces.get(record.get('trace'))
        if trace is None or trace.step >= horizon:
            continue
        for address, part, dependencies, _, scope in active_constituents(g.w, source, record):
            if scope is not None:
                continue
            for role, group, path in _participants(g.w.seed, part, address):
                key = (source, path, group)
                if key in seen or g.w.compatibility(group, expected) is False:
                    continue
                seen.add(key)
                noun = dict(group.roles)['group']
                matches = rank_labels(label, [noun.name], plurals=g.w.seed.get('plurals'))
                checked = active_occurrence_dependencies(g.w, source, record, path, dependencies, g.w.step)
                if not matches or checked is None:
                    continue
                candidates.append({'value': group, 'source': source, 'address': path,
                    'dependencies': checked[0], 'trace': record['trace'], 'match': matches[0]})
    if not candidates:
        return None
    best = max(row['match']['score'] for row in candidates)
    candidates = [row for row in candidates if best - row['match']['score'] <= MIN_MARGIN]
    if len(candidates) != 1:
        raise Gap('singleton_reference_ambiguous', {'resolution_status': 'ambiguous',
            'candidates': [encode(row['value']) for row in candidates],
            'owners': [{'source': row['source'], 'address': row['address']}
                       for row in candidates]})
    selected = candidates[0]
    for trace in selected['dependencies']:
        g.w.interpretation_refs.append('meaning_reference:' + trace)
    record_selection(g.w, {**selected['match'], 'category': 'singleton_reference',
        'source': ' '.join(str(word).casefold() for word in words),
        'basis': 'owned_singleton_reference', 'approximate': True,
        'value': encode(selected['value']), 'owner_source': selected['source'],
        'address': selected['address'], 'dependencies': selected['dependencies']})
    return selected['value']
