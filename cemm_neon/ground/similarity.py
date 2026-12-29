"""Retractable random-indexing similarity over arbitrary learned features.

The space is language-neutral: callers supply feature strings.  Counts are kept
per source so retraction restores the prior state exactly.  Similarity is graded
evidence for proposing an unseen form's concept, never proof.
"""
from __future__ import annotations

import hashlib
from collections import defaultdict
from math import fsum, sqrt

from ..substrate.evidence import owned_by


class SimilaritySpace:
    def __init__(self, dim: int = 1024, width: int = 8):
        if dim < 64 or not 1 <= width < dim:
            raise ValueError("invalid random-indexing parameters")
        self.dim = int(dim)
        self.width = int(width)
        self.counts: dict[str, dict[str, int]] = {}
        self.contributions: dict[str, dict[str, dict[str, int]]] = {}
        self._vectors: dict[str, dict[int, float]] = {}

    def _index(self, feature: str) -> dict[int, int]:
        out = {}
        i = 0
        while len(out) < self.width:
            digest = hashlib.blake2b(f"{i}:{feature}".encode("utf8"),
                                    digest_size=16).digest()
            position = int.from_bytes(digest[:8], "big") % self.dim
            sign = 1 if digest[8] & 1 else -1
            out[position] = sign
            i += 1
        return out

    def learn(self, source: str, key: str, features) -> None:
        if not isinstance(source, str) or not source:
            raise ValueError("similarity learning requires a source")
        if not isinstance(key, str) or not key:
            raise ValueError("similarity learning requires a key")
        row = defaultdict(int)
        for feature in features:
            if not isinstance(feature, str) or not feature:
                raise ValueError("similarity features must be strings")
            row[feature] += 1
        previous = self.contributions.setdefault(source, {}).get(key, {})
        counts = self.counts.setdefault(key, {})
        for feature, n in previous.items():
            left = counts.get(feature, 0) - n
            if left > 0:
                counts[feature] = left
            else:
                counts.pop(feature, None)
        for feature, n in row.items():
            counts[feature] = counts.get(feature, 0) + n
        if not counts:
            self.counts.pop(key, None)
        self.contributions[source][key] = dict(row)
        self._vectors.clear()

    def retract(self, source: str) -> bool:
        owners = [k for k in self.contributions if owned_by(k, source)]
        if not owners:
            return False
        for owner in owners:
            rows = self.contributions.pop(owner)
            for key, features in rows.items():
                counts = self.counts.get(key)
                if counts is None:
                    continue
                for feature, n in features.items():
                    left = counts.get(feature, 0) - n
                    if left > 0:
                        counts[feature] = left
                    else:
                        counts.pop(feature, None)
                if not counts:
                    self.counts.pop(key, None)
        self._vectors.clear()
        return True

    def vector(self, key: str) -> dict[int, float]:
        if key in self._vectors:
            return self._vectors[key]
        row = self.counts.get(key, {})
        out = defaultdict(float)
        for feature, n in row.items():
            for position, sign in self._index(feature).items():
                out[position] += n * sign
        norm = sqrt(fsum(v * v for v in out.values()))
        vector = {k: v / norm for k, v in out.items() if v} if norm else {}
        self._vectors[key] = vector
        return vector

    def similarity(self, a: str, b: str) -> float:
        va, vb = self.vector(a), self.vector(b)
        if not va or not vb:
            return 0.0
        return fsum(value * vb.get(position, 0.0)
                    for position, value in va.items())
