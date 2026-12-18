"""Small typed expression/effect interpreter beneath CEMM's five applications.

This is a pure reference execution profile. It owns neither semantic authority
nor an evidence store. Receipt provenance identifies supplied definitions; it
does not authenticate them. Only existing admission/effect owners can authorize
real writes. Every branch produced here is explicitly simulated.
"""
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping

from .values import Dimension, LENGTH, ONE, TIME, Quantity, q
from .spatial import Box, Vector, contains, relation, translate
from .limits import check_limit


def _identifier(value):
    if not isinstance(value, str) or not value:
        raise ValueError("a nonempty opaque reference is required")
    return value


def _frozen(mapping):
    return MappingProxyType(dict(mapping))


@dataclass(frozen=True)
class Ref:
    value: str

    def __post_init__(self):
        _identifier(self.value)


@dataclass(frozen=True)
class Unresolved:
    status: str
    reasons: tuple[str, ...]

    def __post_init__(self):
        if self.status not in ("unknown", "conflict") or not self.reasons:
            raise ValueError("unknown/conflict requires explanatory premises")
        object.__setattr__(self, "reasons", tuple(self.reasons))
        for reason in self.reasons:
            _identifier(reason)


@dataclass(frozen=True)
class Type:
    kind: str
    dimension: Dimension = ONE

    def __post_init__(self):
        if self.kind not in ("quantity", "boolean", "reference", "region", "vector"):
            raise ValueError("unsupported value type")
        object.__setattr__(self, "dimension", tuple(self.dimension))
        if len(self.dimension) != 3 or any(type(x) is not int for x in self.dimension):
            raise ValueError("invalid physical dimension")
        if self.kind not in ("quantity", "vector") and self.dimension != ONE:
            raise ValueError("only quantities/vectors carry scalar dimensions")


BOOL = Type("boolean")
REFERENCE = Type("reference")
SCALAR = Type("quantity")
REGION = Type("region")


def value_type(value):
    if isinstance(value, Quantity):
        return Type("quantity", value.dimension)
    if type(value) is bool:
        return BOOL
    if isinstance(value, Ref):
        return REFERENCE
    if isinstance(value, Box):
        return REGION
    if isinstance(value, Vector):
        return Type("vector", value.dimension)
    raise TypeError("expected a typed quantity, Boolean, reference, region or vector")


def _check_value(value, expected):
    if not isinstance(value, Unresolved) and value_type(value) != expected:
        raise TypeError(f"value does not inhabit {expected}")


@dataclass(frozen=True)
class Cell:
    value: object
    evidence: tuple[str, ...] = ()

    def __post_init__(self):
        if not isinstance(self.value, Unresolved):
            value_type(self.value)
        object.__setattr__(self, "evidence", tuple(self.evidence))
        for ref in self.evidence:
            _identifier(ref)


@dataclass(frozen=True)
class StateSpec:
    type: Type
    trait: str

    def __post_init__(self):
        if not isinstance(self.type, Type):
            raise TypeError("state specification requires a declared value type")
        _identifier(self.trait)


@dataclass(frozen=True)
class RelationSpec:
    roles: Mapping[str, str]

    def __post_init__(self):
        for role, trait in self.roles.items():
            _identifier(role)
            _identifier(trait)
        if not self.roles:
            raise ValueError("a relation needs named participant roles")
        object.__setattr__(self, "roles", _frozen(self.roles))


@dataclass(frozen=True)
class Schema:
    states: Mapping[str, StateSpec]
    relations: Mapping[str, RelationSpec] = field(default_factory=dict)

    def __post_init__(self):
        for name, spec in self.states.items():
            _identifier(name)
            if not isinstance(spec, StateSpec):
                raise TypeError("invalid state specification")
        for name, spec in self.relations.items():
            _identifier(name)
            if not isinstance(spec, RelationSpec):
                raise TypeError("invalid relation specification")
        object.__setattr__(self, "states", _frozen(self.states))
        object.__setattr__(self, "relations", _frozen(self.relations))


def relation_key(predicate, **roles):
    return (_identifier(predicate), tuple(sorted(roles.items())))


