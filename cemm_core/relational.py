"""Relational operations over the canonical situation graph."""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Iterable

from .model import Epistemic, SituationGraph, TermKind


@dataclass(frozen=True, slots=True)
class Analogy:
    source: str
    target: str
    shared: tuple[tuple[str, str], ...]
    score: float
    evidence: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RiddleSolution:
    value: str | None
    status: str
    score: float
    satisfied: tuple[str, ...]
    missing: tuple[str, ...]


class RelationalReasoner:
    def __init__(self, graph: SituationGraph):
        self.graph = graph

    def resolve(self, label: str) -> str | None:
        rows = self.graph.find_terms(label)
        return rows[0] if rows else None

    def teach_concept(self, label: str, *, source: str,
                      kinds: Iterable[str] = (), parts: Iterable[str] = (),
                      properties: Iterable[str] = (), capabilities: Iterable[str] = (),
                      functions: Iterable[str] = (),
                      incapacities: Iterable[str] = ()) -> str:
        evidence = self.graph.add_evidence(source, "teaching", 1.0,
                                           ("concept", label))
        concept = self.graph.resolve_or_create(label, TermKind.CONCEPT,
                                               kinds, (evidence,))
        for predicate, values in (("part", parts), ("property", properties),
                                  ("capability", capabilities), ("function", functions)):
            for value in values:
                target = self.graph.resolve_or_create(value, TermKind.CONCEPT,
                                                      (predicate,), (evidence,))
                self.graph.add_proposition(predicate,
                                           {"subject": concept, "value": target},
                                           epistemic=Epistemic.REPORTED,
                                           evidence=(evidence,))
        for value in incapacities:
            target = self.graph.resolve_or_create(value, TermKind.CONCEPT,
                                                  ("capability",), (evidence,))
            self.graph.add_proposition("capability",
                                       {"subject": concept, "value": target},
                                       polarity=-1, epistemic=Epistemic.DENIED,
                                       evidence=(evidence,))
        return concept

    def signature(self, term: str) -> dict[str, set[str]]:
        out: dict[str, set[str]] = {}
        for proposition in self.graph.active_propositions():
            if proposition.polarity < 0 or proposition.roles.get("subject") != term:
                continue
            value = proposition.roles.get("value")
            if value:
                out.setdefault(proposition.predicate, set()).add(
                    self.graph.terms[value].label())
        return out

    def negative_signature(self, term: str) -> dict[str, set[str]]:
        out: dict[str, set[str]] = {}
        for proposition in self.graph.active_propositions():
            if proposition.polarity >= 0 or proposition.roles.get("subject") != term:
                continue
            value = proposition.roles.get("value")
            if value:
                out.setdefault(proposition.predicate, set()).add(
                    self.graph.terms[value].label())
        return out

    def analogy(self, source: str, target: str) -> Analogy:
        left = self.resolve(source) or source
        right = self.resolve(target) or target
        if left not in self.graph.terms or right not in self.graph.terms:
            return Analogy(str(source), str(target), (), 0.0, ())
        a = self.signature(left)
        b = self.signature(right)
        shared = []
        evidence = []
        for relation in set(a) & set(b):
            values = a[relation] & b[relation]
            for value in values:
                shared.append((relation, value))
                for proposition in self.graph.active_propositions():
                    if proposition.predicate == relation and proposition.roles.get("subject") in {left, right}:
                        evidence.extend(proposition.evidence)
        denominator = max(1, sum(len(v) for v in a.values()) + sum(len(v) for v in b.values()))
        score = 2 * len(shared) / denominator
        return Analogy(left, right, tuple(sorted(shared)), score,
                       tuple(dict.fromkeys(evidence)))

    def metaphor(self, source: str, target: str) -> Analogy:
        # Metaphor uses exactly the structural alignment operation.  It never
        # copies properties absent from the shared signature.
        return self.analogy(source, target)

    def solve_riddle(self, text: str) -> RiddleSolution:
        lower = text.casefold()
        positive = []
        negative = []
        for match in re.finditer(r"(?:has|have)\s+([a-z][a-z -]*?)(?=\s+but|,|\?|$)", lower):
            positive.append(("part", match.group(1).strip().rstrip("s")))
        for match in re.finditer(r"(?:can|does)\s+([a-z][a-z -]*?)(?=\s+but|,|\?|$)", lower):
            positive.append(("capability", match.group(1).strip()))
        for match in re.finditer(r"(?:cannot|can't|does not|doesn't)\s+([a-z][a-z -]*?)(?=,|\?|$)", lower):
            negative.append(("capability", match.group(1).strip()))
        candidates = []
        for term, row in self.graph.terms.items():
            if row.kind != TermKind.CONCEPT:
                continue
            signature = self.signature(term)
            denied = self.negative_signature(term)
            satisfied = []
            missing = []
            for relation, value in positive:
                if any(value in known or known in value for known in signature.get(relation, ())):
                    satisfied.append(f"{relation}:{value}")
                else:
                    missing.append(f"{relation}:{value}")
            contradicted = []
            for relation, value in negative:
                if any(value in known or known in value for known in signature.get(relation, ())):
                    contradicted.append(f"not-{relation}:{value}")
                elif not any(value in known or known in value for known in denied.get(relation, ())):
                    missing.append(f"not-{relation}:{value}")
                else:
                    satisfied.append(f"not-{relation}:{value}")
            if satisfied and not missing and not contradicted:
                candidates.append((term, satisfied))
        if len(candidates) == 1:
            term, satisfied = candidates[0]
            return RiddleSolution(self.graph.terms[term].label(), "supported", 1.0,
                                  tuple(satisfied), ())
        if len(candidates) > 1:
            return RiddleSolution(None, "ambiguous", 1 / len(candidates), (),
                                  tuple(self.graph.terms[x].label() for x, _ in candidates))
        return RiddleSolution(None, "unresolved", 0.0, (),
                              tuple(value for _, value in positive))

