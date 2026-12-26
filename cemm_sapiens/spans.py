"""Source-anchored proposals from learned sparse ranking weights.

The training API accepts demonstrations (passage, utterance, response[, peers]).
Optional peer responses estimate a class prior across *training* utterances.
None are requested during inference. No text match may directly assert a fact.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
import json
from math import log, log1p, sqrt
from pathlib import Path
from random import Random
import re

_LEXICON=None
def _lexicon():
    global _LEXICON
    if _LEXICON is None:
        from .construction import Lexicon
        _LEXICON=Lexicon.default()
    return _LEXICON


@dataclass(frozen=True, slots=True)
class SpanProposal:
    value: str
    start: int
    end: int
    score: float


def _tokens(text):
    return tuple(word.casefold() for word in re.findall(r"\w+", text))


def _keys(q):
    # Adjacent surface units, without assuming a fixed set of interrogatives.
    return tuple(dict.fromkeys((*q, *(a + " " + b for a, b in zip(q, q[1:])))))


def _align(words, target, width):
    """Find all best lexical alignments. Weak labels require majority overlap."""
    if not target:
        return [], 0.
    valid = Counter(target)
    best, matches = 0., []
    for i, word in enumerate(words):
        if word not in valid:
            continue
        count, found = 0, Counter()
        for k in range(i, min(len(words), i + width)):
            tok = words[k]
            found[tok] += 1
            if found[tok] > valid[tok]:
                continue
            count += 1
            j = k + 1
            quality = 2 * count / (j - i + len(target))
            if quality > best:
                best, matches = quality, []
            if quality == best:
                matches.append((i, j))
    return (matches, best) if best >= .60 else ([], 0.)


def _dot(weights, vector):
    return sum(weights.get(k, 0.) * v for k, v in vector.items())


def _learn(samples, epochs):
    """Averaged passive-aggressive updates with the hardest competing span."""
    w = defaultdict(float)
    totals = defaultdict(float)
    times = defaultdict(int)
    step = 0
    rng = Random(41)
    for _ in range(epochs):
        rng.shuffle(samples)
        for positive, negatives, quality in samples:
            step += 1
            score, rival = max(((_dot(w, v), v) for v in negatives), key=lambda x: x[0])
            error = 1. + score - _dot(w, positive)
            if error <= 0:
                continue
            delta = positive.copy()
            for key, value in rival.items():
                delta[key] = delta.get(key, 0.) - value
            scale = quality * quality * min(.12, error / (sum(x*x for x in delta.values()) + 1e-9))
            for k, v in delta.items():
                if v:
                    totals[k] += w[k] * (step - times[k])
                    times[k] = step
                    w[k] += scale * v
    return {k: (totals[k] + (step + 1 - times[k]) * v) / step for k, v in w.items()}


class _Passage:
    def __init__(self, text):
        self.spans = [m.span() for m in re.finditer(r"\w+", text)]
        self.raw = [text[s:e] for s, e in self.spans]
        self.words = tuple(w.casefold() for w in self.raw)
        self.counts = Counter(self.words)
        self.segments = []
        start = 0
        for i, (_, end) in enumerate(self.spans):
            if i + 1 == len(self.spans) or re.search(
                    r"[.!?…。！？\r\n]", text[end:self.spans[i + 1][0]]):
                self.segments.append((start, i + 1))
                start = i + 1


class Spans:
    """Portable learned response-span memory. An empty memory returns no spans."""

    def __init__(self, width=6):
        if type(width) is not int or width < 1:
            raise ValueError("positive span width required")
        self.width = width
        self.documents = 0
        self.df = Counter()
        self.associations = {}
        self.weights = {}
        self.diagnostics = {}

    def _vectors(self, p, q, excluded=(), insert=()):
        words, n = p.words, len(p.words)
        cues = _keys(q)
        freq = self.df
        # Conditional evidence from recurring utterance fragments. Subtract
        # the entire current training item's contribution to avoid self credit.
        contexts = [self.associations[c] for c in cues if c in self.associations]
        ev = {w: log1p(max((d.get(w, 0) - int(w in excluded) for d in contexts), default=0)
                       / sqrt(1 + freq[w])) for w in p.counts}
        idf = {w: log((self.documents + 2) / (1 + freq[w])) for w in q}
        scale = max(sum(idf.values()), .001)
        prefixes = {w[:4] for w in q if len(w) >= 4}
        similar = [idf.get(w, 0.) / scale for w in words]
        echo = [int(w in idf) for w in words]
        stem = [int(len(w) >= 4 and w[:4] in prefixes and w not in idf) for w in words]
        prior = [ev[w] for w in words]
        # Proper-name evidence comes from this language's chunker flags,
        # not from a capitalization test on the raw spelling.
        _lex=_lexicon()
        upper = [int(_lex.proper_surface(w)) for w in p.raw]
        numeric = [int(w.isnumeric()) for w in words]
        rarity = [log((self.documents + 2) / (1 + freq[w])) / log(self.documents + 2)
                  for w in words]
        repeat = [log1p(p.counts[w]) for w in words]
        heads = tuple(dict.fromkeys((q[0], " ".join(q[:2]), q[-1])))

        def side(idx, step):
            values = []
            for k in range(10):
                j = idx + step*k
                if not 0 <= j < n:
                    break
                values.append(similar[j] / (k + 1))
            return sum(values)

        left = [side(i - 1, -1) for i in range(n)]
        right = [side(i + 1, 1) for i in range(n)]
        spans = {}
        priorities = []
        for a, b in p.segments:
            overlap = sum(idf.get(w, 0.) for w in sorted(set(words[a:b]))) / scale
            coverage = sum(stem[a:b]) / len(q)
            for i in range(a, b):
                spans[i] = (a, b, overlap, coverage)
                priorities.append((overlap + left[i] + right[i] + prior[i] + stem[i], i))
        # Keep sentence-local alternatives around promising measurements.
        # Every occurrence remains eligible for the singleton case.
        anchors = set()
        for _, k in sorted(priorities, reverse=True)[:25]:
            anchors.update((k-2, k-1, k, k+1))
        anchors.update(i for i, j in insert)

        for i, w in enumerate(words):
            a, b, overlap, coverage = spans[i]
            end = min(b, i + (self.width if i in anchors else 1))
            for j in range(i+1, end+1):
                f = j - i
                last = j - 1
                l = i - 1
                before = words[l] if i > a else ""
                after = words[j] if j < b else ""
                value = words[last]
                title = max(upper[i:j])
                cap = int(any(upper[max(a+1, i):j]))
                copies = sum(echo[i:j])
                numbers = max(numeric[i:j])
                prior_max = max(prior[i:j])
                basic = {
                    "width": f / 3., "singular": int(f == 1),
                    "start": int(a == i), "end": int(b == j),
                    "title": title, "cap": cap, "number": numbers,
                    "echo": copies / f, "freq": max(repeat[i:j]),
                    "rare": max(rarity[i:j]), "assoc": prior_max,
                    "left": left[i], "right": right[last],
                    "lq": int(before in idf), "rq": int(after in idf),
                    "time": i/n,
                }
                vector = dict(basic)
                vector.update({
                    "len/" + str(f): 1., "segment": overlap,
                    "local": overlap / sqrt(b-a), "partial": coverage,
                    "copy": sum(similar[i:j]), "copies": copies,
                    "head_copy": echo[i], "tail_copy": echo[last],
                    "head_rare": rarity[i], "tail_rare": rarity[last],
                    "head_freq": repeat[i], "tail_freq": repeat[last],
                    "head_assoc": prior[i], "tail_assoc": prior[last],
                    "mean_assoc": sum(prior[i:j])/f, "title_ratio": sum(upper[i:j])/f,
                    "echo_stem": sum(stem[i:j])/f,
                    "left_stem": stem[l] if i > a else 0,
                    "right_stem": stem[j] if j < b else 0,
                    "anchor": left[i] + right[last],
                    "two_sided": min(left[i], right[last]),
                    "before": int(before == q[-1]), "after": int(after == q[-1]),
                    "left_edge": int(before and before in q[1:3] or False),
                    "right_edge": int(after and after in q[1:3] or False),
                    "fraction": f / (b-a), "begins": int(i == 0),
                    "ends": int(j == n),
                })
                for role, unit in (("h", w), ("t", value), ("l", before), ("r", after)):
                    if freq[unit] >= 3:
                        vector[role + "/" + unit] = .55
                        vector[q[0] + "/" + role + "/" + unit] = .4
                for context in heads:
                    if context not in self.associations:
                        continue
                    for k, v in basic.items():
                        if v:
                            vector[context + "/" + k] = .65 * v
                yield (i, j), {k: v for k, v in vector.items() if v}

    @classmethod
    def fit(cls, examples, *, width=6, epochs=7):
        """Learn shared response regularities, without retaining source passages."""
        if type(epochs) is not int or epochs < 1:
            raise ValueError("positive training epochs required")
        model = cls(width)
        cache, data = {}, []
        assoc = defaultdict(Counter)
        observed = Counter()
        for text, question, answer, *peers in examples:
            if text not in cache:
                p = cache[text] = _Passage(text)
                model.df.update(sorted(set(p.words)))
            p = cache[text]
            q, target = _tokens(question), _tokens(answer)
            if not p.words or not q or not target:
                continue
            alternatives = set(target)
            for option in (peers[0] if peers else ()):
                alternatives.update(_tokens(option))
            for cue in _keys(q):
                observed[cue] += 1
                assoc[cue].update(sorted(alternatives))
            data.append((p, q, target, alternatives))
        model.documents = len(cache)
        model.associations = {c: {k: v for k, v in row.items() if v > 1}
                              for c, row in assoc.items() if observed[c] >= 3}
        samples, exact, weak = [], 0, 0
        rng = Random(17)
        for p, q, target, excluded in data:
            matches, quality = _align(p.words, target, width)
            if not matches:
                continue
            positives, negatives = [], []
            for key, vector in model._vectors(p, q, excluded, matches):
                if key in matches:
                    positives.append(vector)
                else:
                    negatives.append(vector)
            if not positives or not negatives:
                continue
            # Latent supporting occurrence for a repeated target. Diversify
            # hard competitors with a reproducible sample from the whole text.
            def relevance(v):
                return v.get("segment", 0.) + v.get("anchor", 0.) + v.get("assoc", 0.)
            best = max(positives, key=relevance)
            negatives.sort(key=relevance, reverse=True)
            if len(negatives) > 72:
                negatives = negatives[:40] + rng.sample(negatives[40:], 32)
            samples.append((best, negatives, quality))
            if quality == 1.:
                exact += 1
            else:
                weak += 1
        model.weights = _learn(samples, epochs)
        model.diagnostics = {"documents": model.documents, "items": len(data),
                             "full_overlap": exact, "partial_overlap": weak,
                             "updates_per_epoch": len(samples), "epochs": epochs}
        return model

    def propose(self, text: str, question: str, limit=5) -> tuple[SpanProposal, ...]:
        if not self.weights or limit <= 0:
            return ()
        p, q = _Passage(text), _tokens(question)
        if not q or not p.words:
            return ()
        ranked = sorted(((_dot(self.weights, v), key)
                         for key, v in self._vectors(p, q)), reverse=True)
        out, seen = [], set()
        for score, (i, j) in ranked:
            if p.words[i:j] in seen:
                continue
            seen.add(p.words[i:j])
            start, end = p.spans[i][0], p.spans[j-1][1]
            out.append(SpanProposal(text[start:end], start, end, score))
            if len(out) >= limit:
                break
        return tuple(out)

    def save(self, path):
        Path(path).write_text(json.dumps(vars(self), sort_keys=True, ensure_ascii=False,
                                         allow_nan=False, separators=(",", ":")) + "\n",
                              encoding="utf-8")

    @classmethod
    def load(cls, path):
        row = json.loads(Path(path).read_text(encoding="utf-8"))
        result = cls(row["width"])
        result.documents = row["documents"]
        result.df = Counter(row["df"])
        result.associations = row["associations"]
        result.weights = row["weights"]
        result.diagnostics = row["diagnostics"]
        return result
