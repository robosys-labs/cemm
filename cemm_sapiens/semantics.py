"""Shared grammatical constraints on asserted and requested occurrences.

The lexical adapter supplies cues. The role graph, including unresolved
ports, is the only input to the execution layer.
"""
from dataclasses import replace
from .joint import temporal_end,dominant,first_cut,project
from .grounding import tokenize
from . import dependencies

def boundary(words):
    return temporal_end([(w.has('earliest'),w.has('latest'),w.has('drop'),
                          w.has('prep:location'),w.has('verb_particle')) for w in words])

def initial(view,q):
    if not view.language:return False
    words=tokenize(view.language,q)
    return boundary(words)[1]=='initial' and not any(w.has('clause_link','conditional',
                        'quote','modal','prep:before','prep:after') for w in words)

def anchor(view,term):
    sub=term[3] if str(term[2]).startswith('?') else term[2]
    return first_cut(sub,((c.time,dict(c.roles).values()) for c in view.claims
                      if not c.context and not c.interpretation and c.tense!='future'
                      and c.phase in ('actual','completed','result','ongoing')))

def standalone(words):
    if any(w.has('conditional','quote','modal','clause_link') for w in words):return
    heads=[i for i,w in enumerate(words) if w.has('cop')]
    if len(heads)!=1:return
    end,_=boundary(words)
    if end<=heads[0]+1:return
    tail=words[end-1]
    if not tail.has('verb_particle') or tail.has('conj','together'):return
    body=words[heads[0]+1:end-1]
    if any(w.known and w.has('form:completed','form:ongoing') for w in body):return
    if heads[0]>0 and any(not w.has('negative','neg','skip') for w in body):return
    return tail.form

def pieces(lang,words,rows):
    from .grounding import segments
    markers=[i for i,w in enumerate(words) if w.has('is_reason','is_consequence')]
    if len(markers)==1 and not any(w.has('conditional','quote','modal','communication',
                'attitude','negative','neg','goal','relative','conj') for w in words):
        j=markers[0];parts=[]
        comma=next((i for i,w in enumerate(words[j+1:],j+1)
                    if w.has('comma')),None) if j==0 else None
        ranges=((1,comma),(comma+1,len(words))) if comma is not None else (
               (0,j),(j+1,len(words)))
        for lo,hi in ranges:
            group=words[lo:hi]
            if len(group)<2:break
            local=lang.statements(' '.join(w.form.capitalize() if w.proper else w.form for w in group))
            if not local or not any(c.get('actor') for c in local[0].claims):break
            parts.append((lo,hi,local))
        if len(parts)==2:
            ops={c['op'] for _,_,local in parts for c in local[0].claims if c['op']!='state'}
            if len(ops)>=2 and not any(ops<={c['op'] for c in row.claims} for row in rows):
                return parts
    return segments(lang,words,rows)

