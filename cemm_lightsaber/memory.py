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
        block, likelihood, _, _ = edge.value
        if edge.owner != owner_of(block) or edge.path != (block[1],):
            raise ValueError("misaddressed contrast")
        for row in derivations:
            for parent in row:
                for root in snapshot.roots(parent):
                    e = snapshot.evidence[root]
                    if e.channel != 'exposure':
                        raise ValueError("non-observational teaching source")
                    index.setdefault(block, {})[root] = (e.family, likelihood, edge)
    return index


def descriptions(snapshot):
    """Index reversible alignments. The keys contain role slots, never local names."""
    result = {}
    for edge in snapshot.supports:
        if isinstance(edge, Edge) and edge.frame.context == 'description':
            pattern, = edge.value
            relation, = edge.path
            result.setdefault((pattern, relation), []).append(edge)
    return result
