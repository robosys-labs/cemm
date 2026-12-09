"""Source-relative situated meanings. All effects are model updates, never tool actions.
Uses v1's immutable terms, scopes, signed proof engine and exact numbers.
This experimental projection is rebuilt from its source, not an alternative truth oracle.
"""
from copy import deepcopy
from dataclasses import dataclass, field, fields
from pathlib import Path
import json
from .seed import load_seed
from .model import Ref, Var, Atom, Form, Number, Root, atom, encode
from .reasoning import Reasoner, semantic_key, negate, SOURCE_REASONING_WORK, SOURCE_REASONING_FACTS
from .decoding_trace import traced

class Gap(ValueError):
    def __init__(self, reason, detail=None):
        super().__init__(reason)
        self.detail = detail or {}

def _frozen_deepcopy(self, memo, exact):
    """Share one exact frozen record; rebuild a subclass that may add state."""
    if type(self) is not exact:
        result = object.__new__(type(self))
        memo[id(self)] = result
        for name, value in getattr(self, '__dict__', {}).items():
            object.__setattr__(result, name, deepcopy(value, memo))
        for spec in fields(type(self)):
            object.__setattr__(result, spec.name, deepcopy(getattr(self, spec.name), memo))
        return result
    memo[id(self)] = self
    return self


@dataclass(frozen=True)
class Trace:
    source: str
    text: str
    step: int
    rule: str
    dependencies: tuple[str, ...] = ()
    input_id: str = 'seed'
    interpretation: tuple[str, ...] = ()
    phase: int = 0

    def __deepcopy__(self, memo):
        # A trace is a frozen receipt; branches share it rather than rebuilding it.
        return _frozen_deepcopy(self, memo, Trace)


@dataclass(frozen=True)
class Occurrence:
    id: Ref
    meaning: Atom
    step: int
    elapsed_seconds: int | None
    trace: str
    delay_seconds: int | None = None

    def __deepcopy__(self, memo):
        # Participants inside an occurrence are immutable native terms.
        return _frozen_deepcopy(self, memo, Occurrence)

@dataclass
class Entity:
    ref: Ref
    kind: str
    label: str
    last: int
    introduction: str
    provisional: bool = False
    display: str | None = None
    role_types: dict = field(default_factory=dict)
    # The noun explicitly used to introduce this participant is independent
    # of its grounded runtime type and of a frame's expected argument type.
    declared_kind: str | None = None

