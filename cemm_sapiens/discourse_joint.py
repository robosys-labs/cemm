"""Participant domains. Evidence belongs to the occurrence that supplies it.
Grammar adapters below only use learned word features and event roles.
"""
from dataclasses import dataclass,replace
from itertools import product

@dataclass(frozen=True,slots=True)
class Candidate:
    ident:str
    incident:str
    rank:int=0
    human:bool=False
    animate:bool=False
    plural:bool=False
    gender:frozenset=frozenset()
    origin:str=''
    evidence:tuple=()
    prospective:bool=False
    fit:int=0

def unify(domain,person,plural,genders,descriptions=None):
    """Only affirmative, factual type descriptions can narrow a domain.
    Preserve the input even if two later sources conflict."""
    compatible={}
    for c in domain:
        if plural is not None and c.plural!=plural:continue
        facts=(descriptions or {}).get(c.ident,())
        known=c.gender.union(*(g for g,_ in facts))
        if len(known)>1:known=frozenset()
        if genders and known and known.isdisjoint(genders):continue
        if person is True and not (c.human or c.animate or known):continue
        if person is False and plural is False and (c.human or known):continue
        compatible.setdefault(c.ident,replace(c,gender=known))
    return tuple(compatible.values())

def assignment(domains,*,distinct=(),reflexive=(),limit=256):
    """Simultaneous choices. Reject impossible person-role combinations
    before focus resolution. A tied solution stays a set of live choices."""
    n=1
    for d in domains.values():n*=len(d)
    if not n or n>limit:return ()
    rows=[]
    for values in product(*domains.values()):
        r=dict(zip(domains,values))
        if any(r[a].ident==r[b].ident for a,b in distinct):continue
        if any(r[a].ident!=r[b].ident for a,b in reflexive):continue
        rows.append(r)
    if not rows:return ()
    # Preserve all non-dominated solutions across roles.
    def priority(c):
        return (c.fit,c.rank,not c.human,not bool(c.gender),c.prospective)
    def better(a,b):
        return all(priority(a[p])<=priority(b[p]) for p in a) and any(
               priority(a[p])<priority(b[p]) for p in a)
    return tuple(row for row in rows if not any(better(other,row) for other in rows))

def container_target(edges,*,portable):
    """A contained substance can travel with its holder. A transport
    inference is justified only with one matching, portable host."""
    hosts={x for x,contains,container,substance in edges if contains and container and substance}
    return next(iter(hosts)) if portable and len(hosts)==1 else None

def subgroup(quantity,groups):
    """Resolve a partitive's whole. Do not assert identity of part and whole."""
    fits={x for x,n in groups if n is not None and 0<quantity<=n}
    return next(iter(fits)) if len(fits)==1 else None

_PARTICIPANTS=('actor','to','item','location','origin','instrument','companion')
_GENDER={'male','female'}

def _traits(view,ident):
    entity=view.k.entities.get(ident)
    label=str(view.display(ident))
    if not label.split() or not entity:return None
    if 'event' in entity.types:return None
    word=label.split()[-1].casefold()
    tags=view.language.tags(word)
    _proper=view.language.lexicon.proper_surface(label)
    human=bool('person' in entity.types or 'person' in tags or (
             _proper and not tags & {'thing','animate','place','food','container'}))
    plural=ident in view.k.collections or ('partitive' not in entity.types and
            not _proper and len(view.language.lexicon.variants(word))>1)
    if any(view.language.has(w,'plural_ref') for w in label.casefold().split()):
        plural=True;human=False
    return Candidate(ident,'',human=human,animate='animate' in tags,
                     plural=plural,gender=frozenset(tags&_GENDER))

