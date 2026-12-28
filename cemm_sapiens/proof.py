"""Structural witness check independent of text parsing and search."""
from .journal import digest

def validate(view, d):
    if not d.program or not d.proofs or d.truncated:return False
    by_key={r.key:r for r in view.records}
    language=getattr(view,'language',None)
    source_ids={r.source for r in view.records}
    if language:source_ids.update(language.provenance_sources)
    if not set(d.evidence)<=source_ids:return False
    if d.semantic_hash!=view.semantic_hash:return False
    if d.proof_hash!=digest([d.plan_hash,d.proofs,d.value,d.status,d.program]):return False
    # A source occurrence can introduce a referent even when its surrounding
    # clause is still only a partial reconstruction.  Such evidence lives on
    # the entity rather than on an admitted proposition.  Keep the two proof
    # loci distinct: a report leaf must witness either its exact live claim or
    # an entity that is materially bound by this query/answer.
    grounded_entities={str(value) for terms in d.program for term in terms
                       for value in term[1:] if str(value) in view.k.entities}
    grounded_entities.update(str(value) for value,_ in d.proofs
                             if str(value) in view.k.entities)
    def referent_witness(source,channel,detail):
        return any(identity in grounded_entities and any(
                   e.source==source and e.channel==channel and e.detail==detail
                   for e in entity.evidence)
                   for identity,entity in view.k.entities.items())
    seen=set()
    for value,leaves in d.proofs:
        if not leaves:return False
        for source,channel,detail in leaves:
            seen.add(source)
            if source not in d.evidence:return False
            # Historical alignment/construction witnesses came from alternate
            # procedural parsers.  They are not valid native proofs and must
            # not survive checkpoint replay.
            if channel in ('alignment','construction'):return False
            if channel=='schema':
                if len(detail)!=1:return False
                schema=view.k.schemas.get(detail[0])
                if not schema or source not in schema.sources:return False
                continue
            if channel in ('lesson','semantic_rule','semantic_support','induced_effect',
                           'schema_projection'):
                if source not in source_ids:return False
                continue
            if channel=='relational_abduction':
                # Replay the executable evidence conjunction used to infer a
                # local cause.  A temporal marker alone is deliberately not
                # enough: the saved graph must still contain the directional
                # effect, the immediately prior participant/landmark event,
                # and its functional persistent fluent.
                if not language or len(detail)!=3:return False
                bridge_uid,relation,particle=map(str,detail)
                bridge=next((c for c in view.claims if c.uid==bridge_uid),None)
                edge=next((row for row in view.k.causes.values()
                           if row.cause==str(value) and any(
                               e.source==source and e.channel==channel and
                               tuple(map(str,e.detail))==(bridge_uid,relation,particle)
                               for e in row.evidence)),None)
                effect=(view.k.frames.get(edge.effect) if edge else None)
                cause=(view.k.frames.get(edge.cause) if edge else None)
                if not bridge or not effect or not cause:return False
                effect_roles=dict(effect.roles);cause_roles=dict(cause.roles)
                mover=effect_roles.get('actor')
                if (not mover or view.display(effect_roles.get('particle'))!=particle or
                        not language.has(particle,'direction','verb_particle')):
                    return False
                landmarks={cause_roles.get(name) for name in
                           ('actor','item','location','to')}
                bridge_roles=dict(bridge.roles)
                endpoint=next((bridge_roles.get(name) for name in
                               ('location','to','origin')
                               if bridge_roles.get(name) in landmarks),None)
                if (bridge_roles.get('actor')!=mover or not endpoint or
                        bridge.time!=effect.time-1):return False
                schema=view.k.relation_schema(relation)
                if not schema.functional or not schema.persistent:return False
                if not any(state.relation==relation and state.subject==mover and
                           state.value==endpoint and state.polarity>0 and
                           state.start<=bridge.time and
                           (state.end is None or state.end>=bridge.time)
                           for state in view.k.states):return False
                continue
            if not detail or len(detail)!=5:return False
            rid,i,offset,length,branch=detail
            r=by_key.get(rid)
            if not r or r.source!=source or branch!=r.branch:return False
            if (r.data.get('offset',0),len(r.data.get('text','')))!=(offset,length):return False
            uid=f'{rid}.{i}'
            live=any(c.uid==uid and c.time==r.valid for c in view.claims)
            if not live:
                if not referent_witness(source,channel,detail):return False
                account=view.k.account(rid)
                if not account or not account.get('intact') or not account.get('accounted'):
                    return False
                continue
            from .constraints import check_source
            if not check_source(view,r,uid):return False
            if r.kind=='text' and not view.k.check_account(rid,uid,r.data['text']):return False
            if uid in view.alignments:
                if uid not in view.k.readings:return False
                from .grounding import tokenize
                units=tuple(w.form for w in tokenize(language,r.data['text']))
                trace=view.k.readings[uid]
                expected,_,head=view.alignments[uid]
                if trace.get('head')!=head or head>=len(units):return False
                derived=view.derivations[uid]
                direct=language.lemma(units[head])
                if direct!=derived:
                    # Productive morphology records the selected semantic
                    # address, not a rewritten surface token. Independently
                    # replay the reversible lexical distribution and require
                    # that address to be licensed by this source form.
                    candidates={name for name,_ in
                                language.probable_operator_meanings(units[head])}
                    live=[c for c in view.claims if c.uid==uid]
                    live_ops={c.op for c in live}
                    semantic_state=(derived=='state' and
                        language.has(units[head],'cop','direct_state') and
                        any(e.channel in ('semantic_rule','semantic_support')
                            for claim in live for e in claim.proof))
                    if ((derived not in candidates and not semantic_state) or
                            derived not in live_ops):
                        return False
                if [(a.path,a.start,a.end,a.surface) for a in expected]!=[
                        (a['path'],a['start'],a['end'],a['surface']) for a in trace['anchors']]:return False
                if not view.k.reconstruct(uid,units)['complete']:return False
    return set(d.positive+d.negative)==seen and (d.status!='disputed' or (bool(d.positive) and bool(d.negative)))