def analyses(lang,words,rows):
    rows=dependencies.recover(lang,words,dependencies.measured(lang,words,rows))
    if not rows or any(w.has('quote','conditional','modal') for w in words):return rows
    forms=[w.form for w in words]
    lemmas=[lang.lemma(n) for n in forms]
    model=lang.scene.lex.data.get('semantic_compositions',{})
    proxy=model.get('accompaniment_projection',{}).get('operator')
    wrapper=model.get('purpose_wrapper',{})
    mode=standalone(words)
    candidates=[];supports=[]
    # Candidate head positions are derived from morphology independently of the parse.
    heads={i for i,w in enumerate(words) if w.known and w.has('form:completed','form:ongoing')
           and not w.has('aux','cop') and not (i and words[i-1].has('drop'))}
    for row in rows:
        claims=[dict(x) for x in row.claims]
        # Proper names embedded as patients may govern a second clause.
        shared={c.get('actor') for c in claims}&{c.get('item') for c in claims}
        names={w.form for w in words[1:] if w.proper and w.form in shared
               and not w.has('subject_ref','object_ref','drop','poss_ref')}
        for c in claims:
            for p in ('actor','item'):
                if c.get(p) in names:c['_proper_roles']=(c.get('_proper_roles','')+' '+p).strip()
        support=set()
        # Use independently attested multiword nominals before allowing an
        # interior conjunction to introduce another event.
        for c in list(claims):
            if c not in claims or c['op'] not in lemmas or not c.get('item'):continue
            start=lemmas.index(c['op'])+1
            if start>=len(forms) or c['item']!=forms[start]:continue
            for stop in range(len(forms),start+2,-1):
                if not any(w.has('conj') for w in words[start:stop]):continue
                if not lang.lexicon.classes('-'.join(forms[start:stop])):continue
                c['item']=' '.join(forms[start:stop])
                claims=[x for x in claims if x is c or x['op'] not in lemmas[start:stop]
                        or lemmas.count(x['op'])!=1 or x.get('actor')!=c.get('actor')]
                support.add(('phrase',stop-1))
                break
        for c in list(claims):
            op=c['op']
            if mode and c.get('actor') and any(w.has('cop') and lemmas[i]==op for i,w in enumerate(words)):
                if not any(c.get(k) for k in ('attribute','item','location','value')):c['mode']=mode
            if op not in lemmas:
                # Instrumental use does not license a second transport action.
                if op==proxy and c.get('item') and any(
                        p.get('instrument')==c['item'] and p.get('actor')==c.get('actor')
                        and p.get('item') and lang.has(p['op'],'move_item') for p in claims):
                    claims.remove(c)
                if op==wrapper.get('operator') and c.get('purpose') in lemmas:
                    j=lemmas.index(c['purpose'])
                    if j>=2 and words[j-1].has('goal_link') and lemmas[j-2] in wrapper.get('actualizers',()):
                        parent=next((a for a in claims if a['op']==lemmas[j-2] and
                                     a.get('actor')==c.get('actor')),None)
                        if parent is not None:
                            parent['purpose']=c['purpose']
                            claims.remove(c)
                continue
            if lemmas.count(op)!=1:continue
            i=lemmas.index(op)
            if i in heads and c.get('actor'):support.add(('governor',i))
            if c.get('sign')==-1 and any(w.has('negative','neg') for w in words):
                support.add(('negative',i))
            # Fronted time complements retain their own port and cannot consume the subject.
            if i>=3 and (words[0].role() or words[0].has('quantifier')) and words[1].has('time','time_hint') and not words[1].known:
                if not c.get('actor') and words[i-1].has('subject_ref'):c['actor']=forms[i-1]
                if c.get('actor') and not any(w.known for w in words[2:i]):
                    c.setdefault('time',forms[1] if words[0].role()
                                 else forms[0]+' '+forms[1])
            # Plural compound heads under a shared quantifier. An entity
            # modifier cannot take the role of its entire measured phrase.
            item=c.get('item');result=c.get('result')
            if item and c.get('_unattached') and forms.count(item)==1:
                # A trailing prepositional complement of the item noun
                # (``a book about whales``) is a topic port on that
                # nominal, not a detached fragment to discard.
                attached=[]
                item_at=forms.index(item)
                for label in c['_unattached']:
                    parts=str(label).split()
                    if len(parts)<2:continue
                    prep_at=next((j for j,w in enumerate(words)
                                  if w.form==parts[0] and j>item_at),None)
                    complement_word=next((w for w in words if w.form==parts[-1]),None)
                    if (prep_at is not None and prep_at==item_at+1
                            and not words[prep_at].known
                            and not words[prep_at].tags
                            and not words[prep_at].proper
                            and complement_word is not None
                            and not complement_word.has('time','time_hint')):
                        c.setdefault('item/topic',' '.join(parts[1:]))
                        c['item/link']=parts[0]
                        attached.append(label)
                if attached:
                    c['_unattached']=tuple(n for n in c['_unattached'] if n not in attached)
                    support.add(('topic',item_at))
            if item and c.get('_unattached') and forms.count(item)==1:
                from .joint import argument_extent
                h=forms.index(item)
                detached={j for j,w in enumerate(words) if w.form in c['_unattached'] and
                          not w.known and not w.role() and w.form not in lang.scene.lex.data.get('frequency',{}) and not w.has('skip','quote','comma','drop')}
                occupied={j for j,n in enumerate(forms) if n in
                          {v for a in claims for k,v in a.items() if not k.startswith('_') and isinstance(v,str)}}
                end=argument_extent(h,occupied,detached,h>i and words[h].has('thing','food','noun_like'))
                if end!=h:
                    c['item/modifier']=item;c['item']=forms[end]
                    c['_unattached']=tuple(n for n in c['_unattached'] if n!=forms[end])
                    support.add(('phrase',end))
            if item and result and c.get('amount') and result in forms and item in forms:
                j=forms.index(result)
                if j>i+1 and forms[j-1]==item and not words[j].known and not words[j].has(
                    'attribute','color','person','number','verb_particle') and not words[j].role():
                    c['item']=result;c['item/modifier']=item;c.pop('result')
                    support.add(('phrase',j))
            # A particle immediately followed by the only patient in a
            # transitive construction has no independent spatial landmark
            # if the noun is demonstrably wearable.
            if (not c.get('item') and c.get('location') and i+2<len(words) and
                words[i+1].has('verb_particle') and words[i].has('move_item')):
                label=c['location'].split()[-1]
                parts={label}
                if any(w.has('poss_ref') for w in words[i+2:]):
                    parts.update(label[j:] for j in range(2,len(label)-2))
                if any('clothing' in lang.lexicon.classes(s) for s in parts):
                    c['item']=c.pop('location');c['particle']=words[i+1].form
                    if 'location/owner' in c:
                        c['item/owner']=c.pop('location/owner')
                    c.pop('relation',None)
        if claims:
            candidates.append(replace(row,claims=tuple(claims)))
            supports.append(support)
    if not candidates:return rows
    if mode and all(len(r.claims)==1 for r in candidates):
        claims=[r.claims[0] for r in candidates]
        keys=set().union(*(c.keys() for c in claims))
        if ('mode' in keys and keys<={'actor','op','mode','sign','_tense','_definite_roles','_proper_roles'}
            and len({(c['op'],c.get('actor'),c.get('sign',1),c.get('mode')) for c in claims})==1
            and all(len({c[k] for c in claims if k in c})==1 for k in keys)):
            return (replace(candidates[0],claims=({k:v for c in claims for k,v in c.items()},),
                            sources=tuple(dict.fromkeys(s for r in candidates for s in r.sources)),
                            confidence=1.),)
    licensed=any(tag=='phrase' and any(w.has('conj') for w in words[:end])
                 for support in supports for tag,end in support)
    if licensed or not any(w.has('clause_link') for w in words):
        keep=set(dominant(supports))
        # Token-coverage dominance must never discard the beam's
        # own best reading: a rival covering more surface tokens
        # can out-support the preferred parse (``was awakened by
        # a Mouse running...``: run covers more tokens than the
        # awakene reading the beam ranked first).  Productive
        # reconstructions (``_surface_operator`` claims: bare
        # infinitive frames like ``paint`` in ``liked to paint``)
        # stay subject to dominance, since their governing modal
        # context lives in the rival reading that dominates them.
        _top=max(range(len(candidates)),
                 key=lambda i:candidates[i].confidence)
        if candidates[_top].claims and not all(
                '_surface_operator' in c for c in candidates[_top].claims):
            keep.add(_top)
        keep=tuple(sorted(keep))
    else:
        keep=range(len(candidates))
    total=sum(candidates[i].confidence for i in keep)
    if not total:return rows
    return tuple(replace(candidates[i],confidence=candidates[i].confidence/total) for i in keep)

