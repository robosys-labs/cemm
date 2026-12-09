"""A native classification contract retains the time of its owning source.

The role pair is declared by the relation, independently of its English
surface. Historical consequences never enter the current category graph.
"""
from .model import Atom, Form, Ref, atom, encode


def classification_parts(world, node, address=()):
    """Positive contract consequences with exact original role addresses.

    Past and positive conjunction compose the same consequence. Other force,
    binders and alternatives remain opaque; the classification of a described
    concept is not a claim about arbitrary embedded participants.
    """
    if isinstance(node, Form):
        if node.op in {'and', 'contrast'} and node.var is None:
            for index, child in enumerate(node.args):
                yield from classification_parts(world, child, (*address, index))
        elif node.op == 'past' and node.var is None and len(node.args) == 1:
            for value, path, contract in classification_parts(world, node.args[0], (*address, 0)):
                yield Form('past', (value,)), path, contract
        return
    if not isinstance(node, Atom):
        return
    fields = dict(node.roles)
    if (node.predicate == 'qualified' and set(fields) == {'content', 'occurrence'}
            and fields['occurrence'] is False):
        yield from classification_parts(world, fields['content'], (*address, 'content'))
        return
    from .relational import contract
    from .grounding import constraints
    from .reasoning import free_vars
    spec = contract(world, node) or {}
    pair = spec.get('classification')
    if not isinstance(pair, (list, tuple)) or len(pair) != 2:
        return
    subject, category = fields.get(pair[0]), fields.get(pair[1])
    if (not isinstance(subject, Ref) or subject.sort not in {'kind', 'entity'}
            or not isinstance(category, Ref) or category.sort != 'kind'
            or free_vars(node) or not constraints(world, node)):
        return
    result = atom('isa', subject=subject, kind=category)
    if not constraints(world, result):
        return
    yield result, address, {'predicate': node.predicate, 'roles': list(pair),
                            'original': encode(node)}


def historical_assertion_rows(world, rows):
    """The same contract consequence for ordinary native past observations.

    Current explicit contracts already contribute to world.kind_edges.
    Historical rows keep their exact envelope and dependencies separately.
    """
    active_sources = set(getattr(world, 'active_roots', {})) if getattr(world, 'active_reading', False) else set()
    for row in rows:
        yield row
        # An active prose occurrence has a richer exact owner than the
        # admitted assertion leaf. Its dedicated path below supplies the
        # consequence, so the proof cannot bypass those reference guards.
        if any(getattr(world.traces.get(trace), 'input_id', None) in active_sources
               for trace in row[1]):
            continue
        for node, address, contract in classification_parts(world, row[0]):
            if isinstance(node, Form) and node.op == 'past':
                yield node, row[1], 'historical_classification_contract'


def owned_rows(world, at=None):
    from .situations import (active_constituents, active_occurrence_dependencies,
                             scoped_owned_projection)
    at = world.step if at is None else at
    if not getattr(world, 'active_reading', False):
        return
    for source, record in getattr(world, 'active_roots', {}).items():
        emitted = set()
        for address, part, dependencies, preferred, scope in active_constituents(world, source, record, at=at):
            for node, path, contract in classification_parts(world, part, address):
                key = (path, node)
                if key in emitted:
                    continue
                checked = active_occurrence_dependencies(world, source, record, path, dependencies, at)
                if checked is None:
                    continue
                proof, guarded = checked
                owner = {'source': source, 'address': list(path), 'trace': record['trace'],
                         'reference_preferred': preferred or guarded,
                         'classification_contract': contract}
                if scope is not None:
                    node = atom('described_part', content=node, context=scope[1])
                # Restore historical ownership here, before any consumer can
                # treat the consequence as an edge in the current taxonomy.
                node = scoped_owned_projection(world, node, owner)
                emitted.add(key)
                yield node, proof, 'active_owned_classification_contract', owner
