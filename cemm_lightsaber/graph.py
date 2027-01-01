"""One atomic publication point. The journal contains inputs, never projections."""
from collections import defaultdict
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass, fields, replace
from hashlib import sha256
import json
import os
from pathlib import Path
from threading import RLock
from types import MappingProxyType as proxy

from .algebra import Edge, Force, Frame, Hole, Request, Term
from .solve import Factor
from .source import Address, Evidence, data, name, segments


_RECORDS = {c.__name__: c for c in (Address, Evidence, Edge, Force, Frame, Hole, Term)}


def _encode(x):
    if type(x) in _RECORDS.values():
        return [type(x).__name__, *(_encode(getattr(x, f.name)) for f in fields(x))]
    if type(x) is tuple:
        return ['tuple', *map(_encode, x)]
    if type(x) is frozenset:
        return ['set', *sorted(x)]
    if type(x) is bytes:
        return ['bytes', x.hex()]
    return data(x)


def _decode(x):
    if not isinstance(x, list):
        return data(x)
    tag, *items = x
    if tag == 'tuple':
        return tuple(map(_decode, items))
    if tag == 'set':
        return frozenset(items)
    if tag == 'bytes':
        return bytes.fromhex(*items)
    return _RECORDS[tag](*map(_decode, items))


def _freeze(x):
    if isinstance(x, Mapping):
        return proxy({_freeze(k): _freeze(v) for k, v in x.items()})
    if isinstance(x, (tuple, list)):
        return tuple(map(_freeze, x))
    if isinstance(x, (set, frozenset)):
        return frozenset(map(_freeze, x))
    if type(x) in _RECORDS.values():
        return x
    return data(x)


def _batch(previous, events):
    body = json.dumps(_encode(events), separators=(',', ':'), allow_nan=False)
    return sha256((previous + body).encode()).hexdigest() + ' ' + body


@dataclass(frozen=True, slots=True)
class Snapshot:
    revision: int
    journal: tuple
    evidence: Mapping
    inactive: frozenset
    supports: Mapping
    terms: Mapping
    reverse: Mapping
    missing: Mapping
    queue: tuple
    views: Mapping
    builders: tuple
    pin: object
    watches: frozenset = frozenset()

    def active(self, key):
        return key in self.evidence and key not in self.inactive

    def roots(self, key):
        return self.evidence[key].roots if self.active(key) else frozenset()

    def families(self, key):
        return frozenset(self.evidence[r].family for r in self.roots(key))

    def factors(self):
        for obj, support in self.supports.items():
            if type(obj) is tuple:
                _, scope, rows, default, dependencies = obj
                roots = sorted({r for row in support for k in row for r in self.roots(k)})
                table = {row: w if w is not None else float('-inf') for row, w in rows}
                yield Factor(scope, table, default if default is not None else float('-inf'),
                             tuple(roots), dependencies)

    def request(self, owner, path, context, givens=(), *, occurrence=None, force=Force(),
                branch='actual', scope='local', time=None, world='local', missing=(), direction=1):
        frame = Frame(owner if occurrence is None else occurrence, context, force,
                      scope, branch, time, world)
        return Request(owner, path, frame, givens, self.revision, self.pin, missing, direction)

    def solve(self, request):
        from .validation import solve_native
        return solve_native(self, request)


_EMPTY = proxy({})


