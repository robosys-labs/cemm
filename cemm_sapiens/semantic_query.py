"""Abstract a question over the same native graph used by assertions.

The English adapter supplies learned lexical categories and question
proposals.  This module only opens ports on already represented content,
path, ordinal, collection, and inventory structures; it never reconstructs a
second set of statement roles from answer values.
"""
from __future__ import annotations

from .nucleus import QueryPlan
from .situation import key, singular
from .grounding import (coordinated_nominals,coordinated_ordinal_nominals,
                        resultative_transition,result_state_value)


def _words(language,text):
    return tuple(word for chunk in language.lexicon.chunks(text) for word in chunk)


def _surface(language,words):
    parts=language.lexicon.parts(tuple(words))
    return language._surface(parts[-1]) if parts else ''


def compile_graph(parser,text):
    """Yield graph abstractions whose requested node/edge is an open port."""
    from .questions import Request

    view=parser.v;language=getattr(view,'language',None)
    if language is None:return
    words=_words(language,text)
    if not words:return
    from .semantics import boundary as temporal_boundary
    temporal_cut,temporal_order=temporal_boundary(words)
    proposals=tuple(language.questions(text))
    emitted=set()
    state_pivot=next((i for i,word in enumerate(words)
                      if resultative_transition(language,word)),None)
    state_end=(next((i for i in range(state_pivot+1,len(words))
                     if words[i].role() in ('before','after') or
                     words[i].has('clause_link','comma')),len(words))
               if state_pivot is not None else len(words))
    state_value=result_state_value(language,words,state_pivot)
    if (state_pivot is not None and state_value is None and
            words[state_pivot].has('cop','state','equal')):
        # A copular/state pivot with no tagged predicative complement may
        # still take an unknown word as its value (kept compiler-only;
        # proof coverage treats only attributed values as evidence).
        state_value=next((word for word in words[state_pivot+1:state_end]
                          if not word.known and not word.inflected and
                          not word.proper and not word.role() and
                          not word.has('drop','comma','clause_link','neg','negative',
                                       'interrogative','ordinal')),None)
    state_actor_ids=()
    if state_pivot is not None:
        aux=max((i for i in range(state_pivot)
                 if words[i].has('aux','modal','cop','interrogative')),default=-1)
        actor_surface=_surface(language,words[aux+1:state_pivot])
        if actor_surface:state_actor_ids=parser.ids(actor_surface)

    def emit(constraints,*,lesson='',ordinal=None,polar=False,negate=False,select='?answer',
             answer_shape=None,aggregation=None):
        # The requested semantic category is also a realization contract.
        # Without it an entity reached through an ``after``/``before`` port
        # is rendered as a temporal scalar (``after Kris``), even though the
        # graph correctly selected the person ``Kris``.  Preserve that type
        # across both learned and productive inverse derivations.
        if answer_shape is None:
            requested=proposals[0].requested if proposals else ''
            answer_shape=('entity' if requested in ('person','object') else
                          'spatial' if requested=='location' else 'scalar')
        plan=QueryPlan((select,),tuple(constraints),aggregation=aggregation,
                       answer_shape=answer_shape)
        signature=plan.constraints
        if signature in emitted:return
        emitted.add(signature)
        return Request(plan,polar=polar,ordinal=ordinal,negate=negate,
                       lesson=lesson or language.base_source)

    def witnessed_markers(fragment,subject):
        """Materialise every source occurrence licensed by a boundary clause.

        ``Compiler._markers`` intentionally preserves an open event variable
        when more than lexical matching is needed (most notably an object
        pronoun whose domain is revised by the matrix bearer).  A causal or
        interval edge, however, is addressed by a source frame identity.  Join
        the open description against the kernel here and carry *all* complete
        witnesses forward.  This is execution-guided reconstruction, not a
        winner-taking parser switch: ambiguous occurrences yield independent
        live plans with their original probabilities.
        """
        seen=set()
        for marker in parser._markers(fragment,subject):
            event=next((term for term in marker if term[0]=='event'),None)
            if event is None:continue
            if not str(event[1]).startswith('?'):
                signature=(tuple(marker),event[1])
                if signature not in seen:
                    seen.add(signature);yield tuple(marker),event[1]
                continue
            variable=event[1]
            for solution in view.k.solve(QueryPlan((variable,),tuple(marker))):
                bindings=dict(solution.bindings)
                identity=bindings.get(variable,solution.value)
                if identity is None or str(identity).startswith('?'):continue
                realised=tuple(tuple(bindings.get(value,value) for value in term)
                               for term in marker)
                signature=(realised,identity)
                if signature in seen:continue
                seen.add(signature);yield realised,identity

    # A copular nominal can carry its own relational complement: ``a gift
    # for Nia``, ``a jar of milk``, ``the key to the shed``.  The shallow
    # question grammar often sees only identity (``who was the gift for``),
    # but the assertion graph already records which native port the marker
    # licensed.  Recover that port from the source occurrence and open it;
    # do not maintain a second table of question-only constructions.
    copula=next((i for i,w in enumerate(words) if w.has('cop')),None)
    marker=next((i for i,w in enumerate(words)
                 if copula is not None and i>copula and w.role()),None)
    if marker is None and copula is not None and len(words)>copula+2:
        # An unknown trailing function word (``about`` in ``What was
        # the book about?``) carries no learned role; as the final
        # non-nominal token it is still the nominal's marker.
        tail=words[-1]
        if (not tail.known and not tail.proper
                and not tail.has('noun_like','thing','person','food','container',
                                 'place','time_hint','drop','interrogative',
                                 'aux','cop','modal')):
            marker=len(words)-1
    if copula is not None and marker is not None:
        time_word=next((word for word in words[marker+1:]
                        if word.has('time','time_hint')),None)
        if time_word is not None:
            subject_surface=_surface(language,tuple(w for w in words[copula+1:marker]
                if not w.has('drop','interrogative','aux','modal','comma')))
            subjects=parser.subjects(subject_surface) if subject_surface else ()
            times=parser.ids(time_word.form)
            for subject,prefix in subjects:
                for claim in view.claims:
                    roles=dict(claim.roles)
                    if roles.get('time') not in times:continue
                    bearer=next((port for port in ('item','actor','shade_target')
                                 if roles.get(port)==subject),None)
                    location=next((port for port in ('location','to')
                                   if roles.get(port)),None)
                    if not bearer or not location:continue
                    request=emit((*prefix,('event',claim.uid,claim.op),
                                  ('role',claim.uid,bearer,subject),
                                  ('role',claim.uid,'time',roles['time']),
                                  ('role',claim.uid,location,'?answer')),
                                 answer_shape='spatial')
                    if request:yield request
    if (copula is not None and marker is not None and
            not words[marker].has('prep:time') and
            not any(word.has('time','time_hint') for word in words[marker+1:])):
        nominal=_surface(language,tuple(w for w in words[copula+1:marker]
            if not w.has('drop','interrogative','aux','modal','comma')))
        nominal_ids=parser.ids(nominal) if nominal else ()
        marker_word=words[marker]
        preferred=(('origin',) if marker_word.has('prep:origin') else
                   ('to','recipient','purpose') if marker_word.has(
                       'destination','indirect','goal_link','prep:target') else
                   ('location',) if marker_word.has('prep:location') else
                   (marker_word.role(),))
        request_kind=proposals[0].requested if proposals else ''
        # An overt wh nominal (``which meal were the rolls for``)
        # restricts the answer category; a person recipient port
        # cannot answer a non-person nominal question.
        wh_noun=next((w for w in reversed(words[:copula])
                      if not w.has('drop','interrogative')),None)
        if request_kind in ('person','object','location') and nominal_ids:
            for claim in view.claims:
                bound=dict(claim.roles)
                anchors=[role for role,value in bound.items()
                         if value in nominal_ids]
                if not anchors:continue
                for anchor in anchors:
                    linked=[role for role,value in bound.items()
                            if role.startswith(anchor+'/') and
                            not role.endswith(('/link','/relation')) and value and
                            key(str(view.display(bound.get(anchor+'/link',''))))==
                            key(marker_word.form)]
                    ports=linked or [role for role in preferred
                                     if bound.get(role) and role not in anchors]
                    for port in ports:
                        if (request_kind!='person' and wh_noun is not None
                                and not wh_noun.has('person')
                                and language.lexicon.word(key(str(
                                    view.display(bound.get(port))))).has('person')):
                            continue
                        request=emit((('event',claim.uid,claim.op),
                                      ('role',claim.uid,anchor,bound[anchor]),
                                      ('role',claim.uid,port,'?answer')))
                        if request:yield request

    # A nominal dimension can be acquired before its exact relation name is
    # known.  In ``what shape was the tin``, the word ``shape`` is typed as a
    # label but the shallow grammar can only propose the generic ``kind``
    # relation.  Resolve that open label against the bearer's represented,
    # lexically typed descriptive states.  A unique relation is executable;
    # two live dimensions remain ambiguous instead of being guessed away.
    # This same operation covers newly learned labels (texture, finish, etc.)
    # without a question-side phrase table.
    dimension=(next((word for word in words[:copula]
                     if word.has('label') and not word.has('interrogative')),None)
               if copula is not None else None)
    if dimension is not None and proposals:
        subject_surface=_surface(language,tuple(
            word for word in words[copula+1:]
            if not word.has('drop','interrogative','aux','modal','comma') and
            not word.role()))
        for subject,prefix in parser.subjects(subject_surface) if subject_surface else ():
            candidates=[]
            for state in view.k.states:
                if (state.subject!=subject or state.polarity<1 or
                        state.episode!=view.k.episode):continue
                value_word=language.lexicon.word(key(str(view.display(state.value))))
                if value_word.has('attribute','color','number'):
                    candidates.append(state.relation)
            relations=tuple(dict.fromkeys(candidates))
            if len(relations)!=1:continue
            relation=relations[0]
            historical=any(word.has('tense:past') for word in words)
            atom=(('historical_state',relation,subject,'?answer','?stamp')
                  if historical else ('state',relation,subject,'?answer'))
            request=emit((*prefix,atom),lesson=proposals[0].source,
                         answer_shape='scalar')
            if request:yield request

    # A post-event result asks for the open consequence port of one named
    # occurrence.  Bind the subordinate clause to a source occurrence first,
    # then traverse its native causal edge.  This is deliberately stronger
    # than ``result.start > event.start``: immediate postconditions commonly
    # share the same discourse tick, while an unrelated later state must not
    # answer the question.
    boundary=next((i for i,word in enumerate(words)
                   if word.role() in ('before','after')),None)
    if (boundary is not None and words[boundary].role()=='after' and
            state_pivot is not None and state_pivot<boundary and
            state_actor_ids):
        matrix_op=language.lemma(words[state_pivot].form)
        anchor_words=words[boundary+1:]
        claims={claim.uid:claim for claim in view.claims}
        for actor in state_actor_ids:
            for marker,anchor_uid in witnessed_markers(anchor_words,actor):
                for edge in view.k.causes.values():
                    if edge.direction<=0 or edge.cause!='frame:'+anchor_uid:continue
                    effect_uid=edge.effect.removeprefix('frame:')
                    effect=claims.get(effect_uid)
                    if not effect or effect.op!=matrix_op:continue
                    roles=dict(effect.roles)
                    if roles.get('actor')!=actor:continue
                    result_role=next((role for role in
                                      ('color','attribute','value','condition','item')
                                      if roles.get(role)),None)
                    if result_role is None:continue
                    request=emit((*marker,('causal_link','frame:'+anchor_uid,
                                           'frame:'+effect_uid,'?kind',edge.direction),
                                  ('event',effect_uid,effect.op),
                                  ('role',effect_uid,'actor',actor),
                                  ('role',effect_uid,result_role,'?answer')))
                    if request:yield request

    # Open the value port that the represented transition actually owns.
    # Statement reconstruction may store a result as ``attribute``, ``color``,
    # ``value`` or a canonical ``result`` edge; an inverse question must not
    # guess a second, narrower ``item`` grammar.  With an ``after`` clause,
    # require either an explanatory edge or the native endpoint relation.
    open_result=(state_pivot is not None and not any(
        word.role() or word.has('verb_particle')
        for word in words[state_pivot+1:state_end]))
    if (state_pivot is not None and state_value is None and state_actor_ids and
            open_result):
        matrix_op=language.lemma(words[state_pivot].form)
        for actor in state_actor_ids:
            effects=[]
            for claim in view.claims:
                roles=dict(claim.roles)
                if claim.op!=matrix_op or roles.get('actor')!=actor:continue
                result_role=next((name for name in
                    ('result','attribute','color','value','condition','item')
                    if roles.get(name)),None)
                if result_role:effects.append((claim,result_role))
            if boundary is None:
                for effect,result_role in effects:
                    request=emit((('event',effect.uid,effect.op),
                                  ('role',effect.uid,'actor',actor),
                                  ('role',effect.uid,result_role,'?answer')))
                    if request:yield request
                continue
            if words[boundary].role()!='after':continue
            for marker,anchor_uid in witnessed_markers(words[boundary+1:],actor):
                anchor='frame:'+anchor_uid
                for effect,result_role in effects:
                    target='frame:'+effect.uid
                    links=[('causal_link',anchor,target,'?kind','?direction')
                           for edge in view.k.causes.values()
                           if edge.cause==anchor and edge.effect==target and edge.direction>0]
                    links.extend(('temporal',anchor,'ends',target)
                                 for edge in view.k.temporal
                                 if (edge.left,edge.relation,edge.right)==
                                    (anchor,'ends',target))
                    for link in dict.fromkeys(links):
                        request=emit((*marker,link,
                                      ('event',effect.uid,effect.op),
                                      ('role',effect.uid,'actor',actor),
                                      ('role',effect.uid,result_role,'?answer')))
                        if request:yield request

    # An open event-result question (``what happened to X after Y``) asks for
    # the consequence affecting X, not for a role on the subordinate event.
    # Identify the underspecified matrix predicate structurally, bind the
    # witnessed boundary, then traverse the same cause/result graph used by
    # declarative inference.
    if boundary is not None and words[boundary].role()=='after':
        matrix_predicate=next((i for i in range(boundary)
            if words[i].has('verb_like','form:completed') and
               not words[i].has('aux','cop','modal')),None)
        target_marker=next((i for i in range((matrix_predicate or -1)+1,boundary)
                            if words[i].role()=='target'),None)
        abstract=bool(matrix_predicate is not None and
                      language.lemma(words[matrix_predicate].form) not in
                      {claim.op for claim in view.claims} and
                      any(word.has('interrogative') for word in words[:matrix_predicate]))
        if abstract and target_marker is not None:
            surface=_surface(language,words[target_marker+1:boundary])
            for affected in parser.ids(surface) if surface else ():
                for marker,anchor_uid in witnessed_markers(
                        words[boundary+1:],affected):
                    anchor='frame:'+anchor_uid
                    linked=[]
                    for edge in view.k.causes.values():
                        if edge.cause!=anchor or edge.direction<=0:continue
                        effect=view.k._event_index.get(edge.effect.removeprefix('frame:'))
                        if not effect or affected not in effect.roles.values():continue
                        linked.append((effect,edge))
                    # A host event carrying its result is the maximally
                    # informative consequence; its structural result child is
                    # not a second answer.
                    rich=[pair for pair in linked if pair[0].roles.get('result')]
                    for effect,edge in rich or [pair for pair in linked
                            if pair[0].phase!='result'] or linked:
                        result_role=next((name for name in
                            ('result','attribute','color','value','condition')
                            if effect.roles.get(name)),None)
                        base=(*marker,('causal_link',anchor,'frame:'+effect.identity,
                                      edge.kind,edge.direction),
                              ('event',effect.identity,effect.operator))
                        if result_role:
                            request=emit((*base,('role',effect.identity,result_role,
                                                 '?answer')),answer_shape='event')
                        else:
                            request=emit(base,select='frame:'+effect.identity,
                                         answer_shape='event')
                        if request:yield request

    # Copular polar states use the same witnessed boundary matcher.  The
    # shallow question grammar can legitimately propose a partial reading of
    # the subordinate verb; reconstruct the matrix and subordinate clauses
    # independently, then join them by interval evidence.  A later-starting
    # state is an additional live interpretation, not a replacement for the
    # state already spanning the boundary.
    if boundary is not None:
        matrix=words[:boundary]
        cop=next((i for i,word in enumerate(matrix) if word.has('cop')),None)
        value_at=max((i for i,word in enumerate(matrix)
                      if word.has('attribute','color') and i!=(cop or -1)),
                     default=-1)
        if cop is not None and value_at>cop:
            subject_surface=_surface(language,matrix[cop+1:value_at])
            subjects=parser.ids(subject_surface) if subject_surface else ()
            values=parser.ids(matrix[value_at].form)
            relation='color' if matrix[value_at].has('color') else 'attribute'
            polar=not any(word.has('interrogative') for word in matrix)
            for subject in subjects:
                for value in values:
                    for marker in parser._markers(words[boundary+1:],subject):
                        direction=words[boundary].role()
                        window=('state_window',relation,subject,value,'?start','?stop')
                        if direction=='after':
                            tests=(('compute','ge','?start','?boundary',True),)
                        else:
                            tests=(('compute','le','?stop','?boundary',True),)
                        request=emit((*marker,window,*tests),polar=polar,
                                     select=subject if polar else '?answer')
                        if request:yield request

    # Causal questions abstract the supported effect frame.  Result-state
    # predicates keep their learned attribute port; they are not forced
    # through the legacy event ``item`` convention on the inverse path.
    represented_ops={claim.op for claim in view.claims}
    secondary_op=None
    if state_pivot is not None:
        secondary_at=max((i for i in range(state_pivot)
            if language.lemma(words[i].form) in represented_ops and
               not words[i].has('aux','cop','modal','interrogative')),default=-1)
        if secondary_at>=0:secondary_op=language.lemma(words[secondary_at].form)

    # A causative host question (``what made Neri jump off?`` / ``what
    # caused the cup to fall?``) does not ask for a participant of ``make``.
    # Its complement describes the represented *effect* and the open port is
    # the incoming causal edge.  Lower that topology directly, retaining the
    # embedded actor, result value, and particle as ordinary graph
    # restrictions.  This is the inverse of the same cause/effect structure
    # used by a ``why`` question; no question-only event is invented.
    causative_descriptions=[]
    for row in proposals:
        roles=dict(row.roles)
        embedded=roles.get('result') or roles.get('purpose')
        affected=roles.get('item') or roles.get('actor')
        if (row.requested in ('object','person') and embedded and affected and
                language.has(row.operator,'cause')):
            causative_descriptions.append(
                (str(embedded),str(affected),row.source))
    # An incomplete construction may absorb the embedded predicate into one
    # nominal (``Tavi step back``).  The document supplies stronger semantic
    # evidence: an overt causative followed by exactly one represented
    # predicate.  Recover that boundary without forcing a strict parse; if
    # several represented predicates fit, all remain unresolved.
    cause_at=next((i for i,word in enumerate(words)
                   if language.has(word.form,'cause')),None)
    if cause_at is not None:
        embedded_hits=[i for i in range(cause_at+1,len(words))
                       if parser.lex(words[i].form) in represented_ops and
                       not words[i].has('aux','cop','modal','interrogative')]
        if len(embedded_hits)==1:
            embedded_at=embedded_hits[0]
            affected=' '.join(word.form for word in words[cause_at+1:embedded_at]
                              if not word.has('drop','aux','modal','interrogative'))
            if affected:
                causative_descriptions.append(
                    (words[embedded_at].form,affected,language.base_source))
    for embedded,affected,source in dict.fromkeys(causative_descriptions):
        actors=parser.ids(str(affected))
        if not actors:continue
        embedded_op=parser.lex(str(embedded))
        values=set(parser.ids(str(embedded)))
        particle=next((word.form.casefold() for word in words
                       if word.has('verb_particle','direction') and
                       word.form.casefold()!=key(str(embedded))),None)
        for claim in view.claims:
            bound=dict(claim.roles)
            if bound.get('actor') not in actors:continue
            result_role=next((name for name in
                ('result','attribute','color','value','condition','item')
                if values and bound.get(name) in values),None)
            if claim.op!=embedded_op and result_role is None:continue
            if particle and key(str(view.display(bound.get('particle'))))!=particle:
                continue
            terms=[('event',claim.uid,claim.op),
                   ('role',claim.uid,'actor',bound['actor'])]
            if result_role:
                terms.append(('role',claim.uid,result_role,bound[result_role]))
            if particle:
                terms.append(('role',claim.uid,'particle',bound['particle']))
            terms.append(('causal_link','?answer','frame:'+claim.uid,
                          '?kind','?direction'))
            request=emit(tuple(terms),lesson=source,answer_shape='event')
            if request:yield request

    # Aspectual hosts explain the onset/continuation/cessation of their child
    # activity.  A reason question must therefore constrain both frames and
    # ask for the cause of the host, rather than accepting the child predicate
    # itself as an answer.
    for row in proposals:
        if row.requested!='reason':continue
        aspect_at=next((i for i,word in enumerate(words) if word.has('aspectual')),None)
        if aspect_at is None:continue
        embedded=next((i for i in range(aspect_at+1,len(words))
                       if not words[i].has('drop','aux','cop','modal','interrogative')
                       and not words[i].role() and
                       (words[i].inflected or not words[i].known or
                        language.lemma(words[i].form) in represented_ops)),None)
        if embedded is None:continue
        parent_op=language.lemma(words[aspect_at].form)
        child_op=parser.lex(words[embedded].form)
        roles=dict(row.roles)
        # Shallow inverse proposals commonly promote the aspectual host into
        # the actor slot (``Ivo stop filling`` -> actor=stop).  Recover the
        # controller from the independently delimited surface span between the
        # auxiliary and host, then fall back to the proposal only when that
        # span is not uniquely grounded.
        auxiliary=max((i for i in range(aspect_at)
                       if words[i].has('aux','modal','cop')),default=-1)
        actor_surface=_surface(language,tuple(
            word for word in words[auxiliary+1:aspect_at]
            if not word.has('drop','interrogative','comma','clause_link') and
            not word.role()))
        actors=parser.ids(actor_surface) if actor_surface else ()
        if not actors and roles.get('actor'):
            actors=parser.ids(str(roles['actor']))
        patient_end=next((i for i in range(embedded+1,len(words))
                          if words[i].role() or
                          words[i].has('comma','clause_link','conj')),len(words))
        patient_material=tuple(word for word in words[embedded+1:patient_end]
            if not word.has('drop','interrogative','aux','modal','cop') and
            not word.role())
        patient_surface=_surface(language,patient_material)
        patients=parser.ids(patient_surface) if patient_surface else ()
        if patient_surface and len(patients)!=1:continue
        for link in view.k.content_links:
            parent=view.k._event_index.get(link.parent.removeprefix('frame:'))
            child=view.k._event_index.get(link.child.removeprefix('frame:'))
            if (not parent or not child or parent.operator!=parent_op or
                    child.operator!=child_op or actors and
                    parent.roles.get('actor') not in actors):continue
            terms=(('event',parent.identity,parent.operator),
                   ('role',parent.identity,'actor',parent.roles.get('actor')),
                   ('content',parent.identity,'frame:'+child.identity),
                   ('frame','frame:'+child.identity,child.operator),
                   ('frame_role','frame:'+child.identity,'actor',
                    child.roles.get('actor')),
                   *((('frame_role','frame:'+child.identity,'item',patients[0]),)
                     if patients else ()),
                   ('causal_link','?answer','frame:'+parent.identity,
                    '?kind','?direction'))
            request=emit(terms,lesson=row.source)
            if request:yield request

    for row in proposals:
        if row.requested!='reason':continue
        roles=dict(row.roles)
        op=(language.lemma(words[state_pivot].form)
            if state_pivot is not None and state_value is not None
            else language.lemma(row.operator))
        actors=(state_actor_ids if state_pivot is not None and state_value is not None
                else parser.ids(str(roles.get('actor',''))) if roles.get('actor') else ())
        described=(state_value.form if state_pivot is not None and state_value is not None
                   else str(roles.get('attribute') or roles.get('item') or ''))
        if not described:
            # Secondary predicates are material result ports, not a second
            # event merely because the shallow question proposal selected the
            # adjective as its operator (``swing open``).  Recover the overt
            # value from its lexical category and bind it to a represented
            # host below.
            result_word=next((word for word in reversed(words)
                              if word.has('attribute','color') and
                              not word.has('ordinal','drop')),None)
            if result_word is not None:described=result_word.form
        descriptions=parser.ids(described) if described else ()
        # An overt but ungrounded participant is a failed restriction, not an
        # invitation to match any effect with the same predicate.  Keeping it
        # open here made ``the gate`` silently address ``the door``.
        if described and not descriptions:continue
        host_claims=[]
        mentioned_ops={language.lemma(word.form) for word in words
                       if language.lemma(word.form) in represented_ops and
                       not word.has('aux','cop','modal','interrogative')}
        if descriptions:
            for claim in view.claims:
                bound=dict(claim.roles)
                if (claim.op in mentioned_ops and
                        (not actors or bound.get('actor') in actors) and
                        bound.get('result') in descriptions):host_claims.append(claim)
        candidates=host_claims or [claim for claim in view.claims if claim.op==op]
        for claim in candidates:
            bound=dict(claim.roles)
            if actors and bound.get('actor') not in actors:continue
            value_role=next((name for name in ('result','attribute','color','item','value')
                             if bound.get(name)),None)
            value=bound.get(value_role) if value_role else None
            if descriptions and value not in descriptions:continue
            effect='frame:'+claim.uid
            material=(('role',claim.uid,'actor',bound['actor']),) if bound.get('actor') else ()
            if value_role and value:
                material=(*material,('role',claim.uid,value_role,value))
            request=emit((('event',claim.uid,claim.op),*material,
                          ('causal_link','?answer',effect,'?kind','?direction')),
                         lesson=row.source)
            if request:yield request

    # Canonical path stages are already in the world graph.  The preposition
    # chooses which stage is opened; it never remaps an event role.  A path
    # marker such as a learned locative/particle is retained as a qualifier
    # constraint, so two different waypoints cannot be conflated.
    path_emitted=False
    for row in proposals:
        # Resolve through the same learned predicate address used by
        # assertions. Productive morphology may otherwise write ``haule``
        # while the inverse question searches only for ``haul``.
        roles=dict(row.roles);op=parser.lex(row.operator)
        if row.requested!='location' or not roles.get('actor'):continue
        marker=next((word for word in reversed(words)
                     if word.role()=='location'),None)
        stages=('origin',) if 'prep:origin' in row.flags else (
               ('destination',) if 'prep:target' in row.flags else ())
        known={event.operator for step in view.k.paths
               if (event:=view.k._event_index.get(step.event.removeprefix('frame:')))}
        if op not in known and not language.has(op,'motion','travel','move_item'):continue
        if not stages and marker is not None:
            observed={step.stage for step in view.k.paths
                      if step.qualifier==marker.form.casefold() and
                      (event:=view.k._event_index.get(
                          step.event.removeprefix('frame:'))) and
                      event.operator==op}
            # With no matching source stage, retain a qualified waypoint
            # request which will fail visibly.  Falling back to a destination
            # would silently discard the question's material qualifier.
            stages=tuple(sorted(observed)) or ('waypoint',)
        if not stages and marker is None:
            represented_stages={step.stage for step in view.k.paths
                if (event:=view.k._event_index.get(
                    step.event.removeprefix('frame:'))) and
                event.operator==op}
            # An unqualified ``where`` opens the only represented endpoint.
            # Multiple stages remain unresolved rather than being silently
            # collapsed to the destination.
            if represented_stages=={'destination'}:stages=('destination',)
        if not stages:continue
        actors=parser.ids(str(roles['actor']))
        if not actors:
            predicate=next((i for i,word in enumerate(words)
                            if language.lemma(word.form)==op and
                            not word.has('aux','cop','modal','interrogative')),None)
            if predicate is not None:
                aux=max((i for i in range(predicate)
                         if words[i].has('aux','modal','cop')),default=-1)
                members=coordinated_ordinal_nominals(words,aux+1,predicate)
                resolved=[]
                for label,_,_ in members:
                    ids=parser.ids(label)
                    if len(ids)!=1:resolved=[];break
                    resolved.append(ids[0])
                if resolved:
                    signature=frozenset(resolved)
                    actors=tuple(group.identity for group in
                        view.k.collections.values()
                        if frozenset(x for x,_ in group.members)==signature)
        items=parser.ids(str(roles['item'])) if roles.get('item') else (None,)
        tags=language.tags(op)
        for stage in stages:
            for actor in actors:
                for item in items:
                    # The represented route is stronger evidence about what
                    # moved than a missing lexical class for an unseen verb.
                    # Join the known event participants to its path graph and
                    # use a unique mover; lexical selection remains the
                    # fallback when no source route has yet been projected.
                    source_movers={step.mover for step in view.k.paths
                        if (event:=view.k._event_index.get(
                            step.event.removeprefix('frame:'))) and
                        event.operator==op and event.roles.get('actor')==actor and
                        (item is None or event.roles.get('item')==item)}
                    mover=(next(iter(source_movers)) if len(source_movers)==1 else
                           item if item and tags&{'move_item','give','pass','transfer'}
                           else actor)
                    terms=(('event','?event',op),('participant','?event','actor',actor),
                           *((('role','?event','item',item),) if item else ()),
                           ('path','?event',mover,'?answer',stage,'?path_index'))
                    if marker is not None:
                        terms=(*terms,('path_qualifier','?event',mover,'?answer',
                                       stage,'?path_index',marker.form.casefold()))
                    ordinal=(-1 if row.flags&{'last','latest','end'} else
                             0 if row.flags&{'first','initial','start'} else None)
                    request=emit(terms,lesson=row.source,ordinal=ordinal)
                    if request:
                        path_emitted=True
                        yield request

    # A resultative question is the assertion graph with its bearer port
    # opened: ``what became wet`` and ``the cloth became wet`` share the same
    # operator and attribute edge.  The attribute token cannot become the
    # actor merely because the wh subject is absent.
    for row in proposals:
        if row.requested not in ('object','person'):continue
        pivot=state_pivot
        if pivot is None:continue
        value=state_value
        if value is None:continue
        values=parser.ids(value.form)
        if len(values)!=1:continue
        role='color' if value.has('color') else 'attribute'
        request=emit((('event','?result_event',language.lemma(words[pivot].form)),
                      ('role','?result_event',role,values[0]),
                      ('role','?result_event','actor','?answer')),lesson=row.source)
        if request:yield request

    # Coordinated ordinal descriptions denote a set of independently ranked
    # members in one sequence (``who were first and third``).  Do not collapse
    # the conjunction into the first lexical ordinal, and do not union rows
    # from unrelated sequences: sharing ``?scope`` makes the coordination a
    # single executable graph constraint.
    ordinal_words=tuple(word for word in words if word.has('ordinal'))
    ordinal_indices=tuple(dict.fromkeys(
        -1 if word.has('last','latest','end') else
        language.lexicon.ordinal.get(word.form.casefold())
        for word in ordinal_words))
    ordinal_indices=tuple(index for index in ordinal_indices if index is not None)
    coordinated_ordinals=(len(ordinal_indices)>1 and
                          any(word.has('conj') for word in words))
    initial_request=words[0].has('interrogative')
    if (coordinated_ordinals and initial_request and
            any(word.has('cop') for word in words)):
        variables=tuple(f'?member{i}' for i in range(len(ordinal_indices)))
        constraints=tuple(('ordinal',variable,int(index),'?scope','actor')
                          for variable,index in zip(variables,ordinal_indices))
        plan=QueryPlan(variables,constraints,answer_shape='entity_set')
        if plan.constraints not in emitted:
            emitted.add(plan.constraints)
            source=(proposals[0].source if proposals else language.base_source)
            yield Request(plan,lesson=source)

    # Direct ordinal descriptions join the active sequence.  Later nominal
    # uses (``the second child``) are resolved by Situation.resolve and thus
    # share this same constraint on statement and question paths.
    ordinal_word=(None if coordinated_ordinals else
                  next((word for word in words if word.has('ordinal')),None))
    if ordinal_word:
        index=(-1 if ordinal_word.has('last','latest','end') else
               language.lexicon.ordinal.get(ordinal_word.form.casefold()))
        if index is not None:
            for row in proposals:
                if row.requested=='person' and any(word.has('cop') for word in words):
                    request=emit((('ordinal','?answer',int(index),'?scope','actor'),),
                                 lesson=row.source)
                    if request:yield request
                # A nominal ordinal can constrain an ordinary event role:
                # ``What did the third child open?``.  Join the event actor
                # to the same sequence record used by the assertion.
                slot={'object':'item','location':'location','time':'time',
                      'number':'amount'}.get(row.requested)
                roles=dict(row.roles);op=language.lemma(row.operator)
                nominal_ordinal=key(str(roles.get('actor_attribute','')))==key(
                    ordinal_word.form)
                if slot and roles.get('actor') and nominal_ordinal:
                    terms=[('event','?ordinal_event',op),
                           ('role','?ordinal_event','actor','?ordinal_subject'),
                           ('ordinal','?ordinal_subject',int(index),'?scope','actor'),
                           ('role','?ordinal_event',slot,'?answer')]
                    for role,value in roles.items():
                        if role in ('actor','actor_attribute','phase','sign','answer_role'):continue
                        ids=parser.ids(str(value))
                        if len(ids)==1:terms.insert(-1,('role','?ordinal_event',role,ids[0]))
                    request=emit(tuple(terms),lesson=row.source)
                    if request:yield request

    # Reconstruct an arbitrary-depth content chain once, with the wh-port
    # left open at the level where it occurs.  Every link and event predicate
    # is the same native edge written by statement reconstruction.
    content_chain_emitted=False
    outer=next((i for i,word in enumerate(words)
                if word.has('attitude','belief','report','goal','objective','aspectual')),None)
    if outer is not None:
        outer_op=language.lemma(words[outer].form)
        represented_outer=any(
            (parent:=view.k._event_index.get(link.parent.removeprefix('frame:'))) and
            parent.operator==outer_op for link in getattr(view.k,'content_links',()))
        operations=[]
        if represented_outer:
            for i in range(outer,len(words)):
                word=words[i];lemma=parser.lex(word.form)
                if i==outer:
                    operations.append((i,lemma));continue
                if (lemma in parser.operations and
                        not word.has('aux','cop','modal','interrogative','drop') and
                        (word.has('attitude','belief','report','goal','objective','aspectual',
                                  'form:ongoing','form:completed','motion','travel','predicates')
                         or words[outer].has('aspectual') and word.inflected
                         or i and words[i-1].has('goal_link'))):
                    operations.append((i,lemma))
        if len(operations)>=2:
            request_kind=proposals[0].requested if proposals else ''

            def identities(lo,hi):
                members=coordinated_nominals(words,lo,hi)
                if members:
                    identities_=[]
                    for label,_,_ in members:
                        ids=parser.ids(label)
                        if len(ids)!=1:return ()
                        identities_.append(ids[0])
                    signature=frozenset(identities_)
                    groups=[group.identity for group in view.k.collections.values()
                            if frozenset(x for x,_ in group.members)==signature]
                    return tuple(groups) if len(groups)==1 else ()
                material=tuple(w for w in words[lo:hi]
                               if not w.has('drop','clause_link','interrogative','aux','cop',
                                            'modal','goal_link','comma') and not w.role())
                value=_surface(language,material)
                return parser.ids(value) if value else ()

            actor_ids=[];actor_overt=[]
            aux=max((i for i in range(outer) if words[i].has('aux','modal','cop')),
                    default=-1)
            actor_ids.append(identities(aux+1,outer));actor_overt.append(bool(actor_ids[0]))
            for (left,_),(right,_) in zip(operations,operations[1:]):
                found=identities(left+1,right)
                actor_ids.append(found or actor_ids[-1])
                actor_overt.append(bool(found))
            terms=[('phase','?content_0','?content_phase_0'),
                   ('frame','?content_0',operations[0][1])]
            answer_role=''
            if actor_ids[0]:
                if len(actor_ids[0])==1:
                    terms.append(('frame_role','?content_0','actor',actor_ids[0][0]))
            elif request_kind=='person':
                terms.append(('frame_role','?content_0','actor','?answer'))
                answer_role='matrix_actor'
            for level,(_,op) in enumerate(operations[1:],1):
                terms.extend((('content_frame',f'?content_{level-1}',f'?content_{level}'),
                              ('phase',f'?content_{level}',f'?content_phase_{level}'),
                              ('frame',f'?content_{level}',op)))
                if len(actor_ids[level])==1:
                    terms.append(('frame_role',f'?content_{level}','actor',
                                  actor_ids[level][0]))
            tail_start=operations[-1][0]+1
            marker=next((i for i in range(tail_start,len(words)) if words[i].role()),None)
            object_end=marker if marker is not None else len(words)
            objects=identities(tail_start,object_end)
            deepest=f'?content_{len(operations)-1}'
            if (request_kind=='person' and actor_ids[0] and objects and
                    not actor_overt[-1] and marker is None):
                # A trailing beneficiary marker (``... bake bread for her
                # aunt``) asks for that complement, not for the embedded
                # actor: opening the actor here answered ``Zara`` to
                # ``Who did Zara want to bake bread for?``.
                # In ``Who did Mara want to mend the cart?`` the matrix actor
                # is overt and the embedded patient is overt, leaving the
                # embedded actor as the only participant gap.  Open that
                # native frame port instead of asking for the content label.
                inherited=('frame_role',deepest,'actor',actor_ids[-1][0])
                terms=[term for term in terms if term!=inherited]
                terms.append(('frame_role',deepest,'actor','?answer'))
                answer_role='embedded_actor'
            if len(objects)==1:
                terms.append(('frame_role',deepest,'item',objects[0]))
            marker_role=''
            complements=()
            if marker is not None:
                marker_role={'target':'to'}.get(words[marker].role(),words[marker].role())
                complements=identities(marker+1,len(words))
                if len(complements)==1:
                    terms.append(('frame_role',deepest,marker_role,complements[0]))
            if not answer_role:
                if request_kind=='time':
                    # ``when did X begin/finish Y`` addresses the matrix
                    # boundary, not a fabricated time role on Y.  Infer the
                    # available temporal port from the represented parent
                    # frames; ambiguity remains open if sources disagree.
                    temporal=set()
                    for link in getattr(view.k,'content_links',()):
                        parent=view.k._event_index.get(link.parent.removeprefix('frame:'))
                        child=view.k._event_index.get(link.child.removeprefix('frame:'))
                        if (parent and child and parent.operator==operations[0][1] and
                                child.operator==operations[1][1]):
                            temporal.update(role for role in ('time','before','after')
                                            if parent.roles.get(role))
                    if len(temporal)==1:
                        role=next(iter(temporal))
                        terms.append(('frame_role','?content_0',role,'?answer'))
                        answer_role='matrix_time'
                if (not answer_role and marker is not None and not complements and
                        request_kind in ('person','location')):
                    terms.append(('frame_role',deepest,marker_role or 'to','?answer'))
                    answer_role=marker_role or 'to'
                elif not answer_role and request_kind in ('object','person') and not objects:
                    terms.append(('frame_role',deepest,'item','?answer'))
                    answer_role='item'
            if answer_role:
                request=emit(tuple(terms),lesson=proposals[0].source if proposals else '')
                if request:
                    content_chain_emitted=True
                    yield request

    # Matrix predicates and their content form one re-entrant graph.  An
    # explicit embedded predicate opens one of its roles; a pro-predicate such
    # as a learned auxiliary opens the predicate realization itself.
    def controlled(index):
        return any((word.has('form:ongoing') or
                    ((word.known or word.inflected) and
                     not word.has('aux','cop','modal','interrogative','aspectual')))
                   for word in words[index+1:])

    def represented(index):
        operator=language.lemma(words[index].form)
        _attitude={'attitude','belief','report','communication','say',
                   'goal','objective','aspectual','speaker'}
        _mine=_attitude & language.lexicon.word(operator).tags
        for link in getattr(view.k,'content_links',()):
            parent=view.k._event_index.get(link.parent.removeprefix('frame:'))
            if parent and (parent.operator==operator
                           or (_mine and _attitude & language.lexicon.word(
                               parent.operator).tags)
                           or not language.lexicon.word(
                               parent.operator).tags):return True
        return False

    matrix=None if content_chain_emitted else next((i for i,word in enumerate(words)
                 if (word.has('attitude','belief','report','goal','objective') or
                     word.has('aspectual') and controlled(i))),None)
    if matrix is not None and represented(matrix):
        parent_op=language.lemma(words[matrix].form)
        _attitude={'attitude','belief','report','communication','say',
                   'goal','objective','aspectual','speaker'}
        _mine=_attitude & language.lexicon.word(parent_op).tags
        _linked={parent.operator for link in getattr(view.k,'content_links',())
                 if (parent:=view.k._event_index.get(
                     link.parent.removeprefix('frame:')))
                 and ((_mine and _attitude & language.lexicon.word(
                     parent.operator).tags)
                      or not language.lexicon.word(parent.operator).tags)}
        if len(_linked)==1:parent_op=next(iter(_linked))
        matched=next((proposal for proposal in proposals
                      if language.lemma(proposal.operator)==parent_op),None)
        row=matched or (proposals[0] if proposals else None)
        roles=dict(row.roles) if row else {}
        actor_surface=(str(roles.get('actor','')) if matched else
                       str(roles.get('speaker') or roles.get('context') or ''))
        if not actor_surface:
            aux=max((i for i,word in enumerate(words[:matrix])
                     if word.has('aux','modal','cop')),default=-1)
            actor_surface=_surface(language,words[aux+1:matrix])
        actors=parser.ids(actor_surface) if actor_surface else ()
        cop=next((i for i in range(matrix+1,len(words)) if words[i].has('cop')),None)
        embedded=next((i for i in range(matrix+1,len(words))
                       if (words[i].known or words[i].inflected) and
                       not words[i].has('aux','cop','modal','interrogative','aspectual') and
                       (words[i].has('form:ongoing','predicates','motion','travel','remain','state')
                        or language.lemma(words[i].form) in parser.operations)),None)
        if embedded is None:
            # A tagless predicate after an embedded nominal subject
            # is still the embedded operator: novel verbs carry no
            # tags, but the nominal span before them resolves in the
            # current world.  The scan stops at a copula, whose
            # complement is a predicate nominal, not a predicate.
            _stop=cop if cop is not None else len(words)
            for _i in range(matrix+1,_stop):
                _w=words[_i]
                if _w.has('aux','modal','cop','drop','comma','clause_link',
                          'conditional','neg','negative','interrogative',
                          'relative','defining','link','context_link'):
                    continue
                if _w.known or _w.inflected or _w.proper or _w.role() or _w.tags:
                    continue
                _span=[x for x in words[matrix+1:_i]
                       if not x.has('aux','modal','cop')]
                _cut=next((j for j,x in enumerate(_span) if x.role()),
                          len(_span))
                _span=_span[:_cut]
                if not _span:continue
                _surf=_surface(language,_span)
                if _surf and parser.ids(_surf):
                    embedded=_i;break
        if cop is not None and (embedded is None or cop<embedded):
            subject_surface=_surface(language,words[matrix+1:cop])
        elif embedded is not None:
            # The non-copular embedded subject is the nominal before
            # the embedded predicate, truncated at its first governing
            # marker (a from-phrase qualifies the subject, it is not
            # the subject head).
            _span=[x for x in words[matrix+1:embedded]
                   if not x.has('aux','modal','cop')]
            _cut=next((j for j,x in enumerate(_span) if x.role()),
                      len(_span))
            subject_surface=_surface(language,_span[:_cut])
        else:
            subject_surface=''
        subjects=parser.ids(subject_surface) if subject_surface else ()
        embedded_op=language.lemma(words[embedded].form) if embedded is not None else ''
        request_kind=row.requested if row else ''
        for actor in actors:
            base=(('event','?parent',parent_op),('role','?parent','actor',actor),
                  ('content','?parent','?content'),('phase','?content','?content_phase'))
            subject_terms=(('frame_role','?content','actor',subjects[0]),) if len(subjects)==1 else ()
            fixed=(*base,*subject_terms)
            # The comprehension placeholder asks which embedded activity the
            # holder represented.  Its source-owned realization is stored on
            # ContentFrameLink, while the child frame retains the lemma.
            if not embedded_op and request_kind=='location':
                relation=str(roles.get('relation','location'))
                relations=parser.ids(relation)
                request=emit((*fixed,('frame','?content','state'),
                              *((('frame_role','?content','relation',relations[0]),)
                                if len(relations)==1 else ()),
                              ('frame_role','?content','value','?answer')),
                             lesson=row.source if row else '')
                if request:yield request
                continue
            if not embedded_op and request_kind=='truth':
                relation=str(roles.get('relation',''))
                value=str(roles.get('value',''))
                relations=parser.ids(relation) if relation else ()
                values=parser.ids(value) if value else ()
                if len(relations)==len(values)==1:
                    request=emit((*fixed,('frame','?content','state'),
                                  ('frame_role','?content','relation',relations[0]),
                                  ('denotes','?content_expected',value,*values),
                                  ('frame_role','?content','value',values[0])),
                                 lesson=row.source if row else '',polar=True,
                                 select='?parent')
                    if request:yield request
                continue
            _copular_nominal=(cop is not None
                              and not any(w.has('form:ongoing')
                                          for w in words[cop+1:cop+3]))
            if not embedded_op and request_kind=='object' and _copular_nominal:
                # A copular embedded question ("what would X be?")
                # asks for the predicate nominal inside the content
                # frame, not for a child predicate name: open the
                # child item port per linked child predicate, with
                # conditional questions matching intended/hypothetical
                # realizations rather than actual occurrences.
                _conditional=any(w.has('modal','conditional')
                                 for w in words[matrix+1:])
                _child_preds=sorted({
                    child.operator
                    for link in getattr(view.k,'content_links',())
                    if (parent:=view.k._event_index.get(
                        link.parent.removeprefix('frame:')))
                    and parent.operator==parent_op
                    and (child:=view.k._event_index.get(
                        link.child.removeprefix('frame:')))})
                _copular_emitted=False
                for _pred in _child_preds:
                    request=emit((*base,('frame','?content',_pred),
                                  ('phase','?content',
                                   'intended' if _conditional
                                   else '?content_phase'),
                                  ('frame_role','?content','item','?answer')),
                                 lesson=row.source if row else '')
                    if request:
                        yield request;_copular_emitted=True
                if _copular_emitted:continue
            if not embedded_op:
                request=emit((*base,('content_predicate','?parent','?content','?answer')),
                             lesson=row.source if row else '')
                if request:yield request
                continue
            if request_kind=='truth':
                # A polar content question abstracts the complete child frame,
                # just as an object question opens one role inside that frame.
                # The phase remains a variable: wanting, beginning, believing,
                # and reporting license different native phases, and a question
                # must not re-invent one of them on the inverse path.
                controllers=(subjects[0],) if len(subjects)==1 else (actor,)
                item_surface=str(roles.get('item',''))
                items=parser.ids(item_surface) if item_surface else (None,)
                for controller in controllers:
                    for item in items:
                        terms=(*base,('frame','?content',embedded_op),
                               ('frame_role','?content','actor',controller),
                               *((('frame_role','?content','item',item),) if item else ()))
                        request=emit(terms,lesson=row.source if row else '',
                                     polar=True,select='?parent')
                        if request:yield request
                continue
            if request_kind=='object':
                request=emit((*fixed,('frame','?content',embedded_op),
                              ('frame_role','?content','item','?answer')),
                             lesson=row.source if row else '')
                if request:yield request
            elif request_kind=='person':
                marker=next((word for word in reversed(words[embedded+1:]) if word.role()),None)
                candidates=({'target':'to'}.get(marker.role(),marker.role()),'to','purpose') if marker else ('to',)
                for role in dict.fromkeys(candidates):
                    request=emit((*fixed,('frame','?content',embedded_op),
                                  ('frame_role','?content',role,'?answer')),
                                 lesson=row.source if row else '')
                    if request:yield request

    # Container quantities are histories of an inventory identity, not of the
    # grammatical actor.  Temporal clauses constrain the same history by the
    # source event's stamp.
    quantifier=next((i for i,word in enumerate(words) if word.has('quantity','quantifier')),None)
    if quantifier is not None:
        cop=next((i for i in range(quantifier+1,len(words)) if words[i].has('cop','aux')),None)
        boundary=next((i for i,word in enumerate(words)
                       if word.role() in ('before','after')),None)
        stock_predicate=next((i for i in range(quantifier+1,len(words))
            if not words[i].has('drop','interrogative') and not words[i].role() and
               (words[i].has('remain','stable','own_state') or
                language.lemma(words[i].form) in parser.operations)),None)
        if stock_predicate is not None and words[stock_predicate].has(
                'remain','stable','own_state'):
            unit_word=next((word for word in reversed(words[quantifier+1:stock_predicate])
                            if word.has('thing','food','container','noun_like')),None)
            holder_marker=next((i for i in range(stock_predicate+1,len(words))
                                if words[i].role()=='instrument'),None)
            unit=singular(language.lemma(unit_word.form)) if unit_word else ''
            holder_surface=(_surface(language,words[holder_marker+1:])
                            if holder_marker is not None else '')
            holders=parser.ids(holder_surface) if holder_surface else ()
            batches=parser.ids(unit_word.form) if unit_word else ()
            deictic=any(word.has('demonstrative','poss_ref')
                        for word in words[quantifier+1:stock_predicate])
            for holder in holders:
                for batch in (batches if deictic and batches else (None,)):
                    terms=(('inventory','?stock','?container',unit,
                            batch if batch is not None else '?batch'),
                           ('state','custody','?stock',holder),
                           ('quantity','?stock',unit,'?answer',unit))
                    request=emit(terms,aggregation=('sum','?answer'))
                    if request:yield request
        if cop is not None:
            units=language.lexicon.parts(words[quantifier+1:cop])
            unit=singular(language.lemma(units[-1].word.form)) if units else ''
            stock_end=(boundary if boundary is not None else
                       temporal_cut if temporal_order else len(words))
            marker=next((i for i in range(cop+1,stock_end)
                         if words[i].role()=='location'),None)
            # An overt event between the auxiliary and locative marker asks for
            # that occurrence's cardinal role (``How many rings did Ada put``),
            # not the current stock of the landmark container.
            event_at=next((i for i in range(cop+1,marker if marker is not None else
                                           boundary if boundary is not None else len(words))
                           if language.lemma(words[i].form) in parser.operations and
                           not words[i].has('aux','cop','modal')),None)
            if event_at is None:
                container_surface=(_surface(language,words[marker+1:stock_end])
                                   if marker is not None else '')
                containers=parser.ids(container_surface) if container_surface else ()
                for container in containers:
                    if boundary is None:
                        if temporal_order=='initial':
                            request=emit((('historical_quantity',container,unit,
                                           '?answer',unit,'?stamp'),),ordinal=0)
                        else:
                            request=emit((('quantity',container,unit,'?answer',unit),),
                                         aggregation=('sum','?answer'))
                        if request:yield request
                        continue
                    predicate=next((i for i in range(boundary+1,len(words))
                                    if (words[i].known or words[i].inflected) and
                                    not words[i].has('aux','cop','modal','interrogative') and
                                    language.lemma(words[i].form) in parser.operations),None)
                    if predicate is None:continue
                    op=language.lemma(words[predicate].form)
                    actor_surface=_surface(language,words[boundary+1:predicate])
                    actors=parser.ids(actor_surface) if actor_surface else ()
                    amount=next((language.scalar(word.form) for word in words[predicate+1:]
                                 if language.scalar(word.form) is not None),None)
                    for actor in actors or (None,):
                        event=(('event','?marker',op),
                               *((('participant','?marker','actor',actor),) if actor else ()),
                               ('stamp','?marker','?boundary'))
                        if amount is not None:
                            amount_ids=parser.ids(str(amount))
                            if amount_ids:event=(*event,('role','?marker','amount',amount_ids[0]))
                        quantity=('quantity_window',container,unit,'?answer',unit,'?start','?stop')
                        direction=words[boundary].role()
                        tests=(('compute','le' if direction=='after' else 'lower',
                                '?start','?boundary',True),
                               ('compute','greater' if direction=='after' else 'ge',
                                '?stop','?boundary',True))
                        request=emit((*event,quantity,*tests))
                        if request:yield request

    # A coordinated NP is canonicalised by member identity using the same NP
    # operation as assertion grounding.  Generic event abstraction then uses
    # the ordinary event/role graph unchanged.
    request_kind=proposals[0].requested if proposals else ''
    represented_ops={claim.op for claim in view.claims}
    predicate_candidates=[i for i,word in enumerate(words)
                          if language.lemma(word.form) in represented_ops and
                          (word.known or word.inflected) and
                          not word.has('aux','cop','modal','interrogative')]
    for predicate in predicate_candidates:
        op=language.lemma(words[predicate].form)
        aux=max((i for i in range(predicate) if words[i].has('aux','modal','cop')),
                default=-1)
        ordinal_members=coordinated_ordinal_nominals(words,aux+1,predicate)
        members=(ordinal_members or coordinated_nominals(words,aux+1,predicate))
        if not members:continue
        identities_=[]
        for label,_,_ in members:
            ids=parser.ids(label)
            if len(ids)!=1:identities_=[];break
            identities_.append(ids[0])
        if not identities_:continue
        signature=frozenset(identities_)
        groups=[group.identity for group in view.k.collections.values()
                if frozenset(x for x,_ in group.members)==signature]
        if len(groups)!=1:continue
        # An earlier path abstraction may already execute, but a coordinated
        # actor contributes additional ordinal and membership constraints.
        # Emit the richer group path as a competing reconstruction; coverage
        # will prefer it without deleting the simpler live alternative.
        has_content=any(
            (parent:=view.k._event_index.get(link.parent.removeprefix('frame:'))) and
            parent.operator==op for link in getattr(view.k,'content_links',()))
        if has_content and any(i>predicate for i in predicate_candidates):continue
        slot={'object':'item','person':'actor','location':'location',
              'time':'time','number':'amount'}.get(request_kind)
        if not slot:continue
        terms=[('event','?group_event',op),
               ('role','?group_event','actor',groups[0])]
        # Keep the descriptive route into the collection executable.  The
        # group identity alone is not enough to account for ``first and
        # third`` on the question side.
        for member in identities_:
            terms.append(('member',groups[0],member))
        if ordinal_members:
            for member,(_,_,span) in zip(identities_,ordinal_members):
                index=language.lexicon.ordinal.get(words[span[0]].form.casefold())
                if index is not None:
                    terms.append(('ordinal',member,int(index),'?group_scope','actor'))

        # Recover the overt patient after the predicate even when the shallow
        # question grammar selected that noun as its operator.  It constrains
        # both an ordinary role query and a native movement path.
        role_at=next((i for i in range(predicate+1,len(words)) if words[i].role()),None)
        object_end=role_at if role_at is not None else len(words)
        patient_surface=_surface(language,tuple(
            word for word in words[predicate+1:object_end]
            if not word.has('drop','interrogative','aux','modal','comma','clause_link')))
        patients=parser.ids(patient_surface) if patient_surface else ()
        if len(patients)==1:
            terms.append(('role','?group_event','item',patients[0]))

        # An unmarked ``where`` over a represented motion event asks for its
        # attained endpoint.  Use the native ordered path when available;
        # otherwise retain the ordinary occurrence role abstraction.
        if request_kind=='location':
            eligible=[]
            for event in view.k.events:
                if event.operator!=op or event.roles.get('actor')!=groups[0]:continue
                if len(patients)==1 and event.roles.get('item')!=patients[0]:continue
                eligible.append(event)
            destination={row.mover for row in view.k.paths
                         if row.stage=='destination' and
                         any(row.event.removeprefix('frame:')==event.identity
                             for event in eligible)}
            if len(destination)==1:
                mover=next(iter(destination))
                terms.append(('path','?group_event',mover,'?answer',
                              'destination','?group_path_index'))
            else:
                ports={role for event in eligible for role in ('to','location')
                       if event.roles.get(role)}
                spatial=next(iter(ports)) if len(ports)==1 else slot
                terms.append(('role','?group_event',spatial,'?answer'))
        else:
            terms.append(('role','?group_event',slot,'?answer'))
        request=emit(tuple(terms),lesson=proposals[0].source if proposals else '')
        if request:yield request
