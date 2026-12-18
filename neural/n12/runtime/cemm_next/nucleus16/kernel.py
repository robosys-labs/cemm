from .codes import C, Atom, validate
# Ledger, relational queries and chronological replay.
from collections import defaultdict, deque
from itertools import product, chain
from .logic import (Arena, Ledger, Kind, Ref, Use, Row, INF, T, F, U, B, free,
                   freshen, generalize, occurs, resolve, sort, subst, unify, walk)
from .dependencies import programs
from .shapes import ShapeOps, ShapeReplay


class _ReadingChoice(Exception):
    pass


class Nucleus(ShapeOps):
    from .induction import teach, introduce
    from .patterns import infer, apply
    from .plans import plan
    from .uncertainty import rate, probe, simulate, investigate, reading, forecast
    from .procedure import measure, compose, compute, equation
    from .context import discriminate, distinguish, separate
    from .dependencies import contrast,inspect_cell,observation_offer

    def ask(self,patterns,variables=(),*,t,asof=None,ctx=None,limit=4096):
        # Return certified bindings, alternatives and witnesses for one native question.
        from .nucleus import ask
        return ask(self,patterns,variables,t=t,asof=asof,ctx=ctx,limit=limit)

    def __init__(self,width=2,depth=2,*,challenge=False,shared_state=True,stability=False):
        validate((width,depth,challenge,shared_state))
        if type(stability)!=bool:raise TypeError(C.E154)
        self.stability=stability
        self._patterns=set()
        self._plan_occurrence=None
        self.challenge=challenge
        self.shared_state=shared_state
        self.width=width
        self.depth=depth
        self.a=Arena();self.l=Ledger(self.a);self.claims=[];self.declarations=[];self.world=self.a.new(Kind.CONTEXT,C.ACTUAL);self.knowledge=self.a.new(Kind.CONTEXT,C.LEARNED_CONTRACTS);self.source=self.entity(C.SOURCE);self.domains={};self.clock=0
    def s(self,x):return self.a.symbol(x)
    def v(self,x):return self.a.value(x)
    def entity(self,label):return self.a.new(Kind.ENTITY,label)
    def variable(self,kind=Kind.ENTITY):return self.a.var(self.a.new(Kind.CONTEXT,C.OPEN_SLOT),0,kind)
    def x(self,h,*args):return self.a.expr(self.s(h) if isinstance(h,(C,Atom)) else h,*args)
    def head(self,q):
        if q.kind!=Kind.EXPR:return None
        h=self.a.get(q).head;return self.a.get(h) if h.kind==Kind.SYMBOL else h
    def args(self,q):return self.a.get(q).args
    def address(self,head,*args):return self.x(C.ADDRESS,self.s(head) if isinstance(head,(C,Atom)) else head,*args)
    def state(self,addr,value):return self.x(C.STATE,addr,value)
    def choice(self,*values):
        if not values or any(x.space!=self.a.space or x.kind!=values[0].kind or free(self.a,x) for x in values):
            raise ValueError(C.E081)
        v=self.variable(values[0].kind);self.domains[v]=tuple(dict.fromkeys(values));return v
    def claim(self,p,t=0,recorded=None,ctx=None,sign=True,guard=(),issuer=None,anchor=None,depends=()):
        recorded=t if recorded is None else recorded;ctx=self.world if ctx is None else ctx;issuer=self.source if issuer is None else issuer
        guard=tuple(guard)
        depends=tuple(depends)
        refs=(p,ctx,issuer,*depends,*(q for pair in guard for q in pair))
        if anchor is not None:refs+=anchor,
        if any(q.space!=self.a.space for q in refs):raise ValueError(C.E001)
        if any(c.kind!=Kind.CLAIM for c in depends):raise TypeError(C.E082)
        if any(x not in self.domains or y not in self.domains[x] for x,y in guard):
            raise ValueError(C.E083)
        if len(dict(guard))!=len(guard):raise ValueError(C.E084)
        if ctx!=self.knowledge and free(self.a,p)-self.domains.keys():
            raise ValueError(C.E085)
        ev=anchor if anchor is not None else self.a.new(Kind.EVIDENCE,(C.INPUT,issuer,recorded))
        c=self.l.claim(p,ctx,issuer,ev,sign,(t,INF),recorded,guard,derived=bool(depends))
        if depends:self.l.proof(c,*(Use(q,at=self.a.get(q).valid[0]) for q in depends),guard=guard)
        if ctx==self.knowledge and self.head(p) in (C.TRANSITION,C.CORRESPONDS):self.declarations.append(c)
        self.claims.append(c);self.clock=max(self.clock,recorded);return c
    def contract(self,op,pre,eff,**kw):return self.claim(self.x(C.TRANSITION,op,pre,eff),ctx=self.knowledge,**kw)
    def correspondence(self,form,meaning,**kw):return self.claim(self.x(C.CORRESPONDS,form,meaning),ctx=self.knowledge,**kw)
    def _event_fields(self,time,issuer=None,recorded=None,**kw):
        return self.source if issuer is None else issuer,time if recorded is None else recorded
    def _record(self,channel,expr,t,actual,kw):
        issuer,rec=self._event_fields(t,**kw)
        ev=self.a.new(Kind.EVIDENCE,(C.UTTERANCE,issuer,rec));occ=self.a.occur(ev)
        d=self.claim(self.x(channel,occ,expr),t,anchor=ev,**kw)
        o=None if actual is None else self.claim(self.x(C.OCCURS,occ),t,sign=actual,anchor=ev,**kw)
        return occ,d,o
    def occurrence(self,expr,t,actual=True,**kw):
        return self._record(C.DESCRIBES,expr,t,actual,kw)
    def record_form(self,form,t,actual=True,**kw):
        return self._record(C.SURFACE,form,t,actual,kw)
    def withdraw(self,c,t,*,issuer=None):
        if c.space!=self.a.space or c.kind!=Kind.CLAIM:raise ValueError(C.E091)
        if type(t)!=int:raise TypeError(C.E154)
        if not self.l.withdraw(c,self.source if issuer is None else issuer,t):return False
        self.clock=max(t,self.clock)
        return True
    def active(self,t,asof,guard,ctx):
        return [(c,self.a.get(c)) for c in self.claims if self.a.get(c).context==ctx and self.l.holds(c,t,asof,guard)]
    def worlds(self,t=None,asof=None,ctx=None,patterns=()):
        # An unrelated document, a future recording or a withdrawn branch
        # must not spend this question's budget. Follow explicit proof links.
        vs=tuple(self.domains)
        if vs and t is not None:
            seen=set()
            needed=set().union(*(free(self.a,q) for q in patterns))
            def visit(r,at):
                c=self.a.get(r)
                if (r,at) in seen or c.recorded>asof or not c.valid[0]<=at<c.valid[1]:return
                if any(x<=asof for x in self.l.withdrawals.get(r,())):return
                seen.add((r,at))
                needed.update(free(self.a,c.proposition))
                needed.update(v for v,_ in c.guard)
                for proof in self.l.proofs.get(r,()):
                    edge=self.a.get(proof)
                    needed.update(v for v,_ in edge.guard)
                    for u in edge.ports[1]:visit(u.claim,at+u.offset if u.at is None else u.at)
            for r in self.claims:
                if self.a.get(r).context in (ctx,self.knowledge):visit(r,t)
            vs=tuple(v for v in vs if v in needed)
        for vals in product(*(self.domains[v] for v in vs)):yield dict(zip(vs,vals))
    def solve(self,patterns,rows,env=None):
        # Conjunctive relational query over the same shapes used for transitions,
        # observations and correspondences. Open facts are freshly scoped on use.
        rows=tuple(rows);index=defaultdict(list)
        for r in rows:
            if r.sign:index[self.head(r.term)].append(r)
        open_rows=[r for r in rows if r.sign and (r.term.kind==Kind.VAR or
                   (isinstance(self.head(r.term),Ref) and self.head(r.term).kind==Kind.VAR))]
        paths=[(dict(env or {}),frozenset())]
        for p in patterns:
            out=[]
            for e,proof in paths:
                pat=resolve(self.a,p,e);h=self.head(pat)
                cs=chain(index[h],open_rows) if isinstance(h,(C,Atom)) else (r for r in rows if r.sign)
                for row in cs:
                    term=freshen(self.a,row.term) if free(self.a,row.term) else row.term
                    z=unify(self.a,pat,term,e)
                    if z is not None:out.append((z,proof|row.support))
            paths=out
        return paths

    def knowledge_rows(self,t,asof,w,canonical=None):
        rows=[]
        for r,c in self.active(t,asof,w,self.knowledge):
            term,why=canonical(c.proposition) if canonical else (resolve(self.a,c.proposition,w),frozenset())
            rows.append(Row(term,c.sign,why|{r},C.LEARNED))
        denied={r.term for r in rows if not r.sign}
        return [r for r in rows if not (r.sign and r.term in denied and
                self.head(r.term) in (C.EXAMPLE,C.OBSERVATION_OFFER,C.SCHEMA))]

    def opposed(self,rows,template,instance=None):
        # A dispute against a rule or the specific instance blocks that use.
        # Check after identity resolution. Do not extrapolate a ground exception.
        for r in rows:
            if r.sign or self.head(r.term)!=self.head(template):continue
            if r.term==template:return True
            if instance is not None and unify(self.a,r.term,instance) is not None:return True
        return False

    def model_programs(self, rows, limit, joint=True, clarifications=()):
        return programs(self,rows,limit,joint,clarifications)

    def translate(self,form,t=0,asof=None,w=None,extra=None,*,rows=None):
        if rows is None:rows=self.knowledge_rows(t,self.clock if asof is None else asof,w or {})
        if self.head(form)==C.SHAPE:
            if extra is None:
                return [entry for rules,_ in self.model_programs(rows,4096,True)
                        for entry in self.translate_shape(form,rows+list(rules))]
            return self.translate_shape(form,rows+list(extra))
        out=[]
        for r in rows:
            if not r.sign or self.head(r.term)!=C.CORRESPONDS:continue
            left,right=self.args(r.term)
            env=unify(self.a,left,form)
            if env is None:continue
            term=resolve(self.a,r.term,env)
            if not free(self.a,term) and not self.opposed(rows,r.term,term):
                out.append((self.args(term)[1],r.support))
        return out

    def _views(self,t,asof,w,ctx,limit,joint,patterns=None):
        seed=Projection(self,t,asof,w,ctx)
        data=seed.prepare()
        if data is None:
            yield seed
            return
        knowledge=self.knowledge_rows(t,asof,w,seed.canonical if seed.eq else None)
        focus=None
        if patterns is not None:
            from .nucleus import scope
            knowledge,focus=scope(self,data,knowledge,patterns)
        observations=seed.clarifications(data) if any(self.head(r.term)==C.EXAMPLE for r in knowledge) else ()
        for rules,errors in programs(self,knowledge,limit,joint,observations,focus=focus):
            pending=[{}]
            while pending:
                selected=pending.pop()
                z=Projection(self,t,asof,w,ctx)
                z.eq=seed.eq
                z.rules=rules
                z.issues.extend(errors)
                try:z.run(data,selected)
                except _ReadingChoice as need:
                    key,readings=need.args
                    if len(pending)+len(readings)>limit:raise OverflowError(C.E093)
                    pending.extend({**selected,key:reading} for reading in reversed(readings))
                else:yield z

    def projections(self,t,asof=None,guard=None,ctx=None,*,limit=4096,joint=True):
        # One shared interpretation per complete history. Never truncate to a preferred model.
        asof=self.clock if asof is None else asof
        ctx=self.world if ctx is None else ctx
        out=[]
        for w in self.worlds(t,asof,ctx) if guard is None else [guard]:
            for z in self._views(t,asof,w,ctx,limit,joint):
                if C.E094 in z.issues:continue
                if len(out)>=limit:raise OverflowError(C.E095)
                out.append(z)
        return out

    def projection(self,t,asof=None,guard=None,ctx=None):
        # Preserve explicit R12 single-guard calls, including a rejected identity branch.
        asof=self.clock if asof is None else asof
        if guard is None:
            views=self.projections(t,asof,ctx=ctx)
            if len(views)!=1:raise ValueError(C.E096)
            return views[0]
        stream=self._views(t,asof,guard,self.world if ctx is None else ctx,4096,True)
        z=next(stream)
        if next(stream,None) is not None:raise ValueError(C.E097)
        return z


