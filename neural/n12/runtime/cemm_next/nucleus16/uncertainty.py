from dataclasses import dataclass
from math import lgamma,exp,log
from .codes import C
from .logic import T,F,Kind,Ref,free

# Source ids count independent observations, never alternative interpretations.
@dataclass(frozen=True,slots=True)
class Rate:
    successes:int
    failures:int
    support:tuple
    revised:float|None=None
    @property
    def estimate(self):
        if self.revised is not None:return self.revised
        return (1+self.successes)/(2+len(self.support)) if self.support else None
    @property
    def gain(self):
        p=self.estimate if self.support else .5
        return p*(1-p)/(len(self.support)+3)**2

def _frame(q):
    if type(q)!=dict or any(type(i)!=int for i in (*q,*q.values())):raise TypeError(C.E158)
    return tuple(sorted(q.items()))

def _index(data):
    seen={}
    groups={}
    for i,x,y in data:
        k=_frame(x)
        if type(i)!=int or type(y)!=int or y not in (0,1):raise TypeError(C.E158)
        if seen.setdefault(i,(k,y))!=(k,y):raise ValueError(C.CONFLICT)
        groups.setdefault(k,{})[i]=y
    return groups

def _sample(rows,ordered):
    n=len(rows)
    yes=sum(rows.values())
    estimate=None
    if type(ordered)!=bool:raise TypeError(C.E154)
    if ordered and n>1:
        # Integrate the Bernoulli rate on each side of each possible split.
        # Equal mass for no change and one change, uniform over split points.
        def evidence(n,s):return lgamma(s+1)+lgamma(n-s+1)-lgamma(n+2)
        scores=[(log(n-1)+evidence(n,yes),(yes+1)/(n+2))]
        total=0
        for i,y in enumerate(rows.values(),1):
            if i==n:break
            total+=y
            scores.append((evidence(i,total)+evidence(n-i,yes-total),(1+yes-total)/(2+n-i)))
        high=max(w for w,p in scores)
        estimate=sum(exp(w-high)*p for w,p in scores)/sum(exp(w-high) for w,p in scores)
    return Rate(yes,n-yes,tuple(rows),estimate)

def rate(self,data,query,*,ordered=False):
    return _sample(_index(data).get(_frame(query),{}),ordered)

def probe(self,data,offers):
    groups=_index(data)
    scores=[_sample(groups.get(_frame(q),{}),False).gain for q in offers]
    return max(range(len(scores)),key=scores.__getitem__) if scores else None

@dataclass(frozen=True,slots=True)
class Branches:
    outcomes:tuple
    support:frozenset
    def predict(self,sample):
        a,b=self.outcomes
        if a==b:return a
        p=sample.estimate
        return None if p is None else a+(b-a)*p
    def audit(self,readings):
        # A single violated deterministic implication is sufficient to challenge it.
        observed={}
        for i,x,y in readings:
            if any(type(z)!=int for z in (i,x,y)) or x not in (0,1) or y not in (0,1):
                raise TypeError(C.E158)
            if observed.setdefault(i,(x,y))!=(x,y):raise ValueError(C.CONFLICT)
        return tuple(sorted(i for i,(x,y) in observed.items() if self.outcomes[x]!=y))

def _scope(k,choice,target,t,ctx):
    if ctx is None:ctx=k.world
    if (type(t)!=int or type(choice)!=Ref or set(k.domains.get(choice,()))!={k.v(False),k.v(True)} or
        type(ctx)!=Ref or ctx.space!=k.a.space or ctx.kind!=Kind.CONTEXT or type(target)!=Ref or
        target.space!=k.a.space or target.kind!=Kind.EXPR or free(k.a,target)):raise TypeError(C.E158)
    return choice,target,t,ctx

def simulate(self,choice,target,*,t,asof=None,ctx=None,limit=4096):
    _scope(self,choice,target,t,ctx)
    results={}
    proof=set()
    for z in self.projections(t,asof,ctx=ctx,limit=limit):
        if choice not in z.guard or z.issues:return None
        v,why=z.truth(target)
        if v not in (T,F):return None
        i=int(self.a.get(z.guard[choice])[1])
        if results.setdefault(i,int(v==T))!=int(v==T):return None
        proof.update(why)
    if len(results)!=2:return None
    return Branches((results[0],results[1]),frozenset(proof))

def investigate(self,choice,target,offers,sense,*,t,budget,asof=None,ctx=None,limit=4096,verify=None,ordered=False):
    # Pick a measurement, predict first, then request an independent receipt.
    # A counterexample stops this run. No imagined result is stored as evidence.
    if type(budget)!=int or not 1<=budget<=limit:raise ValueError(C.E162)
    offers=tuple(dict(q) for q in offers)
    model=self.simulate(choice,target,t=t,asof=asof,ctx=ctx,limit=limit)
    if not model or not offers:return C.OPEN,()
    data=[]
    seen=set()
    trace=[]
    uncertain=False
    for _ in range(budget):
        j=self.probe(data,offers)
        p=model.predict(self.rate(data,offers[j],ordered=ordered))
        i,x,y=sense(j)
        bad=model.audit(((i,x,y),))
        if i in seen:raise ValueError(C.CONFLICT)
        seen.add(i)
        trace.append((j,p,i,x,y))
        if bad:
            if verify is not None:
                other=tuple(verify(j,i))
                model.audit((other,))
                if other[0]!=i:raise ValueError(C.E158)
                if other!=(i,x,y):
                    uncertain=True
                    continue
            return C.CONFLICT,tuple(trace)
        data.append((i,offers[j],x))
    return (C.AMBIGUOUS if uncertain else C.OBSERVED),tuple(trace)

# A separate ledger context holds real sensor receipts. A probability or a
# projected branch can never serve as the observation that tests the branch.
def reading(self,choice,target,i,frame,x,y,*,t,ctx=None,recorded=None,issuer=None):
    scope=_scope(self,choice,target,t,ctx)
    if any(type(z)!=int for z in (i,x,y)) or x not in (0,1) or y not in (0,1):raise TypeError(C.E158)
    if recorded is None:recorded=t
    event=self.x(C.READING,self.v(scope),self.v((i,_frame(frame),x,y)))
    return self.claim(event,ctx=self.a.intern(Kind.CONTEXT,C.READING),recorded=recorded,issuer=issuer)

def forecast(self,choice,target,query,*,t,asof=None,ctx=None,limit=4096,ordered=False):
    model=self.simulate(choice,target,t=t,asof=asof,ctx=ctx,limit=limit)
    if model is None:return C.OPEN,None,frozenset()
    scope=self.v(_scope(self,choice,target,t,ctx))
    proof=set(model.support)
    wanted=_frame(query)
    values={}
    at=self.clock if asof is None else asof
    bad=False
    readings=self.active(0,at,{},self.a.intern(Kind.CONTEXT,C.READING))
    for c,d in sorted(readings,key=lambda item:item[1].recorded):
        if self.head(d.proposition)!=C.READING:continue
        key,pair=self.args(d.proposition)
        if key!=scope:continue
        i,f,x,y=self.a.get(pair)[1]
        if f!=wanted:continue
        proof.add(c)
        if not d.sign or values.setdefault((d.issuer,i),x)!=x or model.outcomes[x]!=y:bad=True
    if bad:return C.CONFLICT,None,frozenset(proof)
    if not values:return C.OPEN,None,frozenset(proof)
    sample=_sample(values,ordered)
    return C.OBSERVED,model.predict(sample),frozenset(proof)
