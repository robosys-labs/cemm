"""Finite-domain reconstruction over occurrences and a signed temporal world.

No language adapter, corpus, or mutable state. Hypotheses and evidence are
kept apart. In particular, an empty domain never counts as a verified role.
"""
from dataclasses import dataclass
from itertools import product
from math import prod

@dataclass(frozen=True,slots=True)
class Option:
    port:str
    identity:str
    evidence:tuple=()
    support:frozenset=frozenset()
    conflict:frozenset=frozenset()

@dataclass(frozen=True,slots=True)
class Reading:
    assignments:tuple=()
    evidence:tuple=()
    support:frozenset=frozenset()
    pending:frozenset=frozenset()
    opposed:frozenset=frozenset()
    @property
    def status(self):
        return 'opposed' if self.opposed else 'pending' if self.pending else 'viable'

def reconstruct(domains,*,separate=(),policies=(),fact=None,limit=256):
    """A policy is (required ports, preconditions, authority). All constraints
    in one policy must be true in the same branch of the same world."""
    if not domains:return ()
    if prod(max(1,len(v)) for v in domains.values())>limit:
        return (Reading(pending=frozenset(['budget'])),)
    out=[]
    for group in product(*(v or (None,) for v in domains.values())):
        roles={};support=set();missing=set();conflict=set();proof=[]
        for slot,option in zip(domains,group):
            if option is None:
                missing.add(slot);continue
            if option.port in roles:conflict.add(option.port)
            roles[option.port]=option.identity
            support.update((slot,k) for k in option.support)
            conflict.update((slot,k) for k in option.conflict)
            proof.extend(option.evidence)
        for a,b in separate:
            if a in roles and roles[a]==roles.get(b):conflict.add((a,b))
        applicable=[p for p in policies if set(p[0])<=roles.keys()]
        if policies and not applicable:missing.add('ports')
        for required,guards,authority in applicable or [((),(),())]:
            yes=support.copy();no=conflict.copy();unknown=missing.copy()
            sources=proof+list(authority)
            for rel,s,v in guards:
                edge=rel,roles.get(s,s),roles.get(v,v)
                status,refs=fact(*edge) if fact else (None,())
                sources.extend(refs)
                if status is False:no.add(edge)
                elif status is True:yes.add(edge)
                else:unknown.add(edge)
            out.append(Reading(tuple(sorted(roles.items())),tuple(dict.fromkeys(sources)),
                         frozenset(yes),frozenset(unknown),frozenset(no)))
    return tuple(out)

def frontier(rows):
    live=[r for r in rows if r.status=='viable']
    return tuple(r for r in live if not any(r.support<s.support for s in live))

def consensus(rows):
    live=frontier(rows)
    if not live or any(r.status=='pending' for r in rows):return None
    if len({r.assignments for r in live})!=1:return None
    return live[0].assignments

def signed(expected,positive,negative,functional):
    """An unknown value in an open relation is never evidence of denial."""
    if positive & negative or (functional and len(positive)>1):return None
    if expected in positive:return True
    if expected in negative or functional and positive:return False
    return None

@dataclass(frozen=True,slots=True)
class Obligation:
    operator:str
    port:str
    fixed:tuple
    source:str
    kind:str='event'
    denied:bool=False
    phase:str=''
    uid:str=''
    shape:str='scalar'
    references:tuple=()
    def witness(self,roles):
        return self.port in roles and all(roles.get(p) in allowed for p,allowed in self.fixed)
    def covers(self,terms):
        """Verify every fixed port and the unknown on one occurrence."""
        if not self.port:return False
        if self.uid and ('compute','equal','?event',self.uid,True) not in terms:return False
        if self.kind=='state_inverse':
            values=dict(self.fixed).get('value',())
            return any(len(g) in (4,5) and g[:2]==('state',self.operator) and
                       g[2]=='?answer' and g[3] in values for g in terms)
        if self.kind=='state':
            return any(g[:2]==('state',self.operator) and g[2] in dict(self.fixed)['actor']
                       and g[3]==self.port for g in terms)
        for goal in terms:
            if len(goal)!=3 or goal[0]!=('frame' if self.phase else 'event') or goal[2]!=self.operator:continue
            if self.phase and ('phase',goal[1],self.phase) not in terms:continue
            ports={g[2]:g[3] for g in terms if len(g)==4 and g[0] in ('participant','role','frame_role')
                   and g[1]==goal[1]}
            if ports.get(self.port)!='?answer':continue
            refs={p:(surface,allowed) for p,surface,allowed in self.references}
            fixed=tuple((p,allowed) for p,allowed in self.fixed if p not in refs)
            if not all(ports.get(p) in allowed for p,allowed in fixed):continue
            if all(any(len(g)>=4 and g[0]=='denotes' and g[1]==ports.get(p) and
                           g[2]==surface and tuple(g[3:])==tuple(allowed)
                       for g in terms)
                   for p,(surface,allowed) in refs.items()):return True
        return False

def temporal_end(features):
    if not features:return 0,None
    initial,current,*_=features[-1]
    n=len(features)
    if initial==current:return n,None
    j=n-1
    while j and features[j-1][2]:j-=1
    if j and features[j-1][3] and not features[j-1][4]:j-=1
    else:j=n-1
    return j,'initial' if initial else 'current'

def project(target,value,positive,actual,settled):
    if target and value and actual and positive and settled:return target,value

def dominant(rows):
    """Retain all maximal sets of independently supported positions."""
    return tuple(i for i,r in enumerate(rows) if not any(r<other for other in rows))

def first_cut(subject,claims):
    return min((t for t,roles in claims if subject in roles),default=None)

def selection(observed,permitted):
    """A closed requirement is a disjunction. No type data leaves it open."""
    if not observed or not permitted:return None
    return bool(set(observed)&set(permitted))

def attachment(hosts,links):
    """Retain possible hosts until a unique, independently grounded link
    resolves the attachment. Never use iteration order as evidence."""
    hits=[(h,uid) for h,uid in links if h in hosts]
    values={h for h,_ in hits}
    if len(values)==1:return next(iter(values)),tuple(dict.fromkeys(u for _,u in hits))
    return None,()

def participant_consistency(actor,patient,reflexive):
    if not actor or not patient or reflexive is None:return None
    return (actor==patient)==reflexive

def argument_extent(head,occupied,unattached,adjacent):
    """A trailing unattached nominal adjacent to an existing argument
    must participate in the phrase. Do not fuse across another governor."""
    return head+1 if head+1 in unattached and head+1 not in occupied and adjacent else head

def open_port(predicate,lexical,offered):
    """An overt predicate cannot simultaneously occupy the open role."""
    return not (predicate in lexical and offered=='opcode')

def invert(outcomes,roles,relation,subject,value,subject_port,value_port,other,source):
    """Bind the inverse to an actual consequence of this occurrence.
    An equal state originating in another occurrence is insufficient."""
    if len({subject_port,value_port,other})!=3:return
    if not all(roles.get(p) for p in (subject_port,value_port,other)):return
    if not any((r,x,y,origin)==(relation,roles[subject_port],roles[value_port],source)
               for r,x,y,origin in outcomes):return
    return {subject:subject_port,value:value_port,'origin':other}
