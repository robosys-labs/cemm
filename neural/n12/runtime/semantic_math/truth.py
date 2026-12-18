"""Bounded signed-evidence projection over CEMM's five application shapes.

Inputs are externally admitted/projected evidence, not automatic admissions.
Support/denial are information states, not probabilities or objective truth.
Rules have explicit signed premises, no absence-as-negation or existential
generation. Explicit scoped witnesses preserve unknown-entity co-reference.
Positive patterns may constrain a subset of roles. Negative patterns require
the exact role-key set: denying a richer description does not deny every less
specified event or relation. Explicit rules can license additional entailments.
Ground event queries use the same positive role projection; a broad denial
opposes its specializations without weakening a specific denial.
Each call rebuilds a least fixed point from active roots, so unsupported cycles
vanish after retraction. This is not a full FDE calculus or a theorem prover.
An incomplete view preserves partial evidence but cannot certify settlement.
"""
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass, field
from hashlib import sha256

from .programs import Ref
from .spatial import Box, Vector
from .values import Quantity, TIME
from .limits import check_limit

OPERATORS = frozenset(("op:designation", "op:type", "op:relation", "op:state", "op:event"))
EVIDENCE_MODES = frozenset(("admitted", "attributed", "hypothetical"))


def _ref(value):
    if not isinstance(value, str) or not value:
        raise ValueError("expected a nonempty reference")
    return value


def _time(value):
    if not isinstance(value, Quantity) or value.dimension != TIME or value.value < 0:
        raise ValueError("expected a nonnegative model time")


@dataclass(frozen=True)
class Var:
    name: str

    def __post_init__(self):
        _ref(self.name)


@dataclass(frozen=True)
class Witness:
    """An individuated unknown, shared only by explicit scope/name identity.

    Unlike a rule variable this is a ground term. It permits co-reference
    without inventing a known entity or identifying unrelated unknowns.
    """

    scope: str
    name: str

    def __post_init__(self):
        _ref(self.scope)
        _ref(self.name)


def _term_key(value):
    if isinstance(value, Var):
        return ("variable", value.name)
    if isinstance(value, Witness):
        return ("witness", value.scope, value.name)
    if isinstance(value, Ref):
        return ("reference", value.value)
    if isinstance(value, Quantity):
        return ("quantity", value.dimension, value.value)
    if isinstance(value, Box):
        return ("region", value.frame, tuple(map(_term_key, value.low)), tuple(map(_term_key, value.high)))
    if isinstance(value, Vector):
        return ("vector", value.frame, tuple(map(_term_key, value.components)))
    if type(value) is bool:
        return ("boolean", value)
    if isinstance(value, str):
        return ("literal", value)
    raise TypeError("unsupported semantic term")


@dataclass(frozen=True, eq=False)
class Atom:
    operator: str
    args: tuple[tuple[str, object], ...]
    _key: tuple = field(init=False, repr=False)

    def __post_init__(self):
        if self.operator not in OPERATORS:
            raise ValueError("unknown foundational application shape")
        raw_pairs = tuple(self.args)
        check_limit("atom_arguments", len(raw_pairs), "application role budget exceeded")
        if any(not isinstance(x, (tuple, list)) or len(x) != 2 for x in raw_pairs):
            raise ValueError("invalid or excessive application roles")
        pairs = tuple(tuple(x) for x in raw_pairs)
        for role, value in pairs:
            _ref(role)
            _term_key(value)
        if len(dict(pairs)) != len(pairs):
            raise ValueError("duplicate application role")
        pairs = tuple(sorted(pairs))
        object.__setattr__(self, "args", pairs)
        object.__setattr__(self, "_key", (self.operator, tuple((r, _term_key(v)) for r, v in pairs)))

    def __hash__(self):
        return hash(self._key)

    def __eq__(self, other):
        return isinstance(other, Atom) and self._key == other._key

    @property
    def ground(self):
        return not any(isinstance(value, Var) for _, value in self.args)


def atom(operator, **roles):
    return Atom(operator, tuple(roles.items()))


