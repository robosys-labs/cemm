"""Finite typed single-write search. Only the pre-observation environment enters."""
from dataclasses import dataclass
from hashlib import sha256
from .algebra import Effect, Schema
from .source import Address, data, natural


@dataclass(frozen=True, slots=True)
class Site:
    pattern: tuple
    relation: str
    arguments: tuple
    targets: tuple
    before: tuple
    address: Address
    positions: tuple = ()

    def __post_init__(self):
        if len(self.targets) != len(self.before) or len(set(self.targets)) != len(self.targets):
            raise ValueError("incompatible reference environment")
        data((self.pattern, self.relation, self.arguments, self.targets, self.before, self.positions))

    @property
    def block(self):
        return self.pattern, self.relation, self.positions, len(self.arguments), len(self.targets)


@dataclass(frozen=True, slots=True)
class Registry:
    constructors: tuple = (('argument', 0), ('reference', 0), ('read', 1), ('write', 2))
    version: int = 1
    prior: str = 'uniform'
    order: str = 'kind,target,source'

    def manifest(self, site, budget):
        shape = len(site.arguments), len(site.targets)
        widths = tuple(max(1, (n - 1).bit_length()) for n in (len(self.constructors), *shape))
        return (self.version, self.constructors, shape, widths, self.prior, self.order,
                site.block, budget)


LANGUAGE = Registry()


@dataclass(frozen=True, slots=True)
class Program:
    target: int
    read: bool
    source: int

    @property
    def code(self):
        return self.target, self.read, self.source

    def apply(self, site):
        inputs = site.before if self.read else site.arguments
        natural(self.source)
        natural(self.target)
        if self.read and inputs[self.source] is None:
            return site.before[:self.target] + (None,) + site.before[self.target + 1:]
        # The native schema evaluates all right-hand sides against the pre-state.
        schema = Schema('projection', ('target', 'source'),
                        effects=(Effect('target', 'write', 'source'),))
        ((_, value),) = schema.simulate({'target': site.targets[self.target],
                                         'source': inputs[self.source]})
        return site.before[:self.target] + (value,) + site.before[self.target + 1:]


@dataclass(frozen=True, slots=True)
class Page:
    programs: tuple
    predictions: tuple
    manifest: tuple
    digest: str
    cursor: tuple | None
    size: int


def propose(snapshot, fragment, budget, cursor=None, registry=LANGUAGE):
    """Directly seek to the next typed expression without constructing earlier pages."""
    return expand(snapshot.revision, fragment, budget, cursor, registry)


def expand(revision, fragment, budget, cursor=None, registry=LANGUAGE):
    if not natural(budget):
        raise ValueError("empty budget")
    manifest = registry.manifest(fragment, budget)
    identity = (manifest, revision, fragment)
    digest = sha256(repr(identity).encode()).hexdigest()
    na, nt = manifest[2]
    size = nt * (na + nt)
    start = 0
    if cursor is not None:
        previous, start = cursor
        if previous != digest or not 0 < natural(start) < size:
            raise ValueError("incompatible search checkpoint")
    if registry != LANGUAGE:
        raise ValueError("unimplemented registry version")
    stop = min(size, start + budget)
    programs = []
    for ordinal in range(start, stop):
        read = ordinal >= nt * na
        index = ordinal - nt * na if read else ordinal
        target, source = divmod(index, nt if read else na)
        programs.append(Program(target, read, source))
    return Page(tuple(programs), tuple(p.apply(fragment) for p in programs),
                manifest, digest, (digest, stop) if stop < size else None, size)
