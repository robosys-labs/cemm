"""Scoped bindings for nominal dependents and inverse views of an occurrence.

All constraints are local to a single occurrence. A projection can name a
dependent only if the parent and the licensing relation are present as well.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class Projection:
    path:str
    fixed:tuple
    def matches(self,ports):
        return self.path in ports and all(ports.get(p) in ids for p,ids in self.fixed)

def project(ports,query,hole):
    """An explicit extent licenses access to the substance, not the reverse.
    Other relations, including containment, never identify an item with its host.
    """
    if hole in query or hole not in ports:return
    conditions=[]
    for role,options in query.items():
        if not options:return
        if ports.get(role) in options:
            conditions.append((role,options))
            continue
        route=role+'/extent'
        if ports.get(route) not in options or not ports.get(role):return
        conditions.extend(((route,options),(role,(ports[role],))))
    return Projection(hole,tuple(conditions))

def bearer(host,relation,target,allowed):
    if not host or not target or host==target or relation not in allowed:return
    return target,host

def ordered(tag,anchor):
    """The direction forms part of the answer and may not be reconstructed
    from another event that happens to have the same time anchor."""
    if anchor is None:return None
    return (tag,anchor) if tag else (anchor,)

def unique_head(heads,nominals,clear):
    viable=set(heads)-set(nominals)
    if len(viable)==1 and clear:return next(iter(viable))

def candidates(plans, occurrences):
    """Restrict an excerpt search when every reading has an explicit event.

    None means the evidence cannot constrain retrieval. An empty set means
    known occurrences refute the requested arguments or are outside scope.
    Missing ports are open. A conflicting bound port cannot be ignored.
    """
    if not plans:return None
    allowed=set()
    for terms in plans:
        goals=[g for g in terms if g[0]=='event']
        if len(goals)!=1 or any(g[0] not in ('event','role','denotes') for g in terms):return None
        _,event,op=goals[0]
        fixed=[(g[2],g[3]) for g in terms if g[0]=='role' and g[1]==event
               and not str(g[3]).startswith('?')]
        if op not in occurrences:return None
        for source,actual,ports in occurrences[op]:
            if not actual:continue
            if any(p in ports and ports[p]!=value and ports.get(p+'/extent')!=value
                   for p,value in fixed):continue
            allowed.add(source)
    return frozenset(allowed)

def refinements(rules, requested, slots, senses):
    """One-way refinement with a required endpoint on the same event.
    Direction is never inferred from a shared lexical category alone."""
    for rule in rules:
        if requested not in rule['heads']:continue
        if any(not slots.get(role) for role in rule['requires']):continue
        if any(slots.get(role) for role in rule['exclude']):continue
        for op,features in senses:
            if requested!=op and set(rule['features'])<=features:
                yield op

def state_interval(tick,tense,perfect,direct,bounded):
    """Past and perfect assertions close at their reference time.
    A future perfect is projected at the future reference tick. The
    coarse clock does not locate an earlier onset for that prediction.
    """
    if tense=='future':
        reference=tick+1
        return reference,reference if bounded or (direct and perfect) else None
    if direct and (tense=='past' or perfect):return max(0,tick-1),tick
    return tick,tick if bounded else None