@dataclass(frozen=True)
class Literal:
    atom: Atom
    positive: bool = True

    def __post_init__(self):
        if not isinstance(self.atom, Atom) or type(self.positive) is not bool:
            raise TypeError("literal requires an atom and Boolean polarity")


@dataclass(frozen=True)
class Validity:
    start: Quantity
    end: Quantity | None = None

    def __post_init__(self):
        _time(self.start)
        if self.end is not None:
            _time(self.end)
            if self.end <= self.start:
                raise ValueError("a finite interval must have positive duration")

    def includes(self, at):
        _time(at)
        return at == self.start if self.end is None else self.start <= at < self.end


@dataclass(frozen=True)
class Evidence:
    ref: str
    literal: Literal
    context: str
    validity: Validity
    acquired_at: Quantity
    source_ref: str
    placement_ref: str
    retracted_at: Quantity | None = None
    mode: str = "admitted"
    parents: tuple[str, ...] = ()

    def __post_init__(self):
        for ref in (self.ref, self.context, self.source_ref, self.placement_ref):
            _ref(ref)
        if not isinstance(self.literal, Literal) or not self.literal.atom.ground:
            raise ValueError("evidence must be a ground literal")
        if not isinstance(self.validity, Validity):
            raise TypeError("evidence requires explicit validity")
        if self.mode not in EVIDENCE_MODES:
            raise ValueError("unknown evidence placement mode")
        if isinstance(self.parents, str):
            raise TypeError("parent support must be a collection of evidence references")
        object.__setattr__(self, "parents", tuple(self.parents))
        check_limit("evidence_parents", len(self.parents), "parent support budget exceeded")
        if len(set(self.parents)) != len(self.parents):
            raise ValueError("duplicate or excessive parent support")
        for parent in self.parents:
            _ref(parent)
            if parent == self.ref:
                raise ValueError("evidence cannot support itself")
        object.__setattr__(self, "parents", tuple(sorted(self.parents)))
        _time(self.acquired_at)
        if self.retracted_at is not None:
            _time(self.retracted_at)
            if self.retracted_at < self.acquired_at:
                raise ValueError("retraction cannot precede acquisition")


@dataclass(frozen=True)
class Rule:
    ref: str
    premises: tuple[Literal, ...]
    conclusion: Literal
    generation: int
    definition_ref: str
    kind: str = "constitutive"

    def __post_init__(self):
        _ref(self.ref)
        _ref(self.definition_ref)
        if self.kind not in ("constitutive", "constraint", "empirical"):
            raise ValueError("unknown rule kind")
        if type(self.generation) is not int or self.generation < 0:
            raise ValueError("invalid authority generation")
        object.__setattr__(self, "premises", tuple(self.premises))
        check_limit("rule_premises", len(self.premises), "rule premise budget exceeded")
        if not all(isinstance(x, Literal) for x in (*self.premises, self.conclusion)):
            raise ValueError("invalid rule premises")
        bound = {v.name for p in self.premises for _, v in p.atom.args if isinstance(v, Var)}
        head = {v.name for _, v in self.conclusion.atom.args if isinstance(v, Var)}
        if not head <= bound:
            raise ValueError("conclusion variables must be bound by premises")


@dataclass(frozen=True)
class Proof:
    """Reference-Python diagnostic identity, not a cross-version proof-ID ABI."""

    ref: str
    conclusion: Literal
    premises: tuple[Literal, ...] = ()
    source_evidence: tuple[str, ...] = ()
    rule_ref: str | None = None
    definition_ref: str | None = None


@dataclass(frozen=True)
class StateConflict:
    subject: object
    dimension: object
    values: tuple[object, ...]


