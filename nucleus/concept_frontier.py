"""Progressive nominal grounding on a disposable descriptive frontier.

The native pending operand remains the source of identity and role constraints.
An opaque identity is usable in a working root; a distinct, closed source unit
must license its head before that dependency can close. No spelling-derived
subtype facts or persistent lessons are created here.
"""
from dataclasses import replace
from .model import Atom, Form, Ref, atom, encode
from .grounding import atoms, constraints
from .language import unresolved, Grounder
from .nominals import is_pending, shape, pending_compatibility, pending
from .relational import kind_evidence
from .reasoning import free_vars, WorkLimit
from .world import Gap


def positive(node):
    from .situations import descriptive_components
    yield from descriptive_components(node)


def independent_taxonomy(world,groups,blocked,*,native_unification=False):
    """Only unanimously identical, fully owned, reference-independent roots.
    Do not use a repaired root as evidence for another repair.
    """
    evidence=[]
    for i,group in enumerate(groups):
        if i in blocked or not group or any(c.occurrence or c.scope_open or not c.lexical or c.bindings or free_vars(c.node) for c in group):continue
        # Explicitly source-owned causal matrices are independently asserted
        # even when the explanation is unresolved. Never promote arbitrary
        # incomplete prefix or derived nominal hypotheses to evidence.
        def eligible(c):
            if not c.deferred and not unresolved(c.node):return True
            # Alternative providers agree that the only deferred source
            # intervals belong to the competing operands. The common factive
            # matrix is independently owned even though the role is open.
            if native_unification and c.operand_spans and set(c.deferred)==set(c.operand_spans) and not unresolved(c.node):
                ts=Grounder(world).tokens(c.source)
                if set(c.selected)=={(t.start,t.end) for t in ts}:return True
            return (native_unification and c.sense=='native_scoped_fragment'
                    and isinstance(c.node,Form) and c.node.op=='because')
        if any(not eligible(c) for c in group):continue
        from .situations import descriptive_components
        roots=[{n for n in descriptive_components(c.node,links=native_unification) if not unresolved(n)} for c in group]
        for node in sorted(set.intersection(*roots),key=repr):
            base=node.args[0] if isinstance(node,Form) and node.op=='not' else node
            if not isinstance(base,Atom) or base.predicate!='isa':continue
            r=dict(base.roles)
            if set(r)=={'subject','kind'} and all(isinstance(v,Ref) and v.sort=='kind' for v in r.values()):
                evidence.append((i,node))
    return evidence


