"""Provisional participant identity within one reading session.

A name is evidence for an individual handle, never the identity itself.  Two
occurrences of one name normally continue the same working object; competing
handles are retained when the source distinguishes them.  Handles are
provisional and can later be split, merged or withdrawn.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .substrate.address import Address


@dataclass(slots=True)
class Individual:
    identity: str
    labels: dict[str, float] = field(default_factory=dict)
    activation: float = 0.0
    first: Address | None = None
    last: Address | None = None
    status: str = "provisional"

    def label(self) -> str:
        if not self.labels:
            return self.identity
        return max(self.labels, key=lambda name: (self.labels[name], len(name)))

    def touch(self, label: str, address: Address, mass: float = 1.0) -> None:
        self.labels[label] = self.labels.get(label, 0.0) + mass
        if self.first is None:
            self.first = address
        self.last = address

    def activate(self, amount: float = 1.0) -> None:
        self.activation += amount


class IdentityMemory:
    def __init__(self):
        self.individuals: dict[str, Individual] = {}
        self.names: dict[str, set[str]] = defaultdict(set)
        self._serial = 0

    def candidates(self, label: str) -> tuple[str, ...]:
        return tuple(sorted(self.names.get(label, ())))

    def ensure(self, identity: str, label: str, address: Address,
               mass: float = 1.0) -> str:
        row = self.individuals.get(identity)
        if row is None:
            row = Individual(identity)
            self.individuals[identity] = row
        row.touch(label, address, mass)
        self.names[label].add(identity)
        return identity

    def introduce(self, label: str, address: Address,
                  mass: float = 1.0) -> str:
        existing = self.candidates(label)
        if len(existing) == 1:
            return self.ensure(existing[0], label, address, mass)
        identity = f"i:{label}"
        if identity in self.individuals:
            self._serial += 1
            identity = f"i:{label}:{self._serial}"
        return self.ensure(identity, label, address, mass)

    def activate(self, identity: str, amount: float = 1.0) -> None:
        row = self.individuals.get(identity)
        if row is not None:
            row.activate(amount)

    def decay(self, factor: float = 0.5) -> None:
        for row in self.individuals.values():
            row.activation *= factor

    def focus(self, limit: int = 4) -> tuple[str, ...]:
        rows = [row for row in self.individuals.values()
                if row.activation > 1e-9]
        rows.sort(key=lambda row: (-(row.last.start if row.last else 0),
                                   -row.activation, row.identity))
        return tuple(row.identity for row in rows[:limit])

    def label(self, identity: str) -> str:
        row = self.individuals.get(identity)
        return row.label() if row is not None else str(identity)
