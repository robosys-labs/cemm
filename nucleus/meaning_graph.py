"""Experimental connected native meaning search; never an admission mechanism.

A structural provider supplies alternatives with source ownership. A bounded
search carries sparse state deltas across ordered semantic roots. No hypothesis
is evidence for itself. Only a selected graph is materialized in a disposable
native world and audited. A winner is not a verified source interpretation.
"""
from dataclasses import dataclass
from .model import Atom,Form,Ref,Number,atom,encode
from .grounding import atoms,constraints
from .reasoning import semantic_key,WorkLimit,free_vars
from .transitions import (actual_instance,instance_frame,guard_checks,effects,
                          validated_writes,possible_changes,state_rows)
from .world import Gap
from .audit import verify_transitions
from .meaning_search import search,SCOPE,MARKERS,PUNCT
from .reading import split_units

@dataclass(frozen=True)
class OperandHypothesis:
    """A proposal at one owned occurrence of an unchanged native source tree."""
    address: tuple
    fragment: Atom
    meaning: Atom
    span: tuple
    requirements: tuple=()
    learning_basis: tuple=()

    def receipt(self):
        return encode({'address':self.address,'fragment':self.fragment,'meaning':self.meaning,
                       'span':self.span,'requirements':self.requirements,'learning_basis':self.learning_basis})


@dataclass(frozen=True)
class Choice:
    node: Atom|Form
    occurrence: bool
    score: float
    lexical: bool=True
    source: str=''
    selected: tuple=()
    deferred: tuple=()
    scope_open: bool=False
    sense: str=''
    bindings: tuple=()
    anchors: tuple=()
    operand_spans: tuple=()
    source_unit: int|None=None
    # Exact earlier source-owned roots, not role expectations or type proofs.
    requirements: tuple=()
    learning_basis: tuple=()
    conditional_head: Atom|None=None
    # Descriptive reinterpretation can depend on later independent sources.
    retrospective: bool=False
    operand_hypotheses: tuple=()
    # One exact-path factor bundle, not a claim of jointly verified meaning.
    factorized: bool=False
    role_reconsideration: OperandHypothesis|None=None


def factorable_operands(world, hypotheses):
    """Compact only independent positive, effect-free, kind-level factors.

    Exact teaching guards must be identical; ambiguous slots and relational
    operands retain the ordinary bounded search. This restriction prevents
    a bundle from excluding a path that supports only a subset of its guards.
    """
    if len(hypotheses)<2 or len({h.address for h in hypotheses})!=len(hypotheses):return False
    first=hypotheses[0]
    for h in hypotheses:
        if (h.requirements!=first.requirements or h.learning_basis!=first.learning_basis
                or not isinstance(h.meaning,Atom)):return False
        spec=world.seed['frames'].get(h.meaning.predicate)
        if (not spec or any(spec.get(k) for k in ('effects','guards','may_change','assign_result','property_effect'))
                or not all(isinstance(v,Ref) and v.sort=='kind' for _,v in h.meaning.roles)):return False
    return True


def mention_refs(choice):
    """Discourse candidates, not type assertions. Keep positive matrix roles.

    A classification's parent is a category description, not a second
    situated referent. Never project mentions through alternative/negative
    or attributed scope; that requires a different discourse context.
    """
    if choice.scope_open:return ()
    if choice.anchors:return choice.anchors
    def collect(node):
        if isinstance(node,Form) and node.op=='and':
            return tuple(r for part in node.args for r in collect(part))
        if not isinstance(node,Atom):return ()
        roles=dict(node.roles)
        if node.predicate=='isa':roles={'subject':roles.get('subject')}
        elif 'content' in roles:return ()
        return tuple(r for r in roles.values() if isinstance(r,Ref) and r.sort in {'entity','kind','agent'})
    return tuple(dict.fromkeys(collect(choice.node)))


def reference_hints(world,groups):
    # Candidate universe from earlier source groups, not from guessed new
    # world entities. Do not cap silently: proposal budget handles overflow.
    refs=tuple(dict.fromkeys(r for group in groups for c in group for r in mention_refs(c)))
    return {'it':tuple(r for r in refs if world.compatibility(r,'person') is not True),
            'he':tuple(r for r in refs if world.compatibility(r,'person') is not False),
            'she':tuple(r for r in refs if world.compatibility(r,'person') is not False),
            'him':tuple(r for r in refs if world.compatibility(r,'person') is not False),
            'her':tuple(r for r in refs if world.compatibility(r,'person') is not False)}


def _reference_valid(world,seq,choice,typing,base_graph):
    if not choice.bindings:return True
    # Antecedent must actually occur in this path, not merely a competing path.
    refs={r for c in seq for r in mention_refs(c)}
    from .relational import kind_evidence
    graph={**base_graph}
    for sub,parent in typing:graph[sub]=[*graph.get(sub,()),(parent,'hypothetical:type')]
    for pronoun,ref in choice.bindings:
        if ref not in refs:return False
        person,_=kind_evidence(world,ref,'person',world.step,graph=graph)
        if pronoun=='it' and person is True or pronoun!='it' and person is False:return False
    return True


def _read(world,delta,ref,slot):
    if (ref,slot) in delta:
        value=delta[ref,slot]
        return [] if value is None else [(value,'hypothetical:delta')]
    if (ref,'*') in delta:return []
    return world.values(ref,slot,world.step)


def _positive_types(node,*,links=False):
    # Same native positive projection used by concept grounding. Path-local
    # types remain hypotheses, not new assertions in the base world.
    from .situations import descriptive_components
    out=[]
    for n in descriptive_components(node,links=links):
        if isinstance(n,Atom) and n.predicate=='isa':
            r=dict(n.roles);a,b=r.get('subject'),r.get('kind')
            if isinstance(a,Ref) and isinstance(b,Ref) and b.sort=='kind':out.append((a,b))
    return tuple(out)


