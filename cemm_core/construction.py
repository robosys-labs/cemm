"""Bidirectional construction memory and language-neutral graph proposals.

This module stores learned form-to-graph alignments.  Language-specific token
classification is supplied by an adapter; no answer choices are accepted.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from math import log
from typing import Iterable, Mapping

from .model import EPSILON, QueryGoal


@dataclass(frozen=True, slots=True)
class Slot:
    name: str
    role: str
    kinds: tuple[str, ...] = ()
    optional: bool = False


@dataclass(slots=True)
class Construction:
    identity: str
    family: str
    form: tuple[str, ...]
    predicate: str | None
    slots: tuple[Slot, ...]
    scope: str = "local"
    log_weight: float = 0.0
    evidence: set[str] = field(default_factory=set)
    successes: float = 1.0
    failures: float = 1.0

    @property
    def confidence(self) -> float:
        return self.successes / (self.successes + self.failures)


@dataclass(slots=True)
class LexicalHypothesis:
    form: str
    senses: dict[str, float] = field(default_factory=dict)
    kinds: dict[str, float] = field(default_factory=dict)
    role_counts: dict[str, float] = field(default_factory=dict)
    observations: int = 0
    evidence: set[str] = field(default_factory=set)

    def observe(self, sense: str, kind: str, roles: Iterable[str], evidence: str,
                weight: float = 1.0) -> None:
        self.senses[sense] = self.senses.get(sense, 0.0) + weight
        self.kinds[kind] = self.kinds.get(kind, 0.0) + weight
        for role in roles:
            self.role_counts[role] = self.role_counts.get(role, 0.0) + weight
        self.observations += 1
        self.evidence.add(evidence)


class ConstructionMemory:
    """Learned bidirectional mappings, independent of a particular language."""

    def __init__(self):
        self.constructions: dict[str, Construction] = {}
        self.lexicon: dict[str, LexicalHypothesis] = {}
        self.aliases: dict[str, dict[str, float]] = defaultdict(dict)
        self._serial = 0

    def add(self, family: str, form: Iterable[str], predicate: str | None,
            slots: Iterable[Slot], *, scope: str = "local",
            evidence: Iterable[str] = (), weight: float = 0.0) -> str:
        identity = f"cx{self._serial}"
        self._serial += 1
        row = Construction(identity, str(family), tuple(form), predicate,
                           tuple(slots), str(scope), float(weight), set(evidence))
        self.constructions[identity] = row
        return identity

    def feedback(self, identity: str, success: bool, weight: float = 1.0) -> None:
        row = self.constructions[identity]
        if success:
            row.successes += weight
        else:
            row.failures += weight
        row.log_weight += log(max(EPSILON, row.confidence))

    def observe_word(self, form: str, sense: str, kind: str, roles: Iterable[str],
                     evidence: str, weight: float = 1.0) -> LexicalHypothesis:
        key = str(form).casefold()
        row = self.lexicon.setdefault(key, LexicalHypothesis(key))
        row.observe(str(sense), str(kind), roles, evidence, weight)
        return row

    def teach_alias(self, left: str, right: str, evidence: str,
                    confidence: float = 1.0) -> None:
        a = str(left).casefold()
        b = str(right).casefold()
        self.aliases[a][b] = max(float(confidence), self.aliases[a].get(b, 0.0))
        self.aliases[b][a] = max(float(confidence), self.aliases[b].get(a, 0.0))
        self.observe_word(a, b, "alias", (), evidence, confidence)
        self.observe_word(b, a, "alias", (), evidence, confidence)

    def equivalent(self, left: str, right: str) -> bool:
        left = str(left).casefold()
        right = str(right).casefold()
        return left == right or right in self.aliases.get(left, {})

    def meaning_candidates(self, form: str) -> tuple[tuple[str, float], ...]:
        key = str(form).casefold()
        row = self.lexicon.get(key)
        if row is None or not row.senses:
            return ()
        total = sum(row.senses.values())
        return tuple(sorted(((sense, mass / total) for sense, mass in row.senses.items()),
                            key=lambda item: (-item[1], item[0])))

    def query_construction(self, predicate: str | None,
                           constraints: Mapping[str, str], requested_role: str,
                           answer_type: str | None = None,
                           aggregation: str | None = None) -> QueryGoal:
        """The inverse of a declarative graph construction."""
        variable = "?answer"
        rows = dict(constraints)
        rows[requested_role] = variable
        return QueryGoal(predicate, tuple(rows.items()), (variable,), requested_role,
                         aggregation=aggregation, answer_type=answer_type)

