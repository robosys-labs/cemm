"""Bidirectional layout inference over learned word classes and discourse roles."""
from dataclasses import replace
from .obligations import Focus,antecedents,continuation,Layout

def coordinated(language,words,rows):
    """Prefer an inherited subject over a postverbal object misread as subject."""
    for j,w in enumerate(words[:-1]):
        if not j or not w.has('together','conj') or w.has('alternative'):continue
        head=words[j+1]
        if not head.known or not head.has('form:completed','tense:past'):continue
        op=language.lemma(head.form)
        left={language.lemma(x.form) for x in words[:j] if x.known and not x.has('aux')}
        if op in left:continue
        readings=[]
        for row in rows:
            prev=next((a for a in reversed(row.claims) if a.get('actor') and a['op'] in left),{})
            nxt=next((a for a in row.claims if a['op']==op),{})
            readings.append((prev.get('actor'),nxt))
        actors={a for a,b in readings if a}
        if len(actors)!=1:continue
        prior=next(iter(actors))
        good=continuation(prior,[(b.get('actor'),b.get('item')) for a,b in readings],
                          explicit=False,coordinated=True)
        if not good:continue
        patients={readings[i][1]['item'] for i in good}
        # Remove the competing inversion only, preserving other alternatives.
        keep=[row for row,(actor,b) in zip(rows,readings)
              if not (actor==prior and b.get('actor') in patients and not b.get('item'))]
        total=sum(r.confidence for r in keep)
        if keep and len(keep)<len(rows) and total:
            rows=tuple(replace(r,confidence=r.confidence/total) for r in keep)
    return rows

def orient(language,words,op,roles,request=''):
    """Apply the same valence constraints before assertion and inversion."""
    # Double-object transfer (``gave Nelly medicine``): the first
    # post-verbal nominal is the recipient, not the theme, when a
    # proper/person nominal is followed by another nominal.
    if (language.has(op,'give','pass','transfer')
            and roles.get('item') and not roles.get('to')):
        verb_at=next((i for i,w in enumerate(words)
                      if language.lemma(w.form)==op
                      and not w.has('aux','cop','modal')),None)
        if verb_at is not None:
            tail=[w for w in words[verb_at+1:]
                  if not w.has('drop','skip','aux','cop','modal',
                               'interrogative','quantifier') and not w.role()]
            item_words=str(roles['item']).casefold().split()
            theme=tail[len(item_words):]
            if (tail and len(tail)>len(item_words)
                    and (tail[0].proper or tail[0].has('person'))
                    and tail[0].form.casefold()==item_words[0]
                    and not theme[0].proper
                    and not theme[0].has('verb_particle','person_ref',
                                         'subject_ref','object_ref',
                                         'plural_ref','relative')):
                roles['to']=roles.pop('item')
                roles['item']=' '.join(w.form for w in theme)
    positions=[i for i,w in enumerate(words) if language.lemma(w.form)==op and
               not w.has('aux','cop','modal')]
    if len(positions)!=1:return
    h=positions[0]
    verb=words[h]
    end=next((j for j in range(h+1,len(words)) if words[j].has('comma','clause_link','relative')),len(words))
    indices=[i for i in range(h+1,end) if words[i].has('verb_particle')]
    if not indices or not verb.known:return
    p=indices[0]
    marker=words[p]
    if any(w.role() for w in words[h+1:p]):return
    if marker.has('together','time_hint'):return
    stop=next((i for i in range(p+1,end) if words[i].role()),end)
    rest=[w for w in words[p+1:stop] if not w.has('drop','skip','quote','discourse')
          or w.has('object_ref','plural_ref')]
    if any(w.has('aux','cop','form:completed') for w in rest):return
    left=any(not w.has('drop','skip','quote') or w.has('object_ref','plural_ref')
             for w in words[h+1:p])
    right=bool(rest)
    port=marker.role()
    if port not in ('','location','origin'):return
    obj=rest[-1] if rest else None
    classes=language.lexicon.classes(obj.form) if obj else set()
    land=bool(obj and (obj.has('place','container','location_ref') or 'furniture' in classes))
    if (obj and obj.has('time','time_hint','latest','sequence','end','number','ordinal')
            and not marker.has('direction')):
        # A particle-shaped marker governing a temporal/quantified nominal is
        # an adjunct, not a phrasal particle port (``in 2011`` is a time
        # relation, never the particle of ``repair``). A directional marker
        # (``up 3``) keeps its particle role.
        return
    physical=bool(obj and ('clothing' in classes or obj.has('thing','object_ref','animate','plural_ref')
                            or verb.has('direct_state') and obj.has('noun_like')))
    # An explicitly bounded nominal can realize the affected object of a
    # state change even before its head has an acquired semantic class.
    if (obj and verb.has('direct_state') and not land and
            any(w.has('definite','indefinite','possessive') for w in words[p+1:stop])):
        physical=True
    selecting=verb.has('move_item','take','receive') and (
        not right or not port or physical or bool(obj and obj.has('object_ref')))
    stationary=verb.has('remain','stable','travel','cop')
    if request=='object' and end==p+1 and not left and roles.get('actor'):
        # An open patient can precede a final particle. An already grounded
        # patient instead licenses a stranded spatial complement.
        left=True
    if not left and not right:
        # An intransitive directional particle is still a material path
        # component (``stepped down``, ``moved away``).  It has no nominal
        # landmark to open another role, but discarding it makes the event
        # indistinguishable from an unqualified motion.  Preserve the learned
        # particle category in the same native port used by transitive
        # particle constructions; later world-model constraints decide what
        # the direction implies.
        if verb.has('motion','travel') and marker.has('direction'):
            roles['particle']=marker.form
        return
    # A preposed patient already occupies the transitive role (e.g. passive).
    # A stranded marker with an overt patient asks for its missing landmark.
    if port and right and roles.get('item') and roles.get(port):return
    if request=='object' and roles.get('item') and not right and port:
        roles['relation']=marker.form
        return
    candidates=Layout(left,right,True,bool(port),selecting,stationary,
                      physical or not port or bool(obj and not land and not verb.has('motion')),
                      land).candidates()
    if candidates!=('particle',):return
    if right and port and not selecting and not verb.has('direct_state') and verb.has('motion'):return
    if right:
        if not roles.get('item'):
            patient=roles.get(port) or (obj.form if obj else None)
            if not patient:return
            roles['item']=patient
        if port and roles.get(port)==roles.get('item'):
            roles.pop(port)
            for n in ('_fresh_roles','_proper_roles','_definite_roles'):
                if n in roles:roles[n]=' '.join('item' if x==port else x for x in roles[n].split())
    if roles.get('relation')==marker.form:roles.pop('relation')
    roles['particle']=marker.form