def _advance(world,delta,choice,typing,base_graph,static,*,recursive_context=False):
    """Pure native transition prediction, not proof or authenticated history."""
    n=choice.node;spec=world.seed['frames'].get(n.predicate) if isinstance(n,Atom) else None
    roles=dict(n.roles) if isinstance(n,Atom) else {};read=lambda r,d:_read(world,delta,r,d)
    # Native role constraints are static here. Containment checks for actual
    # writes run against the sparse overlay, not the stale initial state.
    key=n,choice.occurrence
    if key not in static:
        static[key]=(constraints(world,n),{r:world.compatibility(roles[r],k) for r,k in spec['roles'].items() if k!='entity'} if spec else {},instance_frame(world,roles,spec) if spec else False)
    valid,types,instance=static[key]
    if not valid:raise Gap('graph_native_constraints')
    fit=0.;causal=False;writes=[];footprint=()
    if recursive_context and typing and not choice.occurrence and not choice.scope_open:
        # The native tree validator can see the same path-local type edges
        # as an outer frame. A hypothetical inconsistency is a ranking
        # signal, not independent evidence for discarding an interpretation.
        # Keep the check keyed by the exact type context, not by syntax alone.
        context_key=('recursive_path_constraints',n,typing)
        if context_key not in static:
            from .evidence_context import PathTypes
            static[context_key]=constraints(PathTypes(world,base_graph,typing),n)
        if not static[context_key]:fit-=1.2
    if spec:
        if typing:
            from .relational import kind_evidence
            graph={**base_graph}
            for sub,parent in typing:graph[sub]=[*graph.get(sub,()),(parent,'hypothetical:type')]
            types=dict(types)
            for r,k in spec['roles'].items():
                if r not in types:continue
                compatible,_=kind_evidence(world,roles[r],k,world.step,graph=graph)
                if compatible is False:raise Gap('graph_context_type_conflict')
                if compatible is True:types[r]=True
        fit+=sum(.8 if value is True else -.7 for value in types.values())
        if choice.occurrence:
            if not instance:raise Gap('graph_instance_required')
            guards=guard_checks(spec,roles,read)
            if any(x['status']=='violated' for x in guards):raise Gap('graph_guard_violation')
            fit+=sum(.7 if x['status']=='satisfied' else -.7 for x in guards)
            causal=any(x['status']=='satisfied' and 'hypothetical:delta' in x['evidence'] for x in guards)
        if instance and (spec.get('stative') or choice.occurrence and world.chronological):
            try:writes=effects(world.seed,spec,roles,read)
            except Gap as exc:
                if not str(exc).startswith(('unresolved_effect_input:','effect_constraint:')):raise
                fit-=1.
            if choice.occurrence and world.chronological:footprint=possible_changes(spec,roles)
    else:
        rows=state_rows(n)
        if rows is not None and all(actual_instance(world,r) for r,_,_ in rows):writes=[(r,d,v,()) for r,d,v in rows]
        if isinstance(n,Atom) and n.predicate=='isa' and world.compatibility(roles['subject'],roles['kind'].name) is False:fit-=4.
    writes=validated_writes(world.seed,writes,lambda r:actual_instance(world,r),read)
    nxt=dict(delta)
    for r,d in footprint:
        if d=='*':
            for key in tuple(nxt):
                if key[0]==r:nxt.pop(key)
        nxt[r,d]=None
    for r,d,v,_ in writes:nxt[r,d]=v
    fit+=min(2,len(writes))*.4
    return nxt,fit,causal,tuple((r,d,v) for r,d,v,_ in writes),footprint


