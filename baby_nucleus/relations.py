"""Bounded source-evidence joins over native semantic readings.

An observation group contains mutually exclusive readings; selecting a single
reading for multiple patterns is allowed, selecting different readings from the
same group is not. This module never asserts a claim or executes an event.

`join(groups, patterns)` returns JoinResult. Each JoinMatch preserves variable
bindings, source-evidence ids, selected (group, alternative) coordinates, and
whether its interpretation is supported or merely a candidate. A literal role
constraint may be a string label or Mention; a string beginning with `?` is a
shared variable.  Goal.scope must equal the matched frame's scope.
"""
from dataclasses import dataclass, replace
from .model import Goal, Mention, Reading


@dataclass(frozen=True)
class JoinMatch:
    status: str
    bindings: tuple[tuple[str, Mention], ...]
    evidence: tuple[int, ...]
    choices: tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class JoinResult:
    status: str
    matches: tuple[JoinMatch, ...]
    exhausted: bool
    work: int


class _Budget(Exception):
    pass


def _keys(mention):
    """Identity is typed: distinct witnesses never merge by a shared label."""
    identity = getattr(mention, 'identity', None)
    for reading in mention.readings:
        if reading == 'entity' and identity is not None:
            key = (reading, 'identity', identity)
        else:
            key = (reading, 'label', mention.label.casefold())
        # A kind alternative has no individual identity even when the same
        # mention also carries a source-local entity witness.
        changes = {'readings': (reading,)}
        if reading != 'entity' and hasattr(mention, 'identity'):
            changes['identity'] = None
        yield key, replace(mention, **changes)


def join(groups, patterns, *, max_work=4096):
    """Join Goal patterns without asserting them; empty inputs return open.

    Named entities are keyed by their entity label unless an explicit identity
    is supplied. Kind and entity readings are distinct. Source-local witness
    identities must be supplied by the reading producer; equal bare labels are
    not substituted for distinct explicit witness ids. Inputs are copied only
    within the work budget. Exhaustion discards all partial matches.
    """
    if type(max_work) is not int or max_work < 1:
        raise ValueError('max_work must be a positive integer')
    work = 0
    def spend():
        nonlocal work
        if work >= max_work:
            raise _Budget
        work += 1
    try:
        observations = []
        for group in groups:
            spend()
            alternatives = []
            for reading in group:
                spend()
                if not isinstance(reading, Reading):
                    raise TypeError('groups must contain Reading objects')
                alternatives.append(reading)
            observations.append(tuple(alternatives))
        goals = []
        for pattern in patterns:
            spend()
            if not isinstance(pattern, Goal):
                raise TypeError('patterns must contain Goal objects')
            goals.append(pattern)
        if not goals:
            return JoinResult('open', (), False, work)
        # Branch: variable -> (typed identity, narrowed Mention), selected
        # group -> alternative, evidence ids, and uncertainty.
        branches = [({}, {}, (), False)]
        for pattern in goals:
            next_branches = []
            for bindings, choices, evidence, prior_uncertain in branches:
                for group_index, alternatives in enumerate(observations):
                    for alternative_index, reading in enumerate(alternatives):
                        spend()
                        if group_index in choices and choices[group_index] != alternative_index:
                            continue
                        frame = reading.frame
                        if frame.predicate != pattern.predicate or frame.scope != pattern.scope:
                            continue
                        role_map = dict(frame.roles)
                        uncertain = (prior_uncertain or len(alternatives) > 1 or bool(reading.open_terms)
                                     or any(len(mention.readings) != 1 for _,mention in frame.roles))
                        candidates = [(bindings, uncertain)]
                        for role, expected in pattern.roles:
                            spend()
                            actual = role_map.get(role)
                            if actual is None:
                                candidates = []
                                break
                            if isinstance(expected, str) and expected.startswith('?'):
                                if len(expected) == 1:
                                    raise ValueError('empty variable name')
                                expanded = []
                                for current, candidate_uncertain in candidates:
                                    for key, narrowed in _keys(actual):
                                        spend()
                                        if expected in current:
                                            if current[expected][0] == key:
                                                expanded.append((current, candidate_uncertain))
                                        else:
                                            copy = dict(current)
                                            copy[expected] = (key, narrowed)
                                            expanded.append((copy, candidate_uncertain))
                                candidates = expanded
                            elif isinstance(expected, str):
                                if actual.label.casefold() != expected.casefold():
                                    candidates = []
                            elif isinstance(expected, Mention):
                                expected_keys = set()
                                for key,_ in _keys(expected):
                                    spend()
                                    expected_keys.add(key)
                                matching = []
                                for key,_ in _keys(actual):
                                    spend()
                                    if key in expected_keys:
                                        matching.append(key)
                                if not matching:
                                    candidates = []
                                elif len(expected.readings) > 1:
                                    candidates = [(current, True) for current,_ in candidates]
                            else:
                                raise TypeError('a role constraint must be a label, variable, or Mention')
                            if not candidates:
                                break
                        for updated, candidate_uncertain in candidates:
                            spend()
                            new_choices = dict(choices)
                            new_choices[group_index] = alternative_index
                            new_evidence = tuple(dict.fromkeys((*evidence,*reading.evidence)))
                            next_branches.append((updated,new_choices,new_evidence,candidate_uncertain))
            branches = next_branches
            if not branches:
                return JoinResult('open', (), False, work)
        matches = []
        seen = set()
        for bindings, choices, evidence, uncertain in branches:
            spend()
            matched = JoinMatch('candidate' if uncertain else 'supported',
                                tuple((name, value[1]) for name,value in sorted(bindings.items())),
                                evidence, tuple(sorted(choices.items())))
            if matched not in seen:
                seen.add(matched)
                matches.append(matched)
        status = 'supported' if any(m.status == 'supported' for m in matches) else 'candidate'
        return JoinResult(status,tuple(matches),False,work)
    except _Budget:
        return JoinResult('exhausted', (), True, work)
