"""Signed native directions. A direction is not a coordinate, endpoint, or utility.

Axes belong to reference frames. A qualitative displacement has no magnitude.
Vertical-to-scalar projection is licensed only by a grounded ordered property;
no world-coordinate projection turns geographical south into lower elevation.
"""
from dataclasses import dataclass
from .model import Atom, Ref, Form, atom
from .relational import property_dimension, report

@dataclass(frozen=True)
class Direction:
    frame: str
    axis: str
    sign: int

    def dot(self, other):
        if self.frame != other.frame:return None
        return self.sign*other.sign if self.axis==other.axis else 0

    def inverse(self):return Direction(self.frame,self.axis,-self.sign)


def direction(world, ref):
    if not isinstance(ref,Ref) or ref.sort!='direction':return None
    spec=world.seed.get('direction_geometry',{}).get(ref.name)
    if not spec:return None
    return Direction(spec['frame'],spec['axis'],spec['sign'])


@dataclass(frozen=True)
class AxisProjection:
    """An explicitly supplied analogical transform, not an acquired fact.

    The target is a grounded property dimension; polarity can be reversed by
    a chart or convention. The caller is responsible for authenticating that
    convention. The reader never fabricates a map for an idiom.
    """
    frame: str
    axis: str
    target: Ref
    polarity: int = 1

    def apply(self, d, dimension):
        if type(self.polarity) is not int or self.polarity not in (-1,1):return None
        if (d.frame,d.axis,dimension)!=(self.frame,self.axis,self.target):return None
        return d.sign*self.polarity


def ordered_projection(world, prop, ref, *, mapping=None):
    d=direction(world,ref)
    if not d:return None
    dimension=property_dimension(world,prop)
    if dimension is None or world.compatibility(dimension,'ordered property') is not True:return None
    if mapping is None:
        if not world.seed['direction_geometry'][ref.name].get('ordered_projection'):return None
        mapping=AxisProjection(d.frame,d.axis,dimension)
    sign=mapping.apply(d,dimension)
    if sign is None:return None
    result=atom('property_change',property=prop,direction=Ref('increase' if sign>0 else 'decrease','change'))
    return result if report(world,result)[0] is True else None


def relative(world,subject,reference,ref):
    d=direction(world,ref)
    if d is None or d.frame=='observer' or subject==reference:return None
    n=atom('spatial_order',subject=subject,reference=reference,direction=ref)
    return n if report(world,n)[0] is not False else None


def spatial_support(world,query,roots,provenance,*,limit=64):
    """Exact inverse and same-axis strict-order chaining for fixed entities.

    No chaining between kind descriptions, across observer frames, scopes or
    chronological snapshots. Explicitly disputed/cyclic components abstain.
    Returns source trace dependencies, not an independently authenticated fact.
    """
    if world.chronological or not isinstance(query,Atom) or query.predicate!='spatial_order':return None
    def unpack(n):
        if not isinstance(n,Atom) or n.predicate!='spatial_order':return None
        r=dict(n.roles)
        if set(r)!={'subject','reference','direction'}:return None
        a,b=r['subject'],r['reference'];d=direction(world,r['direction'])
        if not d or d.frame=='observer' or not all(isinstance(v,Ref) and v.sort=='entity' and v in world.entities and not world.entities[v].provisional for v in (a,b)):return None
        return (a,b,d) if d.sign>0 else (b,a,Direction(d.frame,d.axis,1))
    target=unpack(query)
    if not target:return None
    a,b,axis=target
    edges={};neg=set();work=0
    for root in roots:
        n=root.node
        # Conjunction components retain their parent evidence; no other scope opens.
        todo=[n]
        while todo:
            n=todo.pop()
            if isinstance(n,Form) and n.op=='and':todo.extend(n.args);continue
            negative=isinstance(n,Form) and n.op=='not'
            item=unpack(n.args[0] if negative else n)
            if not item or item[2]!=axis:continue
            work+=1
            if work>limit:return None
            u,v,_=item
            if negative:neg.add((u,v));continue
            deps=provenance.get(root.id,{}).get('dependencies',())
            if deps:edges.setdefault((u,v),tuple(deps))
    # Work on the weak component containing the query's subject. Cycles and
    # explicit negative edges cannot license a chain through that component.
    component={a};changed=True
    while changed:
        old=len(component)
        for u,v in edges:
            if u in component or v in component:component.update((u,v))
        changed=len(component)!=old
    if b not in component or any(u in component and v in component for u,v in neg):return None
    adj={u:[] for u in component}
    for (u,v),deps in edges.items():
        if u in component:adj[u].append((v,deps))
    # Topological cycle check.
    degree={u:0 for u in component}
    for vs in adj.values():
        for v,_ in vs:degree[v]+=1
    queue=[u for u in component if not degree[u]];seen=0
    while queue:
        u=queue.pop();seen+=1
        for v,_ in adj[u]:
            degree[v]-=1
            if not degree[v]:queue.append(v)
    if seen!=len(component):return None
    queue=[(a,())];visited={a}
    while queue:
        u,path=queue.pop(0)
        for v,deps in adj[u]:
            result=tuple(dict.fromkeys((*path,*deps)))
            if v==b:
                # No implicit shared map or longitude wrap convention. Only
                # direct geographic inversion is licensed until a map binds.
                if axis.frame=='geographic' and path:return None
                return query,result
            if v not in visited:visited.add(v);queue.append((v,result))
    return None