def solve(world,groups,*,observed_after=(),limit=512,_frontier=None,native_unification=False,recursive_context=False):
    """Search ordered alternatives. Bounds are hard: exhaustion => no winner.

    Missing groups remain open. Unknown senses need independent final-state
    evidence or a later known guard satisfied by their own predicted write.
    The latter ranks a hypothesis only; it does not establish causation.
    """
    if not 1<=limit<=4096:raise Gap('graph_budget')
    groups=tuple(tuple(g) for g in groups)
    if len(groups)>32:raise Gap('graph_group_budget')
    observations=[]
    for obs in observed_after:
        rows=state_rows(world.normalize(obs))
        if rows is None or any(not actual_instance(world,r) for r,_,_ in rows):raise Gap('graph_observation')
        observations.extend(rows)
    if len(observations)>16 or len({(r,d) for r,d,_ in observations})!=len(observations):raise Gap('graph_observation_budget')
    attempted=0;rejected={};paths=[((),{},0.,{},frozenset(),())];exhausted=False
    base_graph=world.kind_edges();static={}
    start=0
    if _frontier is not None and _frontier.get("world") is world and _frontier.get("limit")==limit and _frontier.get("native_unification",False)==native_unification and _frontier.get("recursive_context",False)==recursive_context and groups[:len(_frontier["groups"])]==_frontier["groups"]:
        start=len(_frontier["groups"]);paths=_frontier["paths"];attempted=_frontier["attempted"];rejected=dict(_frontier["rejected"]);exhausted=_frontier["exhausted"];static=_frontier["static"];base_graph=_frontier["base_graph"]
    prior_attempted=attempted
    # Track unknown-write ownership per address by replay-free delta diff.
    # A known later guard supplies evidence only if it reads that write.
    for group in groups[start:]:
        if exhausted:break
        if not group:continue
        next_paths=[]
        for seq,delta,score,owners,explained,typing in paths:
            for c in group:
                if attempted>=limit:exhausted=True;break
                attempted+=1
                try:
                    if c.factorized and not factorable_operands(world,c.operand_hypotheses):
                        raise Gap('graph_factor_scope')
                    if c.operand_hypotheses:
                        from .situations import descriptive_addresses
                        from .language import unresolved
                        owned=dict(descriptive_addresses(c.node));addresses=set();source_guards=dict(c.requirements)
                        if (c.scope_open or c.occurrence or not c.lexical or c.sense!='learned_nested_action'
                                or c.conditional_head is not None or len(source_guards)!=len(c.requirements)):
                            raise Gap('graph_operand_scope')
                        for h in c.operand_hypotheses:
                            if (h.address in addresses or owned.get(h.address)!=h.fragment or not h.address
                                    or h.fragment.predicate!='unresolved_action' or unresolved(h.meaning)
                                    or h.span not in c.deferred or len(h.span)!=2
                                    or not all(type(v) is int for v in h.span)
                                    or not 0<=h.span[0]<h.span[1]<=len(c.source)
                                    or c.source[h.span[0]:h.span[1]].casefold()!=dict(h.fragment.roles).get('surface','').casefold()
                                    or free_vars(h.meaning) or h.meaning.predicate not in world.seed['frames']
                                    or dict(h.meaning.roles)!={k:v for k,v in h.fragment.roles if k!='surface'}
                                    or not constraints(world,h.meaning) or not set(h.requirements)<=set(c.requirements)
                                    or not set(h.learning_basis)<=set(c.learning_basis)):
                                raise Gap('graph_operand_ownership')
                            addresses.add(h.address)
                    if c.role_reconsideration is not None:
                        from .situations import descriptive_addresses,replace_descriptive_address
                        h=c.role_reconsideration
                        # A weak familiar reading remains an immutable lexical
                        # alternative in this exact source group. The alternate
                        # only replaces its owned positive occurrence.
                        owned=dict(descriptive_addresses(c.node))
                        if (c.sense!='learned_role_reconsideration' or c.lexical or c.occurrence or c.scope_open
                                or c.bindings or c.conditional_head is not None or c.operand_hypotheses
                                or not isinstance(h.fragment,Atom) or not isinstance(h.meaning,Atom)
                                or owned.get(h.address)!=h.meaning or h.fragment.predicate not in world.seed['frames']
                                or h.meaning.predicate not in world.seed['frames'] or h.fragment.predicate==h.meaning.predicate
                                or h.fragment.roles!=h.meaning.roles or h.span not in c.deferred or h.span not in c.selected
                                or len(h.span)!=2 or not all(type(v) is int for v in h.span)
                                or not 0<=h.span[0]<h.span[1]<=len(c.source)
                                or world.forms.get(c.source[slice(*h.span)].casefold())!=h.fragment.predicate
                                or c.source[slice(*h.span)].casefold() in world.seed.get('predicate_expressions',{})
                                or h.requirements!=c.requirements or h.learning_basis!=c.learning_basis or not h.learning_basis
                                or not any(x.lexical and not x.occurrence and not x.scope_open and not x.deferred and not x.bindings and x.source==c.source
                                      and x.node==replace_descriptive_address(c.node,h.address,h.fragment) for x in group)):
                            raise Gap('graph_role_reconsideration_ownership')
                    elif c.sense=='learned_role_reconsideration':raise Gap('graph_role_reconsideration_ownership')
                    prior={(x.source_unit,x.node) for x in seq}
                    def independent(x):return not x.retrospective and not x.scope_open and not x.occurrence and (x.lexical or x.sense=="native_reader_evidence")
                    if c.retrospective:
                        if world.chronological or c.occurrence or c.scope_open or (c.lexical and not (c.sense=="learned_nested_action" and (c.conditional_head is not None or c.operand_hypotheses))) or c.source_unit is None or not c.requirements or any(j==c.source_unit for j,_ in c.requirements):
                            raise Gap('graph_retrospective_scope')
                        if not {(j,n) for j,n in c.requirements if j<c.source_unit}<={(x.source_unit,x.node) for x in seq if independent(x)}:
                            raise Gap('graph_learning_path_conflict')
                    elif c.requirements and not set(c.requirements)<=prior:
                        raise Gap('graph_learning_path_conflict')
                    # Check deferred dependencies as their source arrives.
                    if any(j==c.source_unit and (n!=c.node or not independent(c)) for x in seq if x.retrospective for j,n in x.requirements):
                        raise Gap('graph_retrospective_path_conflict')
                    if not _reference_valid(world,seq,c,typing,base_graph):raise Gap("graph_antecedent_path_conflict")
                    d,fit,causal,writes,footprint=_advance(world,delta,c,typing,base_graph,static,recursive_context=recursive_context and not world.chronological)
                except (Gap,ValueError,TypeError,KeyError,WorkLimit) as exc:
                    k=str(exc);rejected[k]=rejected.get(k,0)+1;continue
                # Only later lexical guards on unknown-written addresses
                # can add explanatory support; unrelated effects do not.
                u=dict(owners);e=set(explained)
                if c.lexical and causal and isinstance(c.node,Atom):
                    sp=world.seed['frames'].get(c.node.predicate,{})
                    roles=dict(c.node.roles)
                    e.update(u[roles[r],s] for r,s,v in sp.get('guards',()) if (roles[r],s) in u and delta.get((roles[r],s))==v)
                for r,s in footprint:
                    for address in tuple(u):
                        if address[0]==r and (s=='*' or address[1]==s):u.pop(address)
                for r,s,v in writes:
                    u.pop((r,s),None)
                    if not c.lexical and {x for x,_ in _read(world,delta,r,s)}!={v}:u[r,s]=len(seq)
                next_paths.append((seq+(c,),d,score+c.score+fit,u,frozenset(e),tuple(dict.fromkeys((*typing,*_positive_types(c.node,links=native_unification and c.lexical and not c.scope_open and not c.occurrence and not world.chronological))))))
            if exhausted:break
        if exhausted:break
        paths=next_paths
        if not paths:break
    if _frontier is not None:
        _frontier.update(world=world,limit=limit,native_unification=native_unification,recursive_context=recursive_context,groups=groups,paths=paths,attempted=attempted,rejected=dict(rejected),exhausted=exhausted,static=static,base_graph=base_graph)
    ranked={};pending={}
    if not exhausted:
        for seq,delta,score,owners,explained,typing in paths:
            if not seq:continue
            independent={(c.source_unit,c.node) for c in seq if not c.retrospective and not c.scope_open and not c.occurrence and (c.lexical or c.sense=="native_reader_evidence")}
            if any(not set(c.requirements)<=independent for c in seq if c.retrospective):
                rejected["graph_retrospective_missing_source"]=rejected.get("graph_retrospective_missing_source",0)+1;continue
            agreements=set();contradictions=0
            for r,d,v in observations:
                before={x for x,_ in world.values(r,d,world.step)};after={x for x,_ in _read(world,delta,r,d)}
                if after=={v} and before!={v}:agreements.add((r,d));score+=5.
                elif after and v not in after:contradictions+=1;score-=5.
            # Unknown-sense inference requires its changed address to be
            # constrained, not merely a different independently observed event.
            required={i for i,c in enumerate(seq) if not c.lexical}
            missing=required-({owners[a] for a in agreements if a in owners}|set(explained))
            key=tuple((semantic_key(c.node),c.occurrence,c.requirements,c.learning_basis,c.conditional_head,c.retrospective,c.operand_hypotheses,c.factorized,c.role_reconsideration) for c in seq)
            old=(pending if missing else ranked).get(key)
            row={'choices':seq,'delta':delta,'score':round(score,6),'observed_agreement':len(agreements),'observed_contradictions':contradictions,'causal_explanations':len(explained)}
            if missing:row['unresolved_sense_indices']=tuple(sorted(missing))
            if old is None or row['score']>old['score']:(pending if missing else ranked)[key]=row
    rows=sorted(ranked.values(),key=lambda r:(-r['score'],repr(r['choices'])))
    margin=rows[0]['score']-rows[1]['score'] if len(rows)>1 else None
    winner=rows[0] if rows and (margin is None or margin>=.75) else None
    from .situations import common_projections
    roots=[]
    for row in rows:
        nodes=tuple(c.node for c in row['choices'] if not c.occurrence)
        if nodes:roots.append(nodes[0] if len(nodes)==1 else Form('and',nodes))
    shared=common_projections(roots) if len(roots)==len(rows) and len(roots)>1 else []
    return {'pending_hypotheses':sorted(pending.values(),key=lambda r:(-r['score'],repr(r['choices']))), 'shared_hypotheses':[encode(n) for n in shared],'status':'exhausted' if exhausted else 'preferred_hypothesis' if winner else 'ambiguous' if rows else 'unresolved','winner':winner,'ranked':rows,'attempted':attempted,'new_attempted':attempted-prior_attempted,'reused_groups':start,'rejected':rejected,'exhausted':exhausted,'margin':margin,'support_verified':False,**({'recursive_context_checks':sum(k[0]=='recursive_path_constraints' for k in static),'recursive_context_conflicts':sum(k[0]=='recursive_path_constraints' and not v for k,v in static.items())} if recursive_context else {})}


