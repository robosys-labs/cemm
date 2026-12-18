from .codes import C
# Public CEMM question contract. No text, domain vocabulary or acquisition policy.
from collections import defaultdict
from dataclasses import dataclass

from .kernel import Nucleus
from .logic import T,F,U,B,free,resolve,Kind
from .dependencies import signature


@dataclass(frozen=True)
class Answer:
    status:C
    bindings:dict           # tuple of refs -> one claim set per alternative examined
    alternatives:dict       # tuple -> (branch index, support) pairs, conditional only
    evidence:dict           # index -> signed truth and witnesses for closed questions
    conflicts:tuple         # branch, conflicting proposition, witnesses
    issues:tuple
    branches:int


def scope(k,data,knowledge,patterns):
    # Limit compilation to connected form families. Restrict effect choices
    # only when a single learned action cannot read sibling outputs.
    learned={C.EXAMPLE,C.CONTRAST,C.SAMPLE_STATE,C.OBSERVATION_OFFER,C.SCHEMA}
    if any(k.head(r.term) not in learned|{C.CORRESPONDS,C.TRANSITION} for r in knowledge):
        return knowledge,None
    names=set()
    edges=[]
    actual=0
    for _,c in data:
        h=k.head(c.proposition)
        if h==C.OCCURS and c.sign:actual+=1
        if h==C.PREDICATE:names.add((C.NATIVE,k.args(c.proposition)[1]))
        if h in (C.SURFACE,C.DESCRIBES):
            _,x=k.args(c.proposition)
            if k.head(x)!=C.SHAPE:return knowledge,None
            names.add((C.FORM if h==C.SURFACE else C.NATIVE,k.unpack(x)[0]))
    for r in knowledge:
        if k.head(r.term) in (C.EXAMPLE,C.CORRESPONDS):
            f,m,*_=k.args(r.term)
            edges.append((r,{(tag,k.unpack(x)[0]) for tag,x in [(C.FORM,f),(C.NATIVE,m)]
                             if k.head(x)==C.SHAPE}))
    previous=-1
    while previous!=len(names):
        previous=len(names)
        for _,edge in edges:
            if names & edge:names.update(edge)
    skip={r.term for r,edge in edges if not names & edge}
    skip.update(r.term for r in knowledge if k.head(r.term)==C.SCHEMA and
                (C.FORM,k.unpack(k.args(r.term)[0])[0]) not in names)
    trials=set()
    for r in knowledge:
        if k.head(r.term)==C.CONTRAST:
            owner,form=k.args(r.term)
            if (C.FORM,k.unpack(form)[0]) in names:trials.add(owner)
    rows=[r for r in knowledge if r.term not in skip and
          (k.head(r.term) not in (C.CONTRAST,C.SAMPLE_STATE) or k.args(r.term)[0] in trials)]
    if actual>1:return rows,None
    for r in rows:
        if k.head(r.term)==C.TRANSITION:
            op=k.args(r.term)[0]
            if k.head(op)==C.SHAPE and (C.NATIVE,k.unpack(op)[0]) in names:return rows,None
    focus=set()
    for p in patterns:
        if k.head(p) in (C.OCCURS,C.PREDICATE,C.SLOT,C.SURFACE,C.DESCRIBES):continue
        if k.head(p)!=C.STATE:return rows,None
        addr,_=k.args(p)
        if k.head(addr)!=C.ADDRESS or free(k.a,addr):return rows,None
        focus.add(signature(k,addr))
    return rows,focus


def ask(k,patterns,variables=(),*,t,asof=None,ctx=None,limit=4096):
    # Conjunctive open queries or closed propositions. Never certify a truncated run.
    patterns,variables=tuple(patterns),tuple(variables)
    if not patterns:raise ValueError(C.E122)
    if any(p.space!=k.a.space or p.kind!=Kind.EXPR for p in patterns):
        raise TypeError(C.E123)
    unknowns=set().union(*(free(k.a,p) for p in patterns))
    if not set(variables)<=unknowns:raise ValueError(C.E124)
    asof=k.clock if asof is None else asof
    ctx=k.world if ctx is None else ctx
    if ctx.space!=k.a.space or ctx.kind!=Kind.CONTEXT:raise ValueError(C.E125)
    def empty(status,reason):return Answer(status,{},{},{},(),(reason,),0)
    issues=set()
    views=[]
    try:
        for world in k.worlds(t,asof,ctx,patterns):
            for z in k._views(t,asof,world,ctx,limit,True,patterns):
                issues.update(z.issues)
                if C.E094 in z.issues:continue
                if len(views)>=limit:raise OverflowError(C.E126)
                views.append(z)
    except OverflowError as exc:return empty(C.LIMIT,exc.args[0])
    if not views:return empty(C.INCONSISTENT,C.E129)
    found=defaultdict(list)
    evidence={}
    conflicts=[]
    if variables or unknowns-k.domains.keys():
        try:
            answers=k.answer_sets(views,patterns,variables,limit)
            for i,(local,disputes) in enumerate(answers):
                for values,why in local.items():found[values].append((i,why))
                conflicts.extend((i,p,why) for p,why in disputes)
        except OverflowError as exc:return empty(C.LIMIT,exc.args[0])
    else:
        prop=patterns[0] if len(patterns)==1 else k.x(C.AND,*patterns)
        for i,z in enumerate(views):
            try:bits,why=evidence[i]=z.truth(prop)
            except OverflowError as exc:return empty(C.LIMIT,exc.args[0])
            if bits==T:found[()].append((i,why))
            if bits==B:conflicts.append((i,prop,why))
    certain={v:tuple(proof for _,proof in entries) for v,entries in found.items()
             if len(entries)==len(views)}
    alternatives={v:tuple(entries) for v,entries in found.items() if v not in certain}
    signs={bits for bits,_ in evidence.values()}
    if certain:status=C.SUPPORTED
    elif conflicts or C.E131 in issues:status=C.CONFLICT
    elif signs=={F}:status=C.REFUTED
    elif len(alternatives)>1 or {T,F}<=signs:status=C.AMBIGUOUS
    else:status=C.OPEN
    return Answer(status,certain,alternatives,evidence,tuple(dict.fromkeys(conflicts)),
                  tuple(sorted(issues,key=lambda x:x.value)),len(views))