def _descriptions(view):
    # A later kind/identity statement can constrain an older mention. A
    # speculative reading, quotation or denial must not leak across worlds.
    facts={};identity=[]
    for c in view.claims:
        if (c.context or c.op!='state' or c.interpretation or c.sign<0 or
                c.phase not in ('actual','completed') or c.tense=='future'):continue
        fields=dict(c.roles);x=fields.get('actor');y=fields.get('value')
        if x not in view.k.entities or not y:continue
        rel=view.display(fields.get('relation'))
        if rel not in ('kind','identity'):continue
        # Class values can be homonymous entities from separate
        # declarations. Use only features shared by every reading.
        items=[_traits(view,i) for i,_ in view.k.binding_options(y)]
        if items and all(items):
            gender=frozenset.intersection(*(item.gender for item in items))
            if gender:facts.setdefault(x,[]).append((gender,c.proof))
        if rel=='identity' and y in view.k.entities:identity.append((x,y,c.proof))
    for a,b,proof in identity:
        for g,support in tuple(facts.get(a,())):
            if not any(old==g for old,_ in facts.get(b,())):
                facts.setdefault(b,[]).append((g,(*proof,*support)))
    return facts

def _request(lang,form):
    tags=lang.tags(str(form).casefold())
    if tags & {'first_person'}:return
    if 'poss_ref' in tags:
        # Gendered possessives select a person.  An unmarked possessive may
        # be singular, plural, animate or inanimate, so number/animacy remain
        # open instead of being forced into the object-pronoun class.
        return (True,False,tags&_GENDER) if tags&_GENDER else (None,None,set())
    if 'person_ref' in tags and tags&_GENDER:return (True,False,tags&_GENDER)
    if 'plural_ref' in tags:return (False,True,set())
    if 'object_ref' in tags:return (False,False,set())

def agrees(view,raw,ident):
    if not view.language:return False
    selector=_request(view.language,raw)
    if not selector:return False
    options=[_traits(view,x) for x,_ in view.k.binding_options(ident)]
    return bool(unify([o for o in options if o],*selector,_descriptions(view)))

def _beneficiary(view,uid,role):
    """The grammar can project both a purpose and an actual recipient
    onto one port. Recover the source relation for discourse focus. No
    inference about actual custody follows from a purpose alone.
    """
    if role!='to' or uid not in view.alignments:return False
    anchors,forms,head=view.alignments[uid]
    spans=[a.start for a in anchors if a.path==role]
    if len(spans)!=1:return False
    for form in reversed(forms[head+1:spans[0]]):
        marker=view.language.lexicon.word(form)
        if marker.has('drop','possessive','attribute') and not marker.role():continue
        return marker.has('prep:purpose') and not marker.has('prep:target')
    return False

