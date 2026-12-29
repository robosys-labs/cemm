"""Proof-carrying decisions. A response never consults the offered option set."""
from __future__ import annotations
from dataclasses import dataclass,asdict,replace
from .questions import Compiler
from .journal import digest
from .logic import soft_coverage_ok
from .situation import key,unique

@dataclass(frozen=True,slots=True)
class Decision:
    status:str
    value:object=None
    evidence:tuple=()
    alternatives:tuple=()
    missing:tuple=()
    positive:tuple=()
    negative:tuple=()
    plan_hash:str=''
    candidate_hash:str=''
    proof_hash:str=''
    semantic_hash:str=''
    program:tuple=()
    proofs:tuple=()
    truncated:bool=False
    probabilities:tuple=()
    spans:tuple=()
    route:str='native'
    reasoning:object=None
    term_coverage:tuple=()
    probes:tuple=()
    hole_bindings:tuple=()
    @property
    def estimate(self):
        if self.reasoning is None:return self.value
        head=self.reasoning.distribution.leader
        return head.value if head and head.weight>0 else None
    @property
    def confidence(self):
        if self.reasoning is None:return 0.
        head=self.reasoning.distribution.leader
        return head.weight if head else 0.
    @property
    def coverage(self):
        return self.reasoning.coverage if self.reasoning else 0.
    @property
    def clarification(self):
        if self.status=='disputed':return 'The reports disagree. Which source or occurrence do you mean?'
        if self.status=='unresolved':return 'Which do you mean, '+' or '.join(map(str,self.alternatives))+'?'
        return None


def option_key(text,scalar=None,polar=None):
    if isinstance(text,bool):
        if polar:return polar[0] if text else polar[1]
        from .construction import Lexicon
        _p=Lexicon.default().data.get('polar_answers',{})
        return _p.get('true' if text else 'false',str(text).casefold())
    x=key(str(text))
    n=scalar(x) if scalar else None
    return str(n) if n is not None else x


def select(d,options,scalar=None,language=None):
    _polar=None
    if language:
        _p=language.lexicon.data.get('polar_answers',{})
        if _p:_polar=(_p.get('true',''),_p.get('false',''))
    if d.value is None or d.status not in ('supported','contradicted','hypothesis'):return None
    if d.status=='hypothesis':
        def without_subject(x):
            words=option_key(x,scalar,_polar).split()
            # A leading third-person pronoun is subject agreement, not
            # part of the answer's identity: strip it when this
            # language's curriculum tags it as such.
            if (words and language
                    and language.lexicon.word(words[0]).has(
                        'person_ref','plural_ref','subject_ref')
                    and not language.lexicon.word(words[0]).has(
                        'first_person','second_person')):
                return ' '.join(words[1:])
            return ' '.join(words)
        hits=[i for i,x in enumerate(options) if without_subject(x)==without_subject(d.value)]
        return hits[0] if len(hits)==1 else None
    matched=[i for i,x in enumerate(options)
             if option_key(x,scalar,_polar)==option_key(d.value,scalar,_polar)]
    return matched[0] if len(matched)==1 else None


def evidence_of(rows):
    return unique(e.source for row in rows for e in row.evidence)

def _specific_spatial(v,qualifier):
    """A specific positional qualifier in this language, as declared
    by the curriculum's ``spatial_qualifiers.positional`` vocabulary
    (locative forms that locate a bearer rather than traversing,
    containing, or merely marking generic location)."""
    lang=getattr(v,'language',None)
    if not lang or not qualifier:return False
    form=key(str(qualifier))
    positional=set(lang.lexicon.data.get('spatial_qualifiers',{}).get('positional',()))
    return form in positional


