"""Infer alignments from paired scenes and expose residual spans in arrival order."""
from dataclasses import dataclass
from itertools import product
import re
from .source import Address, name
from .situation import Site, propose


def _tokens(text):
    return tuple(m.group() for m in re.finditer(r'\S+', text))


def _spans(tokens, term):
    parts = _tokens(term)
    for i in range(len(tokens) - len(parts) + 1):
        if tokens[i:i+len(parts)] == parts:
            yield i, i+len(parts)


def _abstract(tokens, intervals):
    result = []
    i = 0
    for a, b, label in sorted(intervals):
        if a < i:
            return ()
        result.extend(tokens[i:a])
        result.append(label)
        i = b
    result.extend(tokens[i:])
    return tuple(result)


def align(seed):
    patterns = {}
    for text, (relation, key, value) in seed:
        tokens = _tokens(name(text))
        for (a, b), (i, j) in product(_spans(tokens, name(key)), _spans(tokens, name(value))):
            pattern = _abstract(tokens, ((a, b, 0), (i, j, 1)))
            if pattern:
                patterns[pattern, name(relation)] = None
    return tuple(patterns)


def observations(patterns, tokens):
    """Variable-length alignment retains all exact contiguous alternatives."""
    rows = {}
    for pattern, relation in patterns:
        extra = len(tokens) - len(pattern)
        for cut in range(extra + 1):
            widths = (1 + cut, 1 + extra - cut)
            values = [None, None]
            at = 0
            for item in pattern:
                if type(item) is int:
                    width = widths[item]
                    values[item] = ' '.join(tokens[at:at + width])
                    at += width
                elif tokens[at] == item:
                    at += 1
                else:
                    break
            else:
                rows[(relation, *values)] = None
    return tuple(rows)


@dataclass(frozen=True, slots=True)
class Fragment:
    address: Address
    spans: tuple
    sites: tuple
    unresolved: tuple


def _alignments(tokens, keys, participants):
    """Scan every overlapping mention. Branch when span or role is ambiguous."""
    starts = {}
    for group, terms in enumerate((keys, participants)):
        for term in dict.fromkeys(terms):
            for i, j in _spans(tokens, term):
                starts.setdefault(i, []).append((i, j, group, term))
    stack = [(0, ())]
    while stack:
        i, path = stack.pop()
        if i == len(tokens):
            yield path
        elif i in starts:
            for item in starts[i]:
                stack.append((item[1], path + (item,)))
        else:
            stack.append((i + 1, path))


def expose(line, address, state, cap=64):
    words = tuple(re.finditer(r'\S+', line))
    tokens = tuple(m.group() for m in words)
    keys = tuple(k for r, k in state)
    sites, spans, unknowns = {}, {}, {}
    for n, places in enumerate(_alignments(tokens, keys, state.values())):
        if n >= cap:
            return Fragment(address, tuple(spans), (), (address,))
        args = tuple(t for _, _, role, t in places if role == 1)
        targets = tuple(dict.fromkeys(t for _, _, role, t in places if role == 0))
        shape = _abstract(tokens, ((i, j, role) for i, j, role, _ in places))
        covered = set()
        for i, j, role, term in places:
            covered.update(range(i, j))
            span = address.span(address.start + words[i].start(), address.start + words[j-1].end())
            spans[span, role, term] = None
        for i, word in enumerate(words):
            if i not in covered:
                unknowns[address.span(address.start + word.start(),
                                      address.start + word.end())] = None
        if len(covered) == len(tokens):
            continue
        for relation in dict.fromkeys(r for r, _ in state):
            refs = tuple(k for k in targets if (relation, k) in state)
            if refs:
                positions = tuple(i for i, (_, _, role, t) in enumerate(places)
                                  if role == 0 and t in refs)
                before = tuple(state[relation, k] for k in refs)
                sites[Site(shape, relation, args, refs, before, address, positions)] = None
    return Fragment(address, tuple(spans), tuple(sites), tuple(unknowns))


@dataclass(frozen=True, slots=True)
class Exposure:
    groups: tuple
    observed: tuple
    facts: tuple
    pending: tuple
    blocked: frozenset

    @property
    def fragment(self):
        return next((f for f, pages in self.groups if pages),
                    self.groups[0][0] if self.groups else None)

    @property
    def pages(self):
        return tuple(item for _, pages in self.groups for item in pages)

    def usable(self, site):
        return not any((site.relation, key) in self.blocked for key in site.targets)