def _pool(view,exclude='',head=None):
    people=[];seen=set();rank=-1;last=None
    _heads=getattr(view,'source_heads',{})
    if head is None and exclude:head=_heads.get(exclude)
    _record=exclude.split('.')[0] if exclude else None
    live={c.uid for c in view.last[-16:]}
    scope=tuple(c for c in view.claims[-16:] if c.uid in live or
                (c.phase not in ('actual','completed') and
                 any(accessible(view,c,p) for p,_ in c.roles)))
    for c in reversed(scope):
        if c.uid==exclude or c.context:continue
        # Rival claims of the very predicate occurrence being built
        # are alternative parses of one event, not prior discourse:
        # their participants must not enter this claim's antecedent
        # pool (same record, same source head).
        if (head is not None and _record
                and c.uid.partition('.')[0]==_record
                and _heads.get(c.uid)==head):continue
        # A negated occurrence still introduces its participants as
        # discourse referents (the subject of a denied event can be
        # picked up again); only the event itself stays denied.
        factual=c.phase in ('actual','completed')
        if not factual and not any(accessible(view,c,p) for p,_ in c.roles):continue
        if c.op!=last:rank+=1
        last=c.op
        fields=dict(c.roles)
        alternatives=[]
        if c.interpretation:
            # A referent can be present in every world even if the
            # propositions about it belong to different parses.
            prefix=c.interpretation.rsplit(':',1)[0]
            worlds={}
            for other in view.claims:
                if other.interpretation.rsplit(':',1)[0]==prefix:
                    worlds.setdefault(other.interpretation,set()).update(other.roles)
            alternatives=list(worlds.values())
        for p in (*_PARTICIPANTS,*(p for p in fields if p.endswith('/owner'))):
            x=fields.get(p)
            if not x or any((p,x) not in world for world in alternatives):continue
            # Modal events do not enter discourse focus as facts.  Their
            # explicitly licensed nominal referents may still do so (for
            # example, ``her gloves`` in ``might wash her gloves``).
            if not factual and not accessible(view,c,p):continue
            if p in ('to','location') and view._has(c.op,'travel'):continue
            if p=='item' and view._has(c.op,'cop','naming'):continue
            for ident,_ in view.k.binding_options(x):
                if ident in seen:continue
                obj=_traits(view,ident)
                if not obj:continue
            # Candidate generation is role-neutral.  ``to`` can denote a
            # person, place, or container; the referring expression and the
            # executable role constraints decide which reading survives.
                seen.add(ident)
                # A scalar-headed referent (a quantity word parsed as a
                # participant) is never a plausible subject antecedent
                # while any entity candidate remains: demote its rank.
                _head=str(view.display(ident)).casefold().split()
                _scalars=getattr(view.language.lexicon,'data',{}).get('scalar_values',{}) if view.language else {}
                _crank=rank+(3 if _head and (_head[-1] in _scalars
                        or view.language.lexicon.word(_head[-1]).has('number')) else 0)
                people.append(replace(obj,incident=c.uid,rank=_crank,origin=p,
                                      prospective=_beneficiary(view,c.uid,p),evidence=c.proof))
    return tuple(people)

def _role_domain(view,role,data,pool,selector=None):
    """Rank referents by evidence for the role they would occupy.

    Recency is meaningful only after selectional and relational evidence.  In
    particular, a source/destination pronoun can denote a container that was
    linked to the current patient even when the patient itself was mentioned
    more recently.  Tied evidence remains a live domain for joint resolution.
    """
    # Recipient ``to`` and spatial ``to`` share a surface port.  Person
    # agreement is stronger evidence for the former, so spatial compatibility
    # applies only to an explicitly non-person reference.
    if role not in ('origin','location','to') or not selector or selector[0] is not False:
        return pool
    patients=set(view.resolve(str(data.get('item','')),False))
    incidents={c.uid:c for c in view.claims}
    ranked=[]
    for candidate in pool:
        label=str(view.display(candidate.ident)).casefold().split()
        tags=set().union(*(view.language.tags(word) for word in label)) if label else set()
        classes=set().union(*(view.language.lexicon.classes(word) for word in label)) if label else set()
        incident=incidents.get(candidate.incident)
        fields=dict(incident.roles) if incident else {}
        coargument=bool(patients and candidate.ident not in patients and
                        patients.intersection(fields.values()) and
                        candidate.ident in fields.values())
        typed=bool(tags&{'place','container','location_ref'} or
                   classes&{'building','furniture','place','container'})
        spatial=candidate.origin in ('origin','location','to')
        fit=0 if coargument else 1 if typed else 2 if spatial else 3
        ranked.append(replace(candidate,fit=fit))
    return tuple(ranked)

