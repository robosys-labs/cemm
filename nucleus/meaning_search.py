"""Experimental meaning-first search over existing native contracts.

A source token is evidence, not a proposition. The search proposes local
semantic roots, tests them in isolated worlds, and ranks them. It is not a
second parser or an admission path. Every omitted span remains a dependency.
Scores are preferences, never truth probabilities; unsearched scope is open.
"""
from dataclasses import dataclass
from itertools import product
from .language import Grounder, ARTICLE, BE, HAVE, AUX, PRONOUN, FUNCTION_WORDS, alternate_frames
from .grounding import constraints, role_assignments, atoms
from .model import Ref, Atom, Form, Number, atom, encode, decode
from .reasoning import semantic_key, WorkLimit
from .world import Gap
from .audit import verify_transitions
from .transitions import guard_checks, actual_instance, state_rows

# Structural boundary evidence only. No topic vocabulary, dependency trees,
# teacher annotations, or source-specific extraction templates.
JOIN={'and','or'}
SCOPE={'if','unless','whether','although','though','because','while','when','before','after','not','never','no','neither','nor','only','without','except','rather','instead','perhaps','maybe','possibly','almost'}
MARKERS=FUNCTION_WORDS-ARTICLE-JOIN
PUNCT={',',';',':','—','–','-'}

@dataclass(frozen=True)
class Operand:
    ref: Ref
    indices: tuple
    count: int|None=None
    evidence: int=0
    binding: str=""

@dataclass(frozen=True)
class Candidate:
    node: Atom|Form
    indices: tuple
    anchor: int
    sense: str
    occurrence: bool=False
    prior: float=0.
    scope_open: bool=False
    lexical_support: bool=True
    bindings: tuple=()
    learning_basis: tuple=()


