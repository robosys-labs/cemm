"""The atomic grounding lattice.

Every observation updates concept statistics weighted by the solver's
responsibilities.  Counts are source-owned, so retraction restores the prior
exactly.  Similarity only *proposes* a concept for an unseen form; a proposal is
never proof.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from math import fsum, isfinite

from ..learn.transaction import LearningTransaction
from .atom import FACETS, Atom
from .concept import ConceptMemory
from .distribution import Distribution
from .similarity import SimilaritySpace

ATTESTED = "attested"
TENTATIVE = "tentative"
UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Proposal:
    distribution: Distribution
    status: str
    basis: tuple[str, ...] = ()

    def __post_init__(self):
        if self.status not in (ATTESTED, TENTATIVE, UNKNOWN):
            raise ValueError("unknown proposal status")
        if not isinstance(self.distribution, Distribution):
            raise ValueError("proposal requires a Distribution")


class GroundingLattice:
    def __init__(self, similarity: SimilaritySpace | None = None):
        self.concepts = ConceptMemory()
        self.similarity = similarity or SimilaritySpace()

    def observe(self, source: str, atom: Atom, responsibilities,
                context=()) -> LearningTransaction:
        if not isinstance(source, str) or not source:
            raise ValueError("grounding observation requires a source")
        if not isinstance(atom, Atom):
            raise ValueError("grounding observation requires an Atom")
        responsibilities = dict(responsibilities)
        for facet, row in responsibilities.items():
            if facet not in FACETS:
                raise ValueError(f"unknown facet {facet!r}")
            masses = [float(m) for m in row.values()]
            if any(m < 0 or not isfinite(m) for m in masses):
                raise ValueError("responsibility masses must be finite and nonnegative")
            if masses and abs(fsum(masses) - 1.0) > 1e-9:
                raise ValueError("responsibilities must be normalized per facet")
        prior = self.concepts.form_distribution(atom.form)
        concept_rows = dict(responsibilities.get("concept", {}))
        observation = Distribution(tuple(concept_rows.items())) if concept_rows else Distribution()
        context = tuple(context)
        owner = f"{source}|{atom.address}"
        for concept, mass in concept_rows.items():
            if mass <= 0:
                continue
            target = self.concepts.concept(str(concept))
            target.count_example(owner)
            self.concepts.observe_form(owner, atom.form, str(concept), mass)
            for facet, row in responsibilities.items():
                if facet == "concept":
                    continue
                for value, mass_facet in row.items():
                    if mass_facet > 0:
                        target.update(owner, facet, str(value), mass * float(mass_facet))
            for feature in context:
                target.update(owner, "context", feature, mass)
        if context:
            self.similarity.learn(owner, atom.form, context)
        posterior = self.concepts.form_distribution(atom.form)
        credit = tuple(sorted((facet, max(row.values(), default=0.0))
                              for facet, row in responsibilities.items()))
        return LearningTransaction.build(source, prior, observation, posterior,
                                         credit, (atom.address,))

    def retract(self, source: str) -> bool:
        changed = self.concepts.retract(source)
        changed = self.similarity.retract(source) or changed
        return changed

    def distribution(self, concept: str, facet: str) -> Distribution:
        target = self.concepts.concepts.get(concept)
        return target.distribution(facet) if target is not None else Distribution()

    def propose(self, form: str) -> Proposal:
        direct = self.concepts.form_distribution(form)
        if direct:
            return Proposal(direct, ATTESTED, (form,))
        neighbours = []
        for other in sorted(self.concepts.forms):
            score = self.similarity.similarity(form, other)
            if score > 0:
                neighbours.append((other, score))
        if not neighbours:
            return Proposal(Distribution(), UNKNOWN)
        mass = defaultdict(float)
        for other, score in neighbours:
            for concept, p in self.concepts.form_distribution(other).rows:
                mass[concept] += score * p
        total = fsum(mass.values())
        if total <= 0:
            return Proposal(Distribution(), UNKNOWN)
        rows = tuple(sorted(((concept, m / total) for concept, m in mass.items()),
                            key=lambda row: (-row[1], row[0])))
        return Proposal(Distribution(rows), TENTATIVE,
                        tuple(other for other, _ in neighbours))
