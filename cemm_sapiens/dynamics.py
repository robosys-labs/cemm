"""Learn operators from changes in finite relational scenes.

A fact is (symbol, value, ...). All symbols and values are opaque. Positions in
the participants tuple give a local coordinate system for each demonstration.
Nonnegative integer terms address these positions. Negative terms unify with
the observed initial state. Strings in effect positions are constant values.

This module estimates *conditional* distributions over explanations it has
seen. A single hypothesis can have all the relative mass after a weak
observation. Its support is reported separately. No action is executed here.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
from itertools import permutations, product
import json
from math import factorial, fsum, isfinite, log2
from sys import float_info

Fact = tuple[str, ...]
Scene = frozenset[Fact]
Pattern = tuple[str | int, ...]


class SearchLimit(RuntimeError):
    """An exact search exceeded its budget. No partial ranking was issued."""


def _values(values, minimum=0):
    if isinstance(values, (str, bytes)):
        raise ValueError("expected a sequence of symbols")
    result = tuple(values)
    if len(result) < minimum or any(not isinstance(v, str) or not v for v in result):
        raise ValueError("invalid symbol or arity")
    return result


def _scene(facts):
    return frozenset(_values(fact, 2) for fact in facts)


def _key(value):
    return json.dumps(value, separators=(",", ":"))


@dataclass(frozen=True)
class Prediction:
    schema: str
    probability: float
    added: Scene
    removed: Scene
    support: float
    sources: tuple[str, ...]

    def apply(self, state) -> Scene:
        return (_scene(state) - self.removed) | self.added


@dataclass(frozen=True)
class Explanation(Prediction):
    participants: tuple[str, ...]


@dataclass(frozen=True)
class _Operator:
    arity: int
    # If two demonstrated participants coincided, the example gives no
    # grounds for choosing between those slots on a future, distinct pair.
    slots: tuple[int, ...]
    requires: tuple[Pattern, ...]
    remove: tuple[Pattern, ...]
    add: tuple[Pattern, ...]

    @property
    def id(self):
        data = self.arity, self.slots, self.requires, self.remove, self.add
        return sha256(_key(data).encode()).hexdigest()

    def bindings(self, before, after, candidates, complete, budget):
        """Prune role domains by necessary conditions, retaining silent slots."""
        domains = {j: set(candidates) for j in self.slots}
        constraints = [(self.requires, before)]
        if complete:
            constraints.append((self.add, after))
        for patterns, facts in constraints:
            for pattern in patterns:
                hits = [f for f in facts if f[0] == pattern[0] and len(f) == len(pattern)
                        and all(isinstance(t, int) or t == x for t, x in zip(pattern, f))]
                if not hits:
                    return
                for i, term in enumerate(pattern[1:], 1):
                    if term in domains:
                        domains[term].intersection_update(f[i] for f in hits)
        for assignment in product(*(sorted(domain) for domain in domains.values())):
            budget[0] -= 1
            if budget[0] < 0:
                raise SearchLimit("inverse binding search exhausted")
            env = dict(zip(domains, assignment))
            yield tuple(env[j] for j in self.slots)

    def instantiate(self, scene, participants, budget):
        if len(participants) != self.arity or any(
            participants[j] != participants[i] for i, j in enumerate(self.slots)
        ):
            return set()
        rows = [(dict(enumerate(participants)), frozenset())]
        # Bind an old value once, then reuse it across the entire proposed
        # change. Multiple legal witnesses are separate possible futures.
        for pattern in self.requires:
            matches = []
            candidates = [f for f in scene
                          if len(f) == len(pattern) and f[0] == pattern[0]]
            for env, used in rows:
                for fact in candidates:
                    budget[0] -= 1
                    if budget[0] < 0:
                        raise SearchLimit("operator binding search exhausted")
                    if fact in used:
                        continue
                    trial = env.copy()
                    for term, value in zip(pattern[1:], fact[1:]):
                        if isinstance(term, int):
                            term = trial.setdefault(term, value)
                        if term != value:
                            break
                    else:
                        matches.append((trial, used | {fact}))
            if not matches:
                return set()
            rows = matches

        def ground(patterns, env):
            return frozenset(tuple(env[x] if isinstance(x, int) else x for x in row)
                             for row in patterns)

        outcomes = set()
        for env, _ in rows:
            following = (scene - ground(self.remove, env)) | ground(self.add, env)
            outcomes.add((following - scene, scene - following))
        return outcomes


def _induce(before, after, participants, complete, limit):
    removed = before - after if complete else frozenset()
    added = after - before
    if not complete and not added:
        raise ValueError("partial view contains no observed change")
    # Repeated participants impose a local equality. Distinct roles may
    # coincide later unless their preconditions make this impossible.
    roles = {x: participants.index(x) for x in participants}
    slots = tuple(roles[x] for x in participants)
    required = set(removed)
    # A value copied from an unchanged, participant-linked fact can be
    # recovered in a different scene. Keep all links as a conjunction if the
    # demonstration does not disambiguate which supplied the value.
    need = {x for f in added for x in f[1:]} - set(roles)
    need.difference_update(x for f in removed for x in f[1:])
    for fact in before:
        if need.intersection(fact[1:]) and roles.keys() & set(fact[1:]):
            required.add(fact)
    variables = {x for f in required for x in f[1:]} - set(roles)
    # Normalize names even when a demonstration arrives in a different order
    # with fully renamed participants and old values. Only permute variables
    # indistinguishable by their occurrence signatures.
    groups = defaultdict(list)
    for x in variables:
        signature = []
        for sign, facts in enumerate((required, removed, added)):
            for row in facts:
                if x in row[1:]:
                    signature.append(_key((sign, row[0], [
                        roles.get(t, -1 if t == x else -2 if t in variables else t)
                        for t in row[1:]
                    ])))
        groups[tuple(sorted(signature))].append(x)
    orderings = []
    for signature in sorted(groups):
        group = groups[signature]
        if len(group) > 12 or factorial(len(group)) > limit:
            raise SearchLimit("symmetric operator exceeds induction budget")
        limit //= factorial(len(group))
        orderings.append(permutations(group))

    def normalized(order):
        terms = roles.copy()
        for group in order:
            for x in group:
                terms[x] = len(roles) - len(terms) - 1

        def translate(rows):
            return tuple(sorted(((row[0], *(terms.get(t, t) for t in row[1:]))
                                for row in rows), key=_key))

        return translate(required), translate(removed), translate(added)

    patterns = min((normalized(order) for order in product(*orderings)), key=_key)
    return _Operator(len(slots), slots, *patterns)


def _context(scene, participants):
    slots = {v: participants.index(v) for v in participants}
    return frozenset((f[0], *(slots.get(x, x) for x in f[1:])) for f in scene
                     if not slots or any(x in slots for x in f[1:]))


@dataclass(frozen=True)
class _Case:
    schema: str
    cue: str | None
    context: frozenset[Pattern]


class Dynamics:
    """Online evidence for anonymous relational operators and their bindings."""

    def __init__(self, *, limit=100_000):
        if not isinstance(limit, int) or limit < 1:
            raise ValueError("invalid search limit")
        self.limit = limit
        self._operators: dict[str, _Operator] = {}
        self._sources: dict[str, dict[_Case, float]] = {}
        self._serial = 0

    @property
    def schemas(self):
        return tuple(sorted(self._operators))

    def export(self):
        """Serialize anonymous operators and their source-weighted evidence."""
        operators={key:{'arity':op.arity,'slots':list(op.slots),
                        'requires':[list(x) for x in op.requires],
                        'remove':[list(x) for x in op.remove],
                        'add':[list(x) for x in op.add]}
                   for key,op in self._operators.items()}
        sources=[]
        for source,cases in self._sources.items():
            rows=[]
            for case,weight in cases.items():
                rows.append([case.schema,case.cue,[list(x) for x in case.context],weight])
            sources.append([source,rows])
        return {'revision':1,'limit':self.limit,'serial':self._serial,
                'operators':operators,'sources':sources}

    @classmethod
    def load(cls,payload):
        if payload.get('revision')!=1:
            raise ValueError('incompatible dynamics memory')
        model=cls(limit=payload['limit'])
        model._serial=int(payload.get('serial',0))
        for key,row in payload.get('operators',{}).items():
            op=_Operator(int(row['arity']),tuple(row['slots']),
                         tuple(tuple(x) for x in row['requires']),
                         tuple(tuple(x) for x in row['remove']),
                         tuple(tuple(x) for x in row['add']))
            if op.id!=key:
                raise ValueError('corrupt dynamics schema')
            model._operators[key]=op
        for source,rows in payload.get('sources',()):
            if not source or source in model._sources:
                raise ValueError('invalid dynamics source')
            cases={}
            for schema,cue,context,weight in rows:
                if schema not in model._operators:
                    raise ValueError('missing dynamics schema')
                case=_Case(schema,cue,frozenset(tuple(x) for x in context))
                cases[case]=float(weight)
            model._sources[source]=cases
        return model

    def describe(self, schema):
        """Expose induced slot patterns without exposing mutable storage."""
        return vars(self._operators[schema]).copy()

    def observe(self, before, after, participants, *, cue=None, weight=1.0,
                source=None, complete=True) -> str:
        """Induce a transition. Complete snapshots explicitly measure absence.

        For a partial after-view, only new positive observations contribute.
        The caller must ensure those facts were observable in the before-view.
        Alternative bindings can share a source and split its evidence mass.
        A repeated case from the same source revises that case's weight.
        """
        if cue is not None:
            _values((cue,))
        if (not isinstance(complete, bool) or isinstance(weight, bool)
                or not isinstance(weight, (float, int)) or not isfinite(weight)
                or not float_info.min <= weight <= 1):
            raise ValueError("expected completeness flag and normal evidence mass in (0,1]")
        if source is not None:
            _values((source,))
        before, after = _scene(before), _scene(after)
        participants = _values(participants)
        op = _induce(before, after, participants, complete, self.limit)
        case = _Case(op.id, cue, _context(before, participants))
        if source is None:
            while source is None or source in self._sources:
                self._serial += 1
                source = f"#{self._serial}"
        self._operators[case.schema] = op
        self._sources.setdefault(source, {})[case] = float(weight)
        return case.schema

    def observe_many(self, cases, *, source):
        """Marginalize mutually exclusive track assignments for one event.

        Repeated calls with the same source replace the whole group. Stage
        all induction before committing so an invalid branch cannot leave
        an incomplete observation. Empty groups withdraw existing support.
        """
        _values((source,))
        staged = Dynamics(limit=self.limit)
        for before, after, args, cue, weight, complete in cases:
            if 0 <= weight < float_info.min:
                continue
            staged.observe(before, after, args, cue=cue, weight=weight,
                           complete=complete)
        masses = defaultdict(float)
        for rows in staged._sources.values():
            for case, weight in rows.items():
                masses[case] += weight
        self.retract(source)
        if not masses:
            return ()
        total = max(1., fsum(masses.values()))
        self._operators.update(staged._operators)
        self._sources[source] = {case: weight / total for case, weight in masses.items()}
        summary = defaultdict(float)
        for case, weight in self._sources[source].items():
            summary[case.schema] += weight
        return tuple(sorted(summary.items()))

    def retract(self, source):
        """Withdrawing one source withdraws all of its alternative bindings."""
        if self._sources.pop(source, None) is None:
            return False
        active = {c.schema for cases in self._sources.values() for c in cases}
        self._operators = {k: op for k, op in self._operators.items() if k in active}
        return True

    def _admitted(self, cue, schema):
        groups = defaultdict(list)
        for source, cases in self._sources.items():
            denominator = max(1.0, fsum(cases.values()))
            for case, weight in cases.items():
                if (cue is not None and cue != case.cue or
                        schema is not None and schema != case.schema):
                    continue
                groups[case.schema].append((weight / denominator, case.context, source))
        return sorted(groups.items())

    @staticmethod
    def _evidence(context, observations):
        # Context evidence is a nearest-example kernel over participant-linked
        # relations. A shared empty feature gives each compatible demonstration
        # positive weight even when the entire context has changed.
        support = fsum(w for w, _, _ in observations)
        sources = tuple(sorted({s for _, _, s in observations}))
        score = fsum(w * ((1 + len(context & c)) / (1 + len(context | c)))
                     for w, c, _ in observations)
        return score, support, sources

    def predict(self, state, participants, *, cue=None, schema=None):
        """Rank compatible transitions jointly with old-state bindings."""
        scene = _scene(state)
        participants = _values(participants)
        context = _context(scene, participants)
        results = []
        budget = [self.limit]
        for key, observations in self._admitted(cue, schema):
            outcomes = self._operators[key].instantiate(scene, participants, budget)
            if not outcomes:
                continue
            # A scene with more possible witnesses does not make the operator
            # more probable. Divide evidence across its distinct futures.
            score, votes, sources = self._evidence(context, observations)
            for added, removed in outcomes:
                results.append((key, score / len(outcomes), added, removed,
                                votes / len(outcomes), sources))
        total = fsum(row[1] for row in results)
        if any(not row[1] or not row[1] / total for row in results):
            raise SearchLimit("prediction mass outside floating-point range")
        results.sort(key=lambda r: (-r[1], r[0], sorted(r[2]), sorted(r[3])))
        return tuple(Prediction(key, score / total, a, r, votes, sources)
                     for key, score, a, r, votes, sources in results)

    def explain(self, before, after, candidates=None, *, cue=None, schema=None,
                complete=True):
        """Infer role order and operator identity from an unordered contrast.

        Candidates default to all visible argument values in both views. Supply
        a narrower domain when only some are eligible, or additional candidates
        if an unobserved participant could be involved. A complete observation
        must match every change. In a partial view, additions must be accounted
        for and persistent, observed facts must survive. The caller must ensure
        newly visible values are genuine changes. An empty result signals no
        applicable explanation, and never adds evidence to the model.

        The prior is uniform over possible assignments per operator. Each
        assignment splits its mass over its possible futures. Pruning domains
        does not increase the prior of the remaining assignments.
        """
        if not isinstance(complete, bool):
            raise ValueError("invalid completeness flag")
        before, after = _scene(before), _scene(after)
        if not complete and not after - before:
            return ()
        if candidates is None:
            candidates = {x for f in before | after for x in f[1:]}
        candidates = set(_values(candidates))
        budget, results = [self.limit], []
        for key, observations in self._admitted(cue, schema):
            op = self._operators[key]
            assignments = len(candidates) ** len(set(op.slots))
            matches = []
            for roles in op.bindings(before, after, candidates, complete, budget):
                outcomes = op.instantiate(before, roles, budget)
                for a, r in outcomes:
                    expected = (before - r) | a
                    compatible = expected == after if complete else after <= expected
                    if not compatible:
                        continue
                    score, votes, sources = self._evidence(_context(before, roles),
                                                          observations)
                    denominator = assignments * len(outcomes)
                    if denominator.bit_length() > float_info.max_exp - 1:
                        raise SearchLimit("inverse prior outside floating-point range")
                    matches.append((score / denominator, roles, a, r, votes, sources))
            for score, roles, a, r, votes, sources in matches:
                results.append((key, score, roles, a, r, votes / len(matches), sources))
        total = fsum(row[1] for row in results)
        if any(not row[1] or not row[1] / total for row in results):
            raise SearchLimit("inverse mass outside floating-point range")
        results.sort(key=lambda r: (-r[1], r[0], r[2], sorted(r[3]), sorted(r[4])))
        return tuple(Explanation(key, score / total, a, r, votes, sources, roles)
                     for key, score, roles, a, r, votes, sources in results)

    def choose_experiment(self, state, participants, cues):
        """Select a cue whose predicted observable changes separate branches.

        The entropy is relative to the learned deterministic alternatives.
        Distinct operators yielding the same observable scene cannot be
        distinguished by this intervention.
        """
        best, gain = None, 0.0
        state, participants = _scene(state), _values(participants)
        for cue in sorted(set(_values(cues))):
            masses = defaultdict(float)
            for p in self.predict(state, participants, cue=cue):
                masses[p.added, p.removed] += p.probability
            if len(masses) < 2:
                continue
            bits = -fsum(p * log2(p) for p in masses.values() if p)
            if bits > gain:
                best, gain = cue, bits
        return best
