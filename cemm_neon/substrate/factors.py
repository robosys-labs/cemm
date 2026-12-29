"""Factors: the only interface between a mechanism and meaning.

A mechanism never writes meaning.  It proposes a factor: a relation over graph
variables with a sparse potential.  The solver is the only consumer that turns
factors into interpretations.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import inf, isnan

from .address import Address

ACTIVE = "active"
RETRACTED = "retracted"
CONTRADICTED = "contradicted"
STATUSES = (ACTIVE, RETRACTED, CONTRADICTED)


def _validate_weight(weight: float) -> float:
    value = float(weight)
    if isnan(value) or value == inf:
        raise ValueError("potential weights must be finite or -inf")
    return value


@dataclass(frozen=True, slots=True)
class Potential:
    """A sparse table or a function over assignments to ``variables``.

    Rows are keyed by a tuple of values in the same order as ``variables``.
    ``default`` applies to unlisted assignments, normally ``-inf`` (hard mask).
    A function potential declares the domains it needs for enumeration; it is
    used for relational constraints whose complement is too large to tabulate.
    """

    variables: tuple[str, ...]
    rows: tuple[tuple[tuple[object, ...], float], ...] = ()
    default: float = -inf
    function: object = field(default=None, compare=False, hash=False)
    domains: tuple[tuple[object, ...], ...] = ()
    _table: dict = field(init=False, repr=False, compare=False, hash=False)

    def __post_init__(self):
        if not self.variables or len(set(self.variables)) != len(self.variables):
            raise ValueError("potential variables must be distinct and nonempty")
        if any(not isinstance(v, str) or not v for v in self.variables):
            raise ValueError("potential variable names must be nonempty strings")
        if self.function is not None:
            if not callable(self.function):
                raise ValueError("potential function must be callable")
            if self.rows:
                raise ValueError("a function potential cannot also carry rows")
            if self.domains and len(self.domains) != len(self.variables):
                raise ValueError("declared domains must match variables")
            for domain in self.domains:
                for value in domain:
                    try:
                        hash(value)
                    except TypeError as exc:
                        raise ValueError("domain values must be hashable") from exc
            object.__setattr__(self, "_table", {})
            return
        table = {}
        for values, weight in self.rows:
            values = tuple(values)
            if len(values) != len(self.variables):
                raise ValueError("potential row width does not match variables")
            if values in table:
                raise ValueError("duplicate potential row")
            for value in values:
                try:
                    hash(value)
                except TypeError as exc:
                    raise ValueError("potential values must be hashable") from exc
            table[values] = _validate_weight(weight)
        object.__setattr__(self, "_table", table)
        object.__setattr__(self, "default", _validate_weight(self.default))

    def log_weight(self, values) -> float:
        values = tuple(values)
        if len(values) != len(self.variables):
            raise ValueError("assignment width does not match variables")
        if self.function is not None:
            return _validate_weight(self.function(values))
        return self._table.get(values, self.default)

    def table(self) -> dict[tuple[object, ...], float]:
        if self.function is not None:
            raise ValueError("function potential has no table")
        return dict(self._table)

    def domain(self, index: int) -> tuple[object, ...]:
        if self.domains and self.domains[index]:
            return tuple(self.domains[index])
        values = {row[0][index] for row in self.rows}
        return tuple(sorted(values, key=repr))

    def restricted(self, name: str, value) -> "Potential":
        """Project this potential after observing one variable."""
        if name not in self.variables:
            return self
        index = self.variables.index(name)
        remaining = tuple(v for i, v in enumerate(self.variables) if i != index)
        rows = {}
        for values, weight in self.rows:
            if values[index] != value:
                continue
            key = tuple(v for i, v in enumerate(values) if i != index)
            rows[key] = max(rows.get(key, -inf), weight)
        return Potential(remaining, tuple(rows.items()), self.default)


@dataclass(frozen=True, slots=True)
class Factor:
    identity: str
    kind: str
    potential: Potential
    evidence: frozenset[str] = frozenset()
    dependencies: frozenset[Address] = frozenset()
    status: str = ACTIVE

    def __post_init__(self):
        if not isinstance(self.identity, str) or not self.identity:
            raise ValueError("factor requires an identity")
        if not isinstance(self.kind, str) or not self.kind:
            raise ValueError("factor requires a kind")
        if not isinstance(self.potential, Potential):
            raise ValueError("factor requires a Potential")
        if self.status not in STATUSES:
            raise ValueError("unknown factor status")
        if any(not isinstance(x, str) or not x for x in self.evidence):
            raise ValueError("factor evidence must be ids")
        if any(not isinstance(x, Address) for x in self.dependencies):
            raise ValueError("factor dependencies must be Address values")

    @property
    def variables(self) -> tuple[str, ...]:
        return self.potential.variables

    def active(self, ledger=None) -> bool:
        if self.status != ACTIVE:
            return False
        if ledger is None:
            return True
        return all(ledger.active(x) for x in self.evidence)