class Graph:
    def __init__(self, path=None):
        self._state = Snapshot(0, (), _EMPTY, frozenset(), _EMPTY, _EMPTY, _EMPTY,
                               _EMPTY, (), _EMPTY, (), object())
        self._builders = {}
        self._lock = RLock()
        self._writing = False
        self._path = None
        if path is not None:
            file = Path(path)
            file.touch(exist_ok=True)
            with file.open('rb+') as stream:
                while True:
                    offset = stream.tell()
                    raw = stream.readline()
                    if not raw.endswith(b'\n'):
                        if raw:
                            stream.truncate(offset)
                        break
                    self._restore(raw[:-1].decode())
            self._path = file

    def _restore(self, line):
        try:
            events = _decode(json.loads(line[65:]))
            if not events or line != _batch(self._previous(), events):
                raise ValueError("journal checksum")
            with self.transaction() as tx:
                for event in events:
                    tx._apply(event)
                if tuple(tx._events) != events:
                    raise ValueError("noncanonical batch")
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            raise ValueError("corrupt journal") from exc

    def _previous(self):
        return self._state.journal[-1][:64] if self.revision else ''

    @classmethod
    def replay(cls, journal, builders=None):
        g = cls()
        for line in journal:
            g._restore(line)
        for key, builder in (builders or {}).items():
            g.register(key, builder)
        return g

    def snapshot(self):
        return self._state

    def journal(self):
        return self._state.journal

    @property
    def revision(self):
        return self._state.revision

    @property
    def terms(self):
        return self._state.terms

    def active(self, key):
        return self._state.active(key)

    def roots(self, key):
        return self._state.roots(key)

    def families(self, key):
        return self._state.families(key)

    def semantic_snapshot(self):
        s = self._state
        live = {k: replace(e, sequence=0) for k, e in s.evidence.items() if s.active(k)}
        return (proxy(live), s.supports, s.views, s.missing, s.queue)

    def view(self, key):
        return self._state.views[key]

    @contextmanager
    def _exclusive(self):
        with self._lock:
            if self._writing:
                raise RuntimeError("nested write")
            self._writing = True
            try:
                yield
            finally:
                self._writing = False

    def register(self, key, builder):
        with self._exclusive():
            if name(key) in self._builders:
                raise ValueError("duplicate projection")
            value = _freeze(builder(replace(self._state, views=_EMPTY)))
            self._builders[key] = builder
            self._state = replace(self._state, builders=tuple(self._builders),
                                  views=proxy({**self._state.views, key: value}))

    def _append(self, batch):
        if self._path is None:
            return
        raw = (batch + '\n').encode()
        with self._path.open('r+b', buffering=0) as stream:
            offset = stream.seek(0, os.SEEK_END)
            expected = sum(len(line) + 1 for line in self.journal())
            if offset != expected:
                raise RuntimeError("stale journal")
            try:
                if stream.write(raw) != len(raw):
                    raise OSError("short write")
                os.fsync(stream.fileno())
            except BaseException:
                stream.truncate(offset)
                raise

    @contextmanager
    def transaction(self, *, revision=None):
        with self._exclusive():
            base = self._state
            if revision is not None and revision != base.revision:
                raise RuntimeError("stale revision")
            tx = Transaction(base)
            try:
                yield tx
            finally:
                tx._closed = True
            if not tx._events:
                return
            batch = _batch(self._previous(), tuple(tx._events))
            staged = tx._snapshot(batch)
            views = {key: _freeze(fn(staged)) for key, fn in self._builders.items()}
            staged = replace(staged, views=proxy(views))
            if self._state is not base:
                raise RuntimeError("retry at new revision")
            self._append(batch)
            self._state = staged

    def withdraw(self, path):
        with self.transaction() as tx:
            tx.withdraw(path)


