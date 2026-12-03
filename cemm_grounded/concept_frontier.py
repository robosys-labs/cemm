"""Progressive nominal grounding on a disposable descriptive frontier.

The native pending operand remains the source of identity and role constraints.
An opaque identity is usable in a working root; a distinct, closed source unit
must license its head before that dependency can close. No spelling-derived
subtype facts or persistent lessons are created here.
"""
from dataclasses import replace
from .model import Atom, Form, Ref, Number, atom, encode
from .grounding import atoms, constraints
from .language import unresolved, Grounder
from .nominals import is_pending, shape, pending_compatibility, pending
from .relational import kind_evidence
from .reasoning import free_vars, WorkLimit
from .world import Gap


def positive(node):
    if isinstance(node,Form) and node.op=='and':
        for child in node.args:yield from positive(child)
    elif isinstance(node,Atom) and node.predicate=='qualified' and set(dict(node.roles))=={'content','occurrence'} and dict(node.roles)['occurrence'] is False:
        yield from positive(dict(node.roles)['content'])
    else:yield node


def independent_taxonomy(world,groups,blocked):
    """Only unanimously identical, fully owned, reference-independent roots.
    Do not use a repaired root as evidence for another repair.
    """
    evidence=[]
    for i,group in enumerate(groups):
        if i in blocked or not group or any(c.occurrence or c.scope_open or not c.lexical or c.bindings or c.context_paths or c.deferred or unresolved(c.node) or free_vars(c.node) for c in group):continue
        roots=[set(positive(c.node)) for c in group]
        for node in sorted(set.intersection(*roots),key=repr):
            base=node.args[0] if isinstance(node,Form) and node.op=='not' else node
            if not isinstance(base,Atom) or base.predicate!='isa':continue
            r=dict(base.roles)
            if set(r)=={'subject','kind'} and all(isinstance(v,Ref) and v.sort=='kind' for v in r.values()):
                evidence.append((i,node))
    return evidence


def nominal_roles(world,node):
    """Native role contracts which carry entity-valued descriptive meaning."""
    frame=world.seed['frames'].get(node.predicate)
    relation=world.seed.get('relations',{}).get(node.predicate)
    if frame:
        return {k:t for k,t in frame['roles'].items() if t not in {'meaning','reference','quantity'} and not t.startswith(('sort:','quantity:'))}
    if relation:
        result={k:t for k,t in relation['roles'].items() if t=='entity'}
        for k in relation.get('describes_roles',()):result[k]='meaning'
        if relation.get('member_domain'):result[relation['member_domain']]='meaning'
        return result
    return {}


def nominal_paths(world,node):
    """All open leaves are typed nominals in supported descriptive roles."""
    if not unresolved(node):return True
    if is_pending(node):return pending_compatibility(node,'entity') is not False
    if isinstance(node,Form):return node.op=='and' and all(nominal_paths(world,c) for c in node.args)
    if not isinstance(node,Atom):return False
    roles=dict(node.roles)
    if node.predicate=='qualified':
        return set(roles)=={'content','occurrence'} and roles['occurrence'] is False and nominal_paths(world,roles['content'])
    allowed=nominal_roles(world,node)
    return bool(allowed) and all(not unresolved(v) or k in allowed and nominal_paths(world,v) for k,v in roles.items())


def owned_nominal_tree(world,node,text,tokens):
    """Retain an entirely open descriptive tree only with exact leaf spans.

    The existing full native decoder must have constructed it; this function
    never manufactures a relation or uses a query as evidence.
    """
    if not isinstance(node,Atom) or not world.seed['frames'].get(node.predicate,{}).get('describe_nested'):return False
    if not nominal_paths(world,node):return False
    holes=[a for a in atoms(node) if is_pending(a)]
    if not holes or not any(a.predicate=='restricted' for a in atoms(node)):return False
    spans={(t.start,t.end) for t in tokens}
    for h in holes:
        r=dict(h.roles);a,b=r.get('start'),r.get('end')
        if not isinstance(a,Number) or not isinstance(b,Number):return False
        start,end=int(a.value),int(b.value)
        if not 0<=start<end<=len(text) or text[start:end]!=r.get('surface'):return False
        if start not in {x for x,_ in spans} or end not in {y for _,y in spans}:return False
    return True


