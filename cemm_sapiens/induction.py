"""Induce lexical constructions from externally witnessed changes.

An observation compares the same measurable part of a scene at two times.
The caller establishes that alignment. Omission in a partial description is
not evidence of deletion. Only the signed difference and relative argument
positions survive a demonstration. This store never records an object ID.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from difflib import SequenceMatcher
from itertools import combinations, product
from math import fsum, prod

from .dynamics import Scene, Pattern, _scene, _values


def construction_tokens(construction, assignment):
    """Abstract only the plain definite marker of an already identified slot.

    Keep the operator, relational markers, polarity, participant order and
    any identity-bearing modifiers. A referential cue for a new, possessed
    or pointed-out object must not become an anonymous gap.
    """
    seq=construction.tokens
    participant_positions={id(p.word) for _,p in construction.roles
                           if p.name in assignment and not p.fresh and not p.mods and not p.owner}
    def redundant(i,t):
        return (i+1<len(seq) and id(seq[i+1]) in participant_positions
                and t.has('drop') and t.has('definite')
                and not t.has('demonstrative','possessive','indefinite','neg','quantifier')
                and not t.genitive and t.form not in assignment and t is not construction.head)
    return tuple(t.form for i,t in enumerate(seq) if not redundant(i,t))


@dataclass(frozen=True, slots=True)
class Effect:
    """Relative probability among outcomes compatible with the observed form.

    A pattern contains literal words, integer role indexes and optionally
    None for an interval that varied in demonstrations. Support is measured
    in fractional observations before normalizing over competing effects.
    """
    added: Scene
    removed: Scene
    probability: float
    sources: tuple[str, ...]
    pattern: tuple[str | int | None, ...]
    support: float


@dataclass(frozen=True, slots=True)
class _Delta:
    aliases: tuple[int, ...]
    added: frozenset[Pattern]
    removed: frozenset[Pattern]

    def apply(self, values):
        if any(values[j] != values[k] for j, k in enumerate(self.aliases)):
            return

        def bind(rows):
            return frozenset(tuple(values[x] if isinstance(x, int) else x for x in row)
                             for row in rows)

        added, removed = bind(self.added), bind(self.removed)
        if not added & removed:
            return added, removed


def _form(tokens, assignment, limit):
    """One joint choice per surface token, including repeated mentions."""
    words = _values(tokens)
    names = dict.fromkeys(w for w in words if w in assignment)
    if not names or len(names) == len(set(words)):
        return (), ()
    slots = {w: i for i, w in enumerate(names)}
    pattern = tuple(slots.get(w, w) for w in words)
    choices = []
    for name in names:
        entry = assignment[name]
        values = _values((entry,) if isinstance(entry, str) else entry)
        choices.append(tuple(sorted(set(values))))
    if not 0 < prod(map(len, choices)) <= limit:
        return (), ()
    return pattern, tuple(product(*choices))


def _variation(a, b, target):
    """Admit lexical gaps only where two demonstrations differ.

    Every participant and its position relative to the shared anchors must
    survive. Changing the only word between two arguments cannot license an
    arbitrary operator merely because the examples share other function words.
    """
    matcher = SequenceMatcher(None, a, b, autojunk=False)
    pattern = []
    for op, i, j, k, l in matcher.get_opcodes():
        if op == 'equal':
            pattern.extend(a[i:j])
            continue
        if any(isinstance(x, int) for x in a[i:j] + b[k:l]):
            return
        if op == 'replace':
            # A shared anchor must exist inside this lexical interval.
            left = i > 0 and isinstance(a[i-1], str)
            right = j < len(a) and isinstance(a[j], str)
            if not (left or right):
                return
        pattern.append(None)
    if not any(isinstance(x, str) for x in pattern):
        return
    # A gap consumes arbitrary lexical fillers, never another participant.
    ends = {0}
    for token in pattern:
        if token is None:
            for pos in range(min(ends), len(target)):
                if pos in ends and isinstance(target[pos], str):
                    ends.add(pos+1)
        else:
            ends = {pos+1 for pos in ends if pos < len(target) and target[pos] == token}
            if not ends:
                return
    if len(target) in ends:
        return tuple(pattern)


class Induction:
    """Context-local, retractable construction memory.

    A source identifies a witnessed contrast, not a prediction. Updating the
    same source replaces its entire vote. Ambiguous assignments are represented
    by iterables of IDs. Searches over budget yield no proposal.
    """
    def __init__(self, *, limit=4096):
        if type(limit) is not int or limit < 1:
            raise ValueError("positive search limit required")
        self.limit = limit
        self._samples = {}

    def observe(self, tokens, assignment, before, after, source, *, constants=()):
        """Learn all aligned additions/removals, including unchanged controls.

        A value outside the utterance can be retained only if the caller
        declares it a reusable concept in constants. Otherwise an incompletely
        bound transition is rejected as a whole, without leaking an old ID.
        """
        _values((source,), 1)
        constants = frozenset(_values(constants))
        old, new = _scene(before), _scene(after)
        pattern, choices = _form(tokens, assignment, self.limit)
        participants = {v for choice in choices for v in choice}
        relevant = {row for row in old | new if participants.intersection(row[1:])}
        changes = (old ^ new) & relevant
        if not relevant or (old != new and not changes):
            self.retract(source)
            return False
        required = {x for row in changes for x in row[1:]} - constants
        cases = set()
        for choice in choices:
            roles = {x: choice.index(x) for x in choice}
            if not required <= roles.keys():
                continue
            if not any(roles.keys() & set(row[1:]) for row in changes or relevant):
                continue

            def abstract(rows):
                return frozenset((r[0], *(roles.get(x, x) for x in r[1:]))
                                 for r in rows & changes)

            cases.add(_Delta(tuple(roles[x] for x in choice), abstract(new), abstract(old)))
        if not cases:
            self.retract(source)
            return False
        self._samples[source] = pattern, frozenset(cases)
        return True

    def retract(self, source):
        return self._samples.pop(source, None) is not None

    def export(self):
        """Serialize only relative slots, lexical anchors and signed deltas."""
        def rows(facts):
            return [list(row) for row in sorted(facts, key=repr)]

        samples = []
        for source, (form, cases) in self._samples.items():
            variants = [[list(c.aliases), rows(c.added), rows(c.removed)] for c in cases]
            samples.append([source, list(form), sorted(variants, key=repr)])
        return {'limit': self.limit, 'samples': samples}

    @classmethod
    def load(cls, data):
        """Restore learned constructions without replaying any observations."""
        model = cls(limit=data['limit'])
        for source, form, variants in data['samples']:
            _values((source,), 1)
            roles = tuple(dict.fromkeys(x for x in form if type(x) is int))
            if (not roles or roles != tuple(range(len(roles))) or
                    not any(isinstance(x, str) for x in form) or
                    not variants or len(variants) > model.limit or source in model._samples):
                raise ValueError("invalid induction sample")

            def valid(x):
                return (type(x) is int and x in roles) or (isinstance(x, str) and bool(x))

            def facts(rows):
                if any(len(r) < 2 or not isinstance(r[0], str) or
                       not all(map(valid, r)) for r in rows):
                    raise ValueError("invalid effect template")
                return frozenset(map(tuple, rows))

            if not all(map(valid, form)):
                raise ValueError("invalid lexical template")
            cases = set()
            for aliases, added, removed in variants:
                if len(aliases) != len(roles) or any(
                        type(k) is not int or not 0 <= k <= j or aliases[k] != k
                        for j, k in enumerate(aliases)):
                    raise ValueError("invalid role aliases")
                case = _Delta(tuple(aliases), facts(added), facts(removed))
                if case.added & case.removed:
                    raise ValueError("inconsistent effect template")
                cases.add(case)
            model._samples[source] = tuple(form), frozenset(cases)
        return model

    def _matches(self, pattern):
        exact = [(source, case, pattern, len(cases))
                 for source, (form, cases) in self._samples.items() if form == pattern
                 for case in cases]
        if exact:
            return exact

        def shape(seq):
            return tuple(x for x in seq if isinstance(x, int))

        # A retracted contrast cannot continue to license a lexical gap.
        slots = shape(pattern)
        groups = defaultdict(lambda: defaultdict(dict))
        for source, (form, cases) in self._samples.items():
            if slots == shape(form):
                for case in cases:
                    groups[case][form][source] = len(cases)
        hits = {}
        budget = self.limit
        for case, variants in groups.items():
            for a, b in combinations(sorted(variants, key=repr), 2):
                budget -= 1
                if budget < 0:
                    return ()
                match = _variation(a, b, pattern)
                if match is None:
                    continue
                # Each demonstration contributes once regardless of how many
                # other observations corroborate its generalization.
                for form in (a, b):
                    for source, count in variants[form].items():
                        hits.setdefault((source, case), (source, case, match, count))
        return hits.values()

    def predict(self, tokens, assignment):
        pattern, choices = _form(tokens, assignment, self.limit)
        if not choices:
            return ()
        votes = defaultdict(list)
        patterns, origins = {}, defaultdict(set)
        for source, case, form, n in self._matches(pattern):
            for choice in choices:
                effect = case.apply(choice)
                if effect is not None:
                    votes[effect].append(1. / (n * len(choices)))
                    origins[effect].add(source)
                    patterns.setdefault(effect, form)
        total = fsum(fsum(v) for v in votes.values())
        results = [Effect(*key, fsum(v) / total, tuple(sorted(origins[key])),
                          patterns[key], fsum(v)) for key, v in votes.items()]
        return tuple(sorted(results, key=lambda x: (
            -x.probability, sorted(x.added), sorted(x.removed))))
