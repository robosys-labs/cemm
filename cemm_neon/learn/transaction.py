"""One learning transaction: prior, observation, posterior and credit."""
from __future__ import annotations

from dataclasses import dataclass

from ..substrate.address import Address


def total_variation(a, b) -> float:
    labels = {value for value, _ in a.rows} | {value for value, _ in b.rows}
    return 0.5 * sum(abs(a[value] - b[value]) for value in labels)


@dataclass(frozen=True, slots=True)
class LearningTransaction:
    source: str
    prior: tuple[tuple[str, float], ...]
    observation: tuple[tuple[str, float], ...]
    posterior: tuple[tuple[str, float], ...]
    prediction_error: float
    credit: tuple[tuple[str, float], ...] = ()
    addresses: frozenset[Address] = frozenset()

    def __post_init__(self):
        if not isinstance(self.source, str) or not self.source:
            raise ValueError("learning transaction requires a source")
        for name in ("prior", "observation", "posterior"):
            rows = getattr(self, name)
            for label, mass in rows:
                if not isinstance(label, str) or not label:
                    raise ValueError(f"{name} labels must be strings")
                if not 0.0 <= float(mass) <= 1.0:
                    raise ValueError(f"{name} mass outside [0, 1]")
        if not 0.0 <= float(self.prediction_error) <= 1.0:
            raise ValueError("prediction error outside [0, 1]")
        if any(not isinstance(a, Address) for a in self.addresses):
            raise ValueError("transaction addresses must be Address values")

    @classmethod
    def build(cls, source: str, prior, observation, posterior, credit=(),
              addresses=()) -> "LearningTransaction":
        return cls(source, prior.rows, observation.rows, posterior.rows,
                   total_variation(prior, posterior), tuple(credit),
                   frozenset(addresses))