def covers_frontier_question(view,question,fp,row):
    """Non-vacuous frontier question-obligation audit for strict certification.

    Unlike legacy ``covers_question`` (which skips most non-action request kinds
    and returns ``all({})``), this requires an independently parsed curriculum
    question proposal, checks the certified answer slot against the declared
    ``request_ports`` for the proposal's requested kind, and verifies that the
    winning occurrence's operator and proposal-grounded non-wh roles match that
    proposal. Purely structural/native algebra and curriculum data; no surface
    spellings.
    """
    if not getattr(view,'language',None) or fp is None or row is None:return False
    language=view.language
    lex=language.lexicon
    request_ports=lex.data.get('request_ports',{}) or {}
    try:rows=list(language.questions(question) or ())
    except Exception:return False
    if not rows:return False

    slot='';is_causal=False;owner_var=None
    for t in fp.plan.constraints:
        if len(t)==4 and t[0] in ('role','participant','frame_role') and t[3]=='?answer':
            slot=str(t[2]);owner_var=t[1];break
        if t[0] in ('state','qualified','historical_state','boundary_state') and len(t)>=4 and t[3]=='?answer':
            rel=str(t[1]).split('::')[-1]
            slot='relation' if rel=='kind' else rel;break
    if not slot:
        for t in fp.plan.constraints:
            if t[0]=='content_predicate' and '?answer' in t[1:]:
                # Content-predicate answers occupy the requested item/value port
                # of the embedding proposal, not a synthetic 'predicate' port.
                slot='item'
            elif t[0]=='causal_link' and len(t)>1 and t[1]=='?answer':
                is_causal=True;slot='relation'
            elif t[0]=='path' and len(t)>=6 and t[3]=='?answer':
                stage=t[4]
                slot={'destination':'to','origin':'origin','waypoint':'location'}.get(stage,'location')
                owner_var=t[1]
            elif t[0]=='compute' and len(t)==5 and t[4]=='?answer':
                slot='amount'

    bindings=dict(getattr(row,'bindings',()) or ())
    owner_ref=bindings.get(owner_var) if owner_var else None
    if owner_ref is None and isinstance(owner_var,str) and not owner_var.startswith('?'):
        owner_ref=owner_var
    if owner_ref is None:
        owner_ref=bindings.get(getattr(fp,'ev_var','?ev'))
    if owner_ref is None:
        owner_ref=next((v for _k,v in bindings.items() if isinstance(v,str)
                        and (v.removeprefix('frame:') in view.k._event_index or v in view.k.frames)),None)
    occ_op=None;occ_roles={}
    if isinstance(owner_ref,str):
        uid=owner_ref.removeprefix('frame:')
        occ=view.k._event_index.get(uid)
        fr=view.k.frames.get(owner_ref) or view.k.frames.get('frame:'+uid)
        if occ is not None:
            occ_op=occ.operator;occ_roles=dict(occ.roles)
        if fr is not None and not occ_roles:
            occ_op=occ_op or fr.predicate;occ_roles=dict(fr.roles)

    from .grounding import semantic_operator
    for prop in rows:
        req_kind=str(getattr(prop,'requested','') or '')
        if not req_kind:continue
        allowed_ports=request_ports.get(req_kind,())
        if not ((slot and slot in allowed_ports) or (is_causal and req_kind=='reason')):continue
        fields=dict(getattr(prop,'roles',()) or ())
        op_raw=str(getattr(prop,'operator','') or '')
        if op_raw and occ_op and not lex.word(op_raw).has('cop','aux'):
            allowed={op_raw,str(occ_op)}
            try:canon=semantic_operator(view,op_raw)
            except Exception:canon=op_raw
            for base in (op_raw,canon):
                if not base:continue
                allowed.add(str(base))
                allowed.update(str(x) for x in (lex.groups.get(str(base),()) or ()))
            occ_names={str(occ_op)}|{str(c) for c,_ in (view.k.operator_meanings(occ_op) or ())}
            if not (occ_names & allowed):
                continue
        ok=True
        for port,surf in fields.items():
            if port in ('phase','sign','relation','speaker','context') or not surf:continue
            ids=set(view.resolve(str(surf),False))
            if not ids:continue
            rv=occ_roles.get(port)
            if rv is None:
                ok=False;break
            opts={rv}
            try:opts.update(x for x,_ in (view.k.binding_options(rv) or ()))
            except Exception:pass
            if not (opts & ids):
                nums={view.k.scalars.get(x) for x in opts}
                id_nums={view.k.scalars.get(x) for x in ids}
                nums.discard(None);id_nums.discard(None)
                if not (nums & id_nums):
                    ok=False;break
        if not ok:continue
        if req_kind=='person':
            raw_ans=bindings.get('?answer',row.value)
            ent=view.k.entities.get(raw_ans)
            types=getattr(ent,'types',{}) or {} if ent is not None else {}
            kinds=getattr(view,'kind',{}) or {}
            if 'person' not in types and 'person' not in (kinds.get(raw_ans,()) or ()):continue
        return True
    return False


