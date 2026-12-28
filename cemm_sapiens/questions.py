"""Compile inverse constructions to native QueryPlan conjunctions. Nothing here sees answer choices."""
from __future__ import annotations
from dataclasses import dataclass,asdict,replace
from itertools import product
import re
from .knowledge import tokens
from .situation import key,singular,unique
from .nucleus import QueryPlan
from .journal import digest
from .composition_query import relatives
from . import nested
from .meaning import Proposition,scoped,window

# No surface word sets live here: auxiliaries, copulas, determiners,
# time words, colours and prepositions are curriculum tags/roles read
# through the view's language (``aux``, ``cop``, ``definite``,
# ``indefinite``, ``time_hint``, ``color``, and ``Word.role()`` from
# declared ``prep:*`` inventory).  The one declared place-role
# vocabulary is mapped from those roles, not from spellings.
_PLACE_ROLE={'target':'to','recipient':'to','source':'origin',
             'agent':'actor','instrument':'with'}
def phrase(words):return key(' '.join(words))

@dataclass(frozen=True)
class Request:
    plan:QueryPlan
    polar:bool=False
    ordinal:int|None=None
    negate:bool=False
    lesson:str=''
    meaning:Proposition|None=None
    @property
    def signature(self):return digest(asdict(self))
    def opposite(self):
        # Negate the target proposition, leaving the referring description positive.
        terms=self.plan.constraints
        boundary=next((i for i,t in enumerate(terms)
                       if t[0]=='boundary_state' and len(t)==5 and
                       not str(t[2]).startswith('?') and
                       not str(t[3]).startswith('?')),None)
        if boundary is not None:
            changed=list(terms);g=terms[boundary]
            changed[boundary]=('boundary_state',g[1],g[2],
                               '?contrary_boundary',g[4])
            changed.append(('compute','unequal','?contrary_boundary',g[3],True))
            return QueryPlan(self.plan.select,tuple(changed),self.plan.aggregation)
        interval=next((i for i,t in enumerate(terms) if t[0]=='state_window' and
                       len(t)==6 and not str(t[2]).startswith('?') and
                       not str(t[3]).startswith('?')),None)
        if interval is not None:
            changed=list(terms);g=terms[interval]
            changed[interval]=('state_window',g[1],g[2],'?contrary_window',g[4],g[5])
            changed.append(('compute','unequal','?contrary_window',g[3],True))
            return QueryPlan(self.plan.select,tuple(changed),self.plan.aggregation)
        ix=next((i for i,t in enumerate(terms) if t[0]=='event' and t[1]=='?event'),len(terms)-1)
        if terms and terms[ix][0]=='enclosed':
            return QueryPlan(self.plan.select,(*terms[:ix],('departed',*terms[ix][1:])))
        # A scoped state can live as the child frame of an attitude/content
        # link.  Its value port is functional inside that represented world,
        # so a different witnessed value is the executable opposite of the
        # fixed polar proposal.
        if terms:
            g=terms[ix]
            if (g[0]=='frame_role' and len(g)==4 and g[2]=='value' and
                    not str(g[3]).startswith('?') and
                    any(t[0]=='content' and t[2]==g[1] for t in terms) and
                    any(t[:3]==('frame',g[1],'state') for t in terms)):
                changed=list(terms);expected=g[3]
                changed[ix]=('frame_role',g[1],'value','?contrary_content')
                changed.append(('compute','unequal','?contrary_content',expected,True))
                return QueryPlan(self.plan.select,tuple(changed),self.plan.aggregation)
        if not terms or terms[ix][0] not in (
                'event','state','historical_state','qualified'):return None
        g=terms[ix]
        if g[0]=='event':
            if terms[-1][:3]==('compute','equal','?number'):
                return QueryPlan(self.plan.select,(*terms[:-1],('compute','unequal',*terms[-1][2:])))
            amount=next((i for i,t in enumerate(terms)
                         if t[0]=='role' and t[1]=='?event' and t[2]=='amount' and
                         not str(t[3]).startswith('?')),None)
            if amount is not None:
                changed=list(terms);expected=changed[amount][3]
                changed[amount]=('role','?event','amount','?contrary_amount')
                changed.append(('compute','unequal','?contrary_amount',expected,True))
                return QueryPlan(self.plan.select,tuple(changed),self.plan.aggregation)
        if (g[0]=='state' and len(g) in (4,5) and not str(g[2]).startswith('?') and
                not str(g[3]).startswith('?') and
                str(g[1]).split('::')[-1] in
                {'color','attribute','location','owner','custody','condition','mode','name'}):
            contrary='?contrary'
            return QueryPlan(self.plan.select,(*terms[:ix],
                ('state',g[1],g[2],contrary,*g[4:]),
                ('compute','unequal',contrary,g[3],True),*terms[ix+1:]),
                self.plan.aggregation)
        return QueryPlan(self.plan.select,(*terms[:ix],('not',g),*terms[ix+1:]),self.plan.aggregation)

def _event(op,roles,select='?answer',prefix=(),context='',**kw):
    tag=context+'::'+op if context else op
    terms=(*prefix,('event','?event',tag),*(('role','?event',role,x) for role,x in sorted(roles.items())))
    return Request(QueryPlan((select,),terms),**kw)

def _state(rel,subject,value,select='?answer',prefix=(),context='',**kw):
    return Request(QueryPlan((select,),(*prefix,('state',scoped(context,rel),subject,value))),**kw)