def _scope(world,text,p,tokens):
    """Conservative source ownership review, not a universal scope parser.

    Unknown governing material in the same island is a barrier. Unattached
    trailing modifiers are not discarded merely because a score is high.
    """
    low=[str(t).lower() for t in tokens];ids=set(p.indices);depth=0;active=[]
    for i,w in enumerate(low):
        if w in {'(','[','{'}:depth+=1
        elif w in {')',']','}'}:depth-=1
        elif not depth:active.append(i)
    if not active:return False
    first=min(ids);last=max(ids)
    # Material preceding the selected participant in the same island must
    # be a recognized transparent discourse adverb or be accounted for.
    left=[i for i in active if i<first];last_cut=max((i for i in left if low[i] in PUNCT),default=-1)
    unknown_left=[low[i] for i in left if i>last_cut and low[i] not in world.seed.get('discourse_adverbs',{})]
    if unknown_left:return False
    tail=[low[i] for i in active if i>last]
    if tail and tail[0] in PUNCT:tail=tail[1:]
    if not tail:return True
    # Explicit scope tokens can govern a previous proposition; do not
    # strip a trailing modal, alternative or conditional. A relative or
    # nominal/purpose attachment is retained as an unresolved dependency.
    if tail[0] in SCOPE|{'or','and'}|set(world.seed['modal_forms']):return False
    if tail[0] in {'of','for','that','which','who'}:return True
    # Morphological event attachment is a hypothesis; retain it only when
    # there is an explicit following relation boundary, not a bare modifier.
    if len(tail)>1 and tail[0].endswith(('ed','ing')) and tail[1] in MARKERS:return True
    # Other prepositional adjuncts can express epistemic qualification
    # (rather than entity restriction). Leave scope open and abstain.
    return False


def propose_unit(world,text,*,limit=128,surface_hints=None,references=None,ordered_lexical=False,category_wrappers=False,reference_scope=False):
    raw=search(world,text,limit=limit,_proposals=True,_graph=True,_surface_hints=surface_hints,_reference_hints=references,_ordered_lexical=ordered_lexical,_category_wrappers=category_wrappers,_reference_scope=reference_scope)
    if raw['exhausted']:return (),True,{'generation':'exhausted'}
    tokens=raw.get('tokens',());choices={};rejected=0
    for p in raw.get('proposals',()):
        if not _scope(world,text,p,tokens):rejected+=1;continue
        selected=tuple((tokens[j].start,tokens[j].end) for j in p.indices);ids=set(p.indices);spans=[];start=None
        for j in range(len(tokens)+1):
            if j<len(tokens) and j not in ids:
                if start is None:start=j
            elif start is not None:spans.append((tokens[start].start,tokens[j-1].end));start=None
        c=Choice(p.node,p.occurrence,(3. if p.lexical_support else -3.)+len(ids)*.55+p.prior-(4. if p.scope_open else 0.),p.lexical_support,text,selected,tuple(spans),p.scope_open,p.sense,p.bindings,learning_basis=p.learning_basis)
        key=semantic_key(p.node),p.occurrence,p.bindings
        if key not in choices or c.score>choices[key].score:choices[key]=c
    return tuple(choices.values()),False,{'proposed':len(raw.get('proposals',())),'scope_withheld':rejected,'generation_rejections':raw['rejected']}