class Transaction:
    def __init__(self, base):
        self._base = base
        self._evidence = dict(base.evidence)
        self._dead = set(base.inactive)
        self._supports = dict(base.supports)
        self._terms = dict(base.terms)
        self._reverse = defaultdict(frozenset, base.reverse)
        self._watches = set(base.watches)
        self._missing = {sig: tuple(k for k in keys if (sig, k) not in base.watches)
                         for sig, keys in base.missing.items()}
        self._missing = {sig: keys for sig, keys in self._missing.items() if keys}
        self._queue = list(base.queue)
        self._events = []
        self._closed = False

    def _snapshot(self, line):
        b = self._base
        # Watched terms and their projections share the same lifetime. Derive pending
        # reads again even when the last sufficient provider just disappeared.
        watches = frozenset((sig, k) for sig, k in self._watches if k in self._terms)
        if watches:
            providers = {(e.owner,) + e.path for e in self._supports
                         if isinstance(e, Edge) and not isinstance(e.value, Hole)}
            for sig, k in sorted(watches):
                if sig not in providers:
                    self._missing[sig] = self._missing.get(sig, ()) + (k,)
        return Snapshot(b.revision + 1, b.journal + (line,), proxy(dict(self._evidence)),
                        frozenset(self._dead), proxy(dict(self._supports)), proxy(dict(self._terms)),
                        proxy(dict(self._reverse)), proxy(dict(self._missing)), tuple(self._queue),
                        _EMPTY, b.builders, object(), watches)

    def _roots(self, requires):
        if any(k not in self._evidence or k in self._dead for k in segments(requires)):
            raise ValueError("inactive or absent dependency")
        return frozenset().union(*(self._evidence[k].roots for k in requires))

    def observe(self, *, path, family, root, address, payload, reliability=1.,
                observed_at=None, event_time=None, channel='observation'):
        name(root)
        e = Evidence(root, len(self._evidence), (), frozenset({root}), payload,
                     address, path, family, channel, reliability, observed_at, event_time)
        self._apply(('put', e))
        return root

    def derive(self, key, *, requires, payload=None):
        e = Evidence(key, len(self._evidence), requires, self._roots(requires), payload,
                     channel='derived')
        self._apply(('put', e))
        return key

    def rebuild(self, key):
        if key not in self._base.builders:
            raise KeyError(key)
        # All projections are rebuilt at publication.

    def add_factor(self, factor, *, requires):
        roots = self._roots(requires)
        if type(factor) is not Factor or set(factor.evidence) - roots:
            raise ValueError("unwitnessed factor")
        obj = ('factor', factor.scope, tuple((row, None if w == float('-inf') else w)
                                             for row, w in factor.table.items()),
               None if factor.default == float('-inf') else factor.default, factor.dependencies)
        self._apply(('support', obj, requires))

    def add_term(self, term, *, requires):
        if type(term) is not Term:
            raise ValueError("invalid term")
        self._apply(('support', term, requires))

    def justify(self, key, *, requires):
        self.add_term(self._terms[key], requires=requires)

    def assert_edge(self, *, owner, path, value, address, context, requires,
                    occurrence=None, force=Force(), branch='actual', time=None,
                    world='local', direction=1):
        frame = Frame(owner if occurrence is None else occurrence, context, force,
                      address.scope, branch, time, world)
        edge = Edge(owner, path, value, address, frame, direction)
        self._apply(('support', edge, requires))
        return edge

    def watch(self, signature, key):
        """Rebuild a persistent term dependency alongside synchronous projections."""
        self._apply(('watch', segments(signature), name(key)))

    def subscribe(self, signature, key):
        self._apply(('subscribe', segments(signature), name(key)))

    def wake(self, signature):
        self._apply(('wake', segments(signature)))

    def drain(self):
        result = tuple(self._queue)
        self._apply(('drain',))
        return result

    def withdraw(self, path):
        prefix = segments(path)
        for k, e in self._evidence.items():
            if e.path[:len(prefix)] == prefix:
                self.retract(k)

    def retract(self, key):
        self._apply(('retract', name(key)))

    def correct(self, key, **replacement):
        if key not in self._evidence or key in self._dead or replacement['root'] in self._evidence:
            raise ValueError("invalid replacement")
        new = self.observe(**replacement)
        self.retract(key)
        return new

    def _apply(self, event):
        if self._closed:
            raise RuntimeError("closed transaction")
        op, *args = event
        if op == 'put':
            e, = args
            k = e.identity
            old = self._evidence.get(k)
            if old:
                if old != replace(e, sequence=old.sequence):
                    raise ValueError("identity reused")
                return
            if e.sequence != len(self._evidence):
                raise ValueError("availability order")
            if e.parents and self._roots(e.parents) != e.roots:
                raise ValueError("incorrect lineage")
            if not e.parents and any(p.path == e.path and p.address.revision > e.address.revision
                                     for p in self._evidence.values()):
                raise ValueError("stale source revision")
            if e.path:
                for previous in self._evidence.values():
                    if previous.path == e.path and previous.address.revision < e.address.revision:
                        self._invalidate(previous.identity)
            self._evidence[k] = e
            for parent in e.parents:
                self._reverse[parent] |= {k}
        elif op == 'support':
            obj, requires = args
            roots = self._roots(requires)
            if type(obj) is not tuple and obj.address and not any(self._evidence[r].address.contains(obj.address)
                                       for r in roots):
                raise ValueError("unsupported address")
            if type(obj) is Term:
                if obj.kind in ('occurrence', 'proposition') and not obj.frame:
                    raise ValueError("missing proposition envelope")
                if self._terms.get(obj.identity, obj) != obj:
                    raise ValueError("term collision")
                self._terms[obj.identity] = obj
            elif type(obj) is not Edge and not (type(obj) is tuple and obj[0] == 'factor'):
                raise ValueError("invalid conclusion")
            parents = frozenset(requires)
            current = self._supports.get(obj, frozenset())
            if parents in current:
                return
            self._supports[obj] = current | {parents}
            for parent in parents:
                self._reverse[parent] |= {obj}
            if type(obj) is Edge:
                self._wake((obj.owner,) + obj.path)
        elif op == 'retract':
            key, = args
            if key in self._dead:
                return
            if key not in self._evidence:
                raise ValueError("unknown observation")
            self._invalidate(key)
        elif op == 'watch':
            signature, key = args
            if key not in self._terms:
                raise ValueError("unknown subscriber")
            if (signature, key) in self._watches:
                return
            self._watches.add((signature, key))
        elif op == 'subscribe':
            signature, key = args
            if key in self._missing.get(signature, ()):
                return
            self._missing[signature] = self._missing.get(signature, ()) + (key,)
        elif op == 'wake':
            if not self._wake(*args):
                return
        elif op == 'drain':
            if not self._queue:
                return
            self._queue.clear()
        else:
            raise ValueError("unknown event")
        self._events.append(event)

    def _wake(self, signature):
        waiting = self._missing.pop(signature, ())
        self._queue.extend(k for k in waiting if k not in self._queue)
        return waiting

    def _invalidate(self, key):
        pending = [key]
        while pending:
            k = pending.pop()
            if k in self._dead:
                continue
            self._dead.add(k)
            for p in self._evidence[k].parents:
                self._reverse[p] -= {k}
            for child in self._reverse.pop(k, ()):
                if isinstance(child, str):
                    pending.append(child)
                    continue
                old = self._supports[child]
                live = frozenset(row for row in old if k not in row)
                for parent in frozenset().union(*old) - frozenset().union(*live) - {k}:
                    self._reverse[parent] -= {child}
                if live:
                    self._supports[child] = live
                else:
                    del self._supports[child]
                    if isinstance(child, Term):
                        self._watches = {(sig, t) for sig, t in self._watches if t != child.identity}
                        del self._terms[child.identity]
