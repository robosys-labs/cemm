"""Exact bounded inference over one factor-graph component.

The exact path is a full enumeration of the component's domain product up to an
explicit limit.  Marginals are accumulated over every finite assignment, so a
returned marginal is exact; a component above the limit returns ``None`` and is
handled by the bounded path in :mod:`cemm_neon.solve.solver`.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import product
from math import exp, log, log1p

from ..substrate.factors import Factor
from .solution import Model


def logaddexp(a: float, b: float) -> float:
    if a == -float("inf"):
        return b
    if b == -float("inf"):
        return a
    high, low = (a, b) if a >= b else (b, a)
    return high + log1p(exp(low - high))


def components(factors: tuple[Factor, ...],
               variables: tuple[str, ...]) -> tuple[tuple[str, ...], ...]:
    """Connected components of variables sharing a factor."""
    parent = {v: v for v in variables}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    for factor in factors:
        names = [v for v in factor.variables if v in parent]
        for other in names[1:]:
            union(names[0], other)
    groups = defaultdict(list)
    for variable in variables:
        groups[find(variable)].append(variable)
    return tuple(tuple(sorted(group)) for _, group in sorted(groups.items()))


@dataclass(frozen=True, slots=True)
class ComponentResult:
    variables: tuple[str, ...]
    log_normalizer: float
    marginals: tuple[tuple[str, tuple[tuple[object, float], ...]], ...]
    models: tuple[Model, ...]
    explored: int
    finite: int

    def marginal(self, variable: str) -> tuple[tuple[object, float], ...]:
        return dict(self.marginals).get(variable, ())


def domains(variables: tuple[str, ...], factors: tuple[Factor, ...],
            observed: dict[str, object]) -> tuple[tuple[object, ...], ...] | None:
    out = []
    for variable in variables:
        if variable in observed:
            out.append((observed[variable],))
            continue
        values = set()
        for factor in factors:
            if variable in factor.variables:
                values.update(factor.potential.domain(factor.variables.index(variable)))
        if not values:
            return None
        out.append(tuple(sorted(values, key=repr)))
    return tuple(out)


def _project(factor: Factor, assignment: tuple[object, ...],
             index: dict[str, int]) -> tuple[object, ...]:
    return tuple(assignment[index[v]] for v in factor.variables)


def exact_component(variables: tuple[str, ...], factors: tuple[Factor, ...],
                    observed: dict[str, object], *, limit: int = 65536,
                    keep: int = 32) -> ComponentResult | None:
    doms = domains(variables, factors, observed)
    if doms is None:
        return ComponentResult(variables, -float("inf"), (), (), 0, 0)
    total = 1
    for domain in doms:
        total *= len(domain)
        if total > limit:
            return None
    index = {v: i for i, v in enumerate(variables)}
    projected = tuple((f, tuple(index[v] for v in f.variables)) for f in factors)

    log_z = -float("inf")
    best: list = []
    serial = 0
    explored = finite = 0
    for assignment in product(*doms):
        explored += 1
        weight = 0.0
        for factor, positions in projected:
            weight += factor.potential.log_weight(
                tuple(assignment[i] for i in positions))
            if weight == -float("inf"):
                break
        if weight == -float("inf"):
            continue
        finite += 1
        log_z = logaddexp(log_z, weight)
        heappush(best, (weight, serial, assignment))
        serial += 1
        if len(best) > keep:
            heappop(best)
    if not finite:
        return ComponentResult(variables, -float("inf"), (), (), explored, 0)

    marginals = {v: defaultdict(float) for v in variables}
    for assignment in product(*doms):
        weight = 0.0
        for factor, positions in projected:
            weight += factor.potential.log_weight(
                tuple(assignment[i] for i in positions))
            if weight == -float("inf"):
                break
        if weight == -float("inf"):
            continue
        mass = exp(weight - log_z)
        for variable, value in zip(variables, assignment):
            marginals[variable][value] += mass

    rows = tuple(
        (variable, tuple(sorted(((v, p) for v, p in marginals[variable].items()),
                               key=lambda row: (-row[1], repr(row[0])))))
        for variable in variables)
    models = tuple(Model(tuple(zip(variables, a)), w) for w, _, a in sorted(
        best, key=lambda row: (-row[0], repr(row[2]))))
    return ComponentResult(variables, log_z, rows, models, explored, finite)