def search(world,text,*,limit=128,max_tokens=96,rank_limit=8,observed_after=(),_proposals=False,_graph=False,_surface_hints=None,_reference_hints=None,_ordered_lexical=False,_anchor=None,_category_wrappers=False,_reference_scope=False):
    """Bounded proposal/simulation. No mutation or persistent source admission.

    One winner per source unit is an intentionally limited experiment. The
    caller can inspect competing candidates and the unowned source spans.
    """
    if not 1<=limit<=512 or not 1<=rank_limit<=32:raise Gap('meaning_search_budget')
    observations=[]
    for n in observed_after:
        rows=state_rows(world.normalize(n))
        if rows is None or any(not actual_instance(world,r) for r,_,_ in rows):raise Gap('meaning_search_observation')
        observations.extend(rows)
    if len(observations)>16 or len({(r,d) for r,d,_ in observations})!=len(observations):raise Gap('meaning_search_observation_budget')
    g=Grounder(world);tokens=g.tokens(text);low=[str(t).lower() for t in tokens]
    result={'status':'unresolved','ranked':[],'winner':None,'attempted':0,'rejected':{},'exhausted':False,'support_verified':False}
    def reject(reason):result['rejected'][reason]=result['rejected'].get(reason,0)+1
    if not tokens or len(tokens)>max_tokens or text.rstrip().endswith('?'):
        reject('source_force_or_budget');return result
    # Parenthetical content retains exact ownership. Never allow an inner
    # quoted etymology, side comment or abbreviation to choose the main sense.
    active=[];depth=0
    for i,w in enumerate(low):
        if w in {'(','[','{'}:depth+=1
        elif w in {')',']','}'}:
            depth-=1
            if depth<0:reject('unbalanced_scope');return result
        elif depth==0:active.append(i)
    if depth:reject('unbalanced_scope');return result
    from .decoding_trace import unowned_quotation
    if unowned_quotation(tokens,active):
        reject('unowned_quotation');return result
    blocked=set(world.seed['non_head_modifiers'])|SCOPE|set(world.seed['modal_forms'])
    report_forms={f for x in world.seed.get('clause_frames',{}).values() for f in x['forms']}
    intent_forms=set(world.seed.get('intent_forms',{}))
    # Span chart is source local and cached. Entity/type identity may be open;
    # an unknown category is not a new world type or invented witness.
    chart={}
    def operand(ids,*,kind_only=False,count_allowed=False):
        ids=tuple(ids);key=(ids,kind_only,count_allowed)
        if key in chart:return chart[key]
        words=[low[i] for i in ids];out=[]
        if not words:return ()
        nums=None;body=words
        if words[0] in ARTICLE:body=words[1:]
        if count_allowed and body and g.number(body[0]) is not None:
            nums=g.number(body[0]);body=body[1:]
        if not body or any(x in blocked or x in JOIN|MARKERS|BE|HAVE|AUX for x in body):return ()
        label=' '.join(body)
        if not kind_only and nums is None:
            if len(body)==1 and body[0] in {'i','me','you'}:
                ref=world.speaker if body[0] in {'i','me'} else world.addressee
                if ref is not None:out.append(Operand(ref,ids,None,2))
                chart[key]=tuple(out);return chart[key]
            if len(body)==1 and body[0] in (_reference_hints or {}):
                out.extend(Operand(ref,ids,None,1,body[0]) for ref in _reference_hints[body[0]])
                chart[key]=tuple(out);return chart[key]
            for ref,e in world.entities.items():
                if e.label==label and not e.provisional:out.append(Operand(ref,ids,None,2))
            if out:chart[key]=tuple(out);return chart[key]
        if any(x in PRONOUN for x in body):return ()
        try:
            # Preserve the whole nominal identity. A familiar suffix alone is
            # not proof that an unfamiliar modifier is intersective.
            category=g.kind(([words[0]] if words[0] in ARTICLE else [])+body,allow_label=True)
            r=Ref(category,'kind');known=category in world.seed['kinds'] or r in world.kind_edges()
            out.append(Operand(r,ids,nums,int(known)))
        except Gap:pass
        chart[key]=tuple(out);return chart[key]

    def fence(i):
        w=low[i]
        return w in PUNCT|MARKERS|JOIN|blocked|BE|HAVE|AUX|PRONOUN or w in world.forms and w not in world.seed['kinds']
    def prefix(ids):
        # A nominal may start with an article/number. Find its maximal run
        # before a semantic fence. Alternative attachment cuts remain explicit.
        if not ids:return ()
        out=[]
        for j,i in enumerate(ids):
            w=low[i]
            if j and (fence(i) or w in ARTICLE):break
            if not j and (w in PUNCT|MARKERS|JOIN|blocked|BE|HAVE|AUX):break
            out.append(i)
        return tuple(out)
    def left_operands(ids):
        # Candidate nominal spans immediately preceding a sense anchor. A
        # comma, conjunction or operator closes a structural island. Earlier
        # comma-separated names are retained as scope alternatives, not aliases.
        cuts=[j for j,i in enumerate(ids) if low[i] in PUNCT|JOIN]
        spans=[];start=0
        for j in cuts+[len(ids)]:
            chunk=ids[start:j];start=j+1
            if not chunk:continue
            # An explicitly marked contextual preface is not a participant.
            if low[chunk[0]] in MARKERS:continue
            # Use the maximal terminal nominal suffix; do not skip through
            # modality, negation, another verb, or infinitival scope.
            at=0
            for k,i in enumerate(chunk):
                if low[i] in ARTICLE or low[i] in PRONOUN:at=k
            part=tuple(chunk[at:])
            if any(fence(i) for i in part if low[i] not in PRONOUN):continue
            spans.extend(operand(part))
        return spans

    proposed=[]
    def bind(*operands):
        return tuple((o.binding,o.ref) for o in operands if o.binding)

    def add(node,ids,anchor,sense,occ=False,prior=0.,scope_open=False,lexical=True,bindings=(),learning_basis=()):
        if len(proposed)>=limit:result['exhausted']=True;return
        proposed.append(Candidate(node,tuple(sorted(set(ids)|{anchor})),anchor,sense,occ,prior,scope_open,lexical,bindings,learning_basis))

    for pos,i in enumerate(active):
        w=low[i];before=active[:pos];after=active[pos+1:]
        if _anchor is not None and before:continue
        if not before and _anchor is None:continue
        # Unary frames have no right participant; native arity is authoritative.
        if not after and _reference_hints is None:continue
        lexical=w in BE|HAVE or w in world.forms
        # A novel action sense is only proposed for an exact situated
        # participant--open-word--participant island. Inflection supplies a
        # weak event hypothesis, never a learned lexical identity.
        hints=(_surface_hints or {}).get(w,())
        unknown_action=(not lexical and w.isalpha() and len(w)>3 and (w.endswith('ed') or hints) and w not in world.seed['kinds'] and w not in blocked|MARKERS|JOIN|ARTICLE|PRONOUN)
        if not lexical and not unknown_action:continue
        prior_words={low[j] for j in before}
        if prior_words&(blocked|report_forms|intent_forms|{'please'}) or before and low[before[-1]] in {'to'}|AUX:
            reject('governing_scope');continue
        subjects=[Operand(_anchor,(),None,2)] if _anchor is not None else left_operands(before)
        if not subjects:continue
        expression=world.seed.get('predicate_expressions',{}).get(w)
        if expression is not None:
            # The native constructor owns a learned composition's argument
            # shape. Enumerating its carrier's roles would erase nested
            # inspection, negation or effects from this alternative path.
            for subject in subjects:
                if subject.indices!=tuple(before):continue
                trial=world.fork();trial.interpretation_refs.clear();gg=Grounder(trial)
                try:
                    node=gg.pred(subject.ref,[tokens[i],*(tokens[j] for j in after)],
                                 text,scoped=True)
                    if (trial.entities!=world.entities or trial.claims!=world.claims
                            or trial.history!=world.history or trial.events!=world.events):
                        raise Gap('expression_proposal_changed_world')
                    from .language import unresolved
                    from .reasoning import free_vars
                    if unresolved(node) or free_vars(node) or not constraints(trial,node):
                        raise Gap('expression_proposal_unresolved')
                    completed=w in world.seed['completed_forms']
                    occurrence=False
                    if completed:
                        from .composition import completed_query
                        node=completed_query(trial,node)
                    add(node,subject.indices+tuple(after),i,
                        expression.get('id','learned_expression'),occurrence,
                        prior=3.+subject.evidence,bindings=bind(subject),
                        learning_basis=tuple(dict.fromkeys(trial.interpretation_refs)))
                except (Gap,WorkLimit,TypeError,ValueError,KeyError) as exc:
                    reject('expression:'+str(exc))
            continue
        # A nonadjacent left operand has competing ownership. Score it, but
        # cannot certify it. No arbitrary selection of a subject from a list.
        first=prefix(after)
        if not first:
            if after or not lexical or w in BE|HAVE:continue
            for frame in tuple(dict.fromkeys((world.forms[w],*alternate_frames(world.seed,w,world.forms[w])))):
                spec=world.seed["frames"][frame]
                if len(spec["roles"])!=1 or "meaning" in spec["roles"].values():continue
                for subject in subjects:
                    if subject.indices!=tuple(before):continue
                    for n in role_assignments(world,frame,[subject.ref],limit=64):
                        completed=world.chronological and w in world.seed["completed_forms"] and not spec.get("stative") and actual_instance(world,subject.ref,world.step)
                        add(n,subject.indices,i,frame,completed,prior=2.+subject.evidence,bindings=bind(subject))
            continue
        # Exact category alternative ownership is itself a hypothesis if the
        # connective occurs after an unresolved modifier. Preserve both
        # analyses; never unwrap an alternative into a positive assertion.
        rest=after[len(first):];alternative=None;alt_open=False;wrapper=()
        # The existing seed describes category wrappers as native subtype
        # relations. Consume their operand, not the word "kind" as a type.
        if _category_wrappers and w in BE and len(first)==2 and low[first[0]] in ARTICLE and rest:
            relation=world.seed.get('nominal_relations',{}).get(low[first[1]],{})
            if relation.get('relation')=='subtypes_of' and low[rest[0]]==relation.get('marker'):
                tail=prefix(rest[1:])
                if tail:
                    wrapper=first+(rest[0],);first=tail;rest=rest[1+len(tail):]
        if unknown_action and (rest or len(subjects)!=1 or subjects[0].indices!=tuple(before) or not actual_instance(world,subjects[0].ref) or not all(actual_instance(world,o.ref) for o in operand(first)) or not operand(first)):
            continue
        for k,j in enumerate(rest):
            if low[j]=='or' and k+1<len(rest) and low[rest[k+1]] in ARTICLE:
                if any(low[x] in {'that','which','who',',',';'} for x in rest[:k]):break
                tail=rest[k+1:]
                # Seeded type/kind/sort-of wrappers are ordinary category
                # operators. Consume their explicit operand, not the wrapper.
                skip=0
                if len(tail)>=4 and low[tail[0]] in ARTICLE and low[tail[1]] in world.seed.get('nominal_relations',{}) and low[tail[2]]=='of':skip=3
                second=prefix(tail[skip:]);opts=list(operand(second,kind_only=True))
                follow=tail[skip+len(second):]
                if len(second)>1 and follow and low[follow[0]] in MARKERS and low[second[-1]].endswith(('ed','ing')):
                    opts.extend(operand(second[:-1],kind_only=True))
                if opts:alternative=(j,tail[:skip],opts);alt_open=k>0
                break
        if w in BE and len(subjects)>1 and 'or' in prior_words and not prior_words.intersection(set(world.forms)|BE|HAVE):
            for o in operand(first,kind_only=True):
                if low[first[0]] not in ARTICLE:continue
                ns=tuple(atom('isa',subject=s.ref,kind=o.ref) for s in subjects)
                if len(set(ns))>1:
                    add(Form('or',tuple(dict.fromkeys(ns))),tuple(j for s in subjects for j in s.indices)+tuple(j for j in before if low[j] in JOIN)+o.indices,i,'classification.subject_alternative',prior=4.,scope_open=True,bindings=bind(*subjects))
            continue
        # Multiple bindings of exactly the same source pronoun are role
        # uncertainty, not an unowned grammatical scope. Keep all bindings.
        same_reference_span=(_reference_scope and len(subjects)>1 and all(o.binding for o in subjects)
                             and len({(o.indices,o.binding) for o in subjects})==1)
        for s in subjects:
            adjacent=not before or s.indices[-1]==before[-1];scope_open=not adjacent or (len(subjects)>1 and not same_reference_span)
            subject_fit=(1.5 if adjacent else 0.)+s.evidence*1.1
            # Explicitly governed scope before the chosen participant is not
            # erased by choosing a smaller span. For local earlier independent
            # clauses only the hypothesis, not a fact, is returned.
            if w in BE:
                # Be has state and classification senses. Native properties
                # are competitors; article evidence favors category identity.
                opts=list(operand(first,kind_only=True))
                if _graph and len(first)>1 and rest and low[rest[0]] in MARKERS and low[first[-1]].endswith(('ed','ing')):
                    # A postnominal participle competes with the compound
                    # reading. The known head and evidence boundary rank it;
                    # no new lexical category or subtype is asserted.
                    opts.extend(operand(first[:-1],kind_only=True))
                for o in opts:
                    n=atom('isa',subject=s.ref,kind=o.ref);ids=s.indices+wrapper+o.indices
                    if not wrapper and low[first[0]] not in ARTICLE and not o.evidence:continue
                    prior=2.+(2. if low[first[0]] in ARTICLE else 0.)+subject_fit
                    if _graph:prior+=1.5*o.evidence
                    if alternative:
                        j,alt_wrapper,others=alternative
                        for other in others:
                            alt=atom('isa',subject=s.ref,kind=other.ref)
                            boundary_bonus=1.5 if len(other.indices)<max(len(x.indices) for x in others) else 0.
                            add(Form('or',(n,alt)),ids+(j,)+tuple(alt_wrapper)+other.indices,i,'classification.alternative',prior=prior+1.+boundary_bonus,scope_open=scope_open or alt_open,bindings=bind(s,o,other))
                        if not alt_open:continue
                    # A bare or/and immediately after the operand owns an
                    # unresolved coordinated category; no single fact.
                    if rest and low[rest[0]] in JOIN:continue
                    add(n,ids,i,'classification',prior=prior,scope_open=scope_open or bool(alternative),bindings=bind(s,o))
                if len(first)==1 and low[first[0]] in world.seed['properties']:
                    dim,val=world.seed['properties'][low[first[0]]]
                    # Seed property values may be serialized native terms (e.g.
                    # colors). Decode at the semantic boundary, as Grounder does.
                    # A coordinated property is not an independent state.
                    if rest and low[rest[0]] in JOIN:continue
                    if isinstance(val,dict):val=decode(val)
                    add(world.normalize(atom('state',subject=s.ref,dimension=dim,value=val)),s.indices+first,i,'state',prior=4.+subject_fit,scope_open=scope_open,bindings=bind(s))
            elif w in HAVE:
                for o in operand(first,kind_only=True,count_allowed=True):
                    if o.count is None:continue
                    n=atom('count_bound',subject=s.ref,object=o.ref,count=Number(o.count),order=Ref('minimum','order'))
                    if rest and low[rest[0]] in JOIN:
                        if not _graph:continue
                        # Reapply the same native operand contract to a
                        # coordinated slot; the connective owns its scope.
                        nodes=[n];ids=list(s.indices+o.indices);tail=rest;op=low[tail[0]];valid=True
                        while tail and low[tail[0]] in JOIN:
                            if low[tail[0]]!=op:valid=False;break
                            nxt=prefix(tail[1:]);choices=[a for a in operand(nxt,kind_only=True,count_allowed=True) if a.count is not None]
                            if len(choices)!=1:valid=False;break
                            other=choices[0];nodes.append(atom('count_bound',subject=s.ref,object=other.ref,count=Number(other.count),order=Ref('minimum','order')))
                            ids.extend((tail[0],*other.indices));tail=tail[1+len(nxt):]
                        if valid and len(nodes)>1:add(Form(op,tuple(nodes)),ids,i,'possession.quantity',prior=4.+subject_fit,scope_open=scope_open,bindings=bind(s))
                        continue
                    add(n,s.indices+o.indices,i,'possession.quantity',prior=4.+subject_fit,scope_open=scope_open,bindings=bind(s))
            else:
                # Every attested native frame for the anchor competes. Role
                # allocation uses the existing type constraints, not POS tags.
                senses=(tuple(dict.fromkeys((world.forms[w],*alternate_frames(world.seed,w,world.forms[w])))) if lexical else
                        tuple(f for f,sp in world.seed['frames'].items() if len(sp['roles'])==2 and not sp.get('stative') and not sp.get('derived_expression') and sp.get('forms') and (w.endswith('ed') or f in hints)))
                for frame in senses:
                    spec=world.seed['frames'][frame]
                    if 'meaning' in spec['roles'].values() or len(spec['roles'])>4:continue
                    parts=[operand(first)]
                    j=len(first)
                    # Marker inventory comes from the frame's lexical valency.
                    markers={m for p in spec.get('pattern',[]) if isinstance(p,list) for m in p}|set(spec.get('marked_roles',{}))
                    mark_ids=[]
                    while j<len(after) and low[after[j]] in markers and len(parts)<3:
                        mark_ids.append(after[j]);j+=1;piece=prefix(after[j:])
                        if not piece:break
                        parts.append(operand(piece));j+=len(piece)
                    if len(spec['roles'])==1:continue  # open in this prototype
                    if len(parts)+1!=len(spec['roles']) or any(not p for p in parts):continue
                    for objs in product(*parts):
                        args=(s,)+objs
                        if any(x.count is not None for x in args):continue
                        # Exact known lexical valency may constrain roles, rather than
                        # rank a physically possible reversal as an interpretation.
                        # Unknown senses, incomplete islands and chronological
                        # simulation retain the original enumeration.
                        order=['subject']+[p for p in spec.get('pattern',[]) if isinstance(p,str) and p in spec['roles'] and p!='subject']
                        exact=(_ordered_lexical and lexical and not world.chronological and not scope_open
                               and s.indices==tuple(before) and j==len(after) and len(order)==len(spec['roles'])
                               and set(order)==set(spec['roles']) and len(order)==len(args)
                               and not mark_ids and all(isinstance(p,str) for p in spec.get('pattern',[])))
                        try:nodes=role_assignments(world,frame,[x.ref for x in args],order=order if exact else None,limit=64)
                        except Gap as exc:reject(str(exc));continue
                        ids=tuple(x for a in args for x in a.indices)+tuple(mark_ids)
                        for n in nodes:
                            roles=dict(n.roles)
                            # Existing lexical valency gives a weak ordering
                            # preference, while actual types can rule it out.
                            order=['subject']+[p for p in spec.get('pattern',[]) if isinstance(p,str) and p in spec['roles'] and p!='subject']
                            match=sum(roles.get(r)==a.ref for r,a in zip(order,args))
                            completed=not scope_open and world.chronological and (w in world.seed['completed_forms'] or unknown_action) and not spec.get('stative') and all(actual_instance(world,a.ref,world.step) for a in args)
                            add(n,ids,i,frame,completed,prior=1.+match+subject_fit,scope_open=scope_open,lexical=lexical,bindings=bind(*args))
        if result['exhausted']:break

    if _proposals:
        return {**result,"proposals":tuple(proposed),"tokens":tokens}

    # Simulate native roots; no query target influences generation or scoring.
    # Repeated semantic candidates are deduplicated after scoring, not before.
    # Each simulation sees the same pre-state and is discarded afterwards.
    ranked={}
    for p in proposed:
        result['attempted']+=1
        if not constraints(world,p.node):reject('native_constraints');continue
        features={'surface_anchor':3. if p.lexical_support else -3.,'consumed_evidence':len(p.indices)*.55,'lexical_valency':p.prior,'typed_fit':0.,'guard_fit':0.,'state_change':0.,'open_scope':-4. if p.scope_open else 0.,'contradiction':0.,'observed_outcome':0.}
        spec=world.seed['frames'].get(p.sense);roles=dict(p.node.roles) if isinstance(p.node,Atom) else {}
        if spec:
            features['typed_fit']=sum(.8 if world.compatibility(roles[r],k) is True else -.7 for r,k in spec['roles'].items() if k!='entity')
            if p.occurrence:
                guards=guard_checks(spec,roles,lambda r,d:world.values(r,d,world.step))
                if any(x['status']=='violated' for x in guards):reject('native_guard_violation');continue
                features['guard_fit']=sum(.7 for x in guards if x['status']=='satisfied')
        trial=world.fork();trial.step+=1;trial.input_id='hypothetical:meaning-search';trial.interpretation_refs.clear();trial.holes.clear()
        try:
            trial.admit(p.node,text,occurrence=p.occurrence)
            audit=verify_transitions(trial)
            if not audit['valid']:reject('native_transition_audit');continue
        except (Gap,WorkLimit,ValueError,TypeError,KeyError) as exc:reject('simulation:'+str(exc));continue
        # Changes are actual simulated native writes, not a language reward.
        if p.occurrence:
            features['state_change']=min(2.,sum(len(v) for v in trial.history.values())-sum(len(v) for v in world.history.values()))*.4
        # Compare against independent supplied AFTER observations, not the
        # evaluation question and not the just-admitted hypothesis itself.
        # An observation already true before the trial earns no agreement.
        if p.occurrence:
            for ref,slot,value in observations:
                prior={v for v,_ in world.values(ref,slot,world.step)}
                after={v for v,_ in trial.values(ref,slot,trial.step)}
                if after=={value} and prior!={value}:features['observed_outcome']+=5.
                elif after and value not in after:features['observed_outcome']-=5.
        # A contradiction in prior knowledge is a penalty, not a ban on new
        # knowledge. No self-confirming proof from the hypothesized root is
        # used as a score. Native admission checks consistency/contracts.
        if isinstance(p.node,Atom) and p.node.predicate=='isa':
            if world.compatibility(roles['subject'],roles['kind'].name) is False:features['contradiction']=-4.
        score=sum(features.values());selected=set(p.indices);spans=[];start=None
        # Gaps carry original offsets, including parentheticals and modifiers.
        for j in range(len(tokens)+1):
            if j<len(tokens) and j not in selected:
                if start is None:start=j
            elif start is not None:
                spans.append((tokens[start].start,tokens[j-1].end));start=None
        row={'meaning':encode(p.node),'sense':p.sense,'score':round(score,6),'features':features,'scope_open':p.scope_open,'lexical_support':p.lexical_support,'surface':low[p.anchor],'occurrence':p.occurrence,'selected':[(tokens[j].start,tokens[j].end) for j in p.indices],'deferred':spans,'simulation_valid':True,'support_verified':False}
        if p.learning_basis:row['learning_basis']=list(p.learning_basis)
        # Existing nominal contracts generate a possible missing premise.
        # It is never inserted into the base simulation or persistent world.
        from .nominals import shape
        premises=set()
        for a in atoms(p.node):
            for _,ref in a.roles:
                if isinstance(ref,Ref) and ref.sort=='kind':
                    sh=shape(world.seed,ref.name)
                    if sh and not sh['blocked'] and not sh['licensed'] and world.compatibility(ref,sh['head']) is not True:
                        premises.add(atom('isa',subject=ref,kind=Ref(sh['head'],'kind')))
        row['possible_premises']=[encode(n) for n in sorted(premises,key=repr)]
        key=semantic_key(p.node),p.occurrence
        if key not in ranked or row['score']>ranked[key]['score']:ranked[key]=row
    rows=sorted(ranked.values(),key=lambda x:(-x['score'],repr(x['meaning'])))
    result['ranked']=rows[:rank_limit];result['candidate_count']=len(rows)
    if rows and not result['exhausted']:
        margin=rows[0]['score']-rows[1]['score'] if len(rows)>1 else None
        result['margin']=margin
        if not rows[0]['lexical_support'] and rows[0]['features']['observed_outcome']<=0:
            result['status']='unknown_sense_requires_evidence'
        elif margin is None or margin>=.75:
            result['winner']=rows[0];result['status']='preferred_hypothesis'
        else:result['status']='ambiguous'
    return result


