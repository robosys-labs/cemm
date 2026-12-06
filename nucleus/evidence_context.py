"""Episode-local, source-owned native evidence snapshots.

Consumers request the same materialized prefix with a policy-specific set of
roots. No hypothetical alternative, query, or derived role expectation enters
this ledger. Excluding the owning source prevents self-licensing; a changed
source prefix cannot hit an old cache key. Views are read-only to consumers
(fork before admission). This is not persistent knowledge acquisition.
"""
from collections import OrderedDict
from .world import Gap
from .reasoning import WorkLimit

ERRORS=(Gap,WorkLimit,ValueError,TypeError,KeyError)

class EvidenceContext:
    def __init__(self,world,*,capacity=48):
        self.world=world;self.capacity=capacity;self.views=OrderedDict()
        self.empty=(world.fork(),{},())
        self.forks=0;self.hits=0;self.requests=0;self.failures=0

    def view(self,entries):
        """Entries are (source index, exact source text, tuple of native roots).

        Cache the longest exact prefix. No admission from a different policy,
        source owner, or earlier version of a changed source can be reused.
        """
        key=tuple(entries);self.requests+=1
        if not key:return self.empty
        end=len(key)
        while end and key[:end] not in self.views:end-=1
        if end:
            view,traces,owners=self.views[key[:end]];self.views.move_to_end(key[:end]);self.hits+=1
        else:view,traces,owners=self.empty
        for pos in range(end,len(key)):
            i,text,roots=key[pos];prefix=key[:pos+1]
            try:
                trial=view.fork();self.forks+=1;trial.step+=1
                trial.input_id=f'hypothetical:shared-evidence:{i}'
                trial.interpretation_refs.clear();trial.holes.clear();before=set(trial.traces)
                for root in roots:trial.admit(root,text)
                if trial.entities!=view.entities or trial.history!=view.history or trial.events!=view.events:
                    raise Gap('shared_evidence_not_descriptive')
                traces={**traces,**{t:i for t in set(trial.traces)-before}}
                view=trial;owners=(*owners,i)
            except ERRORS:self.failures+=1
            self.views[prefix]=(view,traces,owners)
            while len(self.views)>self.capacity:self.views.popitem(last=False)
        return view,traces,owners

    def stats(self):
        return {'requests':self.requests,'snapshot_forks':self.forks,'prefix_hits':self.hits,
                'failed_admissions':self.failures,'cached_snapshots':len(self.views)}


class PathTypes:
    """Read-only type overlay for a single speculative graph path.

    Reuse World compatibility and the native recursive constraint walker;
    never treat a path-local edge as independently verified evidence. All
    other reads (including time and state) still refer to the immutable base.
    """
    from .world import World
    ancestors=World.ancestors
    compatibility=World.compatibility

    def __init__(self,world,base_graph,typing):
        self.world=world;self.graph=dict(base_graph);self.paths={}
        for sub,parent in typing:
            self.graph[sub]=[*self.graph.get(sub,()),(parent,'hypothetical:path-type')]

    def __getattr__(self,name):return getattr(self.world,name)

    def kind_edges(self,at=None):
        return self.graph if at is None or at==self.world.step else self.world.kind_edges(at)

    def type_paths(self,subject,at=None,graph=None):
        if graph is not None and graph is not self.graph:return self.world.type_paths(subject,at,graph)
        if at is not None and at!=self.world.step:return self.world.type_paths(subject,at,graph)
        if subject not in self.paths:self.paths[subject]=self.world.type_paths(subject,self.world.step,self.graph)
        return self.paths[subject]