@dataclass(frozen=True)
class Snapshot:
    context: str
    revision: int
    generation: int
    time: Quantity
    entities: Mapping[str, frozenset[str]]
    state: Mapping[tuple[str, str], Cell]
    relations: Mapping[tuple, Cell] = field(default_factory=dict)
    mode: str = "observed"
    microstep: int = 0
    applied_events: frozenset[str] = frozenset()

    def __post_init__(self):
        _identifier(self.context)
        if self.mode not in ("observed", "simulated"):
            raise ValueError("invalid epistemic mode")
        if any(type(x) is not int or x < 0 for x in (self.revision, self.generation, self.microstep)):
            raise ValueError("invalid revision/generation/microstep")
        if not isinstance(self.time, Quantity) or self.time.dimension != TIME or self.time.value < 0:
            raise ValueError("time must be a nonnegative duration from the model epoch")
        check_limit("snapshot_entities", len(self.entities), "projection budget exceeded")
        check_limit("snapshot_cells", len(self.state) + len(self.relations), "projection budget exceeded")
        if any(isinstance(traits, str) for traits in self.entities.values()):
            raise TypeError("entity traits require an explicit collection")
        entities = {_identifier(k): frozenset(v) for k, v in self.entities.items()}
        for traits in entities.values():
            for trait in traits:
                _identifier(trait)
        for key, cell in self.state.items():
            if not isinstance(key, tuple) or len(key) != 2 or key[0] not in entities:
                raise ValueError("invalid state address")
            _identifier(key[1])
            if not isinstance(cell, Cell):
                raise TypeError("state requires typed cells")
        for key, cell in self.relations.items():
            if not isinstance(key, tuple) or len(key) != 2 or not isinstance(key[1], tuple):
                raise ValueError("invalid relation address")
            _identifier(key[0])
            if len(dict(key[1])) != len(key[1]) or key[1] != tuple(sorted(key[1])):
                raise ValueError("relation roles must be canonical and unique")
            if any(entity not in entities for _, entity in key[1]):
                raise ValueError("dangling relation participant")
            if not isinstance(cell, Cell):
                raise TypeError("relation requires a typed cell")
            _check_value(cell.value, BOOL)
        object.__setattr__(self, "entities", _frozen(entities))
        object.__setattr__(self, "state", _frozen(self.state))
        object.__setattr__(self, "relations", _frozen(self.relations))
        object.__setattr__(self, "applied_events", frozenset(self.applied_events))
        for event in self.applied_events:
            _identifier(event)


def validate_snapshot(snapshot, schema):
    """Validate a bounded projection, never scan the owning world store."""
    check_limit("snapshot_entities", len(snapshot.entities), "projection budget exceeded")
    check_limit("snapshot_cells", len(snapshot.state) + len(snapshot.relations), "projection budget exceeded")
    for (entity, dimension), cell in snapshot.state.items():
        spec = schema.states[dimension]
        if spec.trait not in snapshot.entities[entity]:
            raise TypeError("entity is not entitled to this state dimension")
        _check_value(cell.value, spec.type)
    for (predicate, roles), cell in snapshot.relations.items():
        spec = schema.relations[predicate]
        if set(dict(roles)) != set(spec.roles):
            raise TypeError("snapshot relation has incorrect roles")
        if any(spec.roles[r] not in snapshot.entities[e] for r, e in roles):
            raise TypeError("relation participant has incompatible traits")
        _check_value(cell.value, BOOL)


@dataclass(frozen=True)
class Expr:
    op: str
    args: tuple

    def __post_init__(self):
        object.__setattr__(self, "args", tuple(self.args))


def lit(value):
    return Expr("literal", (value,))


def read(role, dimension):
    return Expr("state", (role, dimension))


def related(predicate, **roles):
    return Expr("relation", (predicate, tuple(sorted(roles.items()))))


def param(name):
    return Expr("input", (name,))


def calc(op, *args):
    return Expr(op, args)


@dataclass(frozen=True)
class StateWrite:
    role: str
    dimension: str
    expression: Expr


@dataclass(frozen=True)
class RelationWrite:
    predicate: str
    bindings: tuple[tuple[str, str], ...]
    expression: Expr

    def __post_init__(self):
        object.__setattr__(self, "bindings", tuple(tuple(x) for x in self.bindings))


