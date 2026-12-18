"""Open event descriptions and immediate scoped consequence proposals.

This layer consumes structured interpretations and externally validated placement
metadata. It does not parse language, authenticate authority, admit world facts,
invoke physical adapters or run a future simulation. Embedded content requires
its own attribution; an outer communication occurrence never asserts its content.
"""
from dataclasses import dataclass, replace
from collections.abc import Mapping
from hashlib import sha256
import json
from types import MappingProxyType

from .programs import Ref
from .limits import check_limit
from .truth import (
    Atom, Evidence, Literal, Rule, TruthView, Validity, Var, atom, project,
    _instance, _match, _term_key, _validate_context_modes,
)
from .values import Quantity, TIME


def _ref(value):
    if not isinstance(value, str) or not value:
        raise ValueError("expected a nonempty reference")


@dataclass(frozen=True)
class Placement:
    context: str
    mode: str
    receipt_ref: str

    def __post_init__(self):
        _ref(self.context)
        _ref(self.receipt_ref)
        if self.mode not in ("attributed", "admitted", "hypothetical"):
            raise ValueError("unknown placement mode")


@dataclass(frozen=True)
class Statement:
    ref: str
    literal: Literal
    validity: Validity

    def __post_init__(self):
        _ref(self.ref)
        if not isinstance(self.literal, Literal) or not self.literal.atom.ground:
            raise ValueError("a statement requires ground interpreted content")
        if not isinstance(self.validity, Validity):
            raise TypeError("statement requires explicit validity")


@dataclass(frozen=True)
class Content:
    ref: str
    statements: tuple[Statement, ...]
    placement: Placement | None = None

    def __post_init__(self):
        _ref(self.ref)
        object.__setattr__(self, "statements", tuple(self.statements))
        check_limit("embedded_statements", len(self.statements), "embedded content budget exceeded")
        if not all(isinstance(x, Statement) for x in self.statements):
            raise ValueError("invalid or excessive embedded content")
        if self.placement is not None:
            if not isinstance(self.placement, Placement):
                raise TypeError("embedded content requires explicit placement metadata")
            if self.placement.mode == "admitted":
                raise ValueError("embedded content needs attribution; independent admission is a separate assertion")


@dataclass(frozen=True)
class EventDescription:
    description_ref: str
    occurrence_ref: str
    kind: Ref | None
    roles: object
    at: Quantity
    aspect: Ref | None = None
    positive: bool = True
    content: Content | None = None

    def __post_init__(self):
        _ref(self.description_ref)
        _ref(self.occurrence_ref)
        if self.kind is not None and not isinstance(self.kind, Ref):
            raise TypeError("event kind must be an opaque reference or unresolved")
        if self.aspect is not None and not isinstance(self.aspect, Ref):
            raise TypeError("aspect must be a semantic reference")
        if not isinstance(self.at, Quantity) or self.at.dimension != TIME or self.at.value < 0:
            raise ValueError("event requires a nonnegative outcome time")
        if type(self.positive) is not bool:
            raise TypeError("event polarity must be Boolean")
        # Validate named operands before constructing a mapping. A list of role
        # pairs is supported, but duplicate participants must never be silently
        # discarded by dict(...), even when both fillers happen to be equal.
        pairs = tuple(self.roles.items()) if isinstance(self.roles, Mapping) else tuple(self.roles)
        roles = dict(Atom("op:event", pairs).args)
        if set(roles) & {"role:event", "role:event_type", "role:aspect", "role:content"}:
            raise ValueError("reserved event fields cannot be overwritten by operands")
        object.__setattr__(self, "roles", MappingProxyType(roles))
        if self.content is not None and not isinstance(self.content, Content):
            raise TypeError("invalid embedded content")
        self.literal  # Validate the term/role grammar without requiring every operand.

    @property
    def literal(self):
        args = {"role:event": Ref(self.occurrence_ref), **self.roles}
        if self.kind is not None:
            args["role:event_type"] = self.kind
        if self.aspect is not None:
            args["role:aspect"] = self.aspect
        if self.content is not None:
            args["role:content"] = Ref(self.content.ref)
        return Literal(atom("op:event", **args), self.positive)

    @property
    def evidence_literal(self):
        """Project known positive roles; never broaden a partial negative claim."""
        literal = self.literal
        if not literal.positive and not literal.atom.ground:
            return None
        return Literal(Atom(literal.atom.operator, tuple(
            (role, value) for role, value in literal.atom.args if not isinstance(value, Var))), self.positive)


