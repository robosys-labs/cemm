"""Immutable source-owned occurrence addresses.

An address identifies an observation, never a participant.  Two identical
names can denote different people, and two different expressions can denote the
same person; only the address is guaranteed unique.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Address:
    document: str
    revision: int
    unit: int
    start: int
    end: int
    scope: tuple[str, ...] = ()
    path: tuple[str, ...] = ()

    def __post_init__(self):
        if not isinstance(self.document, str) or not self.document:
            raise ValueError("address requires a document")
        for name in ("revision", "unit", "start", "end"):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ValueError(f"address {name} must be a nonnegative integer")
        if self.end < self.start:
            raise ValueError("address end precedes start")
        for part in self.scope + self.path:
            if not isinstance(part, str) or not part:
                raise ValueError("address coordinates must be nonempty strings")

    def child(self, *path: str) -> Address:
        """A derived occurrence under this address."""
        return Address(self.document, self.revision, self.unit, self.start,
                       self.end, self.scope, self.path + tuple(path))

    def scoped(self, *scope: str) -> Address:
        """The same occurrence inside an additional context scope."""
        return Address(self.document, self.revision, self.unit, self.start,
                       self.end, self.scope + tuple(scope), self.path)

    def span(self, start: int, end: int) -> Address:
        """A sub-span of this occurrence in the same scope and path."""
        if start < self.start or end > self.end:
            raise ValueError("sub-span escapes its owner")
        return Address(self.document, self.revision, self.unit, start, end,
                       self.scope, self.path)

    def __str__(self) -> str:
        scope = "/" + "/".join(self.scope) if self.scope else ""
        path = ":" + "/".join(self.path) if self.path else ""
        return (f"{self.document}@{self.revision}#{self.unit}"
                f"[{self.start}:{self.end}]{scope}{path}")
