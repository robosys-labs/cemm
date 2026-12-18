"""Closed JSON encoding for derived mathematical execution programs.

Loading verifies structure and types, not authority ownership. Definition/source
references must still be resolved by CEMM's existing authority layer. No code or
callable can be supplied through this format. Expression nodes and typed literal
children share one depth/node budget in each direction. This object codec does
not parse raw JSON bytes or bound rational magnitude/string storage.
"""
from .values import Quantity
from .spatial import Box, Vector
from .programs import Expr, Program, Ref, RelationWrite, StateWrite, Type, Verifier
from .limits import check_limit

FORMAT = "cemm.math-ir/0.1"
_ARITIES = {
    "literal": 1, "state": 2, "input": 1, "relation": 2,
    "not": 1, "indicator": 1, "select": 3,
    **{op: 2 for op in ("and", "or", "eq", "ne", "overlap", "touching",
                        "intersects", "contains", "translate", "add", "sub",
                        "lt", "le", "gt", "ge", "min", "max", "mul", "div")},
}


def _fields(data, required):
    if not isinstance(data, dict) or set(data) != set(required):
        raise ValueError(f"expected fields: {sorted(required)}")


def _reference(value):
    if not isinstance(value, str) or not value:
        raise ValueError("a nonempty opaque reference is required")
    return value


def _bindings(pairs):
    """Reject lossy named-operand conversion before constructing a JSON object."""
    roles = {}
    for pair in pairs:
        if not isinstance(pair, (tuple, list)) or len(pair) != 2:
            raise ValueError("named operands require role/reference pairs")
        role, reference = map(_reference, pair)
        if role in roles:
            raise ValueError("duplicate named operand role")
        roles[role] = reference
    return roles


def _roles(data):
    if not isinstance(data, dict):
        raise ValueError("named roles must be an object")
    return tuple(sorted(_bindings(data.items()).items()))


class _Traversal:
    def __init__(self):
        self.nodes = 0

    def visit(self, depth):
        self.nodes += 1
        check_limit("codec_depth", depth, "expression budget exceeded")
        check_limit("codec_nodes", self.nodes, "expression budget exceeded")


class Encoder(_Traversal):
    def value(self, value, depth=0):
        self.visit(depth)
        if type(value) is bool:
            return value
        if isinstance(value, Quantity):
            return {"quantity": value.as_dict()}
        if isinstance(value, Ref):
            return {"reference": value.value}
        if isinstance(value, Box):
            return {"region": {"low": [self.value(x, depth + 1) for x in value.low],
                               "high": [self.value(x, depth + 1) for x in value.high],
                               "frame": value.frame}}
        if isinstance(value, Vector):
            return {"vector": {"components": [self.value(x, depth + 1) for x in value.components],
                               "frame": value.frame}}
        raise TypeError("unsupported literal")

    def expression(self, expression, depth=0):
        self.visit(depth)
        if not isinstance(expression, Expr):
            raise TypeError("expected a typed expression node")
        op, args = expression.op, expression.args
        if not isinstance(op, str) or op not in _ARITIES or len(args) != _ARITIES[op]:
            raise ValueError("invalid instruction or arity")
        if op == "literal":
            return {"op": op, "value": self.value(args[0], depth + 1)}
        if op == "state":
            return {"op": op, "subject_role": _reference(args[0]),
                    "dimension_ref": _reference(args[1])}
        if op == "input":
            return {"op": op, "name": _reference(args[0])}
        if op == "relation":
            return {"op": op, "predicate_ref": _reference(args[0]), "roles": _bindings(args[1])}
        return {"op": op, "args": [self.expression(x, depth + 1) for x in args]}


class Decoder(_Traversal):
    def value(self, data, depth=0):
        self.visit(depth)
        if type(data) is bool:
            return data
        if not isinstance(data, dict) or len(data) != 1:
            raise ValueError("invalid typed literal")
        kind, value = next(iter(data.items()))
        if kind == "quantity":
            _fields(value, ("value", "dimension"))
            if not isinstance(value["dimension"], list) or len(value["dimension"]) != 3:
                raise ValueError("quantity dimension requires three integer exponents")
            return Quantity(value["value"], tuple(value["dimension"]))
        if kind == "reference":
            return Ref(value)
        if kind == "region":
            _fields(value, ("low", "high", "frame"))
            low, high = self.components(value["low"], depth), self.components(value["high"], depth)
            if len(low) != len(high):
                raise ValueError("invalid region rank")
            return Box(low, high, value["frame"])
        if kind == "vector":
            _fields(value, ("components", "frame"))
            return Vector(self.components(value["components"], depth), value["frame"])
        raise ValueError("unsupported literal kind")

    def components(self, data, depth):
        if not isinstance(data, list) or not 1 <= len(data) <= 3:
            raise ValueError("geometric rank must be 1..3")
        # Geometric components are scalar quantities, never nested literals.
        # Reject before descent so arbitrary recursive payloads stay bounded.
        if any(not isinstance(x, dict) or set(x) != {"quantity"} for x in data):
            raise ValueError("geometric components must be quantity literals")
        return tuple(self.value(x, depth + 1) for x in data)

    def expression(self, data, depth=0):
        self.visit(depth)
        if not isinstance(data, dict):
            raise ValueError("expression must be a record")
        op = data.get("op")
        if not isinstance(op, str) or op not in _ARITIES:
            raise ValueError("unsupported instruction")
        if op == "literal":
            _fields(data, ("op", "value"))
            return Expr(op, (self.value(data["value"], depth + 1),))
        if op == "state":
            _fields(data, ("op", "subject_role", "dimension_ref"))
            return Expr(op, (data["subject_role"], data["dimension_ref"]))
        if op == "input":
            _fields(data, ("op", "name"))
            return Expr(op, (data["name"],))
        if op == "relation":
            _fields(data, ("op", "predicate_ref", "roles"))
            return Expr(op, (data["predicate_ref"], _roles(data["roles"])))
        _fields(data, ("op", "args"))
        if not isinstance(data["args"], list) or len(data["args"]) != _ARITIES[op]:
            raise ValueError("invalid instruction arity")
        return Expr(op, tuple(self.expression(x, depth + 1) for x in data["args"]))


