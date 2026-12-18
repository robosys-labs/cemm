"""Selected 1.47 primitives. See README for provenance."""
from dataclasses import dataclass
from enum import IntEnum
from collections import defaultdict
from fractions import Fraction
def _valid(row):
    if type(row)!=tuple or not row or len(row)>96 or any(type(x)!=int or x<0 for x in row):
        raise ValueError(155)

def _number(x):
    if type(x)!=int or x<0:raise TypeError(158)

def _span(s):
    if type(s)!=tuple or len(s)!=2:raise ValueError(158)
    for x in s:_number(x)
    if not s[0]<s[1]<=96:raise ValueError(158)

@dataclass(frozen=True,slots=True)
class Field:
    role:int
    value:tuple
    span:tuple
    sites:tuple=()
    def __post_init__(self):
        _number(self.role)
        _valid(self.value)
        _span(self.span)
        if type(self.sites)!=tuple:raise TypeError(158)
        for t in self.sites:_number(t)
        if self.sites and (tuple(sorted(set(self.sites)))!=self.sites or
               self.span!=(self.sites[0],self.sites[-1]+1)):raise ValueError(158)

@dataclass(frozen=True,slots=True)
class Frame:
    scope:int
    source:int
    extent:tuple
    relation:int
    positive:bool
    fields:tuple
    teaching:tuple
    observed:tuple=()
    dependencies:tuple=()
    history:tuple=()
    anchor:tuple=()
    def __post_init__(self):
        for t in (self.scope,self.source,self.relation):_number(t)
        _span(self.extent)
        if self.anchor!=():
            _span(self.anchor)
            if self.anchor[0]<self.extent[0] or self.anchor[1]>self.extent[1]:raise ValueError(158)
        if any(type(v)!=tuple for v in (self.observed,self.dependencies,self.history)):raise TypeError(158)
        if self.observed:
            _valid(self.observed)
            if len(self.observed)!=self.extent[1]-self.extent[0]:raise ValueError(158)
        for t in self.dependencies:_number(t)
        for row in self.history:_valid(row)
        if type(self.positive)!=bool or type(self.fields)!=tuple or type(self.teaching)!=tuple:
            raise TypeError(158)
        if not 1<=len(self.fields)<=12 or not self.source:raise ValueError(158)
        for t in self.teaching:_number(t)
        roles=set()
        for f in self.fields:
            if type(f)!=Field or f.role in roles:raise ValueError(158)
            if f.span[0]<self.extent[0] or f.span[1]>self.extent[1]:raise ValueError(158)
            roles.add(f.role)
    def occurrence(self):
        return self.scope,self.source,self.anchor or self.extent

class Mentions:
    def __init__(self, scope):
        self.scope = scope
        self.by_value = defaultdict(set)
        self.anchors = defaultdict(list)
        self.parts = defaultdict(list)
        self.narrowed = []

    def anchor(self, value, site):
        _,scope,at,span=site
        if scope!=self.scope or span[1]-span[0]!=len(value):raise ValueError(158)
        self.anchors[at].append((value,span))
        if len(value)>1:
            for part in {value[:1],value[-1:]}:
                self.parts[part].append((value,site))

    def resolve(self,scope,part):
        if self.scope!=scope:return ()
        groups=defaultdict(list)
        for form,site in self.parts.get(part,()):groups[form].append(site)
        return tuple((k,tuple(v)) for k,v in sorted(groups.items()))

    def add(self, value, at, span=()):
        # A rival segmentation inside the very same witnessed interval
        # cannot introduce a second participant. Preserve the inverse site.
        if span:
            for form,(i,j) in self.anchors.get(at,()):
                a,b=span
                if i<=a<b<=j and b-a<j-i and form[a-i:b-i]==value:
                    self.narrowed.append((at,span,value,(i,j),form))
                    return False
        self.by_value[value].add(at)
        return True

@dataclass(frozen=True,slots=True)
class Witness:
    origin:int
    scope:int
    line:int
    span:tuple
    form:tuple
    slot:int
    context:int
    named:bool=False
    cue:int=0

    def __post_init__(self):
        for v in (self.origin,self.scope,self.line,self.slot,self.context,self.cue):_number(v)
        _span(self.span)
        _valid(self.form)
        if self.slot>1 or type(self.named)!=bool or self.named and self.slot:raise ValueError

    @property
    def site(self):
        return self.origin,self.scope,self.line,self.span

class Level(IntEnum):
    UNKNOWN=0
    PROJECTABLE=1
    LEARNED=2

@dataclass(frozen=True,slots=True)
class Estimate:
    support:tuple
    opposition:tuple

    def level(self,learned=False):
        if learned:return Level.LEARNED
        return Level.PROJECTABLE if self.support or self.opposition else Level.UNKNOWN

    @property
    def likelihood(self):
        return Fraction(1+len(self.support),2+len(self.support)+len(self.opposition))

class RoleMemory:
    def __init__(self,rows=(),prior=None,scope=None):
        self.index=defaultdict(list)
        
        self.mentions=Mentions(scope)
        self.scope=scope
        self.prior=prior
        for row in rows:
            if type(row)!=Witness:raise TypeError
            if not row.origin and row.scope!=scope:raise ValueError
            self.index[row.form].append(row)
            # Transfer lexical experience only. The scope owns the referents.
            if row.origin or not row.named:continue
            self.mentions.anchor(row.form,row.site)

    def resolve(self,scope,part):
        return self.mentions.resolve(scope,part)

    def uses(self,form):
        yield from self.index.get(form,())
        if self.prior:
            for t in self.prior.uses(form):
                if t.origin!=2 or t.scope!=self.scope:yield t

    def estimate(self,form,slot,omit=None):
        # Count one distinct context once. A form filling both slots in the
        # same context contributes no preference for either one.
        plus,minus={},{}
        for t in self.uses(form):
            if t.context==omit:continue
            (plus if slot==t.slot else minus).setdefault(t.context,t.site)
        return Estimate(tuple(v for k,v in plus.items() if k not in minus),
                        tuple(v for k,v in minus.items() if k not in plus))

