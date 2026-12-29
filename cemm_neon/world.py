"""The source-owned world ledger of propositions.

A proposition is a native term: predicate, role ports, context, source and
address.  Alternative readings remain separate rows with their own mass.  A
question may only read this ledger, never write it.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from .substrate.address import Address


@dataclass(frozen=True, slots=True)
class Proposition:
    identity: str
    predicate: str
    roles: tuple[tuple[str, str], ...]
    context: str
    source: str
    address: Address
    polarity: int = 1
    mass: float = 1.0
    evidence: frozenset[str] = frozenset()

    def __post_init__(self):
        if not self.identity or not self.predicate or not self.source:
            raise ValueError("proposition requires identity, predicate and source")
        if self.polarity not in (-1, 0, 1):
            raise ValueError("proposition polarity must be -1, 0 or 1")
        if not 0.0 <= float(self.mass) <= 1.0:
            raise ValueError("proposition mass outside [0, 1]")

    def role(self, port: str) -> str | None:
        return dict(self.roles).get(port)

    def signature(self) -> tuple:
        return (self.predicate, self.roles, self.context, self.polarity)


class World:
    def __init__(self):
        self.propositions: dict[str, Proposition] = {}
        self.by_predicate: dict[str, set[str]] = defaultdict(set)
        self._serials: dict[str, int] = defaultdict(int)

    def _id(self) -> str:
        value = self._serials["w"]
        self._serials["w"] = value + 1
        return f"w{value}"

    def add(self, proposition: Proposition) -> str:
        for existing in self.propositions.values():
            if (existing.source == proposition.source
                    and existing.signature() == proposition.signature()):
                merged = Proposition(
                    existing.identity, existing.predicate, existing.roles,
                    existing.context, existing.source, existing.address,
                    existing.polarity, max(existing.mass, proposition.mass),
                    existing.evidence | proposition.evidence)
                self.propositions[existing.identity] = merged
                return existing.identity
        identity = proposition.identity or self._id()
        row = Proposition(identity, proposition.predicate, proposition.roles,
                          proposition.context, proposition.source,
                          proposition.address, proposition.polarity,
                          proposition.mass, proposition.evidence)
        self.propositions[identity] = row
        self.by_predicate[row.predicate].add(identity)
        return identity

    def retract(self, source: str) -> tuple[str, ...]:
        removed = tuple(identity for identity, row in self.propositions.items()
                        if row.source == source)
        for identity in removed:
            row = self.propositions.pop(identity)
            self.by_predicate[row.predicate].discard(identity)
        return removed

    def rows(self) -> tuple[Proposition, ...]:
        return tuple(sorted(self.propositions.values(),
                            key=lambda row: (-row.mass, row.identity)))

    def match(self, predicate: str, bindings: dict[str, str],
              requested: str, *, context: str = "actual",
              polarity: int = 1) -> tuple[tuple[Proposition, str], ...]:
        out = []
        for identity in self.by_predicate.get(predicate, ()):
            row = self.propositions[identity]
            if row.polarity != polarity or row.context != context:
                continue
            if any(row.role(port) != value for port, value in bindings.items()):
                continue
            value = row.role(requested)
            if value is not None:
                out.append((row, value))
        return tuple(sorted(out, key=lambda pair: (-pair[0].mass, pair[0].identity)))