@dataclass(frozen=True)
class Packet:
    ref: str
    source_ref: str
    interpretation_ref: str
    placement: Placement
    acquired_at: Quantity
    events: tuple[EventDescription, ...] = ()
    statements: tuple[Statement, ...] = ()
    force: str = "claim"

    def __post_init__(self):
        for value in (self.ref, self.source_ref, self.interpretation_ref, self.force):
            _ref(value)
        if not isinstance(self.placement, Placement):
            raise TypeError("a packet requires placement metadata")
        if not isinstance(self.acquired_at, Quantity) or self.acquired_at.dimension != TIME or self.acquired_at.value < 0:
            raise ValueError("packet requires acquisition time")
        object.__setattr__(self, "events", tuple(self.events))
        object.__setattr__(self, "statements", tuple(self.statements))
        check_limit("interpretation_events", len(self.events), "interpretation event budget exceeded")
        check_limit("interpretation_statements", len(self.statements), "interpretation statement budget exceeded")
        if not all(isinstance(x, EventDescription) for x in self.events) or not all(isinstance(x, Statement) for x in self.statements):
            raise TypeError("invalid interpreted applications")
        if len({x.description_ref for x in self.events}) != len(self.events):
            raise ValueError("duplicate description identity")


@dataclass(frozen=True)
class EventDefinition:
    ref: str
    kind: Ref
    generation: int
    rules: tuple[Rule, ...] = ()
    immediate_coverage: str = "partial"
    functional_roles: frozenset[str] = frozenset()

    def __post_init__(self):
        _ref(self.ref)
        if not isinstance(self.kind, Ref) or type(self.generation) is not int or self.generation < 0:
            raise ValueError("invalid definition identity/generation")
        object.__setattr__(self, "rules", tuple(self.rules))
        if isinstance(self.functional_roles, str):
            raise TypeError("functional roles must be a collection of references")
        object.__setattr__(self, "functional_roles", frozenset(self.functional_roles))
        for role in self.functional_roles:
            _ref(role)
        if self.immediate_coverage not in ("partial", "complete"):
            raise ValueError("invalid declared immediate coverage")
        check_limit("definition_rules", len(self.rules), "definition rule budget exceeded")
        if any(not isinstance(r, Rule) or r.generation != self.generation
               or r.definition_ref != self.ref for r in self.rules):
            raise ValueError("rules must belong to the declared definition/generation")


@dataclass(frozen=True)
class EventFrontier:
    kind: str
    target_ref: str
    detail: str


@dataclass(frozen=True)
class ConsequenceResult:
    packet: Packet
    represented: tuple[Literal, ...]
    evidence: tuple[Evidence, ...]
    view: TruthView
    coverage: tuple[tuple[str, str], ...]
    frontiers: tuple[EventFrontier, ...]

    @property
    def complete(self):
        """No local coverage/conflict frontier; not a certificate of world truth."""
        return self.view.complete and not self.frontiers


def _dependents(view, target):
    edges = {}
    for proof in view.proofs:
        for premise in proof.premises:
            edges.setdefault(premise, set()).add(proof.conclusion)
    seen, pending = {target}, [target]
    while pending:
        for child in edges.get(pending.pop(), ()):
            if child not in seen:
                seen.add(child)
                pending.append(child)
    return seen


def _evidence_ref(packet_ref, *parts):
    encoded = json.dumps((packet_ref, *parts), ensure_ascii=True, separators=(",", ":"))
    return "evidence:" + sha256(encoded.encode("ascii")).hexdigest()


class _CoverageBudget(Exception):
    pass


