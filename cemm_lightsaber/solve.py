"""Finite joint inference. All internal factor and normalizer values are logs."""
from collections import defaultdict, deque
from dataclasses import dataclass
import heapq
from itertools import combinations, product
from math import exp, inf, log1p, fsum, prod
from types import MappingProxyType as proxy

from .source import data, name, natural, real, segments


def _logadd(a, b):
    if a == -inf or b == -inf:
        return max(a, b)
    return max(a, b) + log1p(exp(-abs(a - b)))


@dataclass(frozen=True, slots=True)
class Factor:
    scope: tuple
    table: object
    default: float = -inf
    evidence: tuple = ()
    dependencies: tuple = ()

    def __post_init__(self):
        if len(set(segments(self.scope))) != len(self.scope):
            raise ValueError("repeated variable")
        for xs in (self.evidence, self.dependencies):
            if xs != ():
                segments(xs)
        if self.default != -inf:
            real(self.default)
        for row, score in self.table.items():
            if type(row) is not tuple or len(data(row)) != len(self.scope):
                raise ValueError("factor shape")
            if score != -inf:
                real(score)
        object.__setattr__(self, 'table', proxy(dict(self.table)))

    def weight(self, assignment):
        return self.table.get(tuple(assignment[k] for k in self.scope), self.default)


@dataclass(frozen=True, slots=True)
class Component:
    variables: tuple
    query: tuple
    state: str
    complete: bool
    residual_upper: float
    normalizer: float | None
    joint: object
    coverage: tuple
    explored: int
    frontier: tuple
    explanations: tuple
    factors: tuple
    observations: tuple
    removed: tuple
    method: str


@dataclass(frozen=True, slots=True)
class Solution:
    by_variable: object

    def component_of(self, key):
        return self.by_variable[key]

    def _groups(self, query):
        if len(set(query)) != len(query) or set(query) - self.by_variable.keys():
            raise ValueError("invalid projection")
        groups = {}
        for key in query:
            c = self.by_variable[key]
            groups[c.variables] = c
        return groups.values()

    def complete_for(self, query):
        return all(c.complete for c in self._groups(query))

    def state_for(self, query):
        states = {c.state for c in self._groups(query)}
        return next((s for s in ('infeasible', 'unproposed', 'bounded') if s in states), 'exact')

    def mass(self, query, values):
        if len(query) != len(values):
            raise ValueError("projection arity")
        result = 1.
        for c in self._groups(query):
            if c.state != 'exact':
                raise ValueError("undefined distribution")
            pairs = [(k, v) for k, v in zip(query, values) if k in c.variables]
            tests = [(c.query.index(k), v) for k, v in pairs]
            result *= fsum(p for row, p in c.joint.items() if all(row[i] == v for i, v in tests))
        return result

    def agrees(self, query):
        for c in self._groups(query):
            if c.state != 'exact':
                return False
            indices = [c.query.index(k) for k in query if k in c.variables]
            if len({tuple(row[i] for i in indices) for row in c.joint}) != 1:
                return False
        return bool(query)


def _propagate(domains, factors, incident):
    queue = deque(range(len(factors)))
    scheduled = set(queue)
    removed = []
    while queue:
        i = queue.popleft()
        scheduled.remove(i)
        f = factors[i]
        if f.default != -inf:
            if -inf not in f.table.values():
                continue
            # Finite default. Count masked completions instead of expanding a dense table.
            masked = defaultdict(int)
            for row, w in f.table.items():
                if w == -inf and all(x in domains[v] for v, x in zip(f.scope, row)):
                    for item in zip(f.scope, row):
                        masked[item] += 1
            possible = {(v, x) for v in f.scope for x in domains[v] if
                        masked[v, x] < prod(len(domains[u]) for u in f.scope if u != v)}
        else:
            possible = set()
            for row, w in f.table.items():
                if w != -inf and all(x in domains[v] for v, x in zip(f.scope, row)):
                    possible.update(zip(f.scope, row))
        for v in f.scope:
            keep = tuple(x for x in domains[v] if (v, x) in possible)
            if keep == domains[v]:
                continue
            removed.append((v, tuple(x for x in domains[v] if (v, x) not in possible), i))
            domains[v] = keep
            if not keep:
                return removed
            for other in incident[v]:
                if other != i and other not in scheduled:
                    queue.append(other)
                    scheduled.add(other)
    return removed


def _rows(scope, domains):
    return product(*(domains[k] for k in scope))


def _score(assignment, factors):
    weights = []
    for f in factors:
        w = f.weight(assignment)
        if w == -inf:
            return w
        weights.append(w)
    return fsum(weights)


def _eliminate(domains, factors, query, limit):
    """Preflight min-fill order. Budget all visited rows, including the final join."""
    scopes = [set(f.scope) for f in factors]
    remaining = domains.keys() - set(query)
    plan = []
    work = prod(len(domains[v]) for v in query)
    while remaining:
        adjacent = {v: set() for v in domains}
        for scope in scopes:
            for v in scope:
                adjacent[v].update(scope - {v})

        def cost(v):
            return sum(b not in adjacent[a] for a, b in combinations(adjacent[v], 2)), v

        v = min(remaining, key=cost)
        neighbors = adjacent[v]
        work += len(domains[v]) * prod(len(domains[u]) for u in neighbors)
        if work > limit or not neighbors:
            return None
        plan.append((v, tuple(sorted(neighbors))))
        scopes = [s for s in scopes if v not in s] + [neighbors]
        remaining.remove(v)
    if work > limit:
        return None
    active = list(factors)
    for v, scope in plan:
        bucket = [f for f in active if v in f.scope]
        active = [f for f in active if v not in f.scope]
        table = {}
        for row in _rows(scope, domains):
            a = dict(zip(scope, row))
            s = -inf
            for a[v] in domains[v]:
                s = _logadd(s, _score(a, bucket))
            if s != -inf:
                table[row] = s
        active.append(Factor(scope, table))
    logs = {}
    for row in _rows(query, domains):
        s = _score(dict(zip(query, row)), active)
        if s != -inf:
            logs[row] = s
    return logs, work


