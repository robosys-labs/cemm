"""Cut-local evidence checks. The ranker cannot manufacture or widen a support set."""
from .atoms import Kind
from .codes import C

def validate_support(view,sites,claims):
    if not sites or len(sites)!=len(set(sites)) or len(sites)!=len(claims):return False
    context=None
    for i,ref in zip(sites,claims):
        d=view.decisions.get(i)
        if not d or ref is None or ref!=d.observation or ref.space!=view.a.space:return False
        e=d.event
        if e['guard'] or not e['positive'] or e['mode']!='reading' or 'branch' in d.reasons:return False
        coordinates=(e['source'],e['meta']['doc'],e['meta']['scope'])
        if context is not None and context!=coordinates:return False
        context=coordinates
        claim=view.a.get(ref)
        if (claim.context!=view.ctx or view.a.get(claim.evidence)!=i or
                not view.ledger.holds(ref,view.at,view.asof,{},view._cache)):return False
    return True

def binding(view,claims,role,relation,anchors,question,slot,filler):
    """Compile a typed open term and fill only its exposed port, preserving evidence."""
    a=view.a
    hole=a.var(claims[0],slot,filler.kind)
    frame=a.expr(a.symbol(C.READING),*claims,a.symbol(role),a.symbol(relation),
                 a.value(anchors),a.value(question),a.value(slot),hole)
    term=a.subst(frame,{hole:filler})
    req,out=a.get(frame),a.get(term)
    if req.head!=out.head or req.args[:-1]!=out.args[:-1] or out.args[-1]!=filler:
        raise ValueError('invalid substitution')
    return frame,term

def unify(edges, goals):
    """Enumerate complete conjunctions in one projected cut, carrying all premise IDs.

    Each edge is (predicate, source port, target port, support). A variable is
    identified by its integer slot. Bound arguments are canonical key tuples.
    Ports with the same identity can have different surface coordinates.
    """
    by_op={}
    for op,x,y,sites in edges:
        if sites and x.key is not None and y.key is not None:
            by_op.setdefault(op,[]).append((x,y,sites))
    def search(i,bindings,used):
        if i==len(goals):
            yield bindings,tuple(dict.fromkeys(used))
            return
        op,a,b=goals[i]
        for x,y,parents in by_op.get(op,()):
            env=bindings.copy()
            for var,port in ((a,x),(b,y)):
                if type(var) is int:
                    expected=env.setdefault(var,port).key
                else:expected=var
                if expected!=port.key:break
            else:
                yield from search(i+1,env,used+tuple(parents))
    if goals:yield from search(0,{},())