class ConditionalContext:
    """Read-only, episode-local native computation under source-owned alternatives.

    A branch is a set of descriptive premises, not a learned world. Reuse the
    shared working snapshot and existing native proof engine. Never assert
    a branch into consensus, combine exclusive branches, or execute effects.
    The caller can query arbitrary native propositions, not just candidates.
    """
    def __init__(self,base,working,groups,graph,rows,consensus,*,limit=32,contextual_activation=False,spreading_activation=False,operand_activation=False,learned_rules=(),addressed_operands=False):
        from .model import atom, decode, encode
        from .grounding import atoms
        from .language import unresolved
        from .reasoning import free_vars,semantic_key
        from .situations import grounded_subtrees
        from .meaning_graph import mention_refs
        self.base=base;self.working=working;self.limit=min(32,limit);self.addressed_operands=addressed_operands
        self.branches=[];self.exhausted=False;self._views={};self.failures=[];self._premise_checks={};self.activation=[];self.activation_work=0
        self.factor_stats={'bundles':0,'members':0,'disputed_members':0,'projected_branches':0};self._factor_branches=set()
        if base.chronological:return
        if operand_activation and any(r.get('graph_diagnostics',{}).get('native_operand_exploration_incomplete') for r in rows):self.exhausted=True
        blocked={r['index'] for r in rows if r['graph_exhausted']}
        blocked.update(r['unit'] for r in consensus['units'] if r['status'] in {'type_conflict','native_admission_withheld'})
        common={semantic_key(decode(n)) for r in consensus['units'] if r['status']!='native_admission_withheld' for n in r['common']}
        preferred=consensus.get('preferred_joint_interpretation',{})
        favored=tuple(semantic_key(decode(n)) for n in preferred.get('choices',())) if preferred.get('status')=='preferred_hypothesis' else ()
        def safe(n):
            return not unresolved(n) and not free_vars(n) and not any(a.predicate=='qualified' and dict(a.roles).get('occurrence') for a in atoms(n))
        def entry(i,n,reason,spans,requires=None):
            return {'unit':i,'source':rows[i]['text'],'meaning':n,'reason':reason,'spans':tuple(map(tuple,spans)),'requires':requires}
        def add(entries,preference=False):
            entries=tuple(e for e in entries if semantic_key(e['meaning']) not in common and safe(e['meaning']))
            if not entries:return
            key=tuple((e['unit'],e['meaning'],e['reason'],e['spans'],e['requires'],repr(e.get('activation_basis',())),repr(e.get('learning_basis',())),tuple(e.get('source_address',()))) for e in entries)
            if key in self._keys:return
            if len(self.branches)>=self.limit:self.exhausted=True;return
            self._keys.add(key);self.branches.append((entries,preference));return len(self.branches)-1
        self._keys=set()
        # Do not resurrect a path already rejected by independent native
        # convergence. A rejection receipt identifies the original tree and
        # its bindings; preference alone never prunes alternatives.
        rejected={}
        for receipt in consensus.get('semantic_convergence',()):
            if receipt.get('kind')!='late_role_constraints':continue
            rejected.setdefault(receipt['unit'],[]).extend(receipt.get('rejected',()))
        def choices_for(path,ids):
            if len(path['choices'])!=len(ids):return
            seq=path['choices'];items=[];late_items=[];available=set();parents={};eligible=set();factors=[]
            independent={(x.source_unit,x.node) for j,x in zip(ids,seq) if j not in blocked and not x.occurrence and not x.scope_open and not x.retrospective and (x.lexical or x.sense=="native_reader_evidence")}
            if any(any(decode(r.get('meaning',r.get('node')))==c.node and tuple((p,decode(v)) for p,v in r.get('bindings',()))==c.bindings for r in rejected.get(i,())) for i,c in zip(ids,seq)):return
            for i,c in zip(ids,seq):
                if i in blocked or c.occurrence or c.scope_open:continue
                if c.retrospective:
                    if not set(c.requirements)<=independent:continue
                elif c.requirements and not set(c.requirements)<= {(x.source_unit,x.node) for j,x in zip(ids,seq) if j<i and j in eligible}:continue
                dest=late_items if c.retrospective else items
                nested_head=[] if c.sense=="learned_nested_action" else dest
                if any(ref not in available for _,ref in c.bindings):continue
                available.update(mention_refs(c));eligible.add(i)
                roots=[n for n,occ in grounded_subtrees(c.node) if not occ and safe(n)]
                if operand_activation:
                    # An explicitly retained nominal head can participate in
                    # the same native frame under its open restriction. Do
                    # not assert the head relation, discard the qualifier,
                    # or project through a nonasserting scope.
                    from .model import Atom,Ref
                    from .grounding import constraints
                    from .situations import descriptive_components
                    for n in descriptive_components(c.node):
                        if not isinstance(n,Atom):continue
                        spec=base.seed['frames'].get(n.predicate,{})
                        if not spec.get('stative') or spec.get('effects'):continue
                        roles=dict(n.roles);replacements={}
                        for role in spec.get('concept_roles',()):
                            value=roles.get(role)
                            if not isinstance(value,Atom) or value.predicate!='restricted':continue
                            r=dict(value.roles);head=r.get('subject');hole=r.get('content')
                            if not isinstance(head,Ref) or head.sort!='kind' or not isinstance(hole,Atom) or hole.predicate!='unresolved_fragment':continue
                            if not str(dict(hole.roles).get('reason','')).startswith('native_role_operand_open:'):continue
                            replacements[role]=head
                        if not replacements:continue
                        q=atom(n.predicate,**{**roles,**replacements})
                        if safe(q) and constraints(self.working,q):
                            dest.append(entry(i,q,'conditional_owned_operand_head',c.deferred,n))
                # Use the same native conditional-admission path for each
                # recovered operand. A joint assignment contains independent
                # local premises, not one opaque sentence-wide assumption.
                heads=[(h.meaning,h.span,h.fragment,h.learning_basis,h.address) for h in c.operand_hypotheses]
                if c.conditional_head is not None:
                    heads.append((c.conditional_head,None,c.node,c.learning_basis,None))
                for head,span,dependency,basis,address in heads:
                    if not safe(head):continue
                    local=[] if c.factorized else nested_head
                    if c.factorized:
                        self.factor_stats['members']+=1
                        # A disputed local hypothesis does not invalidate the
                        # other addresses of the same exact-path bundle.
                        if head not in self._premise_checks:self._premise_checks[head]=self.working.ask(head)['status']
                        if self._premise_checks[head] in {'denied','conflict'}:
                            self.factor_stats['disputed_members']+=1;continue
                    from .relational import description_report
                    from .model import Ref
                    state,_,missing=description_report(self.working,head)
                    spans=(span,) if span is not None else c.deferred
                    requirements=[]
                    if state is None:
                        for m in missing:
                            value=decode(m['operand']);expected=m['expected']
                            if m['status']!='unknown' or not isinstance(value,Ref) or value.sort!='kind' or expected not in base.seed['kinds']:break
                            requirements.append(entry(i,atom('isa',subject=value,kind=Ref(expected,'kind')),'hypothetical_native_role_requirement',spans,head))
                        else:
                            if len(requirements)<=8:local.extend(requirements)
                    reason='conditional_native_operand_head' if c.sense=='native_relational_operand_recovery' else 'conditional_learned_nested_action' if c.sense=='learned_nested_action' else 'conditional_learned_operand_head'
                    premise=entry(i,head,reason,spans,dependency)
                    if basis:premise['learning_basis']=tuple({'unit':j,'meaning':encode(root)} for j,root in basis)
                    if address is not None:premise['source_address']=address
                    if state is not False:local.append(premise)
                    if c.factorized and state is not False:factors.append(tuple(local))
                if c.factorized:self.factor_stats['bundles']+=1
                # Native composition, not flattening conditionals/negations.
                from .situations import descriptive_components
                parents[i]={n for root in roots for n in descriptive_components(root,links=True)}
                for n in roots:
                    # A role requirement is not type evidence. For an already
                    # hypothetical, source-owned native relation, however, it
                    # can be an explicit conditional premise. This prevents an
                    # otherwise usable relation from being blocked by the
                    # intrinsic definition of one collection member. Never
                    # add these assumptions to shared or live knowledge.
                    if c.sense=='native_marked_description_activation':
                        from .relational import description_report
                        from .model import Ref,Atom
                        if isinstance(n,Atom) and n.predicate in base.seed['frames']:
                            state,_,missing=description_report(self.working,n)
                            if state is None:
                                requirements=[]
                                for m in missing:
                                    value=decode(m['operand']);expected=m['expected']
                                    if (m['status']!='unknown' or not isinstance(value,Ref) or value.sort!='kind'
                                            or expected not in base.seed['kinds']):break
                                    q=atom('isa',subject=value,kind=Ref(expected,'kind'))
                                    requirements.append(entry(i,q,'hypothetical_native_role_requirement',c.deferred,n))
                                else:
                                    if len(requirements)<=8:dest.extend(requirements)
                    premise=entry(i,n,'retained_native_alternative' if c.lexical else 'unresolved_lexical_sense',c.deferred)
                    if c.learning_basis and c.sense!='learned_nested_action':premise['learning_basis']=tuple({'unit':j,'meaning':encode(root)} for j,root in c.learning_basis)
                    if c.role_reconsideration:
                        premise.update(reason='conditional_learned_role_reconsideration',source_address=c.role_reconsideration.address,requires=c.role_reconsideration.fragment)
                    dest.append(premise)
                if nested_head is not dest:dest.extend(nested_head)
            items.extend(late_items)
            pref=bool(favored and tuple(semantic_key(c.node) for c in seq)==favored)
            if factors:
                # The graph has already checked the exact same-path guards.
                # Native proof can select just the dependencies it uses from
                # the full compatible bundle. Keep each member independently
                # computable as well (e.g. a joint premise may be disputed).
                for factor in factors:
                    index=add([*items,*factor],pref)
                    if index is not None:self.factor_stats['projected_branches']+=1
                items.extend(e for factor in factors for e in factor)
                index=add(items,pref)
                if index is not None:
                    self._factor_branches.add(index);self.factor_stats['projected_branches']+=1
            else:add(items,pref)
            # Generalized IF structures are assumptions on this exact path,
            # not live laws. Let native recursive proof closure reuse them.
            path_roots={(c.source_unit,c.node) for i,c in zip(ids,seq) if i in eligible}
            rules=[]
            for model in learned_rules:
                rule=model.get('rule')
                if rule is None or not set(model.get('source_requirements',()))<=path_roots:continue
                if len(rules)>=16:self.exhausted=True;break
                basis=tuple({'unit':j,'meaning':encode(root)} for j,root in model.get('learning_basis',()))
                if any(b['unit']>=0 for b in basis):
                    unit=max(b['unit'] for b in basis)
                    premise=entry(unit,rule,'provisional_native_rule',(),None)
                else:
                    # Persistent source rules still enter only this branch as
                    # model assumptions, never as a new admitted law.
                    premise={'unit':-1,'source':'Source-derived relational model','meaning':rule,'reason':'provisional_native_rule','spans':(),'requires':None}
                premise['learning_basis']=basis;premise['model']=model['id'];premise['example_traces']=tuple(model['examples'])
                rules.append(premise)
            if rules:add([*items,*rules],False)
            if contextual_activation:
                # Use the same retained native tree and existing proof
                # frontier. No inferred action is inserted into agreement.
                from .situations import descriptive_components,positive_open_attachments,descriptive_addresses
                from .hypotheses import contextual_action_activation
                from .model import Atom,Ref
                for i,c in zip(ids,seq):
                    if i in blocked or c.occurrence or c.scope_open or not (c.deferred or spreading_activation) or spreading_activation and i not in eligible:continue
                    # Only positive conjunctions/exact non-occurrence
                    # qualifications are transparent. Do not unwrap modality,
                    # quantification, negation, alternatives, or causal links.
                    parts=list(descriptive_addresses(c.node)) if addressed_operands else [(None,n) for n in descriptive_components(c.node)]
                    assigned={h.address for h in c.operand_hypotheses}
                    # A second provider cannot propose another sense for an
                    # already assigned source occurrence in the same branch.
                    if addressed_operands and c.conditional_head is not None:
                        # Legacy single-head choices do not expose exact
                        # addresses. They cannot safely mix with a fresh
                        # action hypothesis at this same source.
                        continue
                    holes=list(positive_open_attachments(c.node))
                    # An explicitly open classified-nominal attachment can
                    # own the reduced action, rather than its nearest noun.
                    # Preserve both source-local owners as hypotheses.
                    owners=tuple(dict.fromkeys(dict(h.roles).get('subject') for h in holes
                                 if dict(h.roles).get('reason')=='classified_nominal_attachment'))
                    for address,fragment in parts:
                        if addressed_operands and address in assigned:continue
                        if not isinstance(fragment,Atom) or fragment.predicate!='unresolved_action':continue
                        if spreading_activation:
                            from .native_activation import NativeActivation
                            # All premises belong to this same path. Relevance can
                            # use provisional types, never independent type proof.
                            engine=NativeActivation(self.working,[(e['unit'],e['meaning']) for e in items if e['reason']!='hypothetical_native_role_requirement'],budget=max(0,min(512,limit-self.activation_work)))
                            alternatives=engine.candidates(fragment,owners=owners,unit=i,limit=min(8,self.limit),focus=mention_refs(c))
                            self.activation_work+=engine.work;exhausted=engine.exhausted
                        else:
                            alternatives,exhausted=contextual_action_activation(self.working,fragment,owners=owners,limit=min(16,self.limit))
                        if exhausted:self.exhausted=True
                        for a in alternatives:
                            # Typed relevance alone is not enough to turn an
                            # entirely unknown unmarked verb into a native
                            # proposition. Only an owned marker or previous
                            # matching native frame use supports speculation.
                            if spreading_activation and not a['marker'] and not a['prior_use_units']:
                                receipt={**a,'unit':i,'source':c.source,'fragment':fragment,'reason':'native_role_retrieval_only','spans':c.deferred}
                                if receipt not in self.activation and len(self.activation)<128:self.activation.append(receipt)
                                continue
                            reason='contextual_role_activation' if a['owner']==a['original_owner'] else 'contextual_role_and_owner_activation'
                            premise=entry(i,a['meaning'],reason,c.deferred,fragment)
                            if spreading_activation:
                                premise['activation_units']=a['activation_units'];premise['activation_basis']=a['activation_basis']
                            if addressed_operands:premise['source_address']=address
                            add([*items,premise],False)
                            receipt={**a,'unit':i,'source':c.source,'fragment':fragment,'reason':reason,'spans':c.deferred}
                            if receipt not in self.activation and len(self.activation)<128:self.activation.append(receipt)
            # A nominal-head hypothesis is a conditional premise, not an
            # inference from spelling. Require its original classification
            # in this exact path. Do not put the head into independent evidence.
            for i in ids:
                if i in blocked:continue
                inventory=rows[i].get('fragment_evidence',{})
                if inventory.get('exhausted'):continue
                for f in inventory.get('candidates',()):
                    if f['origin']!='open_nominal_head' or not isinstance(f.get('requires'),dict):continue
                    q=decode(f['meaning']);req=decode(f['requires']);r=dict(q.roles);rr=dict(req.roles)
                    if q.predicate!='isa' or req.predicate!='isa' or r.get('kind')!=rr.get('kind'):continue
                    parent=atom('isa',subject=r['subject'],kind=rr['subject'])
                    if parent not in parents.get(i,set()):continue
                    # Retain the premise so downstream native transitivity,
                    # rather than a handcrafted answer, derives the result.
                    add([*items,entry(i,req,'unresolved_nominal_head',f['selected'],parent)],pref)
            # A fragment owning a positive coordinated classification may be
            # useful even if the complete sentence has no graph choice. It
            # is explicitly conditional on the unresolved modifier scope.
            # Use only an antecedent in this same preceding path, never a
            # referent selected from the union of alternative paths.
            for i,row in enumerate(rows):
                if i in blocked or groups[i]:continue
                prior={r for j,c in zip(ids,seq) if j<i and j not in blocked and not c.scope_open and c.lexical and not c.occurrence for r in mention_refs(c)}
                inventory=row.get('fragment_evidence',{})
                if inventory.get('exhausted'):continue
                for f in inventory.get('candidates',()):
                    if f['origin']!='coordinated_modifier_head' or f.get('requires')!='intersective_modifier_scope':continue
                    bindings=[(p,decode(r)) for p,r in f['bindings']]
                    if not bindings or any(r not in prior for _,r in bindings):continue
                    # Do not use later mentions to bridge an earlier gap.
                    if any(not groups[j] for j in range(i) if j>min((k for k,c in zip(ids,seq) if any(r in mention_refs(c) for _,r in bindings)),default=i)):continue
                    n=decode(f['meaning'])
                    add([*items,entry(i,n,'unresolved_modifier_scope',f['unresolved_spans'])],False)
        ids=[i for i,g in enumerate(groups) if g]
        if not graph['exhausted']:
            for path in graph['ranked']+graph['pending_hypotheses']:
                if len(self.branches)>=self.limit:self.exhausted=True;break
                choices_for(path,ids)
        else:self.exhausted=True
        # Independent source islands must remain computable when global
        # search fails or exhausts. No reference guess across a missing path.
        if not graph['ranked'] and not graph['pending_hypotheses']:
            for i,g in enumerate(groups):
                if i in blocked:continue
                for c in g:
                    if c.bindings:continue
                    choices_for({'choices':(c,)},[i])
        del self._keys

    def describe(self):
        from .model import encode
        return {'branches':[{'id':i,'preferred':pref,'premises':[{**e,'meaning':encode(e['meaning']),'requires':encode(e['requires'])} for e in es]} for i,(es,pref) in enumerate(self.branches)],'exhausted':self.exhausted,'committed':False,'support_verified':False,
                'contextual_activation':encode(self.activation),'activation_work':self.activation_work,'factorization':dict(self.factor_stats)}

    def _view(self,index):
        if index in self._views:return self._views[index]
        view=self.working.fork();owners={}
        try:
            for j,e in enumerate(self.branches[index][0]):
                # A known contradiction vetoes this conditional premise, not
                # unrelated branches. Cache only shared-world checks.
                n=e['meaning']
                # Validate teaching roots before admitting the hypothesis,
                # preventing a generalized rule from proving its own basis.
                for basis in (*e.get('learning_basis',()),*(e.get('activation_basis',()) if self.addressed_operands else ())):
                    from .model import decode
                    a=view.ask(decode(basis['meaning']))
                    if a['status']!='supported' or not a['proof_verified']:raise Gap('conditional_learning_basis_disputed')
                if n not in self._premise_checks:self._premise_checks[n]=self.working.ask(n)['status']
                if self._premise_checks[n] in {'denied','conflict'}:raise Gap('conditional_premise_disputed')
                from .situations import descriptive_components
                from .model import Atom,Ref
                from .relational import kind_evidence
                for part in descriptive_components(n,links=True):
                    if isinstance(part,Atom) and part.predicate=='isa':
                        r=dict(part.roles);sub,parent=r.get('subject'),r.get('kind')
                        if isinstance(sub,Ref) and isinstance(parent,Ref) and kind_evidence(view,sub,parent.name,view.step)[0] is False:raise Gap('conditional_type_incompatible')
                before=set(view.traces);view.step+=1;view.input_id=f'hypothetical:conditional:{index}:{j}';view.interpretation_refs.clear();view.holes.clear()
                view.admit(e['meaning'],e['source'])
                owners.update({t:j for t in set(view.traces)-before})
            for e in self.branches[index][0]:
                for basis in (*e.get('learning_basis',()),*(e.get('activation_basis',()) if self.addressed_operands else ())):
                    from .model import decode
                    a=view.ask(decode(basis['meaning']))
                    if a['status']!='supported' or not a['proof_verified']:raise Gap('conditional_learning_basis_disputed')
            if view.entities!=self.working.entities or view.history!=self.working.history or view.events!=self.working.events:raise Gap('conditional_context_not_descriptive')
            self._views[index]=(view,owners)
        except ERRORS as exc:
            if index in self._factor_branches:self.exhausted=True # unresolved subset conflicts are not fully searched
            self.failures.append({'branch':index,'reason':str(exc)});self._views[index]=(None,{})
        return self._views[index]

    def ask(self,query):
        """Compute a native proof under retained premises, with exact trace dependencies.

        No query enters generation or learning. A proof verified in a branch
        verifies the inference *given the premises*, not those premises.
        """
        from .model import encode,decode
        baseline=self.working.ask(query);hits=[];opposed=[];checks=0
        for i,(entries,pref) in enumerate(self.branches):
            view,owners=self._view(i)
            if view is None:continue
            checks+=1
            try:
                answer=view.ask(query)
                if not answer['proof_verified']:continue
                used=sorted({owners[t] for t in answer['trace'] if t in owners})
                if not used:continue
                # A bare assumed role type is not a recovered source meaning.
                # If a relation used a conditional role requirement, expose
                # it even when the native proof only returns the relation's
                # source trace (rather than the role-validation trace).
                substantive=[j for j in used if entries[j]['reason']!='hypothetical_native_role_requirement']
                if not substantive:continue
                used=sorted(set(used)|{j for j,e in enumerate(entries) if e['reason']=='hypothetical_native_role_requirement' and any(e['requires']==entries[k]['meaning'] for k in substantive)}|{j for j,e in enumerate(entries) if any(any(b['unit']==e['unit'] and decode(b['meaning'])==e['meaning'] for b in (*entries[k].get('activation_basis',()),*entries[k].get('learning_basis',()))) for k in substantive)})
                dependent_dispute=False
                if any(entries[j]['reason']=='provisional_native_rule' for j in substantive):
                    # Use the existing native dependency audit; an intermediate
                    # disputed fact must not support an undisputed prediction.
                    from .concepts import rehearse_consequences
                    audited=rehearse_consequences(view,[],[query],max_work=16000,inspect_dependencies=True)['results'][0]
                    dependent_dispute=audited['status']=='dependent_dispute'
                    if not audited['search_complete']:self.exhausted=True
                    if not audited['proof_verified']:continue
                row={'branch':i,'preferred':pref,'conditional_proof_verified':True,'dependencies':[{**entries[j],'meaning':encode(entries[j]['meaning']),'requires':encode(entries[j]['requires'])} for j in used],'projection':answer['projection'],'trace':answer['trace']}
                if dependent_dispute:row['dependent_dispute']=True;opposed.append(row)
                elif answer['status']=='supported':hits.append(row)
                elif answer['status'] in {'denied','refuted','contradicted','both','conflict','inconsistent'}:opposed.append(row)
            except ERRORS:continue
        status='working_agreement' if baseline['status']=='supported' and baseline['proof_verified'] else 'conditional_support' if hits else 'unresolved'
        if any(x.get('dependent_dispute') for x in opposed) and not hits and status!='working_agreement':status='disputed_hypothesis'
        if hits and (opposed or baseline['status'] in {'denied','refuted','contradicted','both','conflict','inconsistent'}):status='disputed_hypothesis'
        return {'query':encode(query),'status':status,'conditional_support':hits,'conditional_opposition':opposed,'working_status':baseline['status'],'branches_checked':checks,'exhausted':self.exhausted,'failed_branches':list(self.failures),'support_verified':False,'committed':False}
