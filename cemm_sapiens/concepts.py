"""Online prototype induction over anonymous unary and pair measurements.

The input is one possible joint assignment of visible detections to tracks.
Coordinates must share a frame and feature channels must have comparable
scales.  Geometry supplies measurements, while observations supply the
prototype inventory.  Counts measure exposure, including repeated views.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import blake2s
from math import dist, exp, hypot, isfinite, sqrt


Vector = tuple[float, ...]
Family = tuple[int, ...]


@dataclass(frozen=True, slots=True)
class Prototype:
    id: str
    family: Family
    mean: Vector
    count: int = 1
    _m2: float = field(default=0.0, repr=False)

    @property
    def arity(self) -> int:
        return self.family[0]

    @property
    def spread(self) -> float:
        """Pooled standard deviation per measured dimension."""
        return sqrt(self._m2 / (max(1, self.count - 1) * len(self.mean)))

    def update(self, sample: Vector) -> Prototype:
        n = self.count + 1
        delta = tuple(x - m for x, m in zip(sample, self.mean))
        mean = tuple(m + d / n for m, d in zip(self.mean, delta))
        m2 = self._m2 + sum(d * d for d in delta) * (self.count / n)
        return Prototype(self.id, self.family, mean, n, m2)


@dataclass(frozen=True, slots=True)
class Membership:
    """Relative similarity over learned prototypes and a novelty alternative."""

    family: Family
    arguments: tuple[str, ...]
    candidates: tuple[tuple[str, float], ...]
    novelty: float


def _vector(values) -> Vector:
    result = tuple(float(x) for x in values)
    if any(not isfinite(x) for x in result):
        raise ValueError("non-finite measurement")
    # Give signed zero the same stable handle on every input device.
    return tuple(x or 0. for x in result)


class Concepts:
    """Incremental clustering with bounded adaptation of the noise radius.

    Families carry the arity, a numeric channel index, and where applicable
    an axis or vector length.  Unary channels 0 and 1 measure features and
    feature conjunctions. Pair channels 0, 1, 2 and 3 measure signed offsets,
    distance, axis order within resolution, and unit direction. Offsets are
    always the first argument minus the second. No absolute location,
    persistent sensor ID or linguistic labels are used to fit a prototype.
    """

    def __init__(self, *, feature_radius: float = .25,
                 spatial_radius: float = .5, direction_radius: float = .25):
        radii = _vector((feature_radius, spatial_radius, direction_radius))
        if min(radii) <= 0:
            raise ValueError("radii must be positive")
        self.feature_radius, self.spatial_radius, self.direction_radius = radii
        self._groups: dict[Family, dict[str, Prototype]] = {}

    @property
    def prototypes(self) -> dict[str, Prototype]:
        return {key: p for group in self._groups.values()
                for key, p in group.items()}

    def export(self):
        rows=[]
        for family,group in self._groups.items():
            for p in group.values():
                rows.append([list(family),p.id,list(p.mean),p.count,p._m2])
        return {'revision':1,'radii':[self.feature_radius,self.spatial_radius,
                self.direction_radius],'prototypes':rows}

    @classmethod
    def load(cls,payload):
        if payload.get('revision')!=1:
            raise ValueError('incompatible concept memory')
        model=cls(feature_radius=payload['radii'][0],
                  spatial_radius=payload['radii'][1],
                  direction_radius=payload['radii'][2])
        for family,key,mean,count,m2 in payload.get('prototypes',()):
            family=tuple(int(x) for x in family)
            p=Prototype(str(key),family,_vector(mean),int(count),float(m2))
            if p.count<1 or p._m2<0 or key in model.prototypes:
                raise ValueError('invalid concept prototype')
            model._groups.setdefault(family,{})[key]=p
        return model

    def _samples(self, detections, ids):
        rows = tuple((_vector(d.position), _vector(d.features))
                     for d in detections)
        ids = tuple(ids)
        if (len(rows) != len(ids) or any(not isinstance(k, str) or not k for k in ids)
                or len(set(ids)) != len(ids)):
            raise ValueError("expected one distinct track per detection")
        if rows and (not rows[0][0] or any(len(x) != len(rows[0][0])
                                           for x, _ in rows)):
            raise ValueError("one common coordinate frame required")
        for i, (point, features) in enumerate(rows):
            for axis, value in enumerate(features):
                yield (1, 0, axis), (value,), (ids[i],), self.feature_radius
            if len(features) > 1:
                yield (1, 1, len(features)), features, (ids[i],), self.feature_radius
            for j, (target, _) in enumerate(rows):
                if i == j:
                    continue
                args = (ids[i], ids[j])
                delta = _vector(a - b for a, b in zip(point, target))
                length = hypot(*delta)
                if not isfinite(length):
                    raise ValueError("coordinate distance out of range")
                for k, offset in enumerate(delta):
                    yield (2, 0, k), (offset,), args, self.spatial_radius
                    order = float((offset > self.spatial_radius)
                                  - (offset < -self.spatial_radius))
                    yield (2, 2, k), (order,), args, self.direction_radius
                yield (2, 1), (length,), args, self.spatial_radius
                if length > self.spatial_radius:
                    direction = tuple(x / length for x in delta)
                    yield (2, 3, len(delta)), direction, args, self.direction_radius

    def _near(self, family, value, radius):
        # Three standard deviations at the boundary, capped to keep a
        # noisy cluster from absorbing arbitrary new measurements.
        scale = sqrt(len(value))
        for p in self._groups.get(family, {}).values():
            width = max(radius, min(2 * radius, 3 * p.spread))
            d = dist(value, p.mean) / (scale * width)
            if d <= 1:
                yield d, p.id

    def _observe(self, family, value, radius):
        group = self._groups.setdefault(family, {})
        nearby = sorted(self._near(family, value, radius))
        if not nearby:
            # The founding measurement fixes the handle as its mean moves.
            seed = repr((family, value)).encode("ascii")
            key = "φ" + blake2s(seed, digest_size=12).hexdigest()
            # Drift may leave the founding measurement outside its radius.
            while key in group:
                key += "+"
            group[key] = Prototype(key, family, value)
        elif len(nearby) == 1 or nearby[1][0] - nearby[0][0] > 1e-9:
            key = nearby[0][1]
            group[key] = group[key].update(value)

    def _score(self, samples):
        for family, value, args, radius in samples:
            weights = tuple((key, exp(-4.5 * d * d))
                            for d, key in sorted(self._near(family, value, radius)))
            prior = exp(-4.5)
            mass = prior + sum(w for _, w in weights)
            yield Membership(family, args, tuple((key, w / mass)
                                                for key, w in weights),
                             prior / mass)

    def memberships(self, detections, ids) -> tuple[Membership, ...]:
        """Read-only alternatives. Scores are kernel masses, not calibrated."""
        return tuple(self._score(self._samples(detections, ids)))

    def describe(self, detections, ids, *, learn=True) -> frozenset[tuple[str, ...]]:
        """Project unambiguous measurements only, optionally learning first.

        Sort by channel and raw measurement before fitting so input order and
        track names cannot determine which cluster a sensor value creates.
        Missing views provide no evidence of a negative fact.
        """
        samples = tuple(self._samples(detections, ids))
        if learn:
            for family, value, _, radius in sorted(samples, key=lambda s: s[:2]):
                self._observe(family, value, radius)
        facts = set()
        for row in self._score(samples):
            if row.candidates:
                key, mass = row.candidates[0]
                if mass > .5 + 1e-9:
                    facts.add((key, *row.arguments))
        return frozenset(facts)
