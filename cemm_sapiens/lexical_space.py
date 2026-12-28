"""Retractable random-indexing lexical distributional space (stdlib only).

Tokens are represented by sparse random index vectors over context
features (offset-signed neighbour lemmas within a clause). Learned
similarity is graded evidence for operator/referent compatibility; it
is never proof and never enters strict certification by itself.
Counts are exact integers with per-source contributions, so retracting
one source restores prior counts exactly without float drift.
"""
import hashlib
import math
import re
from collections import defaultdict


class LexicalSpace:
    def __init__(self, dim=1024, width=8, window=2):
        if dim < 64 or width < 1 or width >= dim:
            raise ValueError('invalid random-indexing parameters')
        self.dim = int(dim)
        self.width = int(width)
        self.window = int(window)
        self.counts = {}
        self.contributions = {}
        self._cache = {}

    @staticmethod
    def _tokens(text):
        return tuple(t.casefold() for t in re.findall(r'\w+', text, flags=re.UNICODE))

    def _feature_vec(self, key):
        out = {}
        i = 0
        while len(out) < self.width:
            h = hashlib.blake2b(f'{i}:{key}'.encode('utf8'), digest_size=16).digest()
            pos = int.from_bytes(h[:8], 'big') % self.dim
            sign = 1 if h[8] & 1 else -1
            out[pos] = sign
            i += 1
        return out

    def learn(self, source, text, replace=True):
        source = str(source)
        if replace and source in self.contributions:
            self.retract(source)
        contrib = self.contributions.setdefault(source, defaultdict(int))
        for clause in re.split(r'[.\n;!?]+', str(text)):
            toks = self._tokens(clause)
            for i, tok in enumerate(toks):
                lo = max(0, i - self.window)
                hi = min(len(toks), i + self.window + 1)
                for j in range(lo, hi):
                    if j == i:
                        continue
                    feat = f'{j - i}:{toks[j]}'
                    row = self.counts.setdefault(tok, {})
                    row[feat] = row.get(feat, 0) + 1
                    contrib[(tok, feat)] += 1
        self._cache.clear()

    def retract(self, source):
        contrib = self.contributions.pop(str(source), None)
        if contrib is None:
            return False
        for (tok, feat), n in contrib.items():
            row = self.counts.get(tok)
            if row is None:
                continue
            left = row.get(feat, 0) - n
            if left > 0:
                row[feat] = left
            else:
                row.pop(feat, None)
            if not row:
                self.counts.pop(tok, None)
        self._cache.clear()
        return True

    def vector(self, form):
        tok = str(form).casefold()
        if tok in self._cache:
            return self._cache[tok]
        row = self.counts.get(tok)
        if not row:
            vec = {}
        else:
            vec = {}
            for feat, n in row.items():
                for dim, sign in self._feature_vec(feat).items():
                    vec[dim] = vec.get(dim, 0.0) + n * sign
            norm = math.sqrt(sum(v * v for v in vec.values()))
            if norm > 0:
                vec = {d: v / norm for d, v in vec.items() if v != 0.0}
        self._cache[tok] = vec
        return vec

    def similarity(self, a, b):
        va, vb = self.vector(a), self.vector(b)
        if not va or not vb:
            return 0.0
        return sum(v * vb.get(d, 0.0) for d, v in va.items())

    def export(self):
        contributions = {}
        for source in sorted(self.contributions):
            grouped = {}
            for (tok, feat), n in sorted(self.contributions[source].items()):
                grouped.setdefault(tok, []).append([feat, int(n)])
            contributions[source] = grouped
        return {
            'revision': 1,
            'dim': self.dim,
            'width': self.width,
            'window': self.window,
            'counts': {k: [[f, int(n)] for f, n in sorted(row.items())]
                       for k, row in sorted(self.counts.items())},
            'contributions': contributions,
        }

    @classmethod
    def load(cls, data):
        if not isinstance(data, dict) or data.get('revision') != 1:
            raise ValueError('incompatible lexical space')
        model = cls(dim=int(data.get('dim', 1024)), width=int(data.get('width', 8)),
                    window=int(data.get('window', 2)))
        model.counts = {
            str(k): {str(f): int(n) for f, n in row}
            for k, row in (data.get('counts') or {}).items()
        }
        contributions = {}
        for source, grouped in (data.get('contributions') or {}).items():
            contrib = defaultdict(int)
            for tok, items in grouped.items():
                for feat, n in items:
                    contrib[(str(tok), str(feat))] = int(n)
            contributions[str(source)] = contrib
        model.contributions = contributions
        model._cache = {}
        return model