@dataclass(frozen=True)
class TruthView:
    literals: frozenset[Literal]
    proofs: tuple[Proof, ...]
    complete: bool
    frontiers: tuple[str, ...]
    state_conflicts: tuple[StateConflict, ...]
    context: str
    at: Quantity
    known_at: Quantity
    generation: int

    @property
    def positive(self):
        return frozenset(x.atom for x in self.literals if x.positive)

    @property
    def negative(self):
        return frozenset(x.atom for x in self.literals if not x.positive)

    def status(self, proposition):
        if not isinstance(proposition, Atom) or not proposition.ground:
            raise ValueError("truth status requires a ground proposition")
        if proposition.operator == "op:event":
            # Event descriptions allow positive subsets and broad denials.
            positive = any(fact.positive and _entails_description(fact.atom, proposition) for fact in self.literals)
            negative = any(not fact.positive and _entails_description(proposition, fact.atom) for fact in self.literals)
        else:
            # Every other foundational application has exact-role entailment.
            # The frozenset already provides a native hashed lookup.
            positive = Literal(proposition) in self.literals
            negative = Literal(proposition, False) in self.literals
        return ("conflict" if negative else "supported") if positive else ("denied" if negative else "unknown")

    @property
    def conflicts(self):
        """Supported atoms opposed by an exact or broader event denial."""
        positive, negative = self.positive, self.negative
        opposed = set(positive & negative)
        # For event subset entailment, restrict broad denials to their actual
        # role values before checking the full native match. No N x M scan.
        event_facts = (Literal(fact) for fact in positive if fact.operator == "op:event")
        index = _fact_index(event_facts)
        for denial in negative:
            if denial.operator == "op:event":
                for fact in _candidates(index, Literal(denial), {}):
                    if _entails_description(fact.atom, denial):
                        opposed.add(fact.atom)
        return frozenset(opposed)


def _entails_description(specific, general):
    if specific == general:
        return True
    if specific.operator != "op:event" or general.operator != "op:event":
        return False
    # Positive projection drops constraints; denial reverses that direction.
    # A denial of (event, object, tool) never denies (event, object).
    return _match(Literal(general), Literal(specific), {}) is not None


def _match(pattern, fact, bindings):
    if pattern.positive != fact.positive or pattern.atom.operator != fact.atom.operator:
        return None
    actual_roles = dict(fact.atom.args)
    expected_roles = {r for r, _ in pattern.atom.args}
    if not expected_roles <= actual_roles.keys():
        return None
    if not pattern.positive and expected_roles != actual_roles.keys():
        return None
    output = dict(bindings)
    for role, expected in pattern.atom.args:
        actual = actual_roles[role]
        if isinstance(expected, Var):
            if expected.name in output and _term_key(output[expected.name]) != _term_key(actual):
                return None
            output[expected.name] = actual
        elif _term_key(expected) != _term_key(actual):
            return None
    return output


def _instance(literal, bindings):
    return Literal(Atom(literal.atom.operator, tuple(
        (r, bindings[v.name] if isinstance(v, Var) else v) for r, v in literal.atom.args)), literal.positive)


def _conflicts(literals, exclusive):
    slots = {}
    for literal in literals:
        roles = dict(literal.atom.args)
        if not literal.positive or literal.atom.operator != "op:state":
            continue
        if not {"role:subject", "role:dimension", "role:value"} <= roles.keys():
            continue
        subject, dimension, value = (roles[k] for k in ("role:subject", "role:dimension", "role:value"))
        if _term_key(dimension) not in exclusive:
            continue
        key = (_term_key(subject), _term_key(dimension))
        slots.setdefault(key, (subject, dimension, {}))[2][_term_key(value)] = value
    return tuple(StateConflict(s, d, tuple(values[k] for k in sorted(values)))
                 for _, (s, d, values) in sorted(slots.items()) if len(values) > 1)


class _Budget(Exception):
    pass


def _validate_context_modes(placements, context_modes=None):
    """Validate opaque context identities; names themselves carry no authority."""
    if context_modes is not None and not isinstance(context_modes, Mapping):
        raise TypeError("context modes must be an explicit mapping")
    registered = {} if context_modes is None else dict(context_modes)
    for context, mode in registered.items():
        _ref(context)
        if mode not in EVIDENCE_MODES:
            raise ValueError("unknown registered context mode")
    seen = {}
    for context, mode in placements:
        _ref(context)
        if mode not in EVIDENCE_MODES:
            raise ValueError("unknown evidence placement mode")
        if context_modes is not None and registered.get(context) != mode:
            raise ValueError("unregistered or incompatible context placement mode")
        if context in seen and seen[context] != mode:
            raise ValueError("a context identity cannot mix evidence modes")
        seen[context] = mode


