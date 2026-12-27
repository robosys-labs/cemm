"""Compile nested argument, distribution and sequence constraints as native joins."""
from dataclasses import replace
from itertools import product
from .nucleus import QueryPlan
from .situation import singular, key

def degradable_surface(parser,raw):
    """True when an unresolvable single-token surface is structural
    question vocabulary (a label/quantifier/time head noun, or a
    purely relational form), so its port may degrade to a free
    variable.  Proper names (including first-name mentions of a
    proper-labeled entity), pronouns, particles, color/attribute
    modifiers and known nominal vocabulary keep their hard empty
    domain: wildcarding those would invent referents, erase
    distinctions, or turn unsupported questions into guesses."""
    _lang=getattr(getattr(parser,'v',None),'language',None)
    _words=key(raw).split()
    if len(_words)!=1 or not _lang:
        return False
    if _lang.lexicon.proper_surface(raw):
        return False
    # A bare first name of a proper-labeled entity is still a proper
    # referent (the delayed-reference route), never a free variable.
    # Labels (not normalized name keys) carry the source casing the
    # chunker proper flags read.
    for _label in getattr(parser.v,'labels',{}).values():
        _parts=key(str(_label)).split()
        if _parts and _parts[0]==_words[0] and _lang.lexicon.proper_surface(str(_label)):
            return False
    _w=_lang.lexicon.word(_words[0])
    if _w.proper or _w.has('person_ref','plural_ref','object_ref',
                            'subject_ref','poss_ref','first_person',
                            'locative','direction','verb_particle',
                            'color','attribute'):
        return False
    _nominal={'thing','noun_like','food','container','place',
              'person','animate','substance'}
    _structural={'label','quantifier','quantity','time','time_hint'}
    if _w.has(*_structural) and not _w.has(*_nominal):
        return True
    if _w.tags and _w.tags <= {'predicates','equal','naming','rename'}:
        return True
    return False


def descriptions(parser, role, raw):
    """Every port, including recipients and adjuncts, may itself be a question."""
    if raw.startswith('?'):
        yield raw,()
        return
    words=key(raw).split()
    def _degraded():
        return degradable_surface(parser,raw)
    _gen=False
    _lang=getattr(parser.v,'language',None)
    if words and _lang:
        _gen=_lang.lexicon.possessive_stem(words[0])[1]
    def _tag(w,*tags):
        fn=getattr(parser,'_wtag',None)
        return bool(fn and fn(w,*tags))
    def _role(w):
        fn=getattr(parser,'_wrole',None)
        return fn(w) if fn else ''
    nested=bool(any(_tag(w,'relative') or _role(w)=='with' or _role(w)=='possessor'
                    for w in words) or _gen)
    # Every entity-valued port can carry a description. Restricting joins to
    # actors made modifiers on patients/recipients leak into event roles or
    # collapse to the head noun instead of selecting an identity.
    _found=False
    if role=='actor' or nested or len(words)>1:
        for ident,fields in parser.subjects(raw):
            _found=True
            if role!='actor' and fields:
                mapping={w:w+'_'+role for field in fields for w in field
                         if isinstance(w,str) and w.startswith('?')}
                ident=mapping.get(ident,ident)
                fields=tuple(tuple(mapping.get(w,w) for w in t) for t in fields)
            yield ident,fields
    else:
        for ident in parser.ids(raw):
            _found=True
            yield ident,()
    if not _found and _degraded():
        yield f'?degraded_{role}',()

def participants(parser,op,role,value):
    if (role=='actor' and parser.v.k.collections and value!='?answer'
            and value not in parser.v.k.collections):
        return 'participant'
    return 'role'

