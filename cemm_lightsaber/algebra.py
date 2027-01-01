"""Addressed values shared by storage, inference and validation."""
from dataclasses import dataclass, field
from .source import Address, data, name, real, segments


def typed(items, cls):
    if type(items) is not tuple or any(type(item) is not cls for item in items):
        raise ValueError(f"expected tuple of {cls.__name__}")


@dataclass(frozen=True, slots=True)
class Force:
    polarity: int = 1
    modality: str = 'assertion'
    attribution: str | None = None
    quotation: str | None = None
    phase: str = 'open'

    def __post_init__(self):
        if type(self.polarity) is not int or self.polarity not in (-1, 1):
            raise ValueError("invalid polarity")
        name(self.modality)
        name(self.phase)
        for ref in (self.attribution, self.quotation):
            if ref is not None:
                name(ref)


@dataclass(frozen=True, slots=True)
class Frame:
    occurrence: str
    context: str
    force: Force = Force()
    scope: str = 'local'
    branch: str = 'actual'
    time: float | None = None
    world: str = 'local'

    def __post_init__(self):
        for x in (self.occurrence, self.context, self.scope, self.branch, self.world):
            name(x)
        if type(self.force) is not Force:
            raise ValueError("invalid force")
        if self.time is not None:
            real(self.time)


@dataclass(frozen=True, slots=True)
class Hole:
    role: str
    domain: tuple
    kind: str = 'value'

    def __post_init__(self):
        name(self.role)
        name(self.kind)
        if type(self.domain) is not tuple or len(set(data(self.domain))) != len(self.domain):
            raise ValueError("invalid domain")


@dataclass(frozen=True, slots=True)
class Term:
    identity: str
    kind: str
    address: Address | None = None
    labels: tuple = ()
    frame: Frame | None = None

    def __post_init__(self):
        name(self.identity)
        if self.kind not in ('form', 'concept', 'individual', 'occurrence', 'value',
                             'collection', 'context', 'proposition', 'goal'):
            raise ValueError("unknown term type")
        if self.address is not None and type(self.address) is not Address:
            raise ValueError("invalid address")
        if self.frame is not None and (type(self.frame) is not Frame or
                                       not self.address or self.frame.scope != self.address.scope):
            raise ValueError("invalid frame")
        typed(self.labels, tuple)
        for label, mass in self.labels:
            name(label)
            if real(mass) < 0:
                raise ValueError("negative mass")

    def label(self):
        return min(self.labels, key=lambda p: (-p[1], -len(p[0]), p[0]),
                   default=(self.identity, 0))[0]


@dataclass(frozen=True, slots=True)
class Guard:
    port: str
    operation: str
    expected: object = None

    def __post_init__(self):
        name(self.port)
        if self.operation not in ('present', 'equal', 'kind'):
            raise ValueError("unknown guard")
        data(self.expected)

    def accepts(self, args):
        x = args.get(self.port)
        if x is None or isinstance(x, Hole):
            return False
        if self.operation == 'kind':
            return isinstance(x, Term) and x.kind == self.expected
        return self.operation == 'present' or x == self.expected


@dataclass(frozen=True, slots=True)
class Effect:
    port: str
    operation: str
    source: str | None = None

    def __post_init__(self):
        name(self.port)
        if self.operation not in ('write', 'remove'):
            raise ValueError("unknown effect")
        if self.source is not None:
            name(self.source)


@dataclass(frozen=True, slots=True)
class Schema:
    identity: str
    roles: tuple
    guards: tuple = ()
    effects: tuple = ()

    def __post_init__(self):
        name(self.identity)
        if len(set(segments(self.roles))) != len(self.roles):
            raise ValueError("duplicate role")
        typed(self.guards, Guard)
        typed(self.effects, Effect)
        if (any(x.port not in self.roles for x in self.guards + self.effects)
                or any(x.source and x.source not in self.roles for x in self.effects)
                or len({x.port for x in self.effects}) != len(self.effects)):
            raise ValueError("unbound or duplicate target")

    def simulate(self, args):
        if (set(args) - set(self.roles) or not all(g.accepts(args) for g in self.guards)
                or any(args.get(e.source or e.port) is None or
                       isinstance(args[e.source or e.port], Hole) for e in self.effects)):
            raise ValueError("unresolved guard or source")
        return tuple((e.port, None if e.operation == 'remove' else args[e.source or e.port])
                     for e in self.effects)


@dataclass(frozen=True, slots=True)
class Construction:
    identity: str
    pattern: tuple
    schema: Schema
    ports: tuple

    def __post_init__(self):
        name(self.identity)
        segments(self.pattern)
        typed(self.ports, tuple)
        if type(self.schema) is not Schema:
            raise ValueError("invalid schema")
        seen = set()
        for port, index in self.ports:
            if (port not in self.schema.roles or port in seen or type(index) is not int
                    or not 0 <= index < len(self.pattern)):
                raise ValueError("invalid alignment")
            seen.add(port)


@dataclass(frozen=True, slots=True)
class Edge:
    owner: str
    path: tuple
    value: object
    address: Address
    frame: Frame
    direction: int = 1

    def __post_init__(self):
        name(self.owner)
        segments(self.path)
        if type(self.value) is Hole:
            if self.value.role != self.path[-1]:
                raise ValueError("misplaced hole")
        elif data(self.value) is None:
            raise ValueError("use an explicit hole")
        if (type(self.direction) is not int or self.direction not in (-1, 1)
                or type(self.frame) is not Frame or type(self.address) is not Address
                or self.address.scope != self.frame.scope):
            raise ValueError("invalid edge envelope")


@dataclass(frozen=True, slots=True)
class Request:
    owner: str
    path: tuple
    frame: Frame
    givens: tuple
    revision: int
    pin: object = field(repr=False)
    missing: tuple = ()
    direction: int = 1

    def __post_init__(self):
        name(self.owner)
        segments(self.path)
        if type(self.frame) is not Frame or self.direction not in (-1, 1):
            raise ValueError("invalid request")
        typed(self.givens, tuple)
        typed(self.missing, tuple)
        for path, value in self.givens:
            segments(path)
            data(value)
        for path in self.missing:
            segments(path)