def _consequence_subject(view,r,data,uid):
    """Bind a result-clause subject to the causal event's affected role.

    The lexical memory identifies the consequence boundary and state-like
    predicate.  Participant agreement then chooses among the immediately
    preceding event's patient, recipient, landmark and actor.  If a tier is
    ambiguous, its alternatives remain a native mention rather than becoming
    an irreversible centering guess.
    """
    raw=str(data.get('actor','')).casefold()
    selector=_request(view.language,raw) if raw else None
    start=int(data.get('_segment',0) or 0)
    if not selector or start<=0 or not view.last:return
    from .grounding import tokenize
    words=tokenize(view.language,r.data.get('text',''))
    if not any(w.has('is_consequence') for w in words[:start]):return
    op=str(data.get('op',''))
    if not view.language.has(op,'state','direct_state','stable','remain'):return
    source=next((c for c in reversed(view.last)
                 if c.uid.partition('.')[0]==r.key and not c.context),None)
    if source is None:return
    fields=dict(source.roles)
    for tier in (('item',),('to','companion'),('location',),('actor',)):
        candidates=[]
        for port in tier:
            ident=fields.get(port)
            if not ident:continue
            for actual,_ in view.k.binding_options(ident):
                traits=_traits(view,actual)
                if traits:
                    candidates.append(replace(traits,incident=source.uid,
                                              origin=port,evidence=source.proof))
        compatible=unify(candidates,*selector,_descriptions(view))
        identities=tuple(dict.fromkeys(c.ident for c in compatible))
        if not identities:continue
        if len(identities)==1:return identities[0],source.proof
        address=f'{uid}/actor/{raw}'
        mention=view.k.mention(address,raw,((x,1.) for x in identities),
                               features=(('address',address),),evidence=source.proof)
        view.labels[mention]=raw
        return mention,source.proof

def candidates(view,raw,role='actor',*,actor=None,op=None):
    if not view.language:return ()
    selector=_request(view.language,raw)
    if not selector:return ()
    opts=unify(_pool(view),*selector,_descriptions(view))
    if role!='actor':opts=tuple(o for o in opts if o.ident!=actor)
    if op:
        values={dict(c.roles).get(role) for c in view.claims if c.op==op and not c.context}
        relevant=[o for o in opts if o.ident in values]
        if relevant:opts=relevant
    return tuple(row[role].ident for row in assignment({role:opts}))

def enrich(view,raw,proposals):
    if not view.language or not proposals:return
    from .grounding import tokenize
    tokens=tokenize(view.language,raw)
    for i,d in enumerate(proposals):
        # An aspectual content frame denotes a boundary of an activity, not a
        # new unrelated activity.  If its patient is elided, reuse it only
        # when the document contains one uniquely compatible earlier
        # occurrence of the same predicate and controller.  Multiple patients
        # remain unresolved.  This is event-identity continuity and works for
        # acquired predicates; it does not depend on a verb or phrase list.
        if d.get('actor') and (patient:=_aspect_patient(view,d)):
            item,source=patient
            d['item']=str(view.display(item))
            d['_inherit_item_from']=source.uid
        # Possessive determiners identify a nominal owner just as genitives
        # do.  Apply this after every grammar proposal so alternate parsers
        # retain the same material participant instead of creating an
        # owner-aware duplicate beside an ownerless reading.
        for a,w in enumerate(tokens[:-1]):
            if not w.has('poss_ref'):continue
            # Attach the possessor to the nearest following nominal, not to
            # whichever role happens to come first in the fixed participant
            # order: in ``Ken walked his dog home`` the owner of ``his`` is
            # ``dog`` (item), while ``home`` (to) is one token further on.
            candidates=[]
            for p in _PARTICIPANTS:
                label=str(d.get(p,'')).casefold().split()
                if not label:continue
                head=next((j for j in range(a+1,min(len(tokens),a+5))
                           if tokens[j].form==label[-1]),None)
                if head is None:continue
                if any(t.has('form:completed','aux','cop','modal')
                       for t in tokens[a+1:head]):continue
                candidates.append((head,p))
            if not candidates:continue
            _,p=min(candidates)
            d[p+'/owner']=w.form
            d['_proper_roles']=' '.join(
                x for x in str(d.get('_proper_roles','')).split()
                if x!=p+'/owner')
        for a,w in enumerate(tokens[:-1]):
            if not (w.genitive and w.proper):continue
            for p in _PARTICIPANTS:
                label=str(d.get(p,'')).split()
                if (len(label)>1 and label[0].startswith(w.form) and
                        len(label[0])>len(w.form) and label[1]==tokens[a+1].form):
                    d[p+'/owner']=w.form
                    d['_proper_roles']=(d.get('_proper_roles','')+' '+p+'/owner').strip()
        # The same lexical subject is inherited only by coordinated clauses
        # in a single interpretation. An explicit second subject wins.
        if (i and d.get('actor') and d.get('actor')==proposals[i-1].get('actor')
            and not d.get('_interpretation') and not proposals[i-1].get('_interpretation')
            and any(w.has('conj') for w in tokens)
            and sum(w.form==d['actor'] and w.has('person_ref') for w in tokens)==1):
            d['_inherit_subject']=True

