"""Reconstruct the witnesses of a single connected reading at one revision."""
from dataclasses import dataclass, replace
from math import log

from .algebra import Edge, Hole
from .solve import Factor, Solver


@dataclass(frozen=True, slots=True)
class Binding:
    value: object
    witnesses: tuple
    missing: tuple
    opposed: tuple
    weight: float


@dataclass(frozen=True, slots=True)
class NativeSolution:
    request: object
    bindings: tuple
    inference: object
    conflicts: tuple = ()
    reconstruction: tuple = ()
    inline: tuple = ()
    interpretation: object = None

    def best_binding(self):
        return self.bindings[0] if self.bindings else None


@dataclass(frozen=True, slots=True)
class Validation:
    revision: int
    request: object
    binding: Binding | None
    answer_path: tuple
    observation_channels: frozenset
    obligations_with_witnesses: tuple
    competing_bindings: tuple
    active_roots: frozenset
    opposing_roots: frozenset
    open_dependencies: tuple
    predicted_vs_observed: tuple
    component_bounds: tuple
    proposal_coverage: tuple
    replay_trace: tuple
    work: int
    reconstruction: tuple = ()


def _pin(s, req):
    if req.pin is not s.pin or req.revision != s.revision:
        raise ValueError("different snapshot")


def _roots(s, edges):
    return frozenset(r for e in edges for row in s.supports[e] for p in row for r in s.roots(p))


def solve_native(s, req):
    _pin(s, req)
    other = replace(req.frame, force=replace(req.frame.force, polarity=-req.frame.force.polarity))
    positive, negative = [], []
    for edge in s.supports:
        if (type(edge) is not Edge or edge.owner != req.owner or edge.direction != req.direction
                or isinstance(edge.value, Hole)):
            continue
        if edge.frame == req.frame:
            positive.append(edge)
        elif edge.frame == other:
            negative.append(edge)
    targets = [e for e in positive if e.path == req.path]
    values = tuple(dict.fromkeys(e.value for e in targets))
    conflicts = tuple(e for e in negative if e.path == req.path)
    options = []
    weights = {}
    for i, value in enumerate(values):
        hits, gaps, opposing = [], list(req.missing), []
        for path, expected in ((req.path, value),) + req.givens:
            witnesses = tuple(e for e in positive if e.path == path and e.value == expected)
            if witnesses and not (path == req.path and expected != value):
                hits.extend(witnesses)
            else:
                gaps.append(path)
            opposing.extend(e for e in negative if e.path == path and e.value == expected)
            opposing.extend(e for e in positive if e.path == path and e.value != expected)
        options.append((value, tuple(dict.fromkeys(hits)), tuple(dict.fromkeys(gaps)),
                        tuple(dict.fromkeys(opposing))))
        roots = _roots(s, hits)
        weights[i,] = log(max(1e-300, max(s.evidence[r].reliability for r in roots)))
    var = ('reading',)
    factors = [Factor(var, weights)] if values else []
    result = Solver().solve({var[0]: tuple(range(len(values)))}, factors, query=var)
    bindings = [Binding(*option, result.mass(var, (i,)) if result.complete_for(var) else 0.)
                for i, option in enumerate(options)]
    bindings.sort(key=lambda b: (len(b.missing), len(b.opposed), -b.weight, repr(b.value)))
    return NativeSolution(req, tuple(bindings), result, conflicts)


def validate(snapshot, request, solution, binding):
    """Replay even for an absent candidate. Never trust a supplied witness list."""
    _pin(snapshot, request)
    expected = snapshot.solve(request)
    if (type(solution) is not NativeSolution or expected != solution
            or (binding is None and expected.bindings)
            or (binding is not None and (type(binding) is not Binding or binding not in expected.bindings))):
        raise ValueError("unreproducible solution or binding")
    if binding is None:
        witnesses, opposed = (), solution.conflicts
        missing = (request.path,) + tuple(k for k, _ in request.givens) + request.missing
    else:
        witnesses, opposed, missing = binding.witnesses, binding.opposed, binding.missing
    # Only independently reconstructed passage edges may enter this view.
    # They are never committed to the persistent ledger or eligible as trials.
    local = frozenset(expected.inline)
    def provenance(e):
        if e in local:
            origin = frozenset((e.address.document,))
            return e, frozenset((origin,)), origin
        return e, snapshot.supports[e], _roots(snapshot, (e,))
    trace = tuple(map(provenance, witnesses))
    roots = frozenset(r for _,_,row in trace for r in row)
    against = frozenset(r for e in opposed for r in provenance(e)[2])
    ephemeral = {e.address.document for e in local}
    if ephemeral.intersection(snapshot.evidence):
        raise ValueError('passage and stored evidence identities overlap')
    components = {c.variables: c for c in solution.inference.by_variable.values()}.values()
    return Validation(snapshot.revision, request, binding, request.path,
                      frozenset('passage' if r in ephemeral else snapshot.evidence[r].channel for r in roots),
                      tuple((e.path, e.address) for e in witnesses),
                      tuple(b for b in solution.bindings if b != binding),
                      roots, against, missing, (),
                      tuple((c.variables, c.state, c.residual_upper) for c in components),
                      tuple(c.coverage for c in components), trace,
                      sum(c.explored for c in components), solution.reconstruction)
