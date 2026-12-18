from itertools import product
from functools import lru_cache
from dataclasses import dataclass
from .codes import C,Atom,sign_of,time_of

# A pure function is a separately observed channel. Width zero means one bit
# per argument. A positive width exposes a stream and a final one-bit state.
def _check(key,x,y,w):
    if type(key)!=Atom or type(w)!=int or not 0<=w<=1024 or type(x)!=tuple or not 1<=len(x)<=3-bool(w):
        raise TypeError(C.E158)
    if any(type(v)!=int or not 0<=v<1<<(w or 1) for v in x) or type(y)!=int or not 0<=y<2<<w:
        raise ValueError(C.E155)

def measure(self,key,inputs,result,*,width=0,**kw):
    _check(key,inputs,result,width)
    if sign_of(**kw) is not True or time_of(**kw)!=0:raise ValueError(C.E025)
    return self.claim(self.x(C.MEASURE,self.s(key),self.v((inputs,result,width))),ctx=self.knowledge,**kw)

def equation(self,key,inputs,result,via=None,*,width=0):
    _check(key,inputs,result,width)
    if via is not None:_basis(key,via)
    return self.x(C.CALL,self.s(key),self.v((inputs,result,width,via)))

def _basis(key,via):
    if type(key)!=Atom or type(via)!=tuple or not 1<=len(via)<=8 or any(type(x)!=Atom for x in via):
        raise TypeError(C.E158)
    if key in via or len(set(via))!=len(via):raise ValueError(C.E157)

def _bit(x):
    index=0
    for v in x:index=index*2+v
    return index

@lru_cache(maxsize=8)
def _closure(n,tables,budget):
    # Every column denotes behavior on the ENTIRE finite domain. Never merge
    # circuits just because examples so far happen to agree.
    m=1<<n
    mask=(1<<m)-1
    columns=tuple(sum((i>>j&1)<<i for i in range(m)) for j in reversed(range(n)))
    pool={v:None for v in columns}
    old=set()
    while len(pool)<1<<m:
        new={}
        for j,t in enumerate(tables):
            for a,b in product(pool,repeat=2):
                if a in old and b in old:continue
                budget-=1
                if budget<0:raise OverflowError(C.E162)
                v=0
                for bit,term in enumerate((~a&~b,~a&b,a&~b,a&b)):
                    if t>>bit&1:v|=term
                v&=mask
                if v not in pool:new.setdefault(v,(j,a,b))
        if not new:break
        old=set(pool)
        pool.update(new)
    return columns,pool

def _machines(pool,examples,budget):
    # Branch only on a transition first visited by a training trace. Never
    # presume what an unvisited state emits. Filter by realizable components.
    fixed=set()
    for reverse,start in product(range(2),repeat=2):
        fits={(0,0,0)}
        for xs,y,w in examples:
            live={(a,b,c,start) for a,b,c in fits}
            for i in (reversed(range(w)) if reverse else range(w)):
                nxt=set()
                offset=2*_bit(tuple(x>>i&1 for x in xs))
                for seen,out,step,s in live:
                    budget-=1
                    if budget<0:raise OverflowError(C.E162)
                    pos=1<<(offset+s)
                    if seen&pos:
                        if bool(out&pos)==bool(y>>i&1):nxt.add((seen,out,step,int(bool(step&pos))))
                    else:
                        for t in (0,1):nxt.add((seen|pos,out|pos*(y>>i&1),step|pos*t,t))
                live=nxt
            fits={(a,b,c) for a,b,c,s in live if s==y>>w}
            if not fits:break
        for mask,out,step in sorted(fits):
            # If every input keeps the initial state, the other state is
            # unreachable. Its transitions and scan direction cannot distinguish
            # two programs at any width.
            full=sum(1<<i for i in range(start,2<<len(examples[0][0]),2))
            if mask==full and step==start*mask:
                if (start,out) in fixed:continue
                fixed.add((start,out))
                a=next((v for v in pool if v&mask==out),None)
                b=next((v for v in pool if v&mask==step),None)
                if a is not None and b is not None:yield (a,b,start,0)
                continue
            for a in pool:
                if a&mask!=out:continue
                for b in pool:
                    budget-=1
                    if budget<0:raise OverflowError(C.E162)
                    if b&mask==step:yield (a,b,start,reverse)

