"""Identity, provenance and physical coordinates. No interpretation here."""
from dataclasses import dataclass, replace
from math import isfinite


def name(x):
    if type(x) is not str or not x.strip():
        raise ValueError("nonempty identifier required")
    return x


def natural(i):
    if type(i) is not int or i < 0:
        raise ValueError("invalid coordinate")
    return i


def real(x):
    if type(x) not in (int, float) or not isfinite(x):
        raise ValueError("finite number required")
    return x


def data(x):
    if type(x) is tuple:
        for item in x:
            data(item)
    elif type(x) is float:
        real(x)
    elif type(x) not in (str, int, bool, type(None), bytes):
        raise ValueError("only immutable scalar or tuple data")
    return x


def segments(p):
    if type(p) is not tuple or not p:
        raise ValueError("structured path required")
    return tuple(map(name, p))


def legacy_path(text):
    """Import a separated path once. Backslash quotes a literal separator."""
    parts = ['']
    escaped = False
    for c in name(text):
        if escaped:
            parts[-1] += c
            escaped = False
        elif c == '\\':
            escaped = True
        elif c in '/:':
            parts.append('')
        else:
            parts[-1] += c
    if escaped:
        raise ValueError("dangling escape")
    return segments(tuple(parts))


@dataclass(frozen=True, slots=True)
class Address:
    document: str
    revision: int
    unit: int
    start: int
    end: int
    path: tuple = ()
    scope: str = 'local'

    def __post_init__(self):
        name(self.document)
        name(self.scope)
        natural(self.revision)
        natural(self.unit)
        if natural(self.start) >= natural(self.end):
            raise ValueError("empty span")
        if self.path != ():
            segments(self.path)

    def child(self, role):
        return replace(self, path=self.path + (name(role),))

    def span(self, start, end):
        if start < self.start or end > self.end:
            raise ValueError("span outside owner")
        return replace(self, start=start, end=end)

    def contains(self, other):
        return (self.document == other.document and self.revision == other.revision
                and self.unit == other.unit and self.scope == other.scope
                and self.start <= other.start < other.end <= self.end
                and other.path[:len(self.path)] == self.path)


@dataclass(frozen=True, slots=True)
class Evidence:
    identity: str
    sequence: int
    parents: tuple
    roots: frozenset
    payload: object
    address: Address | None = None
    path: tuple = ()
    family: str | None = None
    channel: str = 'observation'
    reliability: float = 1.
    observed_at: float | None = None
    event_time: float | None = None

    def __post_init__(self):
        name(self.identity)
        name(self.channel)
        natural(self.sequence)
        data(self.payload)
        if not 0 <= real(self.reliability) <= 1:
            raise ValueError("invalid reliability")
        for t in (self.observed_at, self.event_time):
            if t is not None:
                real(t)
        if type(self.roots) is not frozenset or not self.roots:
            raise ValueError("missing lineage")
        for key in self.roots:
            name(key)
        if self.parents:
            segments(self.parents)
            if (self.family is not None or self.identity in self.roots
                    or self.address is not None or self.path != ()):
                raise ValueError("derived origin")
        else:
            name(self.family)
            if (self.parents != () or self.roots != {self.identity}
                    or type(self.address) is not Address
                    or self.address.document != segments(self.path)[0]):
                raise ValueError("invalid root")