def _container(view,data,actor):
    item=data.get('item');lang=view.language
    if not item or not lang.has(str(item),'object_ref') or not view.last:return
    source=view.last[-1];fields=dict(source.roles)
    if source.context or source.interpretation or fields.get('actor')!=actor:return
    if not view._has(source.op,'move_item'):return
    value=fields.get('item')
    if not value:return
    head=str(view.display(value)).casefold().split()[-1]
    material=bool(lang.lexicon.classes(head) & {'drink','liquid'})
    if not material:return
    marker=str(view.display(fields.get('relation'))).casefold()
    edges=[]
    for p in ('location','to'):
        x=fields.get(p)
        if not x:continue
        noun=str(view.display(x)).casefold().split()[-1]
        edges.append((x,lang.has(marker,'inside'),lang.has(noun,'container'),material))
    x=container_target(edges,portable=view._has(data['op'],'motion') and view._has(data['op'],'move_item'))
    if x:return x,source.proof

def _group(view,data):
    whole=data.get('_partitive_of')
    if not whole or not view.language.has(whole,'plural_ref'):return
    label=str(data.get('actor','')).split()
    n=view.language.scalar(label[0]) if label else None
    if n is None or n<=1:return
    sources={};groups=[]
    for c in reversed(view.last[-16:]):
        if c.context or c.interpretation or c.sign<0:continue
        fields=dict(c.roles);x=fields.get('item') or fields.get('actor')
        if not x or x in sources or 'amount' not in fields:continue
        size=view.k.scalars.get(fields['amount'])
        if size is None:continue
        groups.append((x,size));sources[x]=c
    matched=subgroup(n,groups)
    if matched:
        data['_proper_roles']=' '.join(p for p in str(data.get('_proper_roles','')).split() if p!='actor')
        data['amount']=label[0]
        data['actor/group']=whole
        return matched,sources[matched].proof


def _aspect_patient(view,data,actor=None):
    """Recover an elided aspect patient from one compatible occurrence.

    Aspect reconstruction is created before discourse references are bound.
    Consequently a surface controller such as ``she`` may not yet address the
    same identity as the earlier ``Fara wrapped a parcel`` occurrence.  This
    operation is deliberately callable both before and after binding: it emits
    a patient only when the controller has one identity and every compatible
    earlier occurrence supplies the same patient.  Competing patients remain
    an open role rather than becoming a recency guess.
    """
    if (not data.get('_aspect_phase') or not data.get('_content_parent') or
            data.get('item') or not data.get('op')):
        return
    actors=tuple(view.k.binding_options(actor)) if actor else ()
    actor_ids=tuple(dict.fromkeys(identity for identity,_ in actors))
    if not actor_ids:
        actor_ids=tuple(view.resolve(str(data.get('actor','')),False))
    if len(actor_ids)!=1:return
    controller=actor_ids[0]
    candidates={}
    # Search the source-ordered event graph, not only factual discourse focus.
    # An onset host makes its child an actual ongoing event; that child is not
    # placed in ``last`` (which intentionally tracks completed discourse
    # focus), but it is exactly the occurrence a later cessation continues.
    # Considering every earlier claim also removes a hidden fixed-window limit.
    for previous in reversed(view.claims):
        fields=dict(previous.roles)
        if (previous.op!=data['op'] or previous.context or previous.sign<0 or
                previous.phase not in ('actual','completed','result','ongoing') or
                not fields.get('item')):
            continue
        prior_actors={identity for identity,_ in
                      (view.k.binding_options(fields.get('actor')) or
                       ((fields.get('actor'),1.),))}
        if controller not in prior_actors:continue
        candidates.setdefault(fields['item'],previous)
    if len(candidates)==1:return next(iter(candidates.items()))