class ConceptFrontier:
    def __init__(self,world,groups,blocked,*,limit,continuous):
        self.world=world;self.groups=groups;self.evidence=independent_taxonomy(world,groups,blocked)
        self.continuous=continuous and not blocked and all(groups) and len(self.evidence)<=64
        self.evidence=self.evidence[:64];self.limit=limit;self.exhausted=False
        self.views={};self.cache={};self.dependencies={};self.attempted=0
        # Open but explicit negative taxonomy is a blocker, not a premise.
        # It must not be discarded just because its own closure is pending.
        self.open_negatives=[]
        for i,g in enumerate(groups):
            if i in blocked:continue
            for c in g:
                if c.occurrence or c.scope_open or not c.lexical or c.bindings or c.context_paths:continue
                if not c.deferred or unresolved(c.node):continue
                tokens=Grounder(world).tokens(c.source)
                if not tokens or set(c.selected)!={(t.start,t.end) for t in tokens}:continue
                for n in positive(c.node):
                    if not isinstance(n,Form) or n.op!='not':continue
                    base=n.args[0]
                    if not isinstance(base,Atom) or base.predicate!='isa':continue
                    r=dict(base.roles)
                    if set(r)=={'subject','kind'} and all(isinstance(v,Ref) and v.sort=='kind' for v in r.values()):
                        self.open_negatives.append((i,r['subject'],r['kind']))

    def evidence_view(self,unit):
        # Exclude the entire owning source unit to prevent self-licensing.
        sources=tuple((i,n) for i,n in self.evidence if i!=unit)
        if sources not in self.views:
            view=self.world.fork();traces={}
            for i,node in sources:
                try:
                    trial=view.fork();trial.step+=1;trial.input_id=f'hypothetical:concept-evidence:{i}'
                    trial.interpretation_refs.clear();trial.holes.clear();before=set(trial.traces)
                    trial.admit(node,self.groups[i][0].source)
                    traces.update({tr:i for tr in set(trial.traces)-before});view=trial
                except (Gap,WorkLimit,ValueError,TypeError,KeyError):continue
            self.views[sources]=(view,traces)
        return self.views[sources]

    def resolve(self,unit,pending):
        key=unit,pending
        if key in self.cache:return self.cache[key]
        if self.attempted>=self.limit:
            self.exhausted=True
            return dict(pending.roles)['identity'],False,False
        self.attempted+=1
        r=dict(pending.roles);identity=r['identity'];head=r['head'];expected=r['expected']
        spec=shape(self.world.seed,identity.name)
        view,traces=self.evidence_view(unit)
        state,proof=kind_evidence(view,identity,head.name,view.step)
        # Require a native proof with independent source ownership. Do not
        # close a lexical dependency via an inferred role expectation alone.
        owners=sorted({traces[t] for t in proof if t in traces})
        compatible=view.compatibility(identity,expected.name)
        known={identity.name,*[v.name for v in view.type_paths(identity)]}
        conflict=any(a in known and b in known for a,b in view.seed['disjoint'])
        # A possibly contradictory source can withhold closure, but cannot
        # be promoted to a negative assertion or eliminate an alternative.
        blockers=sorted({i for i,sub,parent in self.open_negatives if i!=unit and sub.name in known and parent.name in known})
        closed=bool(self.continuous and spec and not spec['blocked'] and state is True and owners and compatible is not False and not conflict and not blockers)
        # A known conflicting role invalidates even the opaque projection.
        usable=compatible is not False
        self.dependencies[key]={'unit':unit,'identity':encode(identity),'head':encode(head),'expected':encode(expected),
            'operand':encode(pending),'status':'grounded_head' if closed else 'open_head' if usable else 'incompatible_role',
            'evidence_units':owners if closed else [],**({'blocking_units':blockers} if blockers else {})}
        self.cache[key]=(identity,closed,usable)
        return self.cache[key]

    def rewrite(self,unit,node,*,opaque=False):
        """Resolve nominal leaves in their native owner, without lifting scope.

        An unresolved sibling is not permission to drop a restrictor. Only
        declarative relation operands, positive conjunctions and native
        description/member contracts are traversed. A repaired child stays in
        the original role; all outer constraints are rechecked in the same
        independent evidence view.
        """
        if isinstance(node,Form) and node.op=='and':
            children=[self.rewrite(unit,c,opaque=opaque) for c in node.args]
            return Form('and',tuple(c for c,_ in children)),any(o for _,o in children)
        if isinstance(node,Atom) and node.predicate=='qualified':
            r=dict(node.roles)
            if set(r)=={'content','occurrence'} and r['occurrence'] is False:
                child,open_=self.rewrite(unit,r['content'],opaque=opaque)
                return atom('qualified',content=child,occurrence=False),open_
        def visit(value):
            if is_pending(value):
                if pending_compatibility(value,'entity') is False:return value,True,False
                identity,closed,usable=self.resolve(unit,value)
                return (identity if usable and (closed or opaque) else value),not closed,usable
            if not unresolved(value):return value,False,True
            if isinstance(value,Form) and value.op=='and':
                children=[visit(c) for c in value.args]
                return Form('and',tuple(c for c,_,_ in children)),any(o for _,o,_ in children),all(ok for _,_,ok in children)
            if not isinstance(value,Atom):return value,True,True
            roles=dict(value.roles)
            if value.predicate=='qualified':
                if set(roles)=={'content','occurrence'} and roles['occurrence'] is False:
                    child,open_,usable=visit(roles['content'])
                    return atom('qualified',content=child,occurrence=False),open_,usable
                return value,True,True
            if value.predicate not in self.world.seed['frames'] and value.predicate not in self.world.seed.get('relations',{}):return value,True,True
            if not nominal_paths(self.world,value):return value,True,True
            children={k:visit(v) for k,v in roles.items()}
            if not all(ok for _,_,ok in children.values()):return value,True,False
            return atom(value.predicate,**{k:v for k,(v,_,_) in children.items()}),any(o for _,o,_ in children.values()),True
        candidate,open_,usable=visit(node)
        if candidate==node:return node,open_
        if not usable or free_vars(candidate) or not constraints(self.evidence_view(unit)[0],candidate):return node,True
        return candidate,open_

    def annotate(self,node,tokens,selected):
        if isinstance(node,Form) and node.op=='and':
            return Form('and',tuple(self.annotate(c,tokens,selected) for c in node.args))
        if not isinstance(node,Atom):return node
        roles=dict(node.roles)
        if node.predicate=='qualified' and set(roles)=={'content','occurrence'} and roles['occurrence'] is False:
            return atom('qualified',content=self.annotate(roles['content'],tokens,selected),occurrence=False)
        spec=nominal_roles(self.world,node)
        if not spec:return node
        low=[str(t).casefold() for t in tokens]
        for role,value in node.roles:
            if role not in spec:continue
            if isinstance(value,(Atom,Form)) and not is_pending(value):
                roles[role]=self.annotate(value,tokens,selected)
                continue
            if not isinstance(value,Ref) or value.sort!='kind' or ' ' not in value.name or spec[role]=='meaning':continue
            words=value.name.split();matches=[i for i in range(len(low)-len(words)+1) if low[i:i+len(words)]==words]
            if len(matches)!=1:continue
            span=tokens[matches[0]:matches[0]+len(words)]
            if any((t.start,t.end) not in selected for t in span):continue
            hole=pending(self.world,value.name,span,spec[role])
            if hole is not None:roles[role]=hole
        return atom(node.predicate,**roles)

    def choice(self,unit,c):
        if c.occurrence or c.scope_open or not c.lexical:return c
        if c.sense in {'native_spatial_composition','native_spatial_binder'} and c.deferred and not c.bindings and self.continuous:
            # Resolve typed spatial roles using independent source taxonomy.
            # A direct positive class restriction in this same source is also
            # owned evidence. Never infer its class from the spatial role.
            from .relational import description_report
            tokens=Grounder(self.world).tokens(c.source)
            if set(c.selected)=={(t.start,t.end) for t in tokens}:
                try:
                    view,owners=self.evidence_view(unit);trial=view.fork()
                    trial.step+=1;trial.input_id=f'hypothetical:spatial-classification:{unit}'
                    for n in positive(c.node):
                        if isinstance(n,Atom) and n.predicate=='isa':trial.admit(n,c.source)
                    state,proof,_=description_report(trial,c.node)
                    # Discourse participants without identities are not bound by
                    # type proofs. A source with residual scope stays open.
                    if state is True and not unresolved(c.node) and not any(isinstance(v,Ref) and v.name.startswith('@discourse:') for a in atoms(c.node) for _,v in a.roles):
                        return replace(c,deferred=())
                except (Gap,WorkLimit,ValueError,TypeError,KeyError):pass
        tokens=Grounder(self.world).tokens(c.source)
        annotated=self.annotate(c.node,tokens,set(c.selected))
        node,open_=self.rewrite(unit,annotated)
        if node==c.node:return c
        # Deferred spans from the native full-source decoder can be discharged
        # only if every token was selected and all semantic holes are closed.
        fully_owned=c.sense!="context_source_composition" and set(c.selected)=={(t.start,t.end) for t in tokens}
        return replace(c,node=node,deferred=() if fully_owned and not open_ and not unresolved(node) else c.deferred)
