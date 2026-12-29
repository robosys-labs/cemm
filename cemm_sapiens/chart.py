"""Weighted bidirectional composition over removable examples.

Each construction pairs a sequence of symbols with a tree template. Terminal
strings are data, $X refers to category X and $* consumes one open token. In
the template, $i selects the ith child (including terminals, starting at 0).
The parser never executes a template or interprets the resulting tree.
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from functools import lru_cache
from heapq import heappop, heappush
from math import exp, isfinite, log


@dataclass(frozen=True, slots=True)
class Parse:
    meaning: tuple | str
    score: float
    sources: tuple


@dataclass(frozen=True, slots=True)
class Rule:
    lhs: str
    rhs: tuple[str, ...]
    meaning: tuple | str
    score: float
    sources: tuple

    @property
    def weight(self):
        return exp(self.score)


def _tree(value):
    if isinstance(value, (tuple, list)):
        return tuple(_tree(x) for x in value)
    if isinstance(value, str):
        return value
    raise TypeError("a meaning is a string or a tree of strings")


def _slot(value):
    return (isinstance(value, str) and value.startswith("$")
            and value[1:].isdecimal())


def _check_slots(template, arity):
    if isinstance(template, tuple):
        for child in template:
            _check_slots(child, arity)
    elif _slot(template) and int(template[1:]) >= arity:
        raise ValueError("template slot is outside the construction")


def _fill(template, parts):
    if type(template) is tuple:
        out = []
        for child in template:
            if type(child) is tuple:
                out.append(_fill(child, parts))
            elif type(child) is str and child[:1] == '$' and child[1:].isdecimal():
                out.append(parts[int(child[1:])])
            else:
                out.append(child)
        return tuple(out)
    if type(template) is str and template[:1] == '$' and template[1:].isdecimal():
        return parts[int(template[1:])]
    return template


_ANY = object()


def _unify(template, target, parts):
    if target is _ANY:
        return True
    if isinstance(template, tuple):
        return (isinstance(target, tuple) and len(template) == len(target)
                and all(_unify(a, b, parts) for a, b in zip(template, target)))
    if _slot(template):
        index = int(template[1:])
        previous = parts[index]
        parts[index] = target
        return previous is _ANY or previous == target
    return template == target


class _Budget(Exception):
    pass


class Chart:
    """Mutable construction memory with a bounded Viterbi chart.

    Distinct sources for exactly one rule add their evidence weights.
    Alternative derivations reaching the same meaning retain the best path,
    so duplicating a parse structure cannot multiply its evidence. Scores
    are log weights for comparing explanations, not calibrated probabilities.
    """

    def __init__(self, max_steps=250_000):
        if max_steps <= 0:
            raise ValueError("positive search budget required")
        self.max_steps = max_steps
        self.truncated = False
        self.steps = 0
        self._memory = {}
        self._index = None
        self.closed = set()

    def add(self, lhs, rhs, meaning, weight=1., source=None):
        if not isinstance(lhs, str) or not lhs or lhs == "*" or lhs.startswith("$"):
            raise ValueError("lhs must be a bare category")
        if isinstance(rhs, str):
            raise TypeError("rhs must be a sequence of symbols")
        symbols = tuple(rhs)
        if not symbols or any(not isinstance(x, str) or not x or x == "$"
                              for x in symbols):
            raise ValueError("each rule must consume nonempty symbols")
        symbols = tuple(x if x.startswith("$") else x.casefold()
                        for x in symbols)
        template = _tree(meaning)
        _check_slots(template, len(symbols))
        if not isfinite(weight) or weight <= 0:
            raise ValueError("positive finite weight required")
        hash(source)
        evidence = self._memory.setdefault((lhs, symbols, template), {})
        evidence[source] = float(weight)
        self._index = None

    def retract(self, source):
        count = 0
        for key, evidence in tuple(self._memory.items()):
            if source in evidence:
                count += 1
                del evidence[source]
                if not evidence:
                    del self._memory[key]
        if count:
            self._index = None
        return count

    def _compile(self):
        if self._index is not None:
            return self._index
        left, unary, by_goal = defaultdict(list), defaultdict(list), defaultdict(list)
        for (lhs, rhs, meaning), evidence in self._memory.items():
            weights = evidence.values()
            peak = max(weights)
            score = log(peak) + log(sum(w / peak for w in weights))
            rule = Rule(lhs, rhs, meaning, score,
                        tuple(s for s in evidence if s is not None))
            by_goal[lhs].append(rule)
            if len(rhs) == 1 and rhs[0].startswith("$") and rhs[0] != "$*":
                unary[rhs[0][1:]].append(rule)
            else:
                left[rhs[0]].append(rule)
        self._index = left, unary, by_goal
        return self._index

    def rules(self, goal=None):
        """Expose the active, source-labelled grammar without mutating it."""
        by_goal = self._compile()[2]
        if goal is not None:
            return tuple(by_goal.get(goal, ()))
        return tuple(rule for bucket in by_goal.values() for rule in bucket)

    def _step(self):
        if self.steps >= self.max_steps:
            self.truncated = True
            raise _Budget
        self.steps += 1

    def parse(self, tokens, goal="S", limit=32, prefer=None, rule_filter=None):
        """Return only complete coverings of the input.

        A left-corner index activates a rule after its first child matches.
        At each right edge, shorter completed spans feed longer spans. This
        also handles left recursion with no guessed interval partitions.
        Same-span unary paths may visit each category at most once.
        ``prefer(meaning)`` optionally adds a bonus score used only for beam
        retention and final ordering (e.g. familiar session vocabulary);
        stored rule scores are unchanged.
        """
        if limit <= 0:
            raise ValueError("positive beam required")
        self.steps = 0
        self.fragments = []
        self.truncated = False
        tokens = tuple(t.casefold() for t in tokens)
        size = len(tokens)
        if not size or not self._memory:
            return ()
        left, unary, _ = self._compile()
        waiting = [defaultdict(dict) for _ in range(size + 1)]

        def _eff(candidate):
            return candidate.score + (float(prefer(candidate.meaning)) if prefer else 0.)

        def pack(bucket, candidate):
            old = bucket.get(candidate.meaning)
            if old is not None:
                if _eff(old) >= _eff(candidate):
                    return False
            elif len(bucket) >= limit:
                self.truncated = True
                weakest = min(bucket.values(), key=_eff)
                if _eff(weakest) >= _eff(candidate):
                    return False
                del bucket[weakest.meaning]
            bucket[candidate.meaning] = candidate
            return True

        def advance(begin, rule, args, score, sources):
            self._step()
            dot = len(args)
            if dot == len(rule.rhs):
                meaning = _fill(rule.meaning, args)
                if begin not in cells:
                    heappush(pending, -begin)
                pack(cells[begin][rule.lhs], Parse(meaning, score, sources))
            elif end + len(rule.rhs) - dot <= size:
                symbol = rule.rhs[dot]
                if not symbol.startswith("$") and tokens[end] != symbol:
                    return
                prefixes = waiting[end][symbol].setdefault((begin, rule, dot), {})
                pack(prefixes, Parse(args, score, sources))

        def consume(start, symbol, item):
            for rule in left.get(symbol, ()):
                if rule_filter is not None and not rule_filter(rule):
                    continue
                advance(start, rule, (item.meaning,), item.score + rule.score,
                        tuple(dict.fromkeys(rule.sources + item.sources)))
            for (begin, rule, _), prefixes in waiting[start].get(symbol, {}).items():
                if rule_filter is not None and not rule_filter(rule):
                    continue
                for prefix in prefixes.values():
                    advance(begin, rule, prefix.meaning + (item.meaning,),
                            item.score + prefix.score,
                            tuple(dict.fromkeys(prefix.sources + item.sources)))

        try:
            for end, token in enumerate(tokens, 1):
                cells = defaultdict(lambda: defaultdict(dict))
                pending = []
                terminal = Parse(token, 0., ())
                # A literal token must never impersonate a grammar symbol.
                if not token.startswith("$"):
                    consume(end - 1, token, terminal)
                if token not in self.closed:
                    consume(end - 1, "$*", terminal)
                # Uncovered input should not require a quadratic span scan.
                while pending:
                    start = -heappop(pending)
                    cell = cells[start]
                    agenda = deque((key, p, (key,)) for key, bucket in cell.items()
                                   if key in unary for p in bucket.values())
                    while agenda:
                        key, item, path = agenda.popleft()
                        for rule in unary[key]:
                            self._step()
                            if rule.lhs in path:
                                continue
                            if rule_filter is not None and not rule_filter(rule):
                                continue
                            derived = Parse(
                                _fill(rule.meaning, (item.meaning,)),
                                rule.score + item.score,
                                tuple(dict.fromkeys(rule.sources + item.sources)))
                            if pack(cell[rule.lhs], derived) and rule.lhs in unary:
                                agenda.append((rule.lhs, derived, path + (rule.lhs,)))
                    if (end < size or start) and goal in cell:
                        self.fragments.extend((start,end,item)
                                              for item in cell[goal].values())
                    if end < size or start:
                        for key, bucket in cell.items():
                            for item in bucket.values():
                                consume(start, "$" + key, item)
        except _Budget:
            return ()
        result = cells.get(0, {}).get(goal, {})
        return tuple(sorted(result.values(), key=lambda p: -_eff(p)))

    def generate(self, meaning, goal="S", limit=5):
        """Invert the same grammar, emitting the highest scoring surfaces.

        A missing open token is never fabricated. A discarded category can
        still be realized by a concrete production from memory.
        """
        if limit <= 0:
            raise ValueError("positive beam required")
        self.steps = 0
        self.truncated = False
        by_goal = self._compile()[2]

        def top(choices):
            if len(choices) > limit:
                self.truncated = True
            return tuple(sorted(choices.items(), key=lambda p: -p[1])[:limit])

        @lru_cache(None)
        def emit(category, target, path):
            key = (category, target)
            if key in path:
                return ()
            choices = {}
            for rule in by_goal.get(category, ()):
                self._step()
                args = [_ANY] * len(rule.rhs)
                if not _unify(rule.meaning, target, args):
                    continue
                prefixes = (((), rule.score),)
                for symbol, arg in zip(rule.rhs, args):
                    if symbol == "$*":
                        matches = (((arg,), 0.),) if isinstance(arg, str) else ()
                    elif symbol.startswith("$"):
                        matches = emit(symbol[1:], arg, path + (key,))
                    else:
                        matches = (((symbol,), 0.),) if arg in (_ANY, symbol) else ()
                    if not matches:
                        prefixes = ()
                        break
                    products = {}
                    for prefix, weight in prefixes:
                        for suffix, contribution in matches:
                            self._step()
                            surface = prefix + suffix
                            total = weight + contribution
                            if surface not in products or total > products[surface]:
                                products[surface] = total
                    prefixes = top(products)
                for surface, score in prefixes:
                    if surface not in choices or score > choices[surface]:
                        choices[surface] = score
            return top(choices)

        try:
            return tuple(" ".join(words) for words, _ in emit(goal, _tree(meaning), ()))
        except _Budget:
            return ()