@dataclass(frozen=True,slots=True)
class Program:
    arity:int
    symbols:tuple
    tables:tuple
    steps:tuple
    result:tuple
    support:frozenset

def compose(self,key,via=None,*,asof=None,guard=None,limit=300000):
    if type(key)!=Atom:raise TypeError(C.E158)
    if via is not None:_basis(key,via)
    if type(limit)!=int or limit<1:raise ValueError(C.E162)
    at=self.clock if asof is None else asof
    if self.domains:
        needed=next(self.worlds(0,at,self.knowledge))
        if not needed.keys()<=(guard or {}).keys() or any(v not in self.domains.get(x,()) for x,v in (guard or {}).items()):
            raise ValueError(C.E097)
    rows={}
    sources={}
    disputed=set()
    for c,d in self.active(0,at,guard or {},self.knowledge):
        if self.head(d.proposition)!=C.MEASURE:continue
        h,v=self.args(d.proposition)
        k=self.a.get(h)
        if via is not None and k!=key and k not in via:continue
        x,y,w=self.a.get(v)[1]
        _check(k,x,y,w)
        if rows.setdefault(k,{}).setdefault((x,w),y)!=y or not d.sign:disputed.add(k)
        sources.setdefault(k,set()).add(c)
    if key in disputed or disputed.intersection(via or ()):return C.CONFLICT,None
    helpers={k:sum(y<<_bit(x) for (x,w),y in table.items()) for k,table in rows.items()
             if k!=key and k not in disputed and len(table)==4 and all(not w and len(x)==2 for x,w in table)}
    if via is None:via=tuple(sorted(helpers,key=lambda k:k.id))
    if len(via)>8:raise OverflowError(C.E162)
    if not via or key not in rows or any(k not in helpers for k in via):return C.OPEN,None
    tables=tuple(helpers[k] for k in via)
    proofs=sources[key].union(*(sources[k] for k in via))
    samples=tuple((x,y,w) for (x,w),y in rows[key].items())
    sorts={(len(x),bool(w)) for x,y,w in samples}
    if len(sorts)!=1:return C.CONFLICT,None
    n,stream=sorts.pop()
    inputs,pool=_closure(n+stream,tables,limit)
    if stream:candidates=_machines(pool,samples,limit)
    else:candidates=((col,) for col in pool if all((col>>_bit(x)&1)==y for x,y,w in samples))
    result=next(candidates,None)
    if result is None:return C.OPEN,None
    if next(candidates,None) is not None:return C.AMBIGUOUS,None
    indices={v:i for i,v in enumerate(inputs)}
    ops=[]
    def index(v):
        if v not in indices:
            j,a,b=pool[v]
            op=(j,index(a),index(b))
            indices[v]=len(indices)
            ops.append(op)
        return indices[v]
    terminals=tuple(map(index,result[:1+stream]))+result[1+stream:]
    return C.SUPPORTED,Program(n,via,tuple(tables),tuple(ops),terminals,frozenset(proofs))

def execute(program,x,width=0):
    _check(program.symbols[0],x,0,width)
    def cell(xs):
        values=list(xs)
        for j,a,b in program.steps:
            values.append(program.tables[j]>>(2*values[a]+values[b])&1)
        return values
    if len(x)!=program.arity or bool(width)!=(len(program.result)>1):raise ValueError(C.E155)
    if not width:return cell(x)[program.result[0]]
    out,step,state,reverse=program.result
    y=0
    for i in (reversed(range(width)) if reverse else range(width)):
        values=cell((*[v>>i&1 for v in x],state))
        y|=values[out]<<i
        state=values[step]
    return y|state<<width

def compute(self,key,inputs,via=None,*,width=0,asof=None,guard=None,limit=300000):
    _check(key,inputs,0,width)
    status,p=self.compose(key,via,asof=asof,guard=guard,limit=limit)
    if status==C.CONFLICT:
        facts=self.active(0,self.clock if asof is None else asof,guard or {},self.knowledge)
        evidence=frozenset(c for c,d in facts if self.head(d.proposition)==C.MEASURE and
                           self.a.get(self.args(d.proposition)[0]) in (key,*(via or ())))
        return status,None,evidence
    if p is None:return status,None,frozenset()
    return status,execute(p,inputs,width),p.support