def refine(view,words,data):
    dependencies.enrich(view,words,data)
    bind_frequency(view.language,words,data)
    # Modal scope belongs to its governing predicate even when the
    # construction discarded the auxiliary while aligning its arguments.
    if '_alignment' in data and data.get('phase','actual')=='actual':
        h=data['_alignment'][2]
        if h is not None and h>0:
            before=h-1
            while before>0 and words[before].has('skip','negative','neg','aux'):before-=1
            if before>0 and words[before].has('modal') and not words[before-1].has('drop'):
                data['phase']='intended' if words[before].has('future') else 'hypothetical'
    if data.get('actor') and view.language.has(data['actor'],'object_ref') and (
            data.get('attribute') or data.get('relation')=='attribute') and any(
            w.has('context_link') for w in words):
        # A setting and a participant are distinct unresolved referents.
        data['_setting_ambiguous']=True
    if data.get('item') and data.get('particle') and not data.get('location'):
        heads=[w for w in words if view.language.lemma(w.form)==data['op'] and w.has('direct_state')]
        if len(heads)==1 and not heads[0].has('cop'):data['_mode_change']=True

def effect(view,c,roles):
    explicit='mode' in roles
    if not explicit and c.uid not in view.mode_changes:return
    value=project(roles.get('actor' if explicit else 'item'),roles.get('mode' if explicit else 'particle'),
                  explicit or c.sign>0,c.phase in ('completed','actual','result') and c.tense!='future',
                  not c.interpretation and not c.missing_roles)
    if value:view._write('mode',*value,c)

