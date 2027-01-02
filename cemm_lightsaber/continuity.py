"""Source-local co-reference and reusable observation equations.

Only earlier attestations enter this index. A co-reference is one
reversible alternative within a source, never a stored equality.
"""
from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations

from . import induction


@dataclass(frozen=True, slots=True)
class Equation:
    left: str
    right: str
    support: tuple
    terms: frozenset


@dataclass(frozen=True, slots=True)
class Context:
    alias: tuple = ()
    witnesses: tuple = ()
    equations: tuple = ()

    def bridge(self, source, target, exclude=()):
        blocked = frozenset(exclude)
        for eq in self.equations:
            if ({source,target} == {eq.left,eq.right} and
                    blocked.isdisjoint(eq.support)):
                return eq.support
        return ()


class Continuity:
    def __init__(self,prior=()):
        self.profiles = defaultdict(lambda:defaultdict(dict))
        self.fillers = defaultdict(set)
        self.rows = defaultdict(list)
        self.pairs = defaultdict(set)
        self.overlap = defaultdict(set)
        self.prior = tuple(prior)
        self.local = {}

    def _partners(self,key):
        profile = self.profiles.get(key)
        if not profile:
            return
        candidates = set().union(*(self.fillers[field,value]
                                   for field,values in profile.items() for value in values))
        for other in sorted(candidates-{key}):
            alt = self.profiles[other]
            shared = sorted(set(profile) & set(alt))
            if any(profile[k].keys()!=alt[k].keys() for k in shared):
                continue
            # Multiple cuts of the same two observations cannot establish
            # two agreements. Both the field and its filler must vary.
            pairs = [(v,profile[k][v],alt[k][v]) for k in shared
                     if len(profile[k])==1 for v in profile[k]]
            for (a,x,y),(b,u,v) in combinations(pairs,2):
                if a!=b and len({x,y,u,v})==4:
                    yield other,(x,y,u,v)
                    break

    def context(self,reading):
        alias,proof = (),()
        hits = list(self._partners(reading.key))
        if len(hits)==1:
            other,edges = hits[0]
            if len(list(self._partners(other)))==1:
                alias,proof = other,edges
        keys = {' '.join(reading.key),' '.join(alias)}
        maps = tuple(eq for eq in self.equations() if eq.terms.isdisjoint(keys))
        return Context(alias,proof,maps)

    def equations(self):
        return self.prior + tuple(eq for pair in self.local.values() for eq in pair)

    def add(self,readings,rows):
        for r in readings:
            v = r.value.casefold()
            self.profiles[r.key][r.field].setdefault(v,r.edge)
            self.fillers[r.field,v].add(r.key)
        # Reconsider only cue pairs affected by this observation. Use the
        # ordinary relation solver for reversal and crossed assignments.
        touched = set()
        for row in rows:
            if row.pair[0]==row.pair[1]:
                continue
            self.rows[row.cue].append(row)
            pair = tuple(sorted(row.pair))
            for other in self.pairs[pair]-{row.cue}:
                key = tuple(sorted((row.cue,other)))
                self.overlap[key].add(pair)
            self.pairs[pair].add(row.cue)
            touched.add(row.cue)
        for (a,b),pairs in self.overlap.items():
            if len(pairs)<2 or (a not in touched and b not in touched):
                continue
            inventory = {a:self.rows[a],b:self.rows[b]}
            result = []
            for source,target,flip,proof in induction.correspondences(inventory):
                if source!=a:
                    continue
                terms = frozenset(x for r in self.rows[a] if r.witness in proof for x in r.pair)
                for port in (0,1):
                    result.append(Equation(induction.field(a,port),
                                           induction.field(b,port^flip),proof,terms))
            self.local[a,b] = tuple(result)


def operation(site):
    """Only a binary action with fully aligned ports has a direct inverse."""
    pattern = site.pattern
    if (len(pattern)<3 or {pattern[0],pattern[-1]}!={('target',),('argument',0)}
            or any(not isinstance(x,str) for x in pattern[1:-1])):
        return
    return induction.field(pattern[1:-1],int(pattern[-1]==('target',)))


def trajectories(history,site):
    """Can the measured role itself name an initial state next time?

    Infer this within an operation only. Distinct training episodes must
    predict the same role under changes of both target and value. This
    transports existing likelihoods and adds no extra trial.
    """
    groups = defaultdict(list)
    for t in history:
        f = t.forecast
        if (f.site.pattern==site.pattern and f.site.relation!=site.relation
                and induction.field(*t.sensor)==site.relation):
            groups[f.site.block].append(t)
    for block,group in groups.items():
        if any(t.preference not in ('read','write') for t in group):
            continue
        roles = {next(code for code,value in t.forecast.outputs
                      if value.casefold()==t.actual.casefold()) for t in group}
        if len(roles)!=1:
            continue
        for a,b in combinations(group,2):
            if (a.forecast.participants.isdisjoint(b.forecast.participants)
                    and a.actual.casefold()!=b.actual.casefold()
                    and a.forecast.origin!=b.forecast.origin
                    and a.forecast.action!=b.forecast.action and a.report!=b.report):
                yield block
                break
