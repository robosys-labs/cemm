"""Induce preferences over incomplete graph joins using question feedback.

A candidate is an actual event argument, or a property attached to one.
An incomplete match is exposed as a hypothesis and never written to history.
No answer choices or raw passage positions enter this interface.
"""
from collections import defaultdict,Counter
from dataclasses import dataclass
from math import exp,log1p,sqrt
from random import Random


@dataclass(frozen=True)
class Link:
    value:str
    expr:tuple
    proof:tuple
    features:dict
    role:str
    event:str
    kind:str


def paths(q):
    if not q.frames or q.scope or q.boundary is not None:
        return
    frame=q.frames[0]
    kind=frame.request
    if kind not in q.l.data['eligibility'] or 'neg' in frame.flags:
        return
    words={w.form for w in q.row}
    anchors={p.name for k,p in frame.roles if k not in ('time','number') and not
             p.word.has('person_ref','object_ref','plural_ref','unknown_person','unknown_object')}
    if frame.qualifier:
        anchors.add(frame.qualifier)
    if kind=='name' or any(t.has('naming') and t.form!=frame.head.form for t in q.row):
        return
    anchors.update(t.form for t in q.row if t.genitive)
    words.update(anchors)
    mentions={x for x,label in q.w.labels.items() if label in words}
    known={n for n in anchors if n in q.w.names}
    if any(t.proper and t.form not in q.w.names and not t.has('time','attribute','color')
           for t in q.row[1:] if t.form in anchors):
        return
    # Distinguish a request for the state of a mentioned referent from a
    # request for an occurrence. A missing property cannot be fabricated
    # using an unrelated event participant.
    state=frame.head.has('cop','own_state') or not frame.head.form
    limited={'number','color','time','age','reason','owner','attribute','manner','kind'}
    allow=q.l.data['eligibility'][kind]
    if state and anchors-known and not any(q.l.classes(n) for n in anchors-known):
        return
    counts=Counter(x for e in q.graph.values() for slots in e.values() for x,_ in slots)
    op_context=[w.form for w in q.row if w.known and not w.has('aux','cop','drop')]
    operations={t.form for t in q.row if t.form in op_context}
    actions={}
    for e,edges in q.graph.items():
        if not edges.get('op'):
            continue
        op,row=edges['op'][0]
        participants={v for k,values in edges.items() if k not in ('op','cause','precedes')
                      for v,_ in values}
        actions[e]=op,row,participants
    for e,(op,row,participants) in actions.items():
        labels={q.w.labels.get(x,x) for x in participants}
        edges=q.graph[e]
        shared=mentions & participants
        sim=q.l.similarity(frame.head.form,op)
        auxsim=max([0.]+[q.l.similarity(t,op) for t in operations])
        if not shared and max(sim,auxsim)<.68:
            continue
        if (not shared and (state or anchors or kind in limited)) or (state and not shared):
            continue
        if sim<.65 and auxsim<.65 and not state and not (len(shared)>=2 or
                   (shared and any(t.has('motion','travel','move_item') for t in [frame.head])
                    and q.l.word(op).has('motion','travel','move_item'))):
            continue
        if anchors-known and not shared and kind not in ('person','time'):
            continue
        # Missing named participants must never authorize swapping roles.
        wrong=False
        same=0
        for role,p in frame.roles:
            if p.name not in labels:
                continue
            if any(x in q.w.names.get(p.name,()) for x,_ in edges.get(role,())):
                same+=1
            elif not state and role=='subject' and edges.get('subject'):
                wrong=True
        if wrong:
            continue
        if known-labels and kind in ('person','object','location') and (sim<.95 or len(shared)<1):
            continue
        if not q.permits_path(frame,edges):
            continue
        matching=tuple(('ι',e,k,x) for k,values in edges.items() for x,_ in values if x in shared)
        proof=tuple(s for a in matching for s in q.rows[a].support)
        before,after=0,0
        for other,(verb,stamp,part) in actions.items():
            if other==e or not part & participants or not part & mentions:
                continue
            before+=stamp.time<row.time
            after+=stamp.time>row.time
        positions=[v for v in edges if v in ('object','subject','target','location')]
        for role,values in edges.items():
            if role not in allow or role in ('cause','precedes'):
                continue
            if not q.permits_output(frame,op,role):
                continue
            if kind=='location' and role=='target' and q.l.word(op).has('pass','give'):
                continue
            if kind=='person' and role=='object' and not state and 'subject' not in [k for k,_ in frame.roles]:
                continue
            if kind=='object' and role=='subject' and frame.values('subject') and not state:
                continue
            for x,trace in values:
                if x in q.w.references or x in mentions or x in words:
                    continue
                val=q.w.labels.get(x,x)
                if val in words:
                    continue
                traits=q.w.traits.get(x,set())
                if kind=='person' and role not in ('subject','agent') and 'person' not in traits:
                    continue
                if q.l.word(val).has('object_ref','person_ref','plural_ref','indefinite'):
                    continue
                if frame.qualifier and kind in ('person','object') and not q.l.matches(frame.qualifier,val):
                    continue
                # Retain the question-specific semantic role contrast, but
                # learn all feature reliabilities from training outcomes.
                features={'on':1.,'matching':len(shared),'predicate':sim,'nested':auxsim,
                    'compatibility':same,'actor':float('person' in traits),
                    'recurrent':log1p(counts[x]),'seen':len(known & labels)/max(1,len(anchors)),
                    'unseen':len(anchors-known),'slots':len(positions)/4,'age':row.time/max(q.w.now,1),
                    'start':float(row.time==1),'end':float(row.time==q.w.now),
                    'before':float(bool(before)),'after':float(bool(after)),
                    'default':float(role==allow[0]),'static':float(state),
                    'shared':float(bool(shared)),'exact':float(sim==1.),
                    'previous':float(any(t.has('earliest') for t in q.row)),
                    'auxiliary':float('aux' in frame.flags)}
                features.update({f'{k}/{kind}':v for k,v in features.items()})
                features['slot/'+kind+'/'+role]=1.
                for k in positions:
                    if any(other in shared for other,_ in edges[k]):
                        features['bound/'+k+'/'+kind+'/'+role]=1.
                for t in sorted(q.l.word(op).tags & {'pass','give','locate','take','own_state','cop','motion','stable','goal','travel'}):
                    features['operation/'+t+'/'+role+'/'+kind]=1.
                expr=('?','?v',('ι',e,'op',op),*matching,('ι',e,role,'?v'))
                yield Link(val,expr,tuple(dict.fromkeys((*trace.support,*row.support,*proof))),
                           {k:v for k,v in features.items() if v},role,e,kind)


def score(link,weights):
    return sum(weights.get(k,0.)*v for k,v in link.features.items())


def fit(samples):
    rng=Random(317)
    w=defaultdict(float)
    accumulated=defaultdict(float)
    for epoch in range(12):
        rng.shuffle(samples)
        for choices,targets in samples:
            scores=[score(c,w) for c in choices]
            # The null outcome competes on every example.
            peak=max(0.,max(scores))
            probs=[exp(v-peak) for v in scores]
            total=exp(-peak)+sum(probs)
            rate=.055/sqrt(1+epoch)
            for i,c in enumerate(choices):
                loss=(1/len(targets) if i in targets else 0.)-probs[i]/total
                for k,v in c.features.items():
                    w[k]+=rate*loss*v
        for k,v in w.items():
            accumulated[k]+=v/12
    return dict(accumulated)