def encode_value(value):
    return Encoder().value(value)


def decode_value(data):
    return Decoder().value(data)


def encode_expression(expression):
    return Encoder().expression(expression)


def encode_program(program):
    """Encode structurally valid IR without changing malformed operands.

    Schema-dependent type checking still belongs to Verifier/load_program.
    """
    if not isinstance(program, Program):
        raise TypeError("expected an executable program")
    encoder = Encoder()
    guard = encoder.expression(program.guard)
    effects = []
    for write in program.writes:
        if isinstance(write, StateWrite):
            effects.append({"operator": "op:state", "subject_role": _reference(write.role),
                            "dimension_ref": _reference(write.dimension),
                            "value": encoder.expression(write.expression)})
        elif isinstance(write, RelationWrite):
            effects.append({"operator": "op:relation", "predicate_ref": _reference(write.predicate),
                            "roles": _bindings(write.bindings),
                            "value": encoder.expression(write.expression)})
        else:
            raise TypeError("unsupported semantic effect operator")
    return {"format": FORMAT, "program_ref": program.ref,
            "definition_ref": program.definition_ref, "source_apps": list(program.source_apps),
            "generation": program.generation,
            "roles": {k: sorted(v) for k, v in program.roles.items()},
            "inputs": {k: {"kind": v.kind, "dimension": list(v.dimension)} for k, v in program.inputs.items()},
            "guard": guard, "effects": effects}


def load_program(data, schema):
    """Load a closed, bounded, type-checked execution projection from JSON data."""
    _fields(data, ("format", "program_ref", "definition_ref", "source_apps", "generation",
                   "roles", "inputs", "guard", "effects"))
    if data["format"] != FORMAT:
        raise ValueError("unsupported execution format")
    if not isinstance(data["source_apps"], list) or not data["source_apps"] or any(
            not isinstance(ref, str) or not ref for ref in data["source_apps"]):
        raise ValueError("source_apps must be a nonempty array of references")
    if not isinstance(data["roles"], dict) or any(
            not isinstance(traits, list) or any(not isinstance(trait, str) or not trait for trait in traits)
            for traits in data["roles"].values()):
        raise ValueError("role traits must be explicit arrays of references")
    if not isinstance(data["inputs"], dict) or not isinstance(data["effects"], list):
        raise ValueError("inputs must be a mapping and effects an array")
    check_limit("program_writes", len(data["effects"]), "program budget exceeded")
    check_limit("program_roles", len(data["roles"]), "program budget exceeded")
    check_limit("program_inputs", len(data["inputs"]), "program budget exceeded")
    decoder, writes = Decoder(), []
    guard = decoder.expression(data["guard"])
    for effect in data["effects"]:
        if not isinstance(effect, dict):
            raise ValueError("effect must be a record")
        if effect.get("operator") == "op:state":
            _fields(effect, ("operator", "subject_role", "dimension_ref", "value"))
            writes.append(StateWrite(effect["subject_role"], effect["dimension_ref"], decoder.expression(effect["value"])))
        elif effect.get("operator") == "op:relation":
            _fields(effect, ("operator", "predicate_ref", "roles", "value"))
            writes.append(RelationWrite(effect["predicate_ref"], _roles(effect["roles"]), decoder.expression(effect["value"])))
        else:
            raise ValueError("unsupported semantic effect operator")
    types = {}
    for name, descriptor in data["inputs"].items():
        _fields(descriptor, ("kind", "dimension"))
        types[name] = Type(descriptor["kind"], tuple(descriptor["dimension"]))
    program = Program(data["program_ref"], data["definition_ref"], tuple(data["source_apps"]),
                      data["generation"], data["roles"], types, guard, tuple(writes))
    Verifier(program, schema).check()
    return program