def answer(v,question):
    from .open_model import interpret
    from .draft import Draft
    compiler=Compiler(v)
    requests=unique(compiler.compile(question))
    delayed=unique(Draft(v).plans(question)) if compiler.unknown or not requests else ()
    plans=tuple(r.plan for r in (*requests,*delayed))
    # Material coverage is audited independently of truth execution.  It is
    # positive evidence for completion, not an admission gate: candidates
    # which fail the audit remain live at their continuously measured surface
    # coverage in ``interpret``.
    from .proof import covers_question
    candidates=(*requests,*delayed)
    def topology(terms):
        kinds={term[0] for term in terms}
        names={name for name,atoms in (
            ('path',{'path','path_qualifier'}),
            ('path_qualified',{'path_qualifier'}),
            ('content',{'content','content_frame','content_predicate'}),
            ('ordinal',{'ordinal','ordinal_event'}),
            ('quantity',{'quantity','quantity_window','historical_quantity','inventory'}),
            ('cause',{'cause','causal_link'}),
            # A historical-state term is also used as a scoped perspective
            # fallback and therefore does not by itself prove that the
            # question requested a temporal boundary.  Explicit endpoint and
            # interval terms do.
            ('temporal',{'boundary_state','state_window','temporal'}),
        ) if kinds&atoms}
        if any(term[0] in ('role','frame_role') and len(term)==4 and
               term[2]=='result' and term[3]!='?answer' for term in terms):
            names.add('result_host')
        return frozenset(names)
    def _solve(plan):
        return v.k.solve_partial(plan) if getattr(plan,'soft',()) else v.k.solve(plan)
    def executable(request):
        if _solve(request.plan):return True
        opposite=request.opposite()
        if opposite and v.k.solve(opposite):return True
        # Time-scoped and modal states have an explicit negative witness
        # channel in ``execute``.  Completeness must inspect the same channel;
        # otherwise a fully reconstructed false question is mislabeled as a
        # partial hypothesis merely because its functional opposite is absent.
        terms=request.plan.constraints
        target=terms[-1] if terms else ()
        if request.polar and target and target[0] in ('state','boundary_state'):
            from .nucleus import QueryPlan
            explicit=QueryPlan(request.plan.select,
                               (*terms[:-1],('not',target)))
            return bool(v.k.solve(explicit))
        return False
    # Rich topology is evidence only after it has executable consequences *and*
    # accounts for the material question.  Previously we unioned topology from
    # every executable rival before coverage auditing.  Incomparable readings
    # such as {ordinal} and a shallow {temporal} reinterpretation then required
    # one impossible plan containing both, withholding a certificate from a
    # fully reconstructed coordinated ordinal.  Keep all rivals live, but let
    # only covered ones establish the topology a complete candidate must carry.
    def _covered(request):
        if not covers_question(v,question,(request.plan.constraints,)):
            return False
        if not getattr(request.plan,'soft',()):
            return True
        # Defeasible coverage: a plan with soft terms is covered only
        # when some execution satisfies every soft term.  Unknown or
        # violated terms demote it (Reading coverage < 1, no complete
        # certificate) without erasing its executable value.
        return any(getattr(row,'coverage',())
                   and all(s=='satisfied' for _,s in row.coverage)
                   for row in _solve(request.plan))
    covered={r.plan.constraints:_covered(r)
             for r in candidates if executable(r)}
    native=frozenset().union(*(topology(r.plan.constraints) for r in candidates
                               if topology(r.plan.constraints) and
                               covered.get(r.plan.constraints,False)))
    complete=({r.plan.constraints:1. for r in candidates
               if (not native or native<=topology(r.plan.constraints)) and
               executable(r) and
               covered.get(r.plan.constraints,False)}
              )
    # Complete execution is a witness channel. The other readings, including
    # those with empty denotations, enter the same reconstruction every time.
    def warrant(completion=None):
        if delayed and not requests and not (compiler.context or compiler.negative or compiler.ordinal is not None):
            return replace(execute(v,delayed,compiler.unknown,completion,complete),route='deferred')
        return execute(v,requests,compiler.unknown,completion,complete)
    return interpret(v,question,plans,warrant,complete)