@dataclass
class World:
    seed: dict = field(default_factory=lambda: load_seed())
    source: str = 'scene'
    chronological: bool = False
    step: int = 0
    phase: int = 0
    phase_step: int = -1
    elapsed_seconds: int | None = None
    delay_seconds: int | None = None
    entities: dict = field(default_factory=dict)
    traces: dict = field(default_factory=dict)
    assertions: list = field(default_factory=list)
    history: dict = field(default_factory=dict)
    invalidations: dict = field(default_factory=dict)
    events: list = field(default_factory=list)
    gaps: list = field(default_factory=list)
    focus: Ref | None = None
    discourse_participants: tuple = ()
    discourse_focus: Ref | None = None
    discourse_input: str = ''
    discourse_step: int = -1
    speaker: Ref | None = None
    addressee: Ref | None = None
    self_ref: Ref = field(default_factory=lambda: Ref('cemm:self','agent'))
    chat_participants: dict = field(default_factory=dict)
    chat_scope: str | None = None
    input_id: str = 'native'
    holes: dict = field(default_factory=dict)
    bound_refs: dict = field(default_factory=dict)
    confirmations: dict = field(default_factory=dict)
    modal_senses: dict = field(default_factory=dict)
    learned_forms: dict = field(default_factory=dict)
    learned_frames: dict = field(default_factory=dict)
    learned_kinds: dict = field(default_factory=dict)
    learned_modifiers: dict = field(default_factory=dict)
    interpretation_refs: list = field(default_factory=list)
    claims: dict = field(default_factory=dict)
    compositions: dict = field(default_factory=dict)
    max_entities: int = 256
    max_steps: int = 256

    def __post_init__(self):
        self.forms = {surface: name for name, spec in self.seed['frames'].items() for surface in spec['forms']}
        for kind, parents in self.seed['kinds'].items():
            for parent in parents:
                self.traces[f'seed:isa:{kind}:{parent}']=Trace('core_seed',f'{kind} is a {parent}',0,'seed_taxonomy',interpretation=(self.learned_kinds[kind],) if kind in self.learned_kinds else ())

    def fork(self):
        """Isolated speculative state; share the read-only episode seed.

        Reviewed lessons rebuild the seed outside the world. A temporary
        source assumption must detach its seed before changing lexical tables.
        Frozen native terms, traces and occurrences share themselves through
        their exact-type ``__deepcopy__``; every mutable list, map, entity
        record and record subclass is copied independently for the branch.
        """
        memo={id(self.seed):self.seed}
        observer=getattr(self,'decoding_observer',None)
        if observer is not None:memo[id(observer)]=observer
        # Completed diagnostic snapshots are replaced, never mutated. Branches
        # share the complete map; public deepcopy still produces its own copy.
        records=getattr(self,'decoding_records',None)
        if records is not None:memo[id(records)]=records
        for field in ('_derived_binding_cache','_derived_binding_types','_derived_frontier_index'):
            cache=getattr(self,field,None)
            if cache is not None:memo[id(cache)]=cache
        # Native terms, traces and occurrences share themselves through their
        # frozen dataclass __deepcopy__; every mutable list, map and entity
        # record is still copied independently for the speculative branch.
        return deepcopy(self,memo)

    def kind_edges(self, at=None):
        at=self.step if at is None else at
        graph={}
        for kind,parents in self.seed['kinds'].items():
            for parent in parents:
                graph.setdefault(Ref(kind,'kind'),[]).append((Ref(parent,'kind'),f'seed:isa:{kind}:{parent}'))
        for t,n,tr in self.assertions:
            if t>at or not isinstance(n,Atom):continue
            from .relational import contract
            spec=contract(self,n) or {}
            pair=('subject','kind') if n.predicate=='isa' else spec.get('classification')
            if not pair:continue
            r=dict(n.roles);sub=r.get(pair[0]);parent=r.get(pair[1])
            if isinstance(sub,Ref) and isinstance(parent,Ref) and parent.sort=='kind':
                graph.setdefault(sub,[]).append((parent,tr))
        from .nominals import head_edges
        head_edges(self,at,graph)
        from .concepts import classification_closure
        classification_closure(self,at,graph)
        return graph

    def type_paths(self, subject, at=None, graph=None):
        graph=self.kind_edges(at) if graph is None else graph
        paths={}; seen={subject}; queue=[(subject,())]
        for node,chain in queue:
            for parent,tr in graph.get(node,[]):
                if parent not in seen:
                    seen.add(parent);paths[parent]=tuple(dict.fromkeys(chain+(tr if isinstance(tr,tuple) else (tr,))));queue.append((parent,paths[parent]))
                    if len(seen)>512:raise Gap('taxonomy_budget')
        return paths

    def ancestors(self, kind):
        from .nominals import shape
        spec=shape(self.seed,kind)
        inherited=self.ancestors(spec['head']) if spec and spec['licensed'] else set()
        return {kind}|inherited|{r.name for r in self.type_paths(Ref(kind,'kind'))}

    def compatibility(self, ref, expected):
        """True = known compatible, False = known disjoint, None = incomplete knowledge."""
        from .nominals import pending_compatibility
        pending=pending_compatibility(ref,expected)
        if pending is not NotImplemented:return pending
        if isinstance(ref, Var): return None
        if expected=='meaning':return isinstance(ref,(Atom,Form))
        if expected.startswith('sort:'):return isinstance(ref,Ref) and ref.sort==expected[5:]
        if expected.startswith('quantity:'):
            from .quantities import canonical
            return isinstance(ref,Number) and canonical(ref).unit==expected.split(':',1)[1] and canonical(ref).value>=0
        if isinstance(ref,Atom):
            roles=dict(ref.roles)
            from .relational import compatibility
            result=compatibility(self,ref,expected)
            if result is not NotImplemented:return result
        if not isinstance(ref, Ref): return False
        if expected == 'entity': return True
        if ref.sort == 'kind':
            kinds = self.ancestors(ref.name);contextual=set()
            if ref.name not in self.seed['kinds'] and expected not in kinds:
                from .concepts import role_requirements
                contextual={k for requirement in role_requirements(self,ref) for k in self.ancestors(requirement)}
        else:
            ent = self.entities.get(ref)
            kinds = (self.ancestors(ent.kind) if ent and not ent.provisional else set()) | {r.name for r in self.type_paths(ref)}
            contextual={k for kind in (ent.role_types if ent else {}) for k in self.ancestors(kind)}
            if ent and ent.provisional:contextual.update(self.ancestors(ent.kind))
        target=self.ancestors(expected)
        def incompatible(known):
            return any((a in known and b in target) or (b in known and a in target) for a,b in self.seed['disjoint'])
        # Explicit knowledge outranks local role expectations. Neither contextual
        # constraints nor provisional noun categories enter the proof taxonomy.
        if expected in kinds:return None if incompatible(kinds) else True
        if incompatible(kinds):return False
        if expected in contextual:return None if incompatible(contextual) else True
        if incompatible(contextual):return False
        return None

    def note_roles(self, node, trace):
        spec=self.seed['frames'].get(node.predicate)
        roles=dict(node.roles)
        from .transitions import role_types
        expected=role_types(spec) if spec else {'object':'place'} if node.predicate=='in' else {}
        for role,kind in expected.items():
            ref=roles.get(role)
            if ref in self.entities and kind!='entity':
                self.entities[ref].role_types.setdefault(kind,[]).append(trace)

    def keep_fragment(self, node, text, prior_entities, grounded=(), *, occurrence=False):
        """Keep the discourse witnesses, never the hypothetical predicate/effects.
        A partial clause can anchor later reference but cannot certify an answer.
        """
        from .grounding import atoms, digest, result_candidates
        from .language import lexical_candidates
        for ref in self.entities.keys()-prior_entities-set(grounded):
            e=self.entities[ref];e.provisional=True
            self.assertions=[r for r in self.assertions if r[2]!=e.introduction]
            self.claims.pop(e.introduction,None)
        from .concepts import retainable
        retained_trace=None
        if not occurrence and self.step>0 and retainable(self,node):
            original=encode(node);marker='retained:'+digest(original)
            existing=next((g['detail'].get('retained_trace') for g in self.gaps if g['input']==self.input_id and g['detail'].get('meaning')==original and g['detail'].get('retained_trace')),None)
            if existing:retained_trace=existing
            else:
                self.interpretation_refs.append(marker)
                retained_trace=self.trace(text,'retained_meaning')
                self.interpretation_refs.remove(marker)
        for a in dict.fromkeys(atoms(node)):
            if retained_trace and a.predicate in {'participant_description','located'}:
                from .relational import description_report
                state,_,missing=description_report(self,a)
                if state is None and missing:
                    detail={'meaning':encode(a),'missing':missing,'target':digest([self.input_id,encode(a)]),'source_context':encode(node)}
                    if not any(g['detail'].get('target')==detail['target'] for g in self.gaps):
                        self.gaps.append({'step':self.step,'input':self.input_id,'text':text,'reason':'open_relational_grounding','detail':detail})
            if a.predicate=='unresolved_nominal':
                from .nominals import retain_pending
                retain_pending(self,node,a,text)
                if retained_trace:
                    for gap in self.gaps:
                        if gap['input']==self.input_id and gap['detail'].get('meaning')==encode(node) and gap['reason']=='unresolved_nominal_modifier':gap['detail']['retained_trace']=retained_trace
                continue
            if a.predicate=='unresolved_property':
                r=dict(a.roles);fragment={'meaning':encode(node),'surface':r['surface'],'subject':encode(r['subject']),'input':self.input_id}
                fragment['target']=digest(fragment)
                self.gaps.append({'step':self.step,'input':self.input_id,'text':text,'reason':'unknown_property:'+r['surface'],'detail':fragment});continue
            if a.predicate=='unresolved_fragment':
                r=dict(a.roles);fragment={'meaning':encode(node),'surface':r['surface'],'attachment':encode(a),'input':self.input_id}
                reason='unresolved_fragment:'+r['reason']
                # Preserve the native lexical learning contract for a hole
                # nested in a source-owned operator, rather than asking for
                # a whole-sentence rewrite. The root remains in the receipt.
                if r['reason']=='native_operand:native_unbound' and 'start' in r and 'end' in r:
                    from .native_pieces import scan
                    rows,unknowns=scan(self,text)
                    span=lambda row:int(r['start'].value)<=row['span'][0] and row['span'][1]<=int(r['end'].value)
                    fragment.update(anchors=[row for row in rows if span(row)],unknowns=[row for row in unknowns if span(row)])
                    reason='native_unbound'
                fragment['target']=digest(fragment)
                self.gaps.append({'step':self.step,'input':self.input_id,'text':text,'reason':reason,'detail':fragment});continue
            if a.predicate!='unresolved_action':continue
            roles=dict(a.roles); surface=roles.pop('surface')
            candidates=lexical_candidates(self,surface,roles)
            fragment={'meaning':encode(node),'surface':surface,'candidates':candidates,
                      'participants':{k:encode(v) for k,v in roles.items()},'result_interpretations':result_candidates(self,roles),'input':self.input_id}
            fragment['target']=digest(fragment)
            if retained_trace:fragment['retained_trace']=retained_trace
            self.gaps.append({'step':self.step,'input':self.input_id,'text':text,
                              'reason':'unknown_action:'+surface,'detail':fragment})

    def trace(self, text, rule, dependencies=()):
        if self.phase_step!=self.step:self.phase_step=self.step;self.phase=0
        key = f'{self.source}:{self.step}:{len(self.traces)+1}'
        self.traces[key] = Trace(self.source,text,self.step,rule,tuple(dependencies),self.input_id,tuple(dict.fromkeys(self.interpretation_refs)),self.phase)
        return key

    def reference_visible(self,ref):
        """Document decoding cannot silently identify another source's person.

        A collection query has no document restriction and can inspect all
        namespaced participants. Generic concepts remain shared evidence.
        """
        if ref in self.chat_participants.values():return True
        prefix=getattr(self,'reading_document_prefix',None)
        entity=self.entities.get(ref)
        if prefix is None or entity is None:return True
        introduction=self.traces.get(entity.introduction)
        return introduction is not None and introduction.input_id.startswith(prefix)

    def enroll_chat(self, participants, self_name, scope):
        """Bind a host-declared conversation envelope to native identities.

        Only explicit enrollment can designate the running system. Reading a
        name in source text never creates this association. Enrollment is
        reconstructed from the scope journal before its source documents.
        """
        from hashlib import sha256
        if (not isinstance(scope,str) or not scope or not isinstance(participants,dict)
                or not 1<=len(participants)<=32 or not isinstance(self_name,str)):
            raise Gap('invalid_chat_enrollment')
        normalized={}
        for name,kind in participants.items():
            if (not isinstance(name,str) or not name.strip() or name!=name.strip()
                    or len(name)>256 or any(ord(c)<32 or ord(c)==127 for c in name)
                    or not isinstance(kind,str) or kind not in self.seed['kinds']
                    or 'agent' not in self.ancestors(kind)):
                raise Gap('invalid_chat_enrollment')
            if name.casefold() in normalized:raise Gap('ambiguous_chat_enrollment')
            normalized[name.casefold()]=(name,kind)
        own=self_name.casefold()
        if own not in normalized:raise Gap('self_participant_not_enrolled')
        if self.chat_participants:
            expected={name:self.entities[ref].kind for name,ref in self.chat_participants.items()}
            if (self.chat_scope!=scope or expected!={name:kind for name,(_,kind) in normalized.items()}
                    or self.chat_participants.get(own)!=self.self_ref):
                raise Gap('conflicting_chat_enrollment')
            return dict(self.chat_participants)
        if self.entities:raise Gap('chat_enrollment_requires_empty_snapshot')
        key=sha256(scope.encode()).hexdigest()
        prior=(self.input_id,self.interpretation_refs)
        self.input_id='reading:chat:'+key+':envelope'
        self.interpretation_refs=['runtime_participant:'+key]
        try:
            for label,(name,kind) in sorted(normalized.items()):
                ref=(self.self_ref if label==own else
                     Ref('chat:'+key+':participant:'+sha256(label.encode()).hexdigest()[:24]))
                tr=self.trace('Enrolled conversation participant: '+name,'introduce_entity')
                self.entities[ref]=Entity(ref,kind,label,self.step,tr,display=name)
                node=atom('isa',subject=ref,kind=Ref(kind,'kind'))
                self.assertions.append((self.step,node,tr));self.claims[tr]=(node,False)
                self.chat_participants[label]=ref
            self.chat_scope=scope
        finally:
            self.input_id,self.interpretation_refs=prior
        return dict(self.chat_participants)

    def attribution_kind(self, label):
        """Explicit chat profile participant roles; ordinary transcripts keep the legacy default."""
        if getattr(self, 'conversational_reading', False) and label:
            kind = self.seed.get('chat_participant_kinds', {}).get(label.casefold(), 'person')
            if kind not in self.seed['kinds']:raise Gap('unknown_attribution_kind')
            return kind
        return 'person'

    def introduce(self, label, kind='entity', *, text='native introduction', named=False, attributed=False):
        display=label if named else None
        label = label.casefold()
        declared_kind=kind if not named and kind!='entity' else None
        open_kind=(getattr(self,'active_reading',False) and not attributed and kind!='entity'
                   and kind not in self.seed['kinds'] and Ref(kind,'kind') not in self.kind_edges())
        if open_kind:kind='entity'
        if named:
            known = [e.ref for e in self.entities.values() if e.label == label and self.reference_visible(e.ref) and
                     (not attributed or e.display is not None and not e.provisional)]
            if len(known) == 1:
                if attributed and self.compatibility(known[0],kind) is False:raise Gap('attribution_kind_mismatch:'+label)
                return known[0]
            if len(known) > 1: raise Gap('name_collision:'+label)
        count=(len(self.entities) if getattr(self,'reading_document_prefix',None) is None
               else sum(self.reference_visible(ref) for ref in self.entities))
        if count >= self.max_entities: raise Gap('entity_budget')
        # Stable across replay of unchanged inputs; revisions cannot alias old witnesses.
        ordinal = 1 + sum(self.traces[e.introduction].step == self.step for e in self.entities.values())
        ref = Ref(f'{self.source}:{self.input_id}:s{self.step}:e{ordinal}')
        from .nominals import lesson_refs
        self.interpretation_refs.extend(lesson_refs(self,atom('isa',subject=ref,kind=Ref(kind,'kind'))))
        tr = self.trace(text,'introduce_entity')
        self.entities[ref] = Entity(ref,kind,label,self.step,tr,provisional=open_kind,display=display,
                                    declared_kind=declared_kind)
        if kind != 'entity':
            n=atom('isa',subject=ref,kind=Ref(kind,'kind')); self.assertions.append((self.step,n,tr)); self.claims[tr]=(n,False)
            from .nominals import retain
            retain(self,n,text)
        return ref

    def designations(self,label):
        # Source-local, positive naming evidence only. No synonym substitution
        # under quotation, modality or negation and no global alias registry.
        return [(dict(n.roles)['subject'],tr) for _,n,tr in self.assertions
                if isinstance(n,Atom) and n.predicate=='designation'
                and dict(n.roles).get('label','').casefold()==label.casefold()
                and isinstance(dict(n.roles).get('subject'),Ref) and dict(n.roles)['subject'].sort in {'kind','entity'}
                and self.reference_visible(dict(n.roles)['subject'])]

    def candidates(self, label=None, expected='entity', *, nonperson=False):
        rows=[];labels={}
        for e in self.entities.values():
            if not self.reference_visible(e.ref):continue
            compatibility = self.compatibility(e.ref, expected)
            if compatibility is False or (nonperson and self.compatibility(e.ref,'person') is True): continue
            labels[e.ref]={e.label,e.kind}|{r.name for r in self.type_paths(e.ref)}
            # Uncalibrated retrieval weights, not factual probabilities.
            weight = (2 if compatibility is True else 1)/(1+max(0,self.step-e.last))
            rows.append((e.ref,weight,compatibility))
        if label is not None:
            from .lexical_reconciliation import rank_labels,MIN_MARGIN
            ranked=rank_labels(label,{name for names in labels.values() for name in names},
                               plurals=self.seed.get('plurals'))
            if not ranked:return []
            selected={row['target']:row['score'] for row in ranked
                      if ranked[0]['score']-row['score']<=MIN_MARGIN}
            rows=[(ref,weight*max(selected[name] for name in labels[ref] if name in selected),compatible)
                  for ref,weight,compatible in rows if labels[ref].intersection(selected)]
        total=sum(x[1] for x in rows)
        return sorted([(r,w/total,c) for r,w,c in rows],key=lambda x:(-x[1],x[0].name)) if total else []

    def defer(self, rows, label, expected):
        from .grounding import Domain
        if not rows: raise Gap('missing_reference:'+str(label), {'label': label, 'expected': expected, 'domain': []})
        from .lexical_reconciliation import reference_selections
        reference_selections(self,label,rows)
        if len(rows)==1: return rows[0][0]
        v=Var(f'@hole{len(self.holes)}','entity')
        live=set(self.holes)|set(getattr(self,'_decode_open_domains',{}))
        i=len(live)
        while v in live:
            v=Var(f'@hole{i}','entity');i+=1
        self.holes[v]=Domain(v,str(label),expected,tuple(rows))
        return v

    def resolve(self, label=None, expected='entity', *, nonperson=False, defer=False):
        rows=self.candidates(label,expected,nonperson=nonperson)
        if defer:return self.defer(rows,label or expected,expected)
        if len(rows)==1:
            from .lexical_reconciliation import reference_selections
            reference_selections(self,label,rows)
            return rows[0][0]
        raise Gap('ambiguous_reference' if rows else 'missing_reference', {'label':label or expected,'candidates':[encode(r) for r,_,_ in rows]})

    def mention(self, ref):
        if ref in self.entities: self.entities[ref].last=self.step
        return ref

    def remember_discourse(self, node, focus=None):
        """Retain the resolved clause's participants, not a global recency guess.

        Scoped meanings can mention existing entities without asserting their
        content. Bound witnesses and unfamiliar/provisional identities are not
        antecedents. The source-local record is rebuilt with the episode.
        """
        from .grounding import atoms
        terms=list(atoms(node))
        # Uncertainty about a predicate is not uncertainty about its already
        # bound participants. Opaque unresolved attachments are not antecedents.
        participants={value for a in terms for role,value in a.roles
                      if (not a.predicate.startswith('unresolved_') or
                          a.predicate in {'unresolved_action','unresolved_property'} and role in {'subject','object'})
                      and isinstance(value,Ref) and value in self.entities
                      and (not self.entities[value].provisional or getattr(self,'active_reading',False))}
        domains=getattr(self,'_decode_open_domains',{})
        for a in terms:
            if a.predicate.startswith('unresolved_'):continue
            for _,v in a.roles:
                if isinstance(v,Var) and v in domains:
                    participants.update(r for r,_,_ in domains[v].candidates
                                        if r in self.entities and (not self.entities[r].provisional or getattr(self,'active_reading',False)))
        def matrix(value):
            if isinstance(value,Atom):
                roles=dict(value.roles)
                return matrix(roles['content']) if value.predicate=='qualified' else roles.get('subject',roles.get('owner'))
            if isinstance(value,Form):
                if len(value.args)==1:return matrix(value.args[0])
                if value.op in {'because','after','before','while','contrast','purpose','until'}:return matrix(value.args[0])
                subjects={matrix(child) for child in value.args}
                return next(iter(subjects)) if len(subjects)==1 else None
            return None
        candidate=focus if isinstance(focus,Ref) else matrix(node)
        self.discourse_participants=tuple(sorted(participants,key=lambda r:(r.sort,r.name)))
        self.discourse_focus=candidate if candidate in participants else None
        self.discourse_input=self.input_id;self.discourse_step=self.step

    def discourse_reference(self, pronoun, expected='entity', *, nonperson=False):
        """Use a compatible matrix focus or the prior clause's unique operand.

        Competing same-kind or incompletely classified referents remain live
        alternatives. Recency cannot turn that ambiguity into a fact. Generic
        kind reference uses the separate surface-adapter focus path.
        """
        if self.discourse_step not in {self.step,self.step-1}:
            from .situations import source_only_steps
            if self.discourse_step<0 or not set(range(self.discourse_step+1,self.step))<=source_only_steps(self):return None
        def eligible(ref):
            return (ref in self.entities and self.reference_visible(ref)
                    and (not self.entities[ref].provisional or getattr(self,'active_reading',False))
                    and self.compatibility(ref,expected) is not False
                    and not (nonperson and self.compatibility(ref,'person') is True)
                    and (pronoun not in {'he','she','him','her'} or ref not in {self.speaker,self.addressee}))
        refs=[r for r in self.discourse_participants if eligible(r)]
        # A matrix topic ranks candidates; it does not eliminate another
        # compatible participant of the same clause. Let native binding keep
        # both meanings rather than admit an arbitrary observation.
        if len(refs)!=1:return None
        chosen=refs[0]
        others=[r for r in self.entities if r!=chosen and eligible(r)]
        # Personal pronouns supply no category distinction between two people.
        # A person's unknown gender is not inferred from their name or recency.
        if expected=='person' and any(self.compatibility(r,'person') is True for r in others):return None
        if others:
            graph=self.kind_edges()
            def categories(ref):
                kinds={r.name for r,_ in graph.get(ref,())}
                kinds.add(self.entities[ref].kind);kinds.discard('entity')
                # An ungrounded category label cannot eliminate an alternative.
                if not kinds or any(not self.ancestors(k).intersection(self.seed['kinds']) for k in kinds):return None
                return {k for k in kinds if not any(k!=other and k in self.ancestors(other) for other in kinds)}
            selected=categories(chosen)
            for other in others:
                competing=categories(other)
                if not selected or not competing:return None
                if any(a in self.ancestors(b) or b in self.ancestors(a) for a in selected for b in competing):return None
        rule='matrix_focus' if chosen==self.discourse_focus else 'unique_participant'
        self.interpretation_refs.append('discourse:'+pronoun+':'+rule+':'+self.discourse_input+':'+chosen.name)
        return chosen

    def set_slot(self, ref, slot, value, tr):
        self.set_slots([(ref,slot,value,tr)])

    def set_slots(self, writes):
        """Validate simultaneous writes before mutating any slot."""
        from .transitions import validated_writes
        normalized=validated_writes(self.seed,writes,self.entities.__contains__,
                                    lambda ref,slot:self.values(ref,slot,phase=self.phase))
        for ref,slot,value,tr in normalized:self.history.setdefault((ref,slot),[]).append((self.step,value,tr))

    def exclusions(self, ref, slot, at=None, *, phase=None, before=False):
        """Current explicit categorical exclusions, viewed from source history.

        A negative observation names no replacement value. Positive assignments
        and uncertain changes supersede older exclusions in ordered episodes.
        Nothing inside a modal, report or conditional enters this view.
        """
        from .transitions import state_exclusion
        if self.seed.get('dimensions',{}).get(slot,{}).get('type')!='enum':return []
        at=self.step if at is None else at
        def position(row):return row[0],self.traces[row[-1]].phase
        def visible(row):return row[0]<=at and (phase is None or (position(row)<(at,phase) if before else position(row)<=(at,phase)))
        rows=[(t,excluded[2],tr) for t,node,tr in self.assertions
              for excluded in [state_exclusion(self.seed,node)]
              if excluded is not None and excluded[:2]==(ref,slot) and visible((t,tr))]
        if self.chronological:
            assignments=[r for r in self.history.get((ref,slot),[]) if visible(r)]
            if assignments:
                latest=max(map(position,assignments));rows=[r for r in rows if position(r)>=latest]
            invalid=[r for address in ((ref,slot),(ref,'*')) for r in self.invalidations.get(address,[]) if visible(r)]
            if invalid:
                latest=max(map(position,invalid));rows=[r for r in rows if position(r)>latest]
        return [(v,tr) for _,v,tr in rows]

    def values(self, ref, slot, at=None, *, phase=None, before=False):
        at=self.step if at is None else at
        rows=[(t,v,tr) for t,v,tr in self.history.get((ref,slot),[]) if t<=at]
        def position(row):return row[0],self.traces[row[-1]].phase
        def in_scope(row):return position(row)<(at,phase) if before else position(row)<=(at,phase)
        if phase is not None:rows=[r for r in rows if in_scope(r)]
        if not rows: return []
        # Only declared chronological scenes license replacement with later state.
        if self.chronological:
            invalid=[r for address in ((ref,slot),(ref,'*')) for r in self.invalidations.get(address,[]) if r[0]<=at]
            if phase is not None:invalid=[r for r in invalid if in_scope(r)]
            if invalid:
                latest=max(map(position,invalid));causes={tr for t,tr in invalid if position((t,tr))==latest}
                rows=[r for r in rows if position(r)>latest or position(r)==latest and self.traces[r[-1]].rule.startswith('frame_effect:') and causes==set(self.traces[r[-1]].dependencies[:1])]
            if not rows:return []
            latest=max(map(position,rows));rows=[r for r in rows if position(r)==latest]
            excluded=self.exclusions(ref,slot,at,phase=phase,before=before)
            rows=[r for r in rows if not any(value==r[1] and
                  (self.traces[tr].step,self.traces[tr].phase)>position(r) for value,tr in excluded)]
        return [(v,tr) for _,v,tr in rows]

    @traced('native_contract', None)
    def check_frame(self, meaning):
        spec=self.seed['frames'].get(meaning.predicate)
        if not spec: return None
        if spec.get('derived_expression'):
            raise Gap('grounding_expression_requires_instantiation')
        roles=dict(meaning.roles)
        from .transitions import role_shape, role_types
        if not role_shape(spec,roles): raise Gap('unfilled_roles:'+meaning.predicate)
        for role,expected in role_types(spec).items():
            if role not in roles:continue
            if self.compatibility(roles[role],expected) is False:
                raise Gap('literal_kind_mismatch:'+meaning.predicate+':'+role+':'+expected,
                          {'meaning':encode(meaning),'frame':meaning.predicate,'role':role,'expected':expected,
                           'operand':encode(roles[role]),'entity':self.entities[roles[role]].label if roles[role] in self.entities else getattr(roles[role],'name',role)})
        return spec

    @staticmethod
    def normalize(node):
        """One canonical signed representation for binary state values."""
        if isinstance(node,Atom):
            roles={k:World.normalize(v) for k,v in node.roles}
            if node.predicate=='state' and roles.get('value') is False:
                roles['value']=True
                return negate(atom('state',**roles))
            return atom(node.predicate,**roles)
        if isinstance(node,Form):
            return Form(node.op,tuple(World.normalize(v) for v in node.args),node.var,World.normalize(node.domain))
        return node

    @traced('native_admission', 'text')
    def admit(self, node, text, *, occurrence=False):
        """Transactional native admission. Only positive ordered events have effects."""
        trial=self.fork()
        trial._admit(trial.normalize(node),text,occurrence=occurrence)
        from .nominals import retain
        retain(trial,node,text)
        trial.remember_discourse(node)
        self.__dict__.update(trial.__dict__)

    def _admit(self, node, text, *, occurrence=False):
        if self.phase_step!=self.step:self.phase_step=self.step;self.phase=0
        if not isinstance(node,(Atom,Form)): raise Gap('invalid_meaning')
        from .grounding import atoms
        from .nominals import lesson_refs
        self.interpretation_refs.extend(lesson_refs(self,node))
        if any(a.predicate in {'unresolved_action','unresolved_fragment','unresolved_property','unresolved_nominal'} for a in atoms(node)) and not (isinstance(node,Atom) and node.predicate=='definition' and not occurrence):raise Gap('unresolved_meaning_not_assertable')
        from .reasoning import free_vars
        from .grounding import constraints
        if free_vars(node) and not (isinstance(node,Atom) and node.predicate=='inquiry' and all(not v.name.startswith('@hole') for v in free_vars(node))): raise Gap('unbound_native_meaning')
        if not constraints(self,node): raise Gap('incompatible_roles')
        if isinstance(node,Form) and node.op=='not' and isinstance(node.args[0],Form) and node.args[0].op=='not':
            if occurrence:raise Gap('occurrence_requires_grounded_roles',{'expected':'positive ground instance event','actual':encode(node)})
            return self._admit(node.args[0].args[0],text,occurrence=False)
        from .situations import composite, plan
        if composite(node):
            leaves,_,_,_,_=plan(node,occurrence)
            root=self.trace(text,'source_meaning');self.claims[root]=(node,occurrence)
            self.assertions.append((self.step,node,root))
            children=[None]*len(leaves);base_phase=self.phase
            for index,(leaf,completed,phase) in sorted(enumerate(leaves),key=lambda row:row[1][2]):
                self.phase=base_phase+phase
                before=set(self.claims)
                self._admit(leaf,text,occurrence=completed)
                added=[k for k in self.claims if k not in before]
                if len(added)!=1:raise Gap('situation_leaf_not_atomic')
                children[index]=added[0]
            self.compositions[root]=tuple(children)
            self.phase=base_phase
            return
        if occurrence:
            # The occurrence flag denotes an actual event with addressable
            # participants. A bound existential or modal description cannot
            # silently consume it without recording the promised occurrence.
            from .transitions import instance_frame, occurrence_bearers, actual_instance
            spec=self.seed['frames'].get(node.predicate) if isinstance(node,Atom) else None
            if not spec or spec.get('stative') or not instance_frame(self,dict(node.roles),spec):
                bearers=occurrence_bearers(dict(node.roles),spec) if spec else ()
                raise Gap('occurrence_requires_grounded_roles',
                          {'expected':'positive ground instance event','actual':encode(node),
                           'unregistered_bearers':[{'path':path,'value':encode(value)}
                                                   for path,value in bearers if not actual_instance(self,value)]})
        # A descriptive relation can carry open operands. Retain the report,
        # not its unsupported conclusion; ground it against active evidence.
        from .relational import deferred, description_report
        if deferred(node,self):
            from .grounding import digest
            state,_,missing=description_report(self,node)
            if state is False:raise Gap('incompatible_relational_grounding')
            if missing:
                detail={'meaning':encode(node),'missing':missing,'target':digest([self.input_id,encode(node)])}
                self.gaps.append({'step':self.step,'input':self.input_id,'text':text,'reason':'open_relational_grounding','detail':detail})
        # Atomic or explicitly negated state. No state effects below any other scope.
        negative=isinstance(node,Form) and node.op=='not' and isinstance(node.args[0],Atom)
        body=node.args[0] if negative else node
        for a in atoms(node):
            if a.predicate=='designation':
                ref=dict(a.roles).get('subject')
                if isinstance(ref,Ref) and ref.sort in {'situation','event'}:
                    from .situations import situation_source
                    tr=situation_source(self,ref)
                    if not tr:raise Gap('invalid_situation_designation')
                    self.interpretation_refs.append('meaning_reference:'+tr)
            if a.predicate in self.learned_frames:self.interpretation_refs.append(self.learned_frames[a.predicate])
        tr=self.trace(text,'source_meaning')
        self.claims[tr]=(node,occurrence)
        if isinstance(body,Atom):
            roles=dict(body.roles)
            if not negative:self.note_roles(body,tr)
            if body.predicate=='isa' and not negative and roles.get('subject') in self.entities and isinstance(roles.get('kind'),Ref):
                entity=self.entities[roles['subject']]; asserted=self.ancestors(roles['kind'].name)
                conflicts={}
                for requirement,refs in entity.role_types.items():
                    required=self.ancestors(requirement)
                    if any((a in asserted and b in required) or (b in asserted and a in required) for a,b in self.seed['disjoint']):conflicts[requirement]=refs
                if conflicts:
                    # Explicit classification is retained; the earlier literal
                    # reading needs revision or a namesake/sense clarification.
                    self.gaps.append({'step':self.step,'input':self.input_id,'text':text,'reason':'role_grounding_conflict',
                                      'detail':{'meaning':encode(body),'entity':entity.label,'asserted_kind':roles['kind'].name,'prior_requirements':deepcopy(conflicts)}})
            if body.predicate=='state' and isinstance(roles.get('subject'),Ref) and roles['subject'].sort!='kind':
                val=roles.get('value')
                if not negative or type(val) is bool:
                    self.set_slot(roles['subject'],roles['dimension'],not val if negative else val,tr)
                    return
            if body.predicate=='in' and negative and self.chronological:raise Gap('negative_location_update_unresolved')
            if body.predicate=='in' and not negative and roles['subject'].sort!='kind':
                self.set_slot(roles['subject'],'location',roles['object'],tr);return
            spec=self.check_frame(body)
            from .transitions import instance_frame, effects
            if spec and occurrence and not negative and not spec.get('stative') and not instance_frame(self,roles,spec):
                raise Gap('occurrence_requires_grounded_roles')
            if spec and not negative and instance_frame(self,roles,spec):
                if occurrence and not spec.get('stative'):
                    event=Occurrence(Ref(f'{self.source}:{self.input_id}:s{self.step}:event{1+sum(e.step==self.step for e in self.events)}','event'),body,self.step,self.elapsed_seconds,tr,self.delay_seconds)
                    self.events.append(event)
                    self.assertions.append((self.step,atom('occurred',event=event.id,content=body),tr))
                if (spec.get('stative') or (occurrence and self.chronological)) and (
                        not spec.get('host_execution_only') or getattr(self,'native_execution',False)):
                    writes=[]
                    try:
                        writes=effects(self.seed,spec,roles,lambda r,d:self.values(r,d,phase=self.phase,before=True))
                    except Gap as e:
                        if not str(e).startswith(('unresolved_effect_input:','effect_constraint:')):raise
                        # A report of an occurrence remains distinct from a
                        # justified projection of its uncomputable consequences.
                        self.gaps.append({'step':self.step,'input':self.input_id,'text':text,'reason':str(e),'detail':{'meaning':encode(body),'claim':tr}})
                    else:
                        self.set_slots([(r,d,v,self.trace(text,'frame_effect:'+body.predicate,(tr,)+deps)) for r,d,v,deps in writes])
                    if occurrence and self.chronological and not spec.get('stative'):
                        from .transitions import possible_changes
                        footprint=possible_changes(spec,roles)
                        for address in footprint:self.invalidations.setdefault(address,[]).append((self.step,tr))
                        unknown=tuple(address for address in footprint if address not in {(r,d) for r,d,_,_ in writes})
                        if unknown:
                            self.gaps.append({'step':self.step,'input':self.input_id,'text':text,'reason':'unknown_effect_outcome',
                                              'detail':{'meaning':encode(body),'claim':tr,'phase':self.phase,
                                                        'footprint':[{'subject':encode(ref),'dimension':slot} for ref,slot in unknown]}})
                    # Aspect does not determine the storage representation.
                    # Only a slot-backed state relation is reconstructed from
                    # its current effects. A descriptive state with no writes
                    # (knowing, understanding, requiring, ...) remains an
                    # ordinary source assertion, including its provenance.
                    if spec.get('stative') and (spec.get('effects') or spec.get('state_complement')):return
            if spec and occurrence and not negative and not spec.get('stative'):
                node=Form('past',(body,))
        # Keep signed assertions in source-relative evidence, including scopes.
        self.assertions.append((self.step,node,tr))

    def projected(self, at=None):
        at=self.step if at is None else at
        # Audited child/current-state projections supply naked conjunctions.
        # Otherwise logical and-elimination could revive superseded states.
        # Opaque causal/temporal/qualified roots retain exact source meanings.
        from .transitions import state_exclusion
        out=[];excluded_cache={}
        from .concepts import recovered_sources
        recovered=list(recovered_sources(self,at))
        # References to a recovered root must carry its resolving evidence.
        # Do not expose a dependent assertion when that root is disputed.
        recovered_deps={tr:deps for tr,_,_,deps in recovered}
        meaning_dependencies={}
        for receipt,t in self.traces.items():
            refs=tuple(marker.split(':',1)[1] for marker in t.interpretation
                       if marker.startswith('meaning_reference:') and
                       getattr(self.traces.get(marker.split(':',1)[1]),'rule',None) in {'retained_meaning','retained_binding'})
            if refs:meaning_dependencies[receipt]=refs
        for t,node,tr in self.assertions:
            if t>at:continue
            if tr in self.compositions and isinstance(node,Form) and node.op=='and':
                from .situations import positive_link_components
                out.extend((part,(tr,),'positive_situation_component') for part in positive_link_components(node))
                continue
            exclusion=state_exclusion(self.seed,node);rule='asserted'
            if exclusion is not None and exclusion[0] in self.entities:
                address=exclusion[:2]
                if address not in excluded_cache:excluded_cache[address]={trace for _,trace in self.exclusions(*address,at)}
                if tr not in excluded_cache[address]:continue
                rule='state_exclusion_at_time'
            dependencies=[tr]
            refs=meaning_dependencies.get(tr,())
            if any(ref not in recovered_deps for ref in refs):continue
            for ref in refs:dependencies.extend(recovered_deps[ref])
            out.append((node,tuple(dict.fromkeys(dependencies)),rule))
        for (ref,slot) in self.history:
            values=self.values(ref,slot,at)
            for value,tr in values:
                if slot=='location':
                    out.append((atom('in',subject=ref,object=value),(tr,),'location'))
                    out.append((atom('contain',subject=value,object=ref),(tr,),'inverse_containment'))
                    # Disputed immediate locations are retained, but not chained.
                    if len({v for v,_ in values})!=1: continue
                    seen={ref,value}; parent=value; chain=[tr]
                    while len(seen)<=self.max_entities:
                        outer=self.values(parent,'location',at)
                        if len({v for v,_ in outer})!=1 or not outer: break
                        nxt,dep=outer[0]
                        if nxt in seen: break
                        seen.add(nxt);chain.append(dep)
                        out.append((atom('in',subject=ref,object=nxt),tuple(chain),'containment_transitivity'))
                        parent=nxt
                elif slot=='owner':out.append((atom('owner',subject=ref,object=value),(tr,),'owner'))
                else:
                    n=atom('state',subject=ref,dimension=slot,value=True if type(value) is bool else value)
                    out.append((negate(n) if value is False else n,(tr,),'state_at_time'))
                    dimension=self.seed.get('dimensions',{}).get(slot,{})
                    if dimension.get('type')=='enum' and dimension.get('functional'):
                        for name in dimension['values']:
                            other=Ref(name,dimension['sort'])
                            if other!=value:
                                excluded=atom('state',subject=ref,dimension=slot,value=other)
                                out.append((negate(excluded),(tr,),'functional_enum_exclusion'))
                    if isinstance(value,Number):
                        for alternative,other in values:
                            if isinstance(alternative,Number) and alternative!=value:
                                out.append((negate(n),(other,),'functional_quantity_conflict'))
        for tr,node,rows,deps in recovered:
            out.extend((part,deps,'recovered_source_meaning') for part in rows)
        from .concepts import common_binding_rows
        out.extend(common_binding_rows(self,at))
        from .classification_roles import historical_assertion_rows
        out=list(historical_assertion_rows(self,out))
        # Class inheritance uses explicit seed/source edges only, not arbitrary
        # generic properties as universal rules.
        graph=self.kind_edges(at)
        subjects=set(graph)|{e.ref for e in self.entities.values()}
        for sub in sorted(subjects,key=lambda r:(r.sort,r.name)):
            for parent,chain in self.type_paths(sub,at,graph).items():
                if chain:out.append((atom('isa',subject=sub,kind=parent),chain,'taxonomy_transitivity'))
        from .situations import projection
        out.extend(projection(self,at,recovered))
        from .concepts import role_conflicts
        blocked={tr for tr,_ in role_conflicts(self,at)}
        if blocked:
            blocked.update(root for root,children in self.compositions.items() if blocked.intersection(children))
            out=[row for row in out if not blocked.intersection(row[1])]

        from .situations import scoped_projections
        out.extend((part,tr,'scoped_request_projection') for node,tr,_ in tuple(out) for part in scoped_projections(node))
        from .situations import positive_link_components
        out.extend((part,tr,'positive_situation_component') for node,tr,_ in tuple(out)
                   for part in positive_link_components(node) if part!=node)
        # A positive assertion with an explicit adjunct entails its required
        # role projection. No erasure beneath negation, modality or attribution.
        from .transitions import frame_projections
        out.extend((part,tr,'frame_role_projection') for node,tr,_ in tuple(out)
                   for part in frame_projections(self.seed,node))
        from .relational import validate_projection
        out=validate_projection(self,out,at)
        from .grounding import modal_context,modal_context_possible
        if modal_context_possible(self):
            out=list(out);out.extend(modal_context(self,out,at))
        from itertools import chain
        from .concepts import retained_sources
        from .relational import owned_description_rows
        out=chain(out,(row for tr,raw in retained_sources(self,at)
                       for row in owned_description_rows(self,raw,(tr,),at)))
        if getattr(self,'active_reading',False):
            from .situations import active_role_rows,preferred_taxonomy_rows
            from .lexical_reconciliation import owned_nominal_rows
            from .nominals import owned_individual_rows,owned_modifier_rows
            from .nominal_slots import owned_slot_rows
            from .reference_identity import guard_projection
            active_rows=list(active_role_rows(self,at,ownership=True))
            from .partitives import owned_rows as owned_portion_rows
            active_rows.extend(owned_portion_rows(self,at))
            from .episodic_roles import owned_rows as owned_episodic_rows
            active_rows.extend(owned_episodic_rows(self,at))
            from .classification_roles import owned_rows as owned_classification_rows
            active_rows.extend(guard_projection(self,owned_classification_rows(self,at),at,graph=graph))
            # A disputed noun identity must remain scoped before ancestry
            # removes the intermediate handle from a derived category row.
            active_rows.extend(guard_projection(self,owned_individual_rows(self,at),at,graph=graph))
            active_rows.extend(guard_projection(self,owned_modifier_rows(self,at),at,graph=graph))
            active_rows.extend(guard_projection(self,owned_slot_rows(self,at),at,graph=graph))
            out=chain(out,active_rows,preferred_taxonomy_rows(self,active_rows,graph,at),owned_nominal_rows(self,at))
            attention=getattr(self,'active_attention',None)
            if attention is not None:out=chain(out,attention.projections(self,at,ownership=True))
        # Root identifiers are projections; trace dependencies are kept separately.
        roots=[]; provenance={}
        from .cognition import reconcile_reports
        out=reconcile_reports(self,out,at)
        from .situations import conditional_guard_rows,owned_frame_role_rows
        from .reference_identity import guard_projection
        from .lexical_reconciliation import interpreted_rows
        owned=owned_frame_role_rows(self.seed,interpreted_rows(self,out,at))
        for row in guard_projection(self,conditional_guard_rows(owned),at,graph=graph):
            node,tr,rule=row[:3]
            ownership=row[3] if len(row)==4 else None
            if ownership is not None:
                from .situations import scoped_owned_projection
                node=scoped_owned_projection(self,node,ownership)
            # All views (including situation identity and derived relation
            # projections) inherit the source's unresolved meaning dependency.
            # A recorded designation cannot certify its referent before recovery.
            if meaning_dependencies and any(receipt in meaning_dependencies for receipt in tr):
                deps=dict.fromkeys(tr);queue=list(deps);valid=True
                for receipt in queue:
                    for ref in meaning_dependencies.get(receipt,()):
                        if ref not in recovered_deps:valid=False;break
                        for evidence in recovered_deps[ref]:
                            if evidence not in deps:deps[evidence]=None;queue.append(evidence)
                    if not valid:break
                if not valid:continue
                tr=tuple(deps)
            key=f'projection:{at}:{len(roots)}'
            roots.append(Root(key,self.source,' | '.join(self.traces[r].text for r in tr),node))
            provenance[key]={'rule':rule,'dependencies':tr}
            if ownership is not None:provenance[key]['ownership']=ownership
        return roots,provenance

    def explain_trace(self, ids):
        seen={}; queue=list(ids)
        while queue:
            key=queue.pop()
            if key in seen: continue
            t=self.traces[key];seen[key]={'source':t.source,'text':t.text,'step':t.step,'phase':t.phase,'rule':t.rule,'dependencies':t.dependencies,'input':t.input_id,'interpretation':t.interpretation}
            queue.extend(t.dependencies)
            for prefix in ('designation:','concept_reference:','meaning_reference:','concept_constituent:','native_execution_input:'):
                queue.extend(x[len(prefix):] for x in t.interpretation if x.startswith(prefix) and x[len(prefix):] in self.traces)
        return seen

    def ask(self,node,*,at=None):
        from .reference_queries import constrain,attach,unavailable
        try:restricted,reference=constrain(self,node)
        except Gap as exc:return unavailable(self,node,exc)
        if reference is not None:
            return attach(self.ask(restricted,at=at),reference)
        from .lexical_reconciliation import rewrite_meaning,annotate_answer
        lexical_literal=node
        node,lexical_choices=rewrite_meaning(self,node,at=at)
        node=self.normalize(node)
        from .audit import verify_transitions
        checked=verify_transitions(self,at)
        if not checked['valid']:
            return {'status':'unknown','complete':False,'proof_verified':False,'transition_audit':checked,'query':encode(node),'gaps':list(self.gaps),'at':self.step if at is None else at}
        from .cognition import query_knowledge
        cognitive=query_knowledge(self,node,at=at)
        if cognitive is not None:
            return annotate_answer({**cognitive,'transition_audit':checked},lexical_literal,node,lexical_choices)
        from .computation import query_value
        # Only an expression with an owned operand requests the source view.
        # Pure literal calculations remain independent of source assertions.
        owned_projection=None;owned_index=None
        def resolve_owned(operand):
            nonlocal owned_projection,owned_index
            from .relational import owned_numeric_input,owned_numeric_index
            if owned_projection is None:
                owned_projection=self.projected(at)
                owned_index=owned_numeric_index(owned_projection[0],SOURCE_REASONING_FACTS)
            if owned_index is None:return None
            return owned_numeric_input(self,operand,owned_index.get(operand,()),owned_projection[1],self.step if at is None else at)
        computation=query_value(node,resolve_owned=resolve_owned)
        if computation is None:
            roots,prov=self.projected(at)
        else:
            # Intrinsic value goals use only the exact supplied expression.
            # An asserted answer, unrelated source gap or scene state cannot
            # redefine arithmetic. The rows are query-local and never admitted.
            results,receipt=computation;roots=[];prov={}
            for index,result in enumerate(results):
                key=f'computed_value:{index}'
                roots.append(Root(key,self.source,'Pure typed computation',result))
                deps=tuple(dict.fromkeys(t for row in receipt.get('inputs',()) for t in row['dependencies']))
                prov[key]={'rule':'owned_value_computation' if deps else 'native_value_computation','dependencies':deps}
        from .relational import counted_comparison
        compared=counted_comparison(node,roots,prov)
        if compared:
            result,deps=compared;key=f'computed_quantity:{self.step if at is None else at}'
            roots.append(Root(key,self.source,' | '.join(self.traces[t].text for t in deps),result))
            prov[key]={'rule':'owned_count_computation','dependencies':deps}
        from .relational import subtype_count_bound,contextual_prerequisites,repetition_evidence
        subtype=subtype_count_bound(self,node,roots,prov,self.step if at is None else at)
        if subtype:
            result,deps=subtype;key=f'computed_subtype_count:{len(roots)}'
            roots.append(Root(key,self.source,' | '.join(self.traces[t].text for t in deps),result))
            prov[key]={'rule':'subtype_count_lower_bound','dependencies':deps}
        derived=contextual_prerequisites(self,node,roots,prov,self.step if at is None else at)
        repeat=repetition_evidence(self,node,roots,prov,self.step if at is None else at)
        if repeat:derived.append(repeat)
        for result,deps,rule in derived:
            key=f'computed_context:{len(roots)}'
            roots.append(Root(key,self.source,' | '.join(self.traces[t].text for t in deps),result))
            prov[key]={'rule':rule,'dependencies':deps}
        if isinstance(node,Atom) and node.predicate=='spatial_order':
            from .native_directions import spatial_support
            spatial=spatial_support(self,node,roots,prov)
            if spatial:
                result,deps=spatial;key=f'computed_spatial_order:{len(roots)}'
                roots.append(Root(key,self.source,' | '.join(self.traces[t].text for t in deps),result))
                prov[key]={'rule':'native_signed_spatial_order','dependencies':deps}
        if isinstance(node,Atom) and node.predicate=='spatial_topology':
            from .native_spatial import topology_support
            spatial=topology_support(self,node,roots,prov)
            if spatial:
                result,deps=spatial;key=f'computed_topology:{len(roots)}'
                roots.append(Root(key,self.source,' | '.join(self.traces[t].text for t in deps),result))
                prov[key]={'rule':'native_qualitative_topology','dependencies':deps}
        # Count computations consume the current owned projections, not a
        # flattened nominal alias or a newly admitted taxonomy fact.
        from .relational import owned_count_consequences
        partial_nodes=[]
        for result,deps,rule,ownership in owned_count_consequences(self,node,roots,prov,self.step if at is None else at):
            key=f'computed_owned_count:{len(roots)}'
            roots.append(Root(key,self.source,' | '.join(self.traces[t].text for t in deps),result))
            prov[key]={'rule':rule,'dependencies':deps,'ownership':ownership}
            if result!=node:partial_nodes.append((result,'lower_bound_not_exact_total'))
        from .observation import cognitive_reasoner
        r,observation_stages=cognitive_reasoner(self,roots,prov,at); a=r.query(node)
        ids=[x['id'] for x in a.evidence]
        def underspecified(n):
            if isinstance(n,Atom):return n.predicate=='modal_unspecified' or any(underspecified(v) for _,v in n.roles)
            if isinstance(n,Form):return any(underspecified(v) for v in n.args)
            return False
        from .grounding import answer_coverage
        projection={i:prov[i] for i in ids};trace=self.explain_trace(k for i in ids for k in prov[i]['dependencies'])
        coverage=(answer_coverage(self,node,self.step if at is None else at,projection,trace)
                  if computation is None or owned_projection is not None else {'blocking':[], 'irrelevant':[]})
        binding_results=[]
        for result in a.binding_results:
            owners=tuple(dict.fromkeys((*result['positive_roots'],*result['negative_roots'])))
            binding_results.append({**result,'projection':{i:prov[i] for i in owners},
                'trace':self.explain_trace(k for i in owners for k in prov[i]['dependencies'])})
        answer={'status':a.status,'complete':a.complete and checked['valid'] and not coverage['blocking'] and a.status!='unknown' and not underspecified(node),
                'coverage':coverage,
                'modal_sense_unresolved':underspecified(node), 'transition_audit':checked,
                'query':encode(node),'bindings':a.bindings,'binding_results':binding_results,
                'proof_verified':checked['valid'] and bool(a.proof) and all(r.verify(p) for p in a.proof),
                'projection':projection,
                'trace':trace,
                'gaps':list(self.gaps),'scope':'source-relative','at':self.step if at is None else at}
        learning={dep for row in projection.values()
                  for dep in row.get('ownership',{}).get('lexical_refs',())}
        if observation_stages is not None:
            answer['observation_stages']=observation_stages
            learning.update(dep for identifier in ids if identifier in r.native_observations
                            for dep in r.native_observations[identifier].learning)
        if learning:answer['query_learning']=sorted(learning)
        from .reference_identity import issues_for
        reference_issues=issues_for(self,node,at)
        if reference_issues:answer['reference_issues']=reference_issues
        from .cognition import historical_self_report
        reported=historical_self_report(self,node)
        if reported:answer['epistemic_report']=reported
        if computation is not None:
            answer['computation']=receipt
            # Known inputs survive even when another input is unresolved.
            for item in receipt.get('inputs',()):item['trace']=self.explain_trace(item['dependencies'])
        if getattr(self,'active_reading',False):
            answer.update(native_complete=answer['complete'],premise_derivation_valid=answer['proof_verified'],
                          complete=False,proof_verified=False,scope='preferred_hypothesis')
            if a.proof:
                # Native source rules and attention projections share the
                # same proof dependencies. The first coherent proof selected
                # must not hide a disputed premise merely because it used the
                # retained rule instead of its operational projection.
                from .reasoning import proof_dependency_status
                conflicts,complete=proof_dependency_status(r,a.proof)
                answer.update(dependency_conflicts=conflicts,dependency_check_complete=complete,
                              operational_expectation_used=any(p.get('rule')=='active_operational_expectation_rule'
                                                              for p in projection.values()))
        contextual_complete=True
        if a.status=='unknown' and computation is None:
            from .situations import owned_context_query_targets
            contextual,contextual_complete=owned_context_query_targets(self,node,roots,prov,self.step if at is None else at,limit=SOURCE_REASONING_FACTS)
            partial_nodes.extend(contextual)
        partial_reasoner,partial_provenance=r,prov
        if a.status=='unknown' and computation is not None and owned_projection is not None:
            from .relational import owned_interval_target
            target=owned_interval_target(self,node,owned_index)
            relation='reported_interval_not_exact_value'
            if target is None:
                from .situations import owned_guarded_interval_target
                target=owned_guarded_interval_target(self,node,*owned_projection,owned_index,
                    self.step if at is None else at,limit=SOURCE_REASONING_FACTS)
                relation='guarded_interval_not_exact_value'
            if target is not None:
                from .cognition import epistemic_predicates
                partial_reasoner=Reasoner(owned_projection[0],max_work=SOURCE_REASONING_WORK,
                    max_facts=SOURCE_REASONING_FACTS,runtime_self=self.self_ref,
                    runtime_epistemic=epistemic_predicates(self))
                partial_provenance=owned_projection[1]
                partial_nodes.append((target,relation))
        if a.status=='unknown' and partial_nodes:
            from .reasoning import proof_dependency_status
            # Partial results are separate goals. Never report their numbers
            # as bindings of the unanswered exact selector. A finite cap is
            # explicit, and the original count answer remains unchanged.
            results=[]
            for target,relation in partial_nodes[:8]:
                partial=partial_reasoner.query(target)
                if partial.status!='supported' or not partial.proof or not all(partial_reasoner.verify(p) for p in partial.proof):continue
                conflicts,finished=proof_dependency_status(partial_reasoner,partial.proof)
                if conflicts:continue
                owners=[x['id'] for x in partial.evidence]
                projections={i:partial_provenance[i] for i in owners}
                receipts=self.explain_trace(t for i in owners for t in partial_provenance[i]['dependencies'])
                results.append({'query':encode(target),'status':'preferred_supported',
                    'native_status':'supported','premise_derivation_valid':True,
                    'support_verified':False,'proof_verified':False,'complete':False,
                    'native_complete':partial.complete,'dependency_check_complete':finished,
                    'dependency_conflicts':conflicts,'projection':projections,'trace':receipts,
                    'coverage':answer_coverage(self,target,self.step if at is None else at,projections,receipts),
                    'bindings':partial.bindings,'binding_results':[
                        {**binding,'projection':{i:partial_provenance[i] for i in dict.fromkeys((*binding['positive_roots'],*binding['negative_roots']))},
                         'trace':self.explain_trace(t for i in dict.fromkeys((*binding['positive_roots'],*binding['negative_roots'])) for t in partial_provenance[i]['dependencies'])}
                        for binding in partial.binding_results], 'relation_to_goal':relation})
            if results:answer['partial_consequences']=results
            answer['partial_search_complete']=contextual_complete and len(partial_nodes)<=8 and len(results)==len(partial_nodes) and all(x['dependency_check_complete'] for x in results)
        return annotate_answer(answer,lexical_literal,node,lexical_choices)

    def goal(self, owner, content):
        if not isinstance(owner,Ref) or not isinstance(content,(Atom,Form)):raise Gap('invalid_goal')
        self.admit(atom('goal',owner=owner,content=content),'native goal')

    def plans(self, target):
        """One-step causal candidates. Not an authorization or actual action."""
        target=self.normalize(target)
        negative=isinstance(target,Form) and target.op=='not'
        if negative:target=target.args[0]
        if not isinstance(target,Atom) or target.predicate!='state':return []
        t=dict(target.roles)
        if type(t.get('value')) is not bool:return []
        t['value']=not t['value'] if negative else t['value']; result=[]
        for name,spec in self.seed['frames'].items():
            for role,slot,value in spec['effects']:
                if slot!=t.get('dimension') or value!=t.get('value'):continue
                if self.compatibility(t['subject'],spec['roles'][role]) is False:continue
                guards=[]
                for gr,gd,gv in spec.get('guards',[]):
                    vals={v for v,_ in self.values(t['subject'],gd)} if gr==role else set()
                    status='conflict' if len(vals)>1 else 'supported' if vals=={gv} else 'denied' if vals else 'unknown'
                    guards.append({'role':gr,'dimension':gd,'value':gv,'status':status})
                result.append({'frame':name,'bound':{role:t['subject'].name},'missing_roles':[r for r in spec['roles'] if r!=role], 'guards':guards,'status':'hypothetical'})
        return result

    def identify_effect(self, role, dimension, value):
        """Candidate frame induction from a demonstrated role-aligned change."""
        return [name for name,spec in self.seed['frames'].items() if [role,dimension,value] in spec['effects']]