ShapeKernel=Nucleus  # historical research interface


class Projection(ShapeReplay):
    # Rebuild a source-owned, bitemporal projection on demand. No projected fact
    # becomes an assertion. Equality is guarded, revisable identity, not entity merge.
    # Bounded chronological point updates; not a general temporal calculus.
    def __init__(self,k,t,asof,guard,ctx):
        self.k=k;self.a=k.a;self.t=t;self.asof=asof;self.guard=guard;self.ctx=ctx
        self.st=defaultdict(list);self.rel=defaultdict(list);self.history=[];self.issues=[];self.eq=defaultdict(list);self.canon_cache={};self.executions=0
        self.rules=()
        self.fields=defaultdict(list)
        self.records=defaultdict(list)
        self.unseen=defaultdict(set)
    def H(self,q):return self.k.head(q)
    def A(self,q):return self.k.args(q)
    def canonical(self,r):
        if not self.guard and not self.eq:return r,frozenset()
        if r in self.canon_cache:return self.canon_cache[r]
        start=resolve(self.a,r,self.guard)
        if start.kind==Kind.EXPR:
            e=self.a.get(start);zs=[self.canonical(v) for v in (e.head,*e.args)];v=self.a.expr(zs[0][0],*(z[0] for z in zs[1:]));p=frozenset().union(*(z[1] for z in zs))
        elif start.kind in (Kind.ENTITY,Kind.OCCURRENCE):
            paths={start:frozenset()};q=deque([start])
            while q:
                x=q.popleft()
                for y,claim in self.eq[x]:
                    if y not in paths:paths[y]=paths[x]|{claim};q.append(y)
            v=min(paths,key=lambda x:x.id);p=paths[v]
        else:v,p=start,frozenset()
        self.canon_cache[r]=v,p;return v,p
    def write_rows(self,rows):
        changes=defaultdict(list)
        for r in rows:
            if self.H(r.term)==C.STATE:changes[self.A(r.term)[0]].append(r)
            else:changes[r.term].append(r)
        for key,rr in changes.items():
            (self.st if self.H(rr[0].term)==C.STATE else self.rel)[key]=rr
    def rows(self):return [r for vs in (*self.st.values(),*self.rel.values()) for r in vs]+self.history
    def truth(self,p):
        p,s=self.canonical(p)
        v,proof=self._truth(p)
        return v,proof|s

    def _truth(self,p):
        h=self.H(p);args=self.A(p)
        if h==C.CALL and not free(self.a,p):
            key,record=map(self.a.get,args)
            inputs,want,width,via=record[1]
            status,value,proof=self.k.compute(key,inputs,via,width=width,asof=self.asof,guard=self.guard)
            if status==C.CONFLICT:return B,proof
            return (U if value is None else T if value==want else F),proof
        if h==C.COUNT_IN:
            mask=self.a.get(args[0])[1]
            values=[self.truth(x) for x in args[1:]]
            lo=sum(v==T for v,_ in values)
            hi=len(values)-sum(v==F for v,_ in values)
            outcomes={(mask>>j)&1 for j in range(lo,hi+1)}
            return (T if outcomes=={1} else F if outcomes=={0} else U),frozenset().union(*(pr for _,pr in values))
        if h in (C.AND,C.OR,C.NOT):
            rs=[self.truth(x) for x in args];v=[r[0] for r in rs];proof=frozenset().union(*(r[1] for r in rs))
            if h==C.AND:return (all(x[0] for x in v),any(x[1] for x in v)),proof
            if h==C.OR:return (any(x[0] for x in v),all(x[1] for x in v)),proof
            return v[0][::-1],proof
        if free(self.a,p):return U,frozenset()
        if h==C.SAME and args[0]==args[1] and args[0].kind in (Kind.ENTITY,Kind.OCCURRENCE):
            return T,frozenset()
        if h in (C.PREDICATE,C.SLOT):
            rows=self.fields[args[0],args[1] if h==C.SLOT else None]
            pos=[r for r in rows if r.sign and r.term==p]
            neg=[r for r in rows if (r.term==p)!=r.sign]
        elif h==C.STATE:
            addr,val=args;rows=self.st.get(addr,());pos=[r for r in rows if r.sign and r.term==p];neg=[r for r in rows if (r.sign and r.term!=p) or (not r.sign and r.term==p)]
        else:
            rows=self.rel.get(p,[])+self.records.get(p,[]);pos=[r for r in rows if r.sign];neg=[r for r in rows if not r.sign]
        return (bool(pos),bool(neg)),frozenset().union(*(r.support for r in (*pos,*neg)))
    def rules_at(self,stage):
        rows=[]
        direct=[]
        for ref in self.k.declarations:
            if self.k.l.holds(ref,stage,self.asof,self.guard):
                c=self.a.get(ref)
                direct.append(Row(c.proposition,c.sign,frozenset({ref}),C.LEARNED))
        if not self.guard and not self.eq:return [*direct,*self.rules]
        for r in [*direct,*self.rules]:
            x,s=self.canonical(r.term)
            witnesses=tuple((self.canonical(term)[0],pr) for term,pr in r.witnesses)
            rows.append(Row(x,r.sign,r.support|s,r.channel,witnesses))
        return rows

    def instantiate(self,action,stage):
        rows=self.rules_at(stage)
        out=[]
        for r in rows:
            if not r.sign or self.H(r.term)!=C.TRANSITION:continue
            env=unify(self.a,self.A(r.term)[0],action)
            if env is None:continue
            term=resolve(self.a,r.term,env)
            if self.k.opposed(rows,r.term,term):
                self.issues.append(C.E102)
                continue
            _,pre,mut=self.A(term)
            out.append((pre,mut,r.support))
        return out
    def effect_rows(self,mut,proof):
        k=self.k;ops=self.A(mut) if self.H(mut)==C.AND else (mut,);out=[]
        for x in ops:
            h=self.H(x);args=self.A(x)
            if h==C.SET:out.append(Row(k.state(*args),True,proof,C.PROJECTED))
            elif h in (C.ASSERT,C.DENY):out.append(Row(args[0],h==C.ASSERT,proof,C.PROJECTED))
            else:raise ValueError((C.E106,h))
        return out
    def invalidate(self,mut=None):
        if mut is None:self.st.clear();self.rel.clear();return
        for x in self.primitives(mut):
            h=self.H(x);args=self.A(x)
            if h==C.SET:self.st.pop(args[0],None)
            else:self.rel.pop(args[0],None)
    def execute(self,action,stage,proof):
        # Control operations are algebra semantics; there is no domain-verb switch.
        if self.H(action)==C.SEQUENCE:
            for part in self.A(action):self.execute(part,stage,proof)
            return
        models=self.instantiate(action,stage)
        distinct={(p,m) for p,m,_ in models}
        if len(distinct)!=1:
            self.issues.append(C.E108)
            if not models:self.invalidate()
            else:
                for _,m,_ in models:self.invalidate(m)
            return
        pre,mut,_=models[0];status,ps=self.truth(pre);self.executions+=1
        # One sufficient witness for the contract; alternatives re-evaluated on replay.
        model_proof=models[0][2]
        self.apply_effects(mut,{},status,proof|model_proof|ps,lambda _:frozenset())
    def prepare(self):
        k=self.k;data=k.active(self.t,self.asof,self.guard,self.ctx)
        # Timeless identity constraints are made effective across history at this as-of.
        for r,c in data:
            if c.sign and self.H(c.proposition)==C.SAME:
                a,b=(resolve(self.a,x,self.guard) for x in self.A(c.proposition))
                if a.kind==b.kind and a.kind in (Kind.ENTITY,Kind.OCCURRENCE):self.eq[a].append((b,r));self.eq[b].append((a,r))
        for r,c in data:
            if not c.sign and self.H(c.proposition)==C.SAME:
                a,b=(self.canonical(x)[0] for x in self.A(c.proposition))
                if a==b:self.issues.append(C.E094);return None
        return data

    def run(self,data=None,readings=None):
        k=self.k
        if data is None:data=self.prepare()
        if data is None:return self
        stages=defaultdict(list)
        incoming=defaultdict(list)
        for r,c in data:
            term,eq=self.canonical(c.proposition)
            row=Row(term,c.sign,eq|{r})
            if self.H(term) in (C.PREDICATE,C.SLOT,C.SURFACE,C.DESCRIBES,C.OCCURS,C.SAME):
                incoming[c.valid[0]].append((c.valid[0],row))
            else:stages[c.valid[0]].append(row)
        reports=[]
        denied=set()
        descriptions=defaultdict(list)
        executed=set()
        for stage in sorted(set(incoming)|set(stages)):
            # A precondition can only inspect reports visible at this valid
            # stage. A later recording about an earlier stage is replayed there.
            current=incoming[stage]
            reports.extend(current)
            disputes={r.term for _,r in current if not r.sign and self.H(r.term) in (C.SURFACE,C.DESCRIBES)}
            if disputes:
                denied.update(disputes)
                self.history.clear()
                self.records.clear()
                self.fields.clear()
                descriptions.clear()
                current=reports
            for at,row in current:
                h=self.H(row.term)
                if h in (C.SLOT,C.PREDICATE):
                    self.add_field(row)
                    continue
                self.history.append(row)
                self.records[row.term].append(row)
                if h==C.SAME and not row.sign:
                    rev=Row(k.x(C.SAME,*reversed(self.A(row.term))),False,row.support)
                    self.records[rev.term].append(rev)
                    self.history.append(rev)
                if h not in (C.SURFACE,C.DESCRIBES) or not row.sign:continue
                if row.term in denied:
                    self.issues.append(C.E109 if h==C.DESCRIBES else C.E110)
                    continue
                o,expr=self.A(row.term)
                if h==C.DESCRIBES:meanings=[(expr,row.support)]
                else:meanings=k.translate(expr,at,self.asof,self.guard,(),rows=self.rules_at(at))
                # One report chooses one meaning. Repeated reports of the same
                # form on that occurrence share a choice, never a union of slots.
                distinct=tuple(dict.fromkeys(m for m,_ in meanings))
                if len(distinct)>1:
                    key=(at,row.term)
                    if not readings or key not in readings:raise _ReadingChoice(key,distinct)
                    meanings=[(m,pr) for m,pr in meanings if m==readings[key]]
                for meaning,proof in meanings:
                    term,why=self.canonical(k.x(C.DESCRIBES,o,meaning))
                    support=row.support|proof|why
                    if h==C.SURFACE:
                        derived=Row(term,True,support,C.INTERPRETED)
                        self.history.append(derived)
                        self.records[term].append(derived)
                    if term in denied:
                        self.issues.append(C.E112)
                        continue
                    desc=self.A(term)[1]
                    if self.H(desc)==C.SHAPE:self.decompose(o,desc,support)
                    descriptions[o].append((at,desc,support))

            events=[]
            for term in dict.fromkeys(r.term for _,r in incoming[stage] if self.H(r.term)==C.OCCURS):
                o,=self.A(term)
                ac=self.records[term]
                if not any(r.sign for r in ac):continue
                ds=descriptions[o]
                named=bool(self.fields.get((o,None)))
                if o in executed or any(not r.sign for r in ac) or any(
                        at!=stage or named!=(self.H(d)==C.SHAPE) for at,d,_ in ds):
                    self.issues.append(C.E113)
                    events.append((None,frozenset()))
                elif named:
                    events.append((o,ac[0].support))
                elif len({d for _,d,_ in ds})==1:
                    eq=frozenset(c for _,_,why in ds for c in why if self.H(self.a.get(c).proposition)==C.SAME)
                    events.append((ds[0][1],ds[0][2]|ac[0].support|eq))
                else:
                    self.issues.append(C.E113 if ds else C.E114)
                    events.append((None,frozenset()))
                executed.add(o)
            if len(events)>1:self.issues.append(C.E115);self.invalidate()
            elif events:
                expr,pr=events[0]
                if expr is None:self.invalidate()
                elif expr.kind==Kind.OCCURRENCE:self.execute_shape(expr,stage,pr)
                else:self.execute(expr,stage,pr)
            self.write_rows(stages[stage])
        return self

    def select(self,patterns,env=None):
        # Signed joins. Bind positive atoms before negative filters. A negative
        # goal needs a denial or a different value at a functional address.
        pairs=[self.canonical(x) for x in patterns]
        rows=self.rows()
        index=defaultdict(list)
        for r in rows:index[self.H(r.term)].append(r)

        def search(todo,e,proof):
            if not todo:
                yield e,proof
                return
            # Expand Boolean operators before choosing atoms. The order of the
            # submitted conjuncts must have no bearing on the existence of answers.
            def priority(item):
                term,positive=item
                return 0 if self.H(term) in (C.NOT,C.AND,C.OR) else 1 if positive else 2
            todo=sorted(todo,key=priority)
            (raw,pos),*rest=todo
            term=resolve(self.a,raw,e)
            h=self.H(term)
            if not free(self.a,term):
                bits,why=self.truth(term)
                if bits[0 if pos else 1]:yield from search(rest,e,proof|why)
                return
            if h==C.SAME and pos:
                bound=unify(self.a,*self.A(term),e)
                if bound is not None and not free(self.a,resolve(self.a,term,bound)):
                    yield from search(rest,bound,proof)
                    return
            if h==C.NOT:
                child,=self.A(term)
                yield from search([(child,not pos),*rest],e,proof)
                return
            if h in (C.AND,C.OR):
                children=[(p,pos) for p in self.A(term)]
                if (h==C.AND)==pos:yield from search(children+rest,e,proof)
                else:
                    for atom in children:yield from search([atom,*rest],e,proof)
                return
            for row in (index[h] if isinstance(h,(C,Atom)) else rows):
                if pos==row.sign:
                    bound=unify(self.a,term,row.term,e)
                elif not pos and h in (C.STATE,C.PREDICATE,C.SLOT):
                    # A functional alternative grounds the keys, never a fresh
                    # query for all the values that an address does not have.
                    bound=e
                    for x,y in zip(self.A(term)[:-1],self.A(row.term)[:-1],strict=True):
                        bound=unify(self.a,x,y,bound)
                        if bound is None:break
                    if bound is None:continue
                    full=resolve(self.a,term,bound)
                    if free(self.a,full) or full==row.term:continue
                else:continue
                if bound is not None:yield from search(rest,bound,proof|row.support)

        goals=[(p,True) for p,_ in pairs]
        return list(search(goals,dict(env or {}),frozenset().union(*(pr for _,pr in pairs))))
