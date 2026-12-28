"""Project source-owned proposals to the native store. No question or offered answer enters this module."""
from __future__ import annotations
from . import discourse_joint,semantics,constraints,dependencies
import re
from copy import deepcopy
from collections import defaultdict
from dataclasses import dataclass,asdict,replace
from .nucleus import BeliefKernel, Epistemic as E, Evidence, QueryPlan, Interpretation
from .knowledge import Knowledge,tokens
from .journal import digest

SKIP={'op','sign','phase','confidence','speaker','condition','negated','modality','_source','tense','start','end'}
from functools import lru_cache
from .construction import Lexicon

def _default_lexicon():
    return Lexicon.default()

@lru_cache(maxsize=65536)
def cleaned(value,lexicon=None):
    # Leading articles/discourse adverbs are dropped by curriculum tag
    # (``lead_drop``), never by spelling: a language declares which of
    # its forms may lead a nominal without changing the mechanism.
    lex=lexicon or _default_lexicon()
    _edges=''.join(ch for kind in ('separators','pauses','quotes')
                   for ch in lex.edges.get(kind,()))
    words=str(value).strip(_edges).split()
    while words and lex.is_lead_drop(words[0].casefold()):words.pop(0)
    return ' '.join(words)
@lru_cache(maxsize=65536)
def key(value,lexicon=None):return ' '.join(tokens(cleaned(value,lexicon))).strip("'")
@lru_cache(maxsize=65536)
def singular(word,lexicon=None):
    # Plural alternations are curriculum data (``plural_alternations``);
    # the same code applies any language's declared alternation table.
    return (lexicon or _default_lexicon()).singular_word(word)

def proper_label(value,lexicon=None):
    return (lexicon or _default_lexicon()).proper_label(value)

def words_and_roles(text,lexicon=None):
    lex=lexicon or _default_lexicon()
    for m in re.finditer(r"[\w’'\-]+",text):
        word=m.group().casefold().replace('’',"'")
        stem,poss=lex.possessive_stem(word)
        yield (stem,('genitive',) if poss else ())

def unique(xs):return tuple(dict.fromkeys(xs))

def _source_names(values):
    """Flatten provenance collections to individual source strings.

    Contrast-teaching chart rules carry tuple provenance (the pair of
    demonstrations that licensed a rule), so a reading's sources may nest
    one level.  Evidence sources are single strings; flatten here, at the
    claim boundary, preserving order and duplicates removal by caller.
    """
    if values is None:return ()
    if isinstance(values,str):return tuple(values.split())
    out=[]
    for item in values:
        if isinstance(item,(tuple,list)):
            out.extend(_source_names(item))
        elif item:
            out.append(str(item))
    return tuple(out)

@dataclass(frozen=True)
class Claim:
    uid:str
    op:str
    roles:tuple
    time:int
    sign:int
    phase:str
    context:str
    proof:tuple
    origin:str
    confidence:float=1.
    interpretation:str=''
    missing_roles:tuple=()
    tense:str=''
    aspect:tuple=()
    relation_policy:tuple=()
    quantities:tuple=()
    shades:tuple=()
    attributes:tuple=()