@dataclass(frozen=True)
class Program:
    ref: str
    definition_ref: str
    source_apps: tuple[str, ...]
    generation: int
    roles: Mapping[str, frozenset[str]]
    inputs: Mapping[str, Type]
    guard: Expr
    writes: tuple[StateWrite | RelationWrite, ...]

    def __post_init__(self):
        _identifier(self.ref)
        _identifier(self.definition_ref)
        if type(self.generation) is not int or self.generation < 0:
            raise ValueError("authority generation must be a nonnegative integer")
        if isinstance(self.source_apps, str) or not self.source_apps:
            raise ValueError("definition source applications are required")
        if any(isinstance(traits, str) for traits in self.roles.values()):
            raise TypeError("role traits require an explicit collection")
        for ref in self.source_apps:
            _identifier(ref)
        object.__setattr__(self, "source_apps", tuple(self.source_apps))
        object.__setattr__(self, "roles", _frozen({k: frozenset(v) for k, v in self.roles.items()}))
        object.__setattr__(self, "inputs", _frozen(self.inputs))
        object.__setattr__(self, "writes", tuple(self.writes))
        for role, traits in self.roles.items():
            _identifier(role)
            for trait in traits:
                _identifier(trait)
        for name, typ in self.inputs.items():
            _identifier(name)
            if not isinstance(typ, Type):
                raise TypeError("program inputs require declared types")
        check_limit("program_writes", len(self.writes), "program budget exceeded")
        check_limit("program_roles", len(self.roles), "program budget exceeded")
        check_limit("program_inputs", len(self.inputs), "program budget exceeded")


@dataclass(frozen=True)
class Invocation:
    event_ref: str
    program: Program
    bindings: Mapping[str, str]
    inputs: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self):
        _identifier(self.event_ref)
        object.__setattr__(self, "bindings", _frozen(self.bindings))
        object.__setattr__(self, "inputs", _frozen(self.inputs))


class Verifier:
    def __init__(self, program, schema):
        self.program, self.schema, self.nodes = program, schema, 0

    def state_type(self, role, dimension):
        spec = self.schema.states[dimension]
        if spec.trait not in self.program.roles[role]:
            raise TypeError("state read/write lacks an entitled role trait")
        return spec.type

    def relation_type(self, predicate, roles):
        spec = self.schema.relations[predicate]
        if len(dict(roles)) != len(roles) or set(dict(roles)) != set(spec.roles):
            raise TypeError("relation roles do not match their declaration")
        for role, program_role in roles:
            if spec.roles[role] not in self.program.roles[program_role]:
                raise TypeError("relation participant lacks declared trait")
        return BOOL

    def expression(self, expression, depth=0):
        self.nodes += 1
        check_limit("expression_nodes", self.nodes, "expression budget exceeded")
        check_limit("expression_depth", depth, "expression budget exceeded")
        if not isinstance(expression, Expr):
            raise TypeError("expected a typed expression node")
        op, args = expression.op, expression.args
        if op == "literal" and len(args) == 1:
            return value_type(args[0])
        if op == "state" and len(args) == 2:
            return self.state_type(*args)
        if op == "relation" and len(args) == 2:
            return self.relation_type(*args)
        if op == "input" and len(args) == 1:
            return self.program.inputs[args[0]]
        types = [self.expression(x, depth + 1) for x in args]
        if op in ("and", "or") and len(types) == 2 and types == [BOOL, BOOL]:
            return BOOL
        if op == "not" and types == [BOOL]:
            return BOOL
        if op == "indicator" and types == [BOOL]:
            return SCALAR
        if op == "select" and len(types) == 3 and types[0] == BOOL and types[1] == types[2]:
            return types[1]
        if op in ("eq", "ne") and len(types) == 2 and types[0] == types[1]:
            return BOOL
        if op in ("overlap", "touching", "intersects", "contains") and types == [REGION, REGION]:
            return BOOL
        if op == "translate" and types == [REGION, Type("vector", LENGTH)]:
            return REGION
        if op in ("add", "sub") and len(types) == 2 and types[0] == types[1] and types[0].kind == "vector":
            return types[0]
        if op in ("lt", "le", "gt", "ge", "add", "sub", "min", "max"):
            if len(types) == 2 and types[0] == types[1] and types[0].kind == "quantity":
                return BOOL if op in ("lt", "le", "gt", "ge") else types[0]
        if op in ("mul", "div") and len(types) == 2 and all(t.kind == "quantity" for t in types):
            sign = 1 if op == "mul" else -1
            return Type("quantity", tuple(a + sign * b for a, b in zip(types[0].dimension, types[1].dimension)))
        if op == "mul" and len(types) == 2 and sorted(t.kind for t in types) == ["quantity", "vector"]:
            return Type("vector", tuple(a + b for a, b in zip(types[0].dimension, types[1].dimension)))
        raise TypeError(f"invalid instruction or operand types: {op}")

    def check(self):
        check_limit("program_roles", len(self.program.roles), "program budget exceeded")
        check_limit("program_inputs", len(self.program.inputs), "program budget exceeded")
        check_limit("program_writes", len(self.program.writes), "program budget exceeded")
        if self.expression(self.program.guard) != BOOL:
            raise TypeError("a transition guard must be Boolean")
        for write in self.program.writes:
            if isinstance(write, StateWrite):
                expected = self.state_type(write.role, write.dimension)
            elif isinstance(write, RelationWrite):
                expected = self.relation_type(write.predicate, write.bindings)
            else:
                raise TypeError("unsupported effect")
            if self.expression(write.expression) != expected:
                raise TypeError("effect type does not match destination")


