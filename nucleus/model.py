"""Language-independent values and meanings. No source text is executable."""
from __future__ import annotations
from copy import deepcopy
from dataclasses import dataclass, field, fields
from fractions import Fraction
from typing import Any


def _rebuilt_deepcopy(self, memo):
    """Ordinary reconstruction for a term subclass that may add state."""
    cls = type(self)
    result = cls.__new__(cls)
    memo[id(self)] = result
    for name, value in getattr(self, '__dict__', {}).items():
        object.__setattr__(result, name, deepcopy(value, memo))
    for spec in fields(cls):
        object.__setattr__(result, spec.name, deepcopy(getattr(self, spec.name), memo))
    return result


def _shared_deepcopy(self, memo):
    """Frozen native terms are immutable, so speculative copies share them.

    Native construction never mutates a completed term. Sharing is therefore
    invisible to ordinary code while avoiding a full reconstruction of every
    retained operand in each decoder fork. Subclasses may add mutable state,
    so only the exact declared term types share.
    """
    if type(self) not in _SHARED_TERM_TYPES:
        return _rebuilt_deepcopy(self, memo)
    memo[id(self)] = self
    return self


@dataclass(frozen=True, slots=True)
class Ref:
    name: str
    sort: str = "entity"
    __deepcopy__ = _shared_deepcopy

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name or not isinstance(self.sort, str) or not self.sort:
            raise ValueError("References require nonempty names and sorts")


@dataclass(frozen=True, slots=True)
class Var:
    name: str
    sort: str = "entity"
    __deepcopy__ = _shared_deepcopy

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name or not isinstance(self.sort, str) or not self.sort:
            raise ValueError("Variables require nonempty names and sorts")


@dataclass(frozen=True, slots=True)
class Number:
    value: Fraction
    unit: str = ""
    __deepcopy__ = _shared_deepcopy

    def __post_init__(self):
        if isinstance(self.value, (float, bool)):
            raise TypeError("Exact numbers require integers, rational strings or Fraction")
        object.__setattr__(self, "value", Fraction(self.value))
        if not isinstance(self.unit, str):
            raise TypeError("Units require explicit identifiers")


@dataclass(frozen=True, slots=True)
class Atom:
    predicate: str
    roles: tuple[tuple[str, Any], ...]
    __deepcopy__ = _shared_deepcopy

    def __post_init__(self):
        roles = tuple(sorted(self.roles))
        if (not isinstance(self.predicate, str) or not self.predicate
                or any(not isinstance(key, str) or not key for key, _ in roles)
                or len({key for key, _ in roles}) != len(roles)):
            raise ValueError("A predicate requires distinct named roles")
        if any(not isinstance(value, (Ref, Var, Number, Atom, Form, str, bool)) for _, value in roles):
            raise TypeError("Role values require typed terms or explicit literals")
        object.__setattr__(self, "roles", roles)


@dataclass(frozen=True, slots=True)
class Form:
    op: str
    args: tuple[Any, ...]
    var: Var | None = None
    domain: Any = None
    __deepcopy__ = _shared_deepcopy

    def __post_init__(self):
        object.__setattr__(self, "args", tuple(self.args))
        unary = {"not", "possible", "capable", "permitted", "obligatory", "necessary",
                 "possibility", "capability", "permission", "obligation", "necessity",
                 "future", "past", "reported", "request", "question", "generic",
                 "perfect", "ongoing", "forall", "exists"}
        binary = {"if", "unless", "because", "before", "after", "while", "during", "until", "contrast", "means", "purpose"}
        if self.op not in unary | binary | {"and", "or"}:
            raise ValueError("Unsupported semantic constructor")
        if (self.op in unary and len(self.args) != 1 or self.op in binary and len(self.args) != 2
                or self.op in {"and", "or"} and len(self.args) < 2):
            raise ValueError("Semantic constructor has the wrong arity")
        if any(not isinstance(value, (Atom, Form)) for value in self.args):
            raise TypeError("Scope operands must be meanings")
        if self.op in {"forall", "exists"}:
            if not isinstance(self.var, Var) or len(self.args) != 1:
                raise ValueError("Quantifiers require a binder and body")
            if self.domain is not None and not isinstance(self.domain, (Ref, Atom, Form)):
                raise TypeError("A quantifier domain is a kind or restrictor meaning")
        elif self.var is not None or self.domain is not None:
            raise ValueError("Only quantifiers bind a domain")


Node = Atom | Form

# Only these exact frozen types are shared by speculative copies. A subclass
# may add mutable attributes, so it takes the ordinary reconstruction path.
_SHARED_TERM_TYPES = frozenset({Ref, Var, Number, Atom, Form})


def atom(predicate: str, **roles) -> Atom:
    return Atom(predicate, tuple(roles.items()))


@dataclass
class Context:
    """Document-local discourse references, never global aliases."""
    mentions: list[Ref] = field(default_factory=list)
    speaker: Ref | None = None
    addressee: Ref | None = None
    topic: Ref | None = None
    aliases: dict[str, Ref] = field(default_factory=dict)


@dataclass(frozen=True)
class Parsed:
    text: str
    node: Node | None
    complete: bool
    force: str = "assert"
    mentions: tuple[Ref, ...] = ()
    gaps: tuple[str, ...] = ()
    # Certified subject identities for coverage; empty means unknown relevance.
    subjects: tuple[Ref, ...] = ()
    learned: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Root:
    id: str
    source: str
    sentence: str
    node: Node
    authority: str = "source"

    def __post_init__(self):
        if (not isinstance(self.id, str) or not self.id or not isinstance(self.source, str)
                or not self.source or not isinstance(self.sentence, str)
                or not isinstance(self.node, (Atom, Form)) or not isinstance(self.authority, str)):
            raise ValueError("Evidence requires identity, source, text, authority and a typed meaning")


@dataclass(frozen=True)
class Proof:
    conclusion: Node
    rule: str
    premises: tuple[Proof, ...] = ()
    roots: tuple[str, ...] = ()

    def __post_init__(self):
        object.__setattr__(self, "premises", tuple(self.premises))
        object.__setattr__(self, "roots", tuple(self.roots))
        if (not isinstance(self.conclusion, (Atom, Form)) or not isinstance(self.rule, str)
                or not self.rule or any(not isinstance(p, Proof) for p in self.premises)
                or any(not isinstance(root, str) or not root for root in self.roots)):
            raise TypeError("Proofs require a meaning, inference rule and immutable evidence references")


@dataclass
class Answer:
    status: str
    complete: bool
    query: Node | None
    evidence: list[dict] = field(default_factory=list)
    proof: list[Proof] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    bindings: list[dict] = field(default_factory=list)
    view: str | None = None
    binding_results: list[dict] = field(default_factory=list)

    def as_dict(self):
        return encode(self)


def encode(value):
    if isinstance(value, Fraction):
        return {"fraction": str(value)}
    if isinstance(value, (Ref, Var, Number, Atom, Form, Root, Proof, Parsed, Answer)):
        from dataclasses import fields
        return {"type": type(value).__name__, **{f.name: encode(getattr(value, f.name)) for f in fields(value)}}
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value


def decode(value):
    if isinstance(value, list):
        return tuple(decode(v) for v in value)
    if isinstance(value, dict):
        if set(value) == {"fraction"}:
            return Fraction(value["fraction"])
        constructors = {c.__name__: c for c in (Ref, Var, Number, Atom, Form)}
        if value.get("type") in constructors:
            return constructors[value["type"]](**{k: decode(v) for k, v in value.items() if k != "type"})
        return {k: decode(v) for k, v in value.items()}
    return value