def _active_evidence(evidence, known_at):
    """Rooted support at knowledge time, independently of claim valid time.

    A report about tomorrow can support attributed content about yesterday.
    Withdrawing that report removes its support at every content valid time.
    Missing or cyclic source dependencies are rejected, never treated as roots.
    """
    by_ref = {item.ref: item for item in evidence}
    children, remaining = {}, {}
    for item in evidence:
        remaining[item.ref] = len(item.parents)
        for parent in item.parents:
            if parent not in by_ref:
                raise ValueError("missing parent evidence: " + parent)
            children.setdefault(parent, []).append(item.ref)
    ready = deque(sorted(ref for ref, count in remaining.items() if not count))
    active, visited = set(), 0
    while ready:
        ref = ready.popleft()
        item = by_ref[ref]
        visited += 1
        if (item.acquired_at <= known_at
                and (item.retracted_at is None or known_at < item.retracted_at)
                and all(parent in active for parent in item.parents)):
            active.add(ref)
        for child in children.get(ref, ()):
            remaining[child] -= 1
            if not remaining[child]:
                ready.append(child)
    if visited != len(evidence):
        raise ValueError("cyclic parent evidence support")
    return active



def _fact_index(facts):
    """Ephemeral indexes for a single immutable projection round.

    Indexing every typed role (rather than English predicates) lets known
    constants and earlier variable bindings select the smallest candidate
    bucket. All matches still pass through the native signed/role matcher.
    """
    by_shape, by_role = {}, {}
    for fact in sorted(facts, key=lambda x: (x.atom._key, x.positive)):
        shape = (fact.atom.operator, fact.positive)
        by_shape.setdefault(shape, []).append(fact)
        for role, value in fact.atom.args:
            by_role.setdefault((shape, role, _term_key(value)), []).append(fact)
    return by_shape, by_role


def _candidates(index, pattern, bindings):
    shape = (pattern.atom.operator, pattern.positive)
    matches = index[0].get(shape, ())
    for role, term in pattern.atom.args:
        if isinstance(term, Var):
            if term.name not in bindings:
                continue
            term = bindings[term.name]
        bucket = index[1].get((shape, role, _term_key(term)), ())
        if len(bucket) < len(matches):
            matches = bucket
            if not matches:
                break
    return matches