def _unresolved(values):
    gaps = [x for x in values if isinstance(x, Unresolved)]
    if not gaps:
        return None
    status = "conflict" if any(x.status == "conflict" for x in gaps) else "unknown"
    return Unresolved(status, tuple(sorted({r for x in gaps for r in x.reasons})))


class ExecutionDomainError(ValueError):
    """A well-typed expression failed a dynamic mathematical obligation.

    Rank/frame compatibility and a nonzero denominator are checked on concrete
    values. This is distinct from an unknown premise and from malformed IR.
    The read-only evaluator exposes this exception; preview retains the failure
    and read trace in a non-executable ``domain_error`` receipt.
    """

    def __init__(self, event_ref, operation, detail, premises):
        self.event_ref, self.operation, self.detail = event_ref, operation, detail
        self.premises = tuple(premises)
        super().__init__(f"domain obligation failed: {event_ref}/{operation}: {detail}")


class Evaluator:
    def __init__(self, snapshot, invocation, schema):
        self.snapshot, self.call, self.schema, self.reads = snapshot, invocation, schema, {}
        self.input_reads = set()

    def cell(self, kind, key):
        collection = self.snapshot.state if kind == "state" else self.snapshot.relations
        cell = collection.get(key, Cell(Unresolved("unknown", (f"missing {kind}: {key}",))))
        if kind == "state":
            _check_value(cell.value, self.schema.states[key[1]].type)
        self.reads[(kind, key)] = cell
        return cell.value

    def expression(self, expression):
        op, args = expression.op, expression.args
        if op == "literal":
            return args[0]
        if op == "input":
            self.input_reads.add(args[0])
            return self.call.inputs[args[0]]
        if op == "state":
            return self.cell("state", (self.call.bindings[args[0]], args[1]))
        if op == "relation":
            key = relation_key(args[0], **{r: self.call.bindings[p] for r, p in args[1]})
            return self.cell("relation", key)
        if op == "select":
            # Type validation covers both branches; concrete evaluation and
            # provenance follow only the branch selected by a known condition.
            condition = self.expression(args[0])
            if isinstance(condition, Unresolved):
                return condition
            if type(condition) is not bool:
                raise TypeError("selection requires a Boolean condition")
            return self.expression(args[1] if condition else args[2])
        values = [self.expression(x) for x in args]
        gap = _unresolved(values)
        if gap and gap.status == "conflict":
            return gap
        if op == "and" and any(x is False for x in values):
            return False
        if op == "or" and any(x is True for x in values):
            return True
        if gap:
            return gap
        if op == "not":
            return not values[0]
        if op == "indicator":
            return q(int(values[0]), "")
        try:
            return self.operation(op, values)
        except (ValueError, ZeroDivisionError) as error:
            raise ExecutionDomainError(self.call.event_ref, op, str(error),
                                       self.reads.items()) from error

    def operation(self, op, values):
        """Execute only validated intrinsic operators, without masking code bugs."""
        a, b = values
        if op in ("overlap", "touching", "intersects"):
            contact = relation(a, b)
            return contact != "disjoint" if op == "intersects" else contact == op
        if op == "contains":
            return contains(a, b)
        if op == "translate":
            if a.frame != b.frame:
                raise ValueError("region and displacement use different frames")
            return translate(a, b.components)
        operations = {
            "add": lambda: a + b, "sub": lambda: a - b,
            "mul": lambda: a * b, "div": lambda: a / b,
            "min": lambda: min(a, b), "max": lambda: max(a, b),
            "eq": lambda: a == b, "ne": lambda: a != b,
            "lt": lambda: a < b, "le": lambda: a <= b,
            "gt": lambda: a > b, "ge": lambda: a >= b,
            "and": lambda: a and b, "or": lambda: a or b,
        }
        return operations[op]()


