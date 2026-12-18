"""A small, auditable source-value equivalence certificate.

Only AND/OR permutations of two directly read Boolean leaves are recognized.
The original bodies remain execution contracts.  For completed native evaluation
without resource interruption, this theorem concerns values and premise sets in
a well-typed stable source projection; it neither equates
ordered read traces nor licenses reordering arbitrary substituted expressions.
"""

from dataclasses import dataclass, field
from hashlib import sha256
import json

from .codec import Decoder, encode_expression
from .programs import BOOL, Expr, Program, Schema, Type, Verifier, lit, param


FORMAT = "cemm.source-value-equivalence/0.1"
RULE = "typed-boolean-direct-read-commutativity"
SCOPE = "source_values_and_premise_sets"
ASSUMPTION = "well-typed stable source snapshots and supplied inputs; completed native evaluation without resource interruption"
_READS = frozenset(("state", "input", "relation"))


def _key(expression):
    return json.dumps(encode_expression(expression), sort_keys=True, separators=(",", ":"))


def _digest(data):
    return sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class ReadCommutation:
    path: tuple[int, ...]
    operator: str

    def __post_init__(self):
        object.__setattr__(self, "path", tuple(self.path))
        if any(type(index) is not int or index < 0 for index in self.path) or self.operator not in ("and", "or"):
            raise ValueError("invalid direct-read commutation step")

    def data(self):
        return {"rule": RULE, "path": list(self.path), "operator": self.operator}


@dataclass(frozen=True)
class SourceBodyMember:
    candidate_ref: str
    body: Expr
    rewrites: tuple[ReadCommutation, ...]

    def __post_init__(self):
        if not isinstance(self.candidate_ref, str) or not self.candidate_ref or not isinstance(self.body, Expr):
            raise ValueError("equivalence members require a candidate reference and native body")
        object.__setattr__(self, "rewrites", tuple(self.rewrites))
        if any(not isinstance(step, ReadCommutation) for step in self.rewrites):
            raise TypeError("expected typed proof steps")

    def data(self):
        return {"candidate_ref": self.candidate_ref, "body": encode_expression(self.body),
                "rewrites": [step.data() for step in self.rewrites]}


@dataclass(frozen=True)
class SourceValueEquivalence:
    execution_candidate_ref: str
    members: tuple[SourceBodyMember, ...]
    canonical_body: Expr
    _ref: str = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        object.__setattr__(self, "members", tuple(self.members))
        if (len(self.members) < 2 or any(not isinstance(member, SourceBodyMember) for member in self.members)
                or len({member.candidate_ref for member in self.members}) != len(self.members)
                or self.execution_candidate_ref != self.members[0].candidate_ref or not isinstance(self.canonical_body, Expr)):
            raise ValueError("source equivalence must preserve all candidates and the first published execution body")
        object.__setattr__(self, "_ref", "source-equivalence:" + _digest(self._data())[:32])

    @property
    def ref(self):
        return self._ref

    def _data(self):
        return {"format": FORMAT, "rule": RULE, "scope": SCOPE,
                "execution_candidate_ref": self.execution_candidate_ref,
                "execution_selection": "first_published_candidate_without_rewriting",
                "members": [member.data() for member in self.members],
                "canonical_body": encode_expression(self.canonical_body),
                "ordered_read_trace_equivalence": False,
                "contextual_substitution_equivalence": False,
                "assumption": ASSUMPTION}

    def data(self):
        return {"certificate_ref": self.ref, **self._data()}

    def summary(self):
        return {"certificate_ref": self.ref, "rule": RULE, "scope": SCOPE,
                "execution_candidate_ref": self.execution_candidate_ref, "member_count": len(self.members),
                "ordered_read_trace_equivalence": False, "contextual_substitution_equivalence": False}

    def verify(self, *, read_types, output_type, execution_body, candidate_refs):
        if tuple(member.candidate_ref for member in self.members) != tuple(candidate_refs):
            raise ValueError("source equivalence omitted or changed source candidates")
        if self.members[0].body != execution_body:
            raise ValueError("operator expansion does not preserve the exact published execution body")
        expected = prove_source_value_equivalence(tuple((member.candidate_ref, member.body) for member in self.members),
                                                 read_types=read_types, output_type=output_type)
        if self.data() != expected.data():
            raise ValueError("source equivalence certificate does not reproduce its typed proof")

    @classmethod
    def from_data(cls, data):
        """Decode a certificate; its owning operator must also call verify()."""
        fields = {"certificate_ref", "format", "rule", "scope", "execution_candidate_ref", "execution_selection",
                  "members", "canonical_body", "ordered_read_trace_equivalence", "contextual_substitution_equivalence", "assumption"}
        if (not isinstance(data, dict) or set(data) != fields or data["format"] != FORMAT or data["rule"] != RULE
                or data["scope"] != SCOPE or data["execution_selection"] != "first_published_candidate_without_rewriting"
                or data["ordered_read_trace_equivalence"] is not False or data["contextual_substitution_equivalence"] is not False
                or data["assumption"] != ASSUMPTION or not isinstance(data["members"], list)):
            raise ValueError("unsupported or overclaimed source equivalence certificate")
        members = []
        for item in data["members"]:
            if not isinstance(item, dict) or set(item) != {"candidate_ref", "body", "rewrites"} or not isinstance(item["rewrites"], list):
                raise ValueError("invalid source equivalence member")
            steps = []
            for step in item["rewrites"]:
                if not isinstance(step, dict) or set(step) != {"rule", "path", "operator"} or step["rule"] != RULE or not isinstance(step["path"], list):
                    raise ValueError("invalid source equivalence proof step")
                steps.append(ReadCommutation(tuple(step["path"]), step["operator"]))
            members.append(SourceBodyMember(item["candidate_ref"], Decoder().expression(item["body"]), tuple(steps)))
        result = cls(data["execution_candidate_ref"], tuple(members), Decoder().expression(data["canonical_body"]))
        if result.ref != data["certificate_ref"]:
            raise ValueError("source equivalence content hash mismatch")
        return result