def covers_question(view,question,program):
    """Audit salient roles against the original inverse proposals, before
    any compiler-specific lowering. Require a single occurrence with all of
    its ports. Source replay alone cannot expose an omitted restriction.
    """
    from .situation import key
    if not view.language or not program:return False
    taught=list(view.knowledge.parse(question,True))
    if taught:
        # Explicit constructions supply role mappings directly.
        return all(any(g[0]=='event' and
                   all(any(t[0] in ('role','participant') and t[1]==g[1] and t[2]==port
                           for t in terms) for port in set(roles)-{'op'}) for g in terms)
                   for terms in program for roles,_,_ in taught)
    from .semantics import inverse,initial,anchor
    if initial(view,question):
        for terms in program:
            if terms and terms[-1][0]=='state' and '::' not in terms[-1][1]:
                if len(terms[-1])!=5 or terms[-1][-1]!=anchor(view,terms[-1]):return False
    from .semantics import universal,quantify
    from .grounding import tokenize
    units=universal(view,tokenize(view.language,question))
    if units is not None:
        for terms in program:
            if any(g[0]=='event' for g in terms) and not any('?answer' in g for g in terms):
                base=tuple(g for g in terms if g[0] in ('role','event') and g[1]=='?event' and
                           g[-1]!='?portion')
                expected=quantify(view,base,units)
                if not expected or terms[-len(expected):]!=expected:return False
    language=view.language
    from .grounding import semantic_operator
    address=lambda form:semantic_operator(view,form)
    words=tuple(w for chunk in language.lexicon.chunks(question) for w in chunk)
    from .grounding import resultative_transition,result_state_value
    state_pivot=next((i for i,w in enumerate(words)
                      if resultative_transition(language,w)),None)
    state_value=result_state_value(language,words,state_pivot)
    ordinal_words=tuple(word for word in words if word.has('ordinal'))
    ordinal_indices=tuple(dict.fromkeys(
        -1 if word.has('last','latest','end') else
        language.lexicon.ordinal.get(word.form.casefold())
        for word in ordinal_words))
    ordinal_indices=tuple(index for index in ordinal_indices if index is not None)
    coordinated_ordinals=(len(ordinal_indices)>1 and
                          any(word.has('conj','together') for word in words))
    if coordinated_ordinals:
        # Every named rank is material.  A shallow state/boundary reading that
        # happens to execute may not certify a question after dropping one of
        # the coordinated ordinals.  Shared scope preserves the fact that the
        # members come from one sequence, while explicit membership connects a
        # descriptive group to its collective event.
        pure=True
        for terms in program:
            rows=[term for term in terms if term[0]=='ordinal' and len(term)==5]
            if (tuple(term[2] for term in rows)!=ordinal_indices or
                    len({term[3] for term in rows})!=1 or
                    len({term[1] for term in rows})!=len(rows)):
                return False
            pure=pure and len(rows)==len(terms)
            group=next((term[3] for term in terms if term[0] in
                        ('role','participant') and len(term)==4 and
                        term[2]=='actor' and term[3] in view.k.collections),None)
            if group:
                members={member for member,_ in view.k.collection_members(group)}
                if {term[1] for term in rows}!=members:return False
                if any(('member',group,term[1]) not in terms for term in rows):
                    return False
        if pure:return True

    # A label-headed copular question can leave the exact property relation
    # open (``what shape was the tin``).  Certify an evidence-selected relation
    # only when the bearer has one uniquely typed descriptive dimension.  If
    # color, shape, size, or another dimension compete, no branch is complete.
    copula=next((i for i,word in enumerate(words) if word.has('cop')),None)
    dimension=(next((word for word in words[:copula]
                     if word.has('label') and not word.has('interrogative')),None)
               if copula is not None else None)
    if dimension is not None:
        proposals=language.questions(question)
        actor=next((str(dict(row.roles).get('actor','')) for row in proposals
                    if dict(row.roles).get('actor')), '')
        subjects=set(view.resolve(actor,False))
        if len(subjects)!=1:return False
        subject=next(iter(subjects));relations=[]
        for state in view.k.states:
            if (state.subject!=subject or state.polarity<1 or
                    state.episode!=view.k.episode):continue
            value_word=language.lexicon.word(key(str(view.display(state.value))))
            if value_word.has('attribute','color','number'):
                relations.append(state.relation)
        relations=tuple(dict.fromkeys(relations))
        if len(relations)!=1:return False
        relation=relations[0]
        for terms in program:
            states=[term for term in terms if term[0] in
                    ('state','historical_state','boundary_state') and
                    len(term)>=4 and term[1]==relation and
                    term[2]==subject and term[3]=='?answer']
            if len(states)!=1:return False
        return True
    # Native graph abstractions are their own material-coverage witness.  Do
    # not lower them back through the legacy inverse grammar merely to prove
    # them: that seam historically rewrote both ``from`` and ``to`` as ``to``.
    path_branches=tuple(terms for terms in program
                        if any(t[0]=='path' for t in terms))
    if path_branches:
        encoded={t[4] for terms in path_branches for t in terms
                 if t[0]=='path' and len(t)>=6 and
                 t[4] in ('origin','waypoint','destination')}
        # ``from`` and ``to`` lexically identify inverse endpoints.  General
        # locatives do not: ``through the gate`` is a waypoint while ``under
        # the table`` can be the attained endpoint of a motion event.  In
        # that case the reconstructed graph, rather than the preposition in
        # isolation, supplies the stage.  This keeps the proof audit aligned
        # with the same semantic evidence that produced the executable path.
        stage=('origin' if any(w.has('prep:origin') for w in words) else
               'destination' if any(w.has('prep:target') for w in words) else
               next(iter(encoded)) if len(encoded)==1 else
               'waypoint' if any(w.has('prep:location','locative') for w in words)
               else None)
        if stage is None:return False
        proposals=language.questions(question)
        for terms in path_branches:
            edges=[t for t in terms if t[0]=='path' and len(t)>=6 and t[4]==stage]
            if not edges:return False
            marker=next((w.form.casefold() for w in reversed(words)
                         if w.role()=='location'),None)
            if marker and not any(t[0]=='path_qualifier' and len(t)==7 and
                                  t[1:6]==edges[0][1:6] and t[6]==marker
                                  for t in terms):return False
            event_var=edges[0][1]
            slots={t[2]:t[3] for t in terms
                   if t[0] in ('role','participant') and t[1]==event_var}
            if edges[0][3]!='?answer':return False
            for row in proposals:
                fields=dict(row.roles)
                for role in ('actor','item'):
                    # The native ordinal+membership conjunction above is the
                    # actor reconstruction. A shallow proposal commonly
                    # swallows ``third runners carry`` into one bogus actor;
                    # requiring that discarded segmentation here would make
                    # complete semantic evidence fail its own audit.
                    if coordinated_ordinals and role=='actor':continue
                    if not fields.get(role):continue
                    ids=set(view.resolve(str(fields[role]),False))
                    if ids and slots.get(role) not in ids:return False
        return True
    content_branches=tuple(terms for terms in program
                           if any(t[0]=='content_frame' for t in terms))
    if content_branches:
        # The native topology itself is the coverage proof: each successive
        # content frame must be linked, every overt reconstructed predicate is
        # present, and exactly one material answer port remains open.
        expected=[]
        for index,word in enumerate(words):
            lemma=address(word.form)
            if (lemma in {c.op for c in view.claims} and
                    not word.has('aux','cop','modal','interrogative','drop') and
                    (word.has('attitude','belief','report','goal','objective','aspectual',
                              'form:ongoing','form:completed','motion','travel','predicates') or
                     index and words[index-1].has('aspectual') and word.inflected or
                     index and words[index-1].has('goal_link'))):
                if not expected or expected[-1]!=lemma:expected.append(lemma)
        for terms in content_branches:
            frames=[t for t in terms if t[0]=='frame']
            links=[t for t in terms if t[0]=='content_frame']
            if len(frames)<2 or len(links)!=len(frames)-1:return False
            if expected and [t[2] for t in frames]!=expected:return False
            if sum(t[3]=='?answer' for t in terms
                   if t[0]=='frame_role' and len(t)==4)!=1:return False
        return True
    resultative_branches=tuple(terms for terms in program if
        state_pivot is not None and state_value is not None and
        any(t[0]=='event' and len(t)==3 and
            t[2]==address(words[state_pivot].form) for t in terms) and
        any(t[0]=='role' and len(t)==4 and t[2]=='actor' and
            t[3]=='?answer' for t in terms))
    if resultative_branches:
        values=set(view.resolve(state_value.form,False))
        relation='color' if state_value.has('color') else 'attribute'
        if len(values)!=1:return False
        expected=next(iter(values))
        for terms in resultative_branches:
            event=next((t for t in terms if t[0]=='event'),None)
            if event is None:return False
            if not any(t[0]=='role' and t[1]==event[1] and
                       t[2]==relation and t[3]==expected for t in terms):return False
        return True
    # An overt result predicate is material.  A current-state lookup may be a
    # useful incomplete rival, but it cannot be a complete reconstruction of
    # "became" because it omits the transition occurrence.  Preserve that
    # rival probabilistically while withholding a proof certificate from it.
    if (state_pivot is not None and state_value is not None and
            not any(t[0]=='causal_link' for terms in program for t in terms)):
        return False
    result_boundary_branches=tuple(terms for terms in program
        if (any(t[0]=='causal_link' and len(t)==5 and t[1]!='?answer'
                for t in terms) or
            any(t[0]=='temporal' and len(t)==4 and t[2]=='ends'
                for t in terms)) and
        any(t[0]=='role' and len(t)==4 and t[3]=='?answer' for t in terms))
    if result_boundary_branches:
        cuts=[(i,w.role()) for i,w in enumerate(words)
              if w.role() in ('before','after')]
        if len(cuts)!=1 or cuts[0][1]!='after':return False
        for terms in result_boundary_branches:
            edge=next(t for t in terms if
                      (t[0]=='causal_link' and t[1]!='?answer') or
                      (t[0]=='temporal' and t[2]=='ends'))
            cause=edge[1].removeprefix('frame:')
            effect=edge[2 if edge[0]=='causal_link' else 3].removeprefix('frame:')
            if (('event',cause,next((c.op for c in view.claims if c.uid==cause),None))
                    not in terms):return False
            result=next((t for t in terms if t[0]=='role' and t[1]==effect and
                         t[3]=='?answer'),None)
            if result is None or not any(t[0]=='event' and t[1]==effect
                                         for t in terms):return False
        return True
    causal_branches=tuple(terms for terms in program
                          if any(t[0]=='causal_link' for t in terms))
    if causal_branches:
        rows=language.questions(question)
        cause_hosts=[row for row in rows if
            row.requested in ('object','person') and
            language.has(row.operator,'cause') and
            (dict(row.roles).get('result') or dict(row.roles).get('purpose')) and
            (dict(row.roles).get('item') or dict(row.roles).get('actor'))]
        reasons=[row for row in rows if row.requested=='reason']
        structural_host=(bool(words and words[0].has('interrogative')) and
                         any(language.has(word.form,'cause') for word in words))
        if not cause_hosts and not reasons and not structural_host:return False
        for terms in causal_branches:
            edge=next((t for t in terms if t[0]=='causal_link'),None)
            event=next((t for t in terms if t[0]=='event'),None)
            if (edge is None or event is None or edge[1]!='?answer' or
                    edge[2]!='frame:'+str(event[1])):return False
            roles={t[2]:t[3] for t in terms
                   if t[0] in ('role','participant') and t[1]==event[1]}
            # An aspectual reason addresses the causal edge entering the host
            # while retaining the host's represented activity as material
            # content.  Independently reconstruct the controller and patient
            # spans here; the shallow question proposal may have mislabeled
            # the host itself as the actor.  The executable graph must contain
            # the same parent, child predicate, controller, and overt patient.
            content=next((t for t in terms if t[0]=='content' and len(t)==3),None)
            if content is not None:
                if content[1]!=event[1]:return False
                child_ref=content[2]
                child_frame=next((t for t in terms if t[0]=='frame' and
                                  len(t)==3 and t[1]==child_ref),None)
                aspect_at=next((i for i,word in enumerate(words)
                                if word.has('aspectual')),None)
                if (child_frame is None or aspect_at is None or
                        address(words[aspect_at].form)!=event[2]):return False
                embedded=next((i for i in range(aspect_at+1,len(words))
                               if not words[i].has(
                                   'drop','aux','cop','modal','interrogative') and
                               not words[i].role() and
                               (words[i].inflected or not words[i].known or
                                address(words[i].form) in {c.op for c in view.claims})),None)
                if embedded is None or child_frame[2]!=address(words[embedded].form):
                    return False
                auxiliary=max((i for i in range(aspect_at)
                               if words[i].has('aux','modal','cop')),default=-1)
                actor_parts=language.lexicon.parts(tuple(
                    word for word in words[auxiliary+1:aspect_at]
                    if not word.has('drop','interrogative','comma','clause_link') and
                    not word.role()))
                actor_surface=language._surface(actor_parts[-1]) if actor_parts else ''
                actors=set(view.resolve(actor_surface,False)) if actor_surface else set()
                if len(actors)!=1 or roles.get('actor') not in actors:return False
                child_roles={t[2]:t[3] for t in terms if t[0]=='frame_role' and
                             len(t)==4 and t[1]==child_ref}
                if child_roles.get('actor')!=roles.get('actor'):return False
                patient_end=next((i for i in range(embedded+1,len(words))
                                  if words[i].role() or
                                  words[i].has('comma','clause_link','conj')),len(words))
                patient_parts=language.lexicon.parts(tuple(
                    word for word in words[embedded+1:patient_end]
                    if not word.has('drop','interrogative','aux','modal','cop') and
                    not word.role()))
                patient_surface=(language._surface(patient_parts[-1])
                                 if patient_parts else '')
                patients=set(view.resolve(patient_surface,False)) if patient_surface else set()
                if patients and child_roles.get('item') not in patients:return False
                if patient_surface and not patients:return False
                continue
            # A causative host is proved against its embedded event
            # description, not against a fictional ``make`` occurrence.
            # Preserve every material restriction before accepting the open
            # incoming causal edge.
            if cause_hosts:
                host=cause_hosts[0];proposal=dict(host.roles)
                described=str(proposal.get('result') or proposal.get('purpose'))
                affected=str(proposal.get('item') or proposal.get('actor'))
                actors=set(view.resolve(affected,False))
                if actors and roles.get('actor') not in actors:return False
                described_ids=set(view.resolve(described,False))
                result_ok=any(value in described_ids for name,value in roles.items()
                              if name in ('result','attribute','color','value',
                                          'condition','item'))
                if event[2]!=address(described) and not result_ok:return False
                particle=next((word.form.casefold() for word in words
                               if word.has('verb_particle','direction') and
                               word.form.casefold()!=key(described)),None)
                if particle and key(view.display(roles.get('particle'))) != particle:
                    return False
                continue
            if not reasons:
                cause_at=next((i for i,word in enumerate(words)
                               if language.has(word.form,'cause')),None)
                embedded=[i for i in range((cause_at or 0)+1,len(words))
                          if address(words[i].form)==event[2] and
                          not words[i].has('aux','cop','modal','interrogative')]
                if cause_at is None or len(embedded)!=1:return False
                at=embedded[0]
                affected=' '.join(word.form for word in words[cause_at+1:at]
                                  if not word.has('drop','aux','modal','interrogative'))
                actors=set(view.resolve(affected,False))
                if not actors or roles.get('actor') not in actors:return False
                particle=next((word.form.casefold() for word in words[at+1:]
                               if word.has('verb_particle','direction')),None)
                if particle and key(view.display(roles.get('particle'))) != particle:
                    return False
                continue
            proposal=dict(reasons[0].roles)
            if state_pivot is not None and state_value is not None:
                aux=max((i for i in range(state_pivot)
                         if words[i].has('aux','modal','cop','interrogative')),
                        default=-1)
                material=tuple(w for w in words[aux+1:state_pivot]
                               if not w.has('drop','clause_link'))
                parts=language.lexicon.parts(material)
                actor_surface=language._surface(parts[-1]) if parts else ''
                actor=set(view.resolve(actor_surface,False))
                described=state_value.form
            else:
                actor=set(view.resolve(str(proposal.get('actor','')),False))
                described=str(proposal.get('attribute') or proposal.get('item') or '')
            if actor and roles.get('actor') not in actor:return False
            values=set(view.resolve(described,False)) if described else set()
            content_predicate=address(described) if described else ''
            content_ok=any(t[0]=='frame' and len(t)==3 and
                           t[2]==content_predicate and
                           any(link[0]=='content' and link[1]==event[1] and
                               link[2]==t[1] for link in terms)
                           for t in terms)
            if values and not values.intersection(roles.values()) and not content_ok:
                return False
        return True
    group_branches=tuple(terms for terms in program if any(
        t[0] in ('role','participant') and len(t)==4 and t[2]=='actor' and
        t[3] in view.k.collections for t in terms))
    if group_branches and any(w.has('conj','together') for w in words):
        from .grounding import coordinated_nominals
        for terms in group_branches:
            event=next((t for t in terms if t[0]=='event'),None)
            if event is None:return False
            actor=next((t[3] for t in terms if t[0] in ('role','participant') and
                        t[1]==event[1] and t[2]=='actor'),None)
            predicate=next((i for i,w in enumerate(words)
                            if address(w.form)==event[2] and
                            not w.has('aux','cop','modal')),None)
            if actor not in view.k.collections or predicate is None:return False
            aux=max((i for i in range(predicate) if words[i].has('aux','cop','modal')),
                    default=-1)
            members=coordinated_nominals(words,aux+1,predicate)
            resolved=[]
            for label,_,_ in members:
                ids=view.resolve(label,False) or view.resolve(label)
                if len(ids)!=1:return False
                resolved.append(ids[0])
            if (frozenset(resolved)!=frozenset(x for x,_ in
                    view.k.collection_members(actor)) or
                    not any('?answer' in t for t in terms)):return False
        return True
    obligations=tuple(inverse(view,question))
    if obligations:return all(any(r.covers(terms) for r in obligations) for terms in program)
    from .joint import open_port
    explicit={address(w.form) for w in words if w.has('form:ongoing')}
    if explicit and any(('frame','?event','?answer') in branch for branch in program):
        if any(not open_port(c.op,explicit,'opcode') for c in view.claims if c.phase=='ongoing'):return False
    from .grounding import instrument_request
    use=instrument_request(language,words)
    if use:
        op,fields=use
        for terms in program:
            if ('event','?event',op) not in terms:return False
            slots={g[2]:g[3] for g in terms if g[0] in ('role','participant') and g[1]=='?event'}
            if slots.get('instrument')!='?answer':return False
            if any(slots.get(name) not in view.resolve(raw) for name,raw in fields.items()):return False
        return True
    cuts=[w.role() for w in words if w.role() in ('before','after')]
    if cuts:
        for terms in program:
            if any(t[0]=='historical_state' for t in terms):return False
            if any(t[0]=='state_window' for t in terms):
                if not any(t[0]=='stamp' for t in terms):return False
                tests={t[1] for t in terms if t[0]=='compute'}
                spanning=({'lower','ge'} if cuts[0]=='before'
                          else {'le','greater'}).issubset(tests)
                adjacent=('le' in tests if cuts[0]=='before' else 'ge' in tests)
                if not (spanning or adjacent):return False
    rows=language.questions(question)
    requirements={}
    for row in rows:
        fields=dict(row.roles)
        namespace=fields.get('speaker') or fields.get('context')
        if namespace and row.operator=='state':
            name=key(namespace)+'::'+str(fields.get('relation'))
            scoped=any(t[0] in ('state','state_window','historical_state','qualified')
                       and t[1]==name for terms in program for t in terms)
            owners=set(view.resolve(str(namespace),False))
            subjects=set(view.resolve(str(fields.get('actor','')),False))
            relations=set(view.resolve(str(fields.get('relation','')),False))
            values=(set(view.resolve(str(fields.get('value','')),False))
                    if fields.get('value') else set())
            def content_scope(terms):
                parents={t[1]:t[3] for t in terms
                         if t[0] in ('role','participant') and t[2]=='actor'
                         and t[3] in owners}
                links={t[1]:t[2] for t in terms if t[0]=='content' and t[1] in parents}
                for child in links.values():
                    if ('frame',child,'state') not in terms:continue
                    slots={t[2]:t[3] for t in terms
                           if t[0]=='frame_role' and t[1]==child}
                    if subjects and slots.get('actor') not in subjects:continue
                    if relations and slots.get('relation') not in relations:continue
                    if fields.get('value'):
                        if values and slots.get('value') not in values:continue
                    elif slots.get('value')!='?answer':continue
                    return True
                return False
            if not scoped and not any(content_scope(terms) for terms in program):return False
        if row.requested not in ('object','reason','truth','person'):continue
        op=address(row.operator)
        from .binding import orient
        orient(language,words,op,fields,row.requested)
        if row.operator=='state' or language.lexicon.word(op).has('cop'):continue
        # A questioned operator absent from the claims may be
        # witnessed by a declared-equivalent operator (curriculum
        # synonym groups); the audit credits the same equivalence
        # the compiler used to ground the plan.
        _allowed_ops={op}
        if not any(c.op==op for c in view.claims):
            _allowed_ops|={str(x).casefold() for x in
                           language.lexicon.groups.get(op,())}
        action=any(g[0] in ('event','frame') and g[2] in _allowed_ops for terms in program for g in terms)
        if not fields.get('location') and row.requested!='reason' and not action:continue
        # The initial frame may still contain the surface subject of
        # passive voice, or an addressee in the object position.
        if (row.requested=='object' and fields.get('item') and
                language.lexicon.word(op).has('communication','speaker','attitude')
                and any(w.has('goal_link') for w in words)):
            fields['to']=fields.pop('item')
        if fields.get('to') and language.lexicon.word(str(fields['to'])).known and any(
                w.has('goal_link') for w in words):
            fields['purpose']=fields.pop('to')
        # Verify explicit action arguments independently of the selected plan.
        if not any(c.op in _allowed_ops for c in view.claims):continue
        required={}
        for port in ('actor','item','location','to','origin','instrument','location_attribute','particle'):
            if not fields.get(port):continue
            raw=key(str(fields[port]))
            ids=view.resolve(raw,False)
            if not ids and language.lexicon.word(raw).has('indefinite','placeholder','unknown_object'):continue
            if not ids and not fields.get('location') and row.requested!='reason':
                # Complex descriptions are accounted for by their nested joins.
                continue
            required[port]=set(ids)
        def covers(terms):
            for t in terms:
                if t[0] not in ('event','frame') or t[2] not in _allowed_ops:continue
                slots={r[2]:r[3] for r in terms if r[0] in ('role','participant','frame_role') and r[1]==t[1]}
                for g in terms:
                    if g[0]=='peer' and g[1]==t[1] and row.requested=='person':
                        slots['instrument' if fields.get('instrument') else 'actor']=g[2]
                    if g[0]=='content' and g[1]==t[1]:
                        slots.update({f[2]:f[3] for f in terms if f[0]=='frame_role' and f[1]==g[2]})
                    if g[0]=='path' and g[1]==t[1] and len(g)>=6:
                        # Path stages are first-class graph edges.  Proof
                        # coverage must audit the same edge that execution
                        # used, rather than demand that origin/destination be
                        # duplicated as locally named event roles.
                        stage=g[4]
                        if stage in ('origin','waypoint','destination'):
                            slots[stage]=g[3]
                            if stage=='destination':slots['to']=g[3]
                if (row.requested=='reason' and 'location' in slots and 'to' not in slots
                        and language.lexicon.word(op).has('motion')):
                    slots['to']=slots['location']
                # A nested nominal may contribute a landmark to the
                # subordinate predicate rather than a matrix patient.
                bindings={v for v in slots.values() if str(v).startswith('?')}
                nested={e[1] for e in terms if e[0]=='role' and e[3] in bindings and e[1]!=t[1]}
                grounded={e[3] for e in terms if e[0]=='role' and e[1] in nested}
                if all(slots.get(k) in ids or (k=='item' and ids & grounded)
                       for k,ids in required.items()):return True
            return False
        # Different lexical frames are alternatives, not conjuncts. Each
        # successful occurrence must cover one complete reading by itself.
        for i,terms in enumerate(program):
            if any(t[0] in ('event','frame') and t[2] in _allowed_ops for t in terms) or not action:
                requirements[i]=requirements.get(i,False) or covers(terms)
    return all(requirements.values())