def fork_hypothesis(world, text, candidate, *, assumptions=()):
    """Materialize a preferred interpretation only in a disposable world.

    Conditional proofs are useful for comparison, not certification of the
    linguistic hypothesis. Explicit assumptions must have been proposed by
    this candidate; no guessed premise leaks into the original state.
    """
    if not candidate or candidate.get('support_verified') is not False:
        raise Gap('meaning_search_candidate')
    allowed=[decode(p) for p in candidate.get('possible_premises',())]
    if any(p not in allowed for p in assumptions):raise Gap('unproposed_meaning_premise')
    trial=world.fork();trial.step+=1;trial.input_id='hypothetical:meaning-search';trial.interpretation_refs.clear();trial.holes.clear()
    trial.interpretation_refs.extend(candidate.get('learning_basis',()))
    node=decode(candidate['meaning'])
    # Keep the original omitted spans inside the hypothetical native root.
    from .situations import admit_source_meaning
    refs=[dict(a.roles).get('subject') for a in atoms(node)]
    owner=refs[0] if refs and isinstance(refs[0],Ref) and all(r==refs[0] for r in refs) else None
    gaps=[]
    for a,b in candidate['deferred']:
        if not 0<=a<b<=len(text):raise Gap('meaning_search_span')
        roles={'surface':text[a:b],'start':Number(a),'end':Number(b),'reason':'meaning_search_attachment'}
        if owner is not None:roles['subject']=owner
        gaps.append(atom('unresolved_fragment',**roles))
    root=Form('and',(node,*gaps)) if gaps else node
    admit_source_meaning(trial,root,text,set(trial.entities),candidate['occurrence'])
    for p in assumptions:
        trial.step+=1;trial.input_id='hypothetical:meaning-premise';trial.admit(p,'Hypothetical nominal premise, not source evidence.')
    return trial