def arguments(parser,op,slots,variable):
    # Cardinal spellings denote magnitudes, not independently named objects.
    # Keep the occurrence-local amount identity open and join it to the native
    # scalar ledger.  This lets ``three`` match a stored entity displayed as
    # ``3`` without teaching a spelling alias, and prevents ``four`` from
    # matching an otherwise identical three-item event.
    scalar={}
    ordinary={}
    language=getattr(parser.v,'language',None)
    for role,surface in slots.items():
        amount=language.scalar(str(surface)) if language and role=='amount' else None
        if amount is None:ordinary[role]=surface
        else:scalar[role]=float(amount)
    def _fallback(r,s):
        # Flexible by default: an ungroundable port degrades to a
        # free variable plus soft label terms over its head tokens
        # (tokens before any possessor marker; the possessor tail
        # describes ownership, not this filler's label).  Execution
        # scores them satisfied/violated/unknown instead of the
        # product emptying.
        _toks=[]
        for _tok in key(str(s)).split():
            _w=language.lexicon.word(_tok) if language else None
            if _w is not None and _w.has('relative','defining'):
                # A relative clause describes the nominal through
                # its own predicate; its tokens are not label
                # evidence for this filler.
                break
            if _w is not None and _w.has('aux','cop','modal'):
                # A finite/modal verb inside the description opens
                # a clause (``the movement would become ...``);
                # label evidence ends where the clause begins.
                break
            if (_toks and _w is not None
                    and (_w.has('form:completed','form:ongoing')
                         or (_w.known and _w.has(
                             'verb_like','predicates','stable','motion',
                             'travel','own_state','give','take','cop',
                             'equal','state','direct_state')))):
                break
            if _w is not None and _w.has('drop','definite','indefinite',
                                         'interrogative','aux','cop','modal',
                                         'skip','relative','conj','together'):
                continue
            _role=_w.role() if _w is not None else ''
            if _role=='possessor':
                break
            _toks.append((singular(_tok) if language else _tok,bool(_role)))
        # A medial grammatical relation marker (``towards`` in
        # ``protests towards public policy``) is not label
        # content, but a trailing one carries the relation the
        # description discriminates by (``turn on``, ``under``).
        _last_content=max((i for i,(_,is_role) in enumerate(_toks)
                           if not is_role),default=-1)
        _toks=[tok for i,(tok,is_role) in enumerate(_toks)
               if not is_role or i>_last_content]
        _softs=tuple(('soft','label_role',variable,r,tok) for tok in _toks)
        return [(f'?unresolved_{r}',_softs)]
    _per_role=[]
    for r,s in ordinary.items():
        _vals=tuple(descriptions(parser,r,s))
        if not _vals:
            # A bare first name of a proper-labeled entity stays a
            # hard reference (the deferred denotes route), never a
            # free variable.
            _first=key(str(s)).split()[:1]
            _proper_first=bool(_first and language and any(
                key(str(_lab)).split()[:1]==_first
                and language.lexicon.proper_surface(str(_lab))
                for _lab in getattr(parser.v,'labels',{}).values()))
            _vals=() if _proper_first else tuple(_fallback(r,s))
        _per_role.append(_vals)
    # Single-witness filter: retain only candidate combinations that
    # one claim in the operator family (lemma/groups/morph evidence,
    # as in decision relaxation) witnesses with every bound ident in
    # its corresponding role.  Identity-domain alternatives of a
    # claim filler count as that filler, as in semantics.plans.
    # Soft-only and answer ports (identifiers starting with ``?``)
    # do not constrain.  An empty filtered product falls back to the
    # unfiltered product below.
    _view=getattr(parser,'v',None)
    _claims=tuple(getattr(_view,'claims',()) or ())
    _ops={str(op).casefold()}
    if language is not None:
        _root=language.lexicon.lemma.get(str(op),str(op))
        _ops|={str(x).casefold() for x in language.lexicon.groups.get(_root,())}
        _ops|={str(x).casefold() for x in language.lexicon.groups.get(str(op),())}
        _morph=getattr(language.lexicon,'morph',None)
        if _morph is not None:
            _want={str(x).casefold() for x in _morph.lemmas(str(op))}
            _ops|={str(c.op).casefold() for c in _claims
                   if str(op).casefold() in _morph.lemmas(c.op)
                   or str(c.op).casefold() in _want}
    _witnesses=tuple((c,dict(c.roles)) for c in _claims
                     if str(c.op).casefold() in _ops)
    def _witnessed(bound):
        if not bound:return True
        _domains=getattr(_view,'identity_domains',{}) or {}
        for _c,_roles in _witnesses:
            _ok=True
            for _r,_ident in bound:
                if _r not in _roles:_ok=False;break
                if _roles[_r]==_ident:continue
                _options=_domains.get(_c.uid,{}).get(_r)
                if not _options and _view is not None:
                    _opts=getattr(getattr(_view,'k',None),'binding_options',None)
                    _options=_opts(_roles[_r]) if _opts else None
                if not _options:_options=((_roles[_r],1.),)
                if _ident not in {x for x,_ in _options}:_ok=False;break
            if _ok:return True
        return False
    _combos=[]
    for group in product(*_per_role):
        resolved=dict(zip(ordinary,group))
        prefix=list(term for _,fields in group for term in fields)
        terms=[]
        for r,(ident,_) in resolved.items():
            if isinstance(ident,str) and ident.startswith('?unresolved_'):
                # Soft-only port: no hard role term; the soft label
                # terms in the prefix carry its evidence.
                continue
            if r.endswith('/owner'):
                base=r[:-6]
                subject=resolved.get(base,(None,()))[0]
                if subject:prefix.append(('state','owner',subject,ident))
                continue
            terms.append((participants(parser,op,r,ident),variable,r,ident))
        for role,amount in scalar.items():
            stem=str(variable).lstrip('?').replace(':','_').replace('.','_') or 'event'
            ident=f'?{stem}_{role}'
            prefix.append(('scalar',ident,amount))
            terms.append((participants(parser,op,role,ident),variable,role,ident))
        _bound=tuple((r,ident) for r,(ident,_) in resolved.items()
                     if isinstance(ident,str) and ident
                     and not ident.startswith('?'))
        _combos.append((tuple(prefix),tuple(terms),_bound))
    _kept=[combo[:2] for combo in _combos if _witnessed(combo[2])]
    yield from (_kept or [combo[:2] for combo in _combos])

