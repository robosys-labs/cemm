"""Native qualitative topology, signed frame transforms and relative value.

Topology is not a metric and location is not automatically strict inclusion.
Only supplied frame mappings and independently supported preferences license
abstract projections. Neither produces a live transition.
"""
from dataclasses import dataclass
from .model import Atom, Form, Ref, atom, encode
from .relational import report, property_dimension
from .native_directions import Direction, AxisProjection, direction, ordered_projection


def topology(world, subject, reference, relation):
    n=atom('spatial_topology', subject=subject, reference=reference,
           relation=Ref(relation,'topology'))
    return n if report(world,n)[0] is not False else None


def topology_support(world,query,roots,provenance,*,limit=64):
    """Bounded proof over fixed participants, no scope or temporal leakage.

    Interior inclusion composes; contact/overlap/separation do not. Center
    and boundary are reference-relative anchors, not proof of containment.
    """
    if world.chronological or not isinstance(query,Atom) or query.predicate!='spatial_topology':return None
    spec=world.seed.get('topology_geometry',{})
    def unpack(n):
        if not isinstance(n,Atom) or n.predicate!='spatial_topology':return None
        r=dict(n.roles)
        if set(r)!={'subject','reference','relation'}:return None
        a,b,t=r['subject'],r['reference'],r['relation']
        if not isinstance(t,Ref) or t.sort!='topology' or t.name not in spec or a==b:return None
        if not all(isinstance(v,Ref) and v.sort=='entity' and v in world.entities and not world.entities[v].provisional for v in (a,b)):return None
        return a,b,t.name
    def equivalents(item):
        a,b,k=item;inverse=spec[k].get('inverse')
        return (item,(b,a,inverse)) if inverse else (item,)
    target=unpack(query)
    if target is None:return None
    positive={};negative=set();work=0
    for root in roots:
        todo=[root.node]
        while todo:
            n=todo.pop()
            if isinstance(n,Form) and n.op=='and':todo.extend(n.args);continue
            neg=isinstance(n,Form) and n.op=='not'
            item=unpack(n.args[0] if neg else n)
            if item is None:continue
            work+=1
            if work>limit:return None
            deps=tuple(provenance.get(root.id,{}).get('dependencies',()))
            for key in equivalents(item):
                if neg:negative.add(key)
                elif deps:positive.setdefault(key,deps)
    a,b,k=target
    # Work only on the connected containment component relevant to a query.
    # Conflicting relations are not grounds for derived conclusions.
    inside={ (u,v):deps for (u,v,t),deps in positive.items() if t=='inside' }
    component={a,b}
    for _ in range(limit):
        old=len(component)
        for u,v in inside:
            if u in component or v in component:component.update((u,v))
        if len(component)==old:break
    else:return None
    relevant={p for p in positive if p[0] in component and p[1] in component}
    if relevant & negative:return None
    if any((u,v,incompatible) in relevant for u,v,t in relevant for incompatible in spec[t].get('incompatible',())):return None
    # Reject cycles, including those created by inverse containment.
    adj={u:[] for u in component};degree={u:0 for u in component}
    for (u,v),deps in inside.items():
        if u in component:adj[u].append((v,deps));degree[v]+=1
    queue=[u for u in component if not degree[u]];seen=0
    while queue:
        u=queue.pop();seen+=1
        for v,_ in adj[u]:
            degree[v]-=1
            if not degree[v]:queue.append(v)
    if seen!=len(component):return None
    if target in negative:return None
    if target in positive:return query,positive[target]
    if k not in {'inside','contains'}:return None
    if k=='contains':a,b=b,a
    queue=[(a,())];visited={a}
    while queue:
        u,path=queue.pop(0)
        for v,deps in adj[u]:
            result=tuple(dict.fromkeys((*path,*deps)))
            if v==b:
                if (a,b,'outside') in relevant or (a,b,'separate') in relevant:return None
                return query,result
            if v not in visited:visited.add(v);queue.append((v,result))
    return None


@dataclass(frozen=True)
class AxisMap:
    """Explicit signed one-axis correspondence, not an inferred analogy."""
    source: tuple[str,str]
    target: tuple[str,str]
    polarity: int=1

    def __post_init__(self):
        if type(self.polarity) is not int or self.polarity not in (-1,1):raise ValueError('invalid polarity')
        if any(not isinstance(a,tuple) or len(a)!=2 or not all(isinstance(x,str) and x for x in a) for a in (self.source,self.target)):raise ValueError('invalid axis')

    def apply(self,d):
        if (d.frame,d.axis)!=self.source:return None
        return Direction(*self.target,d.sign*self.polarity)

    def inverse(self):return AxisMap(self.target,self.source,self.polarity)

    def then(self,other):
        if self.target!=other.source:return None
        return AxisMap(self.source,other.target,self.polarity*other.polarity)


def project_change(world,prop,ref,mapping):
    """A map must explicitly target the property's grounded dimension."""
    d=direction(world,ref);dim=property_dimension(world,prop)
    if not d or not dim or mapping.target!=('ordered',dim.name):return None
    return ordered_projection(world,prop,ref,mapping=AxisProjection(*mapping.source,dim,mapping.polarity))


def preferred_change(owner,prop,direction):
    return atom('preferred_change',owner=owner,property=prop,direction=Ref(direction,'change'))


def relative_value(world,owner,change):
    """Local sign of an explicit supported preference, not total utility.

    Exact bearer/property matching; no default good/bad sign, no extrapolation
    from one owner or domain, and no conversion of an observed change into a
    preference. Both directions supported or disputed => abstain.
    """
    if not isinstance(change,Atom) or change.predicate!='property_change' or report(world,change)[0] is not True:return None
    if not isinstance(owner,Ref) or owner not in world.entities or world.entities[owner].provisional:return None
    r=dict(change.roles);d=r['direction'].name
    if d not in {'increase','decrease'}:return None
    answers={s:world.ask(preferred_change(owner,r['property'],s)) for s in ('increase','decrease')}
    supported=[s for s,a in answers.items() if a['status']=='supported' and a['proof_verified']]
    if len(supported)!=1 or any(a['status']=='both' or a['status']=='conflict' or a['status']=='disputed' for a in answers.values()):return None
    s=supported[0];a=answers[s]
    return {'sign':1 if s==d else -1,'preference':encode(preferred_change(owner,r['property'],s)), 'projection':a['projection'],'trace':a['trace']}
