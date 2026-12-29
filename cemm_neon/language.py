"""Language description as data.

The reader never branches on a surface form.  Forms, their category/sense
alternatives, constructions and ports all live here and can be replaced by
another language without touching code.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Entry:
    category: str
    concept: str
    weight: float = 1.0
    reference: str = ""

    def __post_init__(self):
        if not self.category or not self.concept:
            raise ValueError("entry requires a category and a concept")
        if self.weight <= 0:
            raise ValueError("entry weight must be positive")
        if self.reference not in ("", "name", "pronoun"):
            raise ValueError("entry reference must be '', 'name' or 'pronoun'")


@dataclass(frozen=True, slots=True)
class Construction:
    """A pattern of native categories with role ports at fixed positions.

    ``predicate`` names the position holding the predicate concept.
    ``wh`` names the port left open by a question construction.
    """

    identity: str
    pattern: tuple[str, ...]
    roles: tuple[tuple[str, int], ...]
    predicate: int | None = None
    wh: str | None = None
    context: str = "actual"
    polarity: int = 1

    def __post_init__(self):
        if not self.identity or not self.pattern:
            raise ValueError("construction requires an identity and pattern")
        if not isinstance(self.context, str) or not self.context:
            raise ValueError("construction context must be nonempty")
        if self.polarity not in (-1, 0, 1):
            raise ValueError("construction polarity must be -1, 0 or 1")
        size = len(self.pattern)
        ports = set()
        for port, position in self.roles:
            if not port or port in ports:
                raise ValueError("construction ports must be distinct and nonempty")
            ports.add(port)
            if not 0 <= position < size:
                raise ValueError("construction role escapes its pattern")
        if self.predicate is not None and not 0 <= self.predicate < size:
            raise ValueError("construction predicate escapes its pattern")
        positions = [position for _, position in self.roles]
        if len(set(positions)) != len(positions):
            raise ValueError("shared role positions need the binder machinery")
        if self.predicate is not None and self.predicate in positions:
            raise ValueError("a predicate position cannot also be a role")
        if self.wh is not None:
            if self.wh not in ports:
                raise ValueError("question port must be a declared role")


@dataclass(frozen=True, slots=True)
class Language:
    categories: tuple[str, ...]
    concepts: tuple[str, ...]
    entries: tuple[tuple[str, tuple[Entry, ...]], ...] = ()
    constructions: tuple[Construction, ...] = ()

    def __post_init__(self):
        if not self.categories or len(set(self.categories)) != len(self.categories):
            raise ValueError("language needs distinct categories")
        if len(set(self.concepts)) != len(self.concepts):
            raise ValueError("language concepts must be distinct")
        for form, rows in self.entries:
            if not form or not rows:
                raise ValueError("lexicon entries need a form and alternatives")
            for entry in rows:
                if entry.category not in self.categories:
                    raise ValueError("entry category is not declared")
        identities = [c.identity for c in self.constructions]
        if len(set(identities)) != len(identities):
            raise ValueError("construction identities must be distinct")

    def entries_for(self, form: str) -> tuple[Entry, ...]:
        for key, rows in self.entries:
            if key == form:
                return rows
        return ()

    def known_categories(self, concept: str) -> frozenset[str]:
        return frozenset(e.category for _, rows in self.entries for e in rows
                         if e.concept == concept)