def complete_native_island(world,text,group,references,*,limit=8,partial=False,contextual_activation=False,spreading_activation=False,operand_activation=False):
    """Complement lexical search with the existing recursive native adapter.

    A matrix candidate owns its exact source island. Revisit the remaining
    source through the production composer, with a typed antecedent rather
    than substituting strings. Only non-chronological complete roots with no
    invented instance or side effects may enhance the graph. An unparsed
    prefix remains a dependency; no target question enters the decoder.
    """
    from dataclasses import replace
    from .language import Grounder,unresolved,PRONOUN
    from .composition import compose
    from .grounding import resolve
    from .reasoning import free_vars
    tokens=Grounder(world).tokens(text)
    if world.chronological or not tokens or len(tokens)>96 or text.rstrip().endswith('?'):return group,{'native_reused':0,'native_attempted':0}
    def positive(node):
        if isinstance(node,Form) and node.op=='and':return tuple(p for ch in node.args for p in positive(ch))
        if isinstance(node,Atom) and node.predicate=='qualified':
            r=dict(node.roles)
            if set(r)=={'content','occurrence'} and r['occurrence'] is False:return positive(r['content'])
        return (node,)
    def decode_island(start,ref=None):
        trial=world.fork();trial.continuous_partial=partial;trial.operand_activation=operand_activation;g=Grounder(trial);part=[t for t in tokens if t.start>=start]
        if ref is not None:
            n,o=compose(g,part[1:],text,anchor=ref) or g.anchored(ref,part[1:],text)
        else:
            try:n,o=g.decode_words(part,text)
            except Gap as original:
                # Existing native clause valency can construct a marked role
                # even when sentence-wide composition loses its operand.
                if not operand_activation:raise
                from .grounding import blocking_gap
                if blocking_gap(original):raise
                from .decoding_trace import unowned_quotation
                if unowned_quotation(part):raise
                trial=world.fork();trial.continuous_partial=partial;trial.operand_activation=True;g=Grounder(trial)
                n,o=g.clause(part,text)
                # This is recovery of an explicitly owned native matrix,
                # not a general license to bypass sentence force or scope.
                spec=world.seed['frames'].get(n.predicate,{}) if isinstance(n,Atom) else {}
                owner=dict(n.roles).get('subject') if isinstance(n,Atom) else None
                if (o or not spec.get('stative') or spec.get('effects') or not isinstance(owner,Ref)
                        or owner.sort!='kind' or not any(a.predicate=='unresolved_fragment'
                        and str(dict(a.roles).get('reason','')).startswith('native_role_operand_open:') for a in atoms(n))):raise original
                low=[str(t).casefold() for t in part]
                matrix=[]
                for j,w in enumerate(low):
                    if j==0 or world.forms.get(w)!=n.predicate:continue
                    if set(low[:j])&(SCOPE|set(world.seed['modal_forms'])):continue
                    try:
                        if g.kind(part[:j],allow_label=True)==owner.name:matrix.append(j)
                    except Gap:pass
                if len(matrix)!=1:raise original
        n=resolve(trial,n,occurrence=o)
        if (o or (unresolved(n) and not partial) or free_vars(n) or trial.entities!=world.entities or trial.history!=world.history or trial.events!=world.events or trial.claims!=world.claims or not constraints(trial,n) or any(a.predicate=='qualified' and dict(a.roles).get('occurrence') for a in atoms(n))):raise Gap('native_island_unclosed')
        if unresolved(n):
            from .situations import grounded_subtrees
            if not any(not occ and not unresolved(root) for root,occ in grounded_subtrees(n)):
                # An owned open action with a native argument is useful
                # even when no independently grounded root exists yet.
                # This retains its unresolved tree, not a guessed action
                # or an asserted role under a nonasserting scope.
                from .situations import descriptive_components
                def owned_open(part):
                    if not isinstance(part,Atom):return False
                    roles=dict(part.roles);owner=roles.get('subject');arg=roles.get('attachment')
                    if operand_activation and part.predicate in world.seed['frames']:
                        # A known native frame with a retained structured role
                        # is computationally useful before its operand closes.
                        spec=world.seed['frames'][part.predicate]
                        return (isinstance(owner,Ref) and owner.sort=='kind' and spec.get('stative')
                                and any(a.predicate=='unresolved_fragment' and str(dict(a.roles).get('reason','')).startswith('native_role_operand_open:') for a in atoms(part)))
                    if part.predicate!='unresolved_action':return False
                    return isinstance(owner,Ref) and owner.sort=='kind' and (isinstance(arg,Atom) and arg.predicate=='marked_argument' or spreading_activation and set(roles) in ({'surface','subject'},{'surface','subject','object'}) and all(isinstance(v,Ref) and v.sort=='kind' for k,v in roles.items() if k!='surface'))
                if not contextual_activation or not any(owned_open(p) for p in descriptive_components(n)):
                    raise Gap('native_island_no_closed_subtree')
        return n,tuple((t.start,t.end) for t in part)
    out=[];attempted=0;reused=0;failures={}
    def failed(exc):
        k=str(exc);failures[k]=failures.get(k,0)+1
    for c in group:
        result=c
        if (attempted<limit and c.lexical and not c.occurrence and not c.scope_open and c.deferred and isinstance(c.node,Atom) and c.node.predicate=='isa' and c.selected and not c.bindings and (not partial or not any(str(t).casefold() in PRONOUN|{'my','your','his','its','our','their','this','these','those'} for t in tokens))):
            start=min(a for a,b in c.selected)
            attempted+=1
            try:
                n,selected=decode_island(start)
                if semantic_key(c.node) in {semantic_key(p) for p in positive(n)}:
                    # Retain any governing prefix as an open source dependency.
                    remaining=tuple((a,b) for a,b in c.deferred if b<=start or unresolved(n))
                    if len(positive(n))>1 or len(remaining)<len(c.deferred):
                        result=replace(c,node=n,selected=selected,deferred=remaining,anchors=mention_refs(c));reused+=1
            except (Gap,WorkLimit,ValueError,TypeError,KeyError) as exc:failed(exc)
        out.append(result)
    # Full native predicate closure against an explicit source antecedent.
    # If a lexical graph candidate already exists, it remains the competing
    # hypothesis unless the full native root contains that exact root.
    pronoun=str(tokens[0]).casefold()
    if pronoun in (references or {}) and len(tokens)>1 and (not partial or not any(str(t).casefold() in PRONOUN|{'my','your','his','its','our','their','this','these','those'} for t in tokens[1:])):
        for ref in references[pronoun]:
            if attempted>=limit:break
            attempted+=1
            try:
                n,selected=decode_island(tokens[0].start,ref)
                matches=[c for c in out if c.bindings==((pronoun,ref),)]
                if matches:
                    for c in matches:
                        if semantic_key(c.node) in {semantic_key(p) for p in positive(n)} and (c.deferred or semantic_key(n)!=semantic_key(c.node)):
                            out[out.index(c)]=replace(c,node=n,selected=selected,deferred=c.deferred if unresolved(n) else (),anchors=mention_refs(c));reused+=1
                    # If the scoped root disagrees with a local proposal, do
                    # not use the parser as an uncalibrated tie-breaker.
                    continue
                out.append(Choice(n,False,3.+len(selected)*.55+2.,True,text,selected,((selected[0][0],selected[-1][1]),) if unresolved(n) else (),False,'native_continuation',((pronoun,ref),),(ref,)));reused+=1
            except (Gap,WorkLimit,ValueError,TypeError,KeyError) as exc:failed(exc)
    if partial and not out and attempted<limit and not any(str(t).casefold() in PRONOUN|{'my','your','his','its','our','their','this','these','those'} for t in tokens):
        attempted+=1
        try:
            n,selected=decode_island(tokens[0].start)
            if any(isinstance(v,Ref) and v.sort=='entity' for a in atoms(n) for _,v in a.roles):raise Gap('native_independent_situated_reference')
            # This provider has no discourse dependency. It may contribute an
            # explicit open native root, never an implicit missing attachment.
            anchor=()
            if operand_activation and isinstance(n,Atom) and n.predicate in world.seed['frames'] and unresolved(n):
                owner=dict(n.roles).get('subject')
                if isinstance(owner,Ref) and owner.sort=='kind' and any(a.predicate=='unresolved_fragment' and str(dict(a.roles).get('reason','')).startswith('native_role_operand_open:') for a in atoms(n)):anchor=(owner,)
            out.append(Choice(n,False,3.+len(selected)*.55,True,text,selected,
                              ((selected[0][0],selected[-1][1]),) if unresolved(n) else (),False,'native_independent',anchors=anchor))
            reused+=1
        except (Gap,WorkLimit,ValueError,TypeError,KeyError) as exc:failed(exc)
    if partial:
        repaired=[]
        for c in out:
            repaired.extend(_repair_relative(world,c,limit=4))
        out=repaired
    # If budget prevents native continuation of a missing group, do not
    # silently assert uniqueness from the subset already examined.
    if (not group or partial) and len((references or {}).get(pronoun,()))>limit:return (),{'native_reused':0,'native_attempted':attempted,'native_completion_exhausted':True,'native_failures':failures}
    info={'native_reused':reused,'native_attempted':attempted,'native_failures':failures}
    if operand_activation and any(a.predicate=='unresolved_fragment' and dict(a.roles).get('exploration')=='incomplete' for c in out for a in atoms(c.node)):
        info['native_operand_exploration_incomplete']=True
    return tuple(out),info


