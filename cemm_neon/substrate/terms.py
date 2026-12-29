"""One meaning algebra: immutable typed terms.

Everything the nucleus knows is a term.  Indexes and views may be added around
them, but no mechanism owns a second version of meaning.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from math import isfinite

from .address import Address


class TermKind(str, Enum):
    FORM = "form"
    CONCEPT = "concept"
    INDIVIDUAL = "individual"
    OCCURRENCE = "occurrence"
    VALUE = "value"
    CONTEXT = "context"
    COLLECTION = "collection"
    PROPOSITION = "proposition"
    GOAL = "goal"


def _pairs(raw, name: str, *, positive: bool = False) -> tuple[tuple[str, object], ...]:
    out = []
    seen = set()
    for key, value in raw:
        if not isinstance(key, str) or not key:
            raise ValueError(f"{name} keys must be nonempty strings")
        if key in seen:
            raise ValueError(f"duplicate {name} key {key!r}")
        seen.add(key)
        if name != "features":
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise ValueError(f"{name} values must be numbers")
            value = float(value)
            if not isfinite(value):
                raise ValueError(f"{name} values must be finite")
            if positive and value <= 0:
                raise ValueError(f"{name} masses must be positive")
        else:
            try:
                hash(value)
            except TypeError as exc:
                raise ValueError("feature values must be hashable") from exc
        out.append((key, value))
    return tuple(out)


@dataclass(frozen=True, slots=True)
class Term:
    identity: str
    kind: TermKind
    address: Address | None = None
    labels: tuple[tuple[str, float], ...] = ()
    types: tuple[tuple[str, float], ...] = ()
    features: tuple[tuple[str, object], ...] = ()
    evidence: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self):
        if not isinstance(self.identity, str) or not self.identity:
            raise ValueError("term requires an identity")
        if not isinstance(self.kind, TermKind):
            object.__setattr__(self, "kind", TermKind(self.kind))
        if self.address is not None and not isinstance(self.address, Address):
            raise ValueError("term address must be an Address")
        _pairs(self.labels, "labels", positive=True)
        _pairs(self.types, "types", positive=True)
        _pairs(self.features, "features")
        if not isinstance(self.evidence, frozenset) or any(
                not isinstance(x, str) or not x for x in self.evidence):
            raise ValueError("term evidence must be a frozenset of ids")

    def label(self) -> str:
        if not self.labels:
            return self.identity
        return max(self.labels, key=lambda row: (row[1], len(row[0])))[0]

    def type_mass(self, name: str) -> float:
        return dict(self.types).get(name, 0.0)

    def feature(self, name: str):
        for key, value in self.features:
            if key == name:
                return value
        return None

    @classmethod
    def form(cls, identity: str, address: Address, surface: str, **kw) -> Term:
        return cls(identity, TermKind.FORM, address, labels=((surface, 1.0),), **kw)

    @classmethod
    def concept(cls, identity: str, **kw) -> Term:
        return cls(identity, TermKind.CONCEPT, **kw)

    @classmethod
    def proposition(cls, identity: str, address: Address, **kw) -> Term:
        return cls(identity, TermKind.PROPOSITION, address, **kw)
