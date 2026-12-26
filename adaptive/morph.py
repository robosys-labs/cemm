"""Learn conservative token alternations from noisy groups of related forms.

Scores measure analogical support. They are neither calibrated probabilities
nor a part-of-speech classifier. The vocabulary contributes evidence only for
the exact forms presented to fit() and repeated, root-anchored alternations.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from difflib import SequenceMatcher
from itertools import combinations


def _edit(a, b):
    """Return the common left context and a reversible pair of terminal edits."""
    a, b = sorted((a, b), key=lambda x: (len(x), x))
    n = 0
    for left, right in zip(a, b):
        if left != right:
            break
        n += 1
    if n < 2 or len(b) - n > 4 or len(a) - n > 3:
        return None
    # A copied last character generalizes across distinct stem endings.
    tail = b[n:]
    duplicate = tail.startswith(a[n-1]) and len(tail) >= 2 and n == len(a)
    return a[:n], (a[n:], tail[int(duplicate):], duplicate)


def _related(a, b):
    """Orthographic evidence for a *memorized* irregular pair only."""
    shared = SequenceMatcher(None, a, b, autojunk=False).ratio()
    return (a[0] == b[0] and (shared >= .6 or (a[:2] == b[:2] and shared >= .5) or
            (a[-1] == b[-1] and shared >= .45))) or shared >= .74


class Morph:
    def __init__(self):
        self._rules = {}
        self._memory = {}
        self._tails = {}
        # Morphological queries are pure over the learned rule set.
        self._sim = {}
        self._inflected = {}
        self._lemmas = {}
        self._root = {}

    @classmethod
    def fit(cls, groups):
        groups = sorted({tuple(sorted({word.casefold() for word in group
                                        if word and len(word.split()) == 1 and word == word.strip()}))
                         for group in groups})
        result = cls()
        families = defaultdict(set)
        roots = defaultdict(set)
        for i, group in enumerate(groups):
            for a, b in combinations(group, 2):
                edit = _edit(a, b)
                if not edit or len(a) == len(b):
                    continue
                stem, rule = edit
                families[rule].add(i)
                roots[rule].add(stem)
        for rule, stems in roots.items():
            # Duplicate lessons and many variations inside one broad class
            # cannot license a productive change by themselves.
            count = min(len(families[rule]), len(stems))
            old, ending, copied = rule
            extension = ("", ending, False)
            backing = min(len(families.get(extension, ())), len(roots.get(extension, ())))
            if count < 2 and not (len(old) == 1 and len(ending) >= 3 and backing >= 6):
                continue
            support = .98 - .48 / (count + 1)
            endings = Counter(s[-1] for s in sorted(stems))
            best, hits = endings.most_common(1)[0]
            context = best if (hits >= 3 and hits >= .85 * len(stems)
                               and len(ending) == 1 and not copied) else ""
            result._rules[rule] = support, context
            if len(old) > 1 or len(ending) + copied <= len(old):
                continue
            suffix = context + ending
            weight = count / (count + 1.)
            if len(suffix) < 2:
                weight *= .48
            result._tails[suffix] = max(weight, result._tails.get(suffix, 0.))

        for group in groups:
            # A broad event class can contain several independent paradigms.
            # Never make its members transitively interchangeable.
            for a, b in combinations(group, 2):
                edit = _edit(a, b)
                if edit and edit[1] in result._rules:
                    confidence = .98
                elif _related(a, b) or (len(group) == 2 and a[0] == b[0]):
                    confidence = .92 if len(group) <= 6 else .79
                elif len(group) <= 3:
                    # A small direct lesson is weak evidence for suppletion.
                    confidence = .68
                else:
                    continue
                pair = (a, b)
                result._memory[pair] = max(confidence, result._memory.get(pair, 0.))
        return result

    def similarity(self, a, b):
        a, b = sorted((a.casefold(), b.casefold()))
        if a == b:
            return 1.
        key = (a, b)
        cached = self._sim.get(key)
        if cached is not None:
            return cached
        stored = self._memory.get((a, b), 0.)
        edit = _edit(a, b)
        if not edit:
            value = stored
        else:
            stem, rule = edit
            support, required = self._rules.get(rule, (0., ""))
            value = max(stored, support) if stem.endswith(required) else stored
        self._sim[key] = value
        return value

    def inflected(self, word):
        """Evidence for a productive terminal expansion on this token."""
        word = word.casefold()
        cached = self._inflected.get(word)
        if cached is not None:
            return cached
        value = max((self._tails.get(word[-n:], 0.)
                     for n in range(1, min(len(word)-1, 5))), default=0.)
        self._inflected[word] = value
        return value

    def lemmas(self, word):
        """Return roots licensed by learned reversible terminal edits.

        This is morphological memory, not an English suffix table.  Only
        alternations induced from stored paradigms may reduce a form, and a
        context-specific edit outranks a broader competing reduction.
        """
        word=word.casefold()
        cached = self._lemmas.get(word)
        if cached is not None:
            return cached
        candidates={}
        for (old,ending,copied),(support,required) in self._rules.items():
            # A copied-stem rule is learned from pairs such as
            # ``hop/hopping``: the copied character precedes the terminal
            # expansion.  The old inverse implementation looked for the
            # *last character of the completed word* before the expansion
            # (``g`` + ``ing``), so the productive rule could never fire.
            # Remove the learned expansion first, then verify and undo the
            # copied stem edge.  This is entirely driven by the learned
            # ``copied`` feature; no spelling or suffix is privileged here.
            suffix=ending
            if not suffix or not word.endswith(suffix):continue
            stem=word[:-len(suffix)]
            if copied:
                if len(stem)<2 or stem[-1]!=stem[-2]:continue
                stem=stem[:-1]
            if len(stem)<2 or required and not stem.endswith(required):continue
            root=stem+old
            # Undoing an observed copied edge satisfies two constraints
            # (the terminal expansion and the repeated stem boundary), so it
            # carries the same contextual advantage as a learned restricted
            # ending.  Otherwise a merely possible second reduction such as
            # ``stirred`` can tie the exact copied-stem inverse ``stir``.
            score=support+(.05 if required or copied else 0.)
            candidates[root]=max(score,candidates.get(root,0.))
        result=tuple(root for root,_ in sorted(candidates.items(),
                                               key=lambda row:(-row[1],-len(row[0]),row[0])))
        self._lemmas[word]=result
        return result

    def root(self, word, margin=.02, *, copied_only=False):
        """Return a productive root only when one learned edit wins clearly.

        Morphological analogy is candidate generation, not lexical meaning.
        Closely competing reversals (for example several ways to undo
        ``-ing``) remain unresolved instead of being collapsed to whichever
        rule happened to have marginally more training rows.
        """
        word=word.casefold()
        key=(word,margin,copied_only)
        cached=self._root.get(key)
        if cached is not None or key in self._root:
            return cached
        candidates={}
        for (old,ending,copied),(support,required) in self._rules.items():
            if copied_only and not copied:continue
            suffix=ending
            if not suffix or not word.endswith(suffix):continue
            stem=word[:-len(suffix)]
            if copied:
                if len(stem)<2 or stem[-1]!=stem[-2]:continue
                stem=stem[:-1]
            if len(stem)<2 or required and not stem.endswith(required):continue
            root=stem+old
            score=support+(.05 if required or copied else 0.)
            candidates[root]=max(score,candidates.get(root,0.))
        ranked=sorted(candidates.items(),key=lambda row:(-row[1],-len(row[0]),row[0]))
        if not ranked:result=None
        elif len(ranked)>1 and ranked[0][1]-ranked[1][1]<margin:result=None
        else:result=ranked[0][0]
        self._root[key]=result
        return result

    def export(self):
        return {"rules": [[*rule, score, context] for rule, (score, context)
                          in sorted(self._rules.items())],
                "memory": [[a, b, v] for (a, b), v in sorted(self._memory.items())],
                "tails": dict(self._tails)}

    @classmethod
    def load(cls, data):
        result = cls()
        result._rules = {(a, b, copied): (v, c) for a, b, copied, v, c in data["rules"]}
        result._memory = {(a, b): v for a, b, v in data["memory"]}
        result._tails = dict(data["tails"])
        return result
