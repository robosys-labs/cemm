"""Typed shape algebra shared by the nucleus, induction and queries."""
from dataclasses import dataclass
from .atoms import Arena, Ledger, Kind, Ref, Use
from .bindings import free, subst, alpha_key

INF=10**9
T=(True,False); F=(False,True); U=(False,False); B=(True,True)


def walk(x, env):
    while x.kind==Kind.VAR and x in env: x=env[x]
    return x


def sort(a,x): return a.get(x)[2] if x.kind==Kind.VAR else x.kind


def occurs(a,v,x,env):
    x=walk(x,env)
    if x==v:return True
    if x.kind!=Kind.EXPR:return False
    e=a.get(x)
    return any(occurs(a,v,z,env) for z in (e.head,*e.args))


def unify(a,left,right,env=None):
    """Two-way typed finite-tree unification. Binder terms are rigid modulo alpha
    equivalence; general higher-order unification is intentionally not attempted."""
    e=dict(env or {});todo=[(left,right)]
    if left.space!=a.space or right.space!=a.space:raise ValueError('foreign reference')
    while todo:
        l,r=map(lambda q:walk(q,e),todo.pop())
        if l==r:continue
        if l.kind==Kind.VAR or r.kind==Kind.VAR:
            if r.kind==Kind.VAR and l.kind!=Kind.VAR:l,r=r,l
            if sort(a,l)!=sort(a,r) or occurs(a,l,r,e):return None
            e[l]=r;continue
        if l.kind!=Kind.EXPR or r.kind!=Kind.EXPR:return None
        p,q=a.get(l),a.get(r)
        if any(z.kind==Kind.SYMBOL and a.get(z) in ('lambda','exists','forall') for z in (p.head,q.head)):
            if alpha_key(a,l)!=alpha_key(a,r):return None
            continue
        if len(p.args)!=len(q.args):return None
        todo.extend(zip((p.head,*p.args),(q.head,*q.args)))
    return e


def resolve(a,r,e):
    """Fully dereference an acyclic substitution; capture-avoiding at binders."""
    if not e:return r
    # The range can itself contain references to other variables.
    def deep(x):
        x=walk(x,e)
        if x.kind!=Kind.EXPR:return x
        return subst(a,x,{v:deep(e[v]) for v in free(a,x) if v in e})
    return deep(r)


def freshen(a,r):
    b=a.new(Kind.CONTEXT,'rule invocation')
    vs=sorted(free(a,r),key=lambda x:x.id)
    return subst(a,r,{v:a.var(b,i,sort(a,v)) for i,v in enumerate(vs)})


def generalize(a,examples,share=True):
    """Least-general first-order structural generalization over aligned ground
    shapes. Memoization preserves variable equality across all subexpressions.
    Does not establish that examples describe one meaning or infer causal effects."""
    b=a.new(Kind.CONTEXT,'abstraction');memo={};n=0
    def rec(xs):
        nonlocal n
        if len(set(xs))==1:return xs[0]
        if all(x.kind==Kind.EXPR for x in xs):
            es=[a.get(x) for x in xs]
            if len({(x.head,len(x.args)) for x in es})==1:
                return a.expr(es[0].head,*(rec(tuple(z)) for z in zip(*(x.args for x in es))))
        if len({sort(a,x) for x in xs})!=1:raise TypeError('incompatible sorts')
        if share and xs in memo:return memo[xs]
        v=a.var(b,n,sort(a,xs[0]));n+=1;memo[xs]=v;return v
    return rec(tuple(examples))


@dataclass(frozen=True,slots=True)
class Row:
    term: Ref
    sign: bool=True
    support: frozenset=frozenset()
    channel: str='observed'
    witnesses: tuple=()