class ConceptFrontier:
    def __init__(self,world,groups,blocked,*,limit,continuous,native_unification=False,evidence_context=None):
        self.world=world;self.groups=groups;self.native_unification=native_unification;self.evidence_context=evidence_context;self.evidence=independent_taxonomy(world,groups,blocked,native_unification=native_unification)
        self.continuous=continuous and not blocked and all(groups) and len(self.evidence)<=64
        self.evidence=self.evidence[:64];self.limit=limit;self.exhausted=False
        self.views={};self.cache={};self.dependencies={};self.attempted=0

    def evidence_view(self,unit):
        # Exclude the entire owning source unit to prevent self-licensing.
        sources=tuple((i,n) for i,n in self.evidence if i!=unit)
        if sources not in self.views and self.evidence_context is not None:
            entries={}
            for i,node in sources:entries.setdefault(i,[]).append(node)
            view,traces,_=self.evidence_context.view((i,self.groups[i][0].source,tuple(nodes)) for i,nodes in entries.items())
            self.views[sources]=(view,traces)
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
        if self.evidence_context is not None:
            # Reuse the nucleus's existing native nominal settlement. Its
            # proof can include a compositional subtype specialization as
            # well as a directly attested type edge. Independent ownership
            # and role compatibility are still required below.
            from .concepts import settle_nominals
            settled,native_proof,_=settle_nominals(view,pending,view.kind_edges(),view.step)
            if settled==identity and native_proof:state,proof=True,native_proof
        # Require a native proof with independent source ownership. Do not
        # close a lexical dependency via an inferred role expectation alone.
        owners=sorted({traces[t] for t in proof if t in traces})
        compatible=view.compatibility(identity,expected.name)
        known={identity.name,*[v.name for v in view.type_paths(identity)]}
        conflict=any(a in known and b in known for a,b in view.seed['disjoint'])
        # An explicit negative in an otherwise incomplete but unanimously
        # source-owned description must be allowed to veto closure, not
        # ignored merely because its positive counterpart is independently
        # usable. It is not positive type evidence.
        if self.native_unification:
            for i,g in enumerate(self.groups):
                if i==unit or not g or any(c.occurrence or c.scope_open or not c.lexical or c.bindings for c in g):continue
                if all(Form('not',(atom('isa',subject=identity,kind=head),)) in set(positive(c.node)) for c in g):conflict=True
        closed=bool(self.continuous and spec and not spec['blocked'] and state is True and owners and compatible is not False and not conflict)
        # A known conflicting role invalidates even the opaque projection.
        usable=compatible is not False
        self.dependencies[key]={'unit':unit,'identity':encode(identity),'head':encode(head),'expected':encode(expected),
            'operand':encode(pending),'status':'grounded_head' if closed else 'open_head' if usable else 'incompatible_role',
            'evidence_units':owners if closed else []}
        self.cache[key]=(identity,closed,usable)
        return self.cache[key]

    def rewrite(self,unit,node,*,opaque=False):
        """Only positive, direct nominal operands; retain scoped meanings intact.
        Return a meaning and whether it still contains a nominal dependency.
        """
        if isinstance(node,Form) and (node.op=='and' or self.evidence_context is not None and node.op in {'contrast','because','means','after','before','purpose'}):
            children=[self.rewrite(unit,c,opaque=opaque and (node.op=='and' or node.op=='contrast')) for i,c in enumerate(node.args)]
            return Form(node.op,tuple(c for c,_ in children),node.var,node.domain),any(o for _,o in children)
        if isinstance(node,Atom) and node.predicate=='qualified':
            r=dict(node.roles)
            if set(r)=={'content','occurrence'} and r['occurrence'] is False:
                child,open_=self.rewrite(unit,r['content'],opaque=opaque)
                return atom('qualified',content=child,occurrence=False),open_
        if not isinstance(node,Atom) or node.predicate not in self.world.seed['frames'] and node.predicate not in self.world.seed.get('relations',{}):return node,unresolved(node)
        if self.evidence_context is not None:
            # A typed, meaning-valued operand may contain another native
            # frame. Rewrite it in place, never extract its content as fact.
            # Only independently closed identities may cross that boundary.
            spec=self.world.seed['frames'].get(node.predicate) or self.world.seed.get('relations',{}).get(node.predicate,{})
            roles=dict(node.roles)
            for role,expected in spec.get('roles',{}).items():
                v=roles.get(role)
                if expected=='meaning' and isinstance(v,(Atom,Form)) and node.predicate not in {'say','report','think','believe','notice'}:
                    roles[role]=self.rewrite(unit,v,opaque=False)[0]
            candidate=atom(node.predicate,**roles)
            if candidate!=node and constraints(self.evidence_view(unit)[0],candidate):node=candidate
        if not any(is_pending(v) for _,v in node.roles):return node,unresolved(node)
        # The original source-owned frame must have only nominal holes. Never
        # erase nested open scopes or turn an unfinished proposition into fact.
        if any(unresolved(v) for _,v in node.roles if not is_pending(v)):return node,True
        roles={};open_=False
        for k,v in node.roles:
            if is_pending(v):
                if pending_compatibility(v,'entity') is False:return node,True
                identity,closed,usable=self.resolve(unit,v)
                if not usable:return node,True
                open_|=not closed
                v=identity if closed or opaque else v
            roles[k]=v
        candidate=atom(node.predicate,**roles)
        if free_vars(candidate) or not constraints(self.evidence_view(unit)[0],candidate):return node,True
        return candidate,open_

    def annotate(self,node,tokens,selected):
        if isinstance(node,Form) and (node.op=='and' or self.evidence_context is not None and node.op in {'contrast','because','means','after','before','purpose'}):
            return Form(node.op,tuple(self.annotate(c,tokens,selected) for c in node.args),node.var,node.domain)
        if not isinstance(node,Atom):return node
        roles=dict(node.roles)
        if node.predicate=='qualified' and set(roles)=={'content','occurrence'} and roles['occurrence'] is False:
            return atom('qualified',content=self.annotate(roles['content'],tokens,selected),occurrence=False)
        spec=self.world.seed['frames'].get(node.predicate)
        if self.evidence_context is not None:
            spec=spec or self.world.seed.get('relations',{}).get(node.predicate)
            if spec and node.predicate not in {'say','report','think','believe','notice'}:
                for role,expected in spec.get('roles',{}).items():
                    if expected=='meaning' and isinstance(roles.get(role),(Atom,Form)):roles[role]=self.annotate(roles[role],tokens,selected)
        if not spec:return node
        low=[str(t).casefold() for t in tokens]
        for role,value in node.roles:
            if self.evidence_context is not None and node.predicate not in self.world.seed['frames']:continue
            if not isinstance(value,Ref) or value.sort!='kind' or ' ' not in value.name or role not in spec['roles']:continue
            words=value.name.split();matches=[i for i in range(len(low)-len(words)+1) if low[i:i+len(words)]==words]
            if len(matches)!=1:continue
            span=tokens[matches[0]:matches[0]+len(words)]
            if any((t.start,t.end) not in selected for t in span):continue
            hole=pending(self.world,value.name,span,spec['roles'][role])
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
        selected=c.selected
        if self.evidence_context is not None and not fully_owned and not open_ and not unresolved(node) and c.sense=='native_scoped_fragment' and len(c.anchors)==1:
            # The earlier bridge owned only the matrix while the source
            # explanation was incomplete. Reuse the very same native
            # composer on the independent evidence snapshot; equality of
            # the full native tree, not token count alone, licenses closure.
            from .composition import compose
            from .external_learning import _source_context
            from .language import BE
            from .reasoning import semantic_key
            try:
                cuts=[i for i,t in enumerate(tokens) if str(t).casefold() in BE and (t.start,t.end) in c.selected]
                if len(cuts)==1:
                    view,_=self.evidence_view(unit);trial=_source_context(view);g=Grounder(trial)
                    before=(trial.entities.copy(),trial.claims.copy(),trial.history.copy(),list(trial.events))
                    result=compose(g,tokens[cuts[0]:],c.source,anchor=c.anchors[0])
                    if result and not result[1] and not unresolved(result[0]) and not free_vars(result[0]) and constraints(trial,result[0]) and semantic_key(result[0])==semantic_key(node) and before==(trial.entities,trial.claims,trial.history,trial.events):
                        fully_owned=True;selected=tuple((t.start,t.end) for t in tokens)
            except (Gap,WorkLimit,ValueError,TypeError,KeyError):pass
        return replace(c,node=node,selected=selected,deferred=() if fully_owned and not open_ and not unresolved(node) else c.deferred)