def connected_search(world,text,*,observed_after=(),limit=512):
    """Use the existing lexical anchors to populate an ordered native chart."""
    units=split_units(text);groups=[];diagnostics=[];open_units=[]
    if len(units)>32:raise Gap('graph_group_budget')
    for unit in units:
        group,exhausted,diag=propose_unit(world,unit);diagnostics.append(diag)
        if exhausted:return {'status':'exhausted','winner':None,'ranked':[],'attempted':0,'exhausted':True,'support_verified':False,'units':diagnostics}
        if not group:open_units.append(unit)
        groups.append(group)
    res=solve(world,groups,observed_after=observed_after,limit=limit)
    res.update(units=diagnostics,open_units=open_units)
    # No temporal bridge across an unparsed event unit. A missing unit might
    # change the very state used to rank a later interpretation.
    if world.chronological and open_units and any(c.occurrence for g in groups for c in g):
        res.update(winner=None,status='open_temporal_continuity')
    if res['winner']:
        try:fork_graph(world,res['winner'])
        except (Gap,WorkLimit,ValueError,TypeError,KeyError) as exc:res.update(winner=None,status='native_audit_withheld',audit_error=str(exc))
    return res


def fork_graph(world,graph,*,assumptions=()):
    """Materialize only the selected path, then authenticate native writes.
    Proofs in this fork assume the graph; they are not source verification.
    """
    trial=world.fork()
    from .situations import admit_source_meaning
    for i,c in enumerate(graph['choices']):
        trial.step+=1;trial.input_id=f'hypothetical:graph:{i}';trial.interpretation_refs.clear();trial.holes.clear()
        trial.interpretation_refs.extend(c.learning_basis)
        gaps=[atom('unresolved_fragment',surface=c.source[a:b],start=Number(a),end=Number(b),reason='meaning_search_attachment') for a,b in c.deferred]
        root=Form('and',(atom('qualified',content=c.node,occurrence=c.occurrence),*gaps)) if gaps else c.node
        admit_source_meaning(trial,root,c.source,set(trial.entities),c.occurrence and not gaps)
    for (r,d),v in graph['delta'].items():
        if d=='*' or v is None:continue
        if {x for x,_ in trial.values(r,d,trial.step)}!={v}:raise Gap('graph_delta_replay_mismatch')
    if not verify_transitions(trial)['valid']:raise Gap('graph_native_audit')
    # Only explicitly proposed unresolved nominal relationships are allowed.
    allowed=set()
    from .nominals import shape
    for c in graph['choices']:
        for n in atoms(c.node):
            for _,r in n.roles:
                if isinstance(r,Ref) and r.sort=='kind':
                    sh=shape(world.seed,r.name)
                    if sh and not sh['blocked'] and not sh['licensed'] and world.compatibility(r,sh['head']) is not True:allowed.add(atom('isa',subject=r,kind=Ref(sh['head'],'kind')))
    if any(p not in allowed for p in assumptions):raise Gap('unproposed_graph_premise')
    for p in assumptions:
        trial.step+=1;trial.input_id='hypothetical:graph-premise';trial.admit(p,'Hypothetical nominal premise.')
    return trial


