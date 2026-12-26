"""Bounded inference over alternative programs, bindings and consequences."""
from dataclasses import dataclass
from math import exp, log, fsum
from collections import defaultdict

from .world import World, freeze, instantiate, variable
from .language import replace


@dataclass(frozen=True)
class Answer:
    value: str | None = None
    status: str = "unknown"
    evidence: tuple = ()
    alternatives: tuple = ()
    program: tuple = ()
    missing: tuple = ()
    span: tuple = ()
    truncated: bool = False


@dataclass(frozen=True, slots=True)
class ChoiceEvidence:
    value: str
    constraints: tuple[float,...]
    sentences: tuple[int,...]=()
    channels: tuple[str,...]=()


@dataclass(frozen=True, slots=True)
class ChoiceAnswer:
    value: str | None
    index: int | None
    status: str
    alternatives: tuple[ChoiceEvidence,...]
    evidence: tuple[str,...]=()


@dataclass
class Branch:
    world: World
    score: float


def normalize(rows):
    if not rows:
        return ()
    top=max(v for _,v in rows)
    total=fsum(exp(v-top) for _,v in rows)
    return tuple(sorted(((k,exp(v-top)/total) for k,v in rows),
                        key=lambda x:-x[1]))


def refs(term):
    if isinstance(term,tuple):
        if term and term[0] in ('%','.','new','attr'):
            yield term
        else:
            for child in term:
                yield from refs(child)


def resolve(world,term,keys,limit=32,*,writing=False):
    """Repeated references in a term share one joint assignment."""
    rows=[(term,0.,())]
    for desc in dict.fromkeys(refs(term)):
        if desc[0]=='%':
            choices=world.referents(desc,keys)
        else:
            # A word can name several discourse objects. Introduction
            # allocates a local hypothesis, never a permanent physical ID.
            request=desc
            fresh=False
            conditions=[]
            while isinstance(request,tuple) and request[0] in ('new','attr'):
                if request[0]=='new':
                    fresh=True
                else:
                    conditions.append(request[2:])
                request=request[1]
            if not isinstance(request,tuple) or request[0]!='.':
                return []
            label=request[1]
            ids=world.names.get(label,())
            visible=world.view(keys)[0]
            if conditions:
                ids=tuple(e for e in ids if all(
                    (pred,e,v) in visible for pred,v in conditions))
            if writing and (fresh or not ids):
                ids=(world.introduce(label),)
            choices=[(e,0.,tuple(x for pred,v in conditions
                                if (pred,e,v) in visible
                                for x in visible[(pred,e,v)].support)) for e in ids]
        if not choices:
            return []
        best=max(s for _,s,_ in choices)
        rows=sorted(((replace(t,desc,v),score+s-best,p+proof)
                     for t,score,p in rows for v,s,proof in choices),
                    key=lambda row:-row[1])
        if len(rows)>limit:
            world.truncated=True
        rows=rows[:limit]
    return rows


def apply(world,expr,memory,dynamics,source,scope=(),time=None):
    """Fold a program into one or more predicted discourse states."""
    op,*items=expr
    if op in ('*','seq'):
        states=[(world,0.)]
        for n,child in enumerate(items):
            others=[]
            for state,score in states:
                if op=='seq' and n:
                    state.now+=1
                for next_state,delta in apply(state,child,memory,dynamics,source,scope,time):
                    others.append((next_state,score+delta))
            states=sorted(others,key=lambda s:-s[1])[:64]
            if len(others)>64:
                for state,_ in states:
                    state.truncated=True
        return states
    if op=='@':
        return apply(world,items[-1],memory,dynamics,source,scope+tuple(items[:-1]),time)
    if op=='t':
        return apply(world,items[1],memory,dynamics,source,scope,world.now+int(items[0]))
    if op=='snapshot':
        world.snapshot(items[0],memory.key)
        return [(world,0.)]
    if op==':':
        world.rules[scope]=world.rules.get(scope,())+((items[0],items[1],source),)
        return [(world,0.)]
    if op not in ('+','-','!'):
        return []
    if any(variable(x) or not isinstance(x,str) for x in items):
        return []
    atom=tuple(items)
    cue,*args=atom
    if cue in memory.key and max(memory.key[cue],default=0)>=len(atom):
        return []
    old=world.view(memory.key,scope,time)[0]
    forecasts=()
    if op=='!':
        forecasts=dynamics.predict(set(old),args,cue=cue)
        if not forecasts:
            return []
    world.record(atom,op!='-',source,scope,time)
    if not scope:
        tags=memory.roles.get(cue,())
        for i,v in enumerate(args):
            role=tags[i] if i<len(tags) else memory.default_role
            if role is None:
                continue
            roles=set(world.focus.get(v,(0,(),()))[1])
            if role:
                roles.add(role)
            world.focus[v]=(world.now,frozenset(roles),source)
    if not forecasts:
        return [(world,0.)]
    results=[]
    for hypothesis in forecasts:
        w=world.fork()
        for change,sign in ((hypothesis.removed,False),(hypothesis.added,True)):
            for fact in sorted(change):
                w.record(fact,sign,source+hypothesis.sources,scope,time)
        results.append((w,log(hypothesis.probability)))
    return results


def ask_program(world,term,keys):
    """A variable is projected only from complete joins."""
    answers=world.query(term,keys)
    return tuple(dict.fromkeys((v,tuple(dict.fromkeys(proof))) for v,proof in answers))


def decide(branches,parses,memory,truncated=False):
    votes=defaultdict(float)
    paths={}
    skipped=0.
    gaps=set()
    query_rows=normalize([(i,p.score) for i,p in enumerate(parses)])
    for branch in branches:
        w=branch.world.fork()
        gaps.update(w.gaps)
        truncated|=w.truncated
        for i,qp in query_rows:
            p=parses[i]
            base=exp(branch.score)*qp
            # Retrieve compatible binding assignments before marginalizing.
            viable=resolve(w,p.meaning,memory.key)
            if not viable:
                skipped+=base
                continue
            for j,rp in normalize([(j,s) for j,(_,s,_) in enumerate(viable)]):
                term,_,dependencies=viable[j]
                rows=ask_program(w,term,memory.key)
                if not rows:
                    skipped+=base*rp
                    continue
                for value,support in rows:
                    if isinstance(value,bool):
                        value=memory.truth.get(str(int(value)))
                    if isinstance(value,tuple):
                        value=' '.join(value)
                    if value is None or value in w.references:
                        skipped+=base*rp/len(rows)
                        continue
                    value=w.labels.get(value,value)
                    votes[value]+=base*rp/len(rows)
                    paths.setdefault(value,(term,tuple(dict.fromkeys(
                        support+dependencies+p.sources))))
            truncated|=w.truncated
    missing=tuple(sorted(gaps))
    if not votes:
        return Answer(missing=missing,truncated=truncated)
    ranked=sorted(votes.items(),key=lambda kv:(-kv[1],kv[0]))
    value,mass=ranked[0]
    program,proof=paths[value]
    if len(ranked)>1 and (mass<.8 or ranked[1][1]>.2*mass):
        return Answer(None,'ambiguous',proof,tuple(ranked),program,missing,
                      truncated=truncated)
    supported=not (truncated or missing or skipped>1e-8 or len(ranked)>1
                   or max(p.score for p in parses)<log(.05))
    return Answer(value,'supported' if supported else 'provisional',
                  proof,tuple(ranked),program,missing,truncated=truncated)
