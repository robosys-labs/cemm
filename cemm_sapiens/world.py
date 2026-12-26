"""Anonymous relational algebra over time, context and signed observations."""
from dataclasses import dataclass, field
from collections import defaultdict
from math import exp

def unique_sources(rows):
    return tuple(dict.fromkeys(r.support[0] for r in rows if r.support))


def freeze(obj):
    return tuple(map(freeze, obj)) if isinstance(obj, (tuple,list)) else obj


def variable(v):
    return isinstance(v,str) and v.startswith("?")


def instantiate(expr, env):
    if isinstance(expr,tuple):
        return tuple(instantiate(t,env) for t in expr)
    return env.get(expr,expr)


def unify(pattern, fact, env=None):
    if len(pattern) != len(fact):
        return None
    out = dict(env or {})
    for x,y in zip(pattern,fact):
        if variable(x):
            if out.setdefault(x,y) != y:
                return None
        elif x != y:
            return None
    return out


@dataclass(frozen=True)
class Trace:
    atom: tuple
    positive: bool
    time: int
    support: tuple


@dataclass(frozen=True)
class Reference:
    """An occurrence may exist before we know what it denotes."""
    kind: str
    options: tuple
    evidence: tuple
    cues: tuple = ()
    constraints: tuple = ()


@dataclass
class World:
    # All strings in the algebra are opaque. The input vocabulary is disjoint
    # from control positions in the program tree.
    history: dict = field(default_factory=dict)
    rules: dict = field(default_factory=dict)
    focus: dict = field(default_factory=dict)
    now: int = 0
    unresolved: tuple = ()
    gaps: tuple = ()
    truncated: bool = False
    names: dict = field(default_factory=dict)
    labels: dict = field(default_factory=dict)

    # Raw rows keep stable handles. Binding a handle changes all its uses
    # together, even in earlier states and downstream derived relations.
    references: dict = field(default_factory=dict)
    bindings: dict = field(default_factory=dict)
    traits: dict = field(default_factory=dict)
    mentions: tuple = ()
    conflicts: tuple = ()
    revisions: tuple = ()

    def fork(self):
        return World(self.history.copy(), self.rules.copy(), self.focus.copy(),
                     self.now,self.unresolved,self.gaps,self.truncated,
                     self.names.copy(),self.labels.copy(),self.references.copy(),
                     self.bindings.copy(),self.traits.copy(),self.mentions,self.conflicts,self.revisions)

    def nominate(self, identity, label, traits=()):
        self.labels.setdefault(identity,label)
        if identity not in self.names.get(label,()):
            self.names[label]=self.names.get(label,())+(identity,)
        self.traits[identity]=self.traits.get(identity,frozenset()).union(traits)
        return identity

    def open_reference(self,kind,options,proof,cues=None,constraints=()):
        h=f'◇{len(self.references)}'
        cues=tuple((k,tuple(d.items())) for k,d in (cues or {}).items())
        self.references[h]=Reference(kind,tuple(options.items()),tuple(proof),cues,tuple(constraints))
        return h

    def identity(self,h):
        proof=[]
        seen=set()
        while h in self.bindings:
            if h in seen:
                raise ValueError('reference cycle')
            seen.add(h)
            h,via=self.bindings[h]
            proof.extend(via)
        return h,tuple(dict.fromkeys(proof))

    def bind(self,h,value,support,*,replace=False):
        if h not in self.references or self.identity(value)[0]==h:
            return False
        if h in self.bindings and self.identity(h)[0]!=self.identity(value)[0]:
            if not replace:
                self.conflicts+=((h,value,tuple(support)),)
                return False
        self.bindings[h]=(value,tuple(dict.fromkeys((*self.references[h].evidence,*support))))
        return True

    def materialize(self,row):
        if not self.bindings or not any(x in self.bindings for x in row.atom[1:]):
            return row
        resolved=[self.identity(x) for x in row.atom[1:]]
        atom=(row.atom[0],*(x for x,_ in resolved))
        proof=tuple(dict.fromkeys((*row.support,*(p for _,s in resolved for p in s))))
        return Trace(atom,row.positive,row.time,proof)

    def introduce(self, label):
        identity=f'⟨{len(self.labels)}⟩'
        self.labels[identity]=label
        self.names[label]=self.names.get(label,())+(identity,)
        return identity

    def record(self, atom, positive, support, scope=(), time=None):
        if len(atom)<2 or any(not isinstance(x,str) or variable(x) for x in atom):
            raise ValueError("unbound or invalid atom")
        row=Trace(atom,positive,self.now if time is None else time,tuple(dict.fromkeys(support)))
        self.history[scope]=self.history.get(scope,())+(row,)

    def snapshot(self, observer, keys):
        # A snapshot has no dynamic pointer to another perspective.
        rows=self.view(keys)[0]
        self.history[(observer,)]=tuple(rows.values())

    def withdraw(self,stamp,source,scope=()):
        """A correction defeats the earlier assertion and its dependencies.
        A later physical change, in contrast, appends a new fluent value.
        """
        rows=[r for r in self.history.get(scope,()) if r.time==stamp and r.support]
        self.revisions+=((scope,stamp,tuple(source),unique_sources(rows)),)

    def live(self,scope=()):
        stamps={t for s,t,_,_ in self.revisions if s==scope}
        origins={v for s,_,_,names in self.revisions if s==scope for v in names}
        for row in self.history.get(scope,()):
            if row.time in stamps or origins.intersection(row.support):
                continue
            yield self.materialize(row)

    def view(self,keys,scope=(),time=None,limit=1024):
        clock=self.now if time is None else time
        pos,neg,active={},{},{}
        for row in sorted(self.live(scope),key=lambda x:x.time):
            if row.time>clock:
                break
            f=row.atom
            if not row.positive:
                neg[f]=row
                pos.pop(f,None)
                continue
            neg.pop(f,None)
            if f[0] in keys:
                slot=(f[0],tuple(f[i] for i in keys[f[0]]))
                if slot in active:
                    old=active[slot]
                    # Simultaneous independent readings may disagree.
                    if old[0].time<row.time:
                        for prev in old:
                            pos.pop(prev.atom,None)
                        active[slot]=[]
                active.setdefault(slot,[]).append(row)
            pos[f]=row
        # Positive, range-restricted rules over finite active facts.
        rules=self.rules.get(scope,())
        if rules:
            for _ in range(32):
                start=len(pos)
                for inputs,output,origin in rules:
                    for env,proof in self.join(pos,inputs,limit=limit):
                        conclusion=instantiate(output,env)
                        if conclusion in pos or conclusion in neg or any(map(variable,conclusion)):
                            continue
                        pos[conclusion]=Trace(conclusion,True,clock,
                                              tuple(dict.fromkeys((*proof,*origin))))
                        if len(pos)>=limit:
                            self.truncated=True
                            return pos,neg
                if len(pos)==start:
                    break
            else:
                self.truncated=True
        return pos,neg

    def join(self,rows,patterns,limit=1024):
        envs=[({},())]
        for p in patterns:
            nxt=[]
            for env,proof in envs:
                for f,t in rows.items():
                    bindings=unify(p,f,env)
                    if bindings is not None:
                        nxt.append((bindings,proof+t.support))
                        if len(nxt)>limit:
                            self.truncated=True
                            return []
            envs=nxt
        return envs

    def query(self,program,keys,scope=(),time=None):
        op,*args=program
        if op=='@':
            return self.query(args[-1],keys,scope+tuple(args[:-1]),time)
        if op=='&':
            results=[self.query(c,keys,scope,time) for c in args]
            if any(not r for r in results):
                return []
            return [(all(r[0][0] for r in results),
                     tuple(s for r in results for s in r[0][1]))]
        if op=='t':
            return self.query(args[1],keys,scope,self.now+int(args[0]))
        if op=='^':
            pattern,event=args
            matches=[row for row in self.live(scope) if row.positive
                     and row.time<=self.now and unify(event,row.atom) is not None]
            if not matches:
                return []
            ref=matches[-1]
            return [(v,s+ref.support) for v,s in self.query(pattern,keys,scope,ref.time-1)]
        rows,denied=self.view(keys,scope,time)
        if op=='?=':
            atom=tuple(args)
            if atom in denied:
                return [(False,denied[atom].support)]
            if atom in rows:
                return [(True,rows[atom].support)]
            if atom[0] in keys:
                for f,r in rows.items():
                    if (len(f)==len(atom) and f[0]==atom[0] and
                            all(f[i]==atom[i] for i in keys[f[0]])):
                        return [(False,r.support)]
            return []
        if op=='?':
            projection, *patterns=args
            return [(instantiate(projection,env),proof)
                    for env,proof in self.join(rows,patterns)
                    if all(v in env for v in ((projection,) if isinstance(projection,str)
                                             else projection) if variable(v))]
        if op=='#':
            values=self.query(args[0],keys,scope,time)
            if values:
                return [(str(len({v for v,_ in values})),
                         tuple(dict.fromkeys(x for _,proof in values for x in proof)))]
        return []

    def referents(self,desc,keys,scope=()):
        """Jointly score a description and continuity, retaining equal rivals."""
        _,tag,*conditions=desc
        rows=self.view(keys,scope)[0]
        matches=self.join(rows,conditions) if conditions else []
        allowed={b['?0'] for b,_ in matches if '?0' in b}
        out=[]
        for key,(tick,roles,proof) in self.focus.items():
            if conditions and key not in allowed:
                continue
            if tag and tag not in roles:
                continue
            out.append((key, -0.5*(self.now-tick),proof))
        return out