def prove_source_value_equivalence(candidates, *, read_types, output_type):
    """Prove a narrow source theorem before parameter abstraction.

    No truth-table observations participate in this proof.  Read identities
    remain distinct, and compound operand reorderings are not admitted.
    """
    candidates = tuple(candidates)
    reads = tuple(read_types)
    if not isinstance(output_type, Type):
        raise TypeError("a native output type is required")
    types = {}
    for read, typ in reads:
        if not isinstance(read, Expr) or read.op not in _READS or not isinstance(typ, Type):
            raise TypeError("source equivalence requires typed original read leaves")
        if read.op == "relation" and typ != BOOL:
            raise TypeError("native relation reads are Boolean")
        key = _key(read)
        if key in types:
            raise ValueError("duplicate source read identity")
        types[key] = typ
    names = {key: f"source:{index}" for index, key in enumerate(sorted(types))}
    typing = Program("equivalence:typing", "supplied:" + RULE, ("supplied:" + RULE,), 0, {},
                     {names[key]: typ for key, typ in types.items()}, lit(True), ())
    normalized, members = [], []
    for reference, body in candidates:
        used, steps = set(), []

        def visit(expression, path=()):
            if expression.op in _READS:
                key = _key(expression)
                if key not in types:
                    raise ValueError("ambiguous learned definition: bodies contain different original source reads")
                used.add(key)
                return expression, param(names[key])
            if expression.op == "literal":
                return expression, expression
            converted = [visit(child, path + (index,)) for index, child in enumerate(expression.args)]
            canonical = [item[0] for item in converted]
            typed = Expr(expression.op, tuple(item[1] for item in converted))
            if (expression.op in ("and", "or") and len(expression.args) == 2
                    and all(child.op in _READS and types[_key(child)] == BOOL for child in expression.args)):
                if _key(canonical[0]) > _key(canonical[1]):
                    canonical.reverse()
                    steps.append(ReadCommutation(path, expression.op))
            return Expr(expression.op, tuple(canonical)), typed

        canonical, typed = visit(body)
        if used != set(types):
            raise ValueError("ambiguous learned definition: source read sets differ")
        verifier = Verifier(typing, Schema({}))
        verifier.check()
        if verifier.expression(typed) != output_type:
            raise TypeError("source body has an incompatible native type")
        normalized.append(canonical)
        members.append(SourceBodyMember(reference, body, tuple(steps)))
    if len(candidates) < 2 or len({_key(body) for _, body in candidates}) < 2:
        raise ValueError("a source equivalence certificate requires distinct original bodies")
    if len({_key(body) for body in normalized}) != 1:
        raise ValueError("ambiguous learned definition: no permitted direct-Boolean-read commutation proves equivalence")
    return SourceValueEquivalence(candidates[0][0], tuple(members), normalized[0])
