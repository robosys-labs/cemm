"""Empirical forecasts of observed event ports. Never add a hypothesis to truth closure."""
from dataclasses import dataclass
from collections import Counter,defaultdict
import math,json
@dataclass(frozen=True,slots=True)
class Step:
    site:int
    occurrence:int
    operator:str
    role:str
    identity:str
    kind:str
    reach:str='clear'
    context:str='reading'
def channels(s):
    return ((s.role,), (s.operator,s.role))
def trajectory(steps):
    prev={}
    for s in sorted(steps,key=lambda z:(z.site,z.occurrence)):
        if s.reach!='clear' or not s.identity:continue
        key=s.context,s.identity
        prior=prev.get(key)
        if prior and prior.site<s.site and s.site-prior.site<=6:yield prior,s
        prev[key]=s
def observations(steps):
    # Each target is an observed feature. Its value is excluded from the condition.
    for s in steps:
        if s.reach=='clear' and s.identity:yield 'kind',s,s.kind
    for a,b in trajectory(steps):
        yield 'future',a,b.role
        yield 'previous',b,a.role
def samples(steps):
    # Limit repeated identical transitions within one origin to one vote.
    return sorted({(family,s.operator,s.role,y) for family,s,y in observations(steps)})
class Memory:
    def __init__(self):
        self.counts=defaultdict(Counter);self.live={};self.fixed=set()
    def _apply(self,data,weight):
        for family,op,role,target in data:
            for key in [(family,), (family,role),(family,op,role)]:
                row=self.counts[key];row[target]+=weight
                if row[target]==0:del row[target]
                if not row:del self.counts[key]
    def learn(self,owner,steps):
        if not isinstance(owner,str) or not owner or owner in self.live or owner in self.fixed:raise ValueError('unique source required')
        data=samples(steps)
        self._apply(data,1);self.live[owner]=data
    def withdraw(self,owner):
        if owner not in self.live:raise ValueError('unknown lesson or frozen source')
        self._apply(self.live.pop(owner),-1)
    def dump(self,freeze=False):
        # Omit low-support fine cells only in a frozen model. Rebuild from source journal for frozen retractions.
        return json.dumps(dict(rows=[[list(k),dict(v)] for k,v in sorted(self.counts.items()) if not freeze or len(k)<3 or v.total()>=4],
          sources=sorted(self.fixed | (set(self.live) if freeze else set())),live={} if freeze else self.live),separators=(',',':'),sort_keys=True)
    @classmethod
    def load(cls,data):
        raw=json.loads(data);m=cls();m.fixed=set(raw['sources']);m.live=raw['live']
        m.counts.update({tuple(k):Counter(v)for k,v in raw['rows']})
        return m
    def forecast(self,family,s,target):
        # Symmetric Dirichlet base with a reserved unknown bucket and hierarchical shrinkage.
        if s.reach!='clear':return 0.,0,0.
        global_row=self.counts.get((family,))
        if not global_row:return 0.,0,0.
        base=(global_row.get(target,0)+1)/(global_row.total()+len(global_row)+1)
        p=base;support=0
        for key in channels(s):
            row=self.counts.get((family,*key))
            if not row:continue
            support=row.total()
            p=(row.get(target,0)+12*p)/(support+12)
        return p,support,math.log(p/base)
    def branch(self,candidate,others):
        """Only independently addressed records can test temporal predictions."""
        if not candidate.identity or candidate.reach!='clear':return {}
        out={'kind':self.forecast('kind',candidate,candidate.kind)}
        linked=[x for x in others if x.context==candidate.context and x.identity==candidate.identity and
                x.reach=='clear' and 0<abs(x.site-candidate.site)<=6]
        for name,sgn in [('future',1),('previous',-1)]:
            options=[x for x in linked if (x.site-candidate.site)*sgn>0]
            if not options:continue
            z=min(options,key=lambda x:(sgn*x.site,sgn*x.occurrence))
            out[name]=self.forecast(name,candidate,z.role)
            out[name+'_site']=z.site
            out[name+'_role']=z.role
        return out
