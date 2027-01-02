"""Disposable indexes of active support. No observation or update API."""
from hashlib import sha256
from .algebra import Edge


def owner_of(block):
    return sha256(repr(block).encode()).hexdigest()


def project(snapshot):
    index = {}
    for edge, derivations in snapshot.supports.items():
        if not isinstance(edge, Edge) or edge.frame.context != 'contrast':
            continue
        block, likelihood, _, measurement = edge.value
        if edge.owner != owner_of(block) or edge.path != (block[1],):
            raise ValueError("misaddressed contrast")
        for row in derivations:
            for parent in row:
                for root in snapshot.roots(parent):
                    e = snapshot.evidence[root]
                    if e.channel != 'exposure':
                        raise ValueError("non-observational teaching source")
                    if edge.address.document != root or snapshot.roots(measurement) != {root}:
                        raise ValueError("unrelated observation")
                    observations = index.setdefault(block, {})
                    item = e.family, likelihood, edge
                    if observations.setdefault(measurement,item) != item:
                        raise ValueError("multiple credits for one observation")
    return index


def _constructions(snapshot, context):
    result = {}
    for edge in snapshot.supports:
        if isinstance(edge, Edge) and edge.frame.context == context:
            pattern, *head = edge.value
            relation, = edge.path
            if context == 'embedding':
                # Older journals unified with the enclosing role at read time.
                relation = relation, head[0] if head else None
            result.setdefault((pattern, relation), []).append(edge)
    return result


def descriptions(snapshot):
    """Index reversible alignments. The keys contain role slots, never local names."""
    return _constructions(snapshot, 'description')


def clauses(snapshot):
    return _constructions(snapshot, 'embedding')


def references(snapshot):
    """Variation licenses rebinding. Copies of a single pairing cannot show it."""
    groups = {}
    for edge in snapshot.supports:
        if isinstance(edge, Edge) and edge.frame.context == 'substitution':
            role, form, _, _ = edge.value
            groups.setdefault((role, form), []).append(edge)
    return {key: edges for key, edges in groups.items()
            if len({e.value[2] for e in edges}) > 1 and len({e.value[3] for e in edges}) > 1}


def role_bindings(snapshot,budget):
    """Reversible sufficient observations, indexed independently of any request."""
    from . import induction, roles
    edges = sorted((*induction.index(snapshot),*induction.index(snapshot,'fragment')),
                   key=lambda e:(e.address.document,e.address.start))
    return roles.observations(edges,budget)


def role_equations(snapshot,budget):
    from . import induction, roles
    return roles.equations(row for edge in induction.index(snapshot)
                           for row in induction.partitions(edge,budget))


def report_templates(snapshot,budget):
    from . import induction, roles
    return roles.templates(induction.index(snapshot),budget)