@dataclass(frozen=True)
class Effect:
    kind: str
    key: tuple
    before: Cell
    after: object
    event_ref: str
    definition_ref: str
    source_apps: tuple[str, ...]


@dataclass(frozen=True)
class Receipt:
    source: Snapshot
    status: str
    events: tuple[str, ...]
    effects: tuple[Effect, ...]
    premises: tuple[tuple, ...]
    reasons: tuple[str, ...] = ()
    schema: Schema | None = None
    invocations: tuple[Invocation, ...] = ()


def preview(snapshot, schema, invocations):
    """Check and evaluate a simultaneous event batch against one pre-state.

    Effects are withheld for disabled/unresolved events, mathematical domain
    failures, or conflicting writes. Cross-event write/read dependencies require
    explicit ordering; identical assignments without those dependencies merge.
    Structural/type errors raise before effects execute. No source is mutated.
    """
    calls = tuple(invocations)
    validate_snapshot(snapshot, schema)
    if not calls:
        raise ValueError("event batch must contain at least one event")
    check_limit("event_batch", len(calls), "event batch budget exceeded")
    events = tuple(call.event_ref for call in calls)
    if len(set(events)) != len(events) or set(events) & snapshot.applied_events:
        raise ValueError("duplicate event occurrence")
    for call in calls:
        program = call.program
        if program.generation != snapshot.generation:
            raise ValueError("definition authority generation is stale")
        if set(call.bindings) != set(program.roles) or set(call.inputs) != set(program.inputs):
            raise ValueError("event operands do not match the declared roles/inputs")
        for role, entity in call.bindings.items():
            if entity not in snapshot.entities or not program.roles[role] <= snapshot.entities[entity]:
                raise TypeError("entity does not satisfy the role trait contract")
        for name, value in call.inputs.items():
            _check_value(value, program.inputs[name])
        Verifier(program, schema).check()
    effects, premises, blocked, disabled, addresses, evaluators = [], [], [], [], {}, []
    failures, writers = [], {}
    for call in calls:
        evaluator = Evaluator(snapshot, call, schema)
        evaluators.append(evaluator)
        try:
            guard = evaluator.expression(call.program.guard)
        except ExecutionDomainError as error:
            failures.append(error)
            continue
        if isinstance(guard, Unresolved):
            blocked.append(guard)
        elif guard is False:
            disabled.append(call.event_ref)
    # If any guard fails, no effect expression in the batch executes.
    if not blocked and not disabled and not failures:
        for call, evaluator in zip(calls, evaluators):
            for write in call.program.writes:
                if isinstance(write, StateWrite):
                    kind, key = "state", (call.bindings[write.role], write.dimension)
                else:
                    kind = "relation"
                    key = relation_key(write.predicate, **{r: call.bindings[p] for r, p in write.bindings})
                before = (snapshot.state if kind == "state" else snapshot.relations).get(
                    key, Cell(Unresolved("unknown", (f"unset {kind}: {key}",))))
                address = (kind, key)
                writers.setdefault(address, set()).add(call.event_ref)
                try:
                    after = evaluator.expression(write.expression)
                except ExecutionDomainError as error:
                    failures.append(error)
                    continue
                if isinstance(after, Unresolved):
                    blocked.append(after)
                    continue
                if address in addresses:
                    # No last-writer wins, including aliases bound to one entity.
                    if addresses[address] != after:
                        blocked.append(Unresolved("conflict", (f"conflicting writes: {address}",)))
                else:
                    addresses[address] = after
                effects.append(Effect(kind, key, before, after, call.event_ref,
                                      call.program.definition_ref, call.program.source_apps))
    for call, evaluator in zip(calls, evaluators):
        premises.extend((call.event_ref, kind, key, cell) for (kind, key), cell in evaluator.reads.items())
        for address in evaluator.reads:
            for writer in writers.get(address, set()) - {call.event_ref}:
                blocked.append(Unresolved("conflict", (
                    f"cross-event write/read dependency: {writer} -> {call.event_ref}: {address}",)))
    if blocked or disabled or failures:
        reasons = tuple(sorted({reason for block in blocked for reason in block.reasons}
                               | {f"disabled event: {ref}" for ref in disabled}
                               | {str(failure) for failure in failures}))
        status = "domain_error" if failures else "conflict" if any(x.status == "conflict" for x in blocked) else (
            "unknown" if blocked else "disabled")
        return Receipt(snapshot, status, events, (), tuple(premises), reasons, schema, calls)
    return Receipt(snapshot, "enabled", events, tuple(effects), tuple(premises), (), schema, calls)