class Situation:
    def __init__(self,records,beam=32,language=None,frontier=False):
        self.frontier=bool(frontier)
        self.records=records
        self.k=BeliefKernel(beam=beam)
        if language is not None:
            # Execution-level label matching singularizes through the
            # language's declared alternation rules (data, not code).
            self.k.plural_rules=getattr(language.lexicon,'_plural_rules',())
            # Learned operator alignments (graded posteriors from
            # independent episodes) address execution directly:
            # claim operators match plan operators through them.
            for _form,_post in getattr(language,'operator_posteriors',{}).items():
                self.k.lexicon[str(_form)]=tuple(
                    (str(_name),float(_mass)) for _name,_mass in _post)
        self.knowledge=Knowledge(records)
        self.language=language
        self.labels={}
        self.names=defaultdict(list)
        self.kind=defaultdict(set)
        self.refs={}
        self.event_refs={}
        self.last=[]
        self.claims=[]
        self.blocked=[]
        self.spans=defaultdict(list)
        self.transitions=[]
        self.interactions=[]
        self.disputes=set()
        self._functional=set()
        self._text={r.key:r.data['text'] for r in records if r.kind=='text'}
        self.question_context={}
        self.titles={}
        self.hypotheses=set()
        self.habits={}
        self.conditionals=set()
        self.collections={}
        self.definitions={}
        self.speakers=set()
        self.alignments={}
        self.content_specs=[]
        self.result_specs=[]
        self.source_heads={}
        self.frame_parents={}
        self.inputs=defaultdict(list)
        from .accounting import prepare
        for r in records:
            if r.kind=='text':
                self.k.accounts[r.key]=prepare(language,r.data['text'])
        self.derivations={}
        self.mode_changes=set()
        self.cause_text={}
        self.guarded=set()
        self.readings={}
        for r in records:
            if r.kind=='lesson' and r.data.get('type')=='selection':
                self.k.teach_role(r.data['key'].casefold(),r.data['role'],
                                  dict.fromkeys(r.data['classes'],1.),source=r.source)
            if r.kind!='lesson' or r.data.get('type')!='transition':continue
            op=r.data['key'].casefold()
            guards,writes=r.data['guards'],r.data['writes']
            ports=sorted({p for _,s,v in (*guards,*writes) for p in (s,v)})
            self.k.teach_schema(r.key,op,ports,guards,writes,source=r.source)
            self.guarded.add(op)
        self._read(records)
        self._finish(records)
        if self.frontier and self.language is not None:
            self._seed_lexical_priors()
    def _seed_lexical_priors(self):
        lang=self.language
        ls=getattr(lang,'lexical_space',None)
        if ls is None or not getattr(ls,'counts',None):
            return
        forms=sorted({c.op for c in self.claims if not c.context})
        if not forms:
            return
        priors=lang.lexical_operator_priors(forms)
        for form,post in priors.items():
            existing=self.k.lexicon.get(form)
            if not existing:
                self.k.lexicon[form]=post
                continue
            merged={}
            for name,mass in (*existing,*post):
                merged[name]=max(merged.get(name,0.),float(mass))
            total=sum(merged.values()) or 1.
            self.k.lexicon[form]=tuple(sorted(
                ((k,v/total) for k,v in merged.items()),key=lambda kv:(-kv[1],kv[0])))
    def _finish(self,records):
        discourse_joint.revisit(self)
        constraints.reconsider(self)
        from .schema_execution import reconstruct as reconstruct_schemas
        reconstruct_schemas(self)
        # Execution consumes the same open identity marginals that retrieval
        # will later expose.  Build an initial discourse model before applying
        # consequences, then rebuild after composition because group and state
        # schemas may add further evidence.  At no point is a reference forced
        # merely to make an event executable.
        from .continuity import build
        self.k.identity_evidence={}
        self.k.role_relations={}
        # The initial domains are consumed during execution only by
        # measured-amount inventory options (which fall back to plain
        # binding options when a domain is absent); the authoritative
        # domains are rebuilt after composition below.  Skip the
        # initial discourse build entirely when nothing measured can
        # consume it.
        if any('amount' in dict(c.roles) for c in self.claims):
            self.identity_domains=self.k.identity_domains=build(self,
                trace=self.k.identity_evidence,relations=self.k.role_relations)
        else:
            self.identity_domains=self.k.identity_domains={}
        self.sequence=dependencies.chronology(self)
        self._execute()
        # An explicit temporal clause boundary plus a following result-state
        # frame supplies an endpoint relation even when it does not assert
        # causation (``worked [time-link] the mixture became smooth``).  Store
        # that distinction natively: later questions may use the endpoint,
        # while causal queries still require an independent causal edge.
        if self.language:
            for record in (row for row in records if row.kind=='text'):
                lexical=tuple(w for chunk in self.language.lexicon.chunks(
                              record.data['text']) for w in chunk)
                for boundary,word in enumerate(lexical):
                    if word.role()!='time' or not word.has('clause_link'):continue
                    local=[claim for claim in self.claims
                           if claim.uid.partition('.')[0]==record.key and
                           claim.sign>0 and not claim.context and
                           claim.uid in self.source_heads]
                    left=[claim for claim in local
                          if self.source_heads[claim.uid]<boundary]
                    right=[claim for claim in local
                           if self.source_heads[claim.uid]>boundary and
                           (claim.phase=='result' or any(role in
                            ('attribute','color','result','value')
                            for role,_ in claim.roles))]
                    if not left or not right:continue
                    before=max(left,key=lambda claim:self.source_heads[claim.uid])
                    after=min(right,key=lambda claim:(self.source_heads[claim.uid],
                        claim.phase=='result'))
                    pair=('frame:'+before.uid,'frame:'+after.uid)
                    if not any((row.left,row.relation,row.right)==
                               (pair[0],'ends',pair[1]) for row in self.k.temporal):
                        self.k.add_temporal(pair[0],'ends',pair[1],
                            confidence=min(before.confidence,after.confidence),
                            evidence=unique((*before.proof,*after.proof)))
        for parent,child in self.result_specs:
            pair=('frame:'+parent,'frame:'+child)
            if not any((edge.cause,edge.effect)==pair
                       for edge in self.k.causes.values()):
                left=next((c for c in self.claims if c.uid==parent),None)
                right=next((c for c in self.claims if c.uid==child),None)
                if left and right:
                    self.k.add_cause(*pair,kind='result',
                        confidence=min(left.confidence,right.confidence),
                        evidence=unique((*left.proof,*right.proof)))
        self._explicit_causes()
        self._relational_causes()
        # Relate an attitude to its complement occurrence. Sharing a person
        # or predicate is insufficient to connect two independent reports.
        self.k.content_links=[]
        linked=set()
        for spec in self.content_specs:
            parent=next((c for c in self.claims if c.uid==spec['parent']),None)
            child=next((c for c in self.claims if c.uid==spec['child']),None)
            if not parent or not child:continue
            owner=dict(parent.roles).get(spec.get('owner_role','actor'),'')
            proof=unique((*parent.proof,*child.proof))
            _quote_open=spec.get('quote_open')
            if _quote_open and child.uid.split('.')[0]!=_quote_open:
                # A quoted continuation record links under the parent
                # only because an earlier record opened the quotation:
                # that record is a dependency of the link and of any
                # proof replayed from the link alone.
                _opener=next((c for c in self.claims
                              if c.uid.split('.')[0]==_quote_open),None)
                if _opener:proof=unique((*proof,*_opener.proof))
            world=spec.get('world','')
            if not world or str(world).startswith('content:'):world='frame:'+parent.uid
            edge=self.k.add_content(parent.uid,child.uid,owner=owner,
                mode=spec.get('mode',parent.op),
                factuality=spec.get('factuality','unresolved'),
                world=world,
                control=spec.get('control',''),temporal=spec.get('temporal',''),
                surface=spec.get('surface',''),
                confidence=min(parent.confidence,child.confidence),evidence=proof)
            linked.add((edge.parent,edge.child))
            if spec.get('aspect'):
                self.k.add_aspect(parent.uid,child.uid,spec['aspect'],
                    controller=owner,confidence=edge.confidence,evidence=proof)
        for parent,child in zip(self.claims,self.claims[1:]):
            if (child.phase not in ('intended','hypothetical','attempted') or parent.context or child.context
                or parent.uid.split('.')[0]!=child.uid.split('.')[0] or child.sign<0 or parent.sign<0
                or not self._has(parent.op,'goal','attitude')):continue
            roles=dict(parent.roles)
            if roles.get('actor')!=dict(child.roles).get('actor'):continue
            text=key(self.display(roles['item'])).split() if roles.get('item') else ()
            if (text and self._lemma(text[0])==child.op or
                    not text and parent.interpretation==child.interpretation):
                pair=('frame:'+parent.uid,'frame:'+child.uid)
                if pair not in linked:
                    self.k.add_content(parent.uid,child.uid,owner=roles.get('actor',''),
                        mode=parent.op,factuality='nonactual',world='frame:'+parent.uid,
                        control='subject' if roles.get('actor')==dict(child.roles).get('actor') else '',
                        confidence=min(parent.confidence,child.confidence),
                        evidence=unique((*parent.proof,*child.proof)))
        from .discourse import compose
        compose(self)
        from .accounting import attach
        attach(self)
        from .schema_execution import compose as compose_schemas
        compose_schemas(self)
        self.k.identity_evidence={}
        self.k.role_relations={}
        self.identity_domains=self.k.identity_domains=build(self,
            trace=self.k.identity_evidence,relations=self.k.role_relations)
        from .open_model import carry
        self.k.residuals=carry(self)
        self.source_vocabulary={rid:{self._lemma(key(x['surface'])) for x in b['units']
                                if not x['syntax'] and key(x['surface'])}
                                for rid,b in self.k.accounts.items()}
        self.open_scope=defaultdict(list)
        for c in self.claims:
            rid=c.uid.partition('.')[0]
            scope=('denied' if c.sign<0 else 'reported' if c.context else 'projected'
                   if c.tense=='future' else 'actual' if c.phase in ('actual','ongoing','result','completed')
                   else c.phase)
            self.open_scope[rid].append(scope)
        self.open_scope={r:tuple(t) for r,t in self.open_scope.items()}
        self.semantic_hash=digest([(c.op,c.roles,c.sign,c.phase,c.context,c.time,
                                    c.confidence,c.interpretation,c.tense,c.aspect,
                                    c.relation_policy)
                                   for c in self.claims])
        self.world_hash=digest([self.semantic_hash,[(r.relation,r.subject,r.value,r.start,r.end,r.epistemic) for r in self.k.states],
                                [(q.subject,q.dimension,q.value,q.start,q.end) for q in self.k.quantities],
                                [(r.rev,r.source,r.kind,r.valid,r.payload,r.branch) for r in records]])
    def display(self,x):
        if x is None:return None
        if isinstance(x,float) and x.is_integer():return int(x)
        if isinstance(x,str) and x.startswith('frame:'):
            uid=x.split(':',1)[1]
            if uid in self.cause_text:return self.cause_text[uid]
            event=next((c for c in self.claims if c.uid==uid),None)
            if event:
                roles=dict(event.roles)
                actor=self.labels.get(roles.get('actor'),roles.get('actor'))
                dependent=roles.get('item') or roles.get('attribute')
                patient=self.labels.get(dependent,dependent)
                tail=(' '+str(patient)) if patient is not None else ''
                _pw=key(str(patient)).split()
                _neg_word=(self.language.lexicon.data.get('polar_answers',{})
                           .get('false','') if self.language else '')
                denied=(' '+str(_neg_word) if _neg_word and event.sign<0 and not (
                        len(_pw)==1 and self._word_has(_pw[0],'neg','negative'))
                        else '')
                surface=event.op
                raw=self._text.get(event.uid.split('.')[0],'')
                raw_words=tuple(w for chunk in self.language.lexicon.chunks(raw)
                                for w in chunk) if self.language else ()
                at=next((i for i,w in enumerate(raw_words)
                         if self._lemma(w.form)==event.op),None)
                if at is not None:
                    surface=raw_words[at].form
                    end=next((i for i,w in enumerate(raw_words[at+1:],at+1)
                              if w.has('comma','clause_link') or
                              ((w.known or w.inflected) and
                               not w.has('direction','verb_particle','drop'))),len(raw_words))
                    particles=[w.form for w in raw_words[at+1:end]
                               if w.has('direction','verb_particle') and not w.role() and
                               key(w.form)!=key(str(patient))]
                    if particles:surface+=' '+' '.join(particles)
                if actor is None:return event.op
                return f'{actor} {surface}{tail}{denied}'.strip()
        if isinstance(x,(tuple,list,set)):
            return ' '.join(str(self.display(i)) for i in x if self.display(i) is not None)
        label=self.labels.get(x,x)
        if isinstance(label,(tuple,list,set)):
            label=' '.join(str(i) for i in label)
        return self.knowledge.labels.get(key(label),label)
    def _lemma(self,word):
        return self.language.lemma(word) if self.language else key(word)
    def _contextual_operator(self,operator,text):
        """Resolve a productive form against operations already in context.

        Morphology proposes several reversible roots for one surface
        form.  A unique root already used by an accessible event is
        stronger semantic evidence than the globally most frequent
        suffix reversal.  Ties remain unresolved; there is no strict
        fallback switch.
        """
        if not self.language or not text or not self.last:return operator
        prior={claim.op for claim in self.claims}
        matches={}
        for chunk in self.language.lexicon.chunks(text):
            for word in chunk:
                if self._lemma(word.form)!=operator:continue
                candidates=set(self.language.lexicon.morph.lemmas(word.form))
                for candidate in candidates&prior:
                    matches.setdefault(candidate,set()).add(word.form)
        if len(matches)!=1:return operator
        resolved=next(iter(matches))
        self.k.predicate_aliases[operator]=resolved
        for surface in matches[resolved]:self.k.predicate_aliases[surface]=resolved
        return resolved
    def _has(self,op,*tags):
        return self.language.has(op,*tags) if self.language else False
    def _is_color(self,value):
        words=key(self.display(value)).split()
        return bool(words and self.language and self.language.has(words[0],'color'))
    # -- curriculum-tag surface helpers -------------------------------------
    # Every branch below asks the loaded language description what a form
    # is (pronoun class, conjunction, genitive, proper-name evidence)
    # instead of comparing spellings.  A different curriculum -- or a
    # runtime lesson that adds forms to the same tags -- therefore
    # drives identical mechanisms.
    def _proper_surface(self,text):
        return bool(text and self.language
                    and self.language.lexicon.proper_surface(text))
    def _word_has(self,word,*tags):
        return bool(self.language
                    and self.language.lexicon.word(word).has(*tags))
    def _coord_parts(self,text):
        """Split on this language's additive conjunction tokens.

        The separator is a curriculum ``conj`` form that is not an
        alternative/disjunction form, so ``and``-coordination is found
        without naming any spelling."""
        words=str(text).split()
        parts=[];current=[]
        for word in words:
            if (self._word_has(word,'conj')
                    and not self._word_has(word,'alternative','disjunction')):
                if current:parts.append(' '.join(current));current=[]
            else:current.append(word)
        if current:parts.append(' '.join(current))
        return parts if len(parts)>1 else None
    def register(self,s,ident):
        n=key(s)
        if n and ident not in self.names[n]:
            self.names[n].append(ident)
            if ident in self.k.entities:
                self.k.alias(ident,n)
    def resolve(self,s,loose=True):
        n=key(s)
        if n in self.names:return tuple(self.names[n])
        if not n:return ()
        # An ordinal description denotes the participant already constrained
        # in the active sequence; repeating its noun must not create a fresh
        # generic entity (``the second child``).
        if self.language:
            ordinal_forms=tuple(dict.fromkeys(word for word in n.split()
                if self.language.lexicon.word(word).has('ordinal')))
            ordinal_rows=[]
            for ordinal in ordinal_forms:
                token=self.language.lexicon.word(ordinal)
                index=(-1 if token.has('last','latest','end') else
                       self.language.lexicon.ordinal.get(ordinal))
                if index is not None:
                    rows=[row.subject for row in self.k.ordinals
                          if row.episode==self.k.episode and row.index==index]
                    for claim in self.claims:
                        ports=dict(claim.roles)
                        if (claim.op!='state' or
                                key(self.display(ports.get('relation')))!= 'ordinal' or
                                not ports.get('actor') or not ports.get('value')):continue
                        form=key(self.display(ports['value']))
                        word=self.language.lexicon.word(form)
                        observed=(-1 if word.has('last','latest','end') else
                                  self.language.lexicon.ordinal.get(form))
                        if observed==index:rows.append(ports['actor'])
                    rows=unique(rows)
                    if len(rows)==1:ordinal_rows.append(rows[0])
            if ordinal_rows and len(ordinal_rows)==len(ordinal_forms):
                if len(ordinal_rows)==1:return tuple(ordinal_rows)
                signature=frozenset(ordinal_rows)
                groups=tuple(row.identity for row in self.k.collections.values()
                             if row.episode==self.k.episode and
                             frozenset(x for x,_ in row.members)==signature)
                if groups:return unique(groups)
                evidence=unique(e for member in ordinal_rows
                                for e in getattr(self.k.entities.get(member),'evidence',()))
                group=self.k.new_collection(tuple(ordinal_rows),label=n,
                                            evidence=evidence)
                self.labels[group]=n;self.register(n,group)
                return (group,)
        # Coordination identity is a member set, not the order or spelling of
        # the surface conjunction.  The same operation is therefore used by
        # assertions, questions, and later anaphora.
        _coord=self._coord_parts(n) if self.language else None
        if _coord:
            parts=tuple(_coord)
            members=[]
            for part in parts:
                ids=self.resolve(part,False)
                if len(ids)!=1:members=[];break
                members.append(ids[0])
            if members:
                signature=frozenset(members)
                groups=tuple(row.identity for row in self.k.collections.values()
                             if row.episode==self.k.episode and
                             frozenset(x for x,_ in row.members)==signature)
                if groups:return unique(groups)
                evidence=unique(e for member in members
                                for e in getattr(self.k.entities.get(member),'evidence',()))
                group=self.k.new_collection(tuple(members),label=n,evidence=evidence)
                self.labels[group]=n;self.register(n,group)
                return (group,)
        # Genitives are relational descriptions, not compound names.  Resolve
        # the rightmost head through witnessed ownership/custody or an event
        # association.  This handles both a direct description (Malik's jar)
        # and a nested one (Malik's aunt's jar) without manufacturing a new
        # entity for each spelling.
        ws=n.split()
        _gen_suffix=0
        if len(ws)>1 and self.language:
            _stem,_owned=self.language.lexicon.possessive_stem(ws[-2])
            if _owned:_gen_suffix=len(ws[-2])-len(_stem)
        if _gen_suffix:
            head=ws[-1]
            owner_surface=' '.join(ws[:-1])[:-_gen_suffix]
            owners=self.resolve(owner_surface,False) or self.resolve(owner_surface,True)
            heads=self.resolve(head,False)
            matches=[]
            for candidate in heads:
                for state in self.k.states:
                    if (state.relation.split('::')[-1] in ('owner','custody') and
                            state.subject==candidate and state.value in owners):
                        matches.append(candidate)
                for claim in self.claims:
                    roles=dict(claim.roles)
                    if (roles.get('actor')==candidate and roles.get('to') in owners and
                            self._has(claim.op,'own_state')):
                        matches.append(candidate)
                    if (roles.get('item')==candidate and roles.get('actor') in owners and
                            not self._has(claim.op,'cop','state','equal')):
                        matches.append(candidate)
            matches=unique(matches)
            if matches:return matches
        if n in self.knowledge.references:
            return tuple(self.names.get(key(self.knowledge.references[n]),()))
        if not loose:return ()
        ws=n.split()
        found=[]
        for label,ids in self.names.items():
            parts=label.split()
            _lex=self.language.lexicon if self.language else None
            if parts and ((len(ws)==1 and singular(parts[-1],_lex)==singular(ws[0],_lex)) or
                    (len(ws)>1 and len(parts)>len(ws) and parts[-len(ws):]==ws)):
                found.extend(ids)
        return unique(found)
    def _entity(self,value,role,proof,*,fresh=False,actor=None,definite=False,proper=False):
        label=cleaned(value) or str(value)
        if label.startswith('frame:'):
            if label in self.event_refs:return self.event_refs[label]
            rendered=self.display(label)
            ident=self.k.new_entity(rendered,types=('event',),evidence=unique(proof))
            self.event_refs[label]=ident
            self.labels[ident]=rendered
            self.register(rendered,ident)
            return ident
        if proper and not self._proper_surface(label):label=proper_label(label)
        n=key(label)
        from .reference import location,bind
        address=location(proof,role,n)
        if address and address in self.knowledge.local:
            label,source=self.knowledge.local[address]
            proof.append(Evidence(source,'lesson'))
            n=key(label)
        if n in self.knowledge.references:
            proof.extend(Evidence(s,'lesson') for s in self.knowledge.evidence['reference',n])
            label=self.knowledge.references[n]
            n=key(label)
        if (role=='item' and actor and n.split()
                and all(self._word_has(w,'own','poss_ref') for w in n.split())
                and any(self._word_has(w,'own') for w in n.split())):
            for previous in reversed(self.last[-12:]):
                roles=dict(previous.roles)
                if roles.get('actor')!=actor or not roles.get('item'):continue
                if self._has(previous.op,'own_state','take','receive','acquire','move_item'):
                    proof.extend(previous.proof)
                    return roles['item']
        if (role=='item' and self.language is not None
                and self.language.lexicon.word(n).has('remain')):
            # ``kept the rest`` resumes the remaining quantity of the
            # salient measured item; it is not a fresh entity named
            # ``rest``.  Bind to the item of the latest measured claim
            # so quantity fluents compose.  The remainder class is a
            # learned lexicon tag (``remainder`` is covered when tagged).
            candidates=[]
            for previous in reversed(self.claims):
                proles=dict(previous.roles)
                if 'amount' in proles and proles.get('item'):
                    candidates.append((proles.get('actor')!=actor,previous))
                    break
            if candidates:
                previous=candidates[0][1]
                proof.extend(previous.proof)
                return dict(previous.roles)['item']
        _heads=n.split()
        if (role=='item' and _heads and self.language and (
                self._word_has(_heads[-1],'exclusion','discourse_ordinal')
                or (len(_heads)==1 and self._word_has(_heads[0],'another')))):
            candidates=[]
            for previous in reversed(self.last[-12:]):
                candidate=dict(previous.roles).get('item')
                if not candidate:continue
                words=key(self.display(candidate)).split()
                if words and not self._word_has(words[-1],'exclusion','neg','negative'):
                    if candidate not in [x for x,_ in candidates]:
                        candidates.append((candidate,previous))
            # ``other`` explicitly excludes the immediately salient member.
            # The next distinct alternative is therefore preferred; with
            # fewer than two distinct candidates there is nothing to
            # exclude, so the reference stays unresolved rather than
            # binding back to the only mentioned class member.
            if len(candidates)>1:
                candidate,previous=candidates[min(1,len(candidates)-1)]
                proof.extend(previous.proof)
                return candidate
            # No contrast set: do not manufacture an entity literally
            # named "other".
            return None
        if (role=='actor' and n.split() and self.language
                and self.language.lexicon.word(n).has('discourse_ordinal')):
            # Ordinal anaphora refers to mention order: the former is the
            # first of the last two distinct referents, the latter the
            # second (``A Hare ridiculed ... the Tortoise. The latter,
            # laughing, said ...``).  Collect distinct singular referents
            # in chronological first-mention order across participant
            # ports, skipping collectives and event entities.
            ordered=[];witnesses={}
            for previous in self.claims:
                if previous.context or previous.sign<0:continue
                fields=dict(previous.roles)
                for port in ('actor','item','to','possessor'):
                    value=fields.get(port)
                    if not value:continue
                    for ident,_score in (
                            self.k.binding_options(value) or ((value,1.),))[:1]:
                        entity=self.k.entities.get(ident)
                        if (entity is None or 'event' in entity.types
                                or 'collective' in entity.types
                                or 'partitive' in entity.types
                                or ident in self.k.collections):
                            continue
                        # Ordinal pairs are participant referents, not
                        # every mentioned noun: keep human/animate-headed
                        # identities (chunker proper flags count, mirroring
                        # discourse traits) so intermediate attributes and
                        # objects do not pollute the pair.
                        _label=str(self.display(ident))
                        _word=_label.casefold().split()[-1:] and _label.casefold().split()[-1]
                        _tags=self.language.tags(_word) if self.language and _word else set()
                        if not ('person' in entity.types or 'person' in _tags
                                or 'animate' in _tags
                                or (self._proper_surface(_label)
                                    and not _tags & {'thing','place','food','container'})):
                            continue
                        if ident not in witnesses:
                            witnesses[ident]=previous;ordered.append(ident)
            if len(ordered)>=2:
                # Inventory order defines the pair: the earliest-declared
                # discourse ordinal takes the earlier of the last two
                # referents, later ones the later referent.
                _pair=self.language.lexicon.pair_ordinals.get(n,0)
                candidate=ordered[-2] if _pair==0 else ordered[-1]
                proof.extend(witnesses[candidate].proof)
                return candidate
            return None
        if (role=='actor' and self.language and n.split()
                and any(self._word_has(w,'exclusion','another')
                        for w in n.split())):
            # Contrast and ellipsis are not proper names.
            return None
        token=self.language.lexicon.word(n) if self.language else None
        # Partitives preserve an unknown member as its own identity while
        # binding the group through normal discourse reference.  Repeated
        # mentions can therefore converge on ``one of the frogs`` without
        # collapsing that individual into the entire group.
        _sep=next((i for i,w in enumerate(n.split())
                   if i and self.language.lexicon.word(w).role()
                   in ('possessor',)),None)
        if (self.language and _sep is not None and _sep+1<len(n.split())
                and self.language.lexicon.word(n.split()[0]).has(
                    'placeholder','wildcard','number')):
            _group_words=n.split()[_sep+1:]
            _lt=label.split()
            group=self._entity(' '.join(_group_words),'item',proof,actor=actor)
            rendered=(' '.join(n.split()[:_sep+1])+' '
                      +str(self.display(group) if group
                           else ' '.join(_group_words)))
            existing=self.resolve(rendered,False)
            if existing:return existing[0]
            ident=self.k.new_entity(rendered,types=('partitive',),evidence=unique(proof))
            self.labels[ident]=rendered
            self.register(rendered,ident)
            self.register(label,ident)
            if group:self.collections.setdefault(key(rendered),(group,))
            return ident
        # In a declarative free relative, an interrogative form can stand for
        # a salient previously named activity/thing (``what was fun ...``).
        # This is reference reconciliation, not a lexical substitution.
        if role=='actor' and token and token.has('interrogative') and self.last:
            candidates=[]
            for distance,previous in enumerate(reversed(self.last[-8:])):
                for field in ('actor','item'):
                    candidate=dict(previous.roles).get(field)
                    if not candidate:continue
                    words=key(self.display(candidate)).split()
                    tags=set().union(*(self.language.tags(w) for w in words))
                    rank=2 if 'label' in tags else 1 if 'thing' in tags else 0
                    if rank:candidates.append((rank,-distance,candidate,previous))
            if candidates:
                _,_,candidate,previous=max(candidates,key=lambda row:row[:2])
                proof.extend(previous.proof)
                return candidate
        pronominal=bool(token and token.has('person_ref','subject_ref','object_ref',
                                             'plural_ref','first_person'))
        # Reference classes are curriculum tags: person/plural/object
        # pronouns, possessives, demonstratives, singular references,
        # the numeric placeholder, and locative references all enter
        # the same discourse-binding machinery.
        is_object_ref=bool(token and (token.has('object_ref','pron_object',
                                                'singular_ref','demonstrative')
                                      or (token.has('placeholder')
                                          and token.has('number'))))
        is_location_ref=bool(token and token.has('location_ref'))
        is_possessive_ref=bool(token and token.has('poss_ref'))
        # Locative pronouns enter only in their expletive use (``there``);
        # ordinary locative nouns (``home``) are grounded entities below.
        if (pronominal or is_object_ref or is_possessive_ref
                or (token and token.has('expletive'))):
            if (token and token.has('object_ref') and token.has('singular_ref')
                    and role in ('item','actor') and actor not in self.k.mentions and self.last
                    and not self.claims[-1].context):
                from .binding import focal
                options=focal(self,actor,subject=role=='actor')
                for _,witness in options:proof.extend(witness.proof)
                if len(options)==1:return options[0][0]
                if len(options)>1:
                    ref=self.k.mention(address,label,[(x,1.) for x,_ in options],evidence=unique(proof))
                    self.labels[ref]=label
                    return ref
                # An unbound non-reflexive patient cannot default to its agent.
                return None
            if token and token.has('first_person'):
                speaker=None; speaker_proof=()
                for prev in reversed(self.last[-12:]):
                    if self._has(prev.op,'communication','say','report','attribution'):
                        speaker=dict(prev.roles).get('actor'); speaker_proof=prev.proof
                        if speaker:break
                if speaker and token.has('plural_ref'):
                    speaker_words=key(self.display(speaker)).split()
                    speaker_classes=set().union(*(self.language.lexicon.classes(w)
                                                  for w in speaker_words))
                    for prev in reversed(self.last[-12:]):
                        candidate=dict(prev.roles).get('actor')
                        if not candidate or candidate==speaker:continue
                        if (candidate in self.k.entities and
                                'partitive' in self.k.entities[candidate].types):continue
                        words=key(self.display(candidate)).split()
                        classes=set().union(*(self.language.lexicon.classes(w) for w in words))
                        if speaker_classes and classes&speaker_classes:
                            proof.extend((*speaker_proof,*prev.proof))
                            return candidate
                if speaker:
                    proof.extend(speaker_proof)
                    return speaker
                # A speech frame in this same unit (attribution may
                # follow the quote) names the speaker directly.
                _unit=getattr(self,'_unit_speech',None)
                if _unit and _unit[0]:
                    _existing=self.resolve(_unit[0],False)
                    if _existing:return _existing[0]
                # Quoted first-person without a frame stays unresolved
                # here; it must not default to the document speaker.
                _rid=proof[0].detail[0] if proof and proof[0].detail else None
                _rawtext=self._text.get(_rid,'') if _rid else ''
                _quoted=bool(self.language
                             and _rawtext.lstrip()[:1] in
                             self.language.lexicon.edges.get('quotes',()))
                if not _quoted:
                    # No speech frame in this document: first-person
                    # forms still denote the document's speaker.  Bind
                    # them to one stable speaker entity for this view
                    # instead of dropping the claim (personal prose).
                    speaker=getattr(self,'_speaker_entity',None)
                    if speaker is None:
                        _forms=[f for f in self.language.lexicon.forms_with('first_person')
                                if self.language.lexicon.word(f).has('subject_ref')]
                        _label=min(_forms,key=lambda f:(len(f),f)) if _forms else label
                        speaker=self.k.new_entity(_label,types=('person',),
                                                  evidence=unique(proof))
                        self._speaker_entity=speaker
                        self.labels[speaker]=_label
                        self.register(_label,speaker)
                    return speaker
            if token and token.has('plural_ref'):
                # Subject continuity outranks a recently mentioned plural
                # patient.  Search the discourse actor channel first, then
                # fall back to the other roles.
                if role=='item' and not token.has('subject_ref'):
                    # A negated event still introduces its noun referents.
                    # It does not license the event or its results.
                    for prev in reversed(self.claims):
                        if not discourse_joint.accessible(self,prev,'item'):continue
                        x=dict(prev.roles).get('item')
                        if not x or x==actor:continue
                        noun=key(self.display(x)).split()[-1:]
                        if x in self.k.collections or noun and singular(noun[0])!=noun[0]:
                            proof.extend(prev.proof)
                            return x
                group_rows=[]
                for prev in reversed(self.last):
                    rr=dict(prev.roles)
                    group=rr.get('cohort') or rr.get('actor')
                    if group in self.k.collections:
                        group_rows.append((group,prev))
                        continue
                    label=key(self.display(group)).split() if group else ()
                    if label and singular(label[-1])!=label[-1]:break
                maximal=self.k.maximal_collections(x for x,_ in group_rows)
                if len(maximal)==1:
                    witness=next(prev for group,prev in group_rows if group==maximal[0])
                    proof.extend(witness.proof)
                    return maximal[0]
                if len(maximal)>1:
                    witnesses=[prev for group,prev in group_rows if group in maximal]
                    for prev in witnesses:proof.extend(prev.proof)
                    mention=self.k.mention(address,' '.join(label),((x,1.) for x in maximal),
                                           evidence=unique(proof))
                    self.labels[mention]=' '.join(label)
                    return mention
                for field in ('actor','to','item','location'):
                    for prev in reversed(self.last[-12:]):
                        roles=dict(prev.roles)
                        candidate=roles.get(field)
                        if not candidate:continue
                        if (candidate in self.k.entities and
                                'partitive' in self.k.entities[candidate].types):continue
                        label=key(self.display(candidate)).split()
                        if label and (candidate in self.k.collections or
                                len(self.language.lexicon.variants(label[-1]))>1):
                            proof.extend(prev.proof)
                            return candidate
            if token and token.has('person_ref') and token.has('second_person'):
                speaker_claim=next((prev for prev in reversed(self.last[-12:])
                              if self._has(prev.op,'communication','say','report','attribution') and
                              dict(prev.roles).get('actor')),None)
                speaker=dict(speaker_claim.roles).get('actor') if speaker_claim else actor
                # An explicit speech addressee outranks type-based candidate
                # heuristics: in ``the Fox said to the Crow, 'thou art ...'``
                # the second person is the Crow even when both participants
                # share an animal class.
                if speaker_claim:
                    addressee=dict(speaker_claim.roles).get('to')
                    if addressee and addressee!=speaker:
                        proof.extend(speaker_claim.proof)
                        return addressee
                # The speech frame may belong to a competing interpretation
                # of this same unit (rank>0 claims never enter ``last``), so
                # it is invisible above.  ``_read`` exposes the unit's own
                # communication frame; an explicit addressee there still
                # outranks type-based candidates.
                unit_speech=getattr(self,'_unit_speech',None)
                if (role in ('actor','to') and unit_speech and unit_speech[1]
                        and key(unit_speech[1])!=key(unit_speech[0])):
                    _tok=(self.language.lexicon.word(key(unit_speech[1]))
                          if self.language else None)
                    if _tok and not _tok.has('person_ref','subject_ref','object_ref'):
                        # Names only: the speech claim that introduced the
                        # addressee is processed earlier in this unit, so
                        # its entity already exists.  Re-resolving through
                        # ``_entity`` here would register spurious mentions
                        # and disturb later binding.
                        existing=self.resolve(unit_speech[1],False)
                        if existing:
                            if speaker_claim:proof.extend(speaker_claim.proof)
                            return existing[0]
                # A quoted continuation in a later unit still belongs to the
                # most recent explicit speech frame, whose claim may have
                # been a non-preferred interpretation absent from ``last``.
                for prev in (reversed(self.claims[-16:])
                           if role in ('actor','to') else ()):
                    if not self._has(prev.op,'communication','say','report','attribution'):
                        continue
                    _roles=dict(prev.roles)
                    _to=_roles.get('to')
                    if _to and _to!=_roles.get('actor'):
                        proof.extend(prev.proof)
                        return _to
                    break
                speaker_classes=set(); speaker_tags=set()
                if speaker:
                    speaker_words=key(self.display(speaker)).split()
                    speaker_classes=set().union(*(self.language.lexicon.classes(w)
                                                  for w in speaker_words))
                    speaker_tags=set().union(*(self.language.tags(w) for w in speaker_words))
                candidates=[]
                for prev in reversed(self.last[-10:]):
                    for field in ('actor','to','item'):
                        candidate=dict(prev.roles).get(field)
                        if not candidate or candidate==speaker:continue
                        words=key(self.display(candidate)).split()
                        classes=set().union(*(self.language.lexicon.classes(w) for w in words))
                        tags=set().union(*(self.language.tags(w) for w in words))
                        typed=(candidate in self.k.entities and
                               'person' in self.k.entities[candidate].types)
                        if speaker_classes and classes&speaker_classes:continue
                        if speaker_tags & {'person','animate'} and tags & speaker_tags & {'person','animate'}:
                            continue
                        if typed or tags & {'person','animate'}:candidates.append((candidate,prev))
                if candidates:
                    candidate,prev=candidates[0]
                    proof.extend(prev.proof)
                    return candidate
            # A name supplies no gender evidence.  Let the common binder
            # below preserve all salient compatible people until an explicit
            # pronoun lesson or descriptive grounding distinguishes them.
            bound=bind(self,n,role,proof)
            if bound is not None:return bound or None
            # Discourse focus and factual admission are independent. A report
            # can supply the topic of the next assertion without exporting any
            # of its states. Keep that reference dependency in the new proof.
            if token and token.has('object_ref','pron_object') and self.claims:
                last=self.claims[-1]
                if last.context:
                    topic=dict(last.roles).get('actor')
                    if topic is not None:
                        proof.extend(last.proof)
                        return topic
            fields=(('item','patient') if is_object_ref else ('to','location') if is_location_ref else
                    ('actor','to'))
            if is_object_ref and self.language:
                # Neuter/object references prefer a recent non-animate
                # participant across roles; the immediately preceding patient
                # may itself be a person ("the rope bound him; she gnawed it").
                # When the current actor is already grounded, their own recent
                # patient is a stronger event-role constraint than global
                # recency ("Mia carried a basket ... Mia gave it").
                if actor:
                    if actor in self.k.mentions:
                        options=self.k.binding_options(actor)
                        objects=[]
                        for bearer,_ in options:
                            previous=next((prev for prev in reversed(self.last[-12:])
                                           if dict(prev.roles).get('actor')==bearer and
                                           dict(prev.roles).get('item')),None)
                            if previous:
                                objects.append((dict(previous.roles)['item'],previous))
                        identities=unique(value for value,_ in objects)
                        if len(identities)>1:
                            for _,previous in objects:proof.extend(previous.proof)
                            mention=self.k.mention(f'object-focus:{len(self.k.mentions)}',label,
                                                   ((value,1.) for value in identities),
                                                   evidence=unique(proof))
                            self.labels[mention]=label
                            return mention
                    # A transfer changes discourse possession.  If the next
                    # grounded actor is its recipient, the transferred item
                    # outranks an older object they happened to carry.
                    for prev in reversed(self.last[-12:]):
                        roles=dict(prev.roles)
                        if (roles.get('to')!=actor or not roles.get('item') or
                                not self._has(prev.op,'give','pass','transfer')):continue
                        proof.extend(prev.proof)
                        return roles['item']
                    for prev in reversed(self.last[-12:]):
                        roles=dict(prev.roles)
                        if roles.get('actor')!=actor or not roles.get('item'):continue
                        candidate=roles['item']
                        words=key(self.display(candidate)).split()
                        tags=set().union(*(self.language.tags(w) for w in words))
                        if not tags & {'person','animate','person_ref','pron_person'}:
                            proof.extend(prev.proof)
                            return candidate
                for prev in reversed(self.last[-4:]):
                    roles=dict(prev.roles)
                    for field in ('item','to','actor','location','instrument'):
                        candidate=roles.get(field)
                        if not candidate:continue
                        label=key(self.display(candidate)).split()
                        tags=set().union(*(self.language.tags(w) for w in label))
                        if tags & {'person','animate','person_ref','pron_person'}:continue
                        proof.extend(prev.proof)
                        return candidate
            if token and token.has('male','female'):
                # A gendered pronoun must not default to the most
                # recent actor when that actor carries no person
                # evidence: prefer an explicitly form-matching
                # referent, then a person-typed participant, over
                # an untyped salient entity.
                from .reference import entity_form
                _desired='male' if token.has('male') else 'female'
                for _prev in reversed(self.last):
                    _roles=dict(_prev.roles)
                    _cands=[_roles[k] for k in ('actor','to','item','location')
                            if _roles.get(k) and _roles[k]!=actor
                            and entity_form(self,_roles[k])==_desired]
                    if len(_cands)==1:
                        proof.extend(_prev.proof)
                        return _cands[0]
                for _prev in reversed(self.last):
                    _roles=dict(_prev.roles)
                    _cands=[]
                    for _k in ('actor','to','item','location'):
                        _v=_roles.get(_k)
                        if not _v or _v==actor or _v not in self.k.entities:continue
                        if 'person' in self.k.entities[_v].types:
                            _cands.append(_v)
                    _cands=unique(_cands)
                    if len(_cands)==1:
                        proof.extend(_prev.proof)
                        return _cands[0]
                for _prev in reversed(self.last):
                    _roles=dict(_prev.roles)
                    _cands=[_roles[k] for k in ('actor/owner',)
                            if _roles.get(k) and _roles[k]!=actor
                            and _roles[k] in self.k.entities]
                    _cands=unique(_cands)
                    if len(_cands)==1:
                        proof.extend(_prev.proof)
                        return _cands[0]
            for prev in reversed(self.last):
                roles=dict(prev.roles)
                if self._has(prev.op,'cause'):
                    fields=('item','to','actor')
                if (token and token.has('person_ref','plural_ref')
                        and not token.has('subject_ref','reflexive')
                        and actor):
                    from .reference import entity_form
                    desired=('male' if token.has('male') else
                             'female' if token.has('female') else 'plural')
                    candidates=unique(roles[k] for k in ('actor','to','item','location') if k in roles
                        and roles[k]!=actor and entity_form(self,roles[k])==desired)
                    if len(candidates)==1:
                        proof.extend(prev.proof)
                        return candidates[0]
                    if actor==roles.get('actor'):fields=('to','item')
                if is_object_ref and self._has(prev.op,'cop','stable') and not prev.context:
                    fields=('actor','item')
                candidate=None
                for field in fields:
                    value=roles.get(field)
                    if not value:continue
                    if value in self.k.entities and 'event' in self.k.entities[value].types:continue
                    if (token and token.has('subject_ref')
                            and token.has('male','female') and self.language):
                        words=key(self.display(value)).split()
                        tags=set().union(*(self.language.tags(w) for w in words))
                        if (tags & {'thing','food','place','container','object_ref'} and
                                not tags & {'person','animate','person_ref','pron_person'}):
                            continue
                    candidate=value;break
                if candidate:
                    proof.extend(prev.proof)
                    return candidate
            return None
        _ltoks=label.split()
        _disj=next((i for i in range(1,len(_ltoks))
                    if self._word_has(_ltoks[i].casefold(),
                                      'disjunction','alternative')),None)
        if (_ltoks and _disj is not None
                and self._word_has(_ltoks[0].casefold(),
                                   'alternative','disjunction')):
            left,right=' '.join(_ltoks[1:_disj]),' '.join(_ltoks[_disj+1:])
            ids=[self._entity(z,role,proof) for z in (left,right)]
            m=self.k.mention(f'disjunction:{len(self.k.mentions)}',label,[(i,1.) for i in ids if i],features=(('address',address),),evidence=unique(proof))
            self.labels[m]=label
            return m
        # A definite description can resume the unique salient bearer of a
        # previously asserted class (``Simba is a lion. The lion ...``).
        # Consult proposition memory before exact surface aliases: the value
        # entity ``lion`` denotes the class and must not steal the reference
        # from its bearer. Ambiguous bearers remain unresolved below.
        if definite and self.language and role in ('actor','item'):
            _lex=self.language.lexicon
            wanted={singular(n,_lex),*self.language.lexicon.classes(singular(n,_lex))}
            candidates=[]
            for previous in reversed(self.claims):
                prior=dict(previous.roles)
                if previous.op!='state' or not prior.get('actor'):
                    continue
                relation=key(self.display(prior.get('relation')))
                if relation!='kind' or not prior.get('value'):continue
                known=singular(key(self.display(prior['value'])),_lex)
                classes={known,*self.language.lexicon.classes(known)}
                if wanted&classes:
                    candidates.append((prior['actor'],previous))
            identities=unique(x for x,_ in candidates)
            if len(identities)==1:
                proof.extend(next(row.proof for x,row in candidates if x==identities[0]))
                return identities[0]
            if len(identities)>1:
                for _,row in candidates:proof.extend(row.proof)
                mention=self.k.mention(f'definite:{len(self.k.mentions)}',label,
                                       ((x,1.) for x in identities),
                                       features=(('description',n),),evidence=unique(proof))
                self.labels[mention]=label
                return mention
        ids=self.resolve(label,False)
        if not ids and role=='actor' and token and token.has('animate','thing','noun_like'):
            _lex=self.language.lexicon if self.language else None
            variants=unique(ident for known,idents in self.names.items()
                            if singular(known,_lex)==singular(n,_lex) for ident in idents)
            if len(variants)==1:
                ids=variants
                # A directly observed singular/plural realization is an alias
                # of this unique referent, with its own source evidence.
                if not fresh and ids[0] in self.k.entities:
                    self.k.alias(ids[0],label,evidence=unique(proof))
        if len(ids)>1 and not fresh:
            m=self.k.mention(f'ambiguous:{len(self.k.mentions)}',label,[(i,1.) for i in ids],features=(('address',address),),evidence=unique(proof))
            self.labels[m]=label
            return m
        if ids and not fresh:
            ident=ids[0]
            # A mention without proper-name marking must not erase a
            # source-cased label when a later live mention supplies
            # proper-name evidence (chunker flags, never spelling).
            if proper and not self._proper_surface(label):label=proper_label(label)
            if proper and not self._proper_surface(self.labels.get(ident,'')):
                self.labels[ident]=label
                self.k.alias(ident,label,evidence=unique(proof))
            return ident
        generic=set(self.language.lexicon.data.get('generic_references',())) if self.language else set()
        if definite and self.language and n in generic:
            wanted={n,*self.language.lexicon.classes(n)}
            if wanted:
                candidates=[]
                for ident,known_label in self.labels.items():
                    if ident==actor or ident not in self.k.entities:continue
                    known=self.language.lexicon.classes(key(known_label))
                    if wanted&known:candidates.append(ident)
                if len(set(candidates))==1:
                    ident=candidates[0]
                    proof.extend(self.k.entities[ident].evidence)
                    self.register(label,ident)
                    return ident
            # No antecedent is not a contradiction. Accommodate a new
            # source-owned discourse entity below; a following nominal
            # predicate can type it and later evidence can reconcile it.
        _parts=self._coord_parts(label) if self.language else None
        if (role in ('actor','item') and _parts
                and all(self._proper_surface(x) for x in _parts)):
            _members=tuple(self._entity(x,'member',proof) for x in _parts)
            # Headed coordination: when exactly one conjunct's head
            # carries a nominal class and the rest are proper-only
            # modifiers, that conjunct heads the phrase (a named
            # museum, not a group of museum + person), in whatever
            # order the surface reconstruction presented them.
            _nominal=('thing','place','container','food','person',
                      'animate','substance','noun_like')
            _heads=[key(p).split()[-1:] and key(p).split()[-1] for p in _parts]
            _nominal_idx=[_i for _i,_h in enumerate(_heads)
                          if _h and self.language.lexicon.word(_h).has(*_nominal)]
            if len(_nominal_idx)==1 and _members[_nominal_idx[0]]:
                _head_ident=_members[_nominal_idx[0]]
                self.register(label,_head_ident)
                return _head_ident
            self.collections[n]=_members
        if not fresh and role in ('item','actor') and len(n.split())==1:
            candidates=self.resolve(label)
            # A definite head resumes a unique source-owned compound bearing
            # that head (``a clay block ... the block``).  The old color/proper
            # test treated every other omitted modifier as a new entity.  Use
            # discourse definiteness and uniqueness instead; if several
            # compatible bearers exist, preserve their domain as a mention
            # rather than guessing one or manufacturing a third object.
            _lex=self.language.lexicon if self.language else None
            compound_candidates=unique(candidate for candidate in candidates
                if len(key(self.labels.get(candidate,self.display(candidate))).split())>1 and
                singular(key(self.labels.get(candidate,self.display(candidate))).split()[-1],_lex)==
                singular(n,_lex))
            if definite and len(compound_candidates)==1:
                ident=compound_candidates[0]
                if ident in self.k.entities:
                    proof.extend(self.k.entities[ident].evidence)
                    self.register(label,ident)
                return ident
            if definite and len(compound_candidates)>1:
                for candidate in compound_candidates:
                    if candidate in self.k.entities:
                        proof.extend(self.k.entities[candidate].evidence)
                mention=self.k.mention(
                    f'definite-head:{len(self.k.mentions)}',label,
                    ((candidate,1.) for candidate in compound_candidates),
                    features=(('description',n),),evidence=unique(proof))
                self.labels[mention]=label
                # Mentions are probabilistic binding nodes, not entities, so
                # they enter the surface registry without creating an entity
                # alias edge.
                if mention not in self.names[n]:self.names[n].append(mention)
                return mention
            if len(candidates)==1:
                original=self.labels[candidates[0]]
                _ow=key(original).split()
                # Exact-form colour evidence only: the variant-unioned
                # tag set would let a plural (``oranges``) inherit its
                # singular's colour and wrongly resume the old entity.
                _exact=('color' in self.language.lexicon.forms.get(_ow[0],()))
                # A definite (or properly named) single-head mention
                # resumes the unique earlier bearer of that head, even
                # when the bearer is a plain plural or a possessive
                # phrase.  Resuming by head instead of minting a
                # second entity keeps one referent across mention forms.
                _singular_use=any(
                    dict(prev.roles).get('amount') is not None
                    and self.language.scalar(
                        key(self.display(dict(prev.roles)['amount'])))==1
                    and candidates[0] in dict(prev.roles).values()
                    for prev in self.claims)
                _head_resume=((definite or proper) and _ow
                              and singular(_ow[-1],_lex)==singular(n,_lex)
                              and (proper or _singular_use)
                              and candidates[0] not in self.k.collections
                              and candidates[0] not in
                                  {row.subject for row in self.k.ordinals}
                              and not any(self.language.lexicon.word(w).has('ordinal')
                                          for w in _ow))
                if ((_ow and _exact) or _head_resume
                        or (self._proper_surface(original)
                            and len(original.split())>1
                            and not self._proper_surface(label))):
                    proof.extend(self.k.entities[candidates[0]].evidence)
                    self.register(label,candidates[0])
                    return candidates[0]
        # A definite possessive description (``the world's museum``)
        # resumes the unique earlier bearer of its head instead of
        # minting a fragment: possessive modifiers describe the
        # bearer, they do not distinguish a new one.  Color/attribute
        # modifiers still distinguish (red box != blue box).
        if definite and role in ('actor','item') and self.language:
            _toks=key(label).split()
            _lex=self.language.lexicon
            if len(_toks)>1 and all(
                    _lex.possessive_stem(t)[1] or _lex.word(t).has('poss_ref','possessive')
                    for t in _toks[:-1]):
                _cands=unique(
                    ident for _lab,_ids in self.names.items()
                    for ident in _ids
                    if key(_lab).split()
                    and singular(key(_lab).split()[-1],_lex)==singular(_toks[-1],_lex)
                    and ident in self.k.entities
                    and ident not in self.k.collections
                    and 'event' not in self.k.entities[ident].types)
                if len(_cands)==1:
                    proof.extend(self.k.entities[_cands[0]].evidence)
                    self.register(label,_cands[0])
                    return _cands[0]
        if n in self.collections and all(self.collections[n]):
            ident=self.k.new_collection(self.collections[n],label=label,evidence=unique(proof))
        else:
            _types=(('person',) if proper and (role=='actor'
                                              or role.endswith('/owner'))
                    else ())
            _first=self.language.lexicon.word(n.split()[0]) \
                if (self.language and len(n.split())>1) else None
            if (not _types and _first is not None
                    and (_first.has('form:ongoing')
                         or (_first.inflected
                             and not _first.has('form:completed','tense:past')))):
                # A participial phrase surface is an event description,
                # not a discourse referent: type it event so pronoun
                # binding and focus never treat it as a person.
                _types=('event',)
            ident=self.k.new_entity(label,types=_types,evidence=unique(proof))
        self.labels[ident]=label
        self.register(label,ident)
        return ident
    def _semantic_competition(self,proposals):
        """Remove a structural referent reading dominated by a richer event.

        Cleft/focus constructions may initially propose both an anaphoric
        copula and the event it organizes. If the copular actor is a learned
        object-reference form and its complement is already an argument of a
        fuller event, asserting identity would bind that reference to an
        unrelated recent object. Keep the executable event and discard only
        the dominated structural claims.
        """
        if not self.language or self.frontier:return proposals
        # Unknown-head dominance (appositive signature): a claim
        # whose operator the lexicon does not know, whose actor is a
        # surface the language data does not contain at all (a
        # modifier parsed as a subject), and whose item is already
        # the actor of a known-operator claim in the same record, is
        # a garbled duplicate reading (an appositive noun parsed as
        # a predicate).  Novel verbs with grounded actors survive --
        # they are how new vocabulary is heard.
        _actions=getattr(self.language.lexicon,'actions',{})
        _forms=getattr(self.language.lexicon,'forms',{})
        _dominated=set()
        _scalars={**self.language.lexicon.data.get('scalar_values',{}),
                  **self.language.lexicon.data.get('scalar_scales',{})}
        for _i,_row in enumerate(proposals):
            _op=str(_row.get('op',''))
            if not _op or _op in _actions:continue
            _actor_surface=str(_row.get('actor',''))
            _actor_toks_all=key(_actor_surface).split()
            _known_competitor=any(
                _j!=_i and str(_other.get('op','')) in _actions
                for _j,_other in enumerate(proposals))
            if not _known_competitor:continue
            # Scalar-headed bogus claims: a quantity word parsed as
            # the actor of an unknown predicate (``million objects``
            # -> objects{million}) while known claims carry the
            # record.  Legitimate unknown verbs keep grounded actors.
            if any(_t in _scalars or self.language.lexicon.word(_t).has('number')
                   for _t in _actor_toks_all):
                _dominated.add(_i)
                continue
            if 'actor' in str(_row.get('_proper_roles','')).split():
                continue
            _ungrounded=[t for t in _actor_toks_all if t not in _forms]
            _item=key(str(_row.get('item','')))
            if not _item or not _ungrounded:continue
            if any(_j!=_i and str(_other.get('op','')) in _actions
                   and key(str(_other.get('actor','')))==_item
                   for _j,_other in enumerate(proposals)):
                _dominated.add(_i)
        if _dominated:
            proposals=[_row for _i,_row in enumerate(proposals) if _i not in _dominated]
            if not proposals:return proposals
        structural=[]
        for row in proposals:
            actor=key(row.get('actor',''));item=key(row.get('item',''))
            if (actor and item and self._has(str(row.get('op','')),'cop','stable')
                    and self.language.has(actor,'object_ref','demonstrative')):
                richer=any(other is not row and other.get('op')!='state'
                           and not self._has(str(other.get('op','')),'cop')
                           and item in {key(v) for k,v in other.items()
                                        if k in ('actor','item','to','location','purpose')}
                           and key(other.get('actor',''))!=actor for other in proposals)
                if richer:structural.append((actor,item))
        if not structural:return proposals
        kept=[]
        for row in proposals:
            op=str(row.get('op',''));actor=key(row.get('actor',''))
            item=key(row.get('item',''));value=key(row.get('value',''))
            if any((self._has(op,'cop','stable') and (actor,item)==pair) or
                   (op=='state' and key(row.get('relation',''))=='identity' and
                    {actor,value}==set(pair)) or
                   (actor==pair[0] and op!='state' and not self._has(op,'cop') and
                    any(other is not row and other.get('op')==op and
                        key(other.get('actor',''))!=actor and
                        pair[1] in {key(v) for k,v in other.items()
                                    if k in ('item','to','location','purpose')}
                        for other in proposals)) for pair in structural):
                continue
            kept.append(row)
        return kept
    def _read(self,records):
        scenario=''
        pending_quote=None
        _quote_parent=None;_in_quote=False;_prev_record_key=None
        _quote_open_key=None
        for r in records:
            semantic_nodes={}
            d=r.data
            if r.kind in ('lesson','marker'):continue
            if r.kind=='tracks':
                self.k.ingest_perception(d['ids'],d['facts'],r.valid,r.source)
                continue
            if r.kind=='concept':
                from .relational import RelationalCognition
                RelationalCognition(self.k).teach_concept(d['label'],source=r.source,**d['knowledge'])
                continue
            raw=d.get('text','')
            quote_marks=(self.language.lexicon.edges.get('quotes',()) if self.language else ())
            quoted=bool(raw.lstrip()[:1] in quote_marks)
            if quoted and not _in_quote and self.language:
                # A quoted record following a speech/attitude claim
                # in the immediately preceding record is that
                # claim's content across the record boundary.
                for _cand in reversed(self.claims):
                    if _cand.uid.split('.')[0]!=_prev_record_key:break
                    if _cand.phase not in ('actual','completed'):continue
                    _opw=self.language.lexicon.word(_cand.op)
                    _item_w=self.language.lexicon.word(str(
                        self.display(dict(_cand.roles).get('item') or '')))
                    if (_opw.has('attitude','belief','report',
                                 'communication','say','goal','objective',
                                 'aspectual')
                            or (_opw.inflected
                                and not self.language.lexicon.noun(_opw))
                            or (_item_w.inflected
                                and not self.language.lexicon.noun(_item_w))):
                        _quote_parent=_cand.uid;_in_quote=True
                        _quote_open_key=r.key;break
            if quoted and self.last:
                prior=self.last[-1]
                addressee=dict(prior.roles).get('actor')
                if addressee:pending_quote=(addressee,prior.proof,r.key)
            used_attribution=False
            if r.kind=='text':
                words=tuple(words_and_roles(
                    raw,self.language.lexicon if self.language else None))
                if not any(x for x,_ in words):
                    self.blocked.append((r.key,'nonlexical observation'))
                    continue
                self.k.add_partial((x for x,_ in words),tokens=words,source=r.source,time=r.valid)
                learned=list(self.knowledge.parse(raw))
                # Grounding a record is a pure function of the record
                # and the language state, yet sequential ingestion
                # re-decodes every earlier record on each rebuild.
                # Memoize pre-discourse proposals (with their
                # interpretation registrations) on the language, keyed
                # by record, text and a rebuild version that bumps
                # whenever derived language state changes.
                _pcache=None;_ckey=None;_hit=None;_registrations=[]
                if not learned and self.language and not self.frontier:
                    _pcache=getattr(self.language,'_proposal_cache',None)
                    if _pcache is None:_pcache=self.language._proposal_cache={}
                    _ckey=(getattr(self.language,'_proposal_version',0),r.key,raw)
                    _hit=_pcache.get(_ckey)
                if learned: proposals=[{**a,'_source':s} for a,_,s in learned]
                elif _hit is not None:
                    proposals=deepcopy(_hit[0])
                    for _name,_conf,_construction in _hit[1]:
                        self.k.interpretations[_name]=Interpretation(
                            _name,_conf,construction=_construction,
                            evidence=(Evidence(r.source,'language_hypothesis',_conf),))
                        self.k._world_groups[_name]=('text',_name.rsplit(':h',1)[0])
                elif self.language:
                    from .grounding import tokenize,maximal,align
                    lexical=tokenize(self.language,raw)
                    acquired=maximal(self.language,lexical,self.language.statements(raw))
                    from .grounding import segments
                    proposals=[]
                    for lo,hi,readings in semantics.pieces(self.language,lexical,acquired):
                        readings=semantics.analyses(self.language,lexical[lo:hi],readings)
                        # Assign one uncertainty variable per source clause.
                        # Shared facts are certain with respect to this choice.
                        local=[]
                        group=f'{r.key}:{lo}'
                        signatures=[self.language._claim_tree(row.claims)[1:] for row in readings]
                        common=set.intersection(*(set(s) for s in signatures)) if signatures else set()
                        for rank,row in enumerate(readings):
                            interpretation=f'{group}:h{rank}' if len(readings)>1 else ''
                            if interpretation:
                                self.k.interpretations[interpretation]=Interpretation(
                                    interpretation,row.confidence,construction=repr(row.signature),
                                    evidence=(Evidence(r.source,'language_hypothesis',row.confidence),))
                                self.k._world_groups[interpretation]=('text',group)
                                _registrations.append(
                                    (interpretation,row.confidence,repr(row.signature)))
                            for a,sig in zip(row.claims,signatures[rank]):
                                shared=sig in common and len(readings)>1
                                if shared and rank:continue
                                local.append({**a,'_sources':_source_names(row.sources),'_segment':lo,
                                   '_confidence':min(1. if shared else row.confidence,
                                                     float(a.get('_semantic_confidence',1.))),
                                   '_interpretation':'' if shared else interpretation,'_rank':rank})
                        for prop in align(self.language,lexical[lo:hi],local):
                            semantics.refine(self,lexical[lo:hi],prop)
                            if '_alignment' in prop and (lo or hi!=len(lexical)):
                                anchors,_,head=prop['_alignment']
                                prop['_alignment']=(tuple(replace(x,start=x.start+lo,end=x.end+lo)
                                    for x in anchors),tuple(w.form for w in lexical),head+lo)
                            proposals.append(prop)
                else:proposals=[]
                proposals=self._semantic_competition(proposals)
                if _ckey is not None and _hit is None and _pcache is not None:
                    if len(_pcache)>=8192:_pcache.clear()
                    _pcache[_ckey]=(deepcopy(proposals),tuple(_registrations))
                discourse_joint.enrich(self,raw,proposals)
                # Enrichment can reveal that two language hypotheses have the
                # exact same executable meaning (for example once a formerly
                # dropped nominal owner is reconstructed).  They are one
                # semantic world, not duplicate events.  Merge their mass and
                # provenance before claims receive occurrence identities.
                merged={};order=[]
                for proposal in proposals:
                    signature=(proposal.get('_segment',0),tuple(sorted(
                        (k,repr(v)) for k,v in proposal.items()
                        if not k.startswith('_') and k not in
                        ('confidence','interpretation'))))
                    if signature not in merged:
                        merged[signature]=dict(proposal);order.append(signature)
                        continue
                    old=merged[signature]
                    old['_confidence']=min(1.,float(old.get('_confidence',1.))+
                                            float(proposal.get('_confidence',1.)))
                    old['_interpretation']=''
                    for field in ('_sources','_semantic_sources','_semantic_supports'):
                        values=[]
                        for raw_values in (old.get(field,()),proposal.get(field,())):
                            values.extend(_source_names(raw_values))
                        if values:old[field]=tuple(dict.fromkeys(values))
                proposals=[merged[key] for key in order]
                # Interpretations remain probabilistic, but their events must
                # enter discourse in source order.  A parser is free to emit
                # a coordinated second predicate first; letting that internal
                # enumeration become discourse order prevents its pronoun
                # from seeing the explicit object in the first clause.
                proposals.sort(key=lambda row:(int(row.get('_segment',0)),
                    int(row.get('_source_head',10**6)),int(row.get('_rank',0))))
                for w,_ in words:
                    root=self._lemma(w)
                    if root and root!=w:self.k.predicate_aliases[w]=root
            else:proposals=d['claims'] if 'claims' in d else [d['claim']]
            _first=(self.language.lexicon.chunks(raw)[0][0]
                    if self.language and r.kind=='text'
                    and self.language.lexicon.chunks(raw)
                    and self.language.lexicon.chunks(raw)[0] else None)
            _opener=bool(_first and (_first.has('generic_time_link')
                                     or (_first.has('clause_link')
                                         and _first.has('interrogative'))))
            if r.kind=='text' and _opener:
                prefix=raw.split(',')[0]
                lexical=tuple(w for chunk in self.language.lexicon.chunks(prefix)
                              for w in chunk) if self.language else ()
                past=any(w.has('tense:past','form:completed') or
                         (w.inflected and not w.has('link','clause_link','relative'))
                         for w in lexical)
                # A fronted temporal clause with a past event is an
                # observed, ordered episode.  Only generic/present
                # conditional readings create a hypothetical scenario
                # namespace, named by the curriculum's declared
                # temporal-context prefix.
                if _first.has('generic_time_link') or not past:
                    self.conditionals.add(r.key)
                    _ctx=(self.language.lexicon.data.get('temporal_context_prefix')
                          or _first.form)
                    scenario=_ctx+' '+key(prefix.split(' ',1)[-1]) if ' ' in prefix else _ctx
                else:scenario=''
            elif not (_first and _first.has('person_ref','plural_ref','object_ref',
                                             'subject_ref')
                      and not _first.has('first_person','second_person')):
                scenario=''
            if not proposals:
                self.blocked.append((r.key,'no grounded clause'))
            surface_entities={}
            # Entity identity belongs to an overt source mention, not to the
            # semantic role chosen by one parse.  Competing interpretations
            # can attach the same span to different predicates/ports; those
            # alternatives must still share its referent.  Otherwise an
            # anaphor can lose a noun merely because each world minted a
            # different entity ID for the same words.
            source_mentions={}
            source_forms=tuple(key(word) for word,_ in words_and_roles(
                raw,self.language.lexicon if self.language else None))
            def overt_mention(value):
                parts=tuple(key(value).split())
                if not parts:return None
                hits=[i for i in range(len(source_forms)-len(parts)+1)
                      if source_forms[i:i+len(parts)]==parts]
                return ((hits[0],hits[0]+len(parts),' '.join(parts))
                        if len(hits)==1 else None)
            if r.kind=='text':
                # A gloss (``zou means you``, ``zou is a word for you``) is
                # how a speaker teaches a form in prose.  Register the
                # highest-confidence qualifying gloss as a source-owned
                # equivalence in this situation's knowledge: ``lexicon``
                # rewrites a glossed operator at claim build and
                # ``references`` substitutes a glossed surface before
                # resolution, so later sentences use the taught form.
                # Rebuilding from journal records replays or retracts the
                # gloss with its source.  Only an unknown (or quoted) form
                # being taught qualifies -- a known noun that ``means``
                # something is signification, not a definition -- and
                # reported or multi-token variants are not unqualified
                # teaching.
                _glosses=[]
                for _proposal in proposals:
                    _roles={k for k in _proposal
                            if not k.startswith('_')
                            and k not in ('confidence','interpretation')}
                    _op=self._lemma(str(_proposal.get('op','')).casefold())
                    _actor=key(str(_proposal.get('actor','')))
                    # Gloss triggers are curriculum data, not surface
                    # spellings: a language's own inventory tags its
                    # equivalence verbs (``equivalence``) and its
                    # metalinguistic head noun (``gloss_head``), and its
                    # copula carries the ``cop`` tag.  The same mechanism
                    # then reads any language's glosses.
                    _opw=(self.language.lexicon.word(
                        str(_proposal.get('op','')).casefold())
                        if self.language else None)
                    _iw=(self.language.lexicon.word(
                        key(str(_proposal.get('item',''))))
                        if self.language else None)
                    _target=None
                    if _opw is not None and _opw.has('equivalence') \
                            and not _proposal.get('phase') \
                            and _roles=={'op','actor','item'}:
                        _target=key(str(_proposal.get('item','')))
                    elif _opw is not None and _opw.has('equivalence') \
                            and not _proposal.get('phase') \
                            and _roles=={'op','actor'}:
                        # Infinitive citation (``zorpe means to sing``)
                        # parses as an equivalence subject plus a
                        # purpose sibling over the same actor; the
                        # purpose form is the glossed equivalent.
                        for _sib in proposals:
                            if (_sib is not _proposal
                                    and key(str(_sib.get('actor','')))==_actor
                                    and _sib.get('purpose')):
                                _target=key(str(_sib['purpose']))
                                break
                    elif _opw is not None and _opw.has('cop') \
                            and _proposal.get('to') \
                            and _roles<={'op','actor','item','to',
                                         'item_attribute','item/modifier'} \
                            and _iw is not None and _iw.has('gloss_head'):
                        _target=key(str(_proposal.get('to','')))
                    # Infinitive citation forms (``to glorpe means to
                    # sing``) carry the language's goal-link marker;
                    # strip any leading such tokens so the taught
                    # citation and gloss are single forms.
                    def _strip_infinitive(surface):
                        words=surface.split()
                        while (len(words)>1 and self.language
                               and self.language.lexicon.word(words[0]).has('goal_link')):
                            words=words[1:]
                        return ' '.join(words)
                    if _target:_target=_strip_infinitive(_target)
                    _actor=_strip_infinitive(_actor)
                    if not _target or len(_actor.split())!=1 \
                            or len(_target.split())!=1 or _actor==_target:
                        continue
                    _word=(self.language.lexicon.word(_actor)
                           if self.language else None)
                    if _word is not None and _word.known or (_word is not None and _word.tags):
                        _raw_cf=raw.casefold()
                        _quotes=(self.language.lexicon.edges.get('quotes',())
                                 if self.language else ())
                        _quoted=any(f"{q}{_actor.casefold()}" in _raw_cf
                                    or f"{_actor.casefold()}{q}" in _raw_cf
                                    for q in _quotes if q)
                        if not _quoted:continue
                    _glosses.append((float(_proposal.get('_confidence',1.)),
                                     _actor,_target))
                if _glosses:
                    _glosses.sort(key=lambda row:-row[0])
                    _conf,_a,_b=_glosses[0]
                    _votes=self.knowledge.votes[_a];_votes[_b]+=1.
                    self.knowledge.origins[_a,_b].add(r.source)
                    _leaders=[k for k,n in _votes.items()
                              if n==max(_votes.values()) and n>0]
                    if len(_leaders)==1:
                        self.knowledge.lexicon[_a]=_leaders[0]
                        self.knowledge.references[_a]=_leaders[0]
                        _ev=self.knowledge.evidence['reference',_a]
                        if r.source not in _ev:_ev.append(r.source)
                    else:
                        self.knowledge.lexicon.pop(_a,None)
                        if self.knowledge.references.get(_a) in _leaders:
                            self.knowledge.references.pop(_a,None)
                # Cross-situational alignment over the whole situation: a
                # child also learns a form from varied minimal pairs
                # anywhere in the text (``you are kind`` beside ``zou art
                # kind``, ``I thank you`` beside ``I thank zou``).  Frames
                # are indexed by (operator, every role surface but one);
                # a later frame with the same signature but a different
                # occupant in the free role -- a curriculum-tagged pronoun
                # on one side, an unknown form on the other -- votes for
                # that equivalence, as does the same full frame under a
                # different unknown operator.  A mapping activates only
                # after two distinct frame signatures support it, so a
                # single pair teaches nothing and parallel sentences about
                # different things never align.  Only semantic frames,
                # curriculum tags, and this language's own chunker flags
                # are consulted -- no surface pattern of any one language.
                def _visible(_p):
                    return {k: key(str(v)) for k, v in _p.items()
                            if not k.startswith('_')
                            and k not in ('confidence','interpretation')}
                _current=[_visible(_p) for _p in proposals]
                _index=getattr(self,'_frame_index',None)
                if _index is None:_index=self._frame_index={}
                _support=getattr(self,'_align_support',None)
                if _support is None:_support=self._align_support={}
                _active=getattr(self,'_align_active',None)
                if _active is None:_active=self._align_active=set()
                _pronoun_tags={'person_ref','subject_ref','object_ref',
                               'poss_ref','pron_person','pron_object',
                               'first_person','plural_ref'}
                def _word(_surface):
                    return (self.language.lexicon.word(_surface)
                            if self.language else None)
                # Name guard from this language's chunker: a name
                # alternating with a pronoun (``he smiled`` / ``Milo
                # smiled``) must not align.  The chunker flags proper
                # tokens wherever they occur in running text, while a
                # pronoun substitute also occurs unflagged in running
                # position (``I thank zou``) even when a minimal pair
                # itself is sentence-initial (where the chunker flags
                # every initial token alike).
                _proper_forms=getattr(self,'_proper_forms',None)
                if _proper_forms is None:_proper_forms=self._proper_forms=set()
                _running_forms=getattr(self,'_running_forms',None)
                if _running_forms is None:_running_forms=self._running_forms=set()
                if self.language:
                    _seen_content=False
                    for _chunk in self.language.lexicon.chunks(raw):
                        for _tok in _chunk:
                            if not any(ch.isalpha() for ch in _tok.form):
                                continue
                            if _seen_content:
                                if _tok.proper:
                                    _proper_forms.add(_tok.form.casefold())
                                else:
                                    _running_forms.add(_tok.form.casefold())
                            _seen_content=True
                _found=set()
                for _after in _current:
                    if 'phase' in _after:continue
                    _op=self._lemma(_after.get('op',''))
                    for _role in ('actor','item','to','possessor'):
                        if _role not in _after:continue
                        _sig=(_op,_role,tuple(sorted(
                            (k,v) for k,v in _after.items()
                            if k not in (_role,'op'))))
                        for _surface in _index.get(_sig,()):
                            for _known,_unknown in ((_after[_role],_surface),
                                                    (_surface,_after[_role])):
                                if not _known or not _unknown or _known==_unknown:
                                    continue
                                if len(_known.split())!=1 or len(_unknown.split())!=1:
                                    continue
                                _kw=_word(_known);_uw=_word(_unknown)
                                if _kw is None or _uw is None:continue
                                if not (_kw.tags&_pronoun_tags):continue
                                if _uw.known or _uw.tags:continue
                                _found.add(('ref',_unknown,_known,_sig))
                    _osig=tuple(sorted((k,v) for k,v in _after.items()
                                       if k!='op'))
                    for _known_op in _index.get(('op',_osig),()):
                        for _known,_unknown in ((_op,_known_op),
                                                (_known_op,_op)):
                            if not _known or not _unknown or _known==_unknown:
                                continue
                            if len(_known.split())!=1 or len(_unknown.split())!=1:
                                continue
                            _kw=_word(_known);_uw=_word(_unknown)
                            if _kw is None or _uw is None:continue
                            if not _kw.known:continue
                            if _uw.known:continue
                            _found.add(('op',_unknown,_known,('op',_osig)))
                for _kind,_unknown,_known,_sig in _found:
                    _support.setdefault((_kind,_unknown,_known),set()).add(_sig)
                for (_kind,_unknown,_known),_sigs in list(_support.items()):
                    if len(_sigs)<2 or (_kind,_unknown,_known) in _active:
                        continue
                    if _kind=='ref' and (_unknown in _proper_forms
                                         or _unknown not in _running_forms):
                        continue
                    _rivals=[k for (kd,u,k),c in _support.items()
                             if kd==_kind and u==_unknown and k!=_known
                             and len(c)>=2]
                    if _rivals:continue
                    _active.add((_kind,_unknown,_known))
                    _votes=self.knowledge.votes[_unknown];_votes[_known]+=1.
                    self.knowledge.origins[_unknown,_known].add(r.source)
                    _leaders=[k for k,n in _votes.items()
                              if n==max(_votes.values()) and n>0]
                    if len(_leaders)!=1:continue
                    self.knowledge.lexicon[_unknown]=_known
                    if _kind=='ref':
                        self.knowledge.references[_unknown]=_known
                        _ev=self.knowledge.evidence['reference',_unknown]
                        if r.source not in _ev:_ev.append(r.source)
                # Index this unit only after querying, so proposal variants
                # of one sentence never align with each other.
                for _after in _current:
                    if 'phase' in _after:continue
                    _op=self._lemma(_after.get('op',''))
                    for _role in ('actor','item','to','possessor'):
                        if _role not in _after:continue
                        _sig=(_op,_role,tuple(sorted(
                            (k,v) for k,v in _after.items()
                            if k not in (_role,'op'))))
                        _index.setdefault(_sig,set()).add(_after[_role])
                    _osig=tuple(sorted((k,v) for k,v in _after.items()
                                       if k!='op'))
                    _index.setdefault(('op',_osig),set()).add(_op)
            seen_proposals=set()
            # Expose this unit's explicit speech frame (speaker, addressee)
            # to second-person resolution while its claims are built; see
            # the second-person branch of ``_entity``.
            self._unit_speech=None
            for _proposal in proposals:
                _op=str(_proposal.get('op','')).casefold()
                if _proposal.get('to') and _op and self._has(
                        _op,'communication','say','report','attribution'):
                    self._unit_speech=(str(_proposal.get('actor','')),
                                       str(_proposal['to']))
                    break
            for i,proposal in enumerate(proposals):
                data=dict(proposal)
                if data.get('_setting_ambiguous'):
                    self.blocked.append((r.key,'setting or participant',data.get('actor'),
                                         data.get('attribute',data.get('value'))))
                    continue
                semantic=tuple(sorted((k,str(v).casefold()) for k,v in data.items()
                                      if not k.startswith('_') and k not in
                                      ('confidence','interpretation')))
                semantic=(data.get('_segment',0),data.get('_interpretation',''),semantic)
                if semantic in seen_proposals:continue
                seen_proposals.add(semantic)
                proof=[Evidence(r.source,'perception' if r.kind=='perception' else 'report',1.,(r.key,i,d.get('offset',0),len(raw),r.branch))]
                if '_source' in data:proof.append(Evidence(data['_source'],'lesson'))
                proof.extend(Evidence(s,'lesson') for s in _source_names(data.get('_sources',())))
                semantic_sources=data.get('_semantic_sources',())
                if not isinstance(semantic_sources,(tuple,list)):
                    semantic_sources=str(semantic_sources).split()
                semantic_supports=data.get('_semantic_supports',())
                if not isinstance(semantic_supports,(tuple,list)):
                    semantic_supports=str(semantic_supports).split()
                proof.extend(Evidence(str(s),'semantic_rule')
                             for s in semantic_sources)
                proof.extend(Evidence(str(s),'semantic_support')
                             for s in semantic_supports)
                op=self._contextual_operator(str(data['op']).casefold(),raw)
                if (pending_quote and not quoted and data.get('actor') and
                        not any(data.get(x) for x in ('item','to')) and self.language):
                    chunks=tuple(self.language.lexicon.chunks(raw))
                    first=chunks[0][0] if chunks and chunks[0] else None
                    if first and first.inflected:
                        addressee,evidence,_=pending_quote
                        data['item']=self.display(addressee)
                        proof.extend(evidence)
                        used_attribution=True
                _actor_words=str(data.get('actor','')).split()
                if (_actor_words and self.language
                        and self._word_has(_actor_words[-1].casefold(),'conj')
                        and not self._word_has(_actor_words[-1].casefold(),
                                               'alternative','disjunction')
                        and raw.startswith(data['actor']+' ')):
                    tail=raw[len(data['actor']):].strip().split()
                    if tail and self._proper_surface(tail[0]):data['actor']+=' '+tail[0]
                for w in tokens(raw):
                    # Attribute an inflected use to the explicit lexical
                    # lesson that licenses it.  Similarity comes from learned
                    # morphology; no runtime suffix table is consulted.
                    forms=[surface for surface,meaning in self.knowledge.lexicon.items()
                           if meaning==op and (surface==w or self.language and
                              self.language.lexicon.similarity(w,surface)>=.9)]
                    for surface in forms:
                        proof.extend(Evidence(s,'lesson') for s in
                                     sorted(self.knowledge.origins[surface,op]))
                _rewritten=self.knowledge.lexicon.get(op,op)
                if _rewritten!=op:
                    # A direct taught-form rewrite carries the same
                    # lesson provenance as the morph-root branch below:
                    # without it the proof cannot cite the gloss record
                    # that licenses the operator, and subset replay of
                    # the evidence records cannot reproduce the claim.
                    proof.extend(Evidence(s,'lesson') for s in
                                 sorted(self.knowledge.origins[op,_rewritten]))
                    op=_rewritten
                if op==str(data.get('op','')).casefold() and self.language:
                    # A taught citation form (``glorp``) is glossed in its
                    # base shape, while claim operators arrive lemmatized
                    # from inflected surfaces (``glorped`` -> ``glorpe``).
                    # A learned morph root that is itself taught may
                    # therefore rewrite the operator.
                    for _cand in self.language.lexicon.morph.lemmas(op):
                        _cand=self._lemma(_cand)
                        if _cand in self.knowledge.lexicon:
                            op=self.knowledge.lexicon[_cand]
                            proof.extend(Evidence(s,'lesson') for s in
                                         sorted(self.knowledge.origins[_cand,op]))
                            break
                if op in self.knowledge.roles:
                    mapping=self.knowledge.roles[op]
                    data={mapping.get(k,k):v for k,v in data.items()}
                    proof.extend(Evidence(s,'lesson') for s in self.knowledge.evidence['role',op])
                if (self.language and 'amount' not in data and data.get('item') and
                        self._has(op,'give','pass','transfer') and
                        self.language.scalar(data['item']) is not None):
                    # Numeric transfer ellipsis: "gave two to Ben" opens an
                    # amount port; the unique live inventory supplies its
                    # dimension. The operator category and scalar mapping are
                    # learned memory, not lexical spellings in this mechanism.
                    data['amount']=data.pop('item')
                if (self.language and self._has(op,'communication','say','attribution') and
                        not data.get('to') and data.get('actor')):
                    current=key(data['actor'])
                    for previous in reversed(self.last[-8:]):
                        if not self._has(previous.op,'communication','say','attribution'):continue
                        prior=dict(previous.roles)
                        recipient=prior.get('to') or prior.get('item')
                        if not recipient or key(self.display(recipient))!=current:continue
                        if prior.get('actor'):
                            data['to']=self.display(prior['actor'])
                            proof.extend(previous.proof)
                        break
                _dirs=(set(self.language.lexicon.data.get('directions',()))
                       if self.language else set())
                _unit_words=str(data.get('unit','')).split()
                if ('amount' in data and len(_unit_words)>1
                        and _unit_words[0].casefold() in _dirs):
                    _rest=' '.join(_unit_words[1:])
                    data.update(item=_rest,unit=_rest)
                if len(_unit_words)==1 and _unit_words[0].casefold() in _dirs:
                    previous=next((dict(x.roles)['unit'] for x in reversed(self.last) if 'unit' in dict(x.roles)),None)
                    if previous:
                        data.update(item=self.display(previous),unit=self.display(previous))
                if ('amount' in data and not data.get('item') and self.language and
                        (data.get('item_attribute') or any(
                            self.language.has(word,'plural_ref','demonstrative')
                            for word,_ in words_and_roles(
                                raw,self.language.lexicon)))):
                    # Numeric nominal ellipsis keeps the measured kind from
                    # the immediately accessible quantified episode.  The
                    # cue is structural (a residual modifier/demonstrative),
                    # and actor continuity prevents an unrelated count from
                    # supplying the unit.
                    actor_name=key(str(data.get('actor','')))
                    previous=next((claim for claim in reversed(self.last[-12:])
                        if dict(claim.roles).get('item') and
                           dict(claim.roles).get('amount') and
                           (not actor_name or key(self.display(
                               dict(claim.roles).get('actor')))==actor_name)),None)
                    if previous:
                        prior=dict(previous.roles)
                        data['item']=self.display(prior['item'])
                        if prior.get('unit'):data.setdefault('unit',self.display(prior['unit']))
                        proof.extend(previous.proof)
                phase=data.get('phase','actual')
                if data.get('condition'):phase='hypothetical'
                if phase not in ('intended','attempted','ongoing','completed','actual','prevented','hypothetical','habitual','result'):
                    phase='hypothetical'
                context=key(data.get('speaker','')) or scenario
                if context:self.speakers.add(context)
                sign=-1 if data.get('sign',1)==-1 or data.get('negated') else 1
                if (self.language and self._has(op,'cause') and data.get('actor') and self.claims):
                    actor_words=key(data['actor']).split()
                    if actor_words and self.language.has(actor_words[0],
                            'demonstrative','object_ref','singular_ref'):
                        antecedent=self.claims[-1]
                        data['actor']='frame:'+antecedent.uid
                        proof.extend(antecedent.proof)
                roles={}
                # An impersonal predicate supplies no referential actor.
                if (self.language and data.get('actor') and self.language.has(data['actor'],'object_ref')
                    and set(self.language.lexicon.data.get('impersonal_classes',()))
                    & self.language.lexicon.classes(op)):
                    data=dict(data)
                    data.pop('actor')
                    data['setting']='ambient'
                definite_roles=set(str(data.get('_definite_roles','')).split())
                proper_roles=set(str(data.get('_proper_roles','')).split())
                fresh_roles=set(str(data.get('_fresh_roles','')).split())
                shade_role=str(data.get('_shade_role',''))
                # The same referent appears in all dependent facts. Surface offsets remain in the source record.
                claim_uid=f'{r.key}.{i}'
                bindings=discourse_joint.bind(self,r,data,context,claim_uid)
                for role in sorted(data):
                    v=data[role]
                    if v is None or role in SKIP or role.startswith('_') or not str(v).strip():continue
                    if not isinstance(v,(str,int,float)):continue
                    if (role.endswith('/owner') and self.language and
                            any(g for _,g in words_and_roles(
                                str(data.get(role[:-6],'')),self.language.lexicon))
                            and self.language.has(str(v),'poss_ref')):
                        # In ``his aunt's jar`` the possessive determiner
                        # constrains the inner nominal (his aunt); it is not a
                        # second assertion that he owns the outer jar.  The
                        # genitive description itself is resolved by
                        # ``resolve`` against the source-owned relation graph.
                        # An overt lexical owner (``June's nose``) remains a
                        # material entity and must be projected.
                        continue
                    if role=='amount' and self.language:
                        scalar=self.language.scalar(v)
                        if scalar is not None:v=str(scalar)
                    fresh=role in fresh_roles
                    mention_key=None
                    if '_alignment' in data:
                        anchors,_,_=data['_alignment']
                        aligned=[a for a in anchors if a.path==role]
                        if len(aligned)==1:
                            anchor=aligned[0]
                            mention_key=(anchor.start,anchor.end,key(anchor.surface))
                    if mention_key is None:
                        # Productive and shallow analyses can assign the same
                        # overt nominal to different semantic ports before an
                        # alignment anchor exists.  A unique source span is
                        # still decisive identity evidence: rival meanings of
                        # one mention must share its entity rather than minting
                        # entities per parse.  Repeated surfaces remain open.
                        mention_key=overt_mention(v)
                    if role=='item' and self._has(op,'own_state') and data.get('actor') and self.resolve(v,False):
                        _indef=(self.language.lexicon.forms_with('indefinite')
                                if self.language else frozenset())
                        _alt='|'.join(re.escape(x) for x in sorted(_indef,key=len,reverse=True))
                        fresh=fresh or bool(re.search(r'\b(?:'+_alt+r')\s+'+re.escape(cleaned(v))+r'\b',raw,re.I))
                    x=None
                    if (role=='item' and not fresh and self.language and roles.get('actor') and
                            any(self.language.has(w,'poss_ref') for w,_ in words_and_roles(raw,self.language.lexicon))):
                        possessors=[c for c in self.last if dict(c.roles).get('actor')==roles['actor']
                                    and self._has(c.op,'own_state') and dict(c.roles).get('item')
                                    and key(self.display(dict(c.roles)['item']))==key(v)]
                        if len(possessors)==1:
                            x=dict(possessors[0].roles)['item']
                            proof.extend(possessors[0].proof)
                    if role==shade_role and data.get('shade') and not fresh:
                        shade=key(data['shade'])
                        candidates=[]
                        descriptor_context=[]
                        for claim in self.claims:
                            prior=dict(claim.roles)
                            target=prior.get('shade_target')
                            if (target and prior.get('shade') and
                                    singular(key(self.display(target)))==singular(key(v))):
                                descriptor_context.extend(claim.proof)
                                if key(self.display(prior['shade']))==shade:
                                    candidates.append(target)
                        for ident,label in self.labels.items():
                            if singular(key(label))!=singular(key(v)):continue
                            if any(key(self.display(state.value))==shade for state in
                                   self.k.states if state.relation=='color' and
                                   state.subject==ident and state.active(self.k.now)):
                                candidates.append(ident)
                        if len(set(candidates))==1:
                            x=candidates[0]
                            proof.extend((*self.k.entities[x].evidence,*descriptor_context))
                    descriptor=data.get(role+'_attribute')
                    if descriptor and not x:
                        # Ordinal descriptions are graph constraints over an
                        # existing sequence, not ordinary adjective/name
                        # pairs.  Resolve the complete description through the
                        # same native operation used by questions and anaphora.
                        if (self.language and
                                self.language.has(str(descriptor),'ordinal')):
                            ordered=self.resolve(f'{descriptor} {v}',False)
                            if len(ordered)==1 and not fresh:
                                x=ordered[0]
                                if x in self.k.entities:
                                    proof.extend(self.k.entities[x].evidence)
                        # Qualify every argument independently. Contrasting
                        # landmarks cannot share identity via their noun head.
                        if not x:
                            candidates={}
                            for prior in self.claims:
                                fields=dict(prior.roles)
                                for port,bearer in prior.roles:
                                    attr=fields.get(port+'_attribute')
                                    if attr and key(self.display(bearer))==key(v):
                                        candidates[bearer]=(key(self.display(attr)),prior)
                            matches=[i for i,(a,_) in candidates.items() if a==key(descriptor)]
                            if len(matches)==1 and not fresh:
                                x=matches[0]
                                proof.extend(candidates[x][1].proof)
                            elif candidates and not matches:fresh=True
                    surface_key=(role,key(v),key(descriptor or (data.get('shade','') if role==shade_role else '')))
                    if role in bindings:
                        x,basis=bindings[role]
                        if x=='@subject':x=roles.get('actor')
                        proof.extend(basis)
                        if (role=='actor' and x and x!='@subject'
                                and str(data.get('actor') or '')
                                and self.language.has(str(data['actor']),
                                                      'person_ref','plural_ref',
                                                      'subject_ref','object_ref')):
                            # The joint resolver returned one unique
                            # referent for this pronoun.  Record the
                            # commitment separately from continuity
                            # posteriors (which must stay honest);
                            # decision stability consults it only to
                            # break an exact tie toward the committed
                            # referent.
                            if not hasattr(self,'joint_unique_actors'):
                                self.joint_unique_actors=set()
                            self.joint_unique_actors.add((claim_uid,role))
                    if not x and mention_key in source_mentions:
                        x=source_mentions[mention_key]
                        # Identity reuse is not proposition dependence.  The
                        # same overt mention can support two complementary
                        # semantic rows, but the later row must not inherit
                        # the earlier row's report as proof; doing so makes a
                        # state transition look like a contradiction of its
                        # own source.  Proper-name evidence may still improve
                        # the shared entity's presentation.
                        if (role in proper_roles and x in self.k.entities and
                                not self._proper_surface(
                                    self.labels.get(x,str(v)))):
                            rendered=proper_label(str(v))
                            self.labels[x]=rendered
                            self.k.alias(x,rendered,evidence=unique(proof))
                    if not x and fresh and surface_key in surface_entities:
                        x=surface_entities[surface_key]
                    group=data.get({'actor':'_members','item':'_patient_group'}.get(role,''))
                    if group:
                        from .grounding import bind_group
                        x=bind_group(self,group,v,proof)
                        if not x:continue
                    # An open joint binding is uncertainty, not evidence that
                    # contextual grounding must be disabled. Retain its domain
                    # for document-level revision, but admit a unique referent
                    # available from the ordinary discourse resolver now.
                    if not x:
                        x=self._entity(v,role,proof,fresh=fresh,actor=roles.get('actor'),
                                       definite=role in definite_roles,proper=role in proper_roles)
                    if x and fresh:surface_entities[surface_key]=x
                    if x and mention_key:source_mentions.setdefault(mention_key,x)
                    if x:
                        if (role=='item' and self.language and
                                self.language.has(str(v),'object_ref','plural_ref') and
                                roles.get('actor')):
                            actor_patients=unique(dict(prev.roles)['item']
                                for prev in self.last[-12:]
                                if dict(prev.roles).get('actor')==roles['actor'] and
                                dict(prev.roles).get('item') and
                                not self._has(prev.op,'cop','state','equal'))
                            antecedent=next((prev for prev in reversed(self.last[-12:])
                                if dict(prev.roles).get('actor')==roles['actor'] and
                                dict(prev.roles).get('item')==x and
                                not self._has(prev.op,'cop','state','equal')),None)
                            if antecedent:
                                if not hasattr(self,'reference_constraints'):
                                    self.reference_constraints={}
                                current=list(self.reference_constraints.get((claim_uid,role),()))
                                # A pronoun following exactly one accessible
                                # patient of its resolved actor is a grammatical
                                # centering constraint, not a recency guess.
                                # Multiple prior patients retain the weaker
                                # shared-role marker and remain probabilistic.
                                marker=(('unique_actor_patient'
                                         if actor_patients==(x,)
                                         else 'shared_actor_patient'),
                                        antecedent.uid)
                                if marker not in current:current.append(marker)
                                # A causal/result bridge supplies an
                                # independent discourse constraint: A acted
                                # on X, X entered a result state, then A acted
                                # on "it".  This is stronger than mere
                                # co-participation (A found a ball under a
                                # chair and later gave "it"), yet it still
                                # reweights an open identity domain rather
                                # than forcing a binding.
                                bridge=next((prev for prev in reversed(self.last[-12:])
                                    if prev.uid!=antecedent.uid and
                                    prev.time>=antecedent.time and
                                    dict(prev.roles).get('actor')==x and
                                    (prev.phase=='result' or self._has(
                                        prev.op,'direct_state') or
                                     self._has(prev.op,'state','equal') and
                                     any(name in dict(prev.roles) for name in
                                         ('attribute','color','value')))),None)
                                if bridge:
                                    marker=('result_patient_chain',antecedent.uid,bridge.uid)
                                    if marker not in current:current.append(marker)
                                self.reference_constraints[claim_uid,role]=tuple(current)
                            # Transfer creates an executable continuity
                            # constraint: when the current actor was the
                            # recipient of a prior transfer, a following
                            # object reference preferentially denotes that
                            # transferred patient. If the transfer patient was
                            # itself grounded by actor/patient continuity, the
                            # two independent event-role joins form a decisive
                            # chain rather than a recency-only guess.
                            transfer=next((prev for prev in reversed(self.last[-12:])
                                if self._has(prev.op,'give','pass','transfer') and
                                dict(prev.roles).get('to')==roles['actor'] and
                                dict(prev.roles).get('item')==x),None)
                            if transfer:
                                previous=getattr(self,'reference_constraints',{}).get(
                                    (transfer.uid,'item'),())
                                if any(marker and marker[0] in
                                       ('shared_actor_patient','unique_actor_patient')
                                       for marker in previous):
                                    if not hasattr(self,'reference_constraints'):
                                        self.reference_constraints={}
                                    current=list(self.reference_constraints.get(
                                        (claim_uid,role),()))
                                    marker=('transfer_patient_chain',transfer.uid)
                                    if marker not in current:current.append(marker)
                                    self.reference_constraints[claim_uid,role]=tuple(current)
                        roles[role]=x
                        if role=='frequency' and data.get('_frequency_value') is not None:
                            self.k.scalars[x]=data['_frequency_value']
                        if role=='amount' and self.language:
                            scalar=self.language.scalar(str(v))
                            if scalar is not None:self.k.scalars[x]=scalar
                        start=raw.casefold().find(str(v).casefold())
                        size=len(str(v))
                        _amt_scalar=(self.language.scalar(str(v))
                                     if role=='amount' and self.language else None)
                        if _amt_scalar is not None:
                            # Exact cardinal tokens only: the value must
                            # not cite a digit inside a larger number or
                            # an unrelated date.  Token boundaries are
                            # whitespace/edge spans from curriculum data.
                            _edge_chars=''.join(
                                ch for kind in ('separators','pauses','quotes')
                                for ch in self.language.lexicon.edges.get(kind,()))
                            hits=[m.span() for m in re.finditer(r'\S+',raw)
                                  if self.language.scalar(
                                      m.group().strip(_edge_chars))==_amt_scalar]
                            if len(hits)==1:
                                start,end=hits[0]
                                size=end-start
                            else:start=-1
                        if start>=0:self.spans[x].append((r.key,d.get('offset',0)+start,d.get('offset',0)+start+size))
                if 'companion' in roles and 'actor' in roles and roles['actor']!=roles['companion']:
                    from .reconstruction import collection
                    participants=[roles['actor'],roles['companion']]
                    if all(x in self.k.entities for x in participants):
                        label=', '.join(self.display(x) for x in participants)
                        gid=collection(self.k,participants,label,tuple(proof))
                        self.labels[gid]=label
                        roles['cohort']=gid
                if data.get('_same_actor') and self.claims:
                    same=dict(self.claims[-1].roles).get('actor')
                    if same:roles['actor']=same
                if shade_role and roles.get(shade_role):
                    roles['shade_target']=roles[shade_role]
                _ihead=key(self.display(roles['item'])).split()[-1:] if 'item' in roles else []
                if (self._has(op,'give') and 'to' not in roles and 'item' in roles and _ihead
                        and self._word_has(_ihead[0],'speaker','communication','attribution')):
                    inquiries=[prev for prev in self.last
                               if self._has(prev.op,'attribution','communication','speaker')
                               and roles.get('actor') in (dict(prev.roles).get('to'),dict(prev.roles).get('item'))]
                    people={dict(row.roles).get('actor') for row in inquiries}
                    if len(people)==1 and None not in people:
                        roles['to']=next(iter(people))
                        proof.extend(inquiries[-1].proof)
                if (data.get('actor') and 'actor' not in roles
                        and data.get('_content_parent')):
                    # A pronoun subject inside an attitude complement
                    # (``Malik believed it was looking...``) refers to the
                    # participant of the parent event; ordinary reference
                    # resolution has no access to that scoped world.
                    parent_uid=semantic_nodes.get(str(data['_content_parent']))
                    parent=next((c for c in self.claims if c.uid==parent_uid),None)
                    actor_word=(self.language.lexicon.word(key(data['actor']))
                                 if self.language is not None else None)
                    neuter_pronoun=bool(
                        actor_word is not None
                        and actor_word.has('object_ref','pron_object','poss_ref')
                        and not actor_word.has('person_ref','pron_person','pron_plural',
                                                'plural_ref'))
                    if neuter_pronoun:
                        candidate=None;witness=None
                        if parent is not None:
                            proles=dict(parent.roles)
                            candidate=proles.get('item') or proles.get('to')
                            witness=parent
                        if candidate is None:
                            # The parent attitude may name only its holder;
                            # the referent then lives in a sibling claim of
                            # the same world (``the duck`` was the item of
                            # the preceding ``think``).  Prefer the nearest
                            # preceding non-person participant in this
                            # record.
                            rid=claim_uid.split('.')[0]
                            for prior in reversed(self.claims[-12:]):
                                if prior.uid.split('.')[0]!=rid:continue
                                for port,value in prior.roles:
                                    if port not in ('actor','item','to'):continue
                                    label=str(self.display(value)).split()
                                    tags=set().union(*(self.language.tags(w) for w in label)) if self.language else set()
                                    if tags & {'person','animate','person_ref','pron_person'}:continue
                                    if value in self.k.entities and 'event' in self.k.entities[value].types:continue
                                    candidate=value;witness=prior;break
                                if candidate:break
                        if candidate:
                            roles['actor']=candidate
                            if witness is not None:proof.extend(witness.proof)
                if data.get('actor') and 'actor' not in roles:
                    self.blocked.append((r.key,'unbound actor'))
                    continue
                if not roles:continue
                confidence=float(data.get('_confidence',1.))
                interpretation=str(data.get('_interpretation',''))
                missing_roles=tuple(dict.fromkeys(str(data.get('_missing_roles','')).split()))
                tense=str(data.get('_tense',''))
                aspect=tuple(dict.fromkeys(str(data.get('_aspect','')).split()))
                relation_policy=tuple((name,data['_relation_'+name]) for name in
                                      ('functional','persistent','symmetric','transitive')
                                      if '_relation_'+name in data)
                # Owned qualifier tuples (FDD-1R): taken from the claim's
                # underscore tuple keys when present; legacy flat-only
                # claims synthesize single entries in this one place.
                def _tuples(key_name,width):
                    rows=[]
                    for entry in data.get(key_name,()) or ():
                        try:
                            if len(entry)!=width:continue
                        except TypeError:continue
                        rows.append(tuple(entry))
                    return tuple(rows)
                quantities=tuple((str(r),str(a),str(u) if u is not None else None)
                                 for r,a,u in _tuples('_quantities',3))
                if not quantities and 'amount' in roles:
                    # Synthesize only where the legacy dimension was
                    # already deterministic: an explicit unit surface,
                    # a present item filler, or a copular actor.  Other
                    # flat-only shapes keep empty tuples so the legacy
                    # ledger derivation in _inventory still applies.
                    if data.get('unit'):
                        _role=next((x for x in ('item','possessor')
                                    if x in roles),None)
                    elif 'item' in roles:
                        _role='item'
                    elif 'actor' in roles and self._has(op,'cop'):
                        _role='actor'
                    else:
                        _role=None
                    if _role:
                        quantities=((_role,str(data.get('amount')),
                                     str(data['unit']) if data.get('unit') else None),)
                shades=tuple((str(r),str(s)) for r,s in _tuples('_shades',2))
                if not shades and data.get('shade'):
                    _srole=(shade_role or ('actor' if self._has(op,'naming')
                                           else 'item' if 'item' in roles else 'actor'))
                    shades=((_srole,str(data['shade'])),)
                attributes=tuple((str(r),str(a)) for r,a in _tuples('_attributes',2))
                if not attributes:
                    attributes=tuple((k[:-len('_attribute')],str(v))
                                     for k,v in data.items()
                                     if k.endswith('_attribute')
                                     and isinstance(v,(str,int,float)))
                claim=Claim(claim_uid,op,tuple(sorted(roles.items())),r.valid,sign,phase,
                            context,unique(proof),r.kind,confidence,interpretation,missing_roles,
                            tense,aspect,relation_policy,quantities,shades,attributes)
                if '_source_head' in data:
                    self.source_heads[claim.uid]=int(data['_source_head'])
                node=str(data.get('_semantic_node',''))
                if node:semantic_nodes[node]=claim.uid
                parent_node=str(data.get('_content_parent',''))
                parent_uid=semantic_nodes.get(parent_node)
                if parent_uid:
                    self.frame_parents[claim.uid]='frame:'+parent_uid
                    self.content_specs.append(dict(
                        parent=parent_uid,child=claim.uid,
                        owner_role=str(data.get('_content_owner_role','actor')),
                        mode=str(data.get('_content_mode','content')),
                        factuality=str(data.get('_content_factuality','unresolved')),
                        world=str(data.get('_content_world','')),
                        control=str(data.get('_content_control','')),
                        temporal=str(data.get('_content_temporal','')),
                        surface=str(data.get('_content_surface','')),
                        aspect=str(data.get('_aspect_phase',''))))
                result_parent=semantic_nodes.get(str(data.get('_result_parent','')))
                if result_parent:self.result_specs.append((result_parent,claim.uid))
                if data.get('_unattached'):
                    self.blocked.append((claim.uid,('unattached',*data['_unattached'])))
                if '_alignment' in data:
                    self.alignments[claim.uid]=data['_alignment']
                    self.derivations[claim.uid]=data.get('_head_lemma',op)
                if data.get('_mode_change'):self.mode_changes.add(claim.uid)
                self.claims.append(claim)
                if r.kind=='text':self.inputs[r.key].append((claim,{port:data.get(port) for port in roles}))
                if ((not context or scenario and context==scenario) and
                        phase in ('actual','completed','ongoing') and int(data.get('_rank',0))==0):
                    # Discourse focus tracks referents, not polarity:
                    # participants of a denied occurrence remain
                    # available to later pronouns (their sign still
                    # gates actualization in _execute).
                    self.last.append(claim)
                if self._has(op,'naming','rename') and 'item' in roles and 'actor' in roles and sign>0 and phase=='actual':
                    self.titles[roles['actor']]=roles['item']
            if _in_quote and _quote_parent:
                _local_parent=_quote_parent
                for _claim in self.claims:
                    if _claim.uid.split('.')[0]!=r.key:continue
                    if (_claim.phase in ('actual','completed')
                            and self.language
                            and self.language.lexicon.word(_claim.op).has(
                                'attitude','belief','report','communication',
                                'say','goal','objective','aspectual')):
                        # An in-record speech claim parents later
                        # claims of this and following quoted records.
                        _local_parent=_claim.uid;_quote_parent=_claim.uid
                        _quote_open_key=r.key
                        continue
                    if _claim.uid in self.frame_parents:continue
                    self.frame_parents[_claim.uid]='frame:'+_local_parent
                    self.content_specs.append(dict(
                        parent=_local_parent,child=_claim.uid,
                        owner_role='actor',mode='content',
                        factuality='unresolved',world='',control='',
                        temporal='',surface='',aspect='',
                        quote_open=_quote_open_key))
                if raw.rstrip()[-1:] in quote_marks:
                    _in_quote=False;_quote_parent=None;_quote_open_key=None
            _prev_record_key=r.key
            self._unit_speech=None
            if used_attribution:pending_quote=None
    def _relation(self,rel,ctx):
        return ctx+'::'+rel if ctx else rel
    def _write(self,rel,subject,value,c,parents=(),*,single=True,qualifier=None,
               bounded=False,persistent=False):
        if not subject or value is None:return
        rel=self._relation(rel,c.context)
        if single and rel not in self._functional:
            self.k.teach_relation(rel,functional=True,source='@persistence')
            self._functional.add(rel)
        proof=unique((*c.proof,*parents))
        if c.phase=='intended':
            # A desired child frame is referable but is not a forecast of the
            # document world.  Ordinary future assertions remain predictions.
            mode=E.COUNTERFACTUAL if c.uid in self.frame_parents else E.PREDICTED
        elif c.tense=='future':mode=E.PREDICTED
        elif c.phase in ('hypothetical','attempted'):mode=E.COUNTERFACTUAL
        else:mode=E.OBSERVED if c.origin=='perception' else E.REPORTED
        # Tense locates the reported event.  A state *caused* by that event
        # normally persists until another transition ends it (was named,
        # moved, painted); only a directly asserted past state is bounded to
        # the past merely by its tense.
        from .incidence import state_interval
        stamp,end=state_interval(c.time,c.tense,'perfect' in c.aspect,
                                 c.op=='state' and not persistent,bounded)
        row=self.k.add_state(rel,subject,value,time=stamp,end=end,epistemic=mode,evidence=proof,
                             confidence=c.confidence,interpretation=c.interpretation or None,
                             polarity=-1 if c.phase=='prevented' else c.sign)
        if rel.split('::')[-1]=='location':
            roles=dict(c.roles)
            marker=qualifier or (roles.get('relation') if value in (roles.get('location'),roles.get('to')) else None)
            if marker:
                row.qualifier=key(self.display(marker))
                if self.language and self.language.has(row.qualifier,'inside'):
                    self.k.enclosures.add(row.qualifier)
                if (self.language and self.language.has(row.qualifier,'destination')
                        and self._has(c.op,'move_item','travel') and not self._has(c.op,'transfer')):
                    self.k.destinations.add(row.qualifier)
        self.transitions.append((c.uid,rel,subject,value,c.time,c.sign,tuple(e.source for e in proof)))
    def state(self,rel,sub,t=None,context=''):
        name=self._relation(rel,context)
        rows=self.k.solve(QueryPlan(('?value',),(('state',name,sub,'?value',self.k.now if t is None else t),)))
        return rows
    def _inventory(self,c,actor,item,to,roles):
        from .cardinality import confirmed_delta,known_stock,outgoing
        if not confirmed_delta(c.sign,c.phase,c.tense,c.context,c.interpretation):return
        def options(role,identity):
            domain=self.identity_domains.get(c.uid,{}).get(role,())
            return domain or (self.k.binding_options(identity) if identity else ())
        actor_options=options('actor',actor)
        to_options=options('to',to)
        item_options=options('item',item)
        def settled(identity,domain):
            options=domain
            return options[0][0] if len(options)==1 else identity
        actor,item,to=(settled(actor,actor_options),settled(item,item_options),
                       settled(to,to_options))
        try:amount=float(self.display(roles['amount']))
        except (ValueError,TypeError):return
        # An overt measured object is the dimension.  Earlier code discarded
        # it whenever the parser had not redundantly emitted a separate
        # ``unit`` role, then tried to guess from prior inventory.  That made
        # the first statement in an episode impossible to ground.
        # A quantified subject denotes a measured collection even when the
        # clause has no patient (``five ducks were ...``).  The collection is
        # the ledger subject and its singular head is the dimension.
        _lex=self.language.lexicon if self.language else None
        contextual=()
        if c.quantities:
            # Tuple-backed: dimension is the owning quantity's unit
            # surface, or the owning role filler's surface (as the
            # legacy item derivation did).  No ledger heuristic.
            _orole,_oamount,_ounit=c.quantities[0]
            _ofiller=(roles.get(_orole) or item
                      or (actor if self._has(c.op,'cop') else None))
            _ous=(_ounit or (self.display(_ofiller) if _ofiller else ''))
            unit=singular(key(_ous),_lex) if _ous else ''
        else:
            raw_unit=roles.get('unit') or item or (actor if self._has(c.op,'cop') else None)
            unit=singular(key(self.display(raw_unit)),_lex) if raw_unit else ''
            def _anaphoric(u,*tags):
                # A measured kind is lexical; a pronoun/placeholder/direction
                # word (ignoring declared preposition links) is an anaphor
                # whose unit must be recovered from the live ledger.
                ws=[w for w in u.split()
                    if not (self.language and self.language.lexicon.word(w).role())]
                return bool(ws) and all(self._word_has(w,*tags) for w in ws)
            if not unit or _anaphoric(unit,'plural_ref','object_ref','pron_object',
                                      'placeholder','number','quantity',
                                      'demonstrative','poss_ref'):
                units={q.unit for q in self.k.quantities if q.subject==actor and q.active(c.time)}
                if len(units)==1:
                    unit=next(iter(units))
                    contextual=self.k.quantity(actor,unit,unit=unit,time=c.time)[0][0].evidence
                else:return
            if _anaphoric(unit,'plural_ref','object_ref','pron_object','placeholder') and item:unit=singular(key(self.display(item)),_lex)
        if not unit or c.sign<0 or c.context:return
        def ledger(*,container=None,holder=None,batch=None,create=False):
            rows=self.k.inventory(unit,container=container,holder=holder,time=c.time)
            if batch is not None:
                rows=tuple(row for row in rows if row.batch in ('',str(batch)))
            if len(rows)==1:return rows[0].identity
            if rows:return None
            if create and container:
                return self.k.new_inventory(unit,container,holder=holder or '',time=c.time,
                    batch=str(batch or ''),confidence=c.confidence,
                    evidence=unique((*c.proof,*contextual)))
            return None
        def balance(subject):
            rows=self.k.quantity(subject,unit,unit=unit,time=c.time)
            return known_stock(rows,subject) if rows else None
        def source_ledger(*,container=None,holder=None):
            rows=self.k.inventory(unit,container=container,holder=holder,time=c.time)
            viable=[]
            for row in rows:
                stock=balance(row.identity)
                if stock and stock.value>=amount:viable.append((row,stock))
            exact=[row for row,stock in viable if stock.value==amount]
            if len(exact)==1:return exact[0].identity
            if len(viable)==1:return viable[0][0].identity
            return None
        _owner_event,_owner_role=(c.uid,c.quantities[0][0]) if c.quantities else ('','')
        def change(subject,n,mode,domain=(),role='actor'):
            if not subject:return
            if len(domain)>1:
                self.k.add_quantity_alternatives(domain,unit,n,unit=unit,
                    operation=mode,choice=f'{c.uid}:{role}',time=c.time,
                    confidence=c.confidence,evidence=unique((*c.proof,*contextual)),
                    event=_owner_event,role=_owner_role)
                return
            old=self.k.quantity(subject,unit,unit=unit,time=c.time)
            if mode!='set' and not known_stock(old,subject):
                acquisition=bool(self.language is not None and
                                  self.language.lexicon.word(c.op).has('acquire','receive'))
                if mode=='add' and not old and acquisition:
                    # Acquiring into a ledger with no measured basis yet
                    # (``bought six fish``): materialize the acquired
                    # amount as the opening fluent with an uncertain
                    # basis (exact=False, spread=amount) instead of a
                    # delta no quantity query can ever read.  The
                    # acquisition class is a learned lexicon tag.  Transfer
                    # credits stay delta-only (open recipients must not
                    # gain a fluent they were never witnessed to hold).
                    self.k.add_quantity(subject,unit,n,unit=unit,operation='set',
                        time=c.time,exact=False,uncertainty=n,confidence=c.confidence,
                        evidence=unique((*c.proof,*contextual)),
                        event=_owner_event,role=_owner_role)
                    return
                self.k.add_quantity_delta(subject,unit,n,unit=unit,operation=mode,
                    time=c.time,confidence=c.confidence,
                    evidence=unique((*c.proof,*contextual)),
                    event=_owner_event,role=_owner_role)
                return
            if mode=='remove' and old[0][0].value<n:
                self.blocked.append((c.uid,'negative inventory'))
                return
            prior=old[0][0].evidence if old and mode!='set' else ()
            self.k.add_quantity(subject,unit,n,unit=unit,operation=mode,time=c.time,evidence=unique((*c.proof,*prior,*contextual)),event=_owner_event,role=_owner_role)
        tags=self.language.tags(c.op) if self.language else set()
        if outgoing(tags,actor,item,to):
            origin=roles.get('origin')
            source=(source_ledger(container=origin) if origin else None)
            source=source or source_ledger(holder=actor) or actor
            available=(self.k.quantity(source,unit,unit=unit,time=c.time)
                       if len(actor_options)<=1 else ())
            stock=known_stock(available,source) if available else None
            if available and stock is None and available[0][0].value>=amount:
                # An uncertain opening fluent materialized from an
                # acquisition (``bought six fish``) has a witnessed
                # point value; debiting against it proceeds and the
                # result inherits its inexactness, instead of blocking
                # every composed inventory in the episode.
                stock=available[0][0]
            if available and (not stock or amount>stock.value):
                self.blocked.append((c.uid,'negative inventory' if stock else 'unresolved inventory'))
                return
            inventory=self.k.inventories.get(source)
            batch=(inventory.batch if inventory and inventory.batch else item or source)
            if inventory and stock and stock.value==amount and to:
                # Moving the whole live batch changes custody, not its
                # cardinality.  A partial transfer instead creates a second
                # ledger carrying the same batch lineage.
                self._write('custody',source,to,c)
            else:
                change(source,amount,'remove',() if source!=actor else actor_options,'actor')
                if to:
                    # A counted holding owned directly by a person remains a
                    # person-level quantity.  Only a transfer *from an
                    # inventory ledger* creates a descendant batch ledger;
                    # otherwise ``Ana gave Leo three pears`` would hide the
                    # addition behind an artificial pear-as-container node.
                    destination=(ledger(container=item or to,holder=to,
                                        batch=batch,create=True)
                                 if inventory else None)
                    change(destination or to,amount,'set' if destination else 'add',
                           () if destination else to_options,'to')
        elif self._has(c.op,'locate','move_item','acquire') and (to or roles.get('location')):
            container=to or roles.get('location')
            domain=to_options if to else options('location',container)
            source=source_ledger(holder=actor)
            inventory=self.k.inventories.get(source) if source else None
            batch=(inventory.batch if inventory and inventory.batch else item or '')
            destination=ledger(container=container,batch=batch)
            created=False
            if not destination:
                destination=ledger(container=container,holder=actor,batch=batch,create=True)
                created=bool(destination)
            if source and source!=destination:
                change(source,amount,'remove')
            # A first observed placement establishes a balance. Treating it
            # as a delta left a new inventory with no executable quantity.
            change(destination or container,amount,'set' if created else 'add',
                   () if destination else domain,
                   'to' if to else 'location')
        elif self._has(c.op,'loss','move_item','receive','take') and roles.get('origin'):
            origin=roles['origin'];source=ledger(container=origin) or origin
            change(source,amount,'remove',() if source!=origin else options('origin',origin),'origin')
        elif self._has(c.op,'tally'):
            self.k.accumulators.add(c.op)
            change(actor,amount,'add' if self.k.quantity(actor,unit,unit=unit,time=c.time) else 'set',
                   actor_options,'actor')
        elif (self._has(c.op,'own_state','own_verb','contain','cop')
              or self._has(c.op,'start')
              or (self._has(c.op,'own') and not self._has(c.op,'move_item'))):
            container=roles.get('location') if self._has(c.op,'own_state','contain','cop') else None
            # In ``the pail held twelve apples`` the grammatical subject is
            # itself the container.  Anchor the quantity to the same stable
            # inventory used later by remove/add events, rather than leaving
            # the opening balance on an unrelated actor ledger.
            if (container is None and self._has(c.op,'own_state','contain') and actor and
                    self.language and self.language.has(
                        key(self.display(actor)).split()[-1],'container')):
                container=actor
            subject=(ledger(container=container,holder=actor,create=True)
                     if container and container!=actor else
                     ledger(container=container,batch=item,create=True) if container else actor)
            change(subject or actor,amount,'set',() if subject and subject!=actor else actor_options,'actor')
        elif (self._has(c.op,'give','pass','loss','consume')
              or (self._has(c.op,'transfer')
                  and not self._has(c.op,'acquire','receive',
                                    'communication','attribution','speaker'))):
            source=ledger(holder=actor) or actor
            available=(self.k.quantity(source,unit,unit=unit,time=c.time)
                       if len(actor_options)<=1 else ())
            if available and available[0][0].value<amount:
                self.blocked.append((c.uid,'negative inventory'))
                return
            # An explicit transfer specifies its own amount and unit. The
            # sender's opening balance is only a consistency check. The debit
            # has its own prior, as does the credit. An implicit unit still
            # requires the disambiguating source captured above.
            change(source,amount,'remove',() if source!=actor else actor_options,'actor')
            if (self._has(c.op,'give','pass')
                    or (self._has(c.op,'transfer')
                        and not self._has(c.op,'acquire','receive',
                                          'communication','attribution'))):
                change(to,amount,'add',to_options,'to')
        elif self._has(c.op,'acquire','receive'):
            subject=ledger(holder=actor) or actor
            change(subject,amount,'add',() if subject!=actor else actor_options,'actor')
        elif roles.get('unit'):
            # A measured nominal outside every inventory category
            # (``a rope 5 meters long``, ``filaments about 5
            # nanometers across``): the amount is a witnessed
            # measure of the measured entity, grounded as its
            # opening fluent in the unit's dimension.
            if c.quantities:
                # Tuple-backed: the measured entity is the filler of
                # the owning quantity's role (no subject guess).
                _role=c.quantities[0][0];_measured=roles.get(_role)
            else:
                _measured=item or roles.get('possessor')
                _role='item' if item else 'possessor'
            if _measured:
                change(_measured,amount,'set',
                       options(_role,_measured),_role)
            if c.quantities:
                # Additional owned tuples beyond the primary were
                # dropped at write time (only quantities[0] drove
                # the fluent above).  Each writes its own 'set'
                # fluent on its owning role's filler, with the
                # tuple's unit surface (else that filler's surface)
                # singularized through lexicon data, as at top.
                for _arole,_aamount,_aunit in c.quantities[1:]:
                    _asubject=roles.get(_arole)
                    if not _asubject:continue
                    _ascale=(self.language.scalar(str(_aamount))
                             if self.language else None)
                    try:_an=float(_ascale) if _ascale is not None else float(_aamount)
                    except (TypeError,ValueError):continue
                    _aus=(_aunit or (self.display(_asubject)
                                     if _asubject else ''))
                    _adim=singular(key(_aus),_lex) if _aus else ''
                    if not _adim:continue
                    self.k.add_quantity(_asubject,_adim,_an,unit=_adim,
                        operation='set',time=c.time,confidence=c.confidence,
                        evidence=unique((*c.proof,*contextual)),
                        event=c.uid,role=_arole)
    @staticmethod
    def _key(c):
        return c.context,c.op,tuple((k,v) for k,v in c.roles if k not in ('cause','reason','manner','purpose'))
    def _execute(self):
        # Ownership-transferring verbs are exactly those the language
        # data declares in a converse's presentation roles (plus
        # loss-marked giving verbs); custody-only transfers declared
        # nowhere in the converses move custody without ownership.
        _from_verbs={v for _spec in (self.language.lexicon.data.get('converses',())
                                     if self.language else ())
                     for v in _spec.get('from',())}
        signs=defaultdict(set)
        for c in self.claims:
            if c.phase in ('actual','completed'):signs[self._key(c)].add(c.sign)
        self.disputes={k for k,v in signs.items() if len(v)>1}
        for position,c in enumerate(self.claims):
            self.k._clock=max(self.k.now,c.time)
            original=c
            allowed=True
            if c.sign>0 and not c.context and not c.interpretation:
                if c.op in self.guarded:
                    c,allowed=semantics.validate_transition(self,c)
                    if not allowed and c.uid in getattr(self,'participant_domains',{}):
                        self.unsettled.add(c.uid)
                if allowed:c,allowed=constraints.role_evidence(self,c)
                if c!=original:constraints.replace_claims(self,{c.uid:c})
            roles=dict(c.roles)
            _transitions_before=len(self.transitions)
            actor,item,to=(roles.get(s) for s in ('actor','item','to'))
            loc=roles.get('location')
            op=c.op
            tag=self._relation(op,c.context)
            mode=E.OBSERVED if c.origin=='perception' else E.REPORTED
            if c.phase=='intended':
                mode=E.COUNTERFACTUAL if c.uid in self.frame_parents else E.PREDICTED
            elif c.tense=='future':mode=E.PREDICTED
            elif c.phase in ('hypothetical','attempted'):mode=E.COUNTERFACTUAL
            if c.uid in self.unsettled:mode=E.UNRESOLVED
            self.k.add_event(tag,roles,identity=c.uid,time=c.time,phase=c.phase,epistemic=mode,
                             evidence=c.proof,confidence=c.confidence,
                             interpretation=c.interpretation or None,
                             missing_roles=c.missing_roles,tense=c.tense,aspect=c.aspect,
                             polarity=-1 if c.phase=='prevented' else c.sign,execute=allowed,
                             parent=self.frame_parents.get(c.uid),
                             quantities=c.quantities,shades=c.shades,
                             attributes=c.attributes)
            if c.uid in self.alignments:
                from .reconstruction import record
                anchors,units,head=self.alignments[c.uid]
                report=record(self.k,c.uid,tag,-1 if c.phase=='prevented' else c.sign,
                              c.phase,roles,anchors,units)
                self.k.readings[c.uid]['head']=head
                if not report['complete']:self.blocked.append((c.uid,report['missing']))
            if not allowed:continue
            if self._key(c) not in self.disputes:semantics.effect(self,c,roles)
            episode=(self.language.scene.lex.data.get('semantic_compositions',{}).get(
                     'episode_model',{}) if self.language else {})
            affordance=episode.get('affordance_relation','')
            user_relation=episode.get('user_relation','')
            instrument=roles.get('instrument')
            if affordance and c.sign>0 and item:
                meaning=self._entity(c.op+' '+str(self.display(item)),'affordance',[])
                if instrument:
                    self._write(affordance,instrument,meaning,c,single=False)
                    if user_relation:self._write(user_relation,instrument,actor,c,single=False)
                elif c.phase in ('attempted','intended'):
                    self._write(affordance,actor,meaning,c,single=False)
            # A native state may be present, historical, projected, denied or
            # counterfactual.  Its modality belongs on the fluent; it must not
            # be discarded by the event actualization gate.
            if op=='state' and actor and roles.get('relation') and roles.get('value'):
                # Relation labels are native symbols, not entity phrases.
                # Preserve declaratively composed namespaces such as
                # ``compare:taller`` instead of tokenizing away the separator.
                relation=' '.join(str(self.display(roles['relation'])).casefold().split())
                policy=dict(c.relation_policy)
                if policy:
                    source=next((e.source for e in c.proof if e.channel=='semantic_rule'),
                                '@semantic-rule')
                    self.k.teach_relation(
                        relation,functional=bool(policy.get('functional',False)),
                        persistent=bool(policy.get('persistent',True)),
                        symmetric=bool(policy.get('symmetric',False)),
                        transitive=bool(policy.get('transitive',False)),source=source)
                self._write(relation,actor,roles['value'],c,
                            single=bool(policy.get('functional',True)))
                if relation=='kind' and c.sign>0:self.kind[actor].add(roles['value'])
                if loc:self._write('location',actor,loc,c)
                dependencies.consequences(self,c,roles)
                continue
            if c.phase not in ('actual','completed','result','ongoing','habitual'):continue
            if self._key(c) in self.disputes:
                self.blocked.append((c.uid,'disputed'))
                continue
            if not actor:continue
            # A possessive determiner inside a nominal (``his hammer``,
            # ``Nadia's grandmother``) is an explicit ownership claim
            # about that participant; project it as an owner fluent so
            # possessive questions can bind it.
            for _port,_bearer in roles.items():
                if _port.endswith('/owner') and _bearer:
                    _base=_port[:-6]
                    if roles.get(_base):
                        self._write('owner',roles[_base],_bearer,c)
            dependencies.consequences(self,c,roles)
            if (c.phase=='result' and self.language and
                    self.language.has(c.op,'attribute','color')):
                # A secondary predicate is the terminal condition of its
                # bearer.  Its event node remains available for causal
                # inversion; this fluent makes the consequence executable.
                self._write('condition',actor,self._entity(c.op,'condition',[]),c)
            # Project a nested landmark as a qualified edge of its immediate
            # bearer. Outer adjuncts are not transitive properties of the actor.
            port='location'
            while (c.sign>0 and roles.get(port)
                   and port+'/landmark' in roles and port+'/relation' in roles):
                self._write('location',roles[port],roles[port+'/landmark'],c,
                            qualifier=roles[port+'/relation'])
                port+='/landmark'
            if 'amount' in roles:
                self._inventory(c,actor,item,to,roles)
                if self._has(op,'give','transfer') and to and item and c.sign>0:
                    self._write('recipient',item,to,c,single=False)
            if c.shades:
                # Tuple-backed: the bearer is the owning role's filler.
                for _index,(_role,_shade) in enumerate(c.shades):
                    _bearer=roles.get(_role)
                    if not _bearer or c.sign<=0:continue
                    _value=(roles.get('shade')
                            if _index==0 and roles.get('shade') else
                            self._entity(_shade,'shade',list(c.proof)))
                    self._write('color',_bearer,_value,c)
            elif roles.get('shade') and item and c.sign>0:
                bearer=(roles.get('shade_target') or
                        (actor if self._has(op,'naming') else item))
                self._write('color',bearer,roles['shade'],c)
            if c.attributes:
                _seen=set()
                for _role,_attribute in c.attributes:
                    _bearer=roles.get(_role)
                    if not _bearer or c.sign<=0:continue
                    _value=(roles.get(_role+'_attribute')
                            if _role not in _seen and roles.get(_role+'_attribute') else
                            self._entity(_attribute,_role+'_attribute',list(c.proof)))
                    _seen.add(_role)
                    self._write('attribute',_bearer,_value,c,single=False)
            else:
                for port in ('actor','item','location','to'):
                    descriptor=roles.get(port+'_attribute')
                    bearer=roles.get(port)
                    if descriptor and bearer and c.sign>0:
                        self._write('attribute',bearer,descriptor,c,single=False)
            if (self._has(op,'owner')
                    and not self._has(op,'own_state','own') and to):
                self._write('owner',actor,to,c)
            if (self._has(op,'contain')
                    and not self._has(op,'own_state','own') and item):
                self._write('location',item,actor,c)
            if self._has(op,'own_state','own') and item and actor:
                # A physical object holding something can be a container.
                # Do not infer containment from an untyped person's custody.
                from .reference import person_form
                label=str(self.display(actor))
                links=[link for link in self.claims if actor==dict(link.roles).get('item') and
                       self._has(link.op,'locate','move_item') and link.sign>0 and
                       not link.context and link.phase=='actual']
                _ahead=label.casefold().split()[-1:] if label.split() else []
                _container_actor=bool(_ahead and self.language
                                      and 'container' in
                                      self.language.lexicon.classes(_ahead[0]))
                if _container_actor or (links and not self._proper_surface(label) and not person_form(label,self.language)):
                    self._write('location',item,actor,c,links[0].proof if links else ())
            if self._has(op,'perceive') and loc and item:self._write('location',item,loc,c)
            if self._has(op,'own_state','take','receive','acquire') and item and 'amount' not in roles:
                if self._has(op,'own_state','receive','acquire'):
                    self._write('owner',item,actor,c)
                self._write('custody',item,actor,c)
            if self._has(op,'give','pass','transfer') and item and to and c.sign>0 and 'amount' not in roles:
                old=self.state('owner',item,c.time,c.context)
                guard=self.state('available',item,c.time,c.context)
                _unavail=(set(self.language.lexicon.data.get('unavailable_values',()))
                          if self.language else set())
                if guard and (len(guard)>1 or key(self.display(guard[0].value)) in _unavail):
                    self.blocked.append((c.uid,'unavailable'))
                    continue
                deps=tuple(e for row in guard for e in row.evidence)
                _owner_transfer=(op in _from_verbs
                                 or (self._has(op,'give') and self._has(op,'loss')))
                if _owner_transfer and old and (len(old)!=1 or old[0].value!=actor):
                    self.blocked.append((c.uid,'owner conflict'))
                    continue
                self._write('custody',item,to,c,deps)
                if (_owner_transfer
                        and old and old[0].value==actor):
                    self._write('owner',item,to,c,(*old[0].evidence,*deps))
                    self._write('prior_owner',item,actor,c,(*old[0].evidence,*deps))
                self._write('recipient',item,to,c,single=False)
                # Custody of a container entails custody of its stable
                # inventories without changing their identity or amount.
                for inventory in self.k.inventories.values():
                    if inventory.episode==self.k.episode and inventory.container==item:
                        self._write('custody',inventory.identity,to,c,deps)
            if (self._has(op,'motion','travel','move_item','locate') and
                    not self._has(op,'give','pass','transfer') and (to or loc)):
                # Self-propelled travel (a ``travel`` form that is not a
                # locate-the-patient form) moves its actor; caused
                # movement moves the patient.
                target=(actor if self._has(op,'travel') and not self._has(op,'locate')
                        else item if item else actor)
                self._write('location',target,to or loc,c)
                if roles.get('origin'):self._write('origin',target,roles['origin'],c)
            if (op!='state' and self._has(op,'stable','cop','locate') and loc and
                    not self._has(op,'move_item')):
                self._write('location',actor,loc,c)
            if (loc and roles.get('relation') and c.sign>0
                    and not self._has(op,'motion','travel','move_item','locate','stable','cop','perceive','attitude','belief','report')):
                # An explicitly qualified adjunct (``the ditch beside
                # the road``, ``the cat crouched beside the fence``)
                # locates its bearer — the patient when the clause has
                # one, otherwise the actor — whichever verb carries it.
                # Attitude matrices are excluded: their location role
                # is complement content, not adjunct.
                self._write('location',item or actor,loc,c)
            if (self._has(op,'naming') and item and not (
                self._has(op,'communication') and self.language and
                self.language.has(key(self.display(item)),'person'))):
                self._write('name',actor,item,c)
                # A name is another address for its bearer, not a second
                # person/object connected by an ordinary property edge.
                label=self.display(item); address=key(label)
                # A scoped, denied or merely possible identity cannot
                # overwrite the global address of an existing referent.
                if (address and c.sign>0 and not c.context and not c.interpretation
                        and c.phase in ('actual','completed','result') and c.tense!='future'):
                    self.names[address]=[actor]
                    self.k.alias(actor,label,evidence=c.proof)
            if self._has(op,'condition_change') and item:
                self._write('condition',item,self._entity(op,'condition',[]),c)
            for (rel,s,v),src in self.knowledge.effects.get(op,()):
                if s in roles and v in roles and c.sign>0:
                    self._write(rel,roles[s],roles[v],c,(Evidence(src,'lesson'),))
            projections=(self.language.schema_projections(op,roles)
                         if self.language and c.sign>0 else ())
            for projection in projections:
                self.k.execute_projection(projection,evidence=c.proof,time=c.time,
                                          derived_from=c.uid)
            # A projected consequence and the acquired operator schema are
            # two views of the same evidence.  Projection may already have
            # written the instance states, but it must not suppress the
            # operator-level meaning used by generic inverse questions such
            # as ``what happens when someone Xs ...``.  Previously the
            # ``not projections`` gate made learned semantics executable in
            # stories yet invisible on the question side.
            learned=self.language.effects(op) if self.language else ()
            if learned and c.sign>0:
                patterns,confidence,sources=learned
                if confidence>=.66:
                    evidence=tuple(Evidence(src,'induced_effect',confidence) for src in sources)
                    if not projections:
                        for rel,s,v in patterns:
                            if s in roles and v in roles:
                                denied=rel.startswith('not:')
                                self._write(rel[4:] if denied else rel,roles[s],roles[v],
                                            replace(c,sign=-1) if denied else c,evidence)
                    episode=self.language.scene.lex.data.get('semantic_compositions',{}).get(
                        'episode_model',{})
                    transfer={('owner','item','to'),('not:owner','item','actor')}
                    if transfer<=set(map(tuple,patterns)):
                        relation=episode.get('operator_meaning_relation','')
                        description=episode.get('transfer_effect_description','')
                        if relation and description:
                            operator=self._entity(op,'operator',[])
                            meaning=self._entity(description,'description',[])
                            self._write(relation,operator,meaning,c,evidence,single=False)
            if (len(self.transitions)==_transitions_before
                    and c.sign>0 and not c.context
                    and c.phase in ('actual','completed','result')
                    and self.language is not None
                    and not self._has(op,'communication','attitude','belief',
                                      'report','say','perceive')):
                # An operation that wrote no consequences through
                # any dispatch branch realizes the generic shapes
                # its roles already declare (custody transfer,
                # location) so later independent episodes can align
                # it with known operations from shared effects.
                # Scoped/communication operations never write here:
                # their content is not a world consequence.
                if item and to:
                    self._write('custody',item,to,c)
                elif (item or actor) and loc:
                    self._write('location',item or actor,loc,c)
                elif item and actor and self._has(op,'own','possession',
                                                  'locate','own_state','take',
                                                  'receive','acquire'):
                    self._write('custody',item,actor,c)
            for obj in (actor,item,loc,to):
                if obj and c.sign>0 and not c.context:
                    phrase=key(self.display(obj)).split()
                    if len(phrase)>1 and self.language and self.language.has(phrase[0],'color'):
                        self._write('color',obj,self._entity(phrase[0],'color',[]),c)

    def _explicit_causes(self):
        """Compile learned causal clause links after all events exist.

        The form inventory supplies the cue; the mechanism only preserves
        clause order.  Keeping this at the situation boundary also joins
        clauses that the incremental reader correctly separated, instead of
        requiring both events to survive inside one shallow parse row.
        """
        if not self.language:return
        existing={(row.cause,row.effect) for row in self.k.causes.values()}
        for record in self.records:
            if record.kind!='text':continue
            words=tuple(w for chunk in self.language.lexicon.chunks(
                        record.data['text']) for w in chunk if not w.has('quote'))
            markers=[i for i,w in enumerate(words) if w.has('is_reason','is_consequence')]
            if len(markers)!=1:continue
            marker=markers[0]
            from .meaning import links
            rows=[c for c in self.claims if c.uid.split('.')[0]==record.key and c.op!='state']
            fronted=not any(not w.has('drop','skip','clause_link') for w in words[:marker])
            boundary=next((i for i,w in enumerate(words) if w.has('comma')),None) if fronted else marker
            if boundary is None:continue
            ops={c.op for c in rows}
            def heads(tokens):
                return [self._lemma(w.form) for w in tokens if self._lemma(w.form) in ops
                        and (w.known or w.inflected or self._lemma(w.form)!=w.form)]
            sides=heads(words[:boundary]),heads(words[boundary+1:])
            linked=tuple(links(rows,marker,
                               fronted or words[marker].has('is_consequence'),sides))
            weights={(cause.uid,effect.uid):max(
                1e-9,min(cause.confidence,effect.confidence))
                for cause,effect in linked}
            totals=defaultdict(float);counts=defaultdict(int)
            for cause,effect in linked:
                totals[effect.uid]+=weights[cause.uid,effect.uid]
                counts[effect.uid]+=1
            for cause,effect in linked:
                if self._key(cause) in self.disputes or self._key(effect) in self.disputes:continue
                if not any(w.has('quote','neg','negative') for w in words):
                    group=(words[marker+1:boundary] if fronted else
                           words[boundary+1:] if words[marker].has('is_reason') else
                           words[:boundary])
                    if len(group)>=3 and (len(dict(cause.roles))>2 or len(heads(group))>1):
                        phrase=semantics.source_clause(record.data['text'],group)
                        if phrase:self.cause_text[cause.uid]=phrase
                pair=('frame:'+cause.uid,'frame:'+effect.uid)
                if pair not in existing:
                    confidence=weights[cause.uid,effect.uid]
                    # Rival reconstructions of one explicit causal clause are
                    # a conditional distribution over its subordinate frame.
                    # Normalize within the shared effect; an incomplete
                    # matrix-only parse must not drain probability mass from
                    # the alternatives that actually instantiate the clause.
                    if counts[effect.uid]>1 and totals[effect.uid]>0:
                        confidence/=totals[effect.uid]
                    self.k.add_cause(*pair,kind='result',
                        confidence=confidence,
                        evidence=unique((*cause.proof,*effect.proof)))
                    existing.add(pair)

    def _relational_causes(self):
        """Abduce a local cause only when the world graph makes it executable.

        A temporal connective by itself is correlation, never causation.  A
        causal candidate is admitted here only when four independently
        reconstructed constraints meet: a witnessed temporal clause boundary,
        a directional motion consequence, an immediately prior participant-
        landmark event, and the corresponding live functional fluent.  Thus
        ``when the bell rang, Ana ate`` remains merely temporal, while a
        support that changes as its occupant moves away can explain that move.
        Competing qualifying causes retain normalized probability mass.
        """
        if not self.language:return
        existing={(row.cause,row.effect) for row in self.k.causes.values()}
        for record in self.records:
            if record.kind!='text' or record.key in self.conditionals:continue
            words=tuple(w for chunk in self.language.lexicon.chunks(
                        record.data['text']) for w in chunk if not w.has('quote'))
            boundary=next((i for i,w in enumerate(words) if w.has('comma')),None)
            if boundary is None:continue
            # This pass handles a non-causal temporal/context boundary.  An
            # explicit reason/result cue is compiled by _explicit_causes.
            marker=next((w for w in words[:boundary]
                         if w.has('context_link','clause_link') and not w.role()
                         and not w.has('is_reason','is_consequence')),None)
            if marker is None:continue
            local=[c for c in self.claims
                   if c.uid.partition('.')[0]==record.key and c.op!='state'
                   and c.sign>0 and not c.context and
                   c.phase in ('actual','completed','result')]
            if len(local)<2:continue
            operators={c.op for c in local}
            def heads(tokens_):
                return tuple(dict.fromkeys(self._lemma(w.form) for w in tokens_
                    if self._lemma(w.form) in operators and not
                    w.has('aux','cop','modal')))
            left,right=heads(words[:boundary]),heads(words[boundary+1:])
            causes=[c for c in local if c.op in left]
            effects=[c for c in local if c.op in right]
            if not causes or not effects:continue
            proposals={}
            for effect in effects:
                effect_roles=dict(effect.roles)
                mover=effect_roles.get('actor')
                particle=effect_roles.get('particle')
                if (not mover or not particle or not
                        self.language.has(self.display(particle),
                                          'direction','verb_particle')):
                    continue
                for cause in causes:
                    cause_roles=dict(cause.roles)
                    landmarks=unique(value for role,value in cause.roles
                                     if role in ('actor','item','location','to'))
                    if not landmarks:continue
                    # The participant-landmark relation must have been
                    # asserted in the immediately preceding situation, not
                    # manufactured from the current question or adjacency.
                    bridges=[]
                    for prior in self.claims:
                        ports=dict(prior.roles)
                        endpoint=next((ports.get(role) for role in
                                       ('location','to','origin')
                                       if ports.get(role) in landmarks),None)
                        if (prior.time==effect.time-1 and prior.sign>0 and
                                not prior.context and ports.get('actor')==mover and
                                endpoint and self._has(prior.op,'remain','stable',
                                                       'motion','travel','locate')):
                            bridges.append((prior,endpoint))
                    for bridge,landmark in bridges:
                        previous=effect.time-1
                        states=[state for state in self.k.states
                                if state.subject==mover and state.value==landmark and
                                state.polarity>0 and state.start<=previous and
                                (state.end is None or state.end>=previous)]
                        states=[state for state in states if
                                (lambda schema:schema.functional and
                                 schema.persistent)(
                                    self.k.relation_schema(state.relation))]
                        for state in states:
                            pair=('frame:'+cause.uid,'frame:'+effect.uid)
                            confidence=min(cause.confidence,effect.confidence,
                                           bridge.confidence,state.confidence)
                            proof=unique((*cause.proof,*effect.proof,*bridge.proof,
                                *state.evidence,Evidence(record.source,
                                'relational_abduction',confidence,
                                (bridge.uid,state.relation,self.display(particle)))))
                            old=proposals.get(pair)
                            if old is None or confidence>old[0]:
                                proposals[pair]=(confidence,proof,cause,effect)
            totals=defaultdict(float);counts=defaultdict(int)
            for (cause_id,effect_id),(mass,_,_,_) in proposals.items():
                totals[effect_id]+=mass;counts[effect_id]+=1
            for pair,(mass,proof,cause,effect) in proposals.items():
                if pair in existing:continue
                confidence=(mass/totals[pair[1]] if counts[pair[1]]>1 else mass)
                self.k.add_cause(*pair,kind='physical',confidence=confidence,
                                 evidence=proof)
                existing.add(pair)
                temporal=(pair[0],'overlaps',pair[1])
                if not any((row.left,row.relation,row.right)==temporal
                           for row in self.k.temporal):
                    self.k.add_temporal(*temporal,confidence=confidence,
                                        evidence=proof)