def _resolve(view,uid,forms,domains,facts,selectors):
    narrowed={}
    proof=[]
    for p,values in domains.items():
        if p in selectors:
            narrowed[p]=unify(values,*selectors[p],facts)
            for o in values:
                for _,basis in facts.get(o.ident,()):proof.extend(basis)
        else:narrowed[p]=values
    different=[];same=[]
    for p in selectors:
        if p=='actor' or 'actor' not in narrowed:continue
        # Possessive determiners are not Principle-B objects.  They may refer
        # to the clause subject (``She put on her coat``) or to somebody else;
        # agreement evidence decides without imposing identity or disjointness.
        if p.endswith('/owner') and view.language.has(forms[p],'poss_ref'):continue
        eq=view.language.has(forms[p],'reflexive')
        (same if eq else different).append(('actor',p))
    rows=assignment(narrowed,distinct=different,reflexive=same)
    results={}
    for p in selectors:
        ids=tuple(dict.fromkeys(row[p].ident for row in rows))
        if not ids:
            results[p]=(None,())
            continue
        support=tuple(dict.fromkeys((*proof,*(e for row in rows for o in row.values()
                                                 for e in o.evidence))))
        if len(ids)==1:
            results[p]=(ids[0],support)
            continue
        addr=f'{uid}/{p}/{forms[p]}'
        mid=next((i for i,m in view.k.mentions.items() if ('address',addr) in m.features
                 and set(dict(m.bindings))==set(ids)),None)
        if not mid:
            mid=view.k.mention(addr,forms[p],[(x,1.) for x in ids],
                               features=(('address',addr),),evidence=support)
            view.labels[mid]=forms[p]
        results[p]=(mid,support)
    return results