def _unsettled_rules(view, rules, dependents, max_checks):
    """Conservative coverage per event-grounded guarded rule application.

    A fired rule does not settle another guard or another unbound application.
    Free variables beyond an event-dependent anchor leave an explicit frontier:
    a finite list of observed bindings does not close an open-world domain.
    """
    unsettled, checks = [], 0
    dependents = tuple(sorted(dependents, key=lambda fact: (fact.atom._key, fact.positive)))

    def charge(amount=1):
        nonlocal checks
        checks += amount
        if checks > max_checks:
            raise _CoverageBudget

    for rule in rules:
        anchors = {}
        for premise in rule.premises:
            for fact in dependents:
                charge()
                bindings = _match(premise, fact, {})
                if bindings is not None:
                    anchors[tuple(sorted((name, _term_key(value)) for name, value in bindings.items()))] = bindings
        if not anchors:
            unsettled.append((rule.ref, "No event-grounded premise settles this rule."))
            continue
        for bindings in anchors.values():
            uncertain, excluded = False, False
            for premise in rule.premises:
                if any(isinstance(value, Var) and value.name not in bindings for _, value in premise.atom.args):
                    uncertain = True
                    continue
                instance = _instance(premise, bindings)
                charge(2 * len(view.literals))  # Bound both support and opposition scans.
                supported = any(_match(instance, fact, {}) is not None for fact in view.literals)
                if instance.positive:
                    opposed = view.status(instance.atom) in ("denied", "conflict")
                else:
                    opposed = any(_match(Literal(instance.atom), fact, {}) is not None for fact in view.literals)
                if opposed and not supported:
                    excluded = True
                    break
                if not supported or opposed:
                    uncertain = True
            if uncertain and not excluded:
                unsettled.append((rule.ref, "An immediate guard is unknown, conflicting, or has unbounded bindings."))
                break
    return unsettled


