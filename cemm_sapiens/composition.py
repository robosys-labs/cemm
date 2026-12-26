"""Compile questions into bounded shared-variable graph plans.

This layer does not search passage text.  It joins event roles and fluent rows
already represented in the World.  Unlike the former fallback rankers, every
answer is produced by one connected explanation containing the requested
predicate, its explicit anchors, and any embedded predicate.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import product


@dataclass(frozen=True, slots=True)
class QueryPlan:
    answer: str
    patterns: tuple
    events: tuple
    score: float
    proof: tuple
    role: str
    kind: str


def _unique(values):
    return tuple(dict.fromkeys(values))


def _event_parts(edges):
    return {x for role,values in edges.items()
            if role not in ('op','cause','precedes') for x,_ in values}


def _predicate_tokens(q):
    out=[]
    for i,w in enumerate(q.row):
        if w.has('aux','interrogative','drop','relative','defining','time_hint'):
            continue
        previous=q.row[i-1] if i else None
        if previous and previous.role() and (q.l.noun(w) or w.form in q.w.names):
            continue
        if (i>=2 and previous and previous.has('drop','definite','indefinite') and
                q.row[i-2].role() and (q.l.noun(w) or w.form in q.w.names)):
            continue
        if previous and previous.has('drop','definite','indefinite','possessive') and q.l.noun(w):
            continue
        action=w.known or (w.inflected and not q.l.noun(w))
        if w.has('attribute') and w.inflected:
            action=True
        if action and not w.has('cop'):
            out.append((i,w))
    return out


def _similarity(q,word,op):
    direct=q.l.similarity(word.form,op)
    a=word.tags
    b=q.l.word(op).tags
    semantic={'pass','give','locate','take','receive','own_state','motion',
              'stable','goal','travel','say','contain','transfer','acquire'}
    shared=len((a&b)&semantic)
    # Directional equivalence applies to receipt/acquisition, not every verb
    # carrying the broad ``take`` feature (pick is not give).
    receive_a=a&{'receive','acquire'} and not a&{'locate','move_item'}
    receive_b=b&{'receive','acquire'} and not b&{'locate','move_item'}
    reciprocal=bool((receive_a and b&{'give','pass','transfer'}) or
                    (receive_b and a&{'give','pass','transfer'}))
    return max(direct,1. if reciprocal else 0.,min(.92,.55+.12*shared) if shared else 0.)


def _main_predicate(q,predicates):
    if not predicates:
        return None
    relative=next((i for i,t in enumerate(q.row) if t.has('relative','defining')),None)
    if relative is not None:
        left=[x for x in predicates if x[0]<relative]
        if left:
            return left[0]
    aux=next((i for i,t in enumerate(q.row) if t.has('aux','cop','modal')),None)
    if aux is not None and len(predicates)>1:
        first=predicates[0][0]
        determiners=sum(t.has('drop','definite','indefinite') for t in q.row[aux+1:first])
        # A doubled nominal prefix is a zero relative inside the subject:
        # "the train the painter chose left".
        nominal_head=first and q.row[first-1].has('drop','definite','indefinite')
        return predicates[-1] if determiners>=2 or nominal_head else predicates[0]
    return predicates[0]


def _anchor_words(q,predicates):
    operations={w.form for _,w in predicates}
    ignored={'what','which','who','whom','where','when','why','how','did','does',
             'do','is','was','were','are','be','been','being','that','the','a','an'}
    anchors=[]
    qualifiers={f.qualifier for f in q.frames if f.qualifier}
    for w in q.row:
        if w.form in ignored or w.form in operations or w.form in qualifiers or w.has(
                'interrogative','aux','cop','drop','relative','defining',
                'first','last','verb_particle') or w.role():
            continue
        # Collective/class words can be represented only in the world's name
        # index (for example ``group``).  They are still concrete anchors;
        # limiting anchors to lexical noun tags silently drops the constraint.
        if q.l.noun(w) or w.proper or w.form in q.w.names:
            anchors.append(w.form)
        elif w.has('time_hint') and w.form in q.w.names:
            anchors.append(w.form)
    return tuple(dict.fromkeys(anchors))


def _matches_anchor(q,word,entity):
    if entity in q.w.references:
        return False
    label=q.w.labels.get(entity,entity)
    return entity in q.w.names.get(word,()) or q.l.matches(word,label)>0


def _matches_main_reference(q,word,entity,main_parts):
    if _matches_anchor(q,word,entity):
        return True
    return entity in main_parts and entity in q.w.references and any(
        _matches_anchor(q,word,x) for x,_ in q.w.references[entity].options)


def _event_similarity(q,word,event):
    edges=q.graph[event]
    return max((_similarity(q,word,op) for op,_ in edges.get('op',())),default=0.)


def _paths(q,start,depth=3):
    parts={e:_event_parts(edges) for e,edges in q.graph.items()}
    agenda=[(start,)]
    yielded=set()
    while agenda:
        path=agenda.pop(0)
        key=frozenset(path)
        if key in yielded:
            continue
        yielded.add(key)
        yield path
        if len(path)>=depth:
            continue
        connected=set().union(*(parts[e] for e in path))
        for other in q.graph:
            causal=any(any(x==other for x,_ in q.graph[e].get('cause',())) or
                       any(x==e for x,_ in q.graph[other].get('cause',()))
                       for e in path)
            if other not in path and (connected & parts[other] or causal):
                agenda.append((*path,other))


def _path_proof(q,path):
    return _unique(s for event in path for values in q.graph[event].values()
                   for _,row in values for s in row.support)


def _answer_label(q,value,label,qualifier):
    """Realize the smallest stored descriptor that distinguishes an answer."""
    if not qualifier or not q.l.matches(qualifier,label):
        return label
    if len(label.split())>1 and label.split()[-1:]==[qualifier]:
        return label
    peers=q.w.names.get(qualifier,())
    if len(peers)<2:
        return label
    for relation in (q.r['color'],q.r['attribute']):
        values=[a[2] for a in q.rows if len(a)==3 and a[:2]==(relation,value)]
        if len(values)!=1:
            continue
        prop=values[0]
        if any((relation,other,prop) in q.rows for other in peers if other!=value):
            continue
        return f'{prop} {label}'
    return label


def _event_plans(q):
    predicates=_predicate_tokens(q)
    main=_main_predicate(q,predicates)
    if main is None:
        return
    _,main_word=main
    secondary=[w for item,w in predicates if item!=main[0]]
    anchors=_anchor_words(q,predicates)
    request=q.frames[0].request if q.frames else q.l.request(q.row)[0]
    allowed={
        'person':('subject','target','origin','agent','speaker','owner'),
        'object':('object','target','instrument','purpose','possessor','subject'),
        'location':('location','target'),
        'time':('time','before','after','location'),
        'owner':('owner','subject','target'),
        'color':('color',),'number':('number',),'attribute':('attribute',)
    }.get(request,())
    if not allowed:
        return
    candidates=[]
    for event in q.graph:
        main_sim=_event_similarity(q,main_word,event)
        if main_sim<.8:
            continue
        edges=q.graph[event]
        subject_bridges=[]
        conflict=False
        if len(predicates)==1 and q.frames:
            for role,part in q.frames[0].roles:
                if role not in ('subject','object','target','location') or part.name not in q.w.names:
                    continue
                actual=q.argument_role(q.frames[0],role,part,edges)
                aliases={actual}
                if actual in ('target','location') and not q.frames[0].head.has('give','pass','receive'):
                    aliases.update(('target','location'))
                if any((q.match(part,x)>0 or (not part.mods and
                        _matches_main_reference(q,part.name,x,_event_parts(edges))))
                       for alias in aliases for x,_ in edges.get(alias,())):
                    continue
                if role in ('subject','location'):
                    subject_bridges.append(part.name)
                else:
                    conflict=True
                    break
        if conflict:
            continue
        for path in _paths(q,event):
            # Direct one-event questions already have an exact executor.  The
            # planner is for explanations that genuinely compose predicates or
            # bridge an explicit constraint through another event.
            discriminating=bool(q.frames and q.frames[0].qualifier and
                                len(q.w.names.get(q.frames[0].qualifier,()))>1)
            unresolved=any(x in q.w.references for x in _event_parts(edges))
            if len(path)==1 and len(predicates)==1 and not (discriminating or unresolved):
                continue
            entities=set().union(*(_event_parts(q.graph[e]) for e in path))
            main_parts=_event_parts(q.graph[event])
            if any(not any(e!=event and (_event_parts(q.graph[e])&main_parts) and
                           any(_matches_anchor(q,anchor,x) for x in _event_parts(q.graph[e]))
                           for e in path) for anchor in subject_bridges):
                causal_bridge=lambda e: (any(x==e for x,_ in edges.get('cause',())) or
                                         any(x==event for x,_ in q.graph[e].get('cause',())))
                if any(not any(e!=event and causal_bridge(e) and
                               any(_matches_anchor(q,anchor,x) for x in _event_parts(q.graph[e]))
                               for e in path) for anchor in subject_bridges):
                    continue
            anchor_hits=sum(any(_matches_anchor(q,a,x) for x in entities) for a in anchors)
            secondary_hits=[]
            for word in secondary:
                secondary_hits.append(max((_event_similarity(q,word,e) for e in path
                                           if _event_parts(q.graph[e])&main_parts),default=0.))
            if secondary and any(x<.55 for x in secondary_hits):
                continue
            # Generic heads such as meal/food/plant may match the bridged
            # entity by category; concrete anchors must all be represented.
            later=[i for i,_ in predicates if i>main[0]]
            next_pred=min(later,default=len(q.row))
            bridge=({t.form for t in q.row[main[0]+1:next_pred]
                     if q.l.noun(t) and not t.proper} if later else set())
            graph_labels={q.w.labels.get(x,x) for e in q.graph.values()
                          for x in _event_parts(e)}
            concrete=[a for a in anchors if (a in q.w.names or a in graph_labels)
                      and a not in bridge]
            if any(not any(_matches_main_reference(q,a,x,main_parts) for x in entities)
                   for a in concrete):
                continue
            # A modifier constrains the participant of the main event.  It is
            # not enough for the anchor to occur elsewhere in a chain joined
            # through the actor or discourse topic.
            detached=False
            for anchor in concrete:
                if any(_matches_main_reference(q,anchor,x,main_parts) for x in main_parts):
                    continue
                if not any((_event_parts(q.graph[e])&main_parts) and
                           any(_matches_anchor(q,anchor,x) for x in _event_parts(q.graph[e]))
                           for e in path if e!=event):
                    detached=True
                    break
            if detached:
                continue
            shared=sum(bool(_event_parts(q.graph[a])&_event_parts(q.graph[b]))
                       for a,b in zip(path,path[1:]))
            hypothetical=sum(q.l.word(op).has('goal','belief','irrealis')
                             for e in path if e!=event for op,_ in q.graph[e].get('op',()))
            score=8+4*main_sim+2.5*sum(secondary_hits)+1.5*anchor_hits+shared-3*hypothetical
            bound_in_question={x for a in anchors for x in entities
                               if _matches_main_reference(q,a,x,main_parts)}
            roles=allowed
            if request=='person' and edges.get('subject'):
                roles=('subject','target','agent','speaker')
            if request=='person' and any(x in bound_in_question for x,_ in edges.get('subject',())):
                roles=('target','origin','agent','owner','object')
            for role in roles:
                for value,row in edges.get(role,()):
                    if value in bound_in_question:
                        continue
                    alternatives=q.w.references[value].options if value in q.w.references else ((value,1.),)
                    for resolved,probability in alternatives:
                        if resolved in bound_in_question:
                            continue
                        qualifier=q.frames[0].qualifier if q.frames else ''
                        if qualifier and request in ('object','kind'):
                            label=q.w.labels.get(resolved,resolved)
                            if label==qualifier and any(
                                    other!=resolved and q.l.matches(qualifier,q.w.labels.get(other,other))
                                    for other in q.w.labels):
                                continue
                            fits=q.l.matches(qualifier,label)>0
                            if qualifier=='animal':
                                fits|=bool(q.w.traits.get(resolved,frozenset()) & {'animate'})
                            if qualifier=='group':
                                fits|='collective' in q.w.traits.get(resolved,frozenset())
                            if not fits:
                                continue
                        temporal=[(r,x) for r in ('before','after')
                                  for x,_ in edges.get(r,())]
                        if value in q.w.references and temporal:
                            if not any(resolved in _event_parts(other) and
                                       any(any(y==x for y,_ in other.get(r,())) for r,x in temporal)
                                       for other in q.graph.values()):
                                continue
                        if request=='person' and 'person' not in q.w.traits.get(resolved,()) and role not in (
                                'subject','agent','speaker'):
                            continue
                        label=q.w.labels.get(resolved,resolved)
                        if request=='time' and role in ('before','after'):
                            label=f'{role} {label}'
                        if request=='object' and role=='object':
                            contents=[a[1] for a in q.rows
                                      if len(a)==3 and (a[0],a[2])==(
                                          q.r['container'],resolved)]
                            if len(contents)==1:
                                content=q.w.labels.get(contents[0],contents[0])
                                label=f'{label} of {content}'
                        label=_answer_label(q,resolved,label,q.frames[0].qualifier if q.frames else '')
                        patterns=[]
                        for e in path:
                            op=q.graph[e].get('op',())
                            if op:
                                patterns.append(('ι',e,'op',op[0][0]))
                        patterns.append(('ι',event,role,'?v'))
                        proof=_unique((*_path_proof(q,path),*row.support))
                        explicit_role=next((t.role() for t in reversed(q.row) if t.role()),'')
                        preferred=explicit_role if explicit_role in allowed else allowed[0]
                        role_score=3. if role==preferred else 0.
                        candidates.append(QueryPlan(label,tuple(patterns),tuple(path),
                                                    score+role_score+probability,proof,role,request))
            # In a relational question the requested value can be the far
            # endpoint of the explanation rather than a role on the main
            # event: picked(book) -> had(book, cover) -> on(book, fox).
            qualifier=q.frames[0].qualifier if q.frames else ''
            direct_fit=any(
                q.l.matches(qualifier,q.w.labels.get(x,x)) or
                qualifier=='animal' and bool(q.w.traits.get(x,frozenset()) & {'animate'}) or
                qualifier=='group' and 'collective' in q.w.traits.get(x,frozenset())
                for role in allowed for x,_ in edges.get(role,())) if qualifier else False
            if qualifier and len(path)>1 and not direct_fit:
                for e in path:
                    if e!=event and not (_event_parts(q.graph[e])&main_parts):
                        continue
                    for role,values in q.graph[e].items():
                        if role in ('op','cause','precedes'):
                            continue
                        for value,row in values:
                            if value in q.w.references or value in bound_in_question:
                                continue
                            label=q.w.labels.get(value,value)
                            if label==qualifier and any(
                                    other!=value and q.l.matches(qualifier,q.w.labels.get(other,other))
                                    for other in q.w.labels):
                                continue
                            fit=q.l.matches(qualifier,label)
                            if not fit and qualifier=='animal':
                                fit=float(bool(q.w.traits.get(value,frozenset()) & {'animate'}))
                            if not fit and qualifier=='group':
                                fit=float('collective' in q.w.traits.get(value,frozenset()))
                            if not fit:
                                continue
                            temporal=[(r,x) for r in ('before','after')
                                      for x,_ in edges.get(r,())]
                            if temporal and e!=event and not all(
                                    any(y==x for y,_ in q.graph[e].get(r,())) for r,x in temporal):
                                continue
                            label=_answer_label(q,value,label,qualifier)
                            patterns=(('ι',event,'op',main_word.form),('ι',e,role,'?v'))
                            proof=_unique((*_path_proof(q,path),*row.support))
                            candidates.append(QueryPlan(label,patterns,tuple(path),score+3*fit,
                                                        proof,role,request))
    # A connected explanation with more constraints wins, but equal complete
    # explanations remain alternatives rather than being discarded by order.
    best={}
    for p in candidates:
        if p.answer not in best or p.score>best[p.answer].score:
            best[p.answer]=p
    yield from best.values()


def _state_plans(q):
    if not q.frames:
        return
    frame=q.frames[0]
    if frame.request not in ('object','person','kind') or not any(
            t.has('cop') for t in q.row) or not any(t.role()=='location' for t in q.row):
        return
    predicates=_predicate_tokens(q)
    anchors=_anchor_words(q,predicates)
    locations=set()
    proof_by_location={}
    if predicates:
        word=predicates[-1][1]
        loc_index=next((i for i,t in enumerate(q.row) if t.role()=='location'),None)
        loc_words=[]
        if loc_index is not None:
            for t in q.row[loc_index+1:]:
                if t.known or t.inflected:
                    break
                if q.l.noun(t) or t.form in q.w.names:
                    loc_words.append(t.form)
        for event,edges in q.graph.items():
            if _event_similarity(q,word,event)<.55:
                continue
            entities=_event_parts(edges)
            concrete=[a for a in anchors if a in q.w.names]
            if any(not any(_matches_anchor(q,a,x) for x in entities) for a in concrete):
                continue
            selected={x for x in entities
                      if any(_matches_anchor(q,a,x) for a in loc_words)}
            for role in ('object','subject','location','target'):
                for x,row in edges.get(role,()):
                    if x in selected or not loc_words and not any(
                            _matches_anchor(q,a,x) for a in anchors):
                        locations.add(x)
                        proof_by_location[x]=_unique((*row.support,*_path_proof(q,(event,))))
    if not locations:
        loc_index=next((i for i,t in enumerate(q.row) if t.role()=='location'),None)
        if loc_index is not None:
            for t in q.row[loc_index+1:]:
                locations.update(q.w.names.get(t.form,()))
    relation=q.r['location']
    qualifier=frame.qualifier or next((p.name for r,p in frame.roles if r=='subject'),'')
    for atom,row in q.rows.items():
        if len(atom)!=3 or atom[0]!=relation or atom[2] not in locations:
            continue
        value=atom[1]
        if value in q.w.references:
            continue
        label=q.w.labels.get(value,value)
        if qualifier and not q.l.matches(qualifier,label):
            continue
        proof=_unique((*proof_by_location.get(atom[2],()),*row.support))
        yield QueryPlan(label,((relation,'?v',atom[2]),),(),12.,proof,
                        'subject',frame.request)
    # Containment is transitive for location projection, while provenance
    # retains both asserted edges.  This covers an item in a trunk that is in
    # the hall without rewriting either fact into a new assertion.
    container=q.r['container']
    for outer,outer_row in q.rows.items():
        if len(outer)!=3 or outer[0]!=relation or outer[2] not in locations:
            continue
        for inner,inner_row in q.rows.items():
            if len(inner)!=3 or inner[0] not in (relation,container) or inner[2]!=outer[1]:
                continue
            value=inner[1]
            if value in q.w.references:
                continue
            label=q.w.labels.get(value,value)
            if qualifier and not q.l.matches(qualifier,label):
                continue
            label=_answer_label(q,value,label,qualifier)
            proof=_unique((*outer_row.support,*inner_row.support))
            yield QueryPlan(label,((inner[0],'?v',outer[1]),
                                   (relation,outer[1],outer[2])),(),14.,proof,
                            'subject',frame.request)


def compile_plans(q):
    """Yield executable connected plans; never mutate the episode."""
    if not hasattr(q,'graph') or q.scope or q.boundary is not None:
        return
    yielded=set()
    for plan in (*tuple(_state_plans(q) or ()),*tuple(_event_plans(q) or ())):
        key=(plan.answer,plan.patterns)
        if key not in yielded:
            yielded.add(key)
            yield plan