def source_clause(text,words):
    from .accounting import norm
    from .obligations import inventory
    src=inventory(text)['units']
    target=[f for w in words for f in w.form.split() if not w.has('comma')]
    if not target:return
    actual=[norm(x['surface']) for x in src]
    hits=[i for i in range(len(src)) if actual[i:i+len(target)]==target]
    if len(hits)!=1:return
    i=hits[0]
    return text[src[i]['start']:src[i+len(target)-1]['end']]

def validate_transition(view,c):
    """Read each guard against the prefix of the world preceding this event.
    Preserve an explicit conflicting report, but never infer its effects."""
    from .joint import Option,consensus,frontier
    from .discourse_joint import agrees
    ports=dict(c.roles)
    domains={p:[Option(p,x)] for p,x in c.roles}
    references=getattr(view,'participant_domains',{}).get(c.uid)
    if references:
        forms,pool,selectors=references
        for p in selectors:
            domains[p]=[Option(p,o.ident,o.evidence) for o in pool.get(p,())
                        if agrees(view,forms[p],o.ident)]
    rows=view.k.reconcile(c.op,domains,time=c.time)
    view.readings[c.uid]=rows
    agreed=consensus(rows)
    if not agreed:
        reason='opposed' if rows and all(r.opposed for r in rows) else 'pending'
        view.blocked.append((c.uid,'transition',reason))
        return c,False
    if references:
        support=tuple(dict.fromkeys((*c.proof,*(e for r in frontier(rows) for e in r.evidence))))
        c=replace(c,roles=agreed,proof=support)
    return c,True

