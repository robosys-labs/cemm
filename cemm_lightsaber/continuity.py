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


def _intervals(pattern):
    """Separate the ordered typed roles from their intervening material."""
    roles,spans = [],[[]]
    for item in pattern:
        if isinstance(item,str):
            spans[-1].append(item)
        else:
            roles.append(item)
            spans.append([])
    return tuple(roles),spans


def _extends(a,b,target):
    """Anti-unify two observed intervals without wildcarding a whole cue.

    Only a region that actually varied can absorb new material. Require
    the invariant material on both sides of that region to survive.
    """
    if a==b:
        return a==target
    start = end = 0
    for x,y in zip(a,b):
        if x!=y:
            break
        start += 1
    for x,y in zip(reversed(a[start:]),reversed(b[start:])):
        if x!=y:
            break
        end += 1
    return (0<start+end<=len(target) and target[:start]==a[:start]
            and (not end or target[-end:]==a[-end:]))


def trajectories(history,site):
    """Learn a reusable action shape and its observable output frame.

    Two independent assignments must support the same program. Transfer
    their original contrasts once, with no additional vote for induction.
    """
    roles,target = _intervals(site.pattern)
    groups = defaultdict(list)
    for t in history:
        earlier = t.forecast.site
        sensor = induction.field(*t.sensor)
        if site.relation not in (earlier.relation,sensor):
            continue
        previous,spans = _intervals(earlier.pattern)
        if previous==roles:
            groups[earlier.relation,sensor].append((t,spans))
    for group in groups.values():
        if any(t.preference not in ('read','write') for t,_ in group):
            continue
        programs = {next(code for code,value in t.forecast.outputs
                         if value.casefold()==t.actual.casefold()) for t,_ in group}
        if len(programs)!=1:
            continue
        for (a,x),(b,y) in combinations(group,2):
            if (not a.forecast.participants.isdisjoint(b.forecast.participants)
                    or a.actual.casefold()==b.actual.casefold()
                    or a.forecast.origin==b.forecast.origin
                    or a.forecast.action==b.forecast.action or a.report==b.report):
                continue
            if all(_extends(u,v,w) for u,v,w in zip(x,y,target)):
                yield a.forecast.site.block
                yield b.forecast.site.block
