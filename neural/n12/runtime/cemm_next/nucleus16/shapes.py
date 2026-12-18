from .codes import C, Atom
# Open terms have one predicate and zero or more named, single-valued ports.
# A shape is an interned value. Its fields are independent evidence on an occurrence.
from collections import defaultdict
from itertools import product
from .induction import LocalRole,PrivateForm
from .dependencies import follow, contaminated
from .logic import Kind, Row, T, F, U, free, resolve, unify


class ShapeOps:
    def shape(self,head,fields):
        head=self.s(head) if isinstance(head,(C,Atom)) else head
        pairs=[(self.s(r) if isinstance(r,(C,Atom)) else r,v) for r,v in fields.items()]
        if head.kind!=Kind.SYMBOL or any(r.kind!=Kind.SYMBOL for r,_ in pairs):
            raise TypeError(C.E136)
        if len({r for r,_ in pairs})!=len(pairs):raise ValueError(C.E137)
        return self.x(C.SHAPE,head,*(self.x(C.FIELD,r,v) for r,v in sorted(pairs,key=lambda t:t[0].id)))

    def unpack(self,frame):
        if self.head(frame)!=C.SHAPE:raise TypeError(C.E139)
        head,*ports=self.args(frame)
        fields={}
        for p in ports:
            if self.head(p)!=C.FIELD:raise TypeError(C.E140)
            name,value=self.args(p)
            if name in fields or name.kind!=Kind.SYMBOL:raise ValueError(C.E141)
            fields[name]=value
        if head.kind!=Kind.SYMBOL:raise TypeError(C.E142)
        return head,fields

    def slot(self,o,r,v):
        return self.x(C.SLOT,o,self.s(r) if isinstance(r,(C,Atom)) else r,v)

    def pattern(self,o,head,fields):
        # A directional, open query. Unmentioned ports are unrestricted.
        head=self.s(head) if isinstance(head,(C,Atom)) else head
        return [self.x(C.PREDICATE,o,head),*(self.slot(o,r,v) for r,v in fields.items())]

    def answers(self,views,patterns,variables):
        # Intersection of supported ground answers across histories.
        result=None
        for local,_ in self.answer_sets(views,patterns,variables):
            if result is None:result={v:[p] for v,p in local.items()}
            else:result={v:ps+[local[v]] for v,ps in result.items() if v in local}
            if not result:break
        return result or {}

    def answer_sets(self,views,patterns,variables,limit=4096):
        # Represent bindings by identities shared across histories. A name
        # with a smaller arena ID in one branch must not hide an invariant answer.
        def internal(v):
            if v.kind==Kind.SYMBOL:return isinstance(self.a.get(v),(LocalRole,PrivateForm))
            if v.kind!=Kind.EXPR:return False
            expr=self.a.get(v)
            return any(internal(r) for r in (expr.head,*expr.args))

        views=tuple(views)
        # Canonicalize two names together only if every surviving history does.
        nodes=set().union(*(z.eq.keys() for z in views)) if len(views)>1 else set()
        common={}
        for x in sorted(nodes,key=lambda x:(x.kind,x.id)):
            common.setdefault(tuple(z.canonical(x)[0] for z in views),x)
        for i,z in enumerate(views):
            reps=defaultdict(list)
            for roots,rep in common.items():reps[roots[i]].append(rep)
            def variants(v):
                if v.kind!=Kind.EXPR:return reps.get(v,(v,))
                term=self.a.get(v)
                return tuple(self.x(*args) for args in expand((term.head,*term.args)))
            def expand(values):
                axes=[variants(v) for v in values]
                n=1
                for ax in axes:n*=len(ax)
                if n>limit:raise OverflowError(C.E143)
                return product(*axes)
            local={}
            conflicts=[]
            for env,proof in z.select(patterns):
                values=tuple(z.canonical(resolve(self.a,v,env))[0] for v in variables)
                if any(free(self.a,v) or internal(v) for v in values):continue
                valid=True
                for p in patterns:
                    term=resolve(self.a,p,env)
                    bits,why=z.truth(term)
                    if bits!=T:valid=False
                    if bits==(True,True):conflicts.append((term,why))
                if not valid:continue
                if not common:local.setdefault(values,proof)
                else:
                    for option in expand(values):
                        why=frozenset().union(*(z.canonical(v)[1] for v in option))
                        local.setdefault(option,proof|why)
            yield local,conflicts

    def translate_shape(self,form,rows):
        f,observed=self.unpack(form)
        if free(self.a,form):raise ValueError(C.E024)
        out=[]
        for row in rows:
            if not row.sign or self.head(row.term)!=C.CORRESPONDS:continue
            src,dst=self.args(row.term)
            if self.head(src)!=C.SHAPE:continue
            name,ports=self.unpack(src)
            if f!=name or not observed.keys()<=ports.keys():continue
            env={}
            for key,x in ports.items():
                if key not in observed:
                    if x.kind!=Kind.VAR:env=None;break
                    continue
                env=unify(self.a,x,observed[key],env)
                if env is None:break
            if env is None:continue
            if self.opposed(rows,row.term,resolve(self.a,row.term,env)):continue
            target,slots=self.unpack(dst)
            bound={key:resolve(self.a,x,env) for key,x in slots.items()}
            out.append((self.shape(target,{r:v for r,v in bound.items() if not free(self.a,v)}),row.support))
        return out


