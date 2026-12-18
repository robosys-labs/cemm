"""Pure appraisal of explicitly supplied, observer-relative experiences.

This module does not observe a world, admit evidence, infer human emotions, or
deduplicate events. The caller owns observation admission and idempotency.
The affect transform is a declared linear model, not an emotion-label rule.
"""
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from .values import ONE, TIME, Quantity, q


def _quantity(value: Quantity, dimension: tuple, name: str) -> None:
    if not isinstance(value, Quantity):
        raise TypeError(f"{name} must be a Quantity")
    if value.dimension != dimension:
        raise ValueError(f"{name} has incompatible dimensions")


def _ref(value: str, name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a nonempty reference")


@dataclass(frozen=True, slots=True)
class Concern:
    ref: str
    importance: Quantity | None

    def __post_init__(self) -> None:
        _ref(self.ref, "concern")
        if self.importance is not None:
            _quantity(self.importance, ONE, "importance")
            if self.importance.value < 0:
                raise ValueError("importance must be nonnegative")


@dataclass(frozen=True, slots=True)
class ExperiencedChange:
    occurrence_ref: str
    observer_ref: str
    before: Mapping[str, Quantity | None]
    after: Mapping[str, Quantity | None]
    occurred_at: Quantity
    learned_at: Quantity

    def __post_init__(self) -> None:
        _ref(self.occurrence_ref, "occurrence")
        _ref(self.observer_ref, "observer")
        _quantity(self.occurred_at, TIME, "occurrence time")
        _quantity(self.learned_at, TIME, "acquisition time")
        if self.occurred_at.value < 0 or self.learned_at.value < 0:
            raise ValueError("experience times must be nonnegative model times")
        if self.occurred_at.value > self.learned_at.value:
            raise ValueError("experience cannot precede its occurrence")
        for name in ("before", "after"):
            snapshot = dict(getattr(self, name))
            for ref, value in snapshot.items():
                _ref(ref, "satisfaction reference")
                if value is not None:
                    _quantity(value, ONE, "satisfaction")
                    if not 0 <= value.value <= 1:
                        raise ValueError("satisfaction must lie in [0, 1]")
            object.__setattr__(self, name, MappingProxyType(snapshot))


@dataclass(frozen=True, slots=True)
class MissingConcern:
    ref: str
    which: str


@dataclass(frozen=True, slots=True)
class Contribution:
    concern_ref: str
    importance: Quantity | None
    before: Quantity | None
    after: Quantity | None
    weighted: Quantity | None


@dataclass(frozen=True, slots=True)
class Appraisal:
    occurrence_ref: str
    observer_ref: str
    occurred_at: Quantity
    learned_at: Quantity
    contributions: tuple[Contribution, ...]
    missing: tuple[MissingConcern, ...]
    net: Quantity | None


def appraise(change: ExperiencedChange, concerns: tuple[Concern, ...]) -> Appraisal:
    """Retain every gain/loss; unresolved inputs make the total unresolved.

    Missing map entries and explicit None both mean unavailable. Even a
    zero-weight concern retains its missing premises rather than inventing them.
    """
    refs = [concern.ref for concern in concerns]
    if len(set(refs)) != len(refs):
        raise ValueError("duplicate concern reference")
    contributions: list[Contribution] = []
    missing: list[MissingConcern] = []
    net = q(0, "")
    for concern in concerns:
        before = change.before.get(concern.ref)
        after = change.after.get(concern.ref)
        values = (("importance", concern.importance), ("before", before), ("after", after))
        absent = [MissingConcern(concern.ref, name) for name, value in values if value is None]
        missing.extend(absent)
        weighted = None if absent else concern.importance * (after - before)
        contributions.append(Contribution(concern.ref, concern.importance, before, after, weighted))
        if weighted is not None:
            net = net + weighted
    return Appraisal(change.occurrence_ref, change.observer_ref, change.occurred_at,
                     change.learned_at, tuple(contributions), tuple(missing),
                     None if missing else net)


def apply_affect(current: Quantity, appraisal: Appraisal, gain: Quantity) -> Quantity | None:
    """Evaluate the declared dimensionless transform current + gain * net.

    No clamping, named emotion, observation admission, mutation or deduplication
    is implied. An unresolved appraisal produces an unresolved result.
    """
    _quantity(current, ONE, "current affect")
    _quantity(gain, ONE, "gain")
    return None if appraisal.net is None else current + gain * appraisal.net