def execute(v,requests,unknown=(),completion=None,complete=None):
    """Execute every live inverse reconstruction with its admitted mass.

    ``completion`` is computed independently by the open reconstruction
    layer from source-word accounting, satisfied graph obligations and live
    world likelihood.  It is deliberately continuous: an incomplete parse
    can still answer as a hypothesis and can gain or lose support after later
    identity evidence.  Direct callers which already supply a QueryPlan keep
    the historical unit prior.
    """
    completion=completion or {}
    complete=complete or {}
    plan_hash=digest([asdict(r) for r in requests])
    solutions=[]
    conflicts=[]
    admitted_by_plan={}
    def _relaxed(plan):
        # Execution-level relaxation ladder: demote bound referential
        # role terms to soft label terms (head token of the grounded
        # entity's label), absent operators to soft equivalence sets,
        # and scalar-bound amount terms to soft scalar checks, then
        # retry.  Kernel terms (scope/sign/time/episode) stay hard;
        # only zero-violated relaxations are used.
        _lang=getattr(v,'language',None)
        _soft=list(getattr(plan,'soft',()))
        _hard=[];_changed=False
        _claim_ops={c.op for c in v.claims}
        _scalar_amt={str(_t[1]):_t[2] for _t in plan.constraints
                     if len(_t)==3 and _t[0]=='scalar'}
        for _t in plan.constraints:
            if len(_t)==3 and _t[0]=='scalar':
                continue
            if len(_t)==3 and _t[0]=='event' and str(_t[2]) not in _claim_ops:
                _ops=set()
                if _lang is not None:
                    _root=_lang.lexicon.lemma.get(str(_t[2]),str(_t[2]))
                    _ops|={str(x).casefold() for x in
                           _lang.lexicon.groups.get(_root,())}
                    _ops|={str(x).casefold() for x in
                           _lang.lexicon.groups.get(str(_t[2]),())}
                    _morph=getattr(_lang.lexicon,'morph',None)
                    if _morph is not None:
                        _want={str(x).casefold() for x in _morph.lemmas(str(_t[2]))}
                        _ops|={str(c).casefold() for c in _claim_ops
                               if str(_t[2]).casefold() in _morph.lemmas(str(c))
                               or str(c).casefold() in _want}
                    # Shared acquisition classes are equivalence
                    # evidence of the same standing as a declared
                    # group: an absent acquisition operator whose
                    # acquisition tags (acquire/receive/take) overlap
                    # a witnessed operator in at least two may demote
                    # to it.  Other paraphrase families (motion,
                    # transfer, possession) keep the declared-
                    # equivalence discipline and abstain.
                    _acq={'acquire','receive','take'}
                    _ptags=_acq & _lang.lexicon.word(str(_t[2])).tags
                    if len(_ptags)>=2:
                        for _c in _claim_ops:
                            _ctags=_acq & _lang.lexicon.word(str(_c)).tags
                            if len(_ptags&_ctags)>=2:_ops.add(str(_c).casefold())
                _ops={o for o in _ops if o in _claim_ops}
                if _ops:
                    _soft.append(('soft','op',_t[1],','.join(sorted(_ops))))
                    _changed=True
                    continue
            if (len(_t)==4 and _t[0] in ('role','participant','frame_role')
                    and str(_t[3]) in _scalar_amt):
                _soft.append(('soft','scalar',_t[1],str(_scalar_amt[str(_t[3])])))
                _changed=True
                continue
            if (len(_t)==4 and _t[0] in ('role','participant','frame_role')
                    and not str(_t[3]).startswith('?')
                    and str(_t[3]) in v.k.entities):
                _toks=key(str(v.display(_t[3]) or '')).split()
                if _toks:
                    _tok=_toks[-1]
                    if _lang is not None:
                        _tok=_lang.lexicon.singular_word(_tok)
                    _soft.append(('soft','label_role',_t[1],_t[2],_tok))
                    _changed=True
                    continue
            _hard.append(_t)
        if not _changed:return None
        return replace(plan,constraints=tuple(_hard),soft=tuple(_soft))
    for req in requests:
        if req.meaning and not req.meaning.covered(req.plan.constraints):continue
        pos=v.k.solve_partial(req.plan) if getattr(req.plan,'soft',()) else v.k.solve(req.plan)
        if not pos and not req.polar:
            _relaxed_plan=_relaxed(req.plan)
            if _relaxed_plan is not None:
                _rrows=v.k.solve_partial(_relaxed_plan)
                _rrows=tuple(x for x in _rrows
                             if getattr(x,'coverage',())
                             and all(_s!='violated' for _t,_s in x.coverage))
                if _rrows:pos=_rrows
        if not pos and not req.polar:
            # Answer-port substitution: the compiled answer port may
            # name a role the witnessed claims do not carry for this
            # operator (asked as item, witnessed as location).  Retry
            # with the answer on each witnessed participant role of
            # the same operator, as a soft term; zero-violated only.
            _ev_ops=[_t[2] for _t in req.plan.constraints
                     if len(_t)==3 and _t[0]=='event']
            _ans_terms=[_t for _t in req.plan.constraints
                        if len(_t)==4 and _t[0] in ('role','participant','frame_role')
                        and _t[3]=='?answer']
            _shape=getattr(req.plan,'answer_shape','')
            _onset=False
            _lang2=getattr(v,'language',None)
            if _lang2 is not None:
                _onset=any(_lang2.lexicon.classes(str(_op))
                           & {'aspect:onset','aspectual','onset'}
                           or _lang2.lexicon.word(str(_op)).has(
                               'aspect:onset','aspectual')
                           for _op in _ev_ops)
            if (_ev_ops and _ans_terms and _ans_terms[0][2] not in ('actor','amount')
                    and (_shape=='entity'
                         or (_ans_terms[0][2]=='time' and _onset))):
                _witnessed_ports=set()
                for _c in v.claims:
                    if _c.op in _ev_ops and _c.sign>0 and not _c.context:
                        _witnessed_ports|={_p for _p,_x in _c.roles}
                for _alt in ('location','to','item','origin','instrument','purpose'):
                    if (_shape!='entity'
                            and not (_alt=='item'
                                     and _ans_terms[0][2]=='time' and _onset)):
                        continue
                    if not pos and _alt in _witnessed_ports:
                        _at=_ans_terms[0]
                        if _at[2]==_alt:continue
                        _new_hard=tuple(_t for _t in req.plan.constraints if _t is not _at)
                        _new_soft=tuple(getattr(req.plan,'soft',()))+(('soft','role',_at[1],_alt,'?answer'),)
                        _alt_plan=replace(req.plan,constraints=_new_hard,soft=_new_soft)
                        _rrows=v.k.solve_partial(_alt_plan)
                        _rrows=tuple(x for x in _rrows
                                     if getattr(x,'coverage',())
                                     and all(_s!='violated' for _t,_s in x.coverage))
                        if _shape!='entity' and _rrows and _lang2 is not None:
                            # Onset time answers must not land on a
                            # proper place fill (began in England):
                            # a proper fill needs time evidence of
                            # its own to count as the onset time.
                            def _time_fill(row):
                                _ent=dict(row.bindings).get('?answer')
                                _lab=str(v.labels.get(_ent,'') or '')
                                _ws=[_lang2.lexicon.word(_t)
                                     for _t in _lab.casefold().split()]
                                if not _ws:return False
                                if any(_w.has('time','time_hint','number',
                                              'ordinal') for _w in _ws):
                                    return True
                                if any(ch.isdigit() for ch in _lab):
                                    return True
                                return not _lang2.lexicon.proper_surface(_lab)
                            _rrows=tuple(x for x in _rrows if _time_fill(x))
                        if _rrows:pos=_rrows
        anti=req.opposite()
        neg=v.k.solve(anti) if anti else ()
        admitted=max(0.,min(1.,float(completion.get(req.plan.constraints,1.))))
        admitted_by_plan[req.plan.constraints]=max(
            admitted_by_plan.get(req.plan.constraints,0.),admitted)
        if admitted<1.:
            pos=tuple(replace(x,probability=x.probability*admitted) for x in pos)
            neg=tuple(replace(x,probability=x.probability*admitted) for x in neg)
        if getattr(req.plan,'soft',()):
            # Soft evidence scales mass: satisfied terms count fully,
            # unknown terms half (present in the question, absent in
            # the world), violated terms not at all.  A ranking
            # signal, never a calibrated probability.
            def _soft_factor(x):
                cov=getattr(x,'coverage',())
                if not cov:return 1.
                return sum(1. if s=='satisfied' else .5 if s=='unknown' else 0.
                           for _,s in cov)/len(cov)
            pos=tuple(replace(x,probability=x.probability*_soft_factor(x)) for x in pos)
        pos=tuple(x for x in pos if x.probability>0.)
        neg=tuple(x for x in neg if x.probability>0.)
        target=req.plan.constraints[-1] if req.plan.constraints else ()
        if req.polar and target and target[0] in ('state','boundary_state'):
            from .nucleus import QueryPlan
            explicit=QueryPlan(req.plan.select,(*req.plan.constraints[:-1],('not',target)))
            neg=unique((*neg,*v.k.solve(explicit)))
        if any(getattr(x,'truncated',False) for x in (*pos,*neg)):
            return Decision('incomplete',missing=('assignment budget',),truncated=True,semantic_hash=v.semantic_hash,plan_hash=plan_hash,candidate_hash=digest([]))
        if req.negate:pos,neg=neg,pos
        if not req.polar:
            overlap={x.value for x in pos}&{x.value for x in neg}
            # A weak alternate reconstruction must not veto a substantially
            # better grounded one.  Preserve a dispute only while the two
            # readings remain genuinely competitive.
            for value in tuple(overlap):
                positive=max((x.probability for x in pos if x.value==value),default=0.)
                negative=max((x.probability for x in neg if x.value==value),default=0.)
                if positive>negative*2:
                    neg=tuple(x for x in neg if x.value!=value);overlap.discard(value)
                elif negative>positive*2:
                    pos=tuple(x for x in pos if x.value!=value);overlap.discard(value)
            if overlap:
                conflicts.extend((req,x) for x in (*pos,*neg) if x.value in overlap)
            # A question with an open port needs a positive witness.
            if not overlap:neg=()
        if pos or neg:solutions.append((req,pos,neg))
    base=dict(plan_hash=plan_hash,semantic_hash=v.semantic_hash)
    if not solutions:
        gaps=[gap for req in requests if (gap:=v.k.unresolved_role(req.plan))]
        if gaps:
            role,operator,evidence=gaps[0]
            sources=unique(e.source for e in evidence)
            return Decision('unresolved',evidence=sources,
                            missing=(f'unknown {role} of {operator}',),
                            program=tuple(r.plan.constraints for r in requests),
                            candidate_hash=digest([role,operator,sources]),**base)
        missing=tuple(sorted(unknown)) or ('no supported binding' if requests else 'no grounded construction',)
        return Decision('unknown',missing=missing,program=tuple(r.plan.constraints for r in requests),
                        candidate_hash=digest([]),**base)
    pos=tuple(x for _,rows,_ in solutions for x in rows)
    neg=tuple(x for _,_,rows in solutions for x in rows)
    req=solutions[0][0]
    projected_rows=tuple(x for x in (*pos,*neg)
                         if any(e.channel=='schema_projection' for e in x.evidence))
    direct_rows=tuple(x for x in (*pos,*neg) if x not in projected_rows)
    # Parse probability is carried into the decision; it is never converted
    # into a hidden parse on/off switch.  Productive learned consequences have
    # a separate admission rule: a one-example projection remains observable
    # but cannot yet execute as an answer.
    projected_partial=bool(projected_rows and not direct_rows and
                           max(x.probability for x in projected_rows)<=2/3)
    ordinal_support=()
    # Chronological ordinal selection ranks occurrences (``What did
    # Peter eat first?``).  It must not hijack plans whose ordinal is
    # already bound to an identity (``ordinal_event``/``rank`` terms)
    # or whose solution set is a single already-resolved answer.
    if req.ordinal is not None and pos and len(pos)>1 and not any(
            g[0] in ('ordinal_event','rank') for g in req.plan.constraints):
        order={r.source:r.valid for r in v.records}
        def chronology(row):
            fields=dict(row.bindings)
            occurrence=v.k._event_index.get(fields.get('?event'))
            tick=fields.get('?tick',fields.get('?stamp',occurrence.start if occurrence else
                              max((order.get(e.source,0) for e in row.evidence),default=0)))
            return tick,v.sequence.get(occurrence.identity,0) if occurrence else 0
        seq=sorted(pos,key=chronology)
        i=req.ordinal
        if i>=len(seq):return Decision('unknown',missing=('ordinal out of range',),candidate_hash=digest([]),**base)
        ordinal_support=evidence_of(seq[:i+1]) if i>=0 else evidence_of(seq)
        pos=(seq[i],)
    if not req.polar:
        # A class and its instance can both satisfy a type query. Reference questions
        # ask for the instantiating individual, not an intervening taxonomy node.
        classes={value for vals in v.kind.values() for value in vals}
        instances=tuple(x for x in pos if x.value not in classes)
        if instances and len(instances)<len(pos) and any(g[0]=='state' and g[1]=='kind' for g in req.plan.constraints):
            pos=instances
    positive=evidence_of(pos)
    negative=evidence_of(neg)
    learned=unique(r.lesson for r,_,_ in solutions if r.lesson)
    vals={};value_complete={};rendered={}
    raw_complete={};raw_request={}
    for request,positive_rows,negative_rows in solutions:
        for row in (*positive_rows,*negative_rows):
            raw_complete[id(row)]=complete.get(request.plan.constraints,0.)
            raw_request[id(row)]=request
    for x in pos:
        val=v.display(x.value)
        request=raw_request.get(id(x),req)
        if (request.plan.answer_shape=='entity_set' and
                isinstance(x.value,tuple)):
            members=[str(v.display(member)) for member in x.value]
            if len(members)==2:val=' and '.join(members)
            elif len(members)>2:
                val=', '.join(members[:-1])+', and '+members[-1]
            elif members:val=members[0]
        collection=v.k.collections.get(x.value)
        if collection:
            # Collections are identity sets, but realization order is supplied
            # by their source-owned mention.  Kernel insertion order can
            # differ after identity reconciliation, so align proper member
            # labels back to that mention instead of alphabetizing or exposing
            # the normalized lower-case collection label.
            group_label=key(str(v.display(x.value)))
            members=[str(v.display(member)) for member,_ in collection.members]
            members=sorted(enumerate(members),key=lambda row:(
                group_label.find(key(row[1])) if key(row[1]) in group_label
                else len(group_label)+row[0],row[0]))
            members=[member for _,member in members]
            if len(members)==2:val=' and '.join(members)
            elif len(members)>2:val=', '.join(members[:-1])+', and '+members[-1]
        if isinstance(x.value,str) and any(c.uid==x.value for c in v.claims):
            val=v.display('frame:'+x.value)
        # A landmark can occur in more than one relation. Keep its
        # preposition when the preposition itself changes the answer.
        if isinstance(val,str) and hasattr(v,'_text'):
            answer_goal=next((goal for goal in request.plan.constraints
                              if goal[0] in ('role','frame_role') and
                              goal[-1]=='?answer'),None)
            target=answer_goal[2] if answer_goal else None
            bindings=dict(x.bindings)
            event_goal=(next((goal for goal in request.plan.constraints
                              if goal[0] in ('event','frame') and
                              answer_goal is not None and goal[1]==answer_goal[1]),None)
                        or next((goal for goal in request.plan.constraints
                                 if goal[0] in ('event','frame') and len(goal)>1),None))
            owner=(answer_goal[1] if answer_goal is not None else
                   event_goal[1] if event_goal is not None else '?event')
            event_ref=bindings.get(owner,owner)
            event=v.k._event_index.get(str(event_ref).removeprefix('frame:'))
            from .dependencies import qualify
            val=qualify(v,event,target,val)
            if target and event and event.roles.get(target+'/modifier'):
                modifier=str(v.display(event.roles[target+'/modifier']))
                if not key(str(val)).startswith(key(modifier)+' '):
                    val=modifier+' '+str(val)
            path_goal=next((goal for goal in request.plan.constraints
                            if goal[0]=='path' and goal[3]=='?answer'),None)
            if path_goal:
                bindings=dict(x.bindings)
                event_id=str(bindings.get(path_goal[1],path_goal[1])).removeprefix('frame:')
                event=v.k._event_index.get(event_id)
                stage=bindings.get(path_goal[4],path_goal[4])
                index=bindings.get(path_goal[5],path_goal[5])
                if event:
                    # Reconstruct the selected endpoint from its source-owned
                    # nominal port (jar + of + milk).  A path projection keeps
                    # identity and ordering; the occurrence keeps the nominal
                    # dependency, so join the two only at realization time.
                    ports=[role for role,value in event.roles.items()
                           if value==x.value and not role.endswith(('/relation','/link'))]
                    preferred=next((role for role in ('origin','location','to','item')
                                    if role in ports),ports[0] if ports else None)
                    if preferred:
                        val=qualify(v,event,preferred,val)
                        # Recursive path ports retain the nominal head and its
                        # modifiers separately (for example
                        # ``location/landmark/landmark`` + ``/modifier``).
                        # Realization must be depth-agnostic: limiting this to
                        # the top-level target silently changed ``narrow
                        # bridge`` into ``bridge`` while identity and path order
                        # remained correct.
                        modifier=event.roles.get(preferred+'/modifier')
                        if modifier:
                            description=str(v.display(modifier))
                            if not key(str(val)).startswith(key(description)+' '):
                                val=description+' '+str(val)
                marks={row.qualifier for row in v.k.paths
                       if row.event.removeprefix('frame:')==event_id and
                       row.place==x.value and row.stage==stage and
                       (str(index).startswith('?') or row.index==index) and row.qualifier}
                if len(marks)==1 and _specific_spatial(v,next(iter(marks))):
                    val=next(iter(marks))+' '+str(val)
            if target=='actor' and event and event.roles.get('descriptor_possessor'):
                from .semantics import nominal_span
                val=nominal_span(v,event,x.value,event.roles['descriptor_possessor']) or val
            if target=='item' and event:
                # Realize the minimum source-owned descriptor needed to
                # distinguish homonymous entities.  The event graph already
                # knows both the modifier and its target; returning only
                # ``cup`` when the story contains a red and a blue cup loses
                # material nominal content.
                homonyms=[identity for identity in v.k.entities
                          if key(str(v.display(identity)))==key(str(val))]
                descriptor=None
                if len(homonyms)>1:
                    shade=event.roles.get('shade')
                    if shade and event.roles.get('shade_target')==x.value:
                        descriptor=v.display(shade)
                    elif event.roles.get('item_attribute'):
                        candidate=v.display(event.roles['item_attribute'])
                        if (not v.language or
                                not v.language.has(str(candidate),'ordinal')):
                            descriptor=candidate
                if (descriptor and
                        not key(str(val)).startswith(key(str(descriptor))+' ')):
                    val=str(descriptor)+' '+str(val)
                owner=event.roles.get('possessor')
                shade=event.roles.get('shade')
                shade_target=event.roles.get('shade_target')
                if owner and (not shade or shade_target==owner):
                    description=(((str(v.display(shade))+' ') if shade else '')+
                                 str(v.display(owner)))
                    _join=(v.language.lexicon.role_form('possessor')
                           if v.language else '')
                    val=f'{val} {_join} {description}' if _join else f'{val} {description}'
            location_goal=next((g for g in request.plan.constraints
                                if g[0] in ('state','historical_state','boundary_state') and
                                str(g[1]).split('::')[-1]=='location' and
                                '?answer' in g),None)
            if not target and location_goal:
                bindings=dict(x.bindings)
                subject=bindings.get(location_goal[2],location_goal[2])
                endpoint=(location_goal[4] if location_goal[0]=='boundary_state'
                          and len(location_goal)>4 else None)
                if endpoint=='initial':
                    starts=[r.start for r in v.k.states
                            if r.relation=='location' and r.subject==subject and
                            r.episode==v.k.episode]
                    tick=min(starts) if starts else v.k.now
                elif location_goal[0]=='historical_state' and len(location_goal)>4:
                    tick=bindings.get(location_goal[4],v.k.now)
                    if not isinstance(tick,int):tick=v.k.now
                else:tick=v.k.now
                marks={r.qualifier for r in v.k.states
                       if r.relation.split('::')[-1]=='location' and
                       r.subject==subject and
                       r.value==x.value and r.qualifier and
                       r.active(tick) and
                       set(r.evidence).issubset(x.evidence)}
                if len(marks)==1 and _specific_spatial(v,next(iter(marks))):
                    val=next(iter(marks))+' '+val
                # A selected place is still the same entity when it carries
                # an overt nominal modifier (``green cabinet``).  Reconstruct
                # that description from positive fluents at the query's own
                # time, including inside a represented perspective.  A
                # conflicting property remains unresolved and is omitted;
                # unique properties are realization constraints, not a new
                # question-side parse.
                descriptors=[]
                for relation in ('attribute','color'):
                    active={r.value for r in v.k.states
                            if r.relation.split('::')[-1]==relation and
                            r.subject==x.value and r.polarity>0 and
                            r.episode==v.k.episode and r.active(tick)}
                    if len(active)==1:
                        descriptors.append(str(v.display(next(iter(active)))))
                for descriptor in descriptors:
                    if not key(str(val)).startswith(key(descriptor)+' '):
                        val=descriptor+' '+str(val)
            if target in ('after','before') and req.plan.answer_shape!='entity':val=target+' '+val
            elif target in ('location','to') and event and req.plan.answer_shape!='entity':
                prep=event.roles.get('relation')
                if prep and _specific_spatial(v,v.display(prep)):
                    val=str(v.display(prep))+' '+val
        # Numeric role projections and inventory calculations share numeric
        # values. Literal wording remains inspectable through the source span.
        if (isinstance(val,str) and val.isdigit() and hasattr(v,'_text') and
            any(g[0]=='role' and g[2:]==('amount','?answer') for g in req.plan.constraints)):
            val=int(val)
        vals[val]=max(vals.get(val,0.),x.probability)
        value_complete[val]=max(value_complete.get(val,0.),
                                raw_complete.get(id(x),0.))
        rendered[id(x)]=val
    def stable_binding(request,row):
        """Whether fixed participants have a uniquely leading identity.

        QueryResult probability also carries competition between complete
        clause analyses.  That confidence remains continuous and does not by
        itself invalidate a proof.  An explicit tied participant domain does:
        choosing Ada from {Ada, John}, or one of two toys, changes the answer.
        """
        def stable(domain,expected):
            if len(domain)<=1:return True
            selected=max((mass for value,mass in domain if value==expected),
                         default=0.)
            rival=max((mass for value,mass in domain if value!=expected),
                      default=0.)
            return selected>rival
        fields=dict(row.bindings)
        # For a state join, the fixed bearer is the identity whose source
        # reference can change the selected answer.  Other fixed entities are
        # values of separate constraints (for example the owner ``George``);
        # seeing one of those as an alternative actor in another occurrence
        # must not falsely destabilize the bearer ``George's wife``.
        fixed={str(term[2]) for term in request.plan.constraints
               if len(term)>=4 and term[0] in
               ('state','historical_state','qualified','enclosed') and
               str(term[2]) in v.k.entities}
        for term in request.plan.constraints:
            if (len(term)!=4 or term[0] not in
                    ('role','participant','frame_role')):continue
            expected=term[3]
            owner=fields.get(term[1],term[1])
            if not isinstance(owner,str):continue
            uid=owner.removeprefix('frame:')
            domain=v.k.identity_domains.get(uid,{}).get(term[2],())
            if str(expected).startswith('?'):
                # The open answer port is still an occurrence-local identity
                # decision.  A non-leading member of that domain remains a
                # live probabilistic answer, but cannot carry the proof
                # certificate merely because the surrounding plan is
                # complete.  This preserves alternatives without turning
                # uncertainty into a hidden parse switch.
                selected=fields.get(expected,row.value)
                if domain and any(value==selected for value,_ in domain):
                    if not stable(domain,selected):return False
                    if len(domain)>1:
                        constraints=getattr(v,'reference_constraints',{}).get(
                            (uid,term[2]),())
                        decisive=any(marker and marker[0] in
                            ('unique_actor_patient','result_patient_chain',
                             'transfer_patient_chain',
                             'portable_container')
                            for marker in constraints)
                        if not decisive:return False
                continue
            if not stable(domain,expected):
                # An exact tie in the rebuilt domain is broken toward
                # the referent the joint resolver uniquely committed
                # at read time; a strictly leading rival still wins.
                _joint=getattr(v,'joint_unique_actors',())
                _selected=max((m for val,m in domain if val==expected),default=0.)
                _rival=max((m for val,m in domain if val!=expected),default=0.)
                if not ((uid,term[2]) in _joint and _selected>=_rival):
                    return False
        # State queries do not expose their source occurrence as a selected
        # variable.  Inspect the exact evidence occurrences so a fixed state
        # subject cannot hide a tied source-owned reference.
        for evidence in row.evidence:
            if evidence.channel!='report' or len(evidence.detail)!=5:continue
            uid=f'{evidence.detail[0]}.{evidence.detail[1]}'
            for domain in v.k.identity_domains.get(uid,{}).values():
                for expected in fixed:
                    if any(value==expected for value,_ in domain) and not stable(domain,expected):
                        return False
        return True
    value_stable={}
    for request,positive_rows,_ in solutions:
        if not complete.get(request.plan.constraints,0.):continue
        for row in positive_rows:
            found=rendered.get(id(row))
            if found is not None and stable_binding(request,row):
                value_stable[found]=1.
    rendering=tuple(s for x in pos for s in v.knowledge.evidence.get(('label',key(v.labels.get(x.value,x.value))),()))
    # A perspective can compare a reported belief with an externally
    # introduced referent. Cite the external naming source without
    # importing its state as testimony by the speaker.
    referents=unique(e.source for request,_,opposed in solutions if opposed
                     for term in request.plan.constraints if term[0] in ('state','qualified','enclosed') and '::' in term[1]
                     for token in term[2:4] if token in v.k.entities
                     for e in v.k.entities[token].evidence if e.channel in ('report','perception'))
    sources=unique((*positive,*negative,*learned,*rendering,*ordinal_support,*referents))
    proofs=tuple((x.value,tuple((e.source,e.channel,e.detail) for e in x.evidence)) for x in (*pos,*neg))
    probs=tuple(vals.items())
    alternatives=tuple(vals) if not req.polar else ()
    # Defeasible surfacing rule (shared by both value branches
    # below): a row's soft coverage surfaces its value as a
    # hypothesis iff no term is violated and every unknown term is
    # a participant-role label (descriptor restrictions with no
    # evidence still block -- they identify the referent, so
    # unevidenced is unsupported, not degraded).
    _ans_roles={_t[2] for _t in req.plan.constraints
                if len(_t)==4 and _t[3]=='?answer'}
    def _is_descriptor(token):
        if getattr(v,'language',None) is None:return False
        _w=v.language.lexicon.word(token)
        return _w is not None and _w.has('color','attribute')
    def _soft_ok_row(x):
        # Shared tier (logic.soft_coverage_ok); this layer supplies
        # only the answer roles and the language's descriptor cue.
        return soft_coverage_ok(getattr(x,'coverage',()),
                                answer_roles=_ans_roles,
                                descriptor_token=_is_descriptor)
    # Derived explanation answers (purpose_of/causal_link edges
    # witnessed from their purpose claim) surface as hypotheses
    # even when identity stability withholds the certificate.
    _derived_vals=set()
    for _request,_rows,_neg in solutions:
        if not any(t[0]=='causal_link' or
                   (t[0]=='state' and len(t)>1 and t[1]=='purpose_of')
                   for t in _request.plan.constraints):
            continue
        for _x in _rows:
            if getattr(_x,'evidence',()):
                _derived_vals.add(rendered.get(id(_x)))
    disputed=bool(conflicts or req.polar and pos and neg)
    if disputed:status,val='disputed',None
    elif projected_partial:
        status,val='unresolved',None
        if req.polar:alternatives=(True,False)
    elif req.polar:
        structural=any(complete.get(request.plan.constraints,0.) for
                       request,_,_ in solutions)
        warranted=any(complete.get(request.plan.constraints,0.) and
                      any(stable_binding(request,row) for row in
                          (positive_rows or negative_rows))
                      for request,positive_rows,negative_rows in solutions)
        if warranted:status,val=('supported',True) if pos else ('contradicted',False)
        elif structural:
            status,val='hypothesis',bool(pos)
            alternatives=(True,False)
        else:
            status,val='unresolved',None
            alternatives=(True,False)
    elif len(vals)>1:
        # Executable semantic completion is the warrant axis; parse mass is
        # only the tie-breaker within the same completion class.  An
        # incomplete shallow reading therefore remains probabilistically live
        # without displacing a graph reading that accounts for an overt
        # content/path/result structure.
        ranked=sorted(vals.items(),key=lambda row:(
            -value_stable.get(row[0],0.),-value_complete.get(row[0],0.),
            -row[1],str(row[0])))
        head,mass=ranked[0]
        rival_warrant=max((value_stable.get(value,0.)
                           for value,_ in ranked[1:]),default=0.)
        # Continuous completion ranks all readings, but proof status is a
        # separate invariant: a complete candidate may certify its answer
        # only when no other complete candidate entails a different value.
        # Incomplete rivals retain their probability in ``Reading`` without
        # contaminating that certificate or being threshold-pruned.
        if value_stable.get(head,0.) and not rival_warrant:
            status,val='supported',head
        elif head in _derived_vals:
            status,val='hypothesis',head
        elif ((value_complete.get(head,0.)
               or any(_soft_ok_row(x)
                      for x in pos if rendered.get(id(x))==head)) and
              (value_complete.get(head,0.)>value_complete.get(ranked[1][0],0.) or
               mass>ranked[1][1])):
            status,val='hypothesis',head
        else:status,val='unresolved',None
    elif vals:
        val=next(iter(vals))
        _soft_ok=any(_soft_ok_row(x) for x in pos if rendered.get(id(x))==val)
        # A unique derived explanation answer (purpose_of state or
        # causal link witnessed from its purpose claim) surfaces as
        # a hypothesis even when identity stability withholds the
        # certificate: the edge itself is evidence-backed.
        _derived_ok=any(
            any(t[0] in ('causal_link',) or
                (t[0]=='state' and len(t)>1 and t[1]=='purpose_of')
                for t in request.plan.constraints)
            and any(getattr(x,'evidence',())
                    for x in rows if rendered.get(id(x))==val)
            for request,rows,_neg in solutions)
        if value_stable.get(val,0.):status='supported'
        elif value_complete.get(val,0.) or _soft_ok or _derived_ok:
            status='hypothesis'
        else:status,val='unresolved',None
    else:status,val='unknown',None
    if status=='supported':
        selected=tuple(row for row in pos if rendered.get(id(row))==val)
        # A later hypothetical reconstruction of the same displayed answer
        # cannot demote an independently witnessed one.  Downgrade only when
        # every row supporting the selected value is itself hypothetical.
        if selected and all(row.value in v.hypotheses for row in selected):
            status='hypothesis'
    # The Reading retains every candidate and its residual mass.  A proof,
    # however, certifies only the maximally complete branch(es) which entail
    # the selected value.  Keeping candidate lattice and warrant closure
    # distinct prevents a deliberately incomplete rival from making source
    # replay fail while preserving it for later revision.
    certified=solutions;cert_pos=pos;cert_neg=neg
    if status in ('supported','contradicted','disputed'):
        def entails(solution):
            request,positive_rows,negative_rows=solution
            if status=='disputed':return bool(positive_rows and negative_rows)
            rows=positive_rows if status=='supported' else negative_rows
            if request.polar:return bool(rows)
            return any(rendered.get(id(row))==val for row in rows)
        eligible=tuple(solution for solution in solutions if entails(solution))
        if eligible:
            def certificate_rank(solution):
                terms=solution[0].plan.constraints
                return complete.get(terms,0.),admitted_by_plan.get(terms,1.)
            peak=max(map(certificate_rank,eligible))
            certified=tuple(solution for solution in eligible
                            if certificate_rank(solution)==peak)
            cert_pos=tuple(row for _,rows,_ in certified for row in rows
                           if status=='disputed' or req.polar or
                           rendered.get(id(row))==val)
            cert_neg=tuple(row for _,_,rows in certified for row in rows)
    positive=evidence_of(cert_pos)
    negative=evidence_of(cert_neg)
    learned=unique(r.lesson for r,_,_ in certified if r.lesson)
    rendering=tuple(s for x in cert_pos for s in
                    v.knowledge.evidence.get(('label',key(v.labels.get(x.value,x.value))),()))
    referents=unique(e.source for request,_,opposed in certified if opposed
                     for term in request.plan.constraints
                     if term[0] in ('state','qualified','enclosed') and '::' in term[1]
                     for token in term[2:4] if token in v.k.entities
                     for e in v.k.entities[token].evidence
                     if e.channel in ('report','perception'))
    sources=unique((*positive,*negative,*learned,*rendering,*ordinal_support,*referents))
    proofs=tuple((x.value,tuple((e.source,e.channel,e.detail) for e in x.evidence))
                 for x in (*cert_pos,*cert_neg))
    program=tuple(r.plan.constraints for r,_,_ in certified)
    if status in ('supported','contradicted') and any(
            r.branch and r.source in sources for r in v.records):
        status='assumed'
    spans=unique(a for x in cert_pos for a in v.spans.get(x.value,())
                 if any(e.detail and a[0]==e.detail[0] for e in x.evidence))
    return Decision(status,val,sources,alternatives,positive=positive,negative=negative,
                    candidate_hash=digest([probs,positive,negative]),
                    proof_hash=digest([plan_hash,proofs,val,status,program]),
                    program=program,proofs=proofs,
                    probabilities=probs,spans=spans,**base)