def consensus_projection(world,groups,graph,*,exhausted_units=(),limit=512,progressive=False,convergence=False,source_rows=(),recursive_scope=False,native_unification=False,evidence_context=None,joint_operands=False):
    """One descriptive source view, not the union of preferred provider worlds.

    Agreement is per source unit across all retained paths, including pending
    lexical senses. A source hole, unsearched branch or scoped ambiguity is
    never resolved by a score. Closed and partial evidence are separate;
    partial evidence is an explicit working hypothesis, not a learning record.
    """
    from .language import unresolved
    from .reasoning import free_vars
    from .situations import grounded_subtrees
    groups=tuple(tuple(g) for g in groups);blocked=set(exhausted_units)
    rows=[{'unit':i,'status':'open','alternatives':len(g),'common':[], 'closed':False} for i,g in enumerate(groups)]
    from .concept_frontier import ConceptFrontier
    concepts=ConceptFrontier(world,groups,blocked,limit=min(limit,128),continuous=not graph['exhausted'] and bool(graph['ranked'] or graph['pending_hypotheses']),native_unification=native_unification,evidence_context=evidence_context) if progressive and not world.chronological else None
    from .semantic_convergence import SemanticConvergence
    converger=SemanticConvergence(concepts,limit=min(limit,128)) if convergence and concepts else None
    def parts(n):
        if recursive_scope and isinstance(n,Form) and n.op in {"forall","exists"}:
            from .scope_frontier import scoped_parts
            return {semantic_key(p):p for p in scoped_parts(n)}
        if isinstance(n,Atom) and n.predicate=='qualified':
            r=dict(n.roles)
            if set(r)=={'content','occurrence'} and r['occurrence'] is False:return parts(r['content'])
        if isinstance(n,Form) and n.op=='and':return {k:v for child in n.args for k,v in parts(child).items()}
        if unresolved(n):
            return {k:v for child,occ in grounded_subtrees(n) if not occ and child!=n for k,v in parts(child).items()}
        if free_vars(n) or any(a.predicate=='qualified' and dict(a.roles).get('occurrence') for a in atoms(n)):return {}
        return {semantic_key(n):n}
    whole_surviving_paths=None
    def project(ids,result,detached=False):
        nonlocal whole_surviving_paths
        if result['exhausted']:return
        paths=result['ranked']+result['pending_hypotheses']
        if not paths:return
        eliminated_by_unit={};conflicted=set()
        if converger and not detached:
            # Filter whole surviving paths, never independently choose an
            # incompatible meaning at two different source units.
            constraints_by_index={}
            for j,i in enumerate(ids):
                choices=list(dict.fromkeys(p['choices'][j] for p in paths))
                surviving,rejected=converger.review(i,choices)
                if rejected:
                    eliminated_by_unit[i]=rejected
                    if surviving:constraints_by_index[j]=set(surviving)
                    else:conflicted.add(i)
            filtered=[p for p in paths if all(p['choices'][j] in allowed for j,allowed in constraints_by_index.items())]
            if filtered and not conflicted and not converger.exhausted:paths=filtered
            elif eliminated_by_unit:
                # Independent statements remain usable, but no reference
                # selection is certified when the joint path set is empty.
                conflicted.update(eliminated_by_unit)
                for j,i in enumerate(ids):
                    if any(p['choices'][j].bindings for p in paths):conflicted.add(i)
        if joint_operands and not detached and len(ids)==len(groups) and not conflicted and not (converger and converger.exhausted):whole_surviving_paths=paths
        for j,i in enumerate(ids):
            choices=list(dict.fromkeys(p['choices'][j] for p in paths))
            row=rows[i];row['alternatives']=len(choices)
            if i in conflicted:row['status']='type_conflict';continue
            if i in blocked or any(c.occurrence or c.scope_open or not c.lexical and c.role_reconsideration is None for c in choices):continue
            # An intervening unknown unit can own a missing antecedent. Do
            # not certify a binding selected merely by detaching the island.
            if detached and any(c.bindings for c in choices):continue
            eliminated=eliminated_by_unit.get(i,[])
            try:
                if concepts:
                    choices=[concepts.choice(i,c) for c in choices]
                    rewritten=[concepts.rewrite(i,c.node,opaque=True)[0] for c in choices]
                else:rewritten=[c.node for c in choices]
                maps=[parts(n) for n in rewritten]
                # A learned role alternative cannot become common evidence
                # merely because search/convergence retained only its path.
                # Intersect it with the original source-owned native tree.
                from .situations import replace_descriptive_address
                for k,c in enumerate(choices):
                    if c.role_reconsideration is None:continue
                    h=c.role_reconsideration
                    original=replace_descriptive_address(c.node,h.address,h.fragment)
                    if concepts:original=concepts.rewrite(i,original,opaque=True)[0]
                    prior_parts=parts(original)
                    maps[k]={key:v for key,v in maps[k].items() if key in prior_parts}
            except WorkLimit:continue
            common={k:v for k,v in maps[0].items() if all(k in m for m in maps[1:])}
            # Distinct full causal trees can still own the same factive
            # child. Reuse native descriptive projection rather than discard
            # their entire shared matrix because the link differs.
            if joint_operands and len(choices)>1 and any(c.operand_spans for c in choices) and not any(c.role_reconsideration for c in choices):
                from .situations import descriptive_components
                if all(not c.occurrence and not c.scope_open for c in choices):
                    decomposed=[{k:v for n in descriptive_components(root,links=True)
                                 for k,v in parts(n).items()} for root in rewritten]
                    common.update({k:v for k,v in decomposed[0].items() if all(k in m for m in decomposed[1:])})
            implied=converger.common_types(i,choices,common) if converger else {}
            common.update(implied)
            if not common:row['status']='ambiguous' if len(choices)>1 else 'open';continue
            row['common']=[encode(n) for n in common.values()]
            row['closed']=not eliminated and not (eliminated_by_unit and any(c.bindings for c in choices)) and all(c.lexical and not c.deferred and not unresolved(c.node) for c in choices) and len({semantic_key(c.node) for c in choices})==1
            # A closed continuation cannot depend on an open antecedent.
            if row['closed'] and any(c.bindings for c in choices):
                row['closed']=all(all(any(rows[ids[k]]['closed'] and ref in mention_refs(path['choices'][k]) for k in range(j))
                    for _,ref in path['choices'][j].bindings) for path in paths)
            row['status']='closed_agreement' if row['closed'] else 'partial_agreement'
    # Use complete paths only when they really cover the document. Otherwise
    # keep bounded independent regions; never pass observations across holes.
    if all(groups) and not blocked and not graph['exhausted'] and (graph['ranked'] or graph['pending_hypotheses']):
        project(list(range(len(groups))),graph)
    else:
        start=0
        for i in range(len(groups)+1):
            if i==len(groups) or not groups[i] or i in blocked:
                if start<i:
                    local=solve(world,groups[start:i],limit=limit,native_unification=native_unification,recursive_context=evidence_context is not None)
                    if local['exhausted'] or not (local['ranked'] or local['pending_hypotheses']):
                        # A global budget/conflict is not evidence against
                        # independent source islands. Never guess references.
                        for k in range(start,i):
                            if not any(c.bindings for c in groups[k]):project([k],solve(world,[groups[k]],limit=limit,native_unification=native_unification,recursive_context=evidence_context is not None),detached=True)
                    else:project(list(range(start,i)),local,detached=start>0)
                start=i+1
    # Materialize only descriptive evidence. Chronological hypotheses must
    # remain in the sparse simulator: no event or state replay from consensus.
    working=world.fork();closed=world.fork();errors=[]
    if not world.chronological:
        from .model import decode
        for row,g in zip(rows,groups):
            if not row['common']:continue
            nodes=[decode(n) for n in row['common']]
            root=nodes[0] if len(nodes)==1 else Form('and',tuple(nodes))
            def admit(view):
                trial=view.fork();trial.step+=1;trial.input_id=f'hypothetical:consensus:{row["unit"]}'
                trial.interpretation_refs.clear();trial.holes.clear();trial.admit(root,g[0].source)
                return trial
            try:
                candidate=admit(working)
                strict=admit(closed) if row['closed'] else closed
                working,closed=candidate,strict
            except (Gap,WorkLimit,TypeError,ValueError,KeyError) as exc:
                row['status']='native_admission_withheld';row['closed']=False;errors.append({'unit':row['unit'],'reason':str(exc)})
    projection={'units':rows,'working_world':working,'closed_world':closed,'errors':errors,
            'source_complete':bool(rows) and all(r['closed'] for r in rows) and not world.chronological,
            'support_verified':False,'committed':False,
            **({'concept_dependencies':list(concepts.dependencies.values()),'concept_checks':concepts.attempted,'concept_budget_exhausted':concepts.exhausted} if concepts else {})}
    if converger:
        projection['fragment_convergence']=converger.fragment_dependencies(source_rows,projection)
        if joint_operands:
            preferences=converger.operand_preferences(source_rows,groups,blocked)
            projection['operand_convergence']=preferences
            # Prefer whole retained paths, never splice unrelated local
            # choices into an invented interpretation. Agreement is unchanged.
            projection['preferred_joint_interpretation']=converger.preferred_path(preferences,groups,whole_surviving_paths,blocked)
        projection['semantic_convergence']=converger.receipts
        projection['convergence_checks']=converger.checks
        projection['convergence_exhausted']=converger.exhausted
    return projection


