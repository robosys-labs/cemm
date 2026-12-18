"""Exact box geometry and linear contact windows, without physical response.

The shape family is positive-extent, axis-aligned boxes in 1D, 2D or 3D.
Frames must already agree; this module never invents a frame transform or a
path between observations. Bounds can describe an approximation, but callers
must retain that provenance outside this pure mathematical library.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from .values import LENGTH, TIME, Dimension, Quantity, q

VELOCITY: Dimension = (1, 0, -1)


def _vector(vector: tuple[Quantity, ...], dimension: Dimension,
            rank: int | None = None) -> tuple[Quantity, ...]:
    if not isinstance(vector, tuple) or len(vector) not in (1, 2, 3):
        raise TypeError("vectors require a tuple of one, two or three quantities")
    if rank is not None and len(vector) != rank:
        raise ValueError("vector ranks differ")
    if any(not isinstance(x, Quantity) for x in vector):
        raise TypeError("vector components must be Quantity values")
    if any(x.dimension != dimension for x in vector):
        raise ValueError("vector components have incompatible dimensions")
    return vector


@dataclass(frozen=True, slots=True)
class Vector:
    """A homogeneous, frame-bearing vector with exact dimensional scaling."""

    components: tuple[Quantity, ...]
    frame: str

    def __post_init__(self) -> None:
        if (not isinstance(self.components, tuple)
                or len(self.components) not in (1, 2, 3)):
            raise TypeError("vectors require one, two or three quantity components")
        if not isinstance(self.components[0], Quantity):
            raise TypeError("vector components must be Quantity values")
        _vector(self.components, self.components[0].dimension)
        if not isinstance(self.frame, str) or not self.frame.strip():
            raise ValueError("vector frame must be an explicit nonempty string")

    @property
    def dimension(self) -> Dimension:
        return self.components[0].dimension

    def _same(self, other: Vector) -> Vector:
        if not isinstance(other, Vector):
            raise TypeError("vector addition/subtraction requires another Vector")
        if self.frame != other.frame:
            raise ValueError("unsupported vector operation across coordinate frames")
        _vector(other.components, self.dimension, len(self.components))
        return other

    def __add__(self, other: Vector) -> Vector:
        other = self._same(other)
        return Vector(tuple(a + b for a, b in zip(self.components, other.components)),
                      self.frame)

    def __sub__(self, other: Vector) -> Vector:
        other = self._same(other)
        return Vector(tuple(a - b for a, b in zip(self.components, other.components)),
                      self.frame)

    def __mul__(self, scalar: Quantity) -> Vector:
        if not isinstance(scalar, Quantity):
            raise TypeError("vector scaling requires a Quantity")
        return Vector(tuple(x * scalar for x in self.components), self.frame)

    def __rmul__(self, scalar: Quantity) -> Vector:
        return self * scalar

    def as_dict(self) -> dict:
        return {"components": [x.as_dict() for x in self.components], "frame": self.frame}


@dataclass(frozen=True, slots=True)
class Box:
    low: tuple[Quantity, ...]
    high: tuple[Quantity, ...]
    frame: str

    def __post_init__(self) -> None:
        _vector(self.low, LENGTH)
        _vector(self.high, LENGTH, len(self.low))
        if not isinstance(self.frame, str) or not self.frame.strip():
            raise ValueError("box frame must be an explicit nonempty string")
        if any(lo >= hi for lo, hi in zip(self.low, self.high)):
            raise ValueError("box extents must be strictly positive")

    def as_dict(self) -> dict:
        return {"low": [x.as_dict() for x in self.low],
                "high": [x.as_dict() for x in self.high], "frame": self.frame}


def _compatible(a: Box, b: Box) -> None:
    if not isinstance(a, Box) or not isinstance(b, Box):
        raise TypeError("spatial operands must be Box values")
    if a.frame != b.frame:
        raise ValueError("unsupported comparison across coordinate frames")
    if len(a.low) != len(b.low):
        raise ValueError("box ranks differ")


def relation(a: Box, b: Box) -> str:
    """Classify closed intersection, preserving the boundary/interior distinction."""
    _compatible(a, b)
    margins = [min(ah.value, bh.value) - max(al.value, bl.value)
               for al, ah, bl, bh in zip(a.low, a.high, b.low, b.high)]
    if any(x < 0 for x in margins):
        return "disjoint"
    return "touching" if any(x == 0 for x in margins) else "overlap"


def contains(outer: Box, inner: Box) -> bool:
    """Return non-strict directed containment, including shared boundaries."""
    _compatible(outer, inner)
    return all(ol <= il and ih <= oh for ol, oh, il, ih in
               zip(outer.low, outer.high, inner.low, inner.high))


def translate(box: Box, displacement: tuple[Quantity, ...]) -> Box:
    if not isinstance(box, Box):
        raise TypeError("translation requires a Box")
    _vector(displacement, LENGTH, len(box.low))
    return Box(tuple(x + d for x, d in zip(box.low, displacement)),
               tuple(x + d for x, d in zip(box.high, displacement)), box.frame)


def _duration(duration: Quantity) -> Fraction:
    if not isinstance(duration, Quantity):
        raise TypeError("duration must be a Quantity")
    if duration.dimension != TIME:
        raise ValueError("duration must have time dimension")
    if duration.value < 0:
        raise ValueError("duration must be nonnegative")
    return duration.value


def linear_motion(box: Box, velocity: tuple[Quantity, ...],
                  duration: Quantity) -> Box:
    if not isinstance(box, Box):
        raise TypeError("linear motion requires a Box")
    _vector(velocity, VELOCITY, len(box.low))
    _duration(duration)
    return translate(box, tuple(v * duration for v in velocity))


def contact_window(a: Box, va: tuple[Quantity, ...],
                   b: Box, vb: tuple[Quantity, ...],
                   duration: Quantity) -> tuple[Quantity, Quantity] | None:
    """Closed intersection times relative to the supplied segment start.

Intersect each axis's admissible time interval with [0, duration]. Endpoints
include boundary contact; an isolated tangent therefore returns (t, t).
Initial intersection is reported, not silently corrected. The result describes
the declared uninterrupted linear paths, not paths after a collision response.
"""
    _compatible(a, b)
    _vector(va, VELOCITY, len(a.low))
    _vector(vb, VELOCITY, len(b.low))
    lower, upper = Fraction(0), _duration(duration)
    for al, ah, av, bl, bh, bv in zip(a.low, a.high, va, b.low, b.high, vb):
        relative_speed = av.value - bv.value
        if relative_speed == 0:
            if al.value > bh.value or bl.value > ah.value:
                return None
            continue
        endpoints = ((bl.value - ah.value) / relative_speed,
                     (bh.value - al.value) / relative_speed)
        lower = max(lower, min(endpoints))
        upper = min(upper, max(endpoints))
        if lower > upper:
            return None
    return q(lower, "s"), q(upper, "s")