def branch(snapshot, receipt):
    """Install into a fresh simulated branch only; this is not world admission.

    Object identity pins a bounded immutable projection without hashing a store.
    A reconstructed snapshot, even with the same revision, requires a new preview.
    """
    if snapshot is not receipt.source:
        raise ValueError("receipt does not belong to this exact source snapshot")
    if receipt.status != "enabled":
        raise ValueError("disabled or unresolved effects cannot execute")
    if receipt.schema is None or not receipt.invocations:
        raise ValueError("receipt lacks a verifiable source program")
    if preview(snapshot, receipt.schema, receipt.invocations) != receipt:
        raise ValueError("receipt effects or provenance differ from verified execution")
    if set(receipt.events) & snapshot.applied_events:
        raise ValueError("event already applied in this branch")
    state, relations = dict(snapshot.state), dict(snapshot.relations)
    for effect in receipt.effects:
        destination = state if effect.kind == "state" else relations
        # Same-value simultaneous writes keep every causal source.
        existing = destination.get(effect.key)
        evidence = set(existing.evidence if existing and existing.value == effect.after else ())
        evidence.update((effect.event_ref, effect.definition_ref, *effect.source_apps))
        destination[effect.key] = Cell(effect.after, tuple(sorted(evidence)))
    return Snapshot(snapshot.context, snapshot.revision + 1, snapshot.generation,
                    snapshot.time, snapshot.entities, state, relations, "simulated",
                    snapshot.microstep + 1, snapshot.applied_events | frozenset(receipt.events))


def evaluate(snapshot, schema, program, bindings, expression, inputs=None, *, trace_inputs=False):
    """Return value and exact reads, or raise ExecutionDomainError with its trace.

    Schema/IR/binding errors remain structural exceptions. Dynamic mathematical
    obligations are not silently converted into unknown or false propositions.
    ``trace_inputs=True`` additionally returns the names of inputs actually
    evaluated. This is useful when an adapter owns input evidence; lazy branch
    selection does not read or cite the unselected input. The default two-item
    return value preserves the existing state/relation read-trace API.
    """
    if type(trace_inputs) is not bool:
        raise TypeError("trace_inputs must be a Boolean")
    call = Invocation("evaluation", program, bindings, inputs or {})
    validate_snapshot(snapshot, schema)
    # Reuse full operand and program verification, but do not execute effects.
    if program.generation != snapshot.generation:
        raise ValueError("definition authority generation is stale")
    if set(call.bindings) != set(program.roles) or set(call.inputs) != set(program.inputs):
        raise ValueError("operand mismatch")
    for role, entity in call.bindings.items():
        if entity not in snapshot.entities or not program.roles[role] <= snapshot.entities[entity]:
            raise TypeError("entity does not satisfy role traits")
    for name, value in call.inputs.items():
        _check_value(value, program.inputs[name])
    verifier = Verifier(program, schema)
    verifier.check()
    verifier.expression(expression)
    evaluator = Evaluator(snapshot, call, schema)
    value = evaluator.expression(expression)
    result = (value, tuple(evaluator.reads.items()))
    return (*result, tuple(sorted(evaluator.input_reads))) if trace_inputs else result