def bind(view,r,data,context,uid=None):
    if not view.language or r.kind!='text' or context or data.get('speaker'):return {}
    bindings={}
    inherited=data.get('_inherit_item_from')
    if inherited:
        source=next((claim for claim in view.claims if claim.uid==inherited),None)
        item=dict(source.roles).get('item') if source else None
        if item:bindings['item']=(item,source.proof)
    group=_group(view,data)
    if group:bindings['actor/group']=group
    if view.knowledge.local or view.knowledge.pronouns:return bindings
    if data.get('actor'):
        for role in ('item','to'):
            if data.get(role) and view.language.has(str(data[role]),'reflexive'):
                bindings[role]=('@subject',())
        actor_form=str(data['actor'])
        actor_tags=view.language.tags(actor_form)
        actor_ids=view.resolve(actor_form,False)
        actor_traits=[_traits(view,x) for x in actor_ids]
        proper='actor' in str(data.get('_proper_roles','')).split()
        for role in (p for p in data if p.endswith('/owner')):
            owner=str(data.get(role) or '')
            if (not owner or not view.language.has(owner,'poss_ref') or
                    role=='actor/owner'):
                continue
            selector=_request(view.language,owner)
            genders=selector[2] if selector else set()
            actor_gender=actor_tags&_GENDER
            agreement=not genders or not actor_gender or not genders.isdisjoint(actor_gender)
            owner_person=selector and selector[0] is True
            actor_person=(proper or bool(actor_tags&{'person','person_ref','plural_ref'}) or
                          any(x and (x.human or x.animate and not owner_person)
                              for x in actor_traits))
            if agreement and actor_person:bindings[role]=('@subject',())
    referential=tuple(p for p in data if p in _PARTICIPANTS or p.endswith('/owner'))
    forms={p:str(data[p]).casefold() for p in referential if data.get(p)}
    # Every referential form owns a candidate domain.  Previously only
    # personal pronouns retained that domain, so ``it``/``them`` were locally
    # resolved and the later continuity pass had to recreate a much broader
    # domain without the clause-local rank and role evidence.
    selectors={p:s for p,f in forms.items() if (s:=_request(view.language,f))
               and f not in view.knowledge.references and p not in bindings}
    if not view.last:
        if selectors:
            if not hasattr(view,'pending_participants'):view.pending_participants={}
            view.pending_participants[uid]=(forms,selectors)
            bindings.update((p,(None,())) for p in selectors)
        return bindings
    consequence=_consequence_subject(view,r,data,uid)
    if consequence and 'actor' in selectors:
        bindings['actor']=consequence
        selectors.pop('actor',None)
    if data.get('_inherit_subject') and view.claims:
        prev=view.claims[-1]
        if prev.uid.partition('.')[0]==r.key and not prev.context:
            actor=dict(prev.roles).get('actor')
            if actor:
                if not hasattr(view,'inherited_subjects'):view.inherited_subjects={}
                view.inherited_subjects[uid]=prev.uid
                bindings['actor']=(actor,prev.proof);selectors.pop('actor',None)
    if selectors:
        pool=_pool(view,uid,head=data.get('_source_head'))
        domains={p:_role_domain(view,p,data,pool,selectors[p]) for p in selectors}
        if 'actor' not in selectors and 'actor' in forms:
            ids=view.resolve(forms['actor'],False)
            if len(ids)==1:
                person=_traits(view,ids[0])
                if person:domains['actor']=(person,)
        if pool:
            facts=_descriptions(view)
            out=_resolve(view,uid,forms,domains,facts,selectors)
            # A cause may introduce an inanimate actor as an event. Keep
            # the existing event-reference mechanism for that namespace.
            if not (view._has(view.last[-1].op,'cause') and any(
                'event' in view.k.entities[x].types for p,x in view.last[-1].roles
                if p=='actor' and x in view.k.entities)):
                if not hasattr(view,'participant_domains'):view.participant_domains={}
                view.participant_domains[uid]=(forms,domains,selectors)
                # Personal/reflexive binding is the common resolver's job.
                # Object references keep this complete domain but still pass
                # through Situation's event-aware object resolver (transfer
                # focus, containment, shared objects).  Returning its generic
                # mention here used to mask that stronger semantic evidence.
                bindings.update({p:value for p,value in out.items()
                                 if selectors[p][0] is True or
                                 view.language.has(forms[p],'poss_ref') or
                                 p not in ('actor','item','to')})
                unresolved={p:s for p,s in selectors.items() if not out[p][0]}
                if unresolved:
                    if not hasattr(view,'pending_participants'):view.pending_participants={}
                    view.pending_participants[uid]=(forms,unresolved)
    if 'actor' in bindings:actor=bindings['actor'][0]
    else:
        names=view.resolve(forms.get('actor',''),False)
        actor=names[0] if len(names)==1 else None
    # Re-enter aspect continuity after the controller's discourse identity is
    # available.  This is the same operation used by the early enrichment
    # pass, not a second pronoun heuristic.  The inferred port carries its
    # source occurrence and therefore remains proof-replayable.
    if actor and (patient:=_aspect_patient(view,data,actor)):
        item,source=patient
        data['item']=str(view.display(item))
        data['_inherit_item_from']=source.uid
        bindings['item']=(item,source.proof)
        if not hasattr(view,'reference_constraints'):
            view.reference_constraints={}
        view.reference_constraints[uid,'item']=(
            ('aspect_patient_continuity',source.uid),)
    if actor and (container:=_container(view,data,actor)):
        bindings['item']=container
        if not hasattr(view,'reference_constraints'):view.reference_constraints={}
        view.reference_constraints[uid,'item']=(('portable_container',container[0]),)
    return bindings

