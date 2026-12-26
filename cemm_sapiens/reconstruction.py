"""Source-aligned semantic constraints. This module has no language vocabulary.

Positions are half-open offsets into learned lexical units, not byte offsets.
Paths are occurrence-relative. A child attachment retains its parent, and
member obligations refer to a set, never a position in the journal.
"""
from dataclasses import dataclass, asdict

@dataclass(frozen=True, slots=True)
class Anchor:
    path: str
    start: int
    end: int
    surface: str

    @classmethod
    def at(cls,path,units,start,end):
        if not 0<=start<end<=len(units):raise ValueError('empty or invalid mention')
        return cls(path,start,end,' '.join(units[start:end]))

def frontier(readings,required):
    """Keep distinct alternatives. Remove a partial reading only when another
    agrees on every assertion and supplies a missing source predicate.
    """
    required=set(required)
    sets=[frozenset(r) for r in readings]
    coverage=[{x[0] for x in r}&required for r in sets]
    return tuple(i for i,r in enumerate(sets) if not any(
        coverage[i]<coverage[j] and r<s for j,s in enumerate(sets)))

def collection(k,ids,label,evidence):
    members=frozenset(ids)
    if len(members)<2 or None in members:raise ValueError('unresolved coordination')
    for cid,c in k.collections.items():
        if (c.mode=='collective' and c.closed and c.episode==k._episode and
            frozenset(x for x,p in c.members if p==1)==members and len(c.members)==len(members)):
            return cid
    return k.new_collection(sorted(members),label=label,evidence=evidence)

def realizations(k,identity):
    """An unresolved reference warrants only forms shared by all live options."""
    if identity in k.entities:return set(k.entities[identity].aliases)
    if identity not in k.mentions:return set()
    options=[set(k.entities[x].aliases) if x in k.entities else set()
             for x,p in k.binding_options(identity) if p>0]
    return set.intersection(*options) if options else set()

def bind(k,roles,anchors):
    """Forward constraint. A mention must be grounded along its own path.
    Multiple equally named members are left unresolved.
    """
    rows=[]
    for a in anchors:
        port,_,mode=a.path.partition('#')
        x=roles.get(port)
        if mode=='member':
            candidates=[m for m,p in k.collection_members(x) if p==1]
        else:candidates=[x]
        hits=[m for m in candidates if a.surface.casefold() in realizations(k,m)]
        # Preserve the unique role bearer even when the source used a
        # description rather than a name.  Reverse reconstruction will accept
        # that mapping only if a native descriptor constraint independently
        # links this occurrence, role and identity.
        identity=hits[0] if len(hits)==1 else candidates[0] if len(candidates)==1 else None
        rows.append({**asdict(a),'id':identity,'lexical':len(hits)==1})
    return rows

def described(k,uid,port,identity,surface):
    """Return a native, occurrence-scoped witness for a descriptive anchor."""
    event='frame:'+uid
    if any(row.event==event and row.role==port and row.subject==identity
           for row in getattr(k,'ordinals',())):
        return True
    # Ordinary nominal/adjectival descriptions can be warranted by a live
    # fluent without promoting a class label to a global entity alias.
    occurrence=k._event_index.get(uid)
    tick=occurrence.start if occurrence else k.now
    for row in k.states:
        if row.subject!=identity or row.polarity<1:continue
        if row.relation.split('::')[-1] not in ('kind','attribute','color','name'):continue
        schema=k.relation_schema(row.relation.split('::')[-1])
        available=row.active(tick)
        if not available and schema.persistent and row.start<=tick:
            # A persistent description remains a valid identity witness when
            # no later incompatible value supersedes it.  State intervals can
            # close at an interpretation boundary; that bookkeeping must not
            # make ``a jar was a present; the present ...`` irreconstructible.
            available=not any(other.subject==identity and
                other.relation.split('::')[-1]==row.relation.split('::')[-1] and
                other.polarity>0 and other.start>row.start and
                other.start<=tick and other.value!=row.value
                for other in k.states)
        if not available:continue
        if surface.casefold() in realizations(k,row.value):return True
    return False

def project(k,uid,units):
    """Reverse constraint. Decode from the current event and live aliases.
    No search for a matching string elsewhere in the record or world.
    """
    trace=k.readings[uid]
    event=k._event_index.get(uid)
    lost=[]
    edges=[]
    if event is None or event.operator!=trace['operator']:lost.append('@predicate')
    frame=k.frames.get('frame:'+uid)
    if not frame or frame.polarity!=trace['sign'] or frame.phase!=trace['phase']:
        lost.append('@scope')
    groups={}
    expected=trace['required']
    if not expected or expected!=[[a['path'],a['start'],a['end'],a['surface']] for a in trace['anchors']]:
        lost.append('@coverage')
    for row in trace['anchors']:
        path=row['path']
        port,_,mode=path.partition('#')
        ident=row['id']
        root=event.roles.get(port) if event else None
        if mode=='member':
            groups.setdefault(port,set()).add(ident)
            valid=ident in dict(k.collection_members(root,minimum=1.))
        else:
            valid=ident==root
        if '/' in port:
            parent=port.rsplit('/',1)[0]
            valid=valid and event is not None and event.roles.get(parent)==trace['parents'].get(parent)
        start,end=row['start'],row['end']
        observed=' '.join(units[start:end])
        aliases=realizations(k,ident)
        form=next((s for s in aliases if s.casefold()==observed.casefold()),None)
        if (not form and not row.get('lexical',True) and
                described(k,uid,port,ident,observed)):
            form=observed
        if not valid or not form or form.casefold()!=row['surface'].casefold():
            lost.append(path)
        else:edges.append((path,ident,start,end,form))
    for role,ids in groups.items():
        group=k.collections.get(event.roles.get(role)) if event else None
        if (not group or group.mode!='collective' or not group.closed or
            {x for x,p in group.members}!=ids):lost.append(role+'#membership')
    if tuple(units)!=tuple(trace['units']):lost.append('@source')
    # Coverage refers only to explicit obligations. Report unmatched lexical
    # positions too, so clients cannot mistake it for full sentence coverage.
    covered={i for _,_,s,e,_ in edges for i in range(s,e)}
    return dict(complete=not lost,missing=tuple(lost),recovered=tuple(edges),
                unaligned=tuple(i for i in range(len(units)) if i not in covered))

def record(k,uid,operator,sign,phase,roles,anchors,units):
    parents={a.path.rsplit('/',1)[0] for a in anchors if '/' in a.path}
    k.readings[uid]=dict(operator=operator,sign=sign,phase=phase,units=list(units),
                         required=[[a.path,a.start,a.end,a.surface] for a in anchors],
                         parents={p:roles.get(p) for p in sorted(parents)},anchors=bind(k,roles,anchors))
    return project(k,uid,units)

def components(spans,joins):
    """Partition mention spans by intervening licensed coordination edges."""
    if not spans:return ()
    result=[[0]]
    for i,((_,left),(right,_)) in enumerate(zip(spans,spans[1:]),1):
        if left>right:raise ValueError('mentions must be disjoint and ordered')
        if not any(left<=j<right for j in joins):result.append([])
        result[-1].append(i)
    return tuple(tuple(group) for group in result)