def inverse(view,text):
    """Reconstruct a missing argument by unification with intact occurrences.
    The original lexical role and all expressed restrictions survive lowering.
    """
    from .joint import Obligation
    from .discourse_joint import agrees
    from .grounding import instrument_request
    lang=view.language
    if not lang:return
    words=tokenize(lang,text)
    if not words or any(w.has('quote','conditional','modal') for w in words):return
    mode=standalone(words)
    rows=lang.questions(text)
    if mode and words[0].has('cop'):
        for r in rows:
            fields=dict(r.roles)
            if r.requested!='truth' or not fields.get('actor'):continue
            names=tuple(view.resolve(fields['actor'],False))
            for value in view.resolve(mode,False) or ('@value:'+mode,):
                yield Obligation('mode',value,(('actor',names),),r.source,'state',
                                 fields.get('sign')==-1 or any(w.has('negative','neg') for w in words))
        return
    if (not words[0].has('interrogative') or any(w.has('clause_link','negative','neg',
                'context_link','prep:after','prep:before') for w in words[1:])):return
    surface=[w.form for w in words]
    roots=[lang.lemma(s) for s in surface]
    facts={};fact_claims={}
    for c in view.claims:
        if not c.context and c.sign>0 and c.phase in ('actual','completed','result','ongoing'):
            facts.setdefault(c.op,[]).append(dict(c.roles))
            fact_claims.setdefault(c.op,[]).append(c)
    heads=[i for i,w in enumerate(words) if i and roots[i] in facts and
           not w.has('aux','cop','verb_particle','interrogative') and not words[i-1].has('drop')]
    aux=next((i for i,w in enumerate(words) if w.has('aux') and not w.has('cop')),None)
    tail=words[-1]
    use=instrument_request(lang,words)
    def phrase(group):
        return ' '.join(w.form for w in group if not w.has('drop','skip','interrogative'))
    # Result-state verbs are reconstructed against the fluent they actually
    # produced.  Requiring the question side to invent a second event-role
    # grammar recreates the old statement/question seam and makes a perfectly
    # stored attribute fail proof replay.
    direct=[]
    # ``direct_state`` also labels static copular/name vocabulary.  Only a
    # learned transition paradigm licenses event-to-result inversion; using
    # the broader tag made an ordinary description bypass its modifiers and
    # masquerade as a resultative question.
    from .grounding import resultative_transition
    if any(resultative_transition(lang,w) for w in words[1:]):
        for r in rows:
            fields=dict(r.roles)
            if r.requested!='object' or not fields.get('actor'):continue
            target=set(view.resolve(str(fields['actor']),False))
            if not target:continue
            op=lang.lemma(r.operator)
            events={c.uid for c in view.claims if c.op==op and not c.context and
                    c.sign>0 and c.phase in ('actual','completed','result','ongoing')}
            for state in view.k.states:
                if (state.derived_from in events and state.value in target and
                        state.polarity>0):
                    direct.append(Obligation(state.relation,'?answer',
                        (('value',(state.value,)),),r.source,'state_inverse'))
    if direct:
        yield from tuple(dict.fromkeys(direct))
        return
    addressed=tuple(dict.fromkeys(req for r in rows for req in dependencies.inverse(view,words,r)))
    if addressed:
        yield from addressed
        return
    for r in rows:
        if r.requested not in ('object','location','person','time','number'):continue
        raw=dict(r.roles)
        if raw.get('speaker') or raw.get('context') or raw.get('sign')==-1:continue
        op=lang.lemma(r.operator)
        if op not in facts:
            # The question operator may be a paraphrase of the represented
            # one (``What was the fort made of?`` asked of a ``build``
            # occurrence).  Resolve only through a unique curriculum
            # equivalence witness so the obligation keeps the real
            # operator and proof coverage audits the same structure.
            groups=lang.lexicon.groups
            root=lang.lexicon.lemma.get(op,op)
            equivalent={str(x).casefold() for x in groups.get(root,())}
            equivalent|={str(x).casefold() for x in groups.get(op,())}
            witnessed=[m for m in sorted(facts) if str(m).casefold() in equivalent]
            if len(witnessed)==1:op=witnessed[0]
        fields={p:n for p,n in raw.items() if p not in ('phase','sign','relation','answer_role')}
        slots=set();mandatory=False;phase='';shape='scalar'
        if op not in facts and fields.get('actor') and not use and not raw.get('phase'):
            yield from converse(view,r,op,fields,words)
        if (op in facts and tail.role()=='location' and r.requested=='object'
                and fields.get('actor') and not fields.get('item') and
                not fields.get('location') and not tail.has('verb_particle') and
                any('location' in f for f in facts[op])):
            fields['relation']=tail.form
            slots={'location'};shape='entity';mandatory=True
        if (op=='activity_query' and r.requested=='object' and fields.get('actor')
               and len(heads)==1 and words[heads[0]].has('form:ongoing')):
            op=roots[heads[0]];slots={'item'};mandatory=True;phase='ongoing'
        elif use and r.requested=='object':
            op,fields=use
            slots.add('instrument')
        elif (len(heads)==1 and aux and heads[0]>aux and r.requested in ('time','location')
              and (op!=roots[heads[0]] or not fields.get('item')) and
              not any(w.role() and not w.has('verb_particle') for w in words[heads[0]+1:])):
            j=heads[0];op=roots[j]
            actor=phrase(words[aux+1:j]);item=phrase([w for w in words[j+1:] if not w.has('verb_particle')])
            if not actor or not item:continue
            fields={'actor':actor,'item':item}
            if tail.has('verb_particle'):
                matches={str(view.display(p['relation'])) for p in facts[op] if 'relation' in p and
                         str(view.display(p['relation'])).split()[:1]==[tail.form]}
                if len(matches)==1:fields['relation']=next(iter(matches))
                else:fields['particle']=tail.form
            slots={'time'} if r.requested=='time' else {'location','to'}
        elif (r.requested=='number' and op in facts and aux and not boundary(words)[1] and fields.get('actor') and
                fields.get('location') and raw.get('relation') and not fields.get('item') and
                any(w.has('quantity') for w in words[:aux]) and aux==3 and not words[2].has('time')):
            fields.update(item=words[2].form,relation=raw['relation'])
            slots={'amount'};mandatory=True
        elif r.requested=='number' and op in facts and any('actor/group' in p for p in facts[op]):
            if roots[-1]!=op or len(words)<3:continue
            fields={'actor/group':surface[-2]};slots.add('amount')
        elif (r.requested=='person' and len(heads)==1 and words[heads[0]].has('form:ongoing')
                and heads[0]==2 and words[1].has('cop') and not any(w.role() for w in words[3:])):
            op=roots[heads[0]];patient=phrase(words[3:])
            if not patient:continue
            fields={'item':patient};slots.add('actor');phase='ongoing'
        elif op not in facts:continue
        elif (r.requested=='object' and tail.role() and not tail.has('verb_particle','agentive')
              and (raw.get('phase')=='completed' or any(w.has('cop') for w in words))
              and fields.get('item') and not fields.get('actor')):
            mandatory=True
            slots.add({'target':'to'}.get(tail.role(),tail.role()))
            for ports in facts[op]:
                marker=str(view.display(ports.get('relation'))).casefold()
                if marker.split()[-1:]==[tail.form]:
                    for term in tokenize(lang,marker):
                        if term.role():slots.add(term.role())
                if tail.has('attach') and 'origin' in ports:
                    label=str(view.display(ports['origin'])).split()[-1]
                    if 'material' in lang.lexicon.classes(label):slots.add('origin')
        elif (r.requested in ('object','person') and not fields.get('actor') and
                len(words)>1 and roots[1]==op and not words[1].has('cop','aux') and
                (fields.get('location') or fields.get('purpose'))):
            if raw.get('relation') and fields.get('location'):fields['relation']=raw['relation']
            slots={'actor'}
        elif (r.requested=='object' and fields.get('actor') and not fields.get('item')
              and raw.get('relation') and (fields.get('time') or fields.get('location'))):
            fields['relation']=raw['relation'];slots={'item'}
        elif (r.requested=='location' and fields.get('item') and fields.get('actor')
              and lang.has(op,'motion','move_item') and not raw.get('relation')):
            slots={'location','to'}
        elif (r.requested=='object' and fields.get('item') and fields.get('actor') and
                lang.has(op,'give','pass') and not fields.get('to') and not tail.role()):
            fields['to']=fields.pop('item')
            # The nominal and its possessive are one constituent.  When the
            # dative alternation moves that nominal from the provisional
            # patient port to the recipient port, move its owner constraint
            # with it instead of silently asking who owns the unknown gift.
            if 'item/owner' in fields:
                fields['to/owner']=fields.pop('item/owner')
            slots={'item'}
        elif (r.requested in ('object','person','location') and fields.get('actor')
                and lang.has(fields['actor'],'person_ref','plural_ref') and op in facts
                and not raw.get('relation') and not raw.get('phase')):
            if r.requested=='location':slots={'location','to'}
            elif not fields.get('item'):
                slots={'item'}
                if tail.has('verb_particle'):fields['particle']=tail.form
        if not slots or op not in facts:continue
        fixed=[];references=[]
        for p,n in fields.items():
            ids=tuple(view.resolve(str(n),False))
            if lang.has(str(n),'person_ref','plural_ref','object_ref','poss_ref'):
                candidates=[]
                for claim in fact_claims[op]:
                    roles=dict(claim.roles)
                    if p not in roles:continue
                    domain=view.identity_domains.get(claim.uid,{}).get(
                        p,view.k.binding_options(roles[p]) or ((roles[p],1.),))
                    candidates.extend(x for x,_ in domain if agrees(view,n,x))
                ids=tuple(dict.fromkeys(candidates))
                references.append((p,str(n),ids))
            fixed.append((p,ids))
        valid=False
        for port in sorted(slots):
            request=Obligation(op,port,tuple(fixed),r.source,phase=phase,shape=shape,
                               references=tuple(references))
            if any(request.witness(f) for f in facts[op]):
                valid=True;yield request
        if mandatory and not valid:yield Obligation(op,'',tuple(fixed),r.source)

