"""The atomic unit of grounding: one form occurrence and its facet beliefs.

Facet names are identifiers of the native algebra, never surface forms.  The
``form`` field carries a surface string as data; no code branches on it.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..substrate.address import Address
from .distribution import Distribution

CATEGORY = "category"
CONCEPT = "concept"
SIGNATURE = "signature"
REPRESENTATION = "representation"
ASPECT = "aspect"
FORCE = "force"
MORPH = "morph"

FACETS = (CATEGORY, CONCEPT, SIGNATURE, REPRESENTATION, ASPECT, FORCE, MORPH)


@dataclass(frozen=True, slots=True)
class Atom:
    address: Address
    form: str
    facets: tuple[tuple[str, Distribution], ...] = ()
    evidence: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self):
        if not isinstance(self.address, Address):
            raise ValueError("atom requires an Address")
        if not isinstance(self.form, str) or not self.form:
            raise ValueError("atom requires a form string")
        seen = set()
        for name, distribution in self.facets:
            if name not in FACETS:
                raise ValueError(f"unknown facet {name!r}")
            if name in seen:
                raise ValueError("duplicate facet")
            seen.add(name)
            if not isinstance(distribution, Distribution):
                raise ValueError("facet values must be Distributions")
        if any(not isinstance(x, str) or not x for x in self.evidence):
            raise ValueError("atom evidence must be ids")

    def facet(self, name: str) -> Distribution:
        return dict(self.facets).get(name, Distribution())

    def __getitem__(self, name: str) -> Distribution:
        return self.facet(name)
