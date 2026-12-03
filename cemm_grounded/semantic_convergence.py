"""Native proof convergence over descriptive alternatives, not a parser.

No type is supplied by spelling, role expectations, a preferred path, or a
benchmark query. Independent type evidence can eliminate a conflicting binding;
otherwise every alternative contributes to the proof intersection. Only
positive taxonomy is projected from explicit disjunctions. No source admission.
"""
from itertools import product
from .model import Atom, Form, Ref, atom, encode, decode
from .concept_frontier import positive
from .reasoning import WorkLimit, free_vars, semantic_key
from .relational import kind_evidence
from .world import Gap
from .language import unresolved, Grounder

ERRORS=(Gap,WorkLimit,ValueError,TypeError,KeyError)


def _isa(n):
    base=n.args[0] if isinstance(n,Form) and n.op=='not' else n
    if not isinstance(base,Atom) or base.predicate!='isa':return None
    r=dict(base.roles)
    if set(r)=={'subject','kind'} and isinstance(r['subject'],Ref) and r['subject'].sort in {'kind','entity'} and isinstance(r['kind'],Ref) and r['kind'].sort=='kind':return r['subject'],r['kind']
    return None


def _branches(n,cap):
    """Positive Boolean structure; do not open a report, rule or modality."""
    if isinstance(n,Atom) and n.predicate=='qualified':
        r=dict(n.roles)
        if set(r)=={'content','occurrence'} and r['occurrence'] is False:return _branches(r['content'],cap)
    if isinstance(n,Form) and n.op in {'and','or'}:
        branches=[_branches(x,cap) for x in n.args]
        if n.op=='or':
            count=sum(len(b) for b in branches)
            if count>cap:raise WorkLimit()
            return [p for b in branches for p in b]
        count=1
        for b in branches:
            count*=len(b)
            if count>cap:raise WorkLimit()
        return [tuple(dict.fromkeys(p for child in combo for p in child)) for combo in product(*branches)]
    return [(n,)] if _isa(n) else [()]


def _conflicted(view,ref):
    known={ref.name,*[r.name for r in view.type_paths(ref)]}
    if any(a in known and b in known for a,b in view.seed['disjoint']):return True
    for _,n,_ in view.assertions:
        if not isinstance(n,Form) or n.op!='not' or not _isa(n):continue
        sub,parent=_isa(n)
        if sub.name in known and parent.name in known:return True
    return False


def compose_scoped_fragment(world,text,group,inventory,*,limit):
    """Join a fully owned matrix to the existing native causal composer.

    Only positive classification matrices with a single causal boundary are
    supported. The cause stays in the native tree, and no causal fact is
    projected. A failed alternative prevents promotion of the entire set.
    """
    from .meaning_graph import Choice
    from .composition import compose
    from .external_learning import _source_context
    from .language import BE,PRONOUN
    from .meaning_search import SCOPE
    from .situations import grounded_subtrees
    if group or inventory.get('exhausted') or world.chronological or limit<1 or text.rstrip().endswith(('?','!')):return group
    ts=Grounder(world).tokens(text);low=[str(t).casefold() for t in ts]
    if low.count('because')!=1:return group
    cut=low.index('because')
    if cut<3 or cut>=len(ts)-1:return group
    blocked=(SCOPE-{'because'})|set(world.seed['modal_forms'])|{'or','not','never','but','unless','if','although','though','only','except','then','?','!',';',',','"','“','”','(',')'}
    if set(low)&blocked:return group
    bs=[i for i in range(cut) if low[i] in BE]
    if len(bs)!=1 or bs[0]<1 or set(low[:bs[0]])&PRONOUN:return group
    selected=tuple((t.start,t.end) for t in ts[:cut]);candidates=[]
    for c in inventory['candidates']:
        if c['origin']!='native_island' or c['bindings'] or tuple(c['island'])!=(ts[0].start,ts[cut-1].end) or set(map(tuple,c['selected']))!=set(selected):continue
        n=decode(c['meaning'])
        if not isinstance(n,Atom) or not _isa(n):return group
        if n not in candidates:candidates.append(n)
    if not candidates or len(candidates)>min(limit,4):return group
    promoted=[]
    try:
        for matrix in candidates:
            ref,_=_isa(matrix);view=_source_context(world);g=Grounder(view)
            if ref!=Ref(g.kind(ts[:bs[0]],allow_label=True),'kind'):return group
            before=(view.entities.copy(),view.claims.copy(),view.history.copy(),list(view.events))
            r=compose(g,ts[bs[0]:],text,anchor=ref)
            if r is None:return group
            n,occ=r
            if occ or not isinstance(n,Form) or n.op!='because' or not unresolved(n) or free_vars(n):return group
            if before!=(view.entities,view.claims,view.history,view.events):return group
            roots=[p for child,o in grounded_subtrees(n) if not o for p in positive(child)]
            if roots!=[matrix]:return group
            promoted.append(Choice(n,False,3.+len(selected)*.55,True,text,selected,((ts[cut].start,ts[-1].end),),False,'native_scoped_fragment',anchors=(ref,)))
    except ERRORS:return group
    inventory['scoped_composition']={'status':'native_matrix_supported','checks':len(promoted),'matrix_roots':[encode(n) for n in candidates],'scope':'because','cause':'unresolved','committed':False}
    return tuple(promoted)


