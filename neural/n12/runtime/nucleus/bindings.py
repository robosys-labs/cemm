from .codes import C
# Scoped substitution and shape identity. Low-level explicit alpha-renaming is distinct
# from substituting free variables. Semantic equality is not inferred from shape equality.
from .atoms import Kind

def free(a,r):
 if r.kind==Kind.VAR:return {r}
 if r.kind!=Kind.EXPR:return set()
 e=a.get(r);head=a.get(e.head) if e.head.kind==Kind.SYMBOL else None
 if head==C.LAMBDA:return free(a,e.args[1])-{e.args[0]}
 if head in (C.FORALL,C.EXISTS):return free(a,e.args[1])|(free(a,e.args[2])-{e.args[0]})
 return set().union(*(free(a,x) for x in (e.head,*e.args)))

def subst(a,r,env):
 if r.kind==Kind.VAR:
  v=env.get(r,r);expected=a.get(r)[2]
  if v.space!=a.space:raise ValueError(C.E001)
  if v.kind!=Kind.VAR and v.kind!=expected:raise TypeError((r,v))
  if v.kind==Kind.VAR and a.get(v)[2]!=expected:raise TypeError((r,v))
  return v
 if r.kind!=Kind.EXPR:return r
 e=a.get(r);h=a.get(e.head) if e.head.kind==Kind.SYMBOL else None
 if h in (C.LAMBDA,C.FORALL,C.EXISTS):
  v,*tail=e.args;body=tail[-1];local={x:y for x,y in env.items() if x!=v};relevant=free(a,body)&local.keys()
  # Domain of a quantifier is evaluated outside its binder in this contract.
  pre=[subst(a,x,env) for x in tail[:-1]]
  if any(v in free(a,local[x]) for x in relevant):
   sort=a.get(v)[2];nv=a.var(a.new(Kind.CONTEXT,C.ALPHA_RENAMING),0,sort);body=subst(a,body,{v:nv});v=nv
  return a.expr(e.head,v,*pre,subst(a,body,local))
 return a.expr(subst(a,e.head,env),*(subst(a,x,env) for x in e.args))

def alpha_key(a,r,stack=()):
 if r.kind==Kind.VAR:
  if r in stack:return (C.BOUND,len(stack)-1-stack.index(r),int(a.get(r)[2]))
  return (C.FREE,r)
 if r.kind!=Kind.EXPR:return r
 e=a.get(r);h=a.get(e.head) if e.head.kind==Kind.SYMBOL else None
 if h in (C.LAMBDA,C.FORALL,C.EXISTS):
  v,*tail=e.args;return (e.head,int(a.get(v)[2]),*(alpha_key(a,x,stack) for x in tail[:-1]),alpha_key(a,tail[-1],(*stack,v)))
 return (alpha_key(a,e.head,stack),*(alpha_key(a,x,stack) for x in e.args))
