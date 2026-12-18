from .codes import C, validate
# R4 atomic contract prototype. Handles and structural sorts are not a domain ontology.
# Finite reference implementation; not a production parser or inference engine.
from dataclasses import dataclass
from collections import defaultdict
from enum import IntEnum
from itertools import count
_SPACES=count()

class Kind(IntEnum):
    ENTITY=1; SYMBOL=2; VALUE=3; VAR=4; CONTEXT=5; OCCURRENCE=6; EXPR=7; CLAIM=8; CONSTRAINT=9; EVIDENCE=10

@dataclass(frozen=True, slots=True)
class Ref:
    kind: Kind
    id: int
    space: int
    def __post_init__(self):
        if type(self.kind)!=Kind or type(self.id)!=int or type(self.space)!=int:raise TypeError(C.E154)

@dataclass(frozen=True, slots=True)
class Expr:
    head: Ref
    args: tuple[Ref,...]

@dataclass(frozen=True, slots=True)
class Occurrence:
    # An anchor identifies the mention/evidence that introduced a candidate, not its description.
    anchor: Ref|None=None

@dataclass(frozen=True, slots=True)
class Claim:
    proposition: Ref
    context: Ref
    issuer: Ref
    evidence: Ref
    sign: bool
    valid: tuple[int,int]
    recorded: int
    guard: tuple[tuple[Ref,Ref],...]=()

@dataclass(frozen=True, slots=True)
class Use:
    claim: Ref
    # Explicit time coordinate: relative to conclusion, or absolute.
    offset: int=0
    at: int|None=None

@dataclass(frozen=True, slots=True)
class Constraint:
    kind: C
    ports: tuple
    evidence: tuple[Ref,...]=()
    guard: tuple[tuple[Ref,Ref],...]=()

class Arena:
    def __init__(self):
        self.rows=defaultdict(list); self.pool={}; self.space=next(_SPACES)
    def _new(self,k,v):
        r=Ref(k,len(self.rows[k]),self.space);self.rows[k].append(v);return r
    def get(self,r):
        if r.space!=self.space:raise ValueError(C.E001)
        return self.rows[r.kind][r.id]
    def intern(self,k,v):
        key=(k,v)
        hit=self.pool.get(key)
        if hit is not None:return hit
        validate(v)
        self.pool[key]=r=self._new(k,v)
        return r
    def new(self,k,label=None):
        validate(label)
        # Entity, occurrence, evidence, context, variable are identity-bearing, not interned by label.
        return self._new(k,label)
    def symbol(self,name):return self.intern(Kind.SYMBOL,name)
    def value(self,v):return self.intern(Kind.VALUE,(type(v),v))
    def var(self,binder,slot,sort):return self.intern(Kind.VAR,(binder,slot,sort))
    def expr(self,head,*args):
        if head.kind not in (Kind.SYMBOL,Kind.VAR,Kind.EXPR):raise TypeError(head)
        if not all(isinstance(x,Ref) and x.space==self.space for x in (head,*args)):raise TypeError(args)
        return self.intern(Kind.EXPR,Expr(head,tuple(args)))
    def occur(self,anchor=None):
        if anchor is not None and anchor.kind!=Kind.EVIDENCE:raise TypeError(anchor)
        return self.new(Kind.OCCURRENCE,Occurrence(anchor))
    def subst(self,r,bindings):
        from .bindings import subst
        return subst(self,r,bindings)

class Ledger:
    # Append-only claim/proof ledger, branch guards, two times, source-authorized withdrawal.
    # Support edges explicitly map time coordinates. Cross-context use is permitted only through
    # explicit supplied proof edges (an actual engine must check the rule licenses that bridge).
    # No cycles/recursive derivations in this small experiment.
    def __init__(self,a):self.a=a;self.index=defaultdict(list);self.proofs=defaultdict(list);self.derived=set();self.withdrawals=defaultdict(list)
    def claim(self,p,ctx,issuer,evidence,sign=True,valid=(0,100),recorded=0,guard=(),derived=False):
        if p.kind!=Kind.EXPR or ctx.kind!=Kind.CONTEXT or evidence.kind!=Kind.EVIDENCE:raise TypeError((p,ctx,evidence))
        if valid[0]>=valid[1]:raise ValueError(valid)
        r=self.a.new(Kind.CLAIM,Claim(p,ctx,issuer,evidence,sign,valid,recorded,tuple(guard)))
        self.index[p,ctx].append(r)
        if derived:self.derived.add(r)
        return r
    def proof(self,target,*uses,guard=(),evidence=()):
        r=self.a.new(Kind.CONSTRAINT,Constraint(C.SUPPORT,(target,tuple(uses)),tuple(evidence),tuple(guard)))
        self.proofs[target].append(r);return r
    def withdraw(self,c,issuer,recorded):
        if self.a.get(c).issuer!=issuer:return False
        self.withdrawals[c].append(recorded);return True
    @staticmethod
    def guard_ok(g,w):return all(w.get(x)==y for x,y in g)
    def holds(self,r,t,asof,w,cache=None,stack=None):
        cache={} if cache is None else cache;stack=set() if stack is None else stack
        key=(r,t)
        if key in cache:return cache[key]
        if key in stack:return False # no self-support; recursive fixpoint not implemented
        c=self.a.get(r)
        if c.recorded>asof or any(z<=asof for z in self.withdrawals[r]) or not c.valid[0]<=t<c.valid[1] or not self.guard_ok(c.guard,w):return False
        if r not in self.derived:return True
        stack.add(key);result=False
        for f in self.proofs[r]:
            p=self.a.get(f);_,uses=p.ports
            if self.guard_ok(p.guard,w) and all(self.holds(u.claim,u.at if u.at is not None else t+u.offset,asof,w,cache,stack) for u in uses):result=True;break
        stack.remove(key);cache[key]=result;return result
    def truth(self,p,ctx,t,asof,w):
        s={self.a.get(r).sign for r in self.index[p,ctx] if self.holds(r,t,asof,w)}
        return (True in s,False in s)
