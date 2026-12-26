"""Incremental integration of complete and incomplete constructions.

All event roles, attachments, predicted changes and direct assertions are
rows of the active World. Later bindings change their interpretation without
copying the episode, moving the event in time or replaying earlier sentences.
"""
from collections import defaultdict
from dataclasses import replace
from .construction import Lexicon, Part
from .focus import Focus
from .induction import Induction
from .linkage import possession_focus, prior_participant, relative_clauses


def unique(rows):
    return tuple(dict.fromkeys(rows))


def events(rows):
    """A view over a single World's edges, never an independent event store."""
    groups=defaultdict(lambda:defaultdict(list))
    for atom,row in rows.items():
        if atom[0]=='ι':
            groups[atom[1]][atom[2]].append((atom[3],row))
    return groups


class Scene:
    def __init__(self,path):
        self.lex=Lexicon(path)
        self.focus=Focus()
        self.induction=Induction()
        self.parents={}
        self.adjustments={}

    def retract(self,source):
        removed={source}
        while True:
            more={s for s,parents in self.parents.items() if removed.intersection(parents)}
            if more<=removed:
                break
            removed.update(more)
        for key in removed:
            self.focus.retract(key)
            self.induction.retract(key)
            self.parents.pop(key,None)
            self.adjustments.pop(key,None)

    def learn_binding(self,w,h,x,proof,learn):
        if h not in w.references or x in w.references:
            return False
        ref=w.references[h]
        opts=dict(ref.options)
        if opts and x not in opts:
            return False
        if not w.bind(h,x,proof,replace=True):
            return False
        if learn and ref.cues and x in opts and len(opts)>1:
            key=proof[0]+'.bind.'+h
            self.focus.learn({v:dict(a) for v,a in ref.cues},x,key)
            self.parents[key]=unique((*proof,*ref.evidence))
        return True

    def choices(self,w,part,role,limit=None):
        token=part.word
        person=token.has('person_ref','possessive','unknown_person','person') and not token.has('object_ref')
        pron=token.has('person_ref','object_ref','plural_ref','possessive','location_ref')
        matches={}
        for tick,old,h,proof in reversed(w.mentions):
            x=w.identity(h)[0]
            if x in matches or x in w.references:
                continue
            traits=w.traits.get(x,set())
            if limit is not None and x not in limit:
                continue
            if person and 'person' not in traits:
                continue
            if token.has('object_ref') and 'person' in traits and 'animate' not in traits:
                continue
            if token.has('location_ref') and 'location' not in traits:
                continue
            if token.has('male') and 'female' in traits or token.has('female') and 'male' in traits:
                continue
            # Collective identities are plural discourse referents even when
            # their surface head is morphologically singular.
            if token.has('plural_ref') and not traits & {'plural','collective'}:
                continue
            if w.now-tick>8 and pron:
                continue
            same=role==old
            matches[x]={'recency':1/(1+max(0,w.now-tick)),
                        'subject':float(old=='subject' and person),
                        'continuity':float(same),
                        'compatibility':float(('person' in traits)==person),
                        'pointing':float('pointed' in traits),
                        'descriptive':float(bool(set(token.tags)&traits&{'male','female'}))}
        if limit is not None:
            for x in limit:
                matches.setdefault(x,{})
        return matches

    def reference(self,w,p,role,proof,keys,*,allow_fresh=True):
        t=p.word
        name=p.name
        if t.has('unknown_person','unknown_object','unknown_location'):
            return w.open_reference(role,{},proof,constraints=(name,))
        if t.has('placeholder') and not p.mods:
            candidates=[x for x in w.labels if x not in w.references and
                        'person' not in w.traits.get(x,())]
            cues=self.choices(w,p,role,candidates)
            return w.open_reference(role,self.focus.rank(cues),proof,cues,(name,))
        if t.has('person_ref','object_ref','plural_ref','possessive','location_ref') and not t.genitive:
            options=self.choices(w,p,role)
            scores=self.focus.rank(options)
            if scores:
                x=max(scores,key=scores.get)
                prior=next((s for _,_,a,s in reversed(w.mentions) if w.identity(a)[0]==x),())
                # Grammar supplies a stronger cue than generic salience when
                # exactly one candidate is the most recent filler of the same
                # semantic role. Preserve all alternatives on the handle, but
                # materialize this replaceable binding. This covers ordinary
                # subject continuity and object ``it`` without a name prior.
                same={v:c for v,c in options.items() if c.get('continuity')}
                structural=[]
                if same:
                    nearest=max(c.get('recency',0.) for c in same.values())
                    structural=[v for v,c in same.items() if c.get('recency',0.)==nearest]
                if len(structural)==1:
                    x=structural[0]
                    prior=next((s for _,_,a,s in reversed(w.mentions)
                                if w.identity(a)[0]==x),())
                if len(scores)==1 or len(structural)==1:
                    h=w.open_reference(role,scores,proof,options)
                    w.bind(h,x,prior)
                    return h
            h=w.open_reference(role,scores,proof,options)
            if scores and scores[x]>.69:
                w.bind(h,x,prior)
            return h
        options=list(w.names.get(name,()))
        if (not options and (p.det or not allow_fresh) and not p.fresh
                and t.has('animate','person')):
            # Definite category descriptions range over compatible discourse
            # entities before creating a new generic individual.  The later
            # relative clause can then bind the surviving alternative.  The
            # category is whatever class this language tags the head with.
            wanted={'animate'} if t.has('animate') and not t.has('person') else {'person'}
            options=[x for x,label in w.labels.items() if
                     wanted & set(w.traits.get(x,()))]
        if t.has('placeholder') and p.mods:
            options=list(w.labels)
        if p.mods and options:
            rows=w.view(keys)[0]
            for mod in p.mods:
                label=self.lex.roles['color' if mod.has('color') else 'attribute']
                fits=[x for x in options if (label,x,mod.form) in rows]
                if fits:
                    options=fits
                else:
                    # A full construction can already have introduced the
                    # participant without assigning the modifier.
                    options=[x for x in options if not any(
                        a[0]==label and a[1]==x for a in rows)]
        if p.fresh and not t.proper:
            options=[] if allow_fresh else options[-1:]
        if len(options)>1:
            cues=self.choices(w,p,role,options)
            return w.open_reference(role,self.focus.rank(cues),proof,cues,(name,))
        x=options[0] if options else w.introduce(name)
        traits=set(self.lex.classes(name))
        traits.update(t.tags & {'male','female','person','animate','thing','place','container','collective'})
        if t.proper and not p.det and role in ('subject','target','owner','agent') and not t.has('place','thing','food'):
            traits.add('person')
        if role=='location':
            traits.add('location')
        if len(self.lex.variants(name))>1:
            traits.add('plural')
        w.nominate(x,name,traits)
        return x

    def handle_teaching(self,w,keys,proof,turn,signals,learn):
        """Credit only an intervening operation whose arguments explain
        both externally described values of a changed fluent."""
        if not learn or not signals or not w.unresolved:
            return
        keep=[]
        for stamp,tokens,slots,previous,origin,prior_proofs in w.unresolved:
            if w.now-stamp>16:
                continue
            assignment={t:w.identity(x)[0] for t,x in slots}
            ids=set(assignment.values())
            before=[tuple([a[0]]+[w.identity(x)[0] for x in a[1:]]) for a in previous]
            contrasts=[]
            for a in signals:
                for b in before:
                    if (b[0]==a[0] and a!=b and a[0] in keys and
                        all(a[i]==b[i] for i in keys[a[0]]) and
                        set((*a[1:],*b[1:]))<=ids and not ids.intersection(w.references)):
                        contrasts.append((b,a))
            if len(contrasts)!=1:
                keep.append((stamp,tokens,slots,previous,origin,prior_proofs))
                continue
            b,a=contrasts[0]
            key=f'{proof[0]}/delta/{stamp}'
            if self.induction.observe(tokens,assignment,[b],[a],key):
                self.parents[key]=unique((turn,origin,*prior_proofs,*proof))
                # A newly explained gap is an inference about an earlier event.
                w.record(a,True,(*proof,key),time=stamp)
        w.unresolved=tuple(keep)

    def align(self,w,head,slots,proof,keys,learn,negative=False):
        """Constrain an earlier open role by a repeated event and an anchor."""
        rows=w.view(keys)[0]
        raw=defaultdict(list)
        for item in w.history.get((),()):
            if item.positive and item.atom[0]=='ι' and item.atom[3] in w.references:
                raw[item.atom[1],item.atom[2]].append(item.atom[3])
        for event,edges in reversed(list(events(rows).items())):
            if not edges.get('op') or self.lex.similarity(head,edges['op'][0][0])<.8:
                continue
            options=[]
            anchored=False
            conflict=False
            for r,x in slots:
                x=w.identity(x)[0]
                if x in w.references:
                    old=[v for v,_ in edges.get(r,()) if v not in w.references]
                    if len(old)==1:
                        options.append((x,old[0]))
                    continue
                if not edges.get(r):
                    continue
                old=[v for v,_ in edges[r]]
                if x in old:
                    anchored=True
                elif raw[event,r]:
                    options.extend((v,x) for v in raw[event,r] if
                                   v not in w.bindings or len(w.references[v].options)>1)
                else:
                    conflict=True
            if options and not conflict and (anchored or len(slots)==1):
                for h,x in options:
                    if negative:
                        ref=w.references[h]
                        left=tuple((v,p) for v,p in ref.options if v!=x)
                        if len(left)==1 and len(ref.options)>1:
                            self.learn_binding(w,h,left[0][0],proof,learn)
                        else:
                            w.references[h]=replace(ref,options=left)
                    else:
                        self.learn_binding(w,h,x,proof,learn)
                return True
        return False

    def identity_clause(self,w,row,proof,keys,learn):
        cop=[i for i,t in enumerate(row) if t.has('cop','naming')]
        relatives=[i for i,t in enumerate(row) if i and t.has('defining')]
        if not cop:
            return False
        negative=any(t.has('neg') for t in row)
        # Learning a name links an existing identity. Keep the category as
        # a second referring expression, not a second individual.
        if not negative and row[0].has('possessive') and any(t.has('naming') for t in row[:cop[-1]]):
            labels=self.lex.parts(row[cop[-1]+1:])
            holders=self.focus.rank(self.choices(w,Part(row[0]),'subject'))
            unknown={h for stamp,role,h,_ in w.mentions if w.now-stamp<=8
                     and h in w.references
                     and h not in w.bindings and not w.references[h].options
                     and any(self.lex.word(n).has('unknown_person','person')
                             for n in w.references[h].constraints)}
            if labels and unknown:
                if len(unknown)!=1 or holders:
                    return False
                h=next(iter(unknown))
                x=self.reference(w,labels[0],'subject',proof,keys,allow_fresh=False)
                if self.learn_binding(w,h,x,proof,learn):
                    w.record((self.lex.roles['name'],h,labels[0].name),True,proof)
                    return True
            if labels and holders and max(holders.values())>.7:
                identity=max(holders,key=holders.get)
                name=labels[0].name
                if name not in w.names:
                    w.nominate(identity,name)
                    w.labels[identity]=name
                    w.record((self.lex.roles['name'],identity,name),True,proof)
                    return True
        if relatives and len(row)>3:
            j=relatives[-1]
            if j<cop[-1]:
                body=row[j+1:cop[-1]]
                names=self.lex.parts(row[cop[-1]+1:])
            else:
                body=row[j+1:]
                names=self.lex.parts(row[cop[0]+1:j])
            if names and body:
                subject=names[0]
                # An adjective in a main predicate cannot fill the
                # missing actor of a preceding relative clause.
                if subject.word.has('attribute','color','number') and not subject.word.proper:
                    described=self.lex.parts(row[:j])
                    if j<cop[-1] and len(described)==1 and not negative:
                        antecedent=described[0]
                        embedded=self.lex.parse((antecedent.word,*body))
                        if embedded and embedded[0].head.known:
                            x=self.add(w,embedded[0],proof,proof[-1],keys,learn)
                            if x:
                                relation=next((r for r in ('color','number','attribute')
                                               if subject.word.has(r)),None)
                                w.record((self.lex.roles[relation],x,subject.name),True,proof)
                                return True
                    return False
                proposals=self.lex.parse((subject.word,*body))
                if proposals and proposals[0].head.form:
                    frame=proposals[0]
                    slots=[(r,self.reference(w,t,r,proof,keys,allow_fresh=False)) for r,t in frame.roles]
                    matched=self.align(w,frame.head.form,slots,proof,keys,learn,negative)
                    # The relative clause also supplies an event description.
                    if not negative and not matched:
                        self._relative(w,frame,slots,proof)
                    if not negative and any(t.form=='owner' or t.has('owner')
                                            for t in row[:cop[0]]):
                        marker=next((i for i,t in enumerate(row[:cop[0]])
                                     if t.role()=='possessor'),None)
                        objects=self.lex.parts(row[marker+1:cop[0]]) if marker is not None else ()
                        holders=[w.identity(x)[0] for role,x in slots if role=='subject']
                        if objects and len(holders)==1 and holders[0] not in w.references:
                            item=self.reference(w,objects[-1],'object',proof,keys,allow_fresh=False)
                            if item not in w.references:
                                w.record((self.lex.roles['owner'],item,holders[0]),True,proof)
                    return True
        if not w.references:
            return False
        i=cop[-1]
        prefix=self.lex.parts(row[:i])
        names=self.lex.parts(row[i+1:])
        if not names or not prefix or any(t.role() for t in row[i+1:]):
            return False
        subject=prefix[-1]
        if not subject.word.has('object_ref','person_ref','unknown_person','wildcard','person','placeholder','place','location_ref'):
            return False
        if names[0].word.has('attribute','color','number'):
            return False
        name=names[0]
        x=self.reference(w,name,'subject',proof,keys,allow_fresh=False)
        if x in w.references:
            return False
        for h,ref in reversed(list(w.references.items())):
            if h in w.bindings and not any(t.has('correction','identity_cue','assertion') for t in row):
                continue
            if ref.options and x not in dict(ref.options):
                continue
            if ref.kind=='location' and name.word.proper and not name.word.has('place') and subject.word.has('person'):
                continue
            if subject.word.has('person','unknown_person') and ref.kind not in ('subject','target'):
                continue
            if negative:
                remaining=[v for v,_ in ref.options if v!=x]
                if len(remaining)==1:
                    self.learn_binding(w,h,remaining[0],proof,learn)
                return True
            return self.learn_binding(w,h,x,proof,learn)
        return False

    def _relative(self,w,frame,slots,proof):
        e=f'◆{w.now}.r'
        for r,x in [('op',frame.head.form),*slots]:
            w.record(('ι',e,r,x),True,proof)

    def add(self,w,c,proof,turn,keys,learn,*,carry=None,scope=(),cause=None,speaker=None,
            alternatives=(),strict=False):
        lex=self.lex
        r=lex.roles
        head=c.head
        event=f'◆{w.now}'
        negative='neg' in c.flags
        slots=[]
        changes=[]
        signals=[]
        assignment={}
        previous=w.view(keys,scope)[0]
        def record(atom,positive=True,extra=()):
            w.record(atom,positive,(*proof,*extra),scope)
        def effect(kind,x,y,*,signal=False,extra=()):
            if not x or not y or x==y:
                return
            # Denying an event says nothing about its possible consequences.
            # Only a directly stated property or relation can be denied here.
            if negative and not signal:
                return
            atom=(r[kind],x,y)
            if not negative and any(a[0]==atom[0] and a[1]==x and a[2]!=y and
                entry.time==w.now and strict for a,entry in previous.items()):
                return
            record(atom,not negative,extra)
            if not negative and not scope:
                changes.append(atom)
                if signal:
                    signals.append(atom)
        def value(part,role):
            if speaker and part.word.has('pron_first'):
                return speaker
            if role in ('time','color','number','attribute','comparative'):
                return part.name
            id=self.reference(w,part,role,proof,keys,allow_fresh=not strict)
            assignment[part.name]=id
            if not negative:
                for tag in part.mods:
                    kind=next((k for k in ('color','number') if tag.has(k)),'attribute')
                    effect(kind,id,tag.form,signal=True)
                nominal=[tag.form for tag in part.mods if not tag.has(
                    'attribute','color','number','comparative','time_hint') and
                    (not tag.known or part.word.has('collective'))]
                if nominal and id not in w.references:
                    compound=' '.join((*nominal,part.name))
                    w.names[compound]=tuple(dict.fromkeys((*w.names.get(compound,()),id)))
                    if w.labels.get(id)==part.name:
                        w.labels[id]=compound
                if part.owner:
                    owner=self.reference(w,Part(part.owner),'owner',proof,keys)
                    effect('owner',id,owner,signal=True)
                    slots.append(('owner',owner))
            return id
        described=[]
        for role,p in c.roles:
            if role.startswith('descriptor_'):
                kind=role.removeprefix('descriptor_')
                described.append((kind,self.reference(
                    w,p,kind,proof,keys,allow_fresh=False)))
        for role,p in c.roles:
            if role.startswith('descriptor_'):
                continue
            definite_type=(p.det and not p.fresh and p.mods and p.word.has('person') and
                           p.name not in w.names and any('person' in v for v in w.traits.values()))
            if role=='subject' and described:
                options=w.names.get(p.name,())
                fits=[x for x in options if any(
                    (r[label],x,y) in previous for kind,y in described
                    for label in ('location','container') if kind=='location')]
                relational=[]
                for kind,y in described:
                    for prior_event,edges in events(previous).items():
                        if any(x==y for x,_ in edges.get('descriptor_'+kind,())):
                            relational.extend(x for x,_ in edges.get('subject',())
                                              if x not in w.references)
                if len(set(relational))==1:
                    x=relational[0]
                elif len(fits)==1:
                    x=fits[0]
                elif any(kind!='location' for kind,_ in described):
                    # Distinct relational descriptions introduce competing
                    # identities until later evidence links one of them.
                    x=value(replace(p,fresh=True),role)
                else:
                    x=value(p,role)
            elif role=='subject' and (c.values('descriptor') or definite_type) and not p.word.proper:
                x=w.open_reference(role,{},proof,constraints=(p.name,))
                for feat in p.mods:
                    effect('color' if feat.has('color') else 'attribute',x,feat.form)
            else:
                x=value(p,role)
            slots.append((role,x))
        slots.extend(('descriptor_'+kind,x) for kind,x in described)
        if carry and not any(role=='subject' for role,x in slots):
            slots.append(('subject',carry))
        if not scope and not negative and head.has('give','pass') and 'disjunction' not in c.flags:
            possession_focus(self,w,slots,previous)
        if 'disjunction' in c.flags:
            for role in ('subject','object','target','location'):
                if c.choice_roles and role not in c.choice_roles:
                    continue
                values=unique(x for k,x in slots if k==role)
                if len(values)>1:
                    h=w.open_reference(role,dict.fromkeys(values,1/len(values)),proof)
                    slots=[(k,x) for k,x in slots if k!=role]+[(role,h)]
        if not scope and head.form:
            self.align(w,head.form,slots,proof,keys,learn,negative)
        def get(role):
            return next((x for k,x in slots if k==role),None)
        sub,obj,dest,place=map(get,('subject','object','target','location'))
        if not head.form and not slots:
            return None
        if sub and get('descriptor') and not negative:
            record(('descriptor',sub,get('descriptor')))
        # Nominal relational descriptions are native relations on their head,
        # not extra candidate subjects. ``glass of water`` records content;
        # other PP attachments remain explicit event constraints.
        if sub and not negative:
            for kind,x in described:
                if kind=='possessor' and 'container' in w.traits.get(sub,()):
                    effect('container',x,sub,signal=True)
        if obj and get('possessor') and not negative and 'container' in w.traits.get(obj,()):
            effect('container',get('possessor'),obj,signal=True)
        if sub is None and head.form and not scope and not negative:
            sub=w.open_reference('subject',{},proof)
            slots.append(('subject',sub))
        if not negative and head.has('pass','give') and sub and obj and not dest and not place and not scope:
            dest=w.open_reference('target',{},proof)
            slots.append(('target',dest))
        if not negative and head.has('pass','give') and sub and dest and not obj and not scope:
            obj=w.open_reference('object',{},proof)
            slots.append(('object',obj))
        if not negative and head.has('locate','move_item') and obj and not place and not dest and not head.has('take','give','own_state'):
            place=w.open_reference('location',{},proof)
            slots.append(('location',place))
        # Correct a previous role assignment while preserving unrelated facts.
        if not scope and (negative or c.flags & {'correction','assertion','contrast'}) and head.form:
            for e,edges in list(events(previous).items())[::-1]:
                old=edges.get('op',())
                if not old or lex.similarity(head.form,old[0][0])<.8:
                    continue
                anchors=[(role,w.identity(x)[0]) for role,x in slots if w.identity(x)[0] not in w.references]
                overlap=sum(any(x==val for val,_ in edges.get(role,())) for role,x in anchors)
                if negative:
                    # A shared object or recipient alone cannot identify the
                    # denied event. Preserve unrelated or unresolved acts.
                    old_slots={(k,v) for k,rows in edges.items()
                               if k not in ('op','cause','precedes','speaker') for v,_ in rows}
                    if len(anchors)!=len(slots) or set(anchors)!=old_slots:
                        continue
                if overlap:
                    w.withdraw(old[0][1].time,proof,scope)
                    break
        record(('ι',event,'op',head.form or '∅'),not negative)
        for role,x in slots:
            record(('ι',event,role,x),not negative)
        if 'first' in c.flags:
            record(('ι',event,'order','first'),not negative)
        if 'last' in c.flags:
            record(('ι',event,'order','last'),not negative)
        if (dest and not place and not obj and head.has('travel')
                and not head.has('give','pass','transfer','receive','goal')):
            record(('ι',event,'location',dest),not negative)
        if cause:
            record(('ι',event,'cause',cause))
        if speaker:
            record(('ι',event,'speaker',speaker))
        if not negative:
            for i,rival in enumerate(alternatives):
                if rival.head.form!=head.form and not rival.head.proper:
                    hypothesis=event+'~'+str(i)
                    record(('χ',hypothesis,'op',rival.head.form))
                    record(('χ',hypothesis,'weight',str(rival.strength)))
                    record(('χ',hypothesis,'event',event))
                    for k,p in rival.roles:
                        if p.name in assignment:
                            record(('χ',hypothesis,k,assignment[p.name]))
        def participants(role,first):
            if not first:
                return ()
            if 'together' in c.flags:
                return unique(x for k,x in slots if k==role)
            return (first,)
        objects=participants('object',obj)
        actors=participants('subject',sub)
        targets=participants('target',dest)
        if sub and head.has('cop','direct_state','stable','naming'):
            for k,x in slots:
                if k in ('attribute','color','number'):
                    for actor in actors:
                        effect(k,actor,x,signal=True)
            if obj and head.has('naming'):
                effect('name',sub,obj,signal=True)
            if obj and head.has('cop') and not place and not negative:
                effect('kind',sub,obj,signal=True)
                if sub not in w.references and obj in w.labels and not scope:
                    w.nominate(sub,w.labels[obj])
        # Keep all participants on the event. A single-valued relation
        # cannot silently choose one of several possible recipients.
        recipient=dest
        if len(targets)>1 and head.has('pass','give') and not negative:
            recipient=w.open_reference('target',dict.fromkeys(targets,1/len(targets)),proof)
        for patient in objects if sub else ():
            if head.has('owner') and dest:
                effect('owner',sub,dest,signal=True)
            elif head.has('own_state'):
                for actor in actors:
                    effect('owner',patient,actor,signal=True)
            elif head.has('pass','give') and dest:
                effect('owner',patient,recipient)
            elif head.has('take','receive','acquire'):
                for actor in actors:
                    effect('owner',patient,actor)
            if head.has('contain','inside_event') and ('container' in w.traits.get(sub,()) or not head.has('own','take','move_item')):
                direct=head.has('inside_event') or 'container' in w.traits.get(sub,())
                effect('location',patient,sub,signal=direct)
                effect('container',patient,sub,signal=direct)
        end=place or (dest if not head.has('give','pass','owner','goal') else None)
        movers=objects if objects and not head.has('stable','cop') else actors
        for item in movers if end else ():
            if item and (place or head.has('locate','move_item','travel','motion','stable')):
                effect('location',item,end,signal=head.has('cop','stable'))
                if 'inside' in c.flags:
                    effect('container',item,end,signal=head.has('cop','stable'))
                elif not negative:
                    for a in previous:
                        if a[:2]==(r['container'],item) and a[2]!=end:
                            record(a,False)
        if obj and get('origin') and not end and not negative and head.has('take','move_item','receive'):
            for patient in objects:
                for label in ('location','container'):
                    record((r[label],patient,get('origin')),False)
        if not negative and not scope:
            for role,x in slots:
                if role not in ('subject','object','target','owner','location','origin','instrument'):
                    continue
                h=w.identity(x)[0]
                w.mentions=(*w.mentions,(w.now,role,h,proof))
                if h not in w.references:
                    current=w.focus.get(h,(0,frozenset(),()))[1]
                    tag='p' if 'person' in w.traits.get(h,()) else 'o'
                    w.focus[h]=(w.now,current|{tag},proof)
            self.handle_teaching(w,keys,proof,turn,signals,learn)
            if not head.known and head.form and len(assignment)>=2:
                from .induction import construction_tokens
                tokens=construction_tokens(c,assignment)
                bound={t:w.identity(x)[0] for t,x in assignment.items()}
                proposed=[p for p in self.induction.predict(tokens,bound)
                          if p.removed<=set(previous)]
                # Practice archives from earlier versions retain nominal markers.
                if not proposed and len(tokens)!=len(c.tokens):
                    expanded=tuple(t.form for t in c.tokens)
                    proposed=[p for p in self.induction.predict(expanded,bound)
                              if p.removed<=set(previous)]
                if proposed and (len(proposed)==1 or proposed[0].probability>.7):
                    p=proposed[0]
                    for a in sorted(p.removed):
                        record(a,False,p.sources)
                    for a in sorted(p.added):
                        record(a,True,p.sources)
                elif proposed:
                    for p in proposed:
                        for a in sorted(p.added):
                            record(('χ.effect',event,str(p.probability),*a),True,p.sources)
                if learn:
                    # Exclude inferred transitions and unrelated entities.
                    visible=[(a,v) for a,v in previous.items() if a[0] in keys and
                             set(a[1:])<=set(bound.values()) and
                             not any('/delta/' in str(t) for t in v.support)]
                    if visible:
                        w.unresolved+=((w.now,tokens,tuple(assignment.items()),tuple(a for a,v in visible),
                                      turn,unique(t for a,v in visible for t in v.support)),)
        return sub
    def segment(self,row):
        # An embedded operator owns its arguments. Link coordinated clauses
        # explicitly, keeping the prior subject available to an ellipsis.
        row=tuple(row)
        while row and row[0].has('comma','quote','discourse') and not row[0].has('correction'):
            row=row[1:]
        if not row:
            return
        start=0
        reason=''
        for i,t in enumerate(row):
            if not i or i<=start or not t.has('clause_link','comma'):
                continue
            if t.has('together'):
                # A conjunction inside an open prepositional/nominal adjunct
                # joins its objects, not clauses ("in her fright and haste").
                # Do not sever it merely because an infinitive follows.
                boundary=max((j for j in range(start,i) if row[j].has('comma')),
                             default=start-1)
                markers=[j for j in range(boundary+1,i) if row[j].role() and (
                    not row[j].has('verb_particle') or j==boundary+1 or
                    row[j-1].has('clause_link','comma'))]
                if markers:
                    marker=markers[-1]
                    local_ops=[j for j in self.lex.roots(row[marker+1:i],carry=True)
                               if row[marker+1:i][j].known or row[marker+1:i][j].inflected]
                    after=row[i+1:]
                    following=self.lex.roots(after,carry=True)
                    begins_predicate=bool(following and following[0]==0 and
                        (after[0].inflected or after[0].known and not self.lex.noun(after[0])))
                    if not local_ops and not begins_predicate:
                        continue
            left=row[start:i]
            right=row[i+1:]
            if not right:
                continue
            if (t.has('comma') and right[0].has('together') and
                    any(w.has('aux') for w in left)):
                tail=right[1:]
                roots=self.lex.roots(tail,carry=True)
                if roots and any(tail[j].known or tail[j].inflected for j in roots):
                    # Pro-clausal ellipsis ("which the man did, and ...")
                    # has no lexical head to merge into the following matrix
                    # clause. Preserve the latter as its own construction.
                    start=i+2
                    continue
            # A proper name can also be a dictionary verb (Mark/mark). It is
            # not a clause merely because its surface form is an action.
            a=any((left[j].known or left[j].inflected) and not (
                  left[j].proper and not left[j].inflected)
                  for j in self.lex.roots(left,carry=True))
            # A later clause's verb is no evidence that two coordinated
            # patients form separate clauses.
            stop=next((j for j,w in enumerate(right) if w.has('clause_link','comma')),len(right))
            local=right[:stop]
            b=any(w.has('modal') for w in local) or any(
                (local[j].known or local[j].inflected) and not (
                    j and local[j-1].has('drop','definite','indefinite','attribute','color'))
                for j in self.lex.roots(local,carry=True))
            if t.has('comma') and (right[0].has('clause_link') or not b):
                continue
            if t.has('together') and not b:
                continue
            if a and (b or t.has('is_reason','is_consequence')):
                yield left,reason
                start=i+1
                reason='cause' if t.has('is_reason') else 'result' if t.has('is_consequence') else 'seq'
            elif t.has('comma') and not a and b and not any(w.has('disjunction') for w in left):
                # A bare fronted time nominal (``That evening, …``)
                # stays in the row: construction attaches it as the
                # event's time port.  A fronted prepositional segment
                # (``Before dawn, …``/``At noon, …``) keeps the old
                # discard behaviour, which downstream temporal
                # boundary handling already accounts for.
                if any(w.has('time_hint','before','after','discourse') for w in left) \
                        and not any(w.role() for w in left):
                    pass
                elif any(w.has('time_hint','before','after','discourse') for w in left):
                    start=i+1
        if start<len(row):
            yield row[start:],reason

    def ingest(self,agent,text,turn):
        mem=agent.memory
        keys=mem.key
        for index,row in enumerate(self.lex.chunks(text)):
            if not row:
                continue
            start=f'{turn}.{index}'
            quotes=[i for i,w in enumerate(row) if w.has('quote')]
            reporter=None
            if len(quotes)>=2:
                lo,hi=quotes[:2]
                outside=row[:lo]+row[hi+1:]
                speaker=next((w for w in outside if (w.proper or w.has('person')) and
                              not w.has('say','quote','drop')),None)
                if speaker:
                    reporter=Part(speaker)
                    row=row[lo+1:hi]
            if len(row)>2 and row[0].has('neg','correction') and row[1].has('comma'):
                row=(replace(row[0],tags=frozenset({'assertion','correction'})),*row[2:])
            if not row or row[0].has('interrogative'):
                continue
            if any(t.has('irrealis') for t in row):
                # A conditional can place either side of its connective
                # under a hypothesis. Do not assert either side as actual.
                for b in agent.branches:
                    b.world.gaps+=(' '.join(t.form for t in row),)
                continue
            modal=any(t.has('modal','future') for t in row)
            if not modal and not reporter and not any(t.has('report','say','attribution','belief') for t in row) and any(t.has('cop','naming') for t in row):
                treated=[]
                for b in agent.branches:
                    w=b.world
                    w.now+=1
                    if self.identity_clause(w,row,(start,turn),keys,agent.learning):
                        treated.append(True)
                    else:
                        w.now-=1
                        treated.append(False)
                if all(treated):
                    from .reconcile import reconcile
                    for b in agent.branches:
                        reconcile(self,b.world,keys,agent.learning)
                    continue
            # Keep native composition for complete, singly scoped readings.
            # Incomplete rows use the same clock, identity namespace and facts.
            words=tuple(w.form for w in row if w.form not in mem.ignore and not w.has('comma','quote'))
            simple=not any(t.has('object_ref','person_ref','plural_ref','unknown_person',
                'unknown_object','unknown_location','neg','disjunction','clause_link','possessive',
                'correction','report','say','attribution','identity_cue','instrument') or t.genitive for t in row)
            scene_frames=self.lex.parse(row)
            if (row[0].role() or any(role.startswith('descriptor_')
                    for f in scene_frames for role,_ in f.roles) or any(p.mods and any(not m.has(
                    'attribute','color','number','comparative','time_hint') for m in p.mods)
                    for f in scene_frames for _,p in f.roles)):
                # The native chart may accept a shallow reading of a fronted
                # adjunct or nominal compound while dropping its actor. Route
                # these complete constructions through the scene integrator.
                simple=False
            is_whole=False
            if any(t.has("indefinite") for t in row) and any(t.form in agent.branches[0].world.names for t in row):
                simple=False
            if simple and not modal and not reporter and words and not any(len(v)>1 for b in agent.branches
                    for v in b.world.names.values()):
                parses=mem.chart.parse(words,limit=agent.beam)
                if len(parses)==1 and parses[0].meaning[0] in ('+','!','*','-','@','t',':','snapshot'):
                    agent._clause(words,start,turn)
                    is_whole=True
            carry={}
            previous={}
            scoped=reporter
            inherited_modal=False
            for piece,(chunk,link,relative) in enumerate(relative_clauses(self,row)):
                if not chunk:
                    continue
                hypothetical=any(t.has('modal','future') for t in chunk)
                # Strip a reporting preamble only when it introduces an
                # identifiable subordinate predicate. Reports remain scoped.
                speech=next((i for i,t in enumerate(chunk) if i and t.has('report','say','attribution','confirm')
                            and any(w.known or w.inflected for w in chunk[i+1:])
                            # ``asked X to do Y`` is a matrix event with a
                            # controlled complement, not reported speech.
                            and not any(w.has('goal_link') for w in chunk[i+1:])
                            # A determiner immediately after a communication
                            # verb introduces its object, not quoted content:
                            # ``called the last two people``.
                            and not (t.has('naming','rename','confirm') and chunk[i+1].has(
                                'drop','definite','indefinite','number'))),None)
                if speech is not None and not reporter:
                    prefix=self.lex.parts(chunk[:speech])
                    if prefix:
                        if chunk[speech].has('report','say','attribution') and not chunk[speech].has('confirm'):
                            scoped=prefix[-1]
                        chunk=chunk[speech+1:]
                        if chunk and chunk[0].has('defining'):
                            chunk=chunk[1:]
                proposals=self.lex.parse(chunk,carry=piece>0)
                # An omitted subject inherits the preceding auxiliary.
                # A new explicit subject with its own predicate ends this
                # dependency. Keep unrealized clauses out of the live world.
                independent=bool(proposals and proposals[0].head.form and
                                 proposals[0].values('subject'))
                inherited_modal=hypothetical or (inherited_modal and not independent)
                if inherited_modal:
                    for b in agent.branches:
                        b.world.gaps+=(' '.join(t.form for t in chunk),)
                    previous.clear()
                    carry.clear()
                    continue
                for j,b in enumerate(agent.branches):
                    w=b.world
                    if not is_whole or piece:
                        w.now+=1
                    key=f'{start}.{piece}'
                    proof=(key,turn) if is_whole else ('~'+key,turn)
                    if not proposals:
                        w.gaps+=(' '.join(t.form for t in chunk),)
                        continue
                    if not is_whole:
                        w.gaps+=(' '.join(t.form for t in chunk),)
                    subject=self.reference(w,reporter,'subject',proof,keys) if reporter else None
                    scope=()
                    if scoped:
                        person=self.reference(w,scoped,'subject',proof,keys)
                        scope=('report',person)
                    prior=previous.get(j)
                    active=proposals[0]
                    if link=='seq' and chunk and chunk[0].has('neg'):
                        active=replace(active,flags=active.flags|{'neg'})
                    antecedent=(prior_participant(w,scope,prior,relative)
                                if relative else carry.get(j))
                    carry[j]=self.add(w,active,proof,turn,keys,agent.learning and j==0,
                              carry=antecedent,scope=scope,speaker=subject,
                              cause=prior if link=='result' else None,
                              strict=is_whole,alternatives=proposals[1:])
                    event=f'◆{w.now}'
                    if prior and link=='cause':
                        w.record(('ι',prior,'cause',event),True,proof,scope)
                    if prior:
                        w.record(('ι',event,'precedes',prior),True,proof,scope)
                    previous[j]=event
            from .reconcile import reconcile
            for b in agent.branches:
                reconcile(self,b.world,keys,agent.learning)