def _repair_relative(world,choice,*,limit=4):
    """Reuse the frame search on a native, explicitly anchored relative hole.

    Preserve the original open fragment and exact source offsets. A lexical
    relation with an opaque concept operand needs no invented type edge.
    Different compatible repairs remain separate choices, never a union.
    """
    from dataclasses import replace
    from .language import Grounder,PRONOUN
    from .situations import qualified
    if choice.scope_open or choice.occurrence or not choice.lexical:return [choice]
    def holes(n):
        if isinstance(n,Form) and n.op=='and':
            for c in n.args:yield from holes(c)
        elif isinstance(n,Atom):
            r=dict(n.roles)
            if n.predicate=='qualified' and set(r)=={'content','occurrence'} and r['occurrence'] is False:yield from holes(r['content'])
            elif n.predicate=='unresolved_fragment' and r.get('reason','').startswith('relative:') and isinstance(r.get('subject'),Ref):yield n
    found=list(holes(choice.node))
    if len(found)!=1:return [choice]
    r=dict(found[0].roles);g=Grounder(world);tokens=g.tokens(choice.source);fragment=g.tokens(r['surface'])
    low=[str(t).casefold() for t in tokens];wanted=[str(t).casefold() for t in fragment]
    matches=[i for i in range(len(low)-len(wanted)+1) if low[i:i+len(wanted)]==wanted]
    if len(matches)!=1 or not wanted or wanted[0] not in world.forms:return [choice]
    # A scope-bearing tail is not an independent nominal attachment.
    if set(wanted)&(SCOPE|{'and','or','but'}|set(world.seed['modal_forms'])|PRONOUN):return [choice]
    begin=matches[0];cuts=[i for i in range(2,len(wanted)) if wanted[i] in {'to','between','of','with','by','from','in','on','at','for'}]+[len(wanted)]
    if len(cuts)>limit:return [choice]
    candidates={}
    for cut in cuts:
        a,b=tokens[begin].start,tokens[begin+cut-1].end
        piece=choice.source[a:b]
        raw=search(world,piece,_proposals=True,_graph=True,_reference_hints={},_ordered_lexical=True,_anchor=r['subject'])
        if raw['exhausted']:return [choice]
        for p in raw['proposals']:
            if not p.lexical_support or p.scope_open or p.occurrence or not isinstance(p.node,Atom) or p.node.predicate not in world.seed['frames'] or set(p.indices)!=set(range(len(raw['tokens']))):continue
            if not constraints(world,p.node):continue
            candidates.setdefault(semantic_key(p.node),(p.node,a,b))
    if not candidates:return [choice]
    # If a full native reading and an opaque compound reading disagree on
    # the operand, retain both. A relation is partial until the hole closes.
    from .language import unresolved
    for node,a,b in list(candidates.values()):
        trial=world.fork();gg=Grounder(trial)
        try:
            native,occ=gg.anchored(r['subject'],gg.tokens(choice.source[a:b]),choice.source[a:b])
            if not occ and not unresolved(native) and isinstance(native,Atom) and native.predicate==node.predicate and trial.entities==world.entities and constraints(world,native):candidates.setdefault(semantic_key(native),(native,a,b))
        except (Gap,WorkLimit,TypeError,ValueError,KeyError):pass
    return [replace(choice,node=Form('and',(choice.node,qualified(node))),anchors=mention_refs(choice),deferred=tuple(dict.fromkeys((*choice.deferred,(tokens[begin].start,tokens[begin+len(wanted)-1].end))))) for node,_,_ in candidates.values()]
