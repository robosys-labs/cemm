"""Normalized sparse distributions over native values."""
from __future__ import annotations

from dataclasses import dataclass
from math import exp, fsum, log

TOLERANCE = 1e-9


@dataclass(frozen=True, slots=True)
class Distribution:
    """A normalized mass function.  It is a ranking signal, not a probability
    of factual correctness unless independently calibrated."""

    rows: tuple[tuple[object, float], ...] = ()

    def __post_init__(self):
        seen = set()
        total = 0.0
        for value, mass in self.rows:
            try:
                hash(value)
            except TypeError as exc:
                raise ValueError("distribution values must be hashable") from exc
            if value in seen:
                raise ValueError("duplicate distribution value")
            seen.add(value)
            if not isinstance(mass, (int, float)) or isinstance(mass, bool):
                raise ValueError("distribution masses must be numbers")
            if not 0.0 <= float(mass) <= 1.0:
                raise ValueError("distribution mass outside [0, 1]")
            total += float(mass)
        if self.rows and abs(total - 1.0) > TOLERANCE:
            raise ValueError("distribution must be normalized")

    @classmethod
    def from_log_weights(cls, rows) -> "Distribution":
        items = [(value, float(weight)) for value, weight in rows]
        finite = [(v, w) for v, w in items if w != -float("inf")]
        if not finite:
            return cls(())
        peak = max(w for _, w in finite)
        masses = [(v, exp(w - peak)) for v, w in finite]
        total = fsum(m for _, m in masses)
        return cls(tuple(sorted(((v, m / total) for v, m in masses),
                                key=lambda row: (-row[1], repr(row[0])))))

    @classmethod
    def uniform(cls, values) -> "Distribution":
        values = tuple(dict.fromkeys(values))
        if not values:
            return cls(())
        mass = 1.0 / len(values)
        return cls(tuple((v, mass) for v in values))

    def __getitem__(self, value) -> float:
        return dict(self.rows).get(value, 0.0)

    def __bool__(self) -> bool:
        return bool(self.rows)

    def top(self, n: int | None = None) -> tuple[tuple[object, float], ...]:
        return self.rows if n is None else self.rows[:n]

    def map(self):
        """Unique highest-mass value, or ``None`` on a tie or empty mass."""
        if not self.rows:
            return None
        best = self.rows[0][1]
        leaders = [v for v, p in self.rows if abs(p - best) <= TOLERANCE]
        return leaders[0] if len(leaders) == 1 else None

    def support(self) -> float:
        return self.rows[0][1] if self.rows else 0.0

    def entropy(self) -> float:
        total = 0.0
        for _, mass in self.rows:
            if mass > 0:
                total -= mass * log(mass)
        return total
