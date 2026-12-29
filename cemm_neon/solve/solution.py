"""Solver-facing result types.

A solution never hides incomplete exploration.  Marginals are relative to the
retained candidates; ``residual`` is the mass the solver could not enumerate.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import exp

SATISFIED = "satisfied"
VIOLATED = "violated"
UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Coverage:
    factor: str
    status: str

    def __post_init__(self):
        if self.status not in (SATISFIED, VIOLATED, UNKNOWN):
            raise ValueError("coverage status must be satisfied, violated or unknown")


@dataclass(frozen=True, slots=True)
class Model:
    assignment: tuple[tuple[str, object], ...]
    log_weight: float

    def as_dict(self) -> dict[str, object]:
        return dict(self.assignment)

    def get(self, variable: str, default=None):
        return dict(self.assignment).get(variable, default)


@dataclass(frozen=True, slots=True)
class Solution:
    marginals: tuple[tuple[str, tuple[tuple[object, float], ...]], ...]
    models: tuple[Model, ...]
    coverage: tuple[Coverage, ...]
    residual: float
    status: str
    explored: int
    complete: bool

    def marginal(self, variable: str) -> tuple[tuple[object, float], ...]:
        for name, rows in self.marginals:
            if name == variable:
                return rows
        return ()

    def mass(self, variable: str, value) -> float:
        return dict(self.marginal(variable)).get(value, 0.0)

    def support(self, variable: str) -> float:
        rows = self.marginal(variable)
        return max((p for _, p in rows), default=0.0)

    def value(self, variable: str):
        rows = self.marginal(variable)
        if not rows:
            return None
        best = max(p for _, p in rows)
        leaders = [v for v, p in rows if abs(p - best) <= 1e-12]
        return leaders[0] if len(leaders) == 1 else None

    def agreement(self, variable: str) -> bool:
        """True when every retained model assigns the same value."""
        values = {model.get(variable) for model in self.models}
        return len(values) == 1 and None not in values

    def best(self) -> Model | None:
        return self.models[0] if self.models else None

    def masses(self) -> tuple[tuple[Model, float], ...]:
        """Relative mass of retained models.

        This is a posterior only when ``complete`` and ``residual == 0``;
        otherwise it is a ranking over explored candidates.
        """
        if not self.models:
            return ()
        peak = max(m.log_weight for m in self.models)
        raw = [(m, exp(m.log_weight - peak)) for m in self.models]
        total = sum(weight for _, weight in raw)
        return tuple((m, weight / total) for m, weight in raw)

    def status_for(self, variable: str) -> str:
        if not self.models:
            return "unknown"
        if not self.complete or self.residual > 0.0:
            return "incomplete"
        return "supported" if self.agreement(variable) else "hypothesis"