def revisit(view):
    """Reconsider earlier commitments using grounded properties in the
    complete document, before projecting any affected events into states."""
    participants=getattr(view,'participant_domains',{})
    pending=getattr(view,'pending_participants',{})
    if not participants and not pending:return
    facts=_descriptions(view)
    revised={};rejected=set()
    for c in view.claims:
        deferred=c.uid in pending
        if deferred:
            forms,selectors=pending[c.uid]
            roles=dict(c.roles)
            domains={}
            complete_pool=_pool(view,c.uid)
            for p in selectors:
                described=roles.get(p[:-6]) if p.endswith('/owner') else None
                domains[p]=tuple(x for x in complete_pool if x.ident!=described)
            if not all(domains.values()):continue
            if not hasattr(view,'participant_domains'):view.participant_domains={}
            view.participant_domains[c.uid]=(forms,domains,selectors)
        elif c.uid in participants:
            forms,domains,selectors=participants[c.uid]
            if not any(x.ident in facts for p in selectors for x in domains[p]):continue
        else:continue
        bindings=_resolve(view,c.uid,forms,domains,facts,selectors)
        if any(not x for x,_ in bindings.values()):
            if deferred:continue
            # A report is retained in the source ledger, but no factual
            # event can use a participant that every live reading rejects.
            rejected.add(c.uid)
            view.blocked.append((c.uid,'incompatible reference'))
            continue
        roles=dict(c.roles);proof=list(c.proof)
        for p,(x,basis) in bindings.items():
            if not x:continue
            roles[p]=x
            proof.extend(basis)
            for claim,raw in view.inputs.get(c.uid.partition('.')[0],()):
                if claim.uid==c.uid:raw[p]=forms[p]
        # Keep reflexive ports and an inherited subject on one identity.
        for p,form in forms.items():
            if p in roles and view.language.has(form,'reflexive') and 'actor' in roles:
                roles[p]=roles['actor']
        revised[c.uid]=replace(c,roles=tuple(sorted(roles.items())),proof=tuple(dict.fromkeys(proof)))
    for c in view.claims:
        if c.uid not in getattr(view,'inherited_subjects',{}):continue
        parent=view.inherited_subjects[c.uid]
        if parent in rejected:
            rejected.add(c.uid)
        elif parent in revised:
            source=revised[parent];roles=dict(c.roles)
            roles['actor']=dict(source.roles)['actor']
            revised[c.uid]=replace(c,roles=tuple(sorted(roles.items())),
                                    proof=tuple(dict.fromkeys((*c.proof,*source.proof))))
    def update(c):return revised.get(c.uid,c)
    view.claims[:]=[update(c) for c in view.claims if c.uid not in rejected]
    view.last[:]=[update(c) for c in view.last if c.uid not in rejected]
    for rid,items in view.inputs.items():
        items[:]=[(update(c),raw) for c,raw in items if c.uid not in rejected]

def accessible(view,claim,port):
    """An explicitly definite mention can project out of modal scope.
    The licensing event and its predicted effects remain scoped."""
    if claim.context:return False
    if claim.phase in ('actual','completed'):return True
    # A scoped proposition may introduce a discourse referent without
    # asserting its event.  Indefinites behave this way too (``wanted a kite;
    # painted it``), so accessibility is tied to the native content edge, not
    # to a determiner-specific escape hatch.
    if (claim.uid in getattr(view,'frame_parents',{}) and
            port in ('actor','item','to','location','instrument','purpose')):
        return True
    if claim.interpretation or not view.language or claim.uid not in view.alignments:return False
    anchors,words,_=view.alignments[claim.uid]
    return any(a.path==port and a.start>0 and
               view.language.has(words[a.start-1],'definite','poss_ref') for a in anchors)
