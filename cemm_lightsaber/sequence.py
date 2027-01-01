"""Compile a source-ordered dependency slice to the native finite solver."""
from dataclasses import dataclass, replace
from itertools import product
from math import prod

from .engine import instantiate
from .learning import program_factors
from .situation import Program
from .solve import Factor, Solver


@dataclass(frozen=True, slots=True)
class Chain:
    steps: tuple

    @property
    def block(self):
        return 'sequence', tuple(step.block for step in self.steps)

    @property
    def arguments(self):
        return tuple(dict.fromkeys(x for step in self.steps for x in step.arguments))

    @property
    def targets(self):
        return tuple(dict.fromkeys(x for step in self.steps for x in step.targets))

    @property
    def relation(self):
        return self.steps[-1].relation

    @property
    def address(self):
        return self.steps[-1].address


def connect(exp, prefix, relation, key, effects, budget):
    """Bind by occurrence, then walk backwards from the requested field.

    Repeated touches are ambiguous for *learning* an effect from an outcome.
    They can be executed when each occurrence has a witnessed construction.
    """
    options = {fragment.address: set() for fragment, _ in exp.groups}
    for site, _ in exp.pages:
        if site.relation == relation and site.block in effects:
            options[site.address].add(site)
    for candidate in instantiate(exp, prefix, relation, key, effects, budget, sequence=True):
        if candidate is None:
            return None
        site, _ = candidate
        options[site.address].add(site)
    steps, until = [], {key: None}
    for address in reversed(options):
        matches = options[address]
        if not any(until.keys() & set(s.targets) for s in matches):
            continue
        if len(matches) != 1:
            return None
        site, = matches
        steps.append(site)
        for target in site.targets:
            until.setdefault(target, address.end)
    if not steps or (len(steps) == 1 and len(steps[0].targets) == 1):
        return None
    steps.reverse()
    used = tuple(s.address for s in steps)
    gaps = set()
    for target in until:
        first = next(s.address.start for s in steps if target in s.targets)
        since = exp.since(relation, target, first)
        gaps.update(exp.interventions(target, since, used, until[target]))
        previous = set()
        changes = iter(s.address.start for s in steps if target in s.targets)
        next_change = next(changes, None)
        for a, r, k, v in exp.facts:
            if r != relation or k != target or (until[k] and a.start >= until[k]):
                continue
            while next_change is not None and next_change < a.start:
                previous.clear()
                next_change = next(changes, None)
            previous.add(v)
            if len(previous) > 1:
                gaps.add(('state',))
    return Chain(tuple(steps)), None, tuple(sorted(gaps))


def execute(chain, exp, effects, key):
    """One latent program per block, one new state per target per occurrence.

    A subsequent operation reads previous variables, never the local argmax.
    An explicit observation between two steps replaces just that input.
    """
    domains, factors, operators, latest = {}, [], {}, {}
    solver = Solver()
    work = 0
    for index, site in enumerate(chain.steps):
        if site.block not in operators:
            var = operators[site.block] = f'op{index}'
            rows = effects[site.block]
            codes = tuple(c for c,_ in next(iter(rows.values()))[1])
            if len(set(codes)) != len(site.targets)*(len(site.arguments)+len(site.targets)):
                raise ValueError('incomplete construction')
            domains[var] = codes
            factors.extend(program_factors(rows, codes, var))
        op = operators[site.block]
        parents = {}
        for j, target in enumerate(site.targets):
            if target not in latest:
                continue
            name, end = latest[target]
            if not any(end <= a.start < site.address.end and (r,k) == (site.relation,target)
                       for a,r,k,_ in exp.facts):
                parents[j] = name
        inputs = (op, *parents.values())
        work += len(site.targets)*prod(len(domains[x]) for x in inputs)
        if work > solver.limit:
            return solver.solve({'result': ()}, (), query=('result',)), 'result'
        tables = [{} for _ in site.targets]
        for code, *args in product(*(domains[x] for x in inputs)):
            before = list(site.before)
            for j,value in zip(parents, args):
                before[j] = value
            after = Program(*code).apply(replace(site, before=tuple(before)))
            for table,value in zip(tables,after):
                table[code,*args,value] = 0.
        for j, (target, table) in enumerate(zip(site.targets,tables)):
            name = f's{index}.{j}'
            domains[name] = tuple(dict.fromkeys(row[-1] for row in table))
            factors.append(Factor((*inputs,name), table))
            latest[target] = name, site.address.end

    query, _ = latest[key]
    return solver.solve(domains, factors, query=(query,)), query
