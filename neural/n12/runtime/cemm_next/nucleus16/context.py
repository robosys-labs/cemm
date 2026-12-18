from itertools import combinations,product
from collections import Counter
from math import prod
from .codes import C

def discriminate(self,data,*,limit=256):
    data=tuple(data)
    pairs=[]
    axes=set()
    for source,fields,result in data:
        if any(type(x)!=int for x in (source,result,*fields,*fields.values())):
            raise TypeError(C.E158)
        axes.update(fields)
    for (i,a,x),(j,b,y) in combinations(data,2):
        if x!=y:
            changed={p for p in a.keys()&b.keys() if a[p]!=b[p]}
            if not changed:return (), (i,j)
            pairs.append(changed)
    if not pairs:return ((),),()
    axes=set.union(*pairs)
    fits=[]
    for size in range(1,len(axes)+1):
        for chosen in combinations(sorted(axes),size):
            limit-=1
            if limit<0:raise OverflowError(C.E162)
            if any(set(f)<=set(chosen) for f in fits):continue
            if all(set(chosen)&diff for diff in pairs):fits.append(chosen)
    return tuple(fits),()

def distinguish(self,data,query,*,limit=256):
    data=tuple(data)
    if any(type(x)!=int for x in (*query,*query.values())):raise TypeError(C.E158)
    models,collision=self.discriminate(data,limit=limit)
    required=set()
    labels=set()
    covered=True
    support=set()
    for axes in models:
        required.update(set(axes)-query.keys())
        votes=[(i,y) for i,row,y in data if all(a in row and a in query and row[a]==query[a] for a in axes)]
        if not votes:covered=False
        labels.update(y for _,y in votes)
        support.update(i for i,_ in votes)
    answer=next(iter(labels)) if covered and len(labels)==1 else None
    return answer,models,collision,tuple(sorted(required)),tuple(sorted(support))

def separate(self,data,query,*,limit=256):
    data=tuple(data)
    if any(type(x)!=int for x in (*query,*query.values())):raise TypeError(C.E158)
    models,_=self.discriminate(data,limit=limit)
    if len(models)<2:return {}
    axes=sorted(set().union(*models))
    domains=[sorted({r[a] for _,r,_ in data if a in r}) for a in axes]
    if prod(map(len,domains))>limit:return {}
    tables=[{tuple(row[a] for a in m):y for _,row,y in data if set(m)<=row.keys()} for m in models]
    best=None
    selected={}
    for values in product(*domains):
        test=dict(zip(axes,values))
        votes=Counter(table.get(tuple(test[a] for a in m)) for table,m in zip(tables,models))
        if None in votes or len(votes)<2:continue
        cost=max(votes.values()),sum(a in query and query[a]!=v for a,v in test.items())
        if best is None or cost<best:best,selected=cost,test
    return selected
