"""Projection repair. Only source contributions survive a withdrawal and replay."""
from dataclasses import asdict, replace
from collections import defaultdict
from .nucleus import (TransitionSchema, RelationSchema, Evidence, _related_source,
                      _immutable, _FACTUAL)


def export_revisions(k):
    return dict(
        feedback=k._grammar_feedbacks, goal_changes=k._goal_revisions,
        worlds=list(k._world_groups.items()), external=list(k._external.items()),
        local=list(k._episode_external.items()), predicates=k.predicate_aliases,
        seen=sorted(k._seen,key=repr), derived_goals=list(k._derived_goals.items()),
        start=k._episode_start,
        lessons=[(kind,source,asdict(row) if kind in ('schema','relation') else row)
                 for kind,source,row in k._lessons],
        aliases=[(i,name,weight,[asdict(e) for e in proof]) for i,name,weight,proof in k._aliases],
        types=[(i,name,weight,[asdict(e) for e in proof]) for i,name,weight,proof in k._types_log],
        priors=[(m,items,[asdict(e) for e in ev]) for m,(items,ev) in k._binding_base.items()],
        factors=k._binding_factors)


def restore_revisions(k,data):
    k._goal_revisions=list(_immutable(data.get('goal_changes',())))
    k._grammar_feedbacks=list(_immutable(data.get('feedback',())))
    for event in k.events:
        k._event_index[event.identity]=event
        k._group_index[event.operator].append(event)
    for row in k.states:
        if row.polarity<0:k._negative_index[row.key].append(row)
    k._world_groups={x:_immutable(v) for x,v in data.get('worlds',())}
    k._external=dict(data.get('external',()))
    k._episode_external={tuple(x):v for x,v in data.get('local',())}
    k.predicate_aliases=dict(data.get('predicates',{}))
    k._seen=set(_immutable(data.get('seen',())))
    k._episode_start=tuple(data.get('start',k._episode_start))
    k._derived_goals=dict(data.get('derived_goals',()))
    k._lessons=[]
    for kind,source,raw in data.get('lessons',()):
        if kind in ('schema','relation'):
            cls=TransitionSchema if kind=='schema' else RelationSchema
            row=cls(**{key:_immutable(value) for key,value in raw.items()})
        else:row=_immutable(raw)
        k._lessons.append((kind,source,row))
    k._aliases=[(i,name,weight,tuple(Evidence(**e) for e in proof))
                for i,name,weight,proof in data.get('aliases',())]
    k._types_log=[(i,name,w,tuple(Evidence(**e) for e in proof))
                  for i,name,w,proof in data.get('types',())]
    k._binding_base={m:(_immutable(items),tuple(Evidence(**e) for e in ev))
                     for m,items,ev in data.get('priors',())}
    k._binding_factors={m:{source:_immutable(values) for source,values in updates.items()}
                        for m,updates in data.get('factors',{}).items()}
    if not data:
        # Older snapshots have no per-teacher histories. Preserve each effective
        # schema as one legacy contribution rather than inventing older weights.
        for kind,table in (('schema',k.schemas),('relation',k.relation_schemas)):
            for row in table.values():
                if row.sources:k._lessons.append((kind,row.sources[-1],row))
        for i,delta in enumerate(k.numeric_transitions):
            if i<len(k.quantities):
                q=k.quantities[i]
                k.numeric_transitions[i]=replace(delta,qid=q.identity,exact=q.exact,spread=q.upper-q.value)