def project(evidence, rules, context, at, known_at, generation, max_facts=256,
            max_rounds=16, exclusive_dimensions=frozenset(), max_proofs=1024, max_matches=4096,
            context_modes=None):
    """Rebuild a bounded context/time projection; no mutation or admission.

    end=None denotes a point, not infinite persistence. Proofs name premise
    literals whose alternative proof records lead to active root evidence. Rule
    dependencies may be cyclic, but every supported literal is root-grounded.
    A proof budget can omit alternatives; complete=False exposes that limitation.
    An explicit context_modes registry enforces placement authority. Without it,
    retained evidence still cannot mix modes under one context identity. Empirical
    rules require a separate prediction/simulation path, never factual closure.
    """
    _ref(context)
    _time(at)
    _time(known_at)
    if type(generation) is not int or generation < 0:
        raise ValueError("invalid authority generation")
    if any(type(n) is not int or n < 1 for n in (max_facts, max_rounds, max_proofs, max_matches)):
        raise ValueError("budgets must be positive integers")
    evidence, rules = tuple(evidence), tuple(rules)
    check_limit("projection_evidence", len(evidence), "input projection budget exceeded")
    check_limit("projection_rules", len(rules), "input projection budget exceeded")
    if not all(isinstance(x, Evidence) for x in evidence) or not all(isinstance(x, Rule) for x in rules):
        raise TypeError("expected evidence and rule records")
    for rule in rules:
        check_limit("rule_premises", len(rule.premises), "rule premise budget exceeded")
    if len({x.ref for x in evidence}) != len(evidence) or len({x.ref for x in rules}) != len(rules):
        raise ValueError("duplicate evidence or rule identity")
    if any(rule.generation != generation for rule in rules):
        raise ValueError("stale rule authority generation")
    if any(rule.kind == "empirical" for rule in rules):
        raise ValueError("empirical rules cannot enter factual closure")
    _validate_context_modes(((item.context, item.mode) for item in evidence), context_modes)
    if context_modes is not None and context not in context_modes:
        raise ValueError("unregistered projection context")
    active = _active_evidence(evidence, known_at)
    exclusive = {_term_key(x) for x in exclusive_dimensions}
    facts, proofs, frontiers, attempts = set(), {}, [], 0

    def add(literal, premises=(), sources=(), rule=None):
        key = (literal, premises, sources, None if rule is None else (rule.ref, rule.definition_ref))
        ref = "proof:" + sha256(repr(key).encode()).hexdigest()[:24]
        if ref in proofs:
            return False
        if literal not in facts and len(facts) >= max_facts:
            raise _Budget("fact_budget")
        if len(proofs) >= max_proofs:
            raise _Budget("proof_budget")
        novel = literal not in facts
        facts.add(literal)
        proofs[ref] = Proof(ref, literal, premises, sources,
                            None if rule is None else rule.ref, None if rule is None else rule.definition_ref)
        return novel

    try:
        for item in sorted(evidence, key=lambda x: x.ref):
            if item.context == context and item.validity.includes(at) and item.ref in active:
                add(item.literal, sources=(item.ref,))
        # Within this projection, each rule match is enumerated when the last
        # of its supporting facts first becomes available. Earlier premises
        # match old facts, the pivot matches the previous round's new facts,
        # and later premises match the complete snapshot. This partitions
        # alternative proof paths without losing any source dependencies.
        delta, old = set(facts), set()
        ordered_rules = sorted(rules, key=lambda x: x.ref)
        for round_index in range(max_rounds):
            if not ordered_rules:
                break
            delta_index = _fact_index(delta)
            # Skip rules that cannot consume anything learned last round.
            # Unchanged evidence never needs to be rejoined with itself.
            applicable = [(rule, tuple(pivot for pivot, premise in enumerate(rule.premises)
                        if _candidates(delta_index, premise, {}))) for rule in ordered_rules]
            applicable = [(rule, pivots) for rule, pivots in applicable
                          if pivots or (not rule.premises and round_index == 0)]
            if not applicable:
                break
            all_index = _fact_index(facts)
            old_index = _fact_index(old) if any(any(p > 0 for p in pivots) for _, pivots in applicable) else ({}, {})
            derived = set()
            for rule, pivots in applicable:
                if not rule.premises:
                    conclusion = _instance(rule.conclusion, {})
                    if add(conclusion, rule=rule):
                        derived.add(conclusion)
                    continue
                for pivot in pivots:
                    matches = [({}, ())]
                    for position, premise in enumerate(rule.premises):
                        index = old_index if position < pivot else delta_index if position == pivot else all_index
                        extended = []
                        for bindings, parents in matches:
                            for candidate in _candidates(index, premise, bindings):
                                attempts += 1
                                if attempts > max_matches:
                                    raise _Budget("match_budget")
                                bound = _match(premise, candidate, bindings)
                                if bound is not None:
                                    extended.append((bound, parents + (candidate,)))
                        matches = extended
                        if not matches:
                            break
                    for bindings, parents in matches:
                        conclusion = _instance(rule.conclusion, bindings)
                        if add(conclusion, parents, rule=rule):
                            derived.add(conclusion)
            if not derived:
                break
            old.update(delta)
            delta = derived
        else:
            frontiers.append("round_budget")
    except _Budget as error:
        frontiers.append(str(error))
    return TruthView(frozenset(facts), tuple(proofs[k] for k in sorted(proofs)), not frontiers,
                     tuple(frontiers), _conflicts(facts, exclusive), context, at, known_at, generation)