class ShapeReplay:
    def clarifications(self,data):
        # Join raw forms only to independent role claims about this occurrence.
        sources=defaultdict(list)
        notes=defaultdict(lambda:defaultdict(list))
        denied={self.canonical(c.proposition)[0] for _,c in data if not c.sign and self.H(c.proposition)==C.SURFACE}
        for ref,c in data:
            h=self.H(c.proposition)
            if h not in (C.SLOT,C.SURFACE) or ref in self.k.l.derived:continue
            p,eq=self.canonical(c.proposition)
            if free(self.a,p):continue
            o,*tail=self.A(p)
            if h==C.SLOT:
                label,v=tail
                notes[o,c.valid[0]][label].append((v,c.sign,eq|{ref}))
            elif c.sign and p not in denied and self.H(tail[0])==C.SHAPE:
                sources[o,c.valid[0]].append((tail[0],eq|{ref}))
        for o,items in notes.items():
            values={}
            support=frozenset()
            for label,entries in items.items():
                pos={v:pr for v,sign,pr in entries if sign}
                if len(pos)!=1 or any(v in pos and not sign for v,sign,_ in entries):continue
                v,pr=next(iter(pos.items()))
                values[label]=v
                support|=pr
            if values:
                for form,proof in sources[o]:
                    yield self.k.unpack(form),values,proof|support

    def add_field(self,row):
        args=self.A(row.term)
        o=args[0]
        label=args[1] if self.H(row.term)==C.SLOT else None
        if o.kind!=Kind.OCCURRENCE or (label is not None and label.kind!=Kind.SYMBOL):
            raise TypeError(C.E144)
        if free(self.a,row.term):raise ValueError(C.E145)
        self.fields[o,label].append(row)
        self.history.append(row)

    def decompose(self,o,frame,support):
        h,fields=self.k.unpack(frame)
        for p in self.k.pattern(o,h,fields):
            self.add_field(Row(p,True,support,C.FACET))

    def known(self,o,label):
        rows=self.fields.get((o,label),())
        pos={self.A(r.term)[-1]:r.support for r in rows if r.sign}
        if not pos:return None
        if len(pos)>1 or any(not r.sign and self.A(r.term)[-1] in pos for r in rows):
            self.issues.append(C.E147)
            return None
        return next(iter(pos.items()))

    def context_gap(self,o,ruleproof,participants):
        # Record unobserved state signatures on a participant as diagnostics.
        # Mere novelty does not decide relevance or suppress a prediction.
        seen=set()
        for c in ruleproof:
            term=self.a.get(c).proposition
            if self.H(term)==C.EXAMPLE:
                for prop in self.A(self.A(term)[2]):
                    axis,*keys=self.A(self.A(prop)[0]);seen.add((axis,len(keys)))
            elif self.H(term)==C.SAMPLE_STATE:
                _,phase,addr,_=self.A(term)
                if self.a.get(phase)==C.BEFORE:
                    axis,*keys=self.A(addr);seen.add((axis,len(keys)))
        for addr,rows in self.st.items():
            if not rows:continue
            axis,*keys=self.A(addr)
            if (not keys or participants.intersection(keys)) and (axis,len(keys)) not in seen:
                self.unseen[o].add(addr)

    def execute_shape(self,o,stage,proof):
        k=self.k
        head=self.known(o,None)
        if not head:
            self.issues.append(C.E148)
            self.invalidate()
            return
        name,ps=head
        rules={}
        rows=self.rules_at(stage)
        def key(term,variables):
            if term.kind==Kind.VAR:
                return variables.setdefault(term,(self.a.get(term)[2],len(variables)))
            if term.kind!=Kind.EXPR:return term
            expr=self.a.get(term)
            return tuple(key(x,variables) for x in (expr.head,*expr.args))

        for row in rows:
            if not row.sign or self.H(row.term)!=C.TRANSITION:continue
            root=row.term
            template,pre,eff=self.A(root)
            if self.H(template)!=C.SHAPE or k.unpack(template)[0]!=name:continue
            env={}
            sources=defaultdict(frozenset)
            for label,x in k.unpack(template)[1].items():
                obs=self.known(o,label)
                if obs is None:
                    if x.kind!=Kind.VAR:break
                    continue
                val,pr=obs
                env=unify(self.a,x,val,env)
                if env is None:break
                if x.kind==Kind.VAR:sources[x]|=pr
                else:sources[None]|=pr
            else:
                if k.opposed(rows,root,resolve(self.a,root,env)):
                    self.issues.append(C.E102)
                    continue
                # Duplicate sources can rename a variable without changing the rule.
                rules.setdefault(key(root,{}),(root,row.support|sources[None],row.channel,
                                               dict(row.witnesses),env,sources))
        if len(rules)!=1:
            self.issues.append(C.E108)
            self.invalidate()
            return
        root,ruleproof,channel,witnesses,env,sources=next(iter(rules.values()))
        if channel in (C.INDUCED,C.PARTIAL,C.INSTRUMENTED) and contaminated(self.issues):
            self.issues.append(C.E131)
            self.invalidate()
            return
        template,pre,eff=self.A(root)
        if channel in (C.INDUCED,C.PARTIAL,C.INSTRUMENTED):
            self.context_gap(o,ruleproof|frozenset().union(*witnesses.values()),set(env.values()))
        def support(term):
            return frozenset().union(*(sources[v] for v in free(self.a,term)))
        status,why=self.truth(resolve(self.a,pre,env))
        self.executions+=1
        base=proof|ps|ruleproof|why|support(pre)
        self.apply_effects(eff,env,status,base,support,partial=channel in (C.PARTIAL,C.INSTRUMENTED),measured=channel==C.INSTRUMENTED,witnesses=witnesses)

    def primitives(self, term):
        # Static footprint of a mutation; condition does not erase a possible target.
        h=self.H(term)
        if h==C.AND:
            for child in self.A(term):yield from self.primitives(child)
        elif h in (C.WHEN,C.VIA):yield from self.primitives(self.A(term)[1])
        else:yield term

    def apply_effects(self,eff,env,status,base,support,*,partial=False,retain=True,measured=False,witnesses=None):
        # One mutation algebra for both exact and named operations.
        # Every conditional effect evaluates against the same pre-state. A false
        # guard preserves state; unknown guard or address defers only compatible
        # writes. Conflicting writes remain conflicting rows. No inferred state is
        # promoted to source evidence.
        writes,pending,blocked=[],[],[]
        unknown=set()
        def read(addr):
            rows=self.st.get(addr,())
            values={self.A(row.term)[1] for row in rows if row.sign}
            if len(values)!=1:return None,frozenset()
            value=next(iter(values))
            truth,why=self.truth(self.k.state(addr,value))
            return (value,why) if truth==T else (None,frozenset())
        def visit(raw,ok,proof,env):
            if witnesses:proof|=witnesses.get(raw,frozenset())
            h=self.H(raw)
            if h==C.UNRESOLVED_WRITE:
                axis,n=self.A(raw)
                unknown.add((axis,self.a.get(n)[1]))
                return
            if h==C.VIA:
                tests,body=self.A(raw)
                more,why=follow(self.k,self.A(tests),env,read)
                status,check=self.truth(resolve(self.a,tests,more))
                via=(ok[0] and status[0],ok[1] or status[1])
                visit(body,via,proof|why|check|support(tests),more)
                return
            if h==C.AND:
                for child in self.A(raw):visit(child,ok,proof,env)
                return
            if h==C.WHEN:
                test,body=self.A(raw)
                if ok!=F:
                    result,why=self.truth(resolve(self.a,test,env))
                    ok=(ok[0] and result[0],ok[1] or result[1])
                    proof=proof|why|support(test)
                visit(body,ok,proof,env)
                return
            op=resolve(self.a,raw,env)
            if self.H(op) not in (C.SET,C.ASSERT,C.DENY):raise ValueError(C.E149)
            proof=proof|support(raw)
            if ok==F:blocked.append((op,proof))
            elif ok==T and not free(self.a,op):writes.extend(self.effect_rows(op,proof))
            else:pending.append(op)
        visit(eff,status,base,env)
        if status!=T and status!=F:self.issues.append(C.E150)
        if retain:
            for op,proof in blocked:
                pattern=self.A(op)[0]
                store=self.st if self.H(op)==C.SET else self.rel
                for key,rows in list(store.items()):
                    if unify(self.a,pattern,key) is not None:
                        store[key]=[Row(r.term,r.sign,r.support|proof,C.RETAINED) for r in rows]
        if partial and status!=F:
            # With one possible write per signature, a false guard preserves
            # just that measured address. No assertion about untouched fields.
            kept={self.A(op)[0]:self.st[self.A(op)[0]] for op,_ in blocked
                  if measured and self.H(op)==C.SET and self.A(op)[0] in self.st}
            if self.k.stability:
                for term,why in (witnesses or {}).items():
                    if self.H(term)!=C.RETAINED:continue
                    raw,=self.A(term)
                    p=resolve(self.a,raw,env)
                    rows=self.st.get(p,())
                    if not rows or free(self.a,p):continue
                    if all(v.kind==Kind.VALUE and type(self.a.get(v)[1])==bool
                           for v in (self.A(r.term)[1] for r in rows)):
                        kept[p]=[Row(r.term,r.sign,r.support|base|why|support(raw),C.RETAINED) for r in rows]
            if not measured:self.issues.append(C.E152)
            self.invalidate()
            self.st.update(kept)
        self.write_rows(writes)
        for addr in list(self.st) if unknown else ():
            axis,*keys=self.A(addr)
            if (axis,len(keys)) in unknown:del self.st[addr]
        for op in pending:
            self.issues.append(C.E153)
            pattern=self.A(op)[0]
            store=self.st if self.H(op)==C.SET else self.rel
            if not free(self.a,pattern):store.pop(pattern,None)
            else:
                for cell in list(store):
                    if unify(self.a,pattern,cell) is not None:del store[cell]