def _lessons(k,related):
    # Relations and schemas are versioned replacements. Roles are per-example
    # contributions, so teacher removal recomputes both weights and counts.
    old=k._lessons
    if not any(related(src) for _,src,_ in old):return
    k._lessons=[]
    for kind,_,row in old:
        if kind=='schema':k.schemas.pop(row.name,None)
        elif kind=='relation':k.relation_schemas.pop(row.relation,None)
        elif kind=='role':k.role_constraints.pop(tuple(row[:2]),None)
        elif kind=='lexeme':k.lexicon.pop(row[0],None)
    for kind,source,row in old:
        if related(source):continue
        if kind in ('relation','schema'):
            key=row.relation if kind=='relation' else row.name
            table=k.relation_schemas if kind=='relation' else k.schemas
            prior=table.get(key)
            sources=tuple(dict.fromkeys((*(prior.sources if prior else ()),source)))
            table[key]=replace(row,sources=sources)
            k._lessons.append((kind,source,row))
        elif kind=='role':
            predicate,role,types,direction,success=row
            k.teach_role(predicate,role,types,direction=direction,source=source,success=success)
        elif kind=='lexeme':
            form,weights,observation=row
            k.learn_lexeme(form,weights,source=source,observation=observation)


def _bindings(k,related):
    for mid,(prior,ev) in tuple(k._binding_base.items()):
        if any(related(e.source) for e in ev):
            k._binding_base.pop(mid,None); k._binding_factors.pop(mid,None)
            k.bindings.pop(mid,None);k.mentions.pop(mid,None);k.alternatives.pop(mid,None)
            continue
        updates=k._binding_factors.get(mid,{})
        for src in tuple(updates):
            if related(src):del updates[src]
        k._refresh_binding(mid)
    for mid,m in tuple(k.mentions.items()):
        if any(related(e.source) for e in m.evidence):
            del k.mentions[mid];k.bindings.pop(mid,None);k.alternatives.pop(mid,None)
    for entity,name,_,_ in k._aliases:
        k.entities[entity].aliases.pop(name,None)
    k._aliases=[x for x in k._aliases if not any(related(e.source) for e in x[3])]
    for entity,name,value,_ in k._aliases:
        aliases=k.entities[entity].aliases
        aliases[name]=max(value,aliases.get(name,0.))
    for entity,kind,_,_ in k._types_log:
        k.entities[entity].types.pop(kind,None)
    k._types_log=[x for x in k._types_log if not any(related(e.source) for e in x[3])]
    for entity,kind,value,_ in k._types_log:
        types=k.entities[entity].types
        types[kind]=max(value,types.get(kind,0.))
    for entity in k.entities.values():
        entity.evidence[:]=[e for e in entity.evidence if not related(e.source)]
    k._episode_external={key:value for key,value in k._episode_external.items()
                         if value in k.mentions or value in k.entities}


def _reproject(k):
    k._quantities_from_deltas()
    k._state_index=defaultdict(list)
    k._negative_index=defaultdict(list)
    for row in k.states:
        k._state_index[row.key].append(row)
        if row.polarity<0:k._negative_index[row.key].append(row)
    k._event_index={event.identity:event for event in k.events}
    k._group_index=defaultdict(list)
    for event in k.events:k._group_index[event.operator].append(event)
    for rows in k._state_index.values():k._intervals(rows)
    episode=k._episode
    try:
        for event in sorted(k.events,key=lambda x:(x.episode,x.start)):
            frame=k.frames.get('frame:'+event.identity)
            if (event.epistemic in _FACTUAL and frame and frame.polarity>0 and
                frame.modality in _FACTUAL and frame.phase in ('completed','actual','result')):
                k._episode=event.episode
                k._apply_schemas(event)
    finally:
        k._episode=episode
    k.states.sort(key=lambda x:x.episode)
    for entity in k.entities.values():entity.properties.clear()
    for row in k.states:
        if (row.subject in k.entities and row.value in k.entities and row.epistemic in _FACTUAL
                and row.polarity>0
                and not row.dependencies):
            k.entities[row.subject].properties.setdefault(row.relation,{})[row.value]=row.confidence
    def ranges(records,episode):
        start=sum(r.episode<episode for r in records)
        return (start,start+sum(r.episode==episode for r in records))
    k._episode_start=(ranges(k.states,episode)[0],ranges(k.events,episode)[0])
    k.episodes=[replace(e,state_range=ranges(k.states,e.identity),
                        event_range=ranges(k.events,e.identity)) for e in k.episodes]