def marked_event(p,phrase,event='?marker'):
    """A phrase that explicitly names the occurrence needed for a time cut."""
    from .questions import phrase as join
    split=p.subject_split(phrase)
    if split>=len(phrase):return
    op=p.lex(phrase[split])
    args=p._args(phrase[split+1:],op)
    args['actor']=join(phrase[:split])
    for prefix,terms in arguments(p,op,args,event):
        yield (*prefix,('event',event,op),*terms,('stamp',event,'?boundary'))

def temporal_quantity(p,ws):
    from .questions import Request, phrase
    lang=getattr(p.v,'language',None)
    def _tag(w,*tags):
        return bool(lang and lang.lexicon.word(w).has(*tags))
    j=next(i for i,x in enumerate(ws) if _tag(x,'before','after'))
    ask,link,anchor=ws[:j],ws[j],ws[j+1:]
    pivot=next((i for i,x in enumerate(ask[1:],1) if _tag(x,'aux','cop','modal')),None)
    if pivot is None or not anchor:return
    _lex=lang.lexicon if lang else None
    unit=singular(phrase(ask[1:pivot]),_lex)
    subj=ask[pivot+1:]
    if subj and _tag(subj[-1],'remain'):subj=subj[:-1]
    if subj and lang and lang.has(p.lex(subj[-1]),'own_state','own','contain'):subj=subj[:-1]
    if not subj or not unit:return
    for subject,pre in p.subjects(phrase(subj)):
        nominal=phrase(anchor)
        aliases=(lang.lexicon.data.get('event_nominals',{}) if lang else {})
        if nominal in aliases:
            op=aliases[nominal]
            units=tuple(i for label,ids in p.v.names.items() if singular(label,_lex)==unit for i in ids)
            anchors=[(('event','?marker',op),('role','?marker',role,subject),('role','?marker','item',u),
                      ('stamp','?marker','?boundary')) for u in units for role in ('actor','to')]
        else:anchors=marked_event(p,anchor)
        for fields in anchors:
            quantity=('quantity_window',subject,unit,'?answer',unit,'?start','?stop')
            _after=_tag(link,'after')
            tests=(('compute','le' if _after else 'lower','?start','?boundary',True),
                   ('compute','greater' if _after else 'ge','?stop','?boundary',True))
            yield Request(QueryPlan(('?answer',),(*pre,*fields,quantity,*tests)))

def relative_time(p,op,sub,tail):
    """Tie both events to the same subject unless the second subject is explicit."""
    from .questions import Request,phrase
    _lang=getattr(p.v,'language',None)
    def _tag(w,*tags):
        return bool(_lang and _lang.lexicon.word(w).has(*tags))
    ix=next(i for i,x in enumerate(tail) if _tag(x,'before','after'))
    anchor=tail[ix+1:]
    if not anchor:return
    for subject,base in p.subjects(sub):
        fields=p._args(tail[:ix],op)
        roles=tuple(fields)
        if fields.get('to'):continue
        for ids in product(*(p.ids(fields[k]) for k in roles)):
            filters=tuple(('role','?event',r,x) for r,x in zip(roles,ids))
            common=(*base,('event','?event',op),(participants(p,op,'actor',subject),'?event','actor',subject),
                    ('role','?event','to','?answer'),*filters,('stamp','?event','?tick'))
            options=list(marked_event(p,anchor))
            if not options:
                options=[(('event','?marker',op),(participants(p,op,'actor',subject),'?marker','actor',subject),
                          ('role','?marker','to',a),('stamp','?marker','?boundary'))
                         for a in p.ids(phrase(anchor))]
            for other in options:
                earlier=_tag(tail[ix],'before')
                compare=('compute','lower' if earlier else 'greater','?tick','?boundary',True)
                yield Request(QueryPlan(('?answer',),(*common,*other,compare)),ordinal=-1 if earlier else 0)

def coordinated(p,ws):
    """Shared subject conjunction. No answer is supported by just one conjunct."""
    from .questions import Request
    _lang=getattr(p.v,'language',None)
    def _conj(w):
        return bool(_lang and _lang.lexicon.word(w).has('conj')
                    and not _lang.lexicon.word(w).has('alternative','disjunction'))
    chunks=[[]]
    for i,w in enumerate(ws):
        if _conj(w) and i+1<len(ws) and p.lex(ws[i+1]) in p.operations:chunks.append([])
        else:chunks[-1].append(w)
    if len(chunks)<2 or any(not chunk for chunk in chunks):return
    choices=[]
    for i,chunk in enumerate(chunks):
        op=p.lex(chunk[0])
        if op not in p.operations:return
        slots=p._args(chunk[1:],op)
        event='?event' if i==0 else f'?additional{i}'
        kind='participant' if (_lang and _lang.has(op,'motion','travel')) and p.v.k.collections else 'role'
        choices.append([(*prefix,('event',event,op),(kind,event,'actor','?answer'),*terms)
                        for prefix,terms in arguments(p,op,slots,event)])
    for terms in product(*choices):
        yield Request(QueryPlan(('?answer',),tuple(t for clause in terms for t in clause)))
