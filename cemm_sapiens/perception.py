"""Joint data association over anonymous detections in equally spaced frames.

The filter maintains a beam of whole trajectories, including alternative births
and missed observations. A track key names a possible continuity from a detection
at a particular instant. Only its association with future detections is uncertain.
The observation model is a configurable relative likelihood in sensor units.
Probabilities are conditional on that model and the retained search.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from math import dist, exp, fsum, isfinite, log, sqrt
from typing import Mapping, Sequence


@dataclass(frozen=True, slots=True)
class Detection:
    position: tuple[float, float]
    features: tuple[float, ...] = ()

    def __post_init__(self):
        position, features = tuple(map(float, self.position)), tuple(map(float, self.features))
        if len(position) != 2 or not all(map(isfinite, position + features)):
            raise ValueError("expected two coordinates and finite feature values")
        object.__setattr__(self, "position", position)
        object.__setattr__(self, "features", features)


@dataclass(frozen=True, slots=True)
class Alternative:
    ids: tuple[str, ...]
    probability: float


@dataclass(frozen=True, slots=True)
class _Track:
    last: Detection
    time: int
    velocity: tuple[float, float] | None = None

    def forecast(self, time):
        v = self.velocity or (0., 0.)
        return Detection(tuple(x + (time - self.time) * dx
                               for x, dx in zip(self.last.position, v)), self.last.features)

    def update(self, detection, time):
        dt = time - self.time
        v = tuple((x - old) / dt for x, old in zip(detection.position, self.last.position))
        # A channel may be absent on this frame. Preserve its last measurement.
        f = detection.features + self.last.features[len(detection.features):]
        return _Track(Detection(detection.position, f), time, v)


@dataclass(slots=True)
class _History:
    tracks: dict[str, _Track]
    frames: tuple[tuple[str, ...], ...]
    log_weight: float


def _logsum(scores):
    peak = max(scores, default=-float("inf"))
    if peak == -float("inf"):
        return peak
    return peak + log(fsum(exp(value - peak) for value in scores))


class Tracker:
    """A constant-velocity multi-hypothesis tracker with a fixed smoothing lag.

    motion_noise and feature_noise specify noise scales in the sensor's units.
    birth_weight sets a relative likelihood for a previously unseen trajectory.
    miss_probability penalizes hypotheses that require many unseen tracks.
    Each step advances time by one, even for the empty frame.

    residual is an upper bound on the current frame's discarded probability
    conditional on the incoming beam. Earlier pruning cannot be undone. The
    cumulative survival product used by bind is a conservative search heuristic,
    not a bound on the full unpruned posterior after later observations.
    """

    def __init__(self, *, motion_noise=1., feature_noise=.2, birth_weight=.003,
                 miss_probability=.45, beam=64, max_gap=6, window=16):
        if any(type(n) is not int or n < 1 for n in (beam, window)) or (
                type(max_gap) is not int or max_gap < 0):
            raise ValueError("invalid tracking budget")
        if (not 0 < miss_probability < 1 or
                any(not isfinite(v) or v <= 0 for v in (motion_noise, feature_noise, birth_weight))):
            raise ValueError("invalid likelihood parameters")
        self.motion_noise, self.feature_noise = motion_noise, feature_noise
        self.birth_weight, self.miss_probability = birth_weight, miss_probability
        self.beam, self.max_gap, self.window = beam, max_gap, window
        self.time = 0
        self.residual = 0.
        self.truncated = False
        self.survival = 1.
        self._past_survival = ()
        self._histories = [_History({}, (), 0.)]

    def _similarity(self, detection, expected, spread):
        delta = dist(detection.position, expected.position) / spread
        # Missing trailing channels convey no positive or negative evidence.
        size = min(len(detection.features), len(expected.features))
        extra = dist(detection.features[:size], expected.features[:size]) / self.feature_noise
        return -.5 * (delta * delta + extra * extra)

    def _score(self, track, detection, prediction):
        dt = self.time + 1 - track.time
        spread = self.motion_noise * sqrt(dt)
        if track.velocity is None:
            spread *= 2.
        score = self._similarity(detection, track.forecast(self.time + 1), spread)
        if prediction is not None:
            # A learned expectation is a second possible trajectory. The
            # sensory model can still favor a different track or a new birth.
            score = _logsum((score, self._similarity(detection, prediction, spread))) - log(2.)
        return score - log(dt) + log(1. - self.miss_probability) - log(self.miss_probability)

    def forecasts(self) -> tuple[tuple[float, dict[str, Detection]], ...]:
        """Possible next frames and model weights before the next observation."""
        return tuple((exp(h.log_weight),
                      {key: tr.forecast(self.time + 1) for key, tr in h.tracks.items()})
                     for h in self._histories)

    def step(self, detections: Sequence[Detection], *,
             predicted: Mapping[str, Detection] | None = None) -> tuple[Alternative, ...]:
        """Jointly align detections, returning assignments in original input order.

        Optional forecasts must refer to tracks already in the beam. They
        never allocate identities and never assign them to particular inputs.
        """
        items = tuple(detections)
        expected = dict(predicted or {})
        if any(not isinstance(d, Detection) for d in (*items, *expected.values())):
            raise TypeError("each observation and forecast must be a Detection")
        if any(not any(k in h.tracks for h in self._histories) for k in expected):
            raise ValueError("unknown forecast track")
        # Canonical processing order makes pruning independent of sensor order
        # for distinct input measurements. Ties remain separate detections.
        order = sorted(range(len(items)), key=lambda i: (items[i].position, items[i].features))
        time = self.time + 1
        rows, tails, paths = [], [], []
        for j, history in enumerate(self._histories):
            matrix = []
            for rank, i in enumerate(order):
                row = [(k, self._score(tr, items[i], expected.get(k)))
                       for k, tr in history.tracks.items()]
                row.append((f"@{time:x}.{rank:x}", log(self.birth_weight)))
                matrix.append(row)
            # Relaxing exclusion on unassigned rows gives an upper bound
            # on the sum of all descendants of a pruned prefix.
            tail = [0.] * (len(matrix) + 1)
            for k in reversed(range(len(matrix))):
                tail[k] = tail[k + 1] + _logsum([score for _, score in matrix[k]])
            tails.append(tail)
            rows.append(matrix)
            paths.append((history.log_weight + len(history.tracks) * log(self.miss_probability), j, ()))

        discarded = []
        for k in range(len(order)):
            expanded = [(weight + score, j, prefix + (ident,))
                        for weight, j, prefix in paths
                        for ident, score in rows[j][k] if ident not in prefix and isfinite(score)]
            expanded.sort(key=lambda p: p[0] + tails[p[1]][k + 1], reverse=True)
            if len(expanded) > self.beam:
                discarded.append(_logsum([w + tails[j][k + 1] for w, j, _ in expanded[self.beam:]]))
            paths = expanded[:self.beam]

        norm = _logsum([w for w, _, _ in paths])
        histories = []
        for w, j, prefix in paths:
            history = self._histories[j]
            tracks = {key: tr for key, tr in history.tracks.items() if time - tr.time <= self.max_gap}
            assignment = [""] * len(items)
            for i, key in zip(order, prefix):
                assignment[i] = key
                previous = history.tracks.get(key)
                tracks[key] = (previous.update(items[i], time)
                               if previous else _Track(items[i], time))
            frames = (history.frames + (tuple(assignment),))[-self.window:]
            histories.append(_History(tracks, frames, w - norm))

        self.time, self._histories = time, histories
        self.truncated = bool(discarded)
        self.residual = exp(_logsum(discarded) - _logsum([norm, *discarded]))
        if all(not h.tracks for h in histories):
            self.survival = 1.
        self.survival *= 1. - self.residual
        self._past_survival = (tuple(s * (1. - self.residual)
                                     for s in self._past_survival) + (self.survival,))[-self.window:]
        return self.alternatives()

    def trajectories(self, lag=1):
        """Return correlated assignments across two frames on the retained beam."""
        if type(lag) is not int or not 0 <= lag < len(self._histories[0].frames):
            raise IndexError("outside the retained history")
        weights = defaultdict(float)
        for h in self._histories:
            weights[h.frames[-1-lag], h.frames[-1]] += exp(h.log_weight)
        return tuple((a, b, p) for (a, b), p in weights.items() if p > 0.)

    def alternatives(self, lag=0) -> tuple[Alternative, ...]:
        """Marginalize current history weights over a retained frame's assignments."""
        if type(lag) is not int or not 0 <= lag < len(self._histories[0].frames):
            raise IndexError("outside the retained history")
        weights = defaultdict(float)
        for h in self._histories:
            weights[h.frames[-1 - lag]] += exp(h.log_weight)
        return tuple(Alternative(ids, mass) for ids, mass in
                     sorted(weights.items(), key=lambda x: (-x[1], x[0])))

    def bind(self, index, *, threshold=.9, lag=0) -> str | None:
        """Bind a detection only when its marginal support clears the decision policy."""
        if not .5 < threshold <= 1.:
            raise ValueError("binding requires a strict majority")
        weights = defaultdict(float)
        for alt in self.alternatives(lag):
            if index < 0 or index >= len(alt.ids):
                raise IndexError("invalid detection index")
            weights[alt.ids[index]] += alt.probability
        key = max(weights, key=weights.get)
        return key if weights[key] * self._past_survival[-1 - lag] >= threshold else None


def grid_detections(grid: Sequence[Sequence[float]]) -> tuple[Detection, ...]:
    """Centroids, mean intensity and area for 4-connected foreground regions.

    Zero is background. Touching regions merge and may separate again later.
    Coordinates refer to cell centres indexed from (0, 0).
    """
    values = tuple(tuple(map(float, row)) for row in grid)
    if any(len(row) != len(values[0]) or not all(map(isfinite, row)) for row in values):
        raise ValueError("expected a rectangular finite grid")
    active = {(x, y) for y, row in enumerate(values) for x, value in enumerate(row) if value}
    out = []
    for origin in sorted(active):
        if origin not in active:
            continue
        active.remove(origin)
        region = [origin]
        for x, y in region:
            for cell in ((x + 1, y), (x, y + 1), (x - 1, y), (x, y - 1)):
                if cell in active:
                    region.append(cell)
                    active.remove(cell)
        n = len(region)
        centroid = tuple(fsum(col) / n for col in zip(*region))
        intensity = fsum(values[y][x] for x, y in region) / n
        out.append(Detection(centroid, (intensity, n)))
    return tuple(out)
