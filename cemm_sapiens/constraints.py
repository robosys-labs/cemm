"""Independent constraints from active reports, observations and type lessons."""
from collections import defaultdict
from dataclasses import replace
from .joint import attachment,selection,participant_consistency
from .nucleus import Evidence

def factual(c):
    return (not c.context and not c.interpretation and c.sign>0 and
            c.tense!='future' and c.phase in ('actual','completed','result'))

def replace_claims(view,updates):
    if not updates:return
    def changed(c):return updates.get(c.uid,c)
    view.claims[:]=[changed(c) for c in view.claims]
    view.last[:]=[changed(c) for c in view.last]
    for key,pairs in view.inputs.items():
        pairs[:]=[(changed(c),surface) for c,surface in pairs]

def reconsider(view):
    """Keep competing attachment hosts. Direct reports about the same
    entity may resolve an otherwise ambiguous accompaniment. Restrict this
    inference to perception, never transfer ownership across time."""
    lang=view.language
    view.attachments={};view.unsettled=set()
    if not lang:return
    relations=defaultdict(list)
    items={c.uid:c for c in view.claims}
    for c in view.claims:
        if not factual(c):continue
        p=dict(c.roles)
        if view._has(c.op,'own_state') and p.get('actor') and p.get('item'):
            relations[p['item']].append((p['actor'],c.uid))
        if c.op=='state' and view.display(p.get('relation'))=='owner':
            relations[p.get('actor')].append((p.get('value'),c.uid))
    changes={}
    for c in view.claims:
        if not factual(c):continue
        p=dict(c.roles)
        if not {'actor','item','instrument'}<=p.keys() or not view._has(c.op,'perceive'):continue
        hosts=(p['actor'],p['item'])
        winner,support=attachment(hosts,relations[p['instrument']])
        view.attachments[c.uid]=(hosts,winner,support)
        if winner==p['item']:
            p['item/with']=p.pop('instrument')
            parents=tuple(e for uid in support for e in items[uid].proof)
            changes[c.uid]=replace(c,roles=tuple(sorted(p.items())),
                                   proof=tuple(dict.fromkeys((*c.proof,*parents))))
            rid=c.uid.partition('.')[0]
            for old,raw in view.inputs[rid]:
                if old.uid==c.uid and 'instrument' in raw:raw['item/with']=raw.pop('instrument')
            if c.uid in view.alignments:
                anchors,units,head=view.alignments[c.uid]
                view.alignments[c.uid]=(tuple(replace(a,path='item/with') if a.path=='instrument'
                        else a for a in anchors),units,head)
    replace_claims(view,changes)

def categories(view,ident):
    ent=view.k.entities.get(ident)
    if not ent:return set()
    types=set(ent.types)
    if view.language and str(view.display(ident)).split():
        word=str(view.display(ident)).casefold().split()[-1]
        types.update(view.language.lexicon.classes(word))
        types.update(view.language.tags(word)&{'person','animate','place','food','thing','container'})
    return types

def role_evidence(view,c):
    """Check explicit type requirements against the live class hierarchy.
    An unknown class leaves the event open. It does not disprove the report."""
    constraints=view.k.role_constraints
    if not constraints:return c,True
    extra=[]
    for p,x in c.roles:
        schema=constraints.get((c.op,p))
        if not schema:continue
        fit=selection(categories(view,x),dict(schema.types))
        if fit is not True:
            view.blocked.append((c.uid,'type',p,'pending' if fit is None else 'opposed'))
            view.unsettled.add(c.uid)
            return c,False
        extra.extend(Evidence(s,'lesson') for s in schema.sources)
    if not extra:return c,True
    return replace(c,proof=tuple(dict.fromkeys((*c.proof,*extra)))),True

def check_source(view,r,uid):
    """Recheck overt arguments against the source, without trusting the
    selected parse or its sealed role table as independent evidence."""
    if uid in view.unsettled:return False
    if not view.language or r.kind!='text':return True
    from .grounding import tokenize
    words=tokenize(view.language,r.data['text'])
    if any(w.has('quote','conditional','clause_link','modal','cop','relative') for w in words):return True
    event=view.k._event_index.get(uid)
    if not event:return False
    positions=[i for i,w in enumerate(words) if w.known and view._lemma(w.form)==event.operator]
    if len(positions)!=1:return True
    i=positions[0]
    roles=event.roles
    if i+1<len(words) and words[i+1].has('person_ref') and not words[i+1].has('poss_ref'):
        port='to' if roles.get('to') and words[i].has('give','pass') else 'item'
        if participant_consistency(roles.get('actor'),roles.get(port),words[i+1].has('reflexive')) is False:
            return False
    # Unambiguous active, named subject and patient. A proof whose
    # assignments are swapped must fail even if the journal seals agree.
    if (i==1 and len(words)==3 and words[0].proper and words[2].proper and
        not words[0].has('subject_ref','drop') and not words[2].has('person_ref','object_ref')
        and 'actor' in roles and 'item' in roles):
        for p,w in (('actor',words[0]),('item',words[2])):
            ids=view.resolve(w.form,False)
            if ids and roles[p] not in ids:return False
    return True