def focal(view,actor,*,subject=False,plural=False):
    """Keep people eligible as agents, animals as non-human referents and
    the previous recipient's object as a possible patient of the next event.
    """
    rows=[]
    sources={}
    for rank,c in enumerate(reversed(view.last)):
        if c.context or c.sign<0 or c.phase not in ('actual','completed'):continue
        fields=dict(c.roles)
        giver=fields.get('actor')
        for port in ('item','actor','to','location','instrument'):
            ident=fields.get(port)
            if not ident or ident not in view.k.entities and ident not in view.k.mentions:continue
            entity=view.k.entities.get(ident)
            if entity and 'event' in entity.types:continue
            label=str(view.display(ident))
            if not label.split():continue
            head=label.casefold().split()[-1]
            tags=view.language.lexicon.word(head)
            person=bool(tags.has('person','person_ref') or entity and 'person' in entity.types or
                        view.language.lexicon.proper_surface(label) and not tags.has('animate','thing','food','container','place'))
            # A lexical place/thing head (curriculum class) overrides
            # the proper-actor person typing: organizations and
            # locations named properly are not human referents.
            if tags.has('thing','place','container','food'):
                person=False
            if port=='item' and view._has(c.op,'cop','naming','attitude'):continue
            # Plurality is a property of this mention surface, not of
            # the head's paradigm: a singular instance whose head
            # merely *has* a plural variant is still singular here.
            multiple=ident in view.k.collections or (
                view.language.lexicon.singular_word(head)!=head
                and len(view.language.lexicon.variants(head))>1)
            if entity and 'partitive' in entity.types:multiple=False
            if subject and port not in ('actor','item'):continue
            recipient=fields.get('to') if view._has(c.op,'give','pass','transfer') else None
            # Scalar-headed referents (quantity words parsed as
            # participants) are demoted as pronoun antecedents.
            _scalars=view.language.lexicon.data.get('scalar_values',{})
            _frank=rank+(3 if head in _scalars or tags.has('number') else 0)
            rows.append(Focus(ident,c.uid,giver,port,_frank,person,multiple,True,
                              recipient,c.confidence))
            sources[c.uid]=c
        if len(rows)>32:break
    # A scoped proposition does not become an actual event, but its overt noun
    # phrases still introduce discourse referents.  Keep those participants in
    # the focus domain at lower salience.  This lets later evidence bind “it”
    # in ``wanted a kite ... painted it`` without leaking the wanted painting
    # itself into the document world.
    represented=getattr(view,'frame_parents',{})
    present={(row.identity,row.incident,row.port) for row in rows}
    base=len(view.last)+1
    for rank,c in enumerate(reversed(view.claims)):
        if (c.uid not in represented or c.context or c.sign<0 or
                c.phase not in ('intended','attempted','hypothetical','ongoing')):
            continue
        fields=dict(c.roles);giver=fields.get('actor')
        for port in ('item','to','location','instrument'):
            ident=fields.get(port)
            if (not ident or (ident,c.uid,port) in present or
                    ident not in view.k.entities and ident not in view.k.mentions):continue
            entity=view.k.entities.get(ident)
            if entity and 'event' in entity.types:continue
            label=str(view.display(ident))
            if not label.split():continue
            head=label.casefold().split()[-1]
            tags=view.language.lexicon.word(head)
            person=bool(tags.has('person','person_ref') or entity and 'person' in entity.types or
                        view.language.lexicon.proper_surface(label) and not tags.has(
                            'animate','thing','food','container','place'))
            if tags.has('thing','place','container','food'):
                person=False
            # Plurality is a property of this mention surface, not of
            # the head's paradigm: a singular instance whose head
            # merely *has* a plural variant is still singular here.
            multiple=ident in view.k.collections or (
                view.language.lexicon.singular_word(head)!=head
                and len(view.language.lexicon.variants(head))>1)
            if entity and 'partitive' in entity.types:multiple=False
            _scalars=view.language.lexicon.data.get('scalar_values',{})
            _frank=base+rank+(3 if head in _scalars or tags.has('number') else 0)
            rows.append(Focus(ident,c.uid,giver,port,_frank,person,multiple,True,
                              None,c.confidence))
            sources[c.uid]=c;present.add((ident,c.uid,port))
        if len(rows)>48:break
    found=antecedents(rows,actor,subject=subject,plural=plural)
    return [(f.identity,sources[f.incident]) for f in found]