def plans(view,requests):
    from .questions import _event,_state
    from itertools import product
    for req in requests:
        if not req.port:continue
        if req.kind=='state_inverse':
            for value in dict(req.fixed).get('value',()):
                yield _state(req.operator,'?answer',value,lesson=req.source)
            continue
        if req.kind=='state':
            for x in dict(req.fixed)['actor']:
                yield _state(req.operator,x,req.port,select=x,polar=True,negate=req.denied,lesson=req.source)
            continue
        reference={p:(surface,options) for p,surface,options in req.references}
        closed=tuple((p,options) for p,options in req.fixed if p not in reference)
        choices=tuple(tuple((p,x) for x in options) for p,options in closed)
        for roles in product(*choices) if choices else ((),):
            mapping=dict(roles)
            if any(mapping.get(k) not in options for k,options in closed):continue
            def compatible(c):
                observed=dict(c.roles)
                if c.op!=req.operator or c.context or req.port not in observed:return False
                if any(observed.get(k)!=v for k,v in roles):return False
                domains=view.identity_domains.get(c.uid,{})
                return all(set(options)&{x for x,_ in domains.get(
                    p,view.k.binding_options(observed.get(p)) or ((observed.get(p),1.),))}
                    for p,(_,options) in reference.items() if p in observed)
            if not any(compatible(c) for c in view.claims):continue
            variables={p:f'?query_{p.replace("/","_")}' for p in reference}
            event_roles={**mapping,**variables,req.port:'?answer'}
            descriptions=tuple(('denotes',variables[p],surface,*options)
                               for p,(surface,options) in reference.items())
            if req.phase:
                from .nucleus import QueryPlan
                from .questions import Request
                terms=(('frame','?event',req.operator),('phase','?event',req.phase),
                       *(('frame_role','?event',p,x) for p,x in event_roles.items()),
                       *descriptions)
                yield Request(QueryPlan(('?answer',),terms),lesson=req.source)
            else:
                branch=_event(req.operator,event_roles,lesson=req.source)
                terms=(*branch.plan.constraints,*descriptions)
                if req.uid:terms=(*terms,('compute','equal','?event',req.uid,True))
                yield replace(branch,plan=replace(branch.plan,constraints=terms,answer_shape=req.shape))

