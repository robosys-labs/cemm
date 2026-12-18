from collections import defaultdict,Counter
from dataclasses import dataclass
from math import exp,log,fsum,sqrt
from .codes import C,validate

@dataclass(frozen=True,slots=True)
class Link:
    vector:tuple
    sources:tuple
    anchors:tuple
    overlap:tuple
    absent:tuple

def _span(seq,part):
    return bool(part) and any(seq[i:i+len(part)]==part for i in range(len(seq)-len(part)+1))

def associate(self,units,query,options,background=()):
    # All names and unit ids are opaque. An overlap is an index into evidence,
    # never an assertion of identity, entailment or polarity.
    if type(units)!=dict or not options or any(type(w)!=tuple or any(type(t)!=int for t in w)
                          for w in (query,*options,*units.values())):raise TypeError(C.E158)
    if any(type(i)!=int for i in units):raise TypeError(C.E158)
    n,df=background or (1,{})
    if type(n)!=int or n<1 or type(df)!=dict or any(type(i)!=int or type(x)!=int or x<0 or x>n for i,x in df.items()):
        raise TypeError(C.E158)
    pos=defaultdict(list)
    parts={i:set(w) for i,w in units.items()}
    tape=tuple(t for span in units.values() for t in span)
    for i,t in enumerate(tape):pos[t].append(i)
    counts=Counter(tape)
    weights={t:log((n+2)/(df.get(t,0)+1)) for t in set(query).union(*options)}
    def mass(ts):return fsum(weights[t] for t in ts)
    shared=set.intersection(*map(set,options))
    q=(set(query)-shared)&pos.keys()
    total=mass(q) or 1
    def choice(o):
        candidate=set(o)-shared-set(query)
        seen=candidate&pos.keys()
        amount=mass(candidate) or 1
        common=mass(seen)
        best=0
        hits=[]
        for i,s in parts.items():
            if not (s&seen and s&q):continue
            joint=mass(s&seen)/amount*mass(s&q)/total
            if joint>best:best,hits=joint,[i]
            elif joint==best:hits.append(i)
        near=fsum(weights[a]*weights[b]/(1+min(abs(x-y) for x in pos[a] for y in pos[b]))
                  for a in seen for b in q)/(amount*total)
        cues=q|seen
        width=len(query)+len(o)
        running=peak=0
        values=[log(1+1/counts[t]) if t in cues else 0 for t in tape]
        for i,v in enumerate(values):
            running+=v
            if i>=width:running-=values[i-width]
            peak=max(peak,running)
        if not seen:peak=0
        exact=bool(seen) and any(_span(w,o) for w in units.values())
        vector=(len(seen),common,common/amount,int(exact),best,near,round(peak,10))
        return Link(vector,tuple(hits),tuple(sorted(q)),tuple(sorted(seen)),tuple(sorted(candidate-seen)))
    return tuple(map(choice,options))

def distribution(self,rows,weights):
    validate(tuple(weights))
    scores=[fsum(x*y for x,y in zip(r.vector,weights,strict=True)) for r in rows]
    top=max(scores)
    values=tuple(exp(x-top) for x in scores)
    denominator=fsum(values)
    return tuple(x/denominator for x in values)

def learn_order(self,examples,steps=150):
    # Fit a regularized conditional choice model on within-question feature differences.
    # The development controls contain no item identifiers, option indices or words.
    if type(steps)!=int or not 0<steps<=4096:raise ValueError(C.E162)
    if not examples or any(type(y)!=int or not 0<=y<len(rows) for rows,y in examples):
        raise TypeError(C.E158)
    m=len(examples)
    d=len(examples[0][0][0].vector)
    squares=[0.]*d
    for rows,_ in examples:
        for j,xs in enumerate(zip(*(row.vector for row in rows))):
            avg=fsum(xs)/len(xs)
            squares[j]+=fsum((x-avg)**2 for x in xs)/len(xs)
    scale=[sqrt(v/m) or 1 for v in squares]
    w=[0.]*d
    for _ in range(steps):
        g=[-v for v in w]
        weights=[x/s for x,s in zip(w,scale)]
        for rows,y in examples:
            probs=self.distribution(rows,weights)
            for j,x in enumerate(rows[y].vector):
                g[j]+=(x-fsum(r.vector[j]*p for r,p in zip(rows,probs)))/scale[j]
        w=[x+dx/(m*d) for x,dx in zip(w,g)]
    return tuple(x/s for x,s in zip(w,scale))
