"""Concept memory with exact source-owned retraction.

A concept is a bundle of facet statistics plus a relational signature and
context features.  Forms are evidence for concepts.  Counts are stored per
source so withdrawing a source restores the prior state exactly instead of
drifting through repeated floating-point subtraction.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import fsum

from ..substrate.evidence import owned_by
from .distribution import Distribution


@dataclass(slots=True)
class Concept:
    identity: str
    facets: dict[str, dict[str, float]] = field(default_factory=dict)
    context: dict[str, float] = field(default_factory=dict)
    sources: dict[str, dict[tuple[str, str, str], float]] = field(default_factory=dict)
    examples_by_source: dict[str, int] = field(default_factory=dict)
    status: str = "tentative"

    def __post_init__(self):
        if not isinstance(self.identity, str) or not self.identity:
            raise ValueError("concept requires an identity")

    @property
    def examples(self) -> int:
        return sum(self.examples_by_source.values())

    @property
    def signature(self) -> dict[str, float]:
        return self.facets.get("signature", {})

    def distribution(self, facet: str) -> Distribution:
        row = self.facets.get(facet, {})
        total = fsum(row.values())
        if total <= 0:
            return Distribution()
        return Distribution.from_log_weights(
            ((value, count) for value, count in row.items() if count > 0))

    def update(self, source: str, facet: str, value: str, mass: float) -> None:
        if mass <= 0:
            return
        if not isinstance(source, str) or not source:
            raise ValueError("concept update requires a source")
        if facet not in ("context",) and (not isinstance(value, str) or not value):
            raise ValueError("concept update requires a value")
        contribution = self.sources.setdefault(source, {})
        key = ("context" if facet == "context" else "facet", facet, value)
        previous = contribution.get(key, 0.0)
        contribution[key] = float(mass)
        delta = float(mass) - previous
        if delta == 0.0:
            return
        if facet == "context":
            self.context[value] = self.context.get(value, 0.0) + delta
        else:
            row = self.facets.setdefault(facet, {})
            row[value] = row.get(value, 0.0) + delta

    def count_example(self, source: str) -> None:
        self.examples_by_source[source] = 1

    def retract(self, source: str) -> bool:
        owned = [k for k in self.sources if owned_by(k, source)]
        if not owned:
            for owner in [k for k in self.examples_by_source if owned_by(k, source)]:
                self.examples_by_source.pop(owner, None)
            return False
        for owner in owned:
            contribution = self.sources.pop(owner)
            for (kind, name, value), mass in contribution.items():
                if kind == "context":
                    left = self.context.get(value, 0.0) - mass
                    if left > 1e-12:
                        self.context[value] = left
                    else:
                        self.context.pop(value, None)
                else:
                    row = self.facets.get(name)
                    if row is None:
                        continue
                    left = row.get(value, 0.0) - mass
                    if left > 1e-12:
                        row[value] = left
                    else:
                        row.pop(value, None)
                    if not row:
                        self.facets.pop(name, None)
            self.examples_by_source.pop(owner, None)
        return True


class ConceptMemory:
    """Concepts plus the source-owned form-to-concept evidence."""

    def __init__(self):
        self.concepts: dict[str, Concept] = {}
        self.forms: dict[str, dict[str, float]] = {}
        self.form_sources: dict[str, dict[str, dict[str, float]]] = {}

    def concept(self, identity: str) -> Concept:
        if identity not in self.concepts:
            self.concepts[identity] = Concept(identity)
        return self.concepts[identity]

    def observe_form(self, source: str, form: str, concept: str,
                     mass: float) -> None:
        if mass <= 0:
            return
        if not isinstance(form, str) or not form:
            raise ValueError("form evidence requires a form")
        self.concept(concept)
        row = self.forms.setdefault(form, {})
        per_source = self.form_sources.setdefault(source, {}).setdefault(form, {})
        previous = per_source.get(concept, 0.0)
        per_source[concept] = float(mass)
        row[concept] = row.get(concept, 0.0) + float(mass) - previous

    def form_distribution(self, form: str) -> Distribution:
        row = self.forms.get(form, {})
        total = fsum(row.values())
        if total <= 0:
            return Distribution()
        return Distribution(tuple(sorted(((c, m / total) for c, m in row.items()),
                                         key=lambda r: (-r[1], r[0]))))

    def retract(self, source: str) -> bool:
        changed = False
        owners = [k for k in self.form_sources if owned_by(k, source)]
        for owner in owners:
            concepts = self.form_sources.pop(owner)
            for form, row in concepts.items():
                aggregate = self.forms.get(form)
                if aggregate is None:
                    continue
                for concept, mass in row.items():
                    left = aggregate.get(concept, 0.0) - mass
                    if left > 1e-12:
                        aggregate[concept] = left
                    else:
                        aggregate.pop(concept, None)
                if not aggregate:
                    self.forms.pop(form, None)
            changed = True
        for concept in tuple(self.concepts.values()):
            changed = concept.retract(source) or changed
        return changed