def process(packet, definitions=(), evidence=(), rules=(), *, at, known_at, generation,
            exclusive_dimensions=frozenset(), context_modes=None, max_coverage_checks=4096, **budgets):
    """Return immediate proposals in the supplied placement, never world writes.

    `claim` is a structured discourse-force tag supplied by the existing owner,
    not an English keyword. Other forces preserve descriptions but assert none.
    A consequence gap never discards an independent represented/derived event.
    """
    if not isinstance(packet, Packet):
        raise TypeError("expected a structured interpretation packet")
    if type(max_coverage_checks) is not int or max_coverage_checks < 1:
        raise ValueError("coverage budget must be a positive integer")
    definitions, existing = tuple(definitions), tuple(evidence)
    if not all(isinstance(d, EventDefinition) for d in definitions) or not all(isinstance(e, Evidence) for e in existing):
        raise TypeError("expected event definitions and projected evidence")
    check_limit("consequence_definitions", len(definitions), "event definition budget exceeded")
    if len({d.ref for d in definitions}) != len(definitions):
        raise ValueError("duplicate/excessive event definitions")
    if any(d.generation != generation for d in definitions):
        raise ValueError("stale event definition")
    placements = (packet.placement,) + tuple(event.content.placement for event in packet.events
                  if event.content is not None and event.content.placement is not None)
    _validate_context_modes(
        tuple((item.context, item.mode) for item in existing)
        + tuple((item.context, item.mode) for item in placements), context_modes)
    all_rules = tuple(rules) + tuple(r for d in definitions for r in d.rules)
    by_ref, frontiers = {item.ref: item for item in existing}, []
    if len(by_ref) != len(existing):
        raise ValueError("duplicate projected evidence identity")

    def add(ref, literal, validity, placement, parents=()):
        item = Evidence(ref, literal, placement.context, validity, packet.acquired_at,
                        packet.source_ref, placement.receipt_ref, mode=placement.mode, parents=parents)
        previous = by_ref.get(ref)
        if previous is not None:
            if replace(previous, retracted_at=None) != item:
                raise ValueError("evidence identity reused for different content")
            return  # Re-delivery cannot resurrect a withdrawn occurrence.
        by_ref[ref] = item

    if packet.force == "claim":
        for statement in packet.statements:
            add(_evidence_ref(packet.ref, "statement", statement.ref), statement.literal, statement.validity, packet.placement)
        for event in packet.events:
            event_ref = _evidence_ref(packet.ref, "description", event.description_ref)
            missing = tuple(role for role, value in event.roles.items() if isinstance(value, Var))
            if missing:
                frontiers.append(EventFrontier("unresolved_operand", event.description_ref,
                                               "Unresolved roles: " + ", ".join(sorted(missing))))
            if event.evidence_literal is not None:
                add(event_ref,
                    event.evidence_literal, Validity(event.at), packet.placement)
            if event.content is not None and event.positive:
                placement = event.content.placement
                if placement is None:
                    frontiers.append(EventFrontier("content_unplaced", event.content.ref, "Embedded content remains unasserted."))
                elif placement.context == packet.placement.context:
                    raise ValueError("embedded content must have a distinct attributed/perspective context")
                else:
                    for statement in event.content.statements:
                        add(_evidence_ref(packet.ref, "content", event.description_ref, event.content.ref, statement.ref),
                            statement.literal, statement.validity, placement, parents=(event_ref,))
    merged = tuple(by_ref[ref] for ref in sorted(by_ref))
    view = project(merged, all_rules, context=packet.placement.context, at=at, known_at=known_at,
                   generation=generation, exclusive_dimensions=exclusive_dimensions,
                   context_modes=context_modes, **budgets)
    coverage = []
    for event in packet.events:
        applicable = tuple(d for d in definitions if d.kind == event.kind)
        if packet.force != "claim":
            status = "not_asserted"
        elif event.at != at or packet.acquired_at > known_at:
            status = "outside_projection"
        elif event.evidence_literal not in view.literals:
            status = "occurrence_not_supported"
        elif event.kind is None:
            status = "unknown_kind"
        elif not applicable:
            status = "missing_definition"
        elif not any(d.rules for d in applicable):
            status = "no_immediate_effects" if all(d.immediate_coverage == "complete" for d in applicable) else "effects_unspecified"
        else:
            definition_refs = {d.ref for d in applicable}
            dependents = _dependents(view, event.evidence_literal)
            derived = any(p.definition_ref in definition_refs and p.premises and
                          any(parent in dependents for parent in p.premises)
                          for p in view.proofs)
            try:
                unsettled = _unsettled_rules(view, (r for d in applicable for r in d.rules), dependents,
                                            max_coverage_checks)
            except _CoverageBudget:
                unsettled = [("coverage", "Guard coverage check budget exhausted.")]
                frontiers.append(EventFrontier("coverage_incomplete", event.description_ref, "coverage_match_budget"))
            status = "derived" if derived else ("no_consequence_entailed" if unsettled else "no_applicable_effects")
            for rule_ref, detail in unsettled:
                frontiers.append(EventFrontier("unresolved_effect_guard", event.description_ref,
                                               rule_ref + ": " + detail))
            if any(d.immediate_coverage == "partial" for d in applicable):
                frontiers.append(EventFrontier("partial_definition", event.description_ref,
                                               "Known immediate consequences do not exhaust this event's effects."))
        coverage.append((event.description_ref, status))
        if status in ("unknown_kind", "missing_definition", "effects_unspecified", "no_consequence_entailed", "occurrence_not_supported"):
            frontiers.append(EventFrontier(status, event.description_ref,
                                           "Retained event; no exhaustive immediate effect conclusion is licensed."))
    for definition in definitions:
        groups = {}
        for literal in view.literals:
            args = dict(literal.atom.args)
            if (literal.positive and literal.atom.operator == "op:event" and "role:event" in args
                    and args.get("role:event_type") == definition.kind):
                for role in definition.functional_roles & args.keys():
                    key = (_term_key(args["role:event"]), role)
                    groups.setdefault(key, set()).add(_term_key(args[role]))
        for (_, role), values in groups.items():
            if len(values) > 1:
                frontiers.append(EventFrontier("event_role_conflict", definition.ref,
                                               f"Incompatible supported fillers for functional role {role}."))
    for proposition in sorted(view.conflicts, key=lambda item: item._key):
        frontiers.append(EventFrontier("evidence_conflict", packet.ref,
                                       f"Both support and denial for {proposition.operator}: {proposition.args!r}."))
    for conflict in view.state_conflicts:
        frontiers.append(EventFrontier("state_conflict", packet.ref,
                                       f"Incompatible values for {conflict.subject!r} / {conflict.dimension!r}."))
    for item in view.frontiers:
        frontiers.append(EventFrontier("closure_incomplete", packet.ref, item))
    represented = tuple(e.literal for e in packet.events) + tuple(s.literal for s in packet.statements)
    return ConsequenceResult(packet, represented, merged, view, tuple(coverage), tuple(frontiers))