def withdraw(k,source):
    def related(x):return _related_source(x,source)
    def alive(row):return not any(related(e.source) for e in row.evidence)
    retired=set(k.mentions)
    _bindings(k,related)
    retired-=set(k.mentions)
    k.states=[r for r in k.states if not r.derived_from and alive(r)
              and r.value not in retired and r.subject not in retired]
    k.events=[r for r in k.events if alive(r) and not retired.intersection(r.roles.values())]
    k.frames={key:r for key,r in k.frames.items() if alive(r)
              and not retired.intersection(dict(r.roles).values())}
    k.interpretations={key:r for key,r in k.interpretations.items() if alive(r)}
    k._world_groups={key:g for key,g in k._world_groups.items() if key in k.interpretations}
    # Undo every status change first so withdrawing an intermediate change
    # cannot revive it through a later update's stale prior.
    for identity,src,before,after in reversed(k._goal_revisions):
        if identity in k.goals:
            g=k.goals[identity]
            k.goals[identity]=replace(g,status=before,evidence=g.evidence[:-1])
    updates=k._goal_revisions
    k._goal_revisions=[]
    for identity,src,before,after in updates:
        if not related(src) and identity in k.goals:k.goal_status(identity,after,src)
    k.goals={key:r for key,r in k.goals.items() if key not in k._derived_goals and alive(r)}
    k._derived_goals={}
    k.numeric_transitions=[x for x in k.numeric_transitions if alive(x)]
    live=set(k.frames)|set(k.goals)|{x.identity for x in k.events+k.numeric_transitions}
    k.causes={key:r for key,r in k.causes.items() if alive(r) and r.cause in live and r.effect in live}
    k.conditionals={key:r for key,r in k.conditionals.items() if alive(r)
                    and all(x in live for x in r.antecedents+r.consequents)}
    k.collections={key:r for key,r in k.collections.items() if alive(r)}
    k.perspectives=[r for r in getattr(k,'perspectives',()) if alive(r)
                    and r.group in k.collections]
    live_events=set(k.frames)|{x.identity for x in k.events}
    k.paths=[r for r in getattr(k,'paths',()) if alive(r) and r.event in live_events]
    k.ordinals=[r for r in getattr(k,'ordinals',()) if alive(r)]
    k.schema_projections=[r for r in getattr(k,'schema_projections',())
                          if not any(related(x) for x in r.sources)]
    k.boundaries=[r for r in k.boundaries if alive(r)]
    k.partials={i:r for i,r in k.partials.items() if not related(r.source)}
    k.temporal=[r for r in k.temporal if alive(r)]
    for src,name,hit in k._grammar_feedbacks:
        if related(src) and name in k.grammar.constructions:
            g=k.grammar.constructions[name]
            k.grammar.constructions[name]=replace(g,successes=g.successes-float(hit),
                                                  failures=g.failures-float(not hit))
    k._grammar_feedbacks=[row for row in k._grammar_feedbacks if not related(row[0])]
    k._seen={sig for sig in k._seen if not any(related(v) for v in sig[-1])}
    for key in set(k.learning.events)|set(k.learning.transactions)|set(k.ranker.events)|{source}:
        if related(key):
            k.ranker.retract(key);k.learning.retract(key)
    for key in {s for g in k.grammar.constructions.values() for s in g.sources}:
        if related(key):k.grammar.retract(key)
    for form,row in tuple(k.operator_alternatives.items()):
        updates=tuple(x for x in row.updates if not related(x[0]))
        evidence=tuple(e for e in row.evidence if not related(e.source))
        if not updates:
            del k.operator_alternatives[form]
            k.lexicon.pop(form,None)
        elif updates!=row.updates or evidence!=row.evidence:
            candidates=k._operator_posterior(form,updates)
            k.operator_alternatives[form]=replace(row,candidates=candidates,observations=len(updates),
                                                   evidence=evidence,updates=updates)
            k.lexicon[form]=candidates
    _lessons(k,related)
    _reproject(k)
