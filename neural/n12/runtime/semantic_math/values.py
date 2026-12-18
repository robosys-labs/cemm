"""Exact rational quantities for the native semantic reference profile.

Dimensions are exponent triples (length, mass, time). Values are stored in SI
units. Float inputs are deliberately unsupported: precision loss must never be
silently promoted into an exact semantic assertion.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from numbers import Number
from typing import TypeAlias

Dimension: TypeAlias = tuple[int, int, int]
ONE: Dimension = (0, 0, 0)
LENGTH: Dimension = (1, 0, 0)
MASS: Dimension = (0, 1, 0)
TIME: Dimension = (0, 0, 1)


def _exact(value: Fraction | int | str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (Fraction, int, str)):
        raise TypeError("exact values require Fraction, int or a rational string")
    return Fraction(value)


def _dimension(value: Dimension) -> Dimension:
    if (not isinstance(value, tuple) or len(value) != 3
            or any(isinstance(x, bool) or not isinstance(x, int) for x in value)):
        raise TypeError("dimension requires three integer exponents")
    return value


@dataclass(frozen=True, slots=True, eq=False)
class Quantity:
    """An immutable SI quantity with explicitly checked dimensional arithmetic."""

    value: Fraction | int | str
    dimension: Dimension = ONE

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", _exact(self.value))
        object.__setattr__(self, "dimension", _dimension(self.dimension))

    def _same(self, other: Quantity) -> Quantity:
        if not isinstance(other, Quantity):
            raise TypeError("operation requires another Quantity")
        if self.dimension != other.dimension:
            raise ValueError("incompatible quantity dimensions")
        return other

    @staticmethod
    def _factor(other: Quantity | Fraction | int) -> Quantity:
        if isinstance(other, Quantity):
            return other
        if isinstance(other, bool) or not isinstance(other, (Fraction, int)):
            raise TypeError("scaling requires a Quantity, Fraction or int")
        return Quantity(other)

    def __add__(self, other: Quantity) -> Quantity:
        return Quantity(self.value + self._same(other).value, self.dimension)

    def __sub__(self, other: Quantity) -> Quantity:
        return Quantity(self.value - self._same(other).value, self.dimension)

    def __neg__(self) -> Quantity:
        return Quantity(-self.value, self.dimension)

    def __abs__(self) -> Quantity:
        return Quantity(abs(self.value), self.dimension)

    def __mul__(self, other: Quantity | Fraction | int) -> Quantity:
        # Permit typed nonnumeric operands (for example Vector) to implement
        # reverse multiplication. Numeric operands still pass exact checks.
        if not isinstance(other, (Quantity, Number)):
            return NotImplemented
        other = self._factor(other)
        dims = tuple(a + b for a, b in zip(self.dimension, other.dimension))
        return Quantity(self.value * other.value, dims)

    def __rmul__(self, other: Quantity | Fraction | int) -> Quantity:
        return self * other

    def __truediv__(self, other: Quantity | Fraction | int) -> Quantity:
        other = self._factor(other)
        dims = tuple(a - b for a, b in zip(self.dimension, other.dimension))
        return Quantity(self.value / other.value, dims)

    def __rtruediv__(self, other: Quantity | Fraction | int) -> Quantity:
        return self._factor(other) / self

    def __pow__(self, exponent: int) -> Quantity:
        if isinstance(exponent, bool) or not isinstance(exponent, int):
            raise TypeError("quantity exponents must be integers")
        return Quantity(self.value ** exponent,
                        tuple(x * exponent for x in self.dimension))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Quantity):
            return NotImplemented
        return self.value == self._same(other).value

    def __lt__(self, other: Quantity) -> bool:
        return self.value < self._same(other).value

    def __le__(self, other: Quantity) -> bool:
        return self.value <= self._same(other).value

    def __gt__(self, other: Quantity) -> bool:
        return self.value > self._same(other).value

    def __ge__(self, other: Quantity) -> bool:
        return self.value >= self._same(other).value

    def __hash__(self) -> int:
        return hash((self.value, self.dimension))

    def as_dict(self) -> dict:
        return {"value": str(self.value), "dimension": list(self.dimension)}


# Conversion factors are exact fractions of their canonical SI units.
_UNITS: dict[str, tuple[Fraction, Dimension]] = {
    "": (Fraction(1), ONE),
    "m": (Fraction(1), LENGTH),
    "cm": (Fraction(1, 100), LENGTH),
    "mm": (Fraction(1, 1000), LENGTH),
    "s": (Fraction(1), TIME),
    "ms": (Fraction(1, 1000), TIME),
    "kg": (Fraction(1), MASS),
    "g": (Fraction(1, 1000), MASS),
    "m/s": (Fraction(1), (1, 0, -1)),
    "m3": (Fraction(1), (3, 0, 0)),
    "L": (Fraction(1, 1000), (3, 0, 0)),
    "ml": (Fraction(1, 1000000), (3, 0, 0)),
    "J": (Fraction(1), (2, 1, -2)),
}


def q(value: Fraction | int | str, unit: str = "") -> Quantity:
    """Construct a quantity using one of the declared exact unit conversions."""
    if not isinstance(unit, str):
        raise TypeError("unit must be a string")
    if unit not in _UNITS:
        raise ValueError(f"unsupported unit: {unit!r}")
    factor, dimension = _UNITS[unit]
    return Quantity(_exact(value) * factor, dimension)