def _bound(a, factors):
    total = 0.
    for f in factors:
        if all(k in a for k in f.scope):
            score = f.weight(a)
        else:
            score = max((w for row, w in f.table.items() if
                         all(k not in a or a[k] == x for k, x in zip(f.scope, row))),
                        default=-inf)
            score = max(score, f.default)
        if score == -inf:
            return score
        total += score
    return total


def _bounded(domains, factors, limit, visit):
    order = tuple(sorted(domains, key=lambda v: (len(domains[v]),
                         -sum(v in f.scope for f in factors), v)))
    # Heap entries include the next untried child. Equal costs use insertion order.
    heap = [(0., 0, (), 0)]
    work = 0
    while heap and work < limit:
        neg, serial, prefix, start = heapq.heappop(heap)
        values = domains[order[len(prefix)]]
        for i in range(start, len(values)):
            if work == limit:
                heapq.heappush(heap, (neg, serial, prefix, i))
                break
            work += 1
            row = prefix + (values[i],)
            a = dict(zip(order, row))
            score = _bound(a, factors)
            if score == -inf:
                continue
            if len(row) == len(order):
                visit(a, score)
            else:
                heapq.heappush(heap, (-score, work, row, 0))
    return work, (order, tuple(heap)) if heap else ()


class Solver:
    def __init__(self, limit=65536, keep=32):
        self.limit = natural(limit)
        self.keep = natural(keep)

    def solve(self, domains, factors, observed=None, query=()):
        d = {}
        for k, xs in domains.items():
            xs = tuple(xs)
            if len(set(data(xs))) != len(xs):
                raise ValueError("duplicate value")
            d[name(k)] = tuple(sorted(xs, key=lambda x: (type(x).__name__, repr(x))))
        obs = dict(observed or {})
        factors = tuple(factors)
        if (set(obs) - d.keys() or set(query) - d.keys() or len(set(query)) != len(query)):
            raise ValueError("unknown or duplicate variable")
        incident = defaultdict(list)
        for i, f in enumerate(factors):
            if set(f.scope) - d.keys():
                raise ValueError("unbound factor")
            for v in f.scope:
                incident[v].append(i)
            if any(x not in d[v] for row in f.table for v, x in zip(f.scope, row)):
                raise ValueError("factor value outside domain")
        result = {}
        for start in sorted(d):
            if start in result:
                continue
            keys, indices, pending = {start}, set(), [start]
            while pending:
                for i in incident[pending.pop()]:
                    if i not in indices:
                        indices.add(i)
                        pending.extend(set(factors[i].scope) - keys)
                        keys.update(factors[i].scope)
            local = {k: d[k] for k in sorted(keys)}
            fs = tuple(factors[i] for i in sorted(indices))
            q = tuple(k for k in query if k in keys)
            c = self._component(local, fs, q or (start,), obs)
            result.update(dict.fromkeys(keys, c))
        return Solution(proxy(result))

    def _component(self, d, fs, q, obs):
        variables = tuple(d)
        coverage = tuple(d.items())
        fixed = tuple((v, obs[v]) for v in d if v in obs)
        removed, best, logs = [], [], {}
        explored, frontier, method = 0, (), 'propagation'

        def finish(state):
            exact = state == 'exact'
            norm = -inf
            if exact:
                for w in logs.values():
                    norm = _logadd(norm, w)
            joint = {r: exp(w - norm) for r, w in logs.items()} if exact else {}
            return Component(variables, q, state, exact or state == 'infeasible',
                             float(state in ('bounded', 'unproposed')),
                             norm if exact else None, proxy(joint), coverage, explored,
                             frontier, tuple(sorted(best, reverse=True)), fs, fixed,
                             tuple(removed), method)

        if not all(d.values()):
            return finish('unproposed')
        for v, x in fixed:
            if x not in d[v]:
                return finish('infeasible')
            d[v] = (x,)
        incident = defaultdict(list)
        for i, f in enumerate(fs):
            for v in f.scope:
                incident[v].append(i)
        removed.extend(_propagate(d, fs, incident))
        if not all(d.values()):
            return finish('infeasible')

        def visit(a, w):
            row = tuple(a[k] for k in q)
            logs[row] = _logadd(logs.get(row, -inf), w)
            if self.keep:
                world = tuple(a[k] for k in variables)
                item = (w, repr(world), world)
                if len(best) < self.keep:
                    heapq.heappush(best, item)
                else:
                    heapq.heappushpop(best, item)

        if prod(map(len, d.values())) <= self.limit:
            method = 'enumeration'
            for row in _rows(variables, d):
                explored += 1
                a = dict(zip(variables, row))
                w = _score(a, fs)
                if w != -inf:
                    visit(a, w)
        else:
            reduced = _eliminate(d, fs, q, self.limit)
            if reduced is not None:
                method = 'elimination'
                logs, explored = reduced
            else:
                method = 'search'
                explored, frontier = _bounded(d, fs, self.limit, visit)
                if frontier:
                    return finish('bounded')
        return finish('exact' if logs else 'infeasible')