def nominal_span(view,event,head,dependent):
    text=view._text.get(event.identity.partition('.')[0],'')
    if not text or not view.language:return
    terms=tokenize(view.language,text)
    starts=[i for i,w in enumerate(terms) if w.form==str(view.display(head)).casefold()]
    ends=[i for i,w in enumerate(terms) if w.form==str(view.display(dependent)).casefold()]
    if len(starts)!=1 or len(ends)!=1:return
    a,b=starts[0],ends[0]
    if a+1<b and terms[a+1].has('prep:possessor') and all(
           w.has('attribute','color','drop') for w in terms[a+2:b]):
        return source_clause(text,terms[a:b+1])

def bind_frequency(lang,words,data):
    from .cardinality import repetition
    repetition(lang,words,data)

def universal(view,words):
    """The quantified NP must actually be the object of the predicate."""
    for i,w in enumerate(words):
        if not w.has('all'):continue
        j=next((j for j in range(i+1,len(words)) if not words[j].has('drop')),None)
        if j is not None and any(view.language.lemma(t.form) in {c.op for c in view.claims}
                                 for t in words[:i]):
            return tuple(view.resolve(words[j].form,False))
    return None

def quantify(view,terms,units):
    from .cardinality import Measure,domain,extent_terms
    from .constraints import factual
    slots={x[2]:x[3] for x in terms if x[0]=='role' and x[1]=='?event'}
    unit=slots.get('item')
    if unit not in units:return
    ops={x[2] for x in terms if x[:2]==('event','?event')}
    observed=[];matches=[]
    for c in view.claims:
        if not factual(c):continue
        roles=dict(c.roles)
        if roles.get('item')!=unit:continue
        amount=view.k.scalars.get(roles.get('amount'))
        align=view.alignments.get(c.uid)
        sub=False
        if align:
            _,forms,h=align
            lang=view.language
            sub=any(lang.scalar(forms[i])==amount and amount is not None and
                    lang.has(forms[i+1],'prep:possessor') and lang.has(forms[i+2],'plural_ref')
                    for i in range(h+1,len(forms)-2))
        m=Measure(c.uid,unit,amount,c.time,not sub)
        observed.append(m)
        if c.op in ops and all(v==roles.get(p) for p,v in slots.items()):matches.append(m)
    if len(matches)!=1:return
    part=matches[0]
    total=domain(part,observed)
    if total:return extent_terms(part.uid,total,unit)

def converse(view,row,op,fields,words):
    """A converse requires an executed effect, not simply matching words."""
    from .joint import invert,Obligation
    from .constraints import factual
    if row.requested=='person' and words[-1].role()=='origin':port='origin'
    elif row.requested in ('location','time'):port=row.requested
    elif row.requested=='object':port='item'
    else:return
    if port in fields or set(fields)-{'actor','item','origin','location','time'}:return
    if any(w.has('relative','quantifier','conditional','modal','negative') for w in words[1:]):return
    outcomes={(rel,x,y,uid) for uid,rel,x,y,t,sign,refs in view.transitions if sign>0}
    for spec in view.language.scene.lex.data.get('converses',()):
        if op not in spec['to']:continue
        for c in view.claims:
            if c.op not in spec['from'] or not factual(c):continue
            roles=dict(c.roles)
            lens=invert(outcomes,roles,spec['relation'],*spec['inverse'],*spec['direct'],c.uid)
            if not lens:continue
            fixed=tuple((lens.get(p,p),tuple(view.resolve(raw,False))) for p,raw in fields.items())
            req=Obligation(c.op,lens.get(port,port),fixed,row.source,uid=c.uid)
            if req.witness(roles):yield req