# Document framing only. A boundary never supplies a relation or a participant.
_BOUNDARY = re.compile(r'([.!?。！？]+)(?=\s|$)|[\r\n]+')
_INTERROGATIVE = frozenset('?？')


def units(text):
    start = 0
    for m in _BOUNDARY.finditer(text):
        if text[start:m.start()].strip():
            yield start, m.start(), bool(_INTERROGATIVE.intersection(m.group()))
        start = m.end()
    if text[start:].strip():
        yield start, len(text), False


def read(snapshot, patterns, text, address, budget=64, on_frontier=None):
    """Consume ordered observations. Freeze each site before exposing its suffix."""
    state, facts, observed, pending = {}, [], [], []
    groups, active, blocked = [], set(), set()
    for n, (start, end, question) in enumerate(units(text)):
        line = text[start:end]
        start += len(line) - len(line.lstrip())
        end = start + len(line.strip())
        line = text[start:end]
        a = address.child(str(n)).span(address.start + start, address.start + end)
        if question:
            pending.append((a, ()))
            continue
        choices = observations(patterns, _tokens(line))
        if len(choices) == 1:
            relation, key, value = choices[0]
            fact = a, relation, key, value
            facts.append(fact)
            if (relation, key) in active:
                observed.append(fact)
            state[relation, key] = value
        elif choices:
            pending.append((a, choices))
            blocked.update((r,k) for r,k,_ in choices)
        else:
            fragment = expose(line, a, state, budget)
            pages = tuple((s, propose(snapshot, s, budget)) for s in fragment.sites)
            groups.append((fragment, pages))
            if not pages:
                pending.append((a, ()))
                continue
            # Separate object-local gaps. Repeated touches of a field require
            # ordering or a joint attachment and remain explicit alternatives.
            for site, _ in pages:
                for key in site.targets:
                    port = site.relation, key
                    if port in active:
                        blocked.add(port)
                    active.add(port)
            if on_frontier:
                on_frontier(pages)
    return Exposure(tuple(groups), tuple(observed), tuple(facts), tuple(pending),
                    frozenset(blocked))

def instantiate(exposure, prefix, relation, key, blocks, budget):
    """Bind a learned pattern when forward discovery lacks a pre-state.

    Reuse the learned slot order. Only a singleton token or an already grounded
    phrase can occupy a slot. Unknown intervening material must remain visible.
    """
    if (relation, key) in exposure.blocked:
        return
    work = 0
    for fragment, _ in exposure.groups:
        a = fragment.address
        tokens = _tokens(prefix[a.start:a.end])
        prior = {(r, k): v for addr,r,k,v in exposure.facts if addr.end <= a.start}
        keys = {k for r,k in prior}
        witnessed = {(role, _tokens(term)) for _,role,term in fragment.spans}
        for block in blocks:
            pattern, field, positions, _, count = block
            if field != relation or count != 1 or pattern.count(0) != 1:
                continue
            stack = [(0, 0, (), ())]
            while stack:
                i, j, args, refs = stack.pop()
                if i == len(pattern):
                    if j != len(tokens) or not refs:
                        continue
                    target, = refs
                    missing = ()
                    if target != key:
                        # A repeated but differently addressed mention permits a
                        # conditional reading only. It cannot merge two identities.
                        if (not any(t.casefold() == target.casefold() for t in keys)
                                or not any(any(_spans(_tokens(t), key)) for t in keys)):
                            continue
                        missing = (('identity',),)
                    state = (prior.get((relation, target)),)
                    site = Site(pattern, relation, args, refs, state, a, positions)
                    if site.block == block:
                        yield site, missing
                    continue
                if j == len(tokens):
                    continue
                part = pattern[i]
                if type(part) is str:
                    if part == tokens[j]:
                        stack.append((i+1, j+1, args, refs))
                    continue
                work += 1
                if work > budget:
                    yield None
                    return
                widths = {1}
                widths.update(len(t) for role,t in witnessed
                              if role == part and tokens[j:j+len(t)] == t)
                for width in sorted(widths):
                    span = (' '.join(tokens[j:j+width]),)
                    stack.append((i+1, j+width, args+span if part else args,
                                  refs if part else refs+span))