class Compiler:
    def __init__(self,view):
        self.v=view
        self.operations={c.op for c in view.claims}
        self.unknown=set()
        self.context=''
        self.ordinal=None
        self.negative=False
    def lex(self,x):
        from .grounding import semantic_operator
        return semantic_operator(self.v,x,self.operations)
    # Curriculum-tag reads for one surface form (never spelling sets).
    def _wtag(self,word,*tags):
        lang=getattr(self.v,'language',None)
        return bool(lang and lang.lexicon.word(word).has(*tags))
    def _wrole(self,word):
        lang=getattr(self.v,'language',None)
        if not lang:return ''
        role=lang.lexicon.word(word).role()
        return _PLACE_ROLE.get(role,role)
    def _singular(self,word):
        lang=getattr(self.v,'language',None)
        return singular(word,lang.lexicon if lang else None)
    def _head_variants(self,raw):
        """Every registered entity whose label head (last token,
        singularized through the lexicon) matches a single-word
        surface: a compound bearer and a bare-head mention of the
        same referent stay jointly addressable as candidates."""
        n=key(raw)
        if len(n.split())!=1 or not n:
            return ()
        participants=getattr(self,'_participants',None)
        if participants is None:
            participants=set()
            for claim in self.v.claims:
                participants.update(str(x) for _,x in claim.roles)
            for state in self.v.k.states:
                participants.add(str(state.subject));participants.add(str(state.value))
            participants.update(str(q.subject) for q in self.v.k.quantities)
            self._participants=participants
        found=[]
        for label,idents in self.v.names.items():
            parts=key(label).split()
            if not parts or self._singular(parts[-1])!=self._singular(n):
                continue
            # Clause-phrase entities (pronoun-led or containing a
            # lexical verb before the head) are not referents of
            # their head noun, however often they participate.
            if any(self._wtag(w,'person_ref','subject_ref','object_ref')
                   or self.lex(w) in self.operations for w in parts[:-1]):
                continue
            if True:
                for ident in idents:
                    entity=self.v.k.entities.get(ident)
                    # Verb-phrase affordance/event entities share a
                    # head noun with their object; they are not
                    # referent candidates for that noun.  Referent
                    # candidates must actually participate in claims,
                    # states or quantities.
                    if entity is not None and set(entity.types) & {'event','affordance'}:
                        continue
                    if ident in self.v.k.collections:
                        continue
                    if str(ident) not in participants:
                        continue
                    found.append(ident)
        return tuple(dict.fromkeys(found))
    def _op_has(self,op,*tags):
        lang=getattr(self.v,'language',None)
        return bool(lang and lang.has(op,*tags))
    def reference_domain(self,raw,role=None):
        """Reuse the latest source occurrence of a referring expression.

        A question does not get a fresh, closed identity decision.  It points
        into the same occurrence-local domain reconstructed while reading;
        all live alternatives remain available to the executable plan.
        """
        n=key(str(raw))
        if not self.v.language or not self.v.language.has(
                n,'person_ref','plural_ref','object_ref','poss_ref'):
            return ()
        for _,pairs in reversed(tuple(self.v.inputs.items())):
            for claim,surfaces in reversed(pairs):
                for port,surface in surfaces.items():
                    if role and port!=role:continue
                    if key(str(surface))!=n:continue
                    domain=self.v.identity_domains.get(claim.uid,{}).get(port,())
                    if domain:return tuple(x for x,_ in domain)
                    value=dict(claim.roles).get(port)
                    if value:return tuple(x for x,_ in
                        (self.v.k.binding_options(value) or ((value,1.),)))
        return ()
    def ids(self,raw):
        if raw.startswith('?'):return (raw,)
        n=key(raw)
        if self.v.language and self.v.language.has(n,'interrogative'):
            return ()
        if self.v.language and self.v.language.has(n,'plural_ref'):
            raw={dict(c.roles).get('cohort',dict(c.roles).get('actor')) for c in self.v.last}
            groups={resolved for identity in raw if identity for resolved,_ in
                    (self.v.k.binding_options(identity) or ((identity,1.),))}
            groups.intersection_update(self.v.k.collections)
            maximal=self.v.k.maximal_collections(groups)
            if len(maximal)==1:return maximal
        # A scalar word (``four``) denotes a magnitude identity, not a
        # referent to resolve by surface: join it to the scalar entity
        # carrying that value (``Who added four oranges...?``).
        if len(n.split())==1 and self.v.language:
            scalar=self.v.language.scalar(n)
            word0=self.v.language.lexicon.word(n)
            if scalar is not None and word0.has('number') and not word0.has('placeholder','wildcard'):
                hits=tuple(e for e,v in self.v.k.scalars.items() if v==scalar)
                if hits:return hits
                resolved=self.v.resolve(str(scalar),False)
                if resolved:return resolved
        exact=self.v.resolve(n,False)
        if exact:
            language=getattr(self.v,'language',None)
            word=language.lexicon.word(n.split()[-1]) if language else None
            if (len(n.split())==1 and word and not word.proper
                    and not word.has('person_ref','plural_ref','object_ref',
                                     'poss_ref','interrogative','placeholder',
                                     'number','current_ref')):
                merged=unique((*exact,*self._head_variants(n)))
                if len(merged)>len(exact):return merged
            return exact
        if self.v.language and self.v.language.has(n,'person_ref','plural_ref','object_ref','poss_ref'):
            linked=self.reference_domain(n)
            if linked:return linked
            from .discourse_joint import candidates
            role='item' if self.v.language.has(n,'object_ref') else 'actor'
            options=candidates(self.v,n,role)
            if len(options)==1:return options
        _nw=n.split()
        if len(_nw)>1 and self._wtag(_nw[0],'poss_ref'):n=' '.join(_nw[1:])
        if not n:return ()
        ids=self.v.resolve(n)
        if not ids and _nw and self._wtag(_nw[-1],'honor'):ids=self.v.resolve(' '.join(_nw[:-1]),False)
        if not ids and n.isdigit():ids=self.v.resolve(str(int(n)))
        if not ids:self.unknown.add(n)
        return ids
    def subjects(self,raw):
        w=key(raw).split()
        if len(w)>1 and self._wtag(w[0],'current_ref'):w=w[1:]
        exact=self.v.resolve(raw,False)
        # An exact class label and the entity bearing that class occupy
        # different graph nodes.  In a definite referring position (``the
        # present``, ``the lion``), follow witnessed ``kind`` states back to
        # their bearer before returning the literal class-value node.  Keep
        # every bearer as an independently constrained candidate; later
        # evidence may disambiguate them, while a unique bearer gives the
        # statement and question paths the same identity without an alias.
        kind_bearers=[]
        if exact:
            for state in self.v.k.states:
                if (state.relation.split('::')[-1]=='kind' and
                        state.value in exact and state.polarity>0 and
                        state.episode==self.v.k.episode):
                    kind_bearers.append((state.subject,state.value))
        if kind_bearers:
            return [(subject,(('historical_state','kind',subject,value,
                               '?description_stamp'),))
                    for subject,value in dict.fromkeys(kind_bearers)]
        if exact and any(identity in self.v.k.collections for identity in exact):
            return [(identity,()) for identity in exact]
        _owned=self.v.language.lexicon.possessive_stem(w[0]) if (
            len(w)>1 and self.v.language) else (w[0] if w else '',False)
        if _owned[1]:
            for a in self.ids(_owned[0]):
                for b in self.ids(phrase(w[1:])):
                    if self.v.state('owner',b) and any(r.value==a for r in self.v.state('owner',b)):
                        return [(b,(('state','owner',b,a),))]
        descriptions=list(relatives(self,w))
        if descriptions:return descriptions
        # An exact source-owned multiword mention is already a grounded
        # nominal graph node.  Do not discard it merely because its head also
        # has a shorter alias: ``clay block`` is stricter evidence than the
        # independently resolvable word ``block``.  Relational/genitive
        # descriptions above still take precedence, while genuinely unseen
        # modifier+head combinations continue into the constraint path below.
        if exact:
            if len(w)==1:
                merged=unique((*exact,*self._head_variants(w[0])))
                return [(subject,()) for subject in merged]
            return [(subject,()) for subject in exact]
        # A postnominal relation constrains the head referent; it is not an
        # adjective and must be joined before ordinary modifier rejection.
        for j in range(1,len(w)-1):
            if self._wrole(w[j])!='location':continue
            nouns=self.v.resolve(phrase(w[:j]))
            landmarks=self.v.resolve(phrase(w[j+1:]))
            if nouns and landmarks:
                return [(n,r.plan.constraints) for n in nouns for place in landmarks
                        for r in self._spatial(n,place,w[j])]
        # Resolve a descriptive noun phrase by intersecting its head identity
        # with stored properties.  Modifiers are constraints, not characters
        # in a newly invented entity name (``green dog`` -> dog AND green).
        if len(w)>1:
            heads=tuple(dict.fromkeys((*self.v.resolve(w[-1],False),
                                       *self._head_variants(w[-1]))))
            modifiers=phrase(w[:-1])
            matches=[]
            for subject in heads:
                for relation in ('color','attribute','kind'):
                    for state in self.v.state(relation,subject):
                        if key(self.v.display(state.value))==modifiers:
                            matches.append((subject,(('state',relation,subject,state.value),)))
            if matches:return list(dict.fromkeys(matches))
            # An event-derived modifier restricts its head to referents
            # participating in that event: the modifier's morphological
            # roots (lexicon Morph lemmas) matched against claim
            # operations, with the actual participation port as guard.
            if len(modifiers.split())==1 and getattr(self.v,'language',None):
                _lang=self.v.language
                _roots=set()
                try:
                    _roots.update(_lang.lexicon.morph.lemmas(modifiers))
                except Exception:
                    pass
                _lemma=getattr(_lang,'lemma',None)
                if _lemma:
                    try:_roots.add(_lemma(modifiers))
                    except Exception:pass
                # A compound modifier built from two lexicon-known
                # forms contributes each part's root: the event part
                # is the restriction, the remainder is its cue.
                for _i in range(2,len(modifiers)):
                    _a,_b=modifiers[:_i],modifiers[_i:]
                    if ((_lang.lexicon.word(_a).known or _lang.lexicon.word(_a).tags)
                            and (_lang.lexicon.word(_b).known or _lang.lexicon.word(_b).tags)
                            and (_lang.lexicon.word(_a).known or _lang.lexicon.word(_b).known)):
                        _roots.update((_a,_b))
                        if _lemma:
                            for _p in (_a,_b):
                                try:_roots.add(_lemma(_p))
                                except Exception:pass
                _ops={c.op for c in self.v.claims}
                for subject in heads:
                    for claim in self.v.claims:
                        if claim.op not in _roots or claim.op not in _ops:continue
                        if claim.sign<0 or claim.context:continue
                        for port,value in claim.roles:
                            if value==subject:
                                matches.append((subject,
                                    (('event','?modifier_event',claim.op),
                                     ('role','?modifier_event',port,subject))))
                                break
                if matches:return list(dict.fromkeys(matches))
            # An exact multiword identity was tried above.  If only the head
            # resolves, every remaining word is a semantic restriction and
            # must be evidenced.  Falling through to loose tail matching made
            # an unseen description (``old ship``) silently mean ``ship``.
            if heads:return []
        if not self.v.resolve(raw,False):
            # A postnominal prepositional phrase is a constraint on the
            # referent at the query's time, not part of its permanent name.
            for j in range(1,len(w)-1):
                if self._wrole(w[j])!='location':continue
                nouns=self.v.resolve(phrase(w[:j]))
                landmarks=self.v.resolve(phrase(w[j+1:]))
                if nouns and landmarks:
                    return [(n,r.plan.constraints) for n in nouns for place in landmarks
                             for r in self._spatial(n,place,w[j])]
        return [(s,()) for s in self.ids(raw)]
    def expand_event(self,op,roles,slot,*,lesson='',answer_shape='scalar'):
        slots={k:v for k,v in roles.items() if v}
        if slot:slots[slot]='?answer'
        if not slots:return
        from .incidence import refinements
        lang=self.v.language
        options=[op]
        if lang and not self.context and not self.negative:
            rules=lang.scene.lex.data.get('directed_refinements',())
            if any(op in rule['heads'] for rule in rules):
                # A denial of one means of reaching an endpoint cannot
                # disprove arrival by other means. Project positive facts only.
                positive={c.op for c in self.v.claims if c.sign>0 and not c.context
                          and c.tense!='future' and not c.interpretation
                          and c.phase in ('actual','completed','result')
                          and c.uid not in self.v.unsettled and 'item' not in dict(c.roles)}
                positive.difference_update(c.op for c in self.v.claims if c.sign<0)
                senses=[(actual,lang.lexicon.word(actual).tags) for actual in sorted(positive)]
                options.extend(refinements(rules,op,slots,senses))
        for op in dict.fromkeys(options):
            tag=self.context+'::'+op if self.context else op
            for prefix,terms in nested.arguments(self,op,slots,'?event'):
                _soft=tuple(t for t in prefix if t and t[0]=='soft')
                _hard=tuple(t for t in prefix if not (t and t[0]=='soft'))
                meaning=Proposition(op,tuple(t[2:] for t in terms),context=self.context,restrictions=_hard)
                plan=QueryPlan(('?answer' if slot else '?event',),
                               (*_hard,('event','?event',tag),*sorted(terms)),
                               answer_shape=answer_shape,soft=_soft)
                yield Request(plan,polar=not slot,ordinal=self.ordinal,negate=self.negative,
                              lesson=lesson,meaning=meaning)
    def subject_split(self,ws):
        if any(self._wtag(x,'relative') or self._wrole(x)=='with' for x in ws):
            for i in range(len(ws)-1,1,-1):
                if self.lex(ws[i]) in self.operations and list(relatives(self,phrase(ws[:i]).split())):return i
        for i in range(1,len(ws)):
            if (self.lex(ws[i]) in self.operations
                    and not (self._wtag(ws[i],'definite','indefinite','drop',
                                        'current_ref')
                             or self._wrole(ws[i]) in ('possessor','with'))):
                if (self.v.resolve(phrase(ws[:i]))
                        or any(self._wrole(x)=='possessor' or self._wtag(x,'relative')
                               for x in ws[:i])):
                    return i
        for i in range(len(ws)-1,0,-1):
            if self.v.resolve(phrase(ws[:i]),False):return i
        # A known predicate supplies the right boundary even if the whole
        # preceding noun phrase is unfamiliar. Keep every name component.
        return next((i for i in range(1,len(ws)) if self.lex(ws[i]) in self.operations),1)
    def _args(self,tail,op):
        fields={}
        current='item'
        buf=[]
        def finish():
            if buf:
                name=phrase(buf)
                if name:fields[current]=name
                buf.clear()
        _skip=False
        for i,w in enumerate(tail):
            if _skip:_skip=False;continue
            # A demonstrative time nominal (``that evening``) with no
            # matching claim time is scene-setting, not an argument:
            # it must not swallow the answer port as an unresolvable
            # entity.  When a claim does carry that time, keep it.
            if (self._wtag(w,'demonstrative') and i+1<len(tail)
                    and self._wtag(tail[i+1],'time','time_hint')):
                _pair=' '.join(x.form for x in tail[i:i+2])
                _matched=any(
                    dict(c.roles).get('time') is not None
                    and key(self.v.display(dict(c.roles).get('time'))) in
                    (key(_pair),key(tail[i+1].form))
                    for c in self.v.claims)
                if not _matched:
                    _skip=True;continue
            if self._wtag(w,'relative','interrogative') and buf:
                buf.extend(tail[i:])
                break
            _r=self._wrole(w)
            if _r:
                finish()
                current=_r
                if current=='location' and i+1<len(tail):
                    after=tail[i+1]
                    if (after.isdigit() and len(after)==4 or self._wtag(
                            after,'time','time_hint','last','latest','sequence')):current='time'
                    elif self._op_has(op,'motion','travel','locate','move_item','transfer'):current='to'
            else:buf.append(w)
        finish()
        if 'item' in fields:
            words=fields['item'].split()
            scalar=self.v.language.scalar(words[0]) if self.v.language and words else None
            if len(words)>1 and scalar is not None:
                fields['amount']=str(scalar)
                fields['item']=phrase(words[1:])
        return fields
    def _state_wh(self,rel,raw,inverse=False):
        for x,g in self.subjects(raw):
            sub,val=('?answer',x) if inverse else (x,'?answer')
            if self.ordinal is None:
                yield _state(rel,sub,val,prefix=g,context=self.context)
            elif self.ordinal in (0,-1) and not self.context:
                endpoint='initial' if self.ordinal==0 else 'final'
                yield Request(QueryPlan(('?answer',),(
                    *g,('boundary_state',rel,sub,val,endpoint))))
            else:
                yield Request(QueryPlan(('?answer',),(*g,('historical_state',rel,sub,val,'?stamp'))),ordinal=self.ordinal)
    def _spatial(self,sub,val,marker,*,polar=False):
        tag=self.context+'::location' if self.context else 'location'
        select=sub if polar else '?answer'
        _inside=self._wtag(marker,'inside')
        _q=(self.v.language.lexicon.data.get('spatial_qualifiers',{})
            if self.v.language else {})
        if marker.casefold() in _q.get('generic',()):
            # Only curriculum-declared generic locatives license the
            # unmarked-destination reading (and its qualifier family);
            # a specific relation (under, beside...) stays exact.
            choices=(('',)+tuple(_q.get('inside',()))) if _inside else (('',)+tuple(_q.get('surface',())))
        else:choices=(marker,)
        for prep in choices:
            yield Request(QueryPlan((select,),(('qualified',tag,sub,val,prep),)),polar=polar,negate=self.negative)
        # Containment is a separately taught transitive relation.  Ordinary
        # location remains functional/non-transitive (a thing can be in a box
        # while the box is in a room); only the learned containment meaning
        # licenses composition across those two observations.
        if _inside:
            yield Request(QueryPlan((select,),(('enclosed',tag,sub,val),)),polar=polar,negate=self.negative)
            yield _state('containment',sub,val,select=select,polar=polar,
                         context=self.context,negate=self.negative)
    def _condition(self,ws):
        for j in range(1,len(ws)):
            _loc=self._wrole(ws[j])=='location'
            if _loc or self.v.resolve(phrase(ws[:j]),False):
                if not self.v.resolve(phrase(ws[:j]),False):continue
                location=_loc
                obj=phrase(ws[j+int(location):])
                if not obj:continue
                for sub,v in product(self.ids(phrase(ws[:j])),self.ids(obj)):
                    if location and self._wtag(ws[j],'inside'):
                        yield _state('location','?container',v,select=sub,prefix=(('state','location',sub,'?container'),),
                                     context=self.context,polar=True,negate=self.negative)
                    if location:
                        yield from self._spatial(sub,v,ws[j],polar=True)
                        continue
                    _ow=obj.split()
                    yield _state('color' if _ow and self._wtag(_ow[-1],'color') else 'kind',sub,v,select=sub,
                                 context=self.context,polar=True,negate=self.negative)
                return
    def _markers(self,words,subject):
        """Lower a named time or subordinate event into a witnessed boundary."""
        language=self.v.language
        # Prefer an already reconstructed source occurrence.  The subordinate
        # clause is a description of that occurrence, not a second opportunity
        # to compile a narrower and potentially incompatible event grammar.
        heads=tuple(dict.fromkeys(language.lemma(w.form) for w in words
                                  if language.lemma(w.form) in self.operations))
        if len(heads)==1:
            op=heads[0];expected=[];unresolved=False
            head=next((i for i,w in enumerate(words)
                       if language.lemma(w.form)==op),-1)
            for i,w in enumerate(words):
                if language.lemma(w.form)==op or w.has(
                        'drop','skip','interrogative','comparative','quantifier',
                        'quantity','number','time','time_hint'):
                    continue
                if w.has('subject_ref','person_ref','plural_ref'):
                    refs=self.ids(w.form)
                    # The matrix bearer is an explicit discourse constraint.
                    # Condition an ambiguous subordinate pronoun on it when
                    # that identity remains in the live domain; do not erase
                    # or invent an identity outside that domain.
                    if subject in refs:expected.append(subject)
                    elif len(refs)==1:expected.append(refs[0])
                    elif w.has('object_ref') and i>head:expected.append(subject)
                    else:unresolved=True
                    continue
                ids=tuple(dict.fromkeys((*self.v.resolve(w.form,False),*self.v.resolve(w.form))))
                if w.proper or w.has('thing','person','place','food',
                                       'container','noun_like'):
                    # ``resolve`` short-circuits on an exact bare-noun
                    # label (``stone`` -> the bare entity), so the loose
                    # suffix path that finds qualified compounds
                    # (``falling stone``) is never reached for the
                    # singular form.  Expand by final head noun here;
                    # the participation filter below then selects the
                    # candidate that actually occurs with this head op.
                    expanded=list(ids)
                    for label,label_ids in self.v.names.items():
                        parts=label.split()
                        if parts and singular(parts[-1])==singular(w.form):
                            for x in label_ids:
                                if x not in expanded:expanded.append(x)
                    ids=tuple(expanded)
                if len(ids)>1:
                    # A definite head (``stone``) may match both the bare
                    # noun entity and a qualified compound (``falling
                    # stone``); keep only candidates participating in a
                    # claim with the marker head operator.
                    ids=tuple(x for x in ids
                              if any(c.op==op and x in dict(c.roles).values()
                                     for c in self.v.claims))
                if len(ids)==1:expected.append(ids[0])
                elif (w.proper or w.has('thing','person','place','food',
                                        'container','noun_like')):
                    unresolved=True
            matches=[]
            for claim in (() if unresolved else self.v.claims):
                if claim.op!=op or claim.context or claim.sign<0:continue
                domains=self.v.identity_domains.get(claim.uid,{})
                participants=set()
                for role,value in claim.roles:
                    participants.update(x for x,_ in domains.get(
                        role,self.v.k.binding_options(value) or ((value,1.),)))
                if all(x in participants for x in expected):matches.append(claim)
            if len(matches)==1:
                claim=matches[0]
                yield (('event',claim.uid,claim.op),('stamp',claim.uid,'?boundary'))
                return
        label=phrase(w.form for w in words if not w.has('drop','skip'))
        for ident in self.v.resolve(label,False):
            yield (('role','?marker','time',ident),('stamp','?marker','?boundary'))
        text=' '.join(w.form for w in words)
        for proposal in language.statements(text):
            for claim in proposal.claims:
                op=claim.get('op')
                if op not in self.operations or claim.get('sign',1)<0:continue
                slots={k:str(v) for k,v in claim.items() if k in
                       ('actor','item','to','location','origin','shade','instrument','relation')}
                for k,val in slots.items():
                    if language.lexicon.word(val).has('object_ref','subject_ref'):
                        slots[k]=str(self.v.display(subject))
                if not slots:continue
                for prefix,terms in nested.arguments(self,op,slots,'?marker'):
                    yield (*prefix,('event','?marker',op),*terms,('stamp','?marker','?boundary'))

    def _reason(self,row,roles,op):
        # Bind the occurrence first. Motives and causal links belong to that
        # occurrence, even if another event has the same verb and actor.
        fields={k:str(v) for k,v in roles.items() if k not in
                ('phase','sign','relation','speaker','context')}
        _candidates=[c for c in self.v.claims
                     if c.op==op and not c.context and c.sign>=0]
        _embedded=False
        if not _candidates and roles.get('purpose'):
            # A wanting question ("why did X want to VERB?") binds
            # the embedded occurrence when the wanting verb itself
            # has no witnessed claim.
            _pop=self.v.language.lemma(str(roles['purpose']))
            _candidates=[c for c in self.v.claims
                         if c.op==_pop and not c.context and c.sign>=0]
            _embedded=bool(_candidates)
        for claim in _candidates:
            _mop=claim.op if _embedded else op
            bound=dict(claim.roles)
            slots=dict(fields)
            if _embedded:
                # The embedded claim's actor is often a garbled
                # inherited surface; only its patient constrains.
                slots={k:v for k,v in slots.items() if k=='item'}
            if 'to' in slots and 'to' not in bound and 'location' in bound:
                slots['location']=slots.pop('to')
            if roles.get('relation') and roles.get('location'):
                slots['relation']=str(roles['relation'])
            for prefix,terms in nested.arguments(self,_mop,slots,claim.uid):
                # An attempted/intended bound occurrence executes
                # under its own phase, not the default actual filter.
                _restrictions=prefix
                if claim.phase in ('attempted','intended','hypothetical',
                                   'prevented'):
                    _restrictions=(*prefix,
                                     ('phase',claim.uid,claim.phase))
                meaning=Proposition(_mop,tuple(t[2:] for t in terms),event=claim.uid,restrictions=_restrictions)
                for edge in (('causal_link','?answer','frame:'+claim.uid,'?kind','?direction'),
                             ('state','purpose_of',self.v.event_refs.get('frame:'+claim.uid,'!absent'),'?answer')):
                    _plan=meaning.plan('?answer',edge)
                    if claim.phase in ('attempted','intended',
                                       'hypothetical','prevented'):
                        _fid='frame:'+claim.uid
                        _plan=replace(_plan,constraints=tuple(
                            (('frame',_fid,t[2]) if t[0]=='event'
                             else (('frame_role' if t[0] in (
                                 'role','participant') else t[0]),
                                 _fid,*t[2:])
                             if len(t)>1 and t[1]==claim.uid else t)
                            for t in _plan.constraints))
                    yield Request(_plan,lesson=row.source,meaning=meaning)

    def _ordinal_request(self,index,op,tags,request,roles,words,lesson):
        """Join an ordinal noun phrase to the exact source event it scoped."""
        if index is None or request not in ('person','object'):return
        surface=key(' '.join(w.form for w in words))
        nouns={singular(w.form) for w in words
               if w.has('thing','food','container','noun_like') and not w.has('ordinal')}
        for ordinal in self.v.k.ordinals:
            if ordinal.index!=index or not ordinal.event:continue
            # Clause-level "first/last" orders occurrences.  Only an ordinal
            # attached to a nominal participant may identify that participant;
            # otherwise the ordinary chronological selector must remain in
            # control ("What did Peter eat first?").
            if ordinal.role not in ('item','to','location','origin','instrument'):
                continue
            event_id=ordinal.event.removeprefix('frame:')
            event=self.v.k._event_index.get(event_id)
            if not event:continue
            label=singular(key(self.v.display(ordinal.subject)))
            if nouns and label not in nouns:continue
            event_tags=self.v.language.tags(event.operator)
            compatible=(op==event.operator or
                self.v.language.lexicon.similarity(op,event.operator)>=.88 or
                bool(tags&{'receive','acquire'} and event_tags&{'give','pass','transfer'}) or
                bool(tags&{'give','pass','transfer'} and event_tags&{'give','pass','transfer'}))
            if not compatible:continue
            # Every overt resolved name must occur in this event. This keeps a
            # matching ordinal in another sentence from satisfying the query.
            participants=set(event.roles.values())
            anchors=set()
            for word in words:
                if word.has('interrogative','drop','ordinal','aux','cop'):continue
                if singular(word.form)==label:continue
                anchors.update(self.v.resolve(word.form,False))
            if any(x not in participants and x!=ordinal.subject for x in anchors):continue
            if request=='object':answer_role='item'
            elif tags&{'receive','acquire'}:answer_role='to'
            elif event.roles.get('to') and key(self.v.display(event.roles['to'])) in surface:
                answer_role='actor'
            elif event.roles.get('actor') and key(self.v.display(event.roles['actor'])) in surface:
                answer_role='to'
            elif any(w.has('prep:target') for w in words):answer_role='to'
            else:answer_role='actor'
            if answer_role not in event.roles:continue
            plan=(('event',event_id,event.operator),
                  ('ordinal_event',event_id,ordinal.role,index,
                   ordinal.subject,ordinal.scope),
                  ('role',event_id,answer_role,'?answer'))
            yield Request(QueryPlan(('?answer',),plan),lesson=lesson)

    def _acquired(self,q):
        """Compile a learned inverse construction into native constraints.

        Request words and their placement are supplied by language memory.
        This method only maps the resulting semantic port to the graph API.
        """
        language=getattr(self.v,'language',None)
        if not language:return False
        emitted=False
        question_tokens=tuple(tokens(q))
        all_tokens=tuple(w for chunk in language.lexicon.chunks(q) for w in chunk)
        context_at=next((i for i,w in enumerate(all_tokens)
                         if i>0 and w.has('context_link')),None)
        if context_at is not None:
            self.context=key(' '.join(w.form for w in all_tokens[context_at:]
                                      if not w.has('drop')))
            main=' '.join(w.form for w in all_tokens[:context_at])
            learned_tokens=tuple(w for chunk in language.lexicon.chunks(main) for w in chunk)
        else:
            main=q
            learned_tokens=all_tokens
        # A terminal temporal boundary modifies the clause, not the preceding
        # nominal.  Strip it before inverse construction analysis while keeping
        # its ordinal as an aggregation over the fluent history.  Genitives are
        # rendered explicitly so the nominal identity/owner join survives this
        # lossless re-expression.
        from .semantics import boundary as temporal_boundary
        endpoint,order=temporal_boundary(learned_tokens)
        if order and endpoint<len(learned_tokens):
            self.ordinal=0 if order=='initial' else -1
            learned_tokens=learned_tokens[:endpoint]
            # The cut can strand the boundary's own preposition and
            # determiner ("in the end" cut before the temporal head):
            # they belong to the stripped boundary phrase, not to a
            # stranded particle/preposition port of the matrix clause.
            while learned_tokens and (learned_tokens[-1].role()
                                      or learned_tokens[-1].has('drop')):
                learned_tokens=learned_tokens[:-1]
            def rendered(word):
                surface=word.form.capitalize() if word.proper else word.form
                return surface+"'s" if word.genitive else surface
            main=' '.join(rendered(word) for word in learned_tokens)+'?'
        # Discourse-later is the open end of a represented history.  It is
        # not a hard-coded phrase: the acquired lexical features provide all
        # three independent cues and a clause boundary explicitly excludes
        # comparative/embedded uses ("after X", "later than X").
        if (self.ordinal is None and not any(w.has('clause_link','comparison_link')
                                             for w in learned_tokens) and
                any({'sequence','after','time_ref'}.issubset(w.tags)
                    for w in learned_tokens)):
            self.ordinal=-1
        episode=language.scene.lex.data.get('semantic_compositions',{}).get(
            'episode_model',{})
        # Actual tool use is one occurrence. A potential use remains an
        # affordance. The agent, patient and instrument must share a witness.
        from .grounding import instrument_request
        use=instrument_request(language,learned_tokens)
        if use:
            action,fields=use
            yield from self.expand_event(action,fields,'instrument',lesson=language.base_source)
            return True
        meaning_relation=episode.get('operator_meaning_relation','')
        if meaning_relation and context_at is not None:
            induced=None
            for word in all_tokens[context_at+1:]:
                lemma=language.lemma(word.form)
                if language.effects(lemma):induced=lemma;break
                matches=[known for known in language.learned_effects
                         if language.lexicon.morph.root(word.form)==language.lexicon.morph.root(known) or
                         language.lexicon.similarity(word.form,known)>=.75 or
                         word.form.startswith(known)]
                if len(matches)==1:induced=matches[0];break
            if induced:
                for operator in self.ids(induced):
                    yield _state(meaning_relation,operator,'?answer',lesson=language.base_source)
                    return True
        # A relative description is a native join over two events.  Compile
        # it before the single-head proposal can promote a name or the word
        # "one" into a spurious predicate.
        relative=next((i for i,w in enumerate(learned_tokens)
                       if w.has('relative','defining')),None)
        operations=[(i,language.lemma(w.form)) for i,w in enumerate(learned_tokens)
                    if language.lemma(w.form) in self.operations]
        if relative is not None and len(operations)>=2:
            matrix_at,matrix=operations[0]
            aux=max((i for i,w in enumerate(learned_tokens[:matrix_at])
                     if w.has('aux','modal','cop')),default=-1)
            actor=phrase(w.form for w in learned_tokens[aux+1:matrix_at]
                         if not w.has('drop','skip'))
            marker=next((i for i,w in enumerate(learned_tokens[matrix_at+1:],matrix_at+1)
                         if w.role() in ('target','location','recipient') or
                         w.has('prep:target')),None)
            target=(phrase(w.form for w in learned_tokens[marker+1:]
                           if not w.has('drop','skip')) if marker is not None else '')
            if actor and target:
                role='to' if language.lexicon.word(matrix).has('give','pass','transfer') else 'item'
                yield from self.expand_event(matrix,{'actor':actor,role:target},'item',
                                             lesson=language.base_source)
                return True
        # Comparative quantities are a relation between two independently
        # resolved ledgers.  Shallow predicate induction often promotes the
        # measured noun or the comparison marker to the head, so recover the
        # ports directly from their learned categories before iterating those
        # competing proposals.
        qmark=next((i for i,w in enumerate(learned_tokens)
                    if w.has('quantity','quantifier')),None)
        comparison=next((i for i,w in enumerate(learned_tokens)
                         if w.has('comparison_link')),None)
        auxiliary=next((i for i,w in enumerate(learned_tokens)
                        if qmark is not None and i>qmark and w.has('aux','cop','modal')),None)
        if qmark is not None and comparison is not None and auxiliary is not None:
            matrix=next((i for i,w in enumerate(learned_tokens[auxiliary+1:comparison],auxiliary+1)
                         if language.lemma(w.form) in self.operations or
                         w.has('verb_like','motion','travel','remain')),None)
            unit=singular(phrase(w.form for w in learned_tokens[qmark+1:auxiliary]
                                 if not w.has('comparative','attribute','quantifier','drop','skip')))
            left=phrase(w.form for w in learned_tokens[auxiliary+1:matrix]
                        if not w.has('drop','skip')) if matrix is not None else ''
            right=phrase(w.form for w in learned_tokens[comparison+1:]
                         if not w.has('drop','skip'))
            if unit and left and right:
                for a,b in product(self.ids(left),self.ids(right)):
                    yield Request(QueryPlan(('?answer',),(
                        ('quantity',a,unit,'?left',unit),
                        ('quantity',b,unit,'?right',unit),
                        ('compute','minus','?left','?right','?answer'))),
                        lesson=language.base_source)
                return True
        # A balance and an event amount can share actor and unit. Ground
        # the matrix operator before deciding whether to read a ledger.
        if qmark is not None and auxiliary is not None and comparison is None:
            matrix=next((i for i,w in enumerate(learned_tokens[auxiliary+1:],auxiliary+1)
                         if language.lemma(w.form) in self.operations or
                         w.has('verb_like','motion','travel','remain')),None)
            # A sole unit noun may itself carry an attribute tag
            # (``oranges`` is also the colour word); filtering it out
            # left the ledger branch with an empty unit.
            unit=singular(phrase(w.form for w in learned_tokens[qmark+1:auxiliary]
                                 if not w.has('comparative','quantifier','drop','skip')
                                 and (not w.has('attribute')
                                      or len(learned_tokens[qmark+1:auxiliary])==1)))
            actor=phrase(w.form for w in learned_tokens[auxiliary+1:matrix]
                         if not w.has('drop','skip')) if matrix is not None else ''
            temporal=next((('before' if w.has('prep:before') else 'after',i)
                           for i,w in enumerate(learned_tokens)
                           if w.has('prep:before') or w.has('prep:after')),None)
            subjects=tuple(self.subjects(actor)) if actor else ()
            # A directional particle after the matrix verb (``give away``,
            # ``use up``) marks a bounded event amount rather than a stock
            # question.  The particle class is learned lexicon data, not a
            # word list in the mechanism.
            directional_particle=any(
                w.has('direction') and w.has('verb_particle')
                and not w.has('locative','prep:location')
                for w in learned_tokens[matrix+1:]) if matrix is not None else False
            if unit and matrix is not None and actor and directional_particle:
                matrix_op=language.lemma(learned_tokens[matrix].form)
                yield from self.expand_event(matrix_op,{'actor':actor,'item':unit},'amount',lesson=language.base_source)
                return True
            # ``How many oranges were in the basket after ...`` names the
            # container, whose stock is ledgered under its owner.  Resolve
            # through the container->owner mapping recorded at ingestion.
            mapped_subjects=()
            if unit and not any(self.v.k.quantity(s,unit,unit=unit) for s,_ in subjects):
                containers=getattr(self.v,'_ledger_containers',{})
                owners=[]
                for token in learned_tokens:
                    for container in self.ids(token.form):
                        owner=containers.get((container,unit))
                        if owner is not None and owner not in owners:owners.append(owner)
                if len(owners)==1:mapped_subjects=((owners[0],()),)
            # The broadened own/possession reading is only for ledgers
            # opened by acquisition (inexact opening fluent, e.g.
            # ``bought six fish ... kept the rest``).  Exact stock
            # ledgers keep the event-anchored reading, whose proof
            # cites every transition the amount depends on.
            fluent_subjects=mapped_subjects or subjects
            inexact_ledger=any(not row.exact
                               for s,_ in fluent_subjects
                               for row,_w in self.v.k.quantity(s,unit,unit=unit)) if unit else False
            if unit and fluent_subjects and matrix is not None and (mapped_subjects or (inexact_ledger and not learned_tokens[matrix].has('cop','direct_state') and learned_tokens[matrix].has('own_state','own','possession')) or learned_tokens[matrix].has('own_state')) and any(self.v.k.quantity(s,unit,unit=unit)
                                         for s,_ in fluent_subjects):
                subjects=fluent_subjects
                if temporal:
                    direction,at=temporal
                    anchor_tokens=learned_tokens[at+1:]
                    for subject,prefix in subjects:
                        for marker in self._markers(anchor_tokens,subject):
                            quantity=('quantity_window',subject,unit,'?answer',unit,
                                      '?start','?stop')
                            tests=(('compute','le' if direction=='after' else 'lower',
                                    '?start','?boundary',True),
                                   ('compute','greater' if direction=='after' else 'ge',
                                    '?stop','?boundary',True))
                            yield Request(QueryPlan(('?answer',),
                                (*prefix,*marker,quantity,*tests)),
                                lesson=language.base_source)
                    return True
                if self.ordinal is not None:
                    for subject,prefix in subjects:
                        if self.ordinal==0:
                            yield Request(QueryPlan(('?answer',),(*prefix,
                                ('historical_quantity',subject,unit,'?answer',unit,
                                 '?stamp'))),ordinal=0,lesson=language.base_source)
                        else:
                            yield Request(QueryPlan(('?answer',),(*prefix,
                                ('quantity',subject,unit,'?answer',unit))),
                                lesson=language.base_source)
                    return True
                is_scoped=any(w.has('ordinal','first','earliest','start',
                                 'last','latest','end') or
                           w.has('prep:origin','prep:target','prep:before','prep:after')
                           for w in learned_tokens[matrix+1:])
                if not is_scoped:
                    for subject,prefix in subjects:
                        # Anchor the quantity witness in the matrix
                        # event when one exists (``how many did Mia
                        # keep`` is witnessed by the keeping itself, not
                        # only by the fluent history): without it the
                        # proof's source closure omits that record and
                        # subset replay cannot reproduce the answer.
                        anchor_terms=()
                        matrix_op=language.lemma(learned_tokens[matrix].form) if matrix is not None else ''
                        if matrix_op and any(c.op==matrix_op and dict(c.roles).get('actor')==subject
                                             for c in self.v.claims):
                            anchor_terms=(('event','?event',matrix_op),
                                          ('role','?event','actor',subject))
                        yield Request(QueryPlan(('?answer',),(*prefix,*anchor_terms,
                            ('quantity',subject,unit,'?answer',unit))),
                            lesson=language.base_source)
                    return True
        # Parse matrix and boundary separately. A verb in the subordinate
        # clause cannot be promoted to the matrix predicate.
        boundary_at=next((i for i,w in enumerate(learned_tokens)
                          if w.role() in ('before','after')),None)
        anchor=None
        if boundary_at and qmark is None:
            stem=learned_tokens[:boundary_at]
            if (any(w.has('cop','direct_state','stable','state') for w in stem) and stem[0].has('interrogative')
                and not any(w.known and not w.has('cop','aux','modal','interrogative','state','equal')
                            and not w.proper and w.has('motion','travel','form:completed') for w in stem)):
                anchor=(learned_tokens[boundary_at].role(),learned_tokens[boundary_at+1:])
                main=' '.join(w.form for w in stem)+'?'
                learned_tokens=stem
        for row in language.questions(main):
            ordinal_word=next((w for w in learned_tokens
                               if w.has('ordinal','first','earliest','start',
                                        'last','latest','end')),None)
            if ordinal_word:
                # An ordinal inside a reconstructed role restricts that noun
                # phrase (``the second child``); it does not select the second
                # answer or event.  Only clause-level order markers remain an
                # answer aggregation instruction.
                role_surfaces=tuple(key(str(value)).split()
                                    for _,value in row.roles)
                nominal=any(ordinal_word.form.casefold() in surface
                            for surface in role_surfaces)
                self.ordinal=(None if nominal else
                    -1 if ordinal_word.has('last','latest','end') else
                    0 if ordinal_word.has('first','earliest','start') else
                    language.lexicon.ordinal.get(ordinal_word.form))
            roles=dict(row.roles)
            # Resolve the question predicate against the document's live
            # operation inventory, including reversible morphological
            # candidates.  A second, narrower lemma path here used to miss
            # unseen pairs such as ``pinned``/``pin`` even though the reader
            # had retained the correct event and participants.
            op=self.lex(row.operator)
            compatible=[known for known in self.operations
                        if language.lexicon.similarity(op,known)>=.88]
            if len(compatible)==1:op=compatible[0]
            # A subject-wh question whose shallow head swallowed a
            # following nominal as the predicate (``Who got the first
            # roll?`` -> head ``roll``) retargets to the first verb
            # after the wh/auxiliary span, which is the matrix verb.
            if learned_tokens and learned_tokens[0].has('interrogative'):
                verb_at=next((i for i,w in enumerate(learned_tokens)
                              if i>0 and (language.lemma(w.form) in self.operations
                                          or (w.known and w.has('verb_like','form:completed',
                                                               'motion','travel','predicates')))
                              and not w.has('aux','cop','modal','interrogative')),None)
                if (verb_at is not None
                        and all(w.has('aux','modal','drop','skip')
                                and not w.has('cop')
                                for w in learned_tokens[1:verb_at])
                        and language.lemma(learned_tokens[verb_at].form)!=op
                        and 'actor' not in roles):
                    op=language.lemma(learned_tokens[verb_at].form)
            # Aspectual embedding (``What did Mara begin polishing?``):
            # the matrix verb is an aspectual operator and the asked-about
            # event is the embedded inflected verb, exactly as statement
            # framing stores it.  Retarget when the matrix has no stored
            # occurrence but an embedded inflected form does; the overt
            # item surface naming that embedded form is the verb, not
            # the patient.
            if op not in self.operations:
                # Only an aspectual matrix may hand the predicate to an
                # embedded inflected form: an adjective that morphology
                # also treats as inflected (``green`` in ``remain
                # green``) must not be mistaken for an embedded verb.
                embedded_token=(next((w for w in learned_tokens
                                      if w.inflected
                                      and language.lemma(w.form) in self.operations
                                      and language.lemma(w.form)!=op),None)
                                 if language.lexicon.word(op).has('aspectual') else None)
                proper_head=False
                head_at=next((i for i,w in enumerate(learned_tokens)
                              if key(w.form)==key(str(row.operator))),None)
                if (embedded_token is None and head_at is not None
                        and learned_tokens[head_at].proper):
                    # The shallow head is a proper name (``Where did
                    # Miles sit?`` -> operator ``miles``): the matrix
                    # verb is the first known verb after it.
                    if head_at is not None:
                        embedded_token=next((w for w in learned_tokens[head_at+1:]
                                             if language.lemma(w.form) in self.operations
                                             and (w.inflected or w.known)
                                             and not w.has('aux','cop','modal')),None)
                        proper_head=embedded_token is not None
                if embedded_token is not None:
                    op=language.lemma(embedded_token.form)
                    if key(str(roles.get('item','')))==key(embedded_token.form):
                        roles.pop('item',None)
                    if proper_head and 'actor' not in roles:
                        roles['actor']=str(row.operator)
            tags=language.lexicon.word(op).tags
            request=row.requested
            from .binding import orient
            orient(language,learned_tokens,op,roles,request)
            # A nominal head can also have a verb sense. Reject an inverse
            # segmentation that swallowed the known predicate into its actor.
            if (op not in self.operations and request in ('location','object','person')
                    and set(roles)=={'actor'} and len(roles['actor'].split())>1):
                pieces=roles['actor'].split()
                root=language.lemma(pieces[-1])
                if (root in self.operations and language.lexicon.word(op).has('noun_like','thing')
                    and any(w.has('aux') for w in learned_tokens)):
                    roles={'actor':' '.join(pieces[:-1]),'item':row.operator}
                    op=root
                    tags=language.lexicon.word(op).tags
            # A shallow proposal can promote the subject noun to head
            # (``Where can customers reset …?`` -> operator
            # ``customers``, item ``reset``).  When that head has no
            # stored occurrence, retarget to the first live verb after
            # the auxiliary and rebuild the ports from its tail.
            if op not in self.operations:
                _verb_at=next((i for i,w in enumerate(learned_tokens)
                               if i>0 and language.lemma(w.form) in self.operations
                               and not w.has('aux','cop','modal','interrogative')),None)
                if _verb_at is not None:
                    _aux=max((i for i in range(_verb_at)
                              if learned_tokens[i].has('aux','cop','modal')),default=-1)
                    _actor_surf=phrase(w.form for w in learned_tokens[_aux+1:_verb_at]
                                       if not w.has('drop','skip'))
                    _ahead=_actor_surf.split()[-1:] if _actor_surf else []
                    _nominal_head=bool(_ahead and (
                        self._wtag(_ahead[0],'person','animate','thing','place',
                                   'container','food','noun_like')
                        or self.v.language.lexicon.word(_ahead[0]).proper))
                    if (_nominal_head
                            and (self.subjects(_actor_surf) or self.ids(_actor_surf))):
                        from .cardinality import complements as _complements
                        _tail=learned_tokens[_verb_at+1:]
                        _roles=_complements(
                            (w.form,'time' if (w.role()=='location' and j+1<len(_tail)
                                                and _tail[j+1].has('time','time_hint'))
                             else w.role(),
                             w.has('drop'),
                             w.has('relative','quote','conj','modal','negative')
                             or (w.has('clause_link')
                                 and w.role() not in ('before','after','time')))
                            for j,w in enumerate(_tail))
                        if _roles is not None and (_roles.get('item') or _roles.get('location')
                                                   or _roles.get('to')):
                            if roles.get('item/owner') and 'item/owner' not in _roles:
                                _roles['item/owner']=roles['item/owner']
                            roles={'actor':_actor_surf,**_roles}
                            op=language.lemma(learned_tokens[_verb_at].form)
                            tags=language.lexicon.word(op).tags
            # A time question over an aspect host (``When did Mira begin
            # painting the box?``) is answered by the host frame's own
            # temporal port; the content child need not carry it.
            if request=='time' and roles.get('actor'):
                actor_ids=self.ids(str(roles['actor']))
                if not actor_ids:
                    # The row orientation swallowed the aspectual matrix
                    # verb as the actor surface (``actor='begin'``);
                    # re-derive the holder from the tokens before it.
                    matrix_at=next((i for i,w in enumerate(learned_tokens)
                                    if language.lemma(w.form) in self.operations
                                    and not w.has('aux','cop','modal','interrogative')),None)
                    aux=max((i for i in range(matrix_at or 0)
                             if learned_tokens[i].has('aux','cop','modal')),default=-1)
                    if matrix_at is not None:
                        holder=phrase(w.form for w in learned_tokens[aux+1:matrix_at]
                                      if not w.has('drop','skip'))
                        actor_ids=self.ids(holder) if holder else ()
                # An aspectual host in the question (``begin painting``)
                # owns the asked time; the embedded event's own time
                # ports belong to later continuations.
                host_token=next((w for w in learned_tokens
                                 if w.has('aspectual')
                                 and language.lemma(w.form) in self.operations),None)
                if host_token is not None:
                    host_op=language.lemma(host_token.form)
                    for subject in actor_ids:
                        for claim in self.v.claims:
                            if claim.op!=host_op:continue
                            croles=dict(claim.roles)
                            if croles.get('actor')!=subject:continue
                            for port_name in ('time','before','after'):
                                if croles.get(port_name):
                                    yield Request(QueryPlan(('?answer',),(
                                        ('event','?event',host_op),
                                        ('role','?event','actor',subject),
                                        ('role','?event',port_name,'?answer'))),
                                        lesson=row.source)
                                    emitted=True
                    if emitted:continue
                for subject in actor_ids:
                    for claim in self.v.claims:
                        if claim.op!=op:continue
                        croles=dict(claim.roles)
                        if croles.get('actor')!=subject:continue
                        for port_name in ('time','before','after'):
                            if croles.get(port_name):
                                yield Request(QueryPlan(('?answer',),(
                                    ('event','?event',op),
                                    ('role','?event','actor',subject),
                                    ('role','?event',port_name,'?answer'))),
                                    lesson=row.source)
                                emitted=True
                if emitted:continue
            # Resultative after-boundary (``What did the cloth become
            # after Eno washed it?``): the asked value is the embedded
            # become-event's attribute/color port, anchored after the
            # boundary event — not an ``item`` of ``become``.
            if anchor and request in ('object','person') and roles.get('actor') \
                    and language.lexicon.word(op).has('state'):
                direction,anchor_words=anchor
                anchored=False
                for subject in self.ids(str(roles['actor'])):
                    for marker in self._markers(anchor_words,subject):
                        # Order the result event against the boundary:
                        # without the stamp test both become-events in
                        # the story match and the answer is ambiguous.
                        ordering=(('stamp','?event','?estamp'),
                                  ('compute','ge' if direction=='after' else 'le',
                                   '?estamp','?boundary',True))
                        for port_name in ('attribute','color'):
                            yield Request(QueryPlan(('?answer',),(
                                ('event','?event',op),
                                ('role','?event','actor',subject),
                                ('role','?event',port_name,'?answer'),
                                *marker,*ordering)),lesson=row.source)
                            anchored=True
                if anchored:
                    emitted=True
                    continue
            self.negative=(request=='truth' and (roles.get('sign')==-1 or 'negative' in row.flags or 'neg' in row.flags))
            episode=language.scene.lex.data.get('semantic_compositions',{}).get(
                'episode_model',{})
            property_relations={str(emit.get('relation')) for rule in
                language.scene.lex.data.get('semantic_rules',())
                for emit in rule.get('emit',()) if isinstance(emit.get('relation'),str)}
            ordinal_requests=tuple(self._ordinal_request(
                self.ordinal,op,tags,request,roles,learned_tokens,row.source))
            if ordinal_requests:
                yield from ordinal_requests
                emitted=True
                continue
            # A goal/intention question (``What did Zara want to bake?``)
            # asks inside the intended content frame linked to its matrix
            # claim by a content edge.  Traversing that edge keeps the
            # embedded event's own roles addressable instead of demanding
            # an ``item`` on the matrix verb.
            goal_at=next((i for i,w in enumerate(learned_tokens)
                          if w.has('goal_link')),None)
            if goal_at is not None and roles.get('actor') and op in self.operations and request!='truth':
                pool=[w for w in learned_tokens[goal_at+1:]
                      if w.known and not w.has('aux','cop','modal')]
                # The embedded predicate is the action, not the first known
                # nominal: prefer an operation/inflected/verb-like form.
                embedded=next((w for w in pool
                               if language.lemma(w.form) in self.operations
                               or w.has('verb_like','predicates','motion','travel','action')
                               or w.inflected),pool[0] if pool else None)
                if embedded is not None:
                    eop=language.lemma(embedded.form)
                    overt={k:v for k,v in roles.items()
                           if k not in ('actor','purpose','relation','phase','sign')}
                    first_port='item' if request=='object' and 'item' not in overt else 'to'
                    # Every represented port of the embedded frame is a
                    # legitimate answer channel (``for`` may surface as
                    # ``to`` or ``purpose`` depending on the reading).
                    ports=[first_port]
                    for extra in ('to','purpose'):
                        if extra in ports:continue
                        if any(extra in dict(f.roles) for f in self.v.k.frames.values()
                               if f.predicate==eop):ports.append(extra)
                    # The parent operator is the wanting predicate
                    # before the goal link, not the embedded verb the
                    # shallow proposal promoted to head.  When no
                    # claim stores that parent with a purpose port,
                    # the flattened shape uses the wrapper operator
                    # curriculum data declares for goal attempts.
                    _parent_op=op
                    if goal_at>0:
                        _pt=learned_tokens[goal_at-1]
                        if (not _pt.has('aux','cop','modal','drop',
                                        'interrogative')
                                and not _pt.has(
                                    'person','animate','thing','place',
                                    'noun_like','container','food',
                                    'person_ref','subject_ref',
                                    'object_ref')):
                            _cand=language.lemma(_pt.form)
                            if _cand and _cand!=eop:_parent_op=_cand
                    _flat_op=_parent_op
                    if not any(c.op==_parent_op
                               and 'purpose' in dict(c.roles)
                               for c in self.v.claims):
                        _wrap=(language.scene.lex.data.get(
                            'semantic_compositions',{}).get(
                            'purpose_wrapper',{}).get('operator',''))
                        if (_wrap and any(
                                c.op==_wrap and 'purpose' in dict(c.roles)
                                for c in self.v.claims)):
                            _flat_op=_wrap
                    emitted_content=False
                    for holder in self.ids(str(roles['actor'])):
                        constraints=[]
                        for role_name,surface in overt.items():
                            for ident in self.ids(str(surface)):
                                constraints.append(('frame_role','?child',role_name,ident))
                        for port in ports:
                            extra=()
                            if port!='item' and 'item' not in overt:
                                extra=(('frame_role','?child','item','?child_item'),)
                            # The phase term names the child's realization
                            # mode (attempted/intended) so frame matching
                            # admits the content frame instead of requiring
                            # an actualized occurrence.
                            terms=[('event','?parent',_parent_op),('role','?parent','actor',holder),
                                   ('content','?parent','?child'),('frame','?child',eop),
                                   ('phase','?child','?phase'),
                                   *constraints,*extra,('frame_role','?child',port,'?answer')]
                            yield Request(QueryPlan(('?answer',),tuple(terms)),lesson=row.source)
                            emitted_content=True
                        # Flattened goal shape (``want(item,purpose)`` with
                        # no child frame or content link) is the other
                        # stored form; compete with the flat reading too.
                        for purpose_id in self.ids(embedded.form):
                            flat=[('event','?event',_flat_op),('role','?event','actor',holder),
                                  ('role','?event','purpose',purpose_id),
                                  ('role','?event',first_port,'?answer')]
                            yield Request(QueryPlan(('?answer',),tuple(flat)),lesson=row.source)
                    if emitted_content:
                        emitted=True
                        continue
            # Select the bearer of an extreme quantity before possession's
            # ordinary owner inverse can consume the same surface proposal.
            comparative=next((i for i,w in enumerate(learned_tokens)
                              if w.has('comparative') and not w.has('comparison_link')),None)
            if request=='person' and comparative is not None:
                boundary=next((i for i,w in enumerate(learned_tokens[comparative+1:],comparative+1)
                               if w.has('aux','cop')),len(learned_tokens))
                unit=self._singular(phrase(w.form for w in learned_tokens[comparative+1:boundary]
                                     if not w.has('attribute','quantifier','comparative','drop','skip')))
                directions=language.scene.lex.data.get('directions',{})
                degree=learned_tokens[comparative].form
                sense=next((name for name,forms in directions.items()
                            if degree in {str(x).casefold() for x in forms}),None)
                parties={x.subject for x in self.v.k.quantities
                         if x.dimension==unit and x.active(self.v.k.now)}
                if sense is not None and len(parties)>1:
                    _inc=language.lexicon.data.get('frequency_changes',{}).get(sense)=='add'
                    yield Request(QueryPlan(('?answer',),(
                        ('quantity','?answer',unit,'?left',unit),
                        ('quantity','?rival',unit,'?right',unit),
                        ('compute','greater' if _inc else 'lower',
                         '?left','?right',True))),lesson=row.source)
                    return True
            affordance_states=any(s.relation in {
                episode.get('affordance_relation',''),episode.get('user_relation','')}
                for s in self.v.k.states)
            if (op==language.lemma(episode.get('use_operator','')) and
                    request=='object' and roles.get('actor') and
                    episode.get('user_relation')):
                for actor in self.ids(str(roles['actor'])):
                    yield _state(episode['user_relation'],'?answer',actor,
                                 lesson=row.source)
                    emitted=True
                if emitted:continue
            if (op==language.lemma(episode.get('use_operator','')) and
                    affordance_states):
                affordance=episode.get('affordance_relation','')
                user_relation=episode.get('user_relation','')
                if request=='person' and roles.get('item') and user_relation:
                    for tool,prefix in self.subjects(str(roles['item'])):
                        yield _state(user_relation,tool,'?answer',prefix=prefix,lesson=row.source)
                        emitted=True
                    continue
                if request=='object' and roles.get('item') and affordance:
                    for tool,prefix in self.subjects(str(roles['item'])):
                        yield _state(affordance,tool,'?answer',prefix=prefix,lesson=row.source)
                        emitted=True
                    continue
                if request=='object' and affordance:
                    marker=next((i for i,w in enumerate(learned_tokens)
                                 if w.has('goal_link','prep:target','prep:purpose')),None)
                    purpose=(phrase(w.form for w in learned_tokens[marker+1:]
                                    if not w.has('drop','skip')) if marker is not None else '')
                    for meaning in self.ids(purpose):
                        yield _state(affordance,'?answer',meaning,lesson=row.source)
                        emitted=True
                    if purpose:continue
            if (request=='truth' and roles.get('actor') and
                    any(w.has('cop') for w in learned_tokens) and
                    any(w.has('attribute') and language.lemma(w.form)==op for w in learned_tokens)
                    and any(c.op==op for c in self.v.claims) and
                    any(r.relation=='condition' for r in self.v.k.states) and
                    not any(r.relation=='attribute' and
                            language.lemma(key(self.v.display(r.value)))==op
                            for r in self.v.k.states)):
                for subject,target in product(self.ids(str(roles['actor'])),self.ids(op)):
                    yield _state('condition',subject,target,select=subject,polar=True,
                                 negate=self.negative,lesson=row.source)
                emitted=True
                continue
            if request=='reason':
                yield from self._reason(row,roles,op)
                emitted=True
                continue
            # A purpose-marked target of perception can be recovered from a
            # prior actor/object/place episode even when the later clause
            # elides that target (hide X at L ... look at L / look for X).
            # The target remains a live denotation and both events are joined
            # by actor, place, and temporal order; no lexical story pattern or
            # guessed role is written into the world model.
            if (request=='location' and roles.get('actor') and
                    tags & {'perceive'} and 'goal_link' in row.flags):
                target_surface=str(roles.get('item') or roles.get('to') or
                                   roles.get('purpose') or '')
                targets=(self.reference_domain(target_surface) or
                         self.ids(target_surface)) if target_surface else ()
                actors=self.ids(str(roles['actor']))
                emitted_plans=set()
                bridged=False
                for actor in actors:
                    for current in self.v.claims:
                        now=dict(current.roles)
                        if current.op!=op or current.context or current.sign<0:continue
                        actor_domain={x for x,_ in self.v.identity_domains.get(
                            current.uid,{}).get('actor',
                            self.v.k.binding_options(now.get('actor')) or ((now.get('actor'),1.),))}
                        if actor not in actor_domain:continue
                        for current_place in ('location','to'):
                            if not now.get(current_place):continue
                            for prior in self.v.claims:
                                old=dict(prior.roles)
                                if (prior.time>=current.time or prior.context or prior.sign<0 or
                                        not old.get('item')):continue
                                old_actors={x for x,_ in self.v.identity_domains.get(
                                    prior.uid,{}).get('actor',
                                    self.v.k.binding_options(old.get('actor')) or ((old.get('actor'),1.),))}
                                old_items={x for x,_ in self.v.identity_domains.get(
                                    prior.uid,{}).get('item',
                                    self.v.k.binding_options(old.get('item')) or ((old.get('item'),1.),))}
                                if actor not in old_actors or not old_items.intersection(targets):continue
                                for old_place in ('location','to'):
                                    if old.get(old_place)!=now[current_place]:continue
                                    signature=(prior.op,current_place,old_place,actor,targets)
                                    if signature in emitted_plans:continue
                                    emitted_plans.add(signature)
                                    terms=(
                                        ('event','?event',op),
                                        ('role','?event','actor',actor),
                                        ('role','?event',current_place,'?answer'),
                                        ('stamp','?event','?now'),
                                        ('event','?context_event',prior.op),
                                        ('role','?context_event','actor',actor),
                                        ('role','?context_event','item','?target'),
                                        ('role','?context_event',old_place,'?answer'),
                                        ('stamp','?context_event','?before'),
                                        ('denotes','?target',target_surface,*targets),
                                        ('compute','lower','?before','?now',True),
                                    )
                                    yield Request(QueryPlan(('?answer',),terms),lesson=row.source)
                                    emitted=True;bridged=True
                if bridged:continue
            path_operators={event.operator for step in self.v.k.paths
                            if (event:=self.v.k._event_index.get(
                                step.event.removeprefix('frame:')))}
            if (request=='location' and roles.get('actor') and
                    (op in path_operators or tags & {'motion','travel','move_item'})):
                stage=('origin' if 'prep:origin' in row.flags else
                       'destination' if 'prep:target' in row.flags else
                       'waypoint' if row.flags&{'prep:location','locative'} else
                       'destination' if tags&{'motion','travel'} else None)
                if stage:
                    for actor in self.ids(str(roles['actor'])):
                        item_ids=(self.ids(str(roles['item']))
                                  if roles.get('item') else (None,))
                        for item in item_ids:
                            if roles.get('item') and item is None:continue
                            actor_term=('role' if actor in self.v.k.collections
                                        else 'participant','?event','actor',actor)
                            mover=(item if item and tags&{'move_item','give','pass','transfer'}
                                   else actor if actor in self.v.k.collections
                                   else '?path_mover')
                            plan=(('event','?event',op),actor_term,
                                  *((('role','?event','item',item),) if item else ()),
                                  ('path','?event',mover,'?answer',stage,'?path_index'))
                            yield Request(QueryPlan(('?answer',),plan),ordinal=self.ordinal,
                                          lesson=row.source)
                            emitted=True
                    if emitted:continue
            if (request=='object' and roles.get('location')
                    and not roles.get('actor') and not roles.get('item')
                    and not roles.get('location_attribute')
                    and tags & {'remain','stable','cop'}):
                # Contents of a place: any entity located there,
                # however it arrived (placed, kept, lying).  The
                # qualified spatial relation expresses exactly that
                # port with its witnessed relation qualifier.
                _loc_surface=str(roles['location'])
                if roles.get('location/landmark'):
                    _loc_surface=' '.join(x for x in (
                        _loc_surface,str(roles.get('location/relation') or ''),
                        str(roles['location/landmark'])) if x)
                _place_ids={x for x,_ in self.subjects(_loc_surface)}
                _same_op_here=any(
                    _c.op==op and dict(_c.roles).get('location') in _place_ids
                    for _c in self.v.claims)
                if not _same_op_here:
                    _marker=str(roles.get('relation') or '')
                    for _place,_prefix in self.subjects(_loc_surface):
                        for req in self._spatial('?answer',_place,_marker):
                            yield replace(req,plan=replace(
                                req.plan,constraints=(*_prefix,*req.plan.constraints)))
                            emitted=True
                # The witnessed located occurrence of the question's
                # own predicate, and of any other predicate that
                # placed a participant at this place: the located
                # participant port is the answer either way.
                for _claim in self.v.claims:
                    if _same_op_here and _claim.op!=op:continue
                    if (_claim.op!=op
                            and not language.has(_claim.op,'remain','stable')):continue
                    _cr=dict(_claim.roles)
                    if _cr.get('location') not in _place_ids:continue
                    _slot=('item' if _cr.get('item') else
                           'actor' if _cr.get('actor') else None)
                    if not _slot:continue
                    _fixed={'location':str(roles['location'])}
                    if _cr.get('relation'):
                        _fixed['relation']=str(roles.get('relation') or
                                                self.v.display(_cr['relation']))
                    yield from self.expand_event(
                        _claim.op,_fixed,_slot,lesson=row.source,
                        answer_shape='entity')
                    emitted=True
                if emitted:continue
            if request=='object' and episode.get('instrument_relation') and not roles.get('actor'):
                embedded=next((i for i,w in enumerate(learned_tokens)
                               if i>0 and w.has('motion','travel') and
                               language.lemma(w.form)!=op),None)
                if embedded is not None:
                    objects=language.lexicon.parts(learned_tokens[embedded+1:])
                    if objects:
                        target=language._surface(objects[-1])
                        for goal in self.ids(target):
                            yield _state(episode['instrument_relation'],'?answer',goal,
                                         lesson=row.source)
                            emitted=True
                        continue
            # Possession is a state even when expressed through an event-like
            # surface construction.  Compile inverse ports to the same owner
            # fluent written by reading and by induced transfer effects.
            if request=='truth' and tags & {'goal','objective'} and roles.get('purpose'):
                # Control links preserve an intended action as content, not
                # a factual event. Both participant and patient are required.
                actor=roles.get('actor')
                item=roles.get('item')
                for a in self.ids(str(actor)):
                    for obj in self.ids(str(item)) if item else (None,):
                        plan=(('event','?event',op),('role','?event','actor',a),
                              ('content','?event','?embedded'),
                              ('frame','?embedded',language.lemma(roles['purpose'])),
                              ('phase','?embedded','attempted'),('frame_role','?embedded','actor',a))
                        if obj:plan+= (('frame_role','?embedded','item',obj),)
                        yield Request(QueryPlan(('?event',),plan),polar=True,lesson=row.source)
                        emitted=True
                continue
            if 'own_state' in tags:
                if request=='object' and row.flags & {'negative','neg'}:
                    neg_at=next((i for i,w in enumerate(learned_tokens)
                                 if w.has('neg','negative')),None)
                    aux_at=next((i for i,w in enumerate(learned_tokens)
                                 if w.has('aux','modal')),None)
                    if neg_at is not None and aux_at is not None and aux_at<neg_at:
                        bearer=phrase(w.form for w in learned_tokens[aux_at+1:neg_at]
                                      if not w.has('drop','skip','attribute'))
                        if bearer:roles['actor']=bearer
                if request=='person' and roles.get('item'):
                    description=' '.join(str(roles[k]) for k in ('shade','attribute','item') if roles.get(k))
                    for item,prefix in self.subjects(description):
                        yield _state('owner',item,'?answer',prefix=prefix,lesson=row.source)
                        emitted=True
                    continue
                if request=='object' and roles.get('actor'):
                    denied=('negative' in row.flags or 'neg' in row.flags)
                    # A wh kind noun classifies the answer: when this
                    # event's content port carries a referent in that
                    # kind, the content — not the owned container —
                    # is the requested object.
                    _op_at=next((i for i,w in enumerate(learned_tokens)
                                 if language.lemma(w.form)==op),len(learned_tokens))
                    _wants=set()
                    for _w in learned_tokens[:_op_at]:
                        if _w.has('aux','modal','cop','drop','skip',
                                  'interrogative','definite','indefinite'):
                            continue
                        if key(_w.form) not in {key(str(x)) for x in roles.values()}:
                            _wants.add(key(_w.form))
                            _wants.update(language.lexicon.classes(_w.form))
                    _owners=self.ids(str(roles['actor']))
                    _content_ok=False
                    if _wants:
                        for _claim in self.v.claims:
                            if _claim.op!=op:continue
                            _cr=dict(_claim.roles)
                            if _cr.get('actor') not in _owners:continue
                            _content=_cr.get('item/content')
                            if not _content:continue
                            _clabel=key(self.v.display(_content))
                            _cclasses={_clabel,*language.lexicon.classes(_clabel),
                                       *[key(self.v.display(s.value))
                                         for s in self.v.state('kind',_content)]}
                            if _cclasses&_wants:
                                _content_ok=True;break
                    if _content_ok:
                        yield from self.expand_event(
                            op,{'actor':str(roles['actor'])},'item/content',
                            lesson=row.source,answer_shape='entity')
                        emitted=True
                        continue
                    for owner in _owners:
                        req=_state('owner','?answer',owner,lesson=row.source)
                        yield Request(req.plan,negate=denied,lesson=row.source)
                        emitted=True
                    continue
                if (request=='truth' and roles.get('actor') and roles.get('item') and
                        not roles.get('amount')):
                    for owner,item in product(self.ids(str(roles['actor'])),
                                              self.subjects(str(roles['item']))):
                        anchor_time=None
                        if context_at is not None:
                            anchor_ops=[language.lemma(w.form) for w in all_tokens[context_at+1:]
                                        if language.lemma(w.form) in self.operations]
                            anchor=next((c for c in self.v.claims if c.op in anchor_ops and
                                         dict(c.roles).get('actor')==owner),None)
                            if anchor:anchor_time=anchor.time
                        if anchor_time is None:
                            yield _state('owner',item[0],owner,select=item[0],polar=True,
                                         lesson=row.source)
                        else:
                            yield Request(QueryPlan((item[0],),(
                                ('state','owner',item[0],owner,anchor_time),)),
                                polar=True,lesson=row.source)
                        emitted=True
                    continue
            if (request=='person' and
                    op==language.lemma(episode.get('receive_operator','')) and
                    roles.get('item')):
                for item,prefix in self.subjects(str(roles['item'])):
                    yield _state('recipient',item,'?answer',prefix=prefix,lesson=row.source)
                    yield _state('owner',item,'?answer',prefix=prefix,lesson=row.source)
                    emitted=True
                continue
            if (request=='location' and tags & {'perceive','search'} and
                    roles.get('actor') and row.flags & {'future'}):
                marker=next((i for i,w in enumerate(learned_tokens)
                             if w.role()=='purpose' or w.has('prep:purpose')),None)
                stop=next((i for i,w in enumerate(learned_tokens[marker+1:],marker+1)
                           if w.has('ordinal','time_ref')),
                          len(learned_tokens)) if marker is not None else 0
                target=(phrase(w.form for w in learned_tokens[marker+1:stop]
                               if not w.has('drop','skip')) if marker is not None else '')
                for subject in self.ids(target):
                    yield _state('location',subject,'?answer',
                                 context=key(str(roles['actor'])),lesson=row.source)
                    emitted=True
                if target:continue
            if (request=='truth' and tags & {'remain','stable'} and
                    roles.get('actor') and roles.get('item') and
                    language.lexicon.word(str(roles['item'])).has('color','attribute')):
                relation=('color' if language.lexicon.word(str(roles['item'])).has('color')
                          else 'attribute')
                for subject,target in product(self.ids(str(roles['actor'])),
                                              self.ids(str(roles['item']))):
                    yield _state(relation,subject,target,select=subject,polar=True,
                                 lesson=row.source)
                    emitted=True
                continue
            if request=='truth' and roles.get('amount') and tags & {'motion','travel'}:
                amount=language.scalar(roles['amount'])
                event_roles={k:str(v) for k,v in roles.items()
                             if k not in ('relation','phase','sign')}
                if amount is not None:event_roles['amount']='?magnitude'
                for req in self.expand_event(op,event_roles,'',lesson=row.source):
                    if amount is None:continue
                    # Values mentioned only by a question are literals,
                    # not identities that need a matching source noun.
                    extra=(('scalar','?magnitude','?number'),('compute','equal','?number',amount,True))
                    yield replace(req,plan=replace(req.plan,constraints=req.plan.constraints+extra))
                    emitted=True
                continue
            if (request=='truth' and roles.get('location') and roles.get('relation')
                    and op in self.operations and tags & {'remain','stable'} and 'cop' not in tags):
                yield from self.expand_event(op,{k:v for k,v in roles.items()
                    if k not in ('phase','sign')},'',lesson=row.source)
                emitted=True
                continue
            if (request=='truth' and tags & {'remain','stable'} and
                    roles.get('actor') and roles.get('location')):
                matrix=next((i for i,w in enumerate(learned_tokens)
                             if language.lemma(w.form)==op),None)
                aux=max((i for i,w in enumerate(learned_tokens[:matrix])
                         if w.has('aux','modal','cop')),default=-1) if matrix is not None else -1
                described=phrase(w.form for w in learned_tokens[aux+1:matrix]
                                 if not w.has('drop','skip')) if matrix is not None else str(roles['actor'])
                marker=next((i for i,w in enumerate(learned_tokens[matrix+1:],matrix+1)
                             if w.role()=='location'),None) if matrix is not None else None
                landmark=phrase(w.form for w in learned_tokens[marker+1:]
                                if not w.has('drop','skip')) if marker is not None else str(roles['location'])
                for subject,prefix in self.subjects(described):
                    for target,landmark_prefix in self.subjects(landmark):
                        yield _state('location',subject,target,select=subject,
                                     prefix=(*prefix,*landmark_prefix),
                                     polar=True,lesson=row.source)
                        emitted=True
                continue
            if (request=='person' and roles.get('possessor') and
                    str(roles.get('item','')) in property_relations):
                candidates=unique(c.op for c in self.v.claims
                                  if dict(c.roles).get('shade'))
                for candidate in candidates:
                    yield from self.expand_event(candidate,
                        {'item':str(roles['possessor'])},'actor',lesson=row.source)
                    emitted=True
                if candidates:continue
            if request=='order':
                anchors=[]
                for claim in self.v.claims:
                    if claim.op!=op:continue
                    bound=dict(claim.roles);valid=True
                    for role,value in roles.items():
                        if role not in ('actor','item','to','location'):continue
                        ids=self.ids(str(value))
                        if ids and bound.get(role) not in ids:valid=False;break
                    if valid:anchors.append(claim)
                for anchor in anchors:
                    for candidate in self.operations:
                        if candidate==anchor.op:continue
                        yield Request(QueryPlan(('?answer',),(
                            ('event','?answer',candidate),
                            ('stamp','?answer','?tick'),
                            ('compute','ge','?tick',anchor.time,True))),
                            ordinal=0,lesson=row.source)
                        emitted=True
                if anchors:continue
            matrix=next((i for i,w in enumerate(learned_tokens)
                         if language.lemma(w.form)==op),None)
            if matrix is not None and roles.get('actor'):
                aux=max((i for i,w in enumerate(learned_tokens[:matrix])
                         if w.has('aux','modal','cop')),default=-1)
                surface=phrase(w.form for w in learned_tokens[aux+1:matrix]
                               if not w.has('drop','skip','interrogative'))
                words=learned_tokens[aux+1:matrix]
                if (surface and len(surface.split())>1 and
                        all(w.proper or w.has('person_ref','subject_ref','drop') for w in words)):
                    roles['actor']=surface
            if op=='state':
                relation=str(roles.pop('relation',''))
                answer_role=str(roles.pop('answer_role',''))
                qualifier=str(roles.pop('qualifier',''))
                context=str(roles.pop('context','') or roles.pop('speaker',''))
                actor=roles.get('actor'); value=roles.get('value')
                possessive=re.search(r"((?:[\w-]+['’]s\s+)+[^?]+)",main,re.I)
                possessive_actor=''
                if possessive:
                    pieces=re.findall(r"[\w-]+(?:['’]s)?",possessive.group(1))
                    pieces=[p.casefold().replace('’',"'") for p in pieces]
                    if pieces and key(pieces[-1])==key(relation):
                        pieces.pop()
                        if pieces and pieces[-1].endswith("'s"):
                            pieces[-1]=pieces[-1][:-2]
                    possessive_actor=' '.join(pieces)
                if answer_role=='value' and possessive_actor:
                    actor=roles['actor']=possessive_actor
                if (answer_role=='value' and (not actor or relation!='location') and
                        any(w.has('prep:location') for w in learned_tokens) and
                        not any(w.has('ordinal','earliest','latest','end') for w in learned_tokens)):
                    cop=max((i for i,w in enumerate(learned_tokens)
                             if w.has('cop')),default=-1)
                    described=phrase(w.form for w in learned_tokens[cop+1:]
                                     if not w.has('drop','skip'))
                    if possessive_actor:described=possessive_actor
                    if described:actor=roles['actor']=described
                # In a passive event question the copula contributes tense
                # and voice, not identity.  Recover the independently stored
                # event predicate and its relational port.  This is driven by
                # the learned token/event inventory (rename may be replaced
                # by any acquired predicate), never by a phrase template.
                embedded_at=next((i for i,w in enumerate(learned_tokens)
                                  if language.lemma(w.form) in self.operations and
                                  language.lemma(w.form)!='be'),None)
                embedded=(language.lemma(learned_tokens[embedded_at].form)
                          if embedded_at is not None else None)
                relation_port=next(
                    (_PLACE_ROLE.get(f[5:],f[5:]) for f in sorted(row.flags)
                     if f.startswith('prep:')
                     and _PLACE_ROLE.get(f[5:],f[5:]) in
                     ('origin','to','location','with','purpose','actor',
                      'cause','time','before','after')),None)
                if (embedded and relation_port and answer_role=='actor' and value):
                    # Preserve the full passive patient constituent.  The
                    # shallow semantic proposal can legitimately identify
                    # its head (ship), but it must not discard an overt
                    # restriction (old ship) before reference resolution.
                    boundary=max((i for i,w in enumerate(learned_tokens[:embedded_at])
                                  if w.has('aux','cop','modal')),default=-1)
                    patient=phrase(w.form for w in learned_tokens[boundary+1:embedded_at]
                                   if not w.has('drop','skip')) or str(value)
                    for subject,prefix in self.subjects(patient):
                        port=relation_port
                        yield Request(QueryPlan(('?answer',),(
                            *prefix,
                            ('event','?event',embedded),
                            ('role','?event','item',subject),
                            ('role','?event',port,'?answer')),
                            answer_shape='entity'),lesson=row.source)
                        emitted=True
                    continue
                if answer_role=='value' and actor:
                    temporal_ordinal=self.ordinal
                    for subject,prefix in self.subjects(str(actor)):
                        if anchor:
                            direction,words=anchor
                            for marker in self._markers(words,subject):
                                terms=window(scoped(key(context),relation),subject,'?answer',direction,marker)
                                yield Request(QueryPlan(('?answer',),(*prefix,*terms)),lesson=row.source)
                            emitted=True
                            continue
                        if temporal_ordinal in (0,-1) and not context:
                            endpoint='initial' if temporal_ordinal==0 else 'final'
                            yield Request(QueryPlan(('?answer',),(*prefix,
                                ('boundary_state',relation,subject,'?answer',endpoint))),
                                lesson=row.source)
                            emitted=True
                            continue
                        if 'tense:past' in row.flags:
                            name=(key(context)+'::' if context else '')+relation
                            yield Request(QueryPlan(('?answer',),(*prefix,
                                ('historical_state',name,subject,'?answer','?stamp'))),
                                ordinal=temporal_ordinal,lesson=row.source)
                        elif temporal_ordinal is None:
                            yield _state(relation,subject,'?answer',prefix=prefix,context=key(context),
                                         lesson=row.source)
                        else:
                            name=(key(context)+'::' if context else '')+relation
                            yield Request(QueryPlan(('?answer',),(*prefix,
                                ('historical_state',name,subject,'?answer','?stamp'))),
                                ordinal=temporal_ordinal,lesson=row.source)
                        emitted=True
                elif answer_role=='actor' and value:
                    for target in self.ids(str(value)):
                        constraint=(('boundary_state',relation,'?answer',target,
                                     'initial' if self.ordinal==0 else 'final')
                                    if self.ordinal in (0,-1) and not context else
                                    ('historical_state',relation,'?answer',target,'?stamp')
                                    if 'tense:past' in row.flags else
                                    ('state',relation,'?answer',target))
                        yield Request(QueryPlan(('?answer',),(constraint,)),lesson=row.source)
                        emitted=True
                elif request=='truth' and actor and value:
                    for subject,target in product(self.ids(str(actor)),self.ids(str(value))):
                        if self.ordinal in (0,-1) and not context:
                            endpoint='initial' if self.ordinal==0 else 'final'
                            yield Request(QueryPlan((subject,),(('boundary_state',relation,
                                subject,target,endpoint),)),polar=True,
                                negate=self.negative,lesson=row.source)
                        elif 'tense:past' in row.flags and not context:
                            yield Request(QueryPlan((subject,),(('historical_state',relation,subject,
                                target,'?stamp'),)),polar=True,negate=self.negative,lesson=row.source)
                        elif relation=='location' and qualifier and not context:
                            yield from self._spatial(subject,target,qualifier,polar=True)
                        else:
                            yield _state(relation,subject,target,select=subject,
                                         polar=True,negate=self.negative,context=key(context),lesson=row.source)
                            if relation=='condition':
                                # The same predicative state may be stored
                                # under the attribute relation (copular
                                # reconstruction) rather than condition
                                # (event semantics); both channels compete.
                                yield _state('attribute',subject,target,select=subject,
                                             polar=True,negate=self.negative,context=key(context),lesson=row.source)
                        emitted=True
                continue
            if (request=='number'
                    and (any(w.has('remain','stable') for w in learned_tokens)
                         or language.has(op,'remain','stable'))):
                # Remainder ledger: a stay/remain/left quantity with
                # no witnessed amount is the conserved stock of its
                # dimension — earliest measured acquisition minus
                # later measured outflows (plus any later acquisitions
                # by the same operator), all grounded in claims.
                _role_surfaces={key(str(v)) for _rk,v in roles.items()
                                if _rk in ('actor','to','location','origin')}
                _dims=[]
                # The counted noun phrase directly after the quantifier
                # names the dimension first, head last content token.
                _qmark=next((i for i,w in enumerate(learned_tokens)
                             if w.has('quantity','quantifier')),None)
                if _qmark is not None:
                    _span=[]
                    for _w in learned_tokens[_qmark+1:]:
                        if _span and _w.has('aux','cop','modal','remain','stable',
                                            'verb_like') :
                            break
                        if _w.has('drop','skip','definite','indefinite'):
                            continue
                        _span.append(_w)
                    _span_dims=[self._singular(_span[-1].form)] if _span else []
                    _span_dims+=[self._singular(_w.form) for _w in _span[:-1]]
                    for _f in _span_dims:
                        if _f and _f not in _dims:
                            _dims.append(_f)
                for _w in learned_tokens:
                    if _w.has('aux','modal','cop','drop','skip','interrogative',
                              'definite','indefinite','number','quantifier',
                              'comparative'):
                        continue
                    # A homograph counted noun keeps its nominal tags
                    # even when the same form is also a verb; a purely
                    # verbal token (the stay/left predicate itself)
                    # never names the dimension.
                    if _w.has('thing','noun_like','food','container','place',
                              'person','animate','substance'):
                        pass
                    elif _w.has('verb_like','predicates','remain','stable',
                                'motion','travel'):
                        continue
                    elif _w.known:
                        pass
                    else:
                        continue
                    if True:
                        _f=self._singular(_w.form)
                        if _f and _f not in _dims and _f not in {
                                self._singular(x) for x in _role_surfaces}:
                            _dims.append(_f)
                # Proposal surfaces also name the dimension when the
                # counted noun carries no nominal tags (``candles``
                # as the number operator, ``jars`` as the item).
                for _surf in list(roles.values())+[row.operator]:
                    if not _surf:continue
                    _f=self._singular(key(str(_surf)).split()[-1])
                    if _f and _f not in _dims and _f not in {
                            self._singular(x) for x in _role_surfaces}:
                        _dims.append(_f)
                def _claim_amount(_c):
                    _v=dict(_c.roles).get('amount')
                    if _v is None:return None
                    _n=language.scalar(key(self.v.display(_v)))
                    if _n is None:
                        try:_n=float(key(self.v.display(_v)))
                        except (TypeError,ValueError):return None
                    return int(_n) if float(_n).is_integer() else _n
                def _head_match(_c,_dim):
                    return any(self._singular(key(self.v.display(x)).split()[-1])==_dim
                               or _dim in {self._singular(t) for t in
                                           key(self.v.display(x)).split()}
                               for _p,x in _c.roles if _p in ('item','actor'))
                for _dim in _dims:
                    _measured=[_c for _c in self.v.claims
                               if _c.sign>0 and not _c.context
                               and _claim_amount(_c) is not None
                               and _head_match(_c,_dim)]
                    if not _measured:continue
                    # An inflected modifier naming the sub-population
                    # (its morphological roots matching a claim
                    # operator) selects the initial stock claim.
                    _initial=None
                    for _w in learned_tokens:
                        if not _w.inflected:continue
                        try:_roots=set(language.lexicon.morph.lemmas(_w.form))
                        except Exception:_roots=set()
                        _roots.add(language.lemma(_w.form))
                        _hits=[_c for _c in _measured if _c.op in _roots]
                        if not _hits:
                            _hits=[_c for _c in self.v.claims
                                   if _c.sign>0 and not _c.context
                                   and _claim_amount(_c) is not None
                                   and _c.op in _roots]
                        if _hits:
                            _initial=min(_hits,key=lambda c:c.time);break
                    if _initial is None:
                        _initial=min(_measured,key=lambda c:c.time)
                    _stock=_claim_amount(_initial)
                    _later=[_c for _c in sorted(_measured,key=lambda c:c.time)
                            if _c.time>_initial.time and _c is not _initial]
                    _terms=[('event',_initial.uid,_initial.op)]
                    for _p,_v in _initial.roles:
                        if _p=='relation':continue
                        _terms.append(('role',_initial.uid,_p,_v))
                    _var='?stock0';_ops=[]
                    _terms.append(('compute','plus',0,_stock,'?stock0'))
                    for _c in _later:
                        _sign='plus' if _c.op==_initial.op else 'minus'
                        _ops.append((_c,_sign,_claim_amount(_c)))
                    _result=_stock
                    for _c,_sign,_amt in _ops:
                        _result=_result+_amt if _sign=='plus' else _result-_amt
                    if _result<0:continue
                    for _i,(_c,_sign,_amt) in enumerate(_ops):
                        _out='?answer' if _i==len(_ops)-1 else f'?stock{_i+1}'
                        _terms.append(('event',_c.uid,_c.op))
                        for _p,_v in _c.roles:
                            if _p=='relation':continue
                            _terms.append(('role',_c.uid,_p,_v))
                        _terms.append(('compute',_sign,_var,_amt,_out))
                        _var=_out
                    if not _ops:
                        _terms.append(('compute','plus',0,_stock,'?answer'))
                    # A witnessed stay/remain occurrence at the asked
                    # location is material evidence for the remainder.
                    _loc_ids=set(self.ids(str(roles['location']))) if roles.get('location') else set()
                    for _c in self.v.claims:
                        if not language.has(_c.op,'remain','stable'):continue
                        _cr=dict(_c.roles)
                        if _loc_ids and _cr.get('location') not in _loc_ids:continue
                        _terms.append(('event',_c.uid,_c.op))
                        for _p,_v in _c.roles:
                            if _p=='relation':continue
                            if _p.endswith('/owner') and _v in self.v.k.mentions:continue
                            _terms.append(('role',_c.uid,_p,_v))
                    yield Request(QueryPlan(('?answer',),tuple(_terms)),
                                  lesson=row.source)
                    emitted=True
                    break
                if emitted:continue
            # Quantity is a fluent over an entity and dimension, not merely
            # the surface amount argument of the latest event.  Recover the
            # open dimension from learned token categories, then compile
            # simple, historical, additive and comparative questions to the
            # same native ledger.
            if request=='number':
                qmark=next((i for i,w in enumerate(learned_tokens)
                            if w.has('quantity','quantifier')),None)
                # The first token after the quantifier belongs to the
                # measured nominal even when it is a participial
                # modifier (``fishing boats``); only auxiliaries can
                # end the unit span at that position.
                boundary=next((i for i,w in enumerate(learned_tokens)
                               if qmark is not None and i>qmark and
                               (w.has('aux','cop','modal') or
                                (i>qmark+1 and (w.has('motion','travel','remain','verb_like') or
                                language.lemma(w.form) in self.operations)))),len(learned_tokens))
                if auxiliary is not None and not learned_tokens[auxiliary].has('cop'):
                    boundary=auxiliary
                unit_words=([w.form for w in learned_tokens[qmark+1:boundary]
                             if not w.has('comparative','attribute','quantifier')]
                            if qmark is not None else [])
                # A terminal count noun can also name a property. Its
                # attribute sense cannot consume the only unit in the NP.
                if (not unit_words and qmark is not None and boundary>qmark+1
                        and learned_tokens[boundary-1].has('noun_like','food','thing')):
                    unit_words=[learned_tokens[boundary-1].form]
                measure=key(' '.join(unit_words))
                unit=singular(measure)
                actor=str(roles.get('actor',''))
                matrix=(boundary if boundary<len(learned_tokens) and
                        (learned_tokens[boundary].has('cop','motion','travel','remain','verb_like') or
                         language.lemma(learned_tokens[boundary].form) in self.operations)
                        else next((i for i,w in enumerate(learned_tokens[boundary+1:],boundary+1)
                                   if w.known or w.inflected or
                                   language.lemma(w.form) in self.operations),None))
                surface_actor=(key(' '.join(w.form for w in learned_tokens[boundary+1:matrix]
                                             if not w.has('drop','skip')))
                               if matrix is not None else '')
                reheaded=False
                # A token-surface reconstruction can lose a possessive
                # marker (``tomas daughter``); never replace a resolvable
                # row actor with an unresolvable surface.
                def _resolvable(surface):
                    return bool(surface and (self.subjects(surface) or self.ids(surface)))
                if surface_actor and matrix is not None and auxiliary==boundary:
                    op=language.lemma(learned_tokens[matrix].form)
                    tags=language.lexicon.word(op).tags
                    if row.operator!=op and language.lemma(row.operator)!=op:
                        reheaded=True
                    if _resolvable(surface_actor) or not _resolvable(actor):
                        actor=surface_actor
                if surface_actor and (not actor or {'before','after'}&row.flags):
                    if _resolvable(surface_actor) or not _resolvable(actor):
                        actor=surface_actor
                if not actor:actor=measure
                if not unit or not actor:continue
                conjunction=next((w.form for w in learned_tokens if w.has('conj','together')),None)
                comparison=next((i for i,w in enumerate(learned_tokens)
                                 if w.has('comparison_link')),None)
                from .cardinality import stock_request,single_patients
                if (comparison is not None or 'together' in row.flags and conjunction) and not stock_request(
                        tags,op in self.v.k.accumulators):continue
                if 'together' in row.flags and conjunction and conjunction in actor.split():
                    at=actor.split().index(conjunction)
                    parties=(' '.join(actor.split()[:at]),' '.join(actor.split()[at+1:]))
                    for left,right in product(self.ids(parties[0]),self.ids(parties[1])):
                        yield Request(QueryPlan(('?answer',),(
                            ('quantity',left,unit,'?left',unit),
                            ('quantity',right,unit,'?right',unit),
                            ('compute','plus','?left','?right','?answer'))),lesson=row.source)
                        emitted=True
                    continue
                if comparison is not None:
                    target=' '.join(w.form for w in learned_tokens[comparison+1:]
                                    if not w.has('drop','skip'))
                    for left,right in product(self.ids(actor),self.ids(target)):
                        yield Request(QueryPlan(('?answer',),(
                            ('quantity',left,unit,'?left',unit),
                            ('quantity',right,unit,'?right',unit),
                            ('compute','minus','?left','?right','?answer'))),lesson=row.source)
                        emitted=True
                    continue
                subjects=tuple(self.subjects(actor))
                temporal_hint=next((name for name in ('before','after')
                                    if any(w.has('prep:'+name) for w in learned_tokens)),None)
                ledger=((op=='be' or op in self.v.k.accumulators) and
                        any(self.v.k.quantity(subject,unit,unit=unit)
                            for subject,_ in subjects))
                # A stock reading needs an actual fluent (or an explicit
                # temporal anchor); without one the amount belongs to
                # the event itself, so fall through to the event path.
                _has_fluent=any(self.v.k.quantity(subject,unit,unit=unit)
                                for subject,_ in subjects)
                if stock_request(tags,ledger) and (temporal_hint or _has_fluent):
                    temporal=temporal_hint
                    if temporal:
                        boundary_index=next((i for i,w in enumerate(learned_tokens)
                                             if w.has('prep:'+temporal,temporal)),None)
                        anchor_tokens=(learned_tokens[boundary_index+1:]
                                       if boundary_index is not None else ())
                        nominal=next((language.lemma(w.form) for w in anchor_tokens
                                      if language.lemma(w.form) in self.operations),None)
                        operation=next((known for known in self.operations
                            if nominal and language.lexicon.similarity(nominal,known)>=.9),None)
                        objects=tuple(i for label,ids in self.v.names.items()
                                      if singular(label)==unit for i in ids)
                        if operation and objects:
                            anchor=[];invalid=False
                            for role,value in roles.items():
                                if role not in ('actor','to','origin'):continue
                                ids=self.ids(str(value))
                                if len(ids)!=1:invalid=True;break
                                anchor.append(('role','?marker',role,ids[0]))
                            for subject,prefix in subjects:
                                for obj in objects:
                                    participants=(('',) if anchor else ('actor','to'))
                                    for participant in participants:
                                        if invalid:continue
                                        marker=(('event','?marker',operation),
                                            *((('role','?marker',participant,subject),)
                                              if participant else ()),
                                            ('role','?marker','item',obj),
                                            *anchor,
                                            ('stamp','?marker','?boundary'))
                                        quantity=('quantity_window',subject,unit,'?answer',unit,
                                                  '?start','?stop')
                                        tests=(('compute','le' if temporal=='after' else 'lower',
                                                '?start','?boundary',True),
                                               ('compute','greater' if temporal=='after' else 'ge',
                                                '?stop','?boundary',True))
                                        yield Request(QueryPlan(('?answer',),
                                            (*prefix,*marker,quantity,*tests)),lesson=row.source)
                                        emitted=True
                        # A named but unmatched occurrence is a failed
                        # temporal constraint, never permission to answer the
                        # unconstrained current quantity.
                        continue
                    for subject,prefix in subjects:
                        if self.ordinal==0 or 'first' in row.flags or 'earliest' in row.flags:
                            plan=QueryPlan(('?answer',),(*prefix,
                                ('historical_quantity',subject,unit,'?answer',unit,'?stamp')))
                            yield Request(plan,ordinal=0,lesson=row.source)
                        else:
                            yield Request(QueryPlan(('?answer',),(*prefix,
                                ('quantity',subject,unit,'?answer',unit))),lesson=row.source)
                        emitted=True
                    continue
                # No fluent exists: this is an amount/count of an event, not
                # an inventory question. Reconstruct the matrix predicate
                # from learned action morphology when the shallow proposal
                # selected the measured noun as its head.
                event_op=(language.lemma(learned_tokens[matrix].form)
                          if matrix is not None else op)
                event_tags=language.lexicon.word(event_op).tags
                from .cardinality import measured_roles
                measure_is_count=any(w.has('time','time_hint') for w in
                                     learned_tokens[qmark+1:boundary])
                if reheaded:
                    # The stock branch has its own time and comparison
                    # arguments. Reattach residual event arguments only
                    # after that branch has consumed its temporal operators.
                    from .semantics import boundary as temporal_boundary
                    from .cardinality import complements
                    end,order=temporal_boundary(learned_tokens)
                    if order and self.ordinal is None:end=len(learned_tokens)
                    # Temporal prepositions (``before noon``) are
                    # complements of the matrix event, not embedded
                    # clauses; other clause links still abort here.  A
                    # locative link governing a time word names the
                    # event's time port, matching statement claims.
                    _tail=learned_tokens[matrix+1:end]
                    def _edge(i,w):
                        if (w.role()=='location' and i+1<len(_tail)
                                and _tail[i+1].has('time','time_hint')):
                            return 'time'
                        return w.role()
                    roles=complements((w.form,_edge(i,w),w.has('drop'),
                        w.has('relative','quote','conj','modal','negative')
                        or (w.has('clause_link')
                            and w.role() not in ('before','after','time')))
                        for i,w in enumerate(_tail))
                    if roles is None:continue
                    if roles.get('item') and not measure_is_count and not event_tags & {'give','pass'}:
                        if key(roles['item'])!=measure:continue
                event_roles=measured_roles(event_tags,roles,None if measure_is_count else measure)
                if event_roles is None:continue
                event_roles['actor']=actor
                # A stranded preposition at the end of the question
                # governs the fronted measured nominal (``How many
                # friends did Emma share the plums with?``): the
                # measured NP fills that port, and the proposal's own
                # patient stays the patient.
                _tail2=learned_tokens[matrix+1:] if matrix is not None else []
                _strand=_tail2[-1] if _tail2 and _tail2[-1].role() else None
                _sport=({'target':'to'}.get(_strand.role(),_strand.role())
                        if _strand else None)
                if not measure_is_count and _sport and _sport!='item':
                    if _sport!='to':event_roles.pop('to',None)
                    event_roles[_sport]=measure
                    if roles.get('item') and key(roles['item'])!=key(measure):
                        event_roles['item']=roles['item']
                # A measured nominal before the auxiliary is the quantified
                # actor collection.  It is not simultaneously an event
                # patient.  Event amount remains the open answer port.
                elif not measure_is_count and singular(key(actor))!=singular(measure):
                    event_roles['item']=measure
                elif measure_is_count and matrix is not None:
                    patients=language.lexicon.parts(learned_tokens[matrix+1:])
                    if patients:event_roles['item']=language._surface(patients[-1])
                # Only declared converse relations can map an object
                # transfer to receipt. Preserve all competing witnesses.
                if not measure_is_count and event_op not in self.operations and not self.context:
                    from .cardinality import transfer_readings
                    for predicate,ports in transfer_readings(language.scene.lex.data,
                                                             self.operations,event_op,event_roles):
                        yield from self.expand_event(predicate,ports,'amount',lesson=row.source)
                        emitted=True
                if measure_is_count:
                    modifiers=[w.form for w in learned_tokens[qmark+1:boundary]
                               if w.form in language.scene.lex.data.get('frequency_changes',{})]
                    if len(modifiers)>1:continue
                    if modifiers:event_roles['frequency_modifier']=modifiers[0]
                    for prefix,terms in nested.arguments(self,event_op,event_roles,'?event'):
                        goals=(*prefix,('event','?event',event_op),*terms)
                        if modifiers:
                            # The explicit increment belongs to this event. A
                            # total additionally requires an earlier basis.
                            plan=QueryPlan(('?answer',),(*goals,
                                ('role','?event','frequency','?magnitude'),
                                ('scalar','?magnitude','?answer')))
                        else:plan=QueryPlan(('?event',),goals,('occurrences','?event'))
                        yield Request(plan,lesson=row.source)
                        emitted=True
                else:
                    yield from self.expand_event(event_op,event_roles,'amount',lesson=row.source)
                    if (unit!=measure and 'possession' in event_tags and not self.context
                            and set(event_roles)=={'actor','item'}):
                        for terms in single_patients(self.v,event_op,subjects,unit):
                            yield Request(QueryPlan(('?answer',),terms),lesson=row.source)
                    emitted=True
                continue
            comparative=next((i for i,w in enumerate(learned_tokens)
                              if w.has('comparative','comparison_link') and
                              not w.has('comparison_link')),None)
            if request=='person' and self.ordinal is not None:
                ordered={claim.op for claim in self.v.claims if claim.op==op and
                         {'ahead_of','behind'}&dict(claim.roles).keys()}
                if len(ordered)==1:
                    yield Request(QueryPlan(('?answer',),(
                        ('rank',next(iter(ordered)),self.ordinal,'?answer'),)),
                        lesson=row.source)
                    emitted=True
                    continue
            if request=='person' and comparative is not None:
                boundary=next((i for i,w in enumerate(learned_tokens[comparative+1:],comparative+1)
                               if w.has('aux','cop')),len(learned_tokens))
                unit=self._singular(key(' '.join(w.form for w in
                    learned_tokens[comparative+1:boundary]
                    if not w.has('attribute','quantifier','comparative'))))
                degree=learned_tokens[comparative].form
                directions=language.scene.lex.data.get('directions',{})
                sense=next((name for name,forms in directions.items()
                            if degree in {str(x).casefold() for x in forms}),None)
                parties={x.subject for x in self.v.k.quantities
                         if x.dimension==unit and x.active(self.v.k.now)}
                if sense is not None and len(parties)>1:
                    _inc=language.lexicon.data.get('frequency_changes',{}).get(sense)=='add'
                    yield Request(QueryPlan(('?answer',),(
                        ('quantity','?answer',unit,'?left',unit),
                        ('quantity','?rival',unit,'?right',unit),
                        ('compute','greater' if _inc else 'lower',
                         '?left','?right',True))),lesson=row.source)
                    emitted=True
                    continue
                # No declared direction sense for this degree: fall
                # through to the grounded comparative-choice route
                # below instead of discarding the proposal.
            if op=='activity_query' and roles.get('actor'):
                for actor in self.ids(str(roles['actor'])):
                    yield Request(QueryPlan(('?answer',),(
                        ('frame','?event','?answer'),
                        ('phase','?event','ongoing'),
                        ('frame_role','?event','actor',actor))),lesson=row.source)
                    emitted=True
                continue
            if (request=='object' and 'together' in row.flags and roles.get('item') and
                    language.lexicon.word(str(roles['item'])).known):
                second=language.lemma(str(roles['item']))
                yield Request(QueryPlan(('?answer',),(
                    ('event','?left',op),('role','?left','actor','?answer'),
                    ('event','?right',second),('role','?right','actor','?answer'))),
                    lesson=row.source)
                emitted=True
                continue
            if roles.get('phase') in ('intended','attempted','prevented','hypothetical'):
                phase=roles.pop('phase')
                slot='actor' if request=='person' else 'item' if request=='object' else ''
                terms=[('frame','?plan',op),('phase','?plan',phase)]
                for role,value in roles.items():
                    # An attitude frame's overt item is its embedded
                    # subject/content, not an entity filler: binding
                    # it to the answer port would duplicate the port
                    # (overt entity plus ?answer) and empty the join.
                    if (role==slot and language.lexicon.word(op).has(
                            'attitude','belief','report','communication',
                            'goal','objective')):
                        continue
                    ids=self.ids(str(value))
                    if not ids:continue
                    terms.append(('frame_role','?plan',role,ids[0]))
                if slot:terms.append(('frame_role','?plan',slot,'?answer'))
                yield Request(QueryPlan(('?answer' if slot else '?plan',),tuple(terms)),lesson=row.source)
                emitted=True
                continue
            if 'first' in row.flags:self.ordinal=0
            elif 'after' in row.flags:
                # ``after`` has two distinct semantic jobs.  In a clause
                # boundary (``what happened after X``) it orders events.  At
                # the open edge of an argument structure (``renamed after
                # whom``) it names the answer port.  Treating the latter as
                # an answer ordinal silently discarded the one valid binding
                # as "out of range".  Decide from the reconstructed port,
                # not from the lexical flag alone.
                terminal=(learned_tokens[-1].role() if learned_tokens else '')
                terminal={'target':'to','recipient':'to','source':'origin'}.get(
                    terminal,terminal)
                open_port=(request in ('person','object','location','time') and
                           terminal in ('to','origin','location','instrument',
                                        'before','after') and
                           terminal not in roles)
                if not open_port:self.ordinal=1
            # A manner question (``How did Ruiz repair the sail?``)
            # proposes as ``attribute`` but its open port is the
            # instrument of an action with both actor and patient
            # overt; let it fall through to the event slot logic.
            _manner=(request=='attribute' and roles.get('actor')
                     and roles.get('item')
                     and any('instrument' in dict(c.roles)
                             for c in self.v.claims if c.op==op))
            _eq_absent=(op not in {c.op for c in self.v.claims}
                        and any(c.op in {str(x).casefold() for x in
                                         language.lexicon.groups.get(op,())}
                                for c in self.v.claims))
            if (request in ('color','kind','name','age','attribute')
                    and not _manner and not _eq_absent):
                relation='color' if request=='color' else request
                if (op!='state' and request=='color' and roles.get('actor') and
                        roles.get('item')):
                    for actor,item in product(self.ids(str(roles['actor'])),
                                              self.ids(str(roles['item']))):
                        yield Request(QueryPlan(('?answer',),(
                            ('event','?event',op),
                            ('role','?event','actor',actor),
                            ('role','?event','item',item),
                            ('state','color',item,'?answer'))),lesson=row.source)
                        emitted=True
                    continue
                subject=(roles.get('item') or roles.get('actor'))
                for x,g in self.subjects(subject or ''):
                    yield _state(relation,x,'?answer',prefix=g)
                    emitted=True
                continue
            # A modifier inside the queried noun phrase constrains that
            # referent; it is not an extra role of the requested event.
            # Reconstruct the description and let ``subjects`` join it to
            # stored property evidence (red + ball), preserving ambiguity if
            # more than one entity satisfies the description.
            if request=='person' and roles.get('item'):
                positions={w.form:i for i,w in enumerate(learned_tokens)}
                descriptors=[]
                for descriptor in ('shade','attribute'):
                    value=str(roles.get(descriptor,''))
                    item=str(roles['item'])
                    if (value and positions.get(value,-1)>=0 and
                            positions.get(value,-1)<positions.get(item,len(learned_tokens))):
                        descriptors.append(value);roles.pop(descriptor,None)
                if descriptors:roles['item']=' '.join((*descriptors,str(roles['item'])))
            if request=='owner':
                subject=roles.get('item') or roles.get('actor')
                # The wh-phrase head noun is the possessed entity whose
                # owner is asked (``Whose yard did the hen …?`` asks
                # about the yard, not the hen), even when the shallow
                # proposal dropped it from the roles.
                _wi=next((i for i,w in enumerate(learned_tokens)
                          if w.has('interrogative') and w.has('poss_ref')),None)
                if _wi is not None:
                    _head=next((w.form for w in learned_tokens[_wi+1:]
                                if not w.has('aux','cop','modal','drop','skip')),None)
                    if (_head and key(_head)!=key(str(subject or ''))
                            and (self.subjects(_head) or self.ids(_head))):
                        subject=_head
                for x,g in self.subjects(subject or ''):
                    yield _state('owner',x,'?answer',prefix=g)
                    emitted=True
                continue
            if (request=='person' and 'own_state' in tags and
                    roles.get('item') and not roles.get('actor')):
                for item,prefix in self.subjects(str(roles['item'])):
                    yield _state('owner',item,'?answer',prefix=prefix,lesson=row.source)
                    emitted=True
                continue
            if request=='truth':
                for role,value in tuple(roles.items()):
                    words=str(value).casefold().split()
                    if ((words and self._wtag(words[0],'alternative','disjunction',
                                              'indefinite'))
                            or role=='item' and row.flags & {'alternative','disjunction'}):
                        roles[role]='?'+role
                if (tags & {'own','own_state','possession'} and
                        roles.get('actor') and roles.get('item') and roles.get('amount')):
                    amount=language.scalar(roles['amount'])
                    unit=self._singular(key(str(roles['item'])))
                    if amount is not None and unit:
                        for subject in self.ids(str(roles['actor'])):
                            yield Request(QueryPlan((subject,),(
                                ('quantity',subject,unit,float(amount),unit),)),
                                polar=True,lesson=row.source)
                            emitted=True
                        continue
            # A subject-wh question (``Who stayed inside?``, ``What had
            # fallen across the road?``) has no overt actor between the
            # wh form/auxiliaries and the matrix verb: the wh form is
            # the actor, and trailing adjuncts must not hijack the slot.
            bare_subject_wh=bool(
                learned_tokens and learned_tokens[0].has('interrogative')
                and matrix is not None
                and not learned_tokens[matrix].has('cop','aux','modal')
                and all(w.has('aux','modal','drop','skip')
                        and not w.has('cop')
                        for w in learned_tokens[1:matrix]))
            slot={'object':'item','number':'amount','time':'time','reason':'cause',
                  'manner':'manner','location':'location'}.get(request)
            if (request=='object' and tags&{'state','direct_state'} and
                    roles.get('actor')):
                value=str(roles['actor'])
                relation=('color' if language.has(value,'color') else
                          'attribute' if language.has(value,'attribute') else None)
                if relation:
                    roles={relation:value};slot='actor'
            if request=='time':
                observed={role for claim in self.v.claims if claim.op==op
                          for role,_ in claim.roles if role in ('time','before','after')}
                if len(observed)==1:slot=next(iter(observed))
            if request=='object' and 'item' in roles and 'actor' not in roles:
                # Subject-wh forms use the same request word as patient-wh
                # forms.  If the patient is already overt, the open semantic
                # port is the actor/cause ("what caught X?", "what made X Y?").
                slot='actor'
            if (request=='object' and tags & {'communication','speaker','attitude'} and
                    'actor' in roles and 'item' in roles and 'goal_link' in row.flags):
                # The surface object is the addressee while the requested
                # answer is the content of the request.
                roles['to']=roles.pop('item')
                slot='item'
            if request=='person':
                # In a learned passive construction the surface subject is
                # the patient.  With no overt patient, a subject-wh question
                # opens that patient port, not the absent agent port.
                passive=(any(w.has('cop') for w in learned_tokens[:matrix or 0]) and
                         matrix is not None and
                         learned_tokens[matrix].has('form:completed'))
                marker=next((w.role() for w in learned_tokens
                             if w.role() in ('target','recipient','origin','source',
                                             'location','instrument','before','after')),None)
                explicit_port=({'target':'to','recipient':'to','source':'origin'}
                               .get(marker,marker))
                if passive and 'item' not in roles:slot='item'
                elif bare_subject_wh and 'actor' not in roles:slot='actor'
                elif explicit_port and explicit_port not in roles:slot=explicit_port
                elif 'actor' not in roles:slot='actor'
                elif tags & {'give','pass','transfer'} and 'to' not in roles:slot='to'
                else:slot='item'
            if (request=='object' and not roles.get('actor') and not roles.get('item')
                    and (bare_subject_wh or not any(w.has('aux','modal','cop') for w in learned_tokens))
                    and any(language.lemma(w.form)==op and w.known for w in learned_tokens)):
                slot='actor'
            if request=='object' and not roles.get('actor') and not roles.get('item'):
                observed={port for claim in self.v.claims if claim.op==op
                          for port,_ in claim.roles if port in ('actor','item')}
                if observed=={'actor'}:slot='actor'
            trailing_ports={port for claim in self.v.claims if claim.op==op
                            for port,_ in claim.roles if port in ('actor','item')}
            subject_wh=(not roles.get('actor') and not roles.get('item')
                        and trailing_ports=={'actor'})
            if (request=='object' and not roles.get('particle')
                    and not subject_wh
                    and not learned_tokens[-1].has('location_ref')
                    and learned_tokens[-1].role() in ('target','location','origin')):
                # A stranded true preposition (``walk under ___``,
                # ``put it in ___``) is the answer port; a trailing
                # locative adverb (``left inside``) is an adjunct and
                # the fronted wh object stays the patient.
                slot={'target':'to'}.get(learned_tokens[-1].role(),learned_tokens[-1].role())
            if request=='object' and 'prep:instrument' in row.flags and 'instrument' not in roles:
                slot='instrument'
            # ``How did X verb …?`` proposes an attribute reading, but
            # for an action with instrument-bearing occurrences the
            # open port is the instrument (manner), not a state.
            if (request=='attribute' and slot is None
                    and any('instrument' in dict(c.roles)
                            for c in self.v.claims if c.op==op)):
                slot='instrument'
            if request=='attribute' and slot is None and _eq_absent:
                slot='item'
            if request=='location':
                if 'prep:origin' in row.flags:slot='origin'
                elif 'prep:target' in row.flags:slot='to'
                else:
                    # An unmarked location question leaves the spatial port
                    # open. Infer it from the observed argument structure.
                    slots={p for c in self.v.claims if c.op==op for p,_ in c.roles
                           if p in ('location','to','origin')}
                    if slots=={'origin'}:
                        slot='origin'
                    elif 'travel' in tags and 'item' not in roles:
                        slot='location' if slots=={'location'} else 'to'
                    else:slot='location'
            if request=='truth':slot=''
            if (request in ('object','person') and roles.get('particle') and roles.get('item')
                 and not any(w.has('aux','modal','cop') for w in learned_tokens)):slot='actor'
            if (request=='person' and 'prep:instrument' in row.flags and self.v.k.collections and
                    bool(roles.get('actor'))!=bool(roles.get('instrument'))):
                person=roles.get('actor') or roles['instrument']
                extras={k:v for k,v in roles.items() if k not in ('instrument','relation','actor','phase','sign')}
                for ident in self.ids(person):
                    for prefix,terms in nested.arguments(self,op,extras,'?event'):
                        phase=roles.get('phase')
                        if phase=='ongoing':
                            bound=tuple(('frame_role',*t[1:]) if t[0]=='role' else t for t in terms)
                            plan=(*prefix,('frame','?event',op),('phase','?event',phase),
                                  *bound,('peer','?event',ident,'?answer'))
                        else:plan=(*prefix,('event','?event',op),*terms,('peer','?event',ident,'?answer'))
                        yield Request(QueryPlan(('?answer',),plan),lesson=row.source)
                emitted=True
                continue
            if slot is None:continue
            if (request=='object' and not roles.get('actor') and roles.get('location') and
                    roles.get('relation') and not bare_subject_wh):
                markers=[i for i,w in enumerate(learned_tokens)
                         if w.has('prep:location')]
                if len(markers)>=2:
                    outer=phrase(w.form for w in learned_tokens[markers[-1]+1:]
                                 if not w.has('drop','skip'))
                    first=key(learned_tokens[markers[0]].form)
                    second=key(learned_tokens[markers[-1]].form)
                    for landmark in self.ids(outer):
                        yield Request(QueryPlan(('?answer',),(
                            ('qualified','location','?answer','?container',first),
                            ('qualified','location','?container',landmark,second))),
                            lesson=row.source)
                        emitted=True
                    continue
                for landmark in self.ids(str(roles['location'])):
                    yield Request(QueryPlan(('?answer',),(
                        ('qualified','location','?answer',landmark,
                         key(str(roles['relation']))),)),lesson=row.source)
                    emitted=True
                continue
            if roles.get('descriptor_possessor') and roles.get('actor'):
                roles['actor']=f"{roles['actor']} of {roles.pop('descriptor_possessor')}"
            # Reuse the nominal port schema written by forward reading.  An
            # ``of`` dependent is only superficially a possessor: observed
            # occurrences may represent it as content, extent, owner, or a
            # learned nested port.  Select a port only when all compatible
            # source occurrences agree, and retain its link edge as a
            # material constraint.
            dependent=roles.get('possessor')
            if dependent:
                dep_ids=set(self.v.resolve(str(dependent),False))
                candidates=[]
                for base in ('actor','item','location','to','origin'):
                    if not roles.get(base):continue
                    base_ids=set(self.v.resolve(str(roles[base]),False))
                    for claim in self.v.claims:
                        if claim.op!=op:continue
                        bound=dict(claim.roles)
                        if bound.get(base) not in base_ids:continue
                        for port,value in bound.items():
                            if (port.startswith(base+'/') and
                                    not port.endswith(('/link','/relation')) and
                                    value in dep_ids):
                                candidates.append((port,bound.get(base+'/link')))
                ports={port for port,_ in candidates}
                if len(ports)==1:
                    port=next(iter(ports));roles[port]=roles.pop('possessor')
                    links={link for candidate,link in candidates
                           if candidate==port and link}
                    if len(links)==1:
                        roles[port.rsplit('/',1)[0]+'/link']=str(
                            self.v.display(next(iter(links))))
            if ('goal_link' in row.flags and roles.get('to') and not
                    tags & {'motion','travel','move_item','give','pass','transfer',
                            'communication','speaker','attribution'}):
                # Lexical ``to`` can construe a purpose or a target.  The
                # occurrence schema is stronger evidence than the isolated
                # marker: if this operator has written a target port, compile
                # the inverse against that same port.  This is native schema
                # reuse, not a verb list.
                represented=any(c.op==op and dict(c.roles).get('to')
                                for c in self.v.claims)
                if not represented:
                    roles['purpose']=roles.pop('to')
                    roles.pop('relation',None)
            resolved={}
            for role,value in roles.items():
                if role in ('phase','sign'):continue
                if role=='relation' and not roles.get('location') and slot!='location':continue
                surface=key(str(value))
                word=language.lexicon.word(surface)
                # An owner constraint whose surface resolves to no
                # discourse entity cannot be joined; like a generic
                # placeholder it must not veto the whole reading.
                if (role.endswith('/owner')
                        and not (self.ids(str(value)) or self.subjects(str(value)))):
                    continue
                generic=set(language.lexicon.data.get('generic_references',()))
                # Indefinite placeholders are open ports, never literal
                # entities that must occur in the story.
                if (surface in generic or word.has('placeholder','indefinite',
                                                   'wildcard','unknown_object')):
                    continue
                resolved[role]=str(value)
            if (request=='object' and resolved.get('actor')
                    and len(key(str(resolved['actor'])).split())==1
                    and not self.ids(str(resolved['actor']))):
                # A lone known action form in the actor surface is a
                # mis-headed predicate, not a person referent: drop it
                # and let the matrix predicate carry the question.
                # Multi-token/proper actor surfaces keep their
                # blocking force.
                _aw=language.lexicon.word(key(str(resolved['actor'])))
                if (_aw.known and not _aw.proper
                        and language.lemma(_aw.form) in language.lexicon.actions):
                    resolved.pop('actor',None)
            if (request in ('object','attribute','person')
                    and op not in {c.op for c in self.v.claims}
                    and roles.get('actor')):
                # Paraphrase by declared equivalence: when the
                # questioned operator never occurs, an equivalent
                # operator (curriculum synonym group) with a witnessed
                # occurrence by the same actor grounds the answer port.
                _eq={str(x).casefold() for x in
                     language.lexicon.groups.get(op,())} - {op}
                _actor_ids=set(self.ids(str(roles['actor'])))
                if _eq and _actor_ids:
                    for _claim in self.v.claims:
                        if _claim.op not in _eq or _claim.sign<0 or _claim.context:continue
                        _cr=dict(_claim.roles)
                        _port=next((p for p,x in _claim.roles
                                    if x in _actor_ids),None)
                        if not _port:continue
                        for _answer_port in ('instrument','item','to','actor'):
                            if _answer_port not in _cr or _answer_port=='actor':continue
                            _terms=[('event',_claim.uid,_claim.op)]
                            for _p,_v in _claim.roles:
                                if _p=='relation':continue
                                _terms.append(('role',_claim.uid,_p,
                                               '?answer' if _p==_answer_port else _v))
                            yield Request(QueryPlan(('?answer',),tuple(_terms)),
                                          lesson=row.source)
                            emitted=True
                    if emitted:continue
            if (request in ('person','object') and slot=='actor'
                    and roles.get('amount')
                    and language.lexicon.word(key(str(roles['amount']))).has('comparative')
                    and roles.get('item')):
                # A comparative choice question lists the quantified
                # noun and the candidate actors as alternatives
                # (``more fish, Pavel or Tomas``).  Ground each
                # candidate's witnessed amount for this operator and
                # let a compute-greater constraint select at execution.
                _groups=[];_group=[]
                for _tok in key(str(roles['item'])).split():
                    if language.lexicon.word(_tok).has('disjunction','alternative'):
                        if _group:_groups.append(_group);_group=[]
                    else:
                        _group.append(_tok)
                if _group:_groups.append(_group)
                if len(_groups)>=3:
                    _quant=' '.join(_groups[0])
                    _quant_ids=set(self.ids(_quant))
                    _cand_amounts=[]
                    for _cand_surface in (' '.join(g) for g in _groups[1:]):
                        for _cid in self.ids(_cand_surface):
                            _vals=set()
                            for _claim in self.v.claims:
                                if _claim.op!=op or _claim.sign<0:continue
                                _cr=dict(_claim.roles)
                                if _cr.get('actor')!=_cid:continue
                                if _quant_ids and _cr.get('item') not in _quant_ids:continue
                                _amt=_cr.get('amount')
                                if _amt is None:continue
                                _num=language.scalar(key(self.v.display(_amt)))
                                if _num is None:
                                    try:_num=float(key(self.v.display(_amt)))
                                    except (TypeError,ValueError):continue
                                _vals.add((_num,_claim))
                            if len(_vals)==1:
                                _num,_claim=next(iter(_vals))
                                _cand_amounts.append((_cid,int(_num) if float(_num).is_integer() else _num,_claim))
                    if len(_cand_amounts)>=2:
                        for _cid,_num,_claim in _cand_amounts:
                            _others=[n for _,n,_c in _cand_amounts if _c is not _claim]
                            _terms=[('event',_claim.uid,op),
                                    ('role',_claim.uid,'actor','?answer')]
                            for _port,_val in _claim.roles:
                                if _port=='actor' or _port=='relation':continue
                                _terms.append(('role',_claim.uid,_port,_val))
                            # Every named alternative is material: the
                            # rival's witnessed occurrence is part of
                            # the plan the compute constraint selects.
                            for _rid,_rnum,_rclaim in _cand_amounts:
                                if _rclaim is _claim:continue
                                _terms.append(('event',_rclaim.uid,op))
                                _terms.append(('role',_rclaim.uid,'actor',_rid))
                                _rroles=dict(_rclaim.roles)
                                if _rroles.get('amount'):
                                    _terms.append(('role',_rclaim.uid,'amount',
                                                   _rroles['amount']))
                                if _rroles.get('item'):
                                    _terms.append(('role',_rclaim.uid,'item',
                                                   _rroles['item']))
                            _terms.append(('compute','greater',_num,max(_others),True))
                            yield Request(QueryPlan(('?answer',),tuple(_terms)),
                                          lesson=row.source)
                            emitted=True
                        if emitted:continue
            if (request=='location' and slot=='location'
                    and op not in {c.op for c in self.v.claims}
                    and roles.get('actor')):
                # A residence-style predicate that never occurs as an
                # event (``live``) is answered by any witnessed
                # located occurrence the entity participates in:
                # its location port in that occurrence is the answer.
                _actor_ids=set(self.ids(str(roles['actor'])))
                for _claim in self.v.claims:
                    if _claim.sign<0 or _claim.context:continue
                    _cr=dict(_claim.roles)
                    if not _cr.get('location'):continue
                    _port=next((p for p,x in _claim.roles
                                if x in _actor_ids and p not in ('location',)),None)
                    if not _port:continue
                    yield from self.expand_event(
                        _claim.op,{_port:str(roles['actor'])},'location',
                        lesson=row.source,answer_shape='spatial')
                    emitted=True
            _order_role=next((r for r in ('after','before')
                              if resolved.get(r)),None)
            if _order_role and slot:
                # A temporal adjunct is an ordering filter over
                # occurrences, not a participant role: ground each
                # matching occurrence after (or before) the latest
                # (earliest) occurrence involving the anchor entity.
                _anchor_surface=resolved.pop(_order_role)
                resolved.pop('relation',None)
                _anchor_ids=set(self.ids(str(_anchor_surface)))
                _anchor_times=[c.time for c in self.v.claims
                               if _anchor_ids & {x for _,x in c.roles}]
                if _anchor_times:
                    _bound=(max(_anchor_times) if _order_role=='after'
                            else min(_anchor_times))
                    _fixed_ids={r:set(self.ids(str(v)))
                                for r,v in resolved.items()}
                    for _claim in self.v.claims:
                        if _claim.op!=op or _claim.sign<0 or _claim.context:continue
                        if _order_role=='after' and not _claim.time>_bound:continue
                        if _order_role=='before' and not _claim.time<_bound:continue
                        _cr=dict(_claim.roles)
                        if _cr.get(slot) is None:continue
                        if any(_cr.get(r) not in ids for r,ids in _fixed_ids.items()
                               if ids):continue
                        _terms=[('event',_claim.uid,op)]
                        for _port,_val in _claim.roles:
                            if _port in ('relation','phase','sign'):continue
                            _terms.append(('role',_claim.uid,_port,
                                           '?answer' if _port==slot else _val))
                        yield Request(QueryPlan(('?answer',),tuple(_terms)),
                                      lesson=row.source)
                        emitted=True
                if emitted:continue
            yield from self.expand_event(
                op,resolved,slot,lesson=row.source,
                answer_shape=('entity' if request in
                              ('person','object') else
                              'spatial' if request=='location' else 'scalar'))
            if request=='object' and slot=='item':
                # A wh kind noun ("what fruit …?") dropped from the
                # proposal roles classifies the answer: when the
                # event's content port carries a referent whose
                # lexicon classes (or witnessed kind) match that
                # noun, the content port is the requested slot.
                _op_at=next((i for i,w in enumerate(learned_tokens)
                             if language.lemma(w.form)==op),len(learned_tokens))
                _kinds={w.form for w in learned_tokens[:_op_at]
                        if not w.has('aux','modal','cop','drop','skip',
                                     'interrogative','definite','indefinite')
                        and (w.has('thing','food','container','noun_like')
                             or language.lexicon.word(w.form).known)}
                _wants=set()
                for _k in _kinds:
                    _wants.add(key(_k));_wants.update(language.lexicon.classes(_k))
                if _wants:
                    for _claim in self.v.claims:
                        if _claim.op!=op:continue
                        _content=dict(_claim.roles).get('item/content')
                        if not _content:continue
                        _clabel=key(self.v.display(_content))
                        _cclasses={_clabel,*language.lexicon.classes(_clabel),
                                   *[key(self.v.display(s.value))
                                     for s in self.v.state('kind',_content)]}
                        if _cclasses&_wants:
                            yield from self.expand_event(
                                op,resolved,'item/content',lesson=row.source,
                                answer_shape='entity')
                            break
            emitted=True
        return emitted
    def compile(self,q):
        _reqs=list(self._compile_stream(q))
        # Final-state location questions (``at the end``) ask where
        # the subject ended, through its container's later movement.
        # Emit the composed enclosed reading and prefer it over
        # direct placement/boundary readings of the initial location.
        _lang=getattr(self.v,'language',None)
        if _lang and any(w.has('end','last','latest')
                         for chunk in _lang.lexicon.chunks(q) for w in chunk):
            _subjects=[]
            _has_loc=False
            for _r in _reqs:
                for _t in _r.plan.constraints:
                    if len(_t)==4 and _t[0] in ('role','participant','frame_role') \
                            and _t[2]=='location' and _t[3]=='?answer':
                        _has_loc=True
                    if len(_t)==5 and _t[0]=='boundary_state' and _t[1]=='location':
                        _has_loc=True
                    if len(_t)==4 and _t[0] in ('role','participant','frame_role') \
                            and _t[2] in ('item','actor') \
                            and not str(_t[3]).startswith('?') \
                            and str(_t[3]) in self.v.k.entities \
                            and str(_t[3]) not in _subjects:
                        _subjects.append(str(_t[3]))
            if _has_loc and _subjects:
                _synth=[Request(QueryPlan(('?answer',),
                                        (('enclosed','location',_s,'?answer'),)),
                                lesson=_reqs[0].lesson if _reqs else '')
                        for _s in _subjects
                        if self.v.k.solve_partial(QueryPlan(
                            ('?answer',),(('enclosed','location',_s,'?answer'),)))]
                if _synth:
                    _reqs=[_r for _r in _reqs
                           if not any(len(_t)==4 and _t[0] in ('role','participant','frame_role')
                                      and _t[2]=='location' and _t[3]=='?answer'
                                      or len(_t)==5 and _t[0]=='boundary_state'
                                      and _t[1]=='location'
                                      for _t in _r.plan.constraints)]+_synth
        if not _reqs:
            _reqs=list(self._chart_question(q))
        # Modal questions (``What may protests serve as?``) ask
        # inside a hypothetical scope: witnessed modal claims
        # are hypothetical frames, invisible to plain event
        # terms.  Emit execution-gated frame+phase variants of
        # modal-question plans, as with enclosed locations.
        if _lang and any(w.has('modal')
                         for chunk in _lang.lexicon.chunks(q) for w in chunk):
            _extra=[]
            for _r in list(_reqs):
                _ev=[_t for _t in _r.plan.constraints
                     if len(_t)==3 and _t[0]=='event']
                if len(_ev)!=1:continue
                _evar,_op=_ev[0][1],_ev[0][2]
                _cons=[]
                for _t in _r.plan.constraints:
                    if _t is _ev[0]:
                        _cons.append(('frame',_evar,_op))
                        _cons.append(('phase',_evar,'hypothetical'))
                    elif len(_t)==4 and _t[0] in ('role','participant') and _t[1]==_evar:
                        _cons.append(('frame_role',_t[1],_t[2],_t[3]))
                    else:
                        _cons.append(_t)
                _vp=QueryPlan(_r.plan.select,tuple(_cons),
                              aggregation=_r.plan.aggregation,
                              answer_shape=_r.plan.answer_shape,
                              soft=_r.plan.soft)
                if self.v.k.solve(_vp):
                    _extra.append(replace(_r,plan=_vp,meaning=None))
            _reqs=_reqs+_extra
        yield from _reqs

    def _compile_stream(self,q):
        from .semantics import initial,anchor
        first=initial(self.v,q)
        from .semantics import universal,quantify
        from .grounding import tokenize
        units=universal(self.v,tokenize(self.v.language,q)) if self.v.language else None
        claim_ops={c.op for c in self.v.claims}
        # Keep every inverse route live. Completeness and execution assign
        # probability later; compilation must not switch an interpretation
        # family off merely because a richer graph candidate exists.
        for request in self._compile(q):
            terms=request.plan.constraints
            if units is not None and request.polar and any(g[0]=='event' for g in terms):
                extra=quantify(self.v,terms,units)
                if not extra:continue
                terms=(*terms,*extra)
                request=replace(request,plan=replace(request.plan,constraints=terms))
            if (first and terms and terms[-1][0]=='state' and len(terms[-1])==4
                    and '::' not in terms[-1][1]):
                t=anchor(self.v,terms[-1])
                if t is None:continue
                plan=replace(request.plan,constraints=(*terms[:-1],(*terms[-1],t)))
                request=replace(request,plan=plan,ordinal=None)
            yield request
            # Witnessed paraphrase: the question operator may have no
            # source occurrence while another represented operator
            # carries every fixed role of this plan.  Only a unique
            # witnessed alternate from the curriculum equivalence
            # groups is emitted, and never for polar plans: role
            # overlap alone is not lexical evidence (it would let a
            # pending novel verb or a retracted lesson answer by
            # paraphrase), and with no fixed role or several candidate
            # operators the paraphrase is underdetermined.
            event_var_ops=[g for g in terms if g[0]=='event' and len(g)==3]
            if len({g[2] for g in event_var_ops})==1 and event_var_ops and not request.polar:
                absent_op=event_var_ops[0][2];event_var=event_var_ops[0][1]
                lexical_op=('::' not in str(absent_op) and ' ' not in str(absent_op)
                            and str(event_var).startswith('?')
                            and self.v.language is not None
                            and self.v.language.lexicon.word(str(absent_op)).known)
                if lexical_op and absent_op not in claim_ops:
                    fixed=[g for g in terms if len(g)==4 and g[0] in ('role','participant')
                           and g[1]==event_var and not str(g[3]).startswith('?')]
                    groups=self.v.language.lexicon.groups
                    root=self.v.language.lexicon.lemma.get(str(absent_op),str(absent_op))
                    equivalent={str(x).casefold() for x in groups.get(root,())}
                    equivalent|={str(x).casefold() for x in groups.get(str(absent_op),())}
                    # Learned morphological neighbours are also lexical
                    # evidence: a claim operator whose learned reductions
                    # include the asked operator (``perche`` -> ``perch``)
                    # is the same event under a garbled surface lemma.
                    morph=self.v.language.lexicon.morph
                    absent_lemmas={str(x).casefold() for x in morph.lemmas(str(absent_op))}
                    equivalent|={str(c).casefold() for c in claim_ops
                                 if str(absent_op).casefold() in morph.lemmas(str(c))
                                 or str(c).casefold() in absent_lemmas}
                    witnessed=[alt_op for alt_op in sorted(claim_ops)
                               if str(alt_op).casefold() in equivalent and fixed
                               and any(c.op==alt_op and c.sign>0 and not c.context and
                                   all(dict(c.roles).get(g[2])==g[3] for g in fixed)
                                   for c in self.v.claims)]
                    if len(witnessed)==1:
                        alt_op=witnessed[0]
                        alt_terms=tuple((g[0],g[1],alt_op)
                                        if g[0]=='event' and len(g)==3 and g[2]==absent_op
                                        else g for g in terms)
                        yield replace(request,plan=replace(request.plan,constraints=alt_terms),
                                      meaning=None)
                    else:
                        # Converse readings from the curriculum converse
                        # table (``get`` asked of a ``give`` occurrence):
                        # remap ports by the recorded direct/inverse
                        # correspondence and require a unique witness.
                        for entry in self.v.language.scene.lex.data.get('converses',()):
                            direct=[str(x) for x in entry.get('direct',())]
                            inverse_ports=[str(x) for x in entry.get('inverse',())]
                            sources=[str(x).casefold() for x in entry.get('from',())]
                            targets=[str(x).casefold() for x in entry.get('to',())]
                            if str(absent_op).casefold() in targets:
                                pool=sources;mapping=dict(zip(inverse_ports,direct))
                            elif str(absent_op).casefold() in sources:
                                pool=targets;mapping=dict(zip(direct,inverse_ports))
                            else:continue
                            remapped_fixed=[(mapping.get(g[2],g[2]),g[3]) for g in fixed]
                            converse_witnessed=[alt for alt in sorted(claim_ops)
                                if str(alt).casefold() in pool
                                and any(c.op==alt and c.sign>0 and not c.context and
                                    all(dict(c.roles).get(port)==value
                                        for port,value in remapped_fixed)
                                    for c in self.v.claims)]
                            if len(converse_witnessed)!=1:continue
                            alt_op=converse_witnessed[0]
                            alt_terms=tuple(
                                (g[0],g[1],alt_op)
                                if g[0]=='event' and len(g)==3 and g[2]==absent_op
                                else (g[0],g[1],mapping[g[2]],g[3])
                                if len(g)==4 and g[0] in ('role','participant')
                                and g[1]==event_var and g[2] in mapping
                                else g for g in terms)
                            yield replace(request,plan=replace(request.plan,constraints=alt_terms),
                                          meaning=None)
                            break
    def _chart_question(self,q):
        """Fallback for wh forms no learned request construction
        covers (in-situ wh, wh after a preposition, wh head noun):
        parse the question with the declarative chart and invert
        the wh-containing frame role into the answer slot through
        the ordinary expand_event machinery."""
        if not self.v.language:return
        _slot_map={'subject':'actor','agent':'actor',
                   'object':'item','target':'item'}
        for chunk in self.v.language.lexicon.chunks(q):
            if not any(w.has('interrogative') for w in chunk):continue
            for frame in self.v.language.lexicon.parse(chunk,question=False):
                slot=None;roles={}
                for role,part in frame.roles:
                    _wh=(part.word.has('interrogative')
                         or any(m.has('interrogative') for m in part.mods))
                    _native=(role[len('descriptor_'):]
                             if role.startswith('descriptor_')
                             else _slot_map.get(role,role))
                    if _wh:
                        if slot is None:slot=_native
                        continue
                    if _native not in roles:
                        roles[_native]=' '.join(
                            [m.form for m in part.mods]+[part.word.form])
                if slot is None:
                    # The wh token's own part may have been trimmed
                    # from the retained frame roles (subject-span
                    # trimming drops the wh-modifier part); assign
                    # the slot positionally to the first retained
                    # part at or after the wh token.  A wh token
                    # governing a quantity asks an amount.
                    _wi=next((i for i,w in enumerate(frame.tokens)
                              if w.has('interrogative')),None)
                    if _wi is not None:
                        _next=(frame.tokens[_wi+1]
                               if _wi+1<len(frame.tokens) else None)
                        if _next is not None and _next.has('quantity','number'):
                            slot='amount';roles.pop('amount',None)
                        else:
                            _heads=[]
                            for role,part in frame.roles:
                                _hi=next((i for i,w in enumerate(frame.tokens)
                                          if w is part.word),None)
                                if _hi is not None:_heads.append((_hi,role))
                            for _hi,_role in sorted(_heads):
                                if _hi>=_wi:
                                    if any(_w.has('aux','modal','cop')
                                           for _w in frame.tokens[_wi+1:_hi]):
                                        # Inverted fronted wh: the
                                        # wh phrase fronts the slot
                                        # the finite verb governs,
                                        # not the following subject.
                                        break
                                    slot=(_role[len('descriptor_'):]
                                          if _role.startswith('descriptor_')
                                          else _slot_map.get(_role,_role))
                                    roles.pop(slot,None)
                                    break
                if slot is None:continue
                yield from self.expand_event(
                    self.lex(frame.head.form),roles,slot)
    def _compile(self,q):
        # Every inverse route remains live.  A represented graph supplies a
        # particularly well constrained candidate, but it is not a parse
        # switch: learned and acquired alternatives continue into the same
        # coverage accounting and executable competition.  Later evidence
        # may therefore revise an incomplete question interpretation without
        # recompiling the utterance under a different mode.
        from .semantic_query import compile_graph
        yield from compile_graph(self,q)
        for roles,slot,src in self.v.knowledge.parse(q,True):
            op=roles.pop('op')
            yield from self.expand_event(self.lex(op),roles,slot,lesson=src)
        # Embedded complement route: a reporting/attitude matrix
        # clause (``Bedau notes that protests may serve as what
        # purpose?``) must not consume the wh-phrase for the
        # matrix predicate.  When a complementizer token follows
        # a verb-evidenced matrix token and an embedded verb
        # governs the wh-phrase, compile the embedded clause
        # with its own subject span and the wh slot.
        if self.v.language:
            from .grounding import tokenize as _tok
            _toks=_tok(self.v.language,q)
            _ci=next((i for i,w in enumerate(_toks)
                      if i>=2 and w.has('relative','defining')
                      and any(x.has('form:completed','form:ongoing')
                              or x.inflected
                              or (x.known and x.has(
                                  'predicates','verb_like','motion','travel',
                                  'own_state','give','take','say',
                                  'communication','attitude','belief','report'))
                              for x in _toks[:i])),None)
            if _ci is not None:
                _emb=next((j for j in range(_ci+1,len(_toks))
                           if _toks[j].has('form:completed','form:ongoing')
                           or (_toks[j].known and _toks[j].has(
                               'predicates','verb_like','motion','travel',
                               'own_state','give','take','say',
                               'communication'))
                           if not _toks[j].has('aux','cop','modal','drop')),None)
                _wh=next((k for k in range((_emb or 0)+1,len(_toks))
                          if _toks[k].has('interrogative')),None)
                if _emb is not None and _wh is not None:
                    _subj=[w.form for w in _toks[_ci+1:_emb]
                           if not w.has('aux','modal','drop','comma')]
                    _roles={}
                    if _subj:_roles['actor']=' '.join(_subj)
                    yield from self.expand_event(
                        self.lex(_toks[_emb].form),_roles,'item')
        from .semantics import inverse,plans
        requests=tuple(inverse(self.v,q))
        if requests:
            yield from plans(self.v,requests)
        surface=list(tokens(q.replace('’',"'")))
        if (surface and self._wtag(surface[0],'interrogative')
                and any(self._wtag(x,'conj') and not self._wtag(x,'alternative','disjunction')
                        for x in surface)):
            conj=tuple(nested.coordinated(self,surface[1:]))
            if conj:
                yield from conj
        yield from self._acquired(q)
        # There is deliberately no procedural question-parser fallback.  A
        # missing learned construction is observable evidence of a learning
        # gap, not permission to consult a hidden English grammar.
        return