class SemanticConvergence:
    def __init__(self,concepts,*,limit):
        self.concepts=concepts;self.limit=limit;self.checks=0;self.exhausted=False;self.receipts=[]

    def charge(self):
        if self.checks>=self.limit:self.exhausted=True;raise WorkLimit()
        self.checks+=1

    def proof(self,view,q):
        self.charge();a=view.ask(q)
        if a['status']!='supported' or not a['proof_verified']:return None
        return {'query':encode(q),'proof_verified':True,'projection':a['projection']}

    def _kind(self,view,ref,expected):
        """Only independently proved positive taxonomy can rule out a role.

        A disjoint edge is insufficient when the evidence itself conflicts.
        Unknown types, role expectations, and unsupported negation do not prune.
        """
        self.charge();paths=view.type_paths(ref)
        if _conflicted(view,ref):return None
        target=Ref(expected,'kind');wanted={expected,*[r.name for r in view.type_paths(target)]}
        state,trace=kind_evidence(view,ref,expected,view.step)
        if state is True:
            witness=self.proof(view,atom('isa',subject=ref,kind=target))
            return (True,trace,witness) if witness else None
        if state is not False:return None
        # Find a proved incompatible positive category; native compatibility
        # provides the disjointness contract, not a guessed negated claim.
        for other,trace in paths.items():
            if not any((other.name==a and b in wanted) or (other.name==b and a in wanted) for a,b in view.seed['disjoint']):continue
            if kind_evidence(view,ref,other.name,view.step)[0] is not True:continue
            witness=self.proof(view,atom('isa',subject=ref,kind=other))
            if witness:return False,trace,witness
        return None

    def review(self,unit,choices):
        # A missing prior source unit or an unowned antecedent may conceal an
        # alternative reference. Do not promote a detached interpretation.
        if len(choices)<2 or not self.concepts.continuous or any(c.occurrence or c.scope_open or not c.lexical or c.deferred or unresolved(c.node) or free_vars(c.node) for c in choices):return choices,[]
        if any(c.bindings for c in choices) and any(not g or any(c.deferred or c.scope_open or not c.lexical or unresolved(c.node) or c.occurrence for c in g) for g in self.concepts.groups[:unit]):return choices,[]
        try:
            view,owners=self.concepts.evidence_view(unit);survivors=[];rejected=[]
            for c in choices:
                self.charge();requirements=[]
                for pronoun,ref in c.bindings:
                    if pronoun in {'it','he','she','him','her'}:
                        requirements.append((ref,'person' if pronoun=='it' else 'living thing',pronoun!='it','reference'))
                for n in positive(c.node):
                    if not isinstance(n,Atom):continue
                    spec=view.seed['frames'].get(n.predicate)
                    if not spec:continue
                    from .transitions import role_types
                    for role,k in role_types(spec).items():
                        ref=dict(n.roles).get(role)
                        if isinstance(ref,Ref) and k not in {'entity','meaning','quantity','reference'} and not k.startswith(('sort:','quantity:')):requirements.append((ref,k,True,role))
                why=[]
                for ref,k,required,role in dict.fromkeys(requirements):
                    if _conflicted(view,ref):
                        self.receipts.append({'unit':unit,'kind':'late_role_constraints','status':'disputed_evidence','ref':encode(ref)})
                        return choices,[]
                    result=self._kind(view,ref,k)
                    if result is None or result[0] is required:continue
                    _,traces,witness=result;units=sorted({owners[t] for t in traces if t in owners})
                    # This is retrospective convergence, not a replacement
                    # for graph's initial compatibility checks. Require later
                    # independently owned evidence in the eliminating proof.
                    if any(i>unit for i in units):why.append({'role':role,'ref':encode(ref),'expected':k,'required':required,'evidence_units':units,**witness})
                if why:rejected.append({'meaning':encode(c.node),'bindings':[(p,encode(r)) for p,r in c.bindings],'because':why})
                else:survivors.append(c)
            if rejected:
                self.receipts.append({'unit':unit,'kind':'late_role_constraints','status':'converged' if survivors else 'all_conflict','rejected':rejected,'surviving':len(survivors)})
            return survivors,rejected
        except ERRORS:return choices,[]

    def common_types(self,unit,choices,common):
        if not choices or any(c.occurrence or c.scope_open or not c.lexical for c in choices):return {}
        if len(choices)==1 and not any(isinstance(n,Form) and n.op=='or' for n in positive(choices[0].node)):return {}
        # Type proofs must come from each branch's own source meaning. No
        # alternative is admitted into the common world to help another.
        try:
            branch_nodes=[]
            for c in choices:
                self.charge();branch_nodes.extend(_branches(c.node,16))
                if len(branch_nodes)>16:raise WorkLimit()
            branch_nodes=list(dict.fromkeys(branch_nodes))
            if len(branch_nodes)<2 or any(not b for b in branch_nodes):return {}
            view,_=self.concepts.evidence_view(unit);branch_views=[];domains=[]
            for roots in branch_nodes:
                self.charge();trial=view.fork();trial.step+=1;trial.input_id=f'hypothetical:convergence:{unit}';trial.interpretation_refs.clear();trial.holes.clear()
                for root in roots:trial.admit(root,choices[0].source)
                subjects={_isa(root)[0] for root in roots if isinstance(root,Atom)}
                if any(_conflicted(trial,s) for s in subjects):return {}
                domain={s:set(trial.type_paths(s)) for s in subjects}
                branch_views.append(trial);domains.append(domain)
            subjects=set.intersection(*(set(d) for d in domains));inferred={};receipts=[]
            for s in sorted(subjects,key=repr):
                parents=set.intersection(*(d[s] for d in domains));parents.discard(Ref('entity','kind'))
                # Only the strongest shared categories are needed. More
                # general conclusions remain available via native reasoning.
                strongest=[p for p in parents if not any(p!=other and p in view.type_paths(other) and other not in view.type_paths(p) for other in parents)]
                for p in sorted(strongest,key=repr):
                    self.charge();q=atom('isa',subject=s,kind=p);key=semantic_key(q)
                    if key in common or self.proof(view,q):continue
                    proofs=[]
                    for trial in branch_views:
                        self.charge()
                        if kind_evidence(trial,s,p.name,trial.step)[0] is not True:break
                        proof=self.proof(trial,q)
                        if not proof:break
                        proofs.append(proof)
                    if len(proofs)!=len(branch_views):continue
                    inferred[key]=q
                    receipts.append({'unit':unit,'kind':'native_type_intersection','status':'supported_in_every_branch','meaning':encode(q),'branches':[{'source_roots':[encode(n) for n in b],**proof} for b,proof in zip(branch_nodes,proofs)]})
            self.receipts.extend(receipts)
            return inferred
        except WorkLimit:self.exhausted=True;return {}
        except ERRORS:return {}

    def fragment_dependencies(self,rows,consensus):
        """Bind a retained head hypothesis to an independent native proof.

        The candidate does not become a new premise: its containing relation
        and required subtype must already be supported independently. Other
        fragment types stay unresolved. Never use a guessed rank or modifier.
        """
        out=[];working=consensus['working_world']
        for row in rows:
            unit=row['index'];inventory=row.get('fragment_evidence',{})
            if inventory.get('exhausted'):continue
            for c in inventory.get('candidates',[]):
                if c['origin']!='open_nominal_head' or not isinstance(c.get('requires'),dict):continue
                result={'unit':unit,'meaning':c['meaning'],'requires':c['requires'],'status':'open'}
                try:
                    q=decode(c['meaning']);req=decode(c['requires']);r=dict(q.roles);rr=dict(req.roles)
                    parent=atom('isa',subject=r['subject'],kind=rr['subject'])
                    source=consensus['units'][unit]
                    if semantic_key(parent) not in {semantic_key(decode(n)) for n in source['common']} or source['status']=='native_admission_withheld':out.append(result);continue
                    view,owners=self.concepts.evidence_view(unit)
                    self.charge();state,traces=kind_evidence(view,rr['subject'],rr['kind'].name,view.step)
                    units=sorted({owners[t] for t in traces if t in owners})
                    if state is True and not _conflicted(view,rr['subject']) and units and self.proof(view,req) and self.proof(working,q):result.update(status='native_supported',evidence_units=units)
                except ERRORS:pass
                out.append(result)
        return out
