"""The one solver: decompose, solve exactly where bounded, report honestly.

The bounded path is a deterministic beam.  Its marginals are relative to the
retained beam and its residual is 1.0 because the omitted mass is unbounded.
A normalized beam is never reported as a posterior.
"""
from __future__ import annotations

from collections import defaultdict
from math import exp

from ..substrate.factors import Factor
from ..substrate.graph import Graph
from .exact import ComponentResult, components, domains, exact_component
from .solution import UNKNOWN, Coverage, Model, Solution


def _partial_weight(factors: tuple[Factor, ...],
                    assignment: dict[str, object]) -> float:
    total = 0.0
    for factor in factors:
        if all(v in assignment for v in factor.variables):
            total += factor.potential.log_weight(
                tuple(assignment[v] for v in factor.variables))
            if total == -float("inf"):
                return total
    return total


def approximate_component(variables: tuple[str, ...], factors: tuple[Factor, ...],
                          observed: dict[str, object], *, beam: int = 256,
                          keep: int = 32) -> ComponentResult:
    doms = domains(variables, factors, observed)
    if doms is None:
        return ComponentResult(variables, -float("inf"), (), (), 0, 0)
    states: list[tuple[float, dict[str, object]]] = [(0.0, {})]
    explored = 0
    for variable, domain in zip(variables, doms):
        expanded = []
        for weight, assignment in states:
            for value in domain:
                candidate = dict(assignment)
                candidate[variable] = value
                expanded.append((_partial_weight(factors, candidate), candidate))
                explored += 1
        expanded.sort(key=lambda row: (-row[0], repr(sorted(row[1].items()))))
        states = expanded[:beam]
        if not states:
            break
    complete = []
    for weight, assignment in states:
        if len(assignment) != len(variables) or weight == -float("inf"):
            continue
        complete.append((weight, tuple((v, assignment[v]) for v in variables)))
    complete.sort(key=lambda row: (-row[0], repr(row[1])))
    models = tuple(Model(a, w) for w, a in complete[:keep])
    if not models:
        return ComponentResult(variables, -float("inf"), (), (), explored, 0)
    peak = models[0].log_weight
    weights = [(m, exp(m.log_weight - peak)) for m in models]
    total = sum(w for _, w in weights)
    tally = {v: defaultdict(float) for v in variables}
    for model, weight in weights:
        for variable, value in model.assignment:
            tally[variable][value] += weight / total
    rows = tuple(
        (variable, tuple(sorted(((v, p) for v, p in tally[variable].items()),
                               key=lambda row: (-row[1], repr(row[0])))))
        for variable in variables)
    return ComponentResult(variables, peak, rows, models, explored, len(models))


class Solver:
    def __init__(self, *, limit: int = 65536, keep: int = 32,
                 beam: int = 256):
        if limit < 1 or keep < 1 or beam < 1:
            raise ValueError("solver bounds must be positive")
        self.limit = int(limit)
        self.keep = int(keep)
        self.beam = int(beam)

    def solve(self, graph: Graph, observed: dict[str, object] | None = None,
              budget: int | None = None) -> Solution:
        if not isinstance(graph, Graph):
            raise ValueError("solver reads a Graph")
        observed = dict(observed or {})
        factors = graph.active_factors()
        variables = set(observed)
        for factor in factors:
            variables.update(factor.variables)
        ordered = tuple(sorted(variables))
        if not ordered:
            return Solution((), (), (), 0.0, "unknown", 0, True)

        limit = self.limit if budget is None else min(self.limit, int(budget))
        if limit < 1:
            raise ValueError("budget must be positive")
        groups = components(factors, ordered)
        results: list[ComponentResult] = []
        incomplete = False
        explored = 0
        for group in groups:
            group_set = set(group)
            local = tuple(f for f in factors if group_set & set(f.variables))
            result = exact_component(group, local, observed, limit=limit,
                                     keep=self.keep)
            if result is None:
                result = approximate_component(group, local, observed,
                                               beam=self.beam, keep=self.keep)
                incomplete = True
            results.append(result)
            explored += result.explored

        marginals = {}
        for result in results:
            marginals.update(dict(result.marginals))

        merged: list[tuple[tuple[tuple[str, object], ...], float]] = [((), 0.0)]
        for result in results:
            if not result.models:
                merged = []
                break
            options = []
            for prefix, weight in merged:
                for model in result.models:
                    options.append((prefix + model.assignment,
                                    weight + model.log_weight))
            options.sort(key=lambda row: (-row[1], repr(row[0])))
            merged = options[:self.keep]
        models = tuple(Model(assignment, weight) for assignment, weight in merged)

        best = dict(models[0].assignment) if models else {}
        coverage = []
        for factor in factors:
            if all(v in best for v in factor.variables):
                weight = factor.potential.log_weight(
                    tuple(best[v] for v in factor.variables))
                coverage.append(Coverage(factor.identity,
                                         "satisfied" if weight > -float("inf")
                                         else "violated"))
            else:
                coverage.append(Coverage(factor.identity, UNKNOWN))

        if not models:
            status = "unknown"
        elif incomplete:
            status = "incomplete"
        else:
            agree = all(len({m.get(v) for m in models}) == 1 for v in ordered)
            covered = all(c.status == "satisfied" for c in coverage)
            status = "supported" if agree and covered else "hypothesis"
        rows = tuple((v, marginals.get(v, ())) for v in ordered)
        return Solution(rows, models, tuple(coverage),
                        1.0 if incomplete else 0.0, status, explored,
                        not incomplete)
