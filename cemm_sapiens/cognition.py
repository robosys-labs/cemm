"""Compile structured language percepts into native cognitive relations.

This adapter never answers questions and never receives answer choices.  It
turns ordered, typed PartialObservations into modality/phase, causal, numeric,
collection and role knowledge owned by the BeliefKernel.
"""
from __future__ import annotations

from dataclasses import replace
import re

from .nucleus import Epistemic, Evidence

_LEXICON=None
_SCALAR_DATA=None

def _lexicon():
    global _LEXICON
    if _LEXICON is None:
        from .construction import Lexicon
        _LEXICON=Lexicon.default()
    return _LEXICON

def _scalar_data():
    """(values, scales, joiners) from the starter language memory.

    Number words and scales are curriculum data replayed through the
    live language memory, never a spelling table in this module.
    """
    global _SCALAR_DATA
    if _SCALAR_DATA is None:
        from .acquired import AcquiredLanguageMemory
        lex=AcquiredLanguageMemory.default().lexicon
        joins=((lex.forms_with('conj') & lex.forms_with('together'))
               - lex.forms_with('alternative') - lex.forms_with('disjunction'))
        _SCALAR_DATA=(dict(lex.data.get('scalar_values',{})),
                      dict(lex.data.get('scalar_scales',{})),frozenset(joins))
    return _SCALAR_DATA

def _form_tags(form):
    """Curriculum tags of a form's root and surface (lemma-aware)."""
    lex=_lexicon(); form=str(form).casefold()
    root=lex.lemma.get(form,form)
    return lex.word(root).tags|lex.word(form).tags

def _role(form):
    return _lexicon().word(str(form).casefold()).role()

def number_spans(forms):
    """Yield ``(start, end, value)`` for exact digit/word magnitudes."""
    values,scales,joins=_scalar_data()
    rows=[]; i=0
    while i<len(forms):
        token=forms[i].replace(',','')
        fraction=re.fullmatch(r'(\d+)\s*/\s*(\d+)',token)
        if fraction and int(fraction.group(2)):
            rows.append((i,i+1,int(fraction.group(1))/int(fraction.group(2))))
            i+=1; continue
        if re.fullmatch(r'\d+(?:\.\d+)?',token):
            rows.append((i,i+1,float(token))); i+=1; continue
        if token not in values and token not in scales:
            i+=1; continue
        total=partial=0; j=i
        while j<len(forms):
            word=forms[j].replace(',','')
            if word in joins:
                j+=1; continue
            if word in values:
                partial+=values[word]; j+=1; continue
            if word in scales:
                scale=scales[word]
                if scale==100:partial=(partial or 1)*scale
                else:total+=(partial or 1)*scale;partial=0
                j+=1; continue
            break
        rows.append((i,j,float(total+partial))); i=j
    return tuple(rows)


class CognitiveCompiler:
    """Episode compiler over already-tokenized observations."""

    # Semantic classes are curriculum tags.  A predicate/form belongs
    # to a class when its root or surface carries one of these tags in
    # the loaded language description -- never by spelling lists here.
    mental={'goal','objective','attitude','belief'}
    goal_cues={'goal','objective','purpose','future'}
    hypothetical={'irrealis','modal','attitude','belief'}
    completion={'is_consequence','result','consequence','end','latest','form:completed'}
    negative={'neg','negative'}
    reactions={'affect'}

    def _mental(self,form):
        return bool(_form_tags(form)&self.mental)

    def _reaction(self,form):
        return bool(_form_tags(form)&self.reactions)

    def __init__(self,kernel,classroom):
        self.k=kernel; self.lesson=classroom; self.current_actor=None
        self.pending_capacity_removal=0.
        self.current_setting=None
        self.current_setting_time=None
        self.imagined_scope=False
        self.focal_team=None

    def lexemes(self,value):
        return set(self.lesson.lexical(str(value),aliases=self.k.operator_aliases()))

    def _resolved(self,identity):
        options=self.k.binding_options(identity)
        return options[0][0] if options and options[0][1]>=.5 else identity

    def _identity_options(self,identity):
        return {x for x,_ in self.k.binding_options(identity)} or {identity}

    def _identity_words(self,identity):
        out=set()
        mention=self.k.mentions.get(identity)
        if mention: out.update(self.lexemes(mention.label))
        for candidate in self._identity_options(identity):
            entity=self.k.entities.get(candidate)
            if entity:
                for label in entity.aliases: out.update(self.lexemes(label))
        return out

    def _predicate_roots(self,value):
        # Learned morphology proposes the roots of a surface form; no
        # runtime suffix table decides identity here.
        lex=_lexicon()
        roots=set(self.lexemes(value))
        for word in tuple(roots):
            roots.add(lex.lemma.get(word,word))
            roots.update(lex.morph.lemmas(word))
        return roots

    def _entity(self,form):
        candidates=self.k.candidates(form)
        return self._resolved(candidates[0][0]) if candidates else None

    def _frames(self,row):
        forms=set(x[0] for x in row.tokens)
        generated=[x for x in self.k.frames.values() if x.episode==row.episode and
                   x.time==row.time and any(e.channel=='structured_clause'
                                            for e in x.evidence)]
        matched=[x for x in self.k.frames.values()
                 if x.episode==row.episode and abs(x.time-row.time)<=2 and
                 self.lexemes(x.predicate)&forms]
        if not matched: return generated
        # A document source owns many clauses.  Source equality therefore
        # cannot establish frame-to-clause identity (the former behaviour
        # effectively attached every story frame to every sentence).  Keep
        # only the closest lexical alignments and let missing operations be
        # reconstructed as explicit surface frames below.
        distance=min(abs(x.time-row.time) for x in matched)
        closest=[x for x in matched if abs(x.time-row.time)==distance]
        return list(dict.fromkeys((*generated,*closest)))

    def _position(self,predicate,row):
        wanted=self.lexemes(predicate)
        for index,(form,tags) in enumerate(row.tokens):
            if wanted&self.lexemes(form): return index
            if (predicate=='quit' and _form_tags(form)&{'give','pass'}
                    and index+1<len(row.tokens)
                    and _form_tags(row.tokens[index+1][0])&{'verb_particle','direction'}):
                return index
        return None

    def _phase(self,frame,row):
        forms=[x[0] for x in row.tokens]; concepts=set(row.concepts)
        position=self._position(frame.predicate,row)
        if self._mental(frame.predicate):
            return 'actual',frame.modality,frame.polarity
        prior=set()
        if position is not None:
            for form,tags in row.tokens[:position]:
                prior.add(form); prior.update(tags); prior.update(_form_tags(form))
        if prior&self.negative:
            return 'prevented',frame.modality,-1
        if prior&self.hypothetical or (concepts&self.hypothetical and prior&self.goal_cues):
            return 'hypothetical',Epistemic.COUNTERFACTUAL,1
        if prior&self.goal_cues:
            return 'intended',Epistemic.PREDICTED,1
        if concepts&self.completion:
            return 'completed',frame.modality,1
        return frame.phase,frame.modality,frame.polarity

    def _learn_roles(self,frame,source):
        for role,identity in frame.roles:
            resolved=self._resolved(identity)
            entity=self.k.entities.get(resolved)
            if entity and entity.types:
                self.k.teach_role(frame.predicate,role,entity.types,direction='any',
                                  source=source)

    def _typed_ontology(self,row,evidence):
        """Compile ordinary kind/apposition phrases into entity types.

        ``the nation of Lab`` does not mean that Lab is spatially inside a
        separate nation token.  It introduces (or refines) Lab as a nation.
        The same operator handles unseen kind words; the small set below only
        identifies grammatical class nouns whose complement is the referent.
        """
        # A kind noun is a place/person/animate class form in this
        # language's curriculum; the bridge to its complement is a
        # possessive link or a naming form.
        kind_tags={'place','person','animate'}
        def _bridge(form):
            return _role(form)=='possessor' or bool(_form_tags(form)&{'naming'})
        def _break(form,tags):
            return bool(set(tags)&{'conj','comma'}) or bool(_role(form))
        tokens=row.tokens
        for index,(form,tags) in enumerate(tokens):
            if not (_form_tags(form)&kind_tags): continue
            complement=None
            # kind of NAME / kind named NAME
            for offset in range(index+1,min(len(tokens),index+5)):
                candidate,candidate_tags=tokens[offset]
                if _bridge(candidate) or _form_tags(candidate)&{'definite','indefinite','drop'}: continue
                if _break(candidate,candidate_tags): break
                if 'proper' in candidate_tags:
                    bridge={x[0] for x in tokens[index+1:offset]}
                    if not any(_bridge(x) for x in bridge):
                        break
                    complement=candidate; break
            if complement is None: continue
            identity=self._entity(complement)
            if identity is None:
                identity=self.k.new_entity(complement,(form,),(evidence,))
            entity=self.k.entities.get(identity)
            if entity is not None:
                entity.types[form]=max(entity.types.get(form,0.),row.confidence)

    def _conditionals(self,row,frames,evidence):
        """Retain clause-local if/when structure without asserting causation."""
        forms=[x[0] for x in row.tokens]
        def _marker(i):
            tags=_form_tags(forms[i])
            return ('clause_link' in tags and bool(tags&{
                'irrealis','interrogative','generic_time_link','prep:time','contrast'}))
        markers=[(i,x) for i,x in enumerate(forms) if _marker(i)]
        if not markers: return
        def _pronoun(form):
            tags=_form_tags(form)
            return bool(tags&{'person_ref','plural_ref','object_ref','subject_ref'}
                        and not tags&{'first_person','second_person'})
        def _boundary_token(i):
            tags=set(row.tokens[i][1])|_form_tags(forms[i])
            return bool(tags&{'conj','comma','clause_link'})
        # Complete infinitival/coordinate operations that a sparse lexicon
        # may not yet classify. Grammar supplies the operation boundary; the
        # new word remains its own predicate until cross-situational learning
        # grounds it.
        # Nearby frames are useful candidates for reference reconciliation,
        # but a conditional may only bind propositions from this clause.
        recovered=[x for x in frames if x.time==row.time]
        starts=[]
        for index,form in enumerate(forms[:-1]):
            if _form_tags(form)&{'goal_link'}: starts.append(index+1)
            elif (_form_tags(form)&{'conj'}
                    and not _form_tags(form)&{'alternative','disjunction'}
                    and starts and index+1<len(forms)): starts.append(index+1)
        for start in starts:
            predicate=forms[start]
            _ptags=set(row.tokens[start][1])|_form_tags(predicate)
            if _ptags&{'definite','indefinite','drop','clause_link','conj'} or _pronoun(predicate):
                continue
            roles={'subject':self.current_actor} if self.current_actor else {}
            boundary=next((i for i in range(start+1,len(forms))
                           if _boundary_token(i)),len(forms))
            candidates=[]
            for form,tags in row.tokens[start+1:boundary]:
                if _form_tags(form)&{'definite','indefinite','drop','quantifier'}: continue
                if _role(form): continue
                if {'attribute','color','quantifier','direction','verb_particle'}&set(tags):
                    continue
                candidates.append((form,tags))
            if candidates:
                label=candidates[-1][0]
                obj=self._entity(label)
                if obj is None:
                    obj=self.k.new_entity(label,
                        set(candidates[-1][1])&{'food','thing','person','place'} or {'thing'},
                        (evidence,))
                roles['object']=obj
            existing=next((x for x in recovered
                           if self._position(x.predicate,row)==start),None)
            if existing is not None:
                merged=dict(existing.roles)
                for role,value in roles.items(): merged.setdefault(role,value)
                if tuple(sorted(merged.items()))!=existing.roles:
                    existing=replace(existing,roles=tuple(sorted(merged.items())))
                    self.k.frames[existing.identity]=existing
                    recovered[recovered.index(next(x for x in recovered
                        if x.identity==existing.identity))]=existing
                continue
            if roles:
                recovered.append(self.k.add_frame(predicate,roles,time=row.time,
                    phase='habitual',modality=Epistemic.REPORTED,
                    confidence=row.confidence,evidence=(evidence,)))
        frames=tuple(recovered)
        positioned=sorted(((self._position(x.predicate,row),x) for x in frames
                          if self._position(x.predicate,row) is not None),
                          key=lambda item:(item[0],item[1].identity))
        for split,mode in markers:
            before=[x for pos,x in positioned if pos<split]
            after=[x for pos,x in positioned if pos>split]
            if split==0:
                # A fronted subordinate clause normally ends at a comma.  In
                # unpunctuated child prose, a repeated subject/pronoun after
                # the first state frame supplies the same boundary.
                boundary=next((i for i in range(1,len(forms))
                               if 'comma' in set(row.tokens[i][1])),None)
                if boundary is None and after:
                    first_pos=self._position(after[0].predicate,row)
                    boundary=next((i for i in range((first_pos or 0)+1,len(forms))
                                   if _pronoun(forms[i])),None)
                if boundary is None:
                    # State predicates are antecedents; following operations
                    # are consequents. Preserve alternatives if this remains
                    # underdetermined rather than inventing a single cause.
                    states=[x for x in after if self._reaction(x.predicate) or
                            {'condition','emotion','attribute'}&set().union(*(
                                self.k.entities.get(v).types.keys()
                                if self.k.entities.get(v) else ()
                                for v in dict(x.roles).values()))]
                    antecedents=states[:1] or after[:1]
                    consequences=[x for x in after if x not in antecedents]
                else:
                    antecedents=[x for pos,x in positioned if split<pos<boundary]
                    consequences=[x for pos,x in positioned if pos>boundary]
            else:
                consequences=before
                antecedents=after
                if any(_form_tags(f)&{'neg','negative','prevention'} for f in forms[:split]):
                    scoped=[]
                    for item in consequences:
                        item=replace(item,phase='prevented',polarity=-1)
                        self.k.frames[item.identity]=item
                        scoped.append(item)
                    consequences=scoped
            if antecedents and consequences:
                signature=(tuple(x.identity for x in antecedents),
                           tuple(x.identity for x in consequences),mode)
                if not any((x.antecedents,x.consequents,x.mode)==signature
                           for x in self.k.conditionals.values()):
                    self.k.add_conditional(signature[0],signature[1],mode=mode,
                        confidence=row.confidence,evidence=(evidence,))

    def _setting_scope(self,row,frames,evidence):
        """Carry a stated scene setting into subsequent local activities."""
        forms=[x[0] for x in row.tokens]
        explicit=next((form for form,_ in row.tokens
                       if _form_tags(form)&{'location_ref','inside'}),None)
        if explicit is None:
            explicit=next((form for form,tags in row.tokens
                           if {'location_ref','place'}&set(tags) and
                           any(_role(x) in ('location','target') for x in forms)),None)
        if explicit:
            identity=self._entity(explicit)
            if identity is None:
                identity=self.k.new_entity(explicit,('place','location_ref'),(evidence,))
            self.current_setting=identity
            self.current_setting_time=row.time
            subject=self._subject(row,frames) or self.current_actor
            if subject and not any(x.relation=='location' and x.subject==subject and
                                   x.value==identity and x.start==row.time
                                   for x in self.k.states):
                self.k.add_state('location',subject,identity,time=row.time,
                    epistemic=Epistemic.REPORTED,confidence=row.confidence,
                    evidence=(evidence,))
        if (self.current_setting is None or self.current_setting_time is None or
                row.time-self.current_setting_time>1):
            return tuple(frames)
        out=[]
        for frame in frames:
            roles=dict(frame.roles)
            if 'location' not in roles:
                roles['location']=self.current_setting
                frame=replace(frame,roles=tuple(sorted(roles.items())))
                self.k.frames[frame.identity]=frame
            out.append(frame)
        return tuple(out)

    def _collection(self,row,frames,evidence):
        forms=[x[0] for x in row.tokens]
        proper=[]
        for index,(form,tags) in enumerate(row.tokens):
            identity=self._entity(form)
            if identity and 'proper' in tags:
                proper.append((index,identity))
        groups=[]
        def _conj(form):
            tags=_form_tags(form)
            return 'conj' in tags and not tags&{'alternative','disjunction'}
        for index,form in enumerate(forms):
            if not _conj(form): continue
            left=next((x for i,x in reversed(proper) if i<index),None)
            right=next((x for i,x in proper if i>index),None)
            if left and right and left!=right: groups.append((left,right))
        for members in groups:
            if any(set(x for x,_ in c.members)==set(members)
                   for c in self.k.collections.values()):
                continue
            self.k.new_collection(members,label='group',mode='collective',
                                  evidence=(evidence,))
        forms_set=set(forms)
        if any(_conj(f) or _role(f)=='instrument' for f in forms_set):
            participants=[]; participant_positions=[]
            # Copular enumerations may not produce adapter events.  Promote
            # locally typed noun phrases to native entities so the group is
            # still perceived (mother bird, father bird, baby).
            def _pronoun(form):
                tags=_form_tags(form)
                return bool(tags&{'person_ref','plural_ref','object_ref','subject_ref'}
                            and not tags&{'first_person','second_person'})
            for index,(form,tags) in enumerate(row.tokens):
                kinds=set(tags)&{'person','animate'}
                if not kinds or _pronoun(form): continue
                if ('animate' in _form_tags(form)
                        and any(_form_tags(x)&{'person','male','female'}
                                for x in forms[max(0,index-2):index])):
                    continue
                label=form
                if _form_tags(form)&{'male','female'}:
                    # A gendered kin noun followed by its kind noun
                    # (``mother bird``) names one participant, not two.
                    tail=[]
                    for next_form,next_tags in row.tokens[index+1:index+3]:
                        if _conj(next_form) or _role(next_form) or 'comma' in set(next_tags): break
                        if not (_form_tags(next_form)&{'animate','thing','person','place','noun_like'}
                                and not tail): break
                        tail.append(next_form)
                    if tail: label=' '.join((form,*tail))
                    kinds.add('animate')
                candidates=self.k.candidates(label)
                identity=(candidates[0][0] if candidates else
                          self.k.new_entity(label,kinds,(evidence,)))
                participants.append(identity)
                participant_positions.append(index)
            participants=tuple(dict.fromkeys(participants))
            if len(participant_positions)>=2:
                between=row.tokens[min(participant_positions):max(participant_positions)+1]
                action_tags={'motion','travel','transfer','goal','objective','communication','consume'}
                if any(action_tags&set(tags) or action_tags&_form_tags(form)
                       for form,tags in between):
                    participants=()
            if len(participants)>=2 and not any(
                    set(x for x,_ in c.members)==set(participants)
                    for c in self.k.collections.values()):
                group=self.k.new_collection(participants,label='group',mode='collective',
                                            evidence=(evidence,))
                self.k.add_quantity(group,'count',len(participants),operation='set',
                                    time=row.time,evidence=(evidence,))

    def _subject(self,row,frames):
        for frame in frames:
            roles=dict(frame.roles)
            for role in ('subject','owner','agent','speaker'):
                if role in roles: return self._resolved(roles[role])
        for form,tags in row.tokens:
            identity=self._entity(form)
            if identity and ('proper' in tags or {'person','animate'}&set(tags)):
                return identity
        return None

    def _update_actor(self,row):
        # A leading subject pronoun inherits the active discourse identity;
        # later proper names are usually objects/comparands ("he played like
        # Pele") and must not silently replace that identity.
        first_pronoun=next((i for i,(_,tags) in enumerate(row.tokens)
                            if 'subject_ref' in tags),None)
        first_proper=next((i for i,(form,tags) in enumerate(row.tokens)
                           if 'proper' in tags and self._entity(form)),None)
        if (self.current_actor is not None and first_pronoun is not None and
                (first_proper is None or first_pronoun<first_proper)):
            return
        for form,tags in row.tokens:
            identity=self._entity(form)
            if identity and 'proper' in tags and not ({'place','thing'}&set(tags)):
                entity=self.k.entities.get(identity)
                if entity and (entity.types.get('person') or not entity.types):
                    self.current_actor=identity
                    return

    def _sports_ledger(self,row,frames,evidence):
        """Compile scoring events into team quantities and scorer relations."""
        forms=[x[0] for x in row.tokens]
        # Establish membership from "X plays for Team". This state is useful
        # beyond sport (employment, clubs, political groups).
        _for_at=next((i for i,f in enumerate(forms) if _role(f)=='purpose'),None)
        if _for_at is not None and any(_form_tags(f)&{'verb_like'} for f in forms):
            split=_for_at
            team=next((self._entity(form) for form,tags in row.tokens[split+1:]
                       if self._entity(form) and 'proper' in tags),None)
            actor=self._subject(row,frames) or self.current_actor
            if actor and team:
                self.k.add_state('member_of',actor,team,time=row.time,
                    epistemic=Epistemic.REPORTED,evidence=(evidence,))
                self.focal_team=team

        occurrences=[i for i,x in enumerate(forms) if _form_tags(x)&{'tally'}]
        _head_at=next((i for i,x in enumerate(forms)
                       if _form_tags(x)&{'motion','travel'}
                       and any(_form_tags(f)&{'goal','objective'} for f in forms)),None)
        if not self.imagined_scope and _head_at is not None:
            occurrences.append(_head_at)
        for index in sorted(set(occurrences)):
            predicate=forms[index]
            actor=None
            # Prefer the native frame at this exact clause/time; otherwise a
            # local named subject before the score verb.
            candidates=[x for x in self.k.frames.values() if x.time==row.time and
                        x.phase in {'actual','completed','result'} and
                        self._predicate_roots(x.predicate)&self._predicate_roots(predicate)]
            for candidate in candidates:
                actor=dict(candidate.roles).get('subject') or dict(candidate.roles).get('agent')
                if actor: actor=self._resolved(actor); break
            def _boundary(i):
                _t=set(row.tokens[i][1])|_form_tags(forms[i])
                return bool(_t&{'conj','comma','clause_link'} or _role(forms[i]) in ('after','before'))
            local_start=max([i+1 for i in range(index)
                             if _boundary(i)],default=0)
            named=[]
            for form,tags in row.tokens[local_start:index]:
                if 'proper' not in tags: continue
                _ft=_form_tags(form)
                if _role(form) or _ft&{'clause_link','ordinal','latest','end','skip'}:
                    continue
                identity=self._entity(form)
                if identity is None:
                    identity=self.k.new_entity(form,('person',),(evidence,))
                named.append(identity)
            if named: actor=named[-1]
            if actor is None: actor=self.current_actor

            boundary=next((i for i in range(index+1,len(forms))
                           if _boundary(i)),len(forms))
            team=None
            _for2=next((i for i in range(index+1,boundary) if _role(forms[i])=='purpose'),None)
            if _for2 is not None:
                f=_for2
                team=next((self._entity(form) for form,tags in row.tokens[f+1:boundary]
                           if 'proper' in tags and self._entity(form)),None)
            if team is None:
                known=[self._resolved(x.value) for x in self.k.states
                       if x.relation=='member_of' and self._resolved(x.subject)==actor]
                team=known[-1] if known else next((self._entity(form)
                    for form,tags in row.tokens if 'proper' in tags and self._entity(form)
                    and self._entity(form)!=actor and
                    {'collective'}&set(self.k.entities.get(self._entity(form),
                                                type('E',(),{'types':{}})()).types)),None)
            if team is None: team=self.focal_team
            if actor is None or team is None: continue
            self.focal_team=self.focal_team or team
            if not any(x.relation=='scored_for' and x.subject==actor and x.value==team and
                       x.start==row.time for x in self.k.states):
                self.k.add_state('scored_for',actor,team,time=row.time,
                    epistemic=Epistemic.REPORTED,evidence=(evidence,))
                self.k.add_quantity(team,'score',1.,operation='add',time=row.time,
                                    evidence=(evidence,))

    def _surface_frames(self,row,evidence):
        """Recover typed operations omitted by the stricter world parser."""
        if self.current_actor is None: return ()
        semantic={'motion','travel','transfer','communication','perceive','goal',
                  'objective','own','own_state','acquire','receive','take','give',
                  'cause','remain','stable','verb_like','predicates'}
        existing=list(self._frames(row)); out=list(existing)
        for index,(form,tags) in enumerate(row.tokens):
            follows_purpose=(index>0 and bool(_form_tags(row.tokens[index-1][0])&{'goal_link'}))
            if not (semantic&set(tags) or follows_purpose or
                    self._mental(form) or self._reaction(form)): continue
            _ft=_form_tags(form)
            if _ft&{'cop'} or {'aux','own_state'}<=_ft or _form_tags(form)&{'goal_link'} or _role(form)=='instrument': continue
            predicate=('quit' if _ft&{'give','pass'}
                       and index+1<len(row.tokens)
                       and _form_tags(row.tokens[index+1][0])&{'verb_particle','direction'} else form)
            if any(self.lexemes(frame.predicate)&self.lexemes(predicate) for frame in existing):
                continue
            roles={'subject':self.current_actor}
            for next_form,next_tags in row.tokens[index+1:index+6]:
                identity=self._entity(next_form)
                if identity and identity!=self.current_actor:
                    roles['object']=identity; break
            frame=self.k.add_frame(predicate,roles,time=row.time,phase='actual',
                modality=Epistemic.REPORTED,confidence=row.confidence,
                evidence=(evidence,))
            out.append(frame)
        # English often packages an activity as HAVE + nominal ("had a
        # picnic", "had lunch").  Preserve the nominal as the operation when
        # it introduces a purpose or bounded activity; possession is still
        # represented independently by the language adapter.
        forms=[x[0] for x in row.tokens]
        for index,form in enumerate(forms[:-1]):
            if not {'aux','own_state'}<=_form_tags(form): continue
            noun_index=next((i for i in range(index+1,min(len(forms),index+5))
                             if not _form_tags(forms[i])&{'definite','indefinite','drop','poss_ref'}),None)
            if noun_index is None: continue
            predicate=forms[noun_index]
            bounded=(any(_form_tags(f)&{'goal_link'} for f in forms[noun_index+1:])
                     or bool(_form_tags(predicate)&{'food','thing','activity_noun','remain'}))
            if not bounded or any(self.lexemes(x.predicate)&self.lexemes(predicate)
                                  for x in out):
                continue
            out.append(self.k.add_frame(predicate,{'subject':self.current_actor},
                time=row.time,phase='actual',modality=Epistemic.REPORTED,
                confidence=row.confidence,evidence=(evidence,)))
        return tuple(out)

    def _state_frames(self,row,frames,evidence):
        """Promote predicative properties to temporally scoped frames.

        The event adapter is intentionally conservative and often preserves
        ``Mia was late`` only as an ordered partial observation.  A child does
        not discard the property merely because it is expressed by a copula;
        it becomes a state of the same situation model and can participate in
        goals and explanations.
        """
        forms=[x[0] for x in row.tokens]
        cop=next((i for i,(form,tags) in enumerate(row.tokens)
                  if 'cop' in set(tags) or _form_tags(form)&{'cop'}),None)
        if cop is None: return tuple(frames)
        subject=self._subject(row,frames) or self.current_actor
        if subject is None: return tuple(frames)
        candidates=[]
        for form,tags in row.tokens[cop+1:]:
            kinds=set(tags)
            if 'comma' in kinds or _form_tags(form)&{'definite','indefinite','drop','skip','goal_link'} or _role(form)=='purpose': continue
            if kinds&{'attribute','temperature','emotion','condition'} or self._reaction(form):
                candidates.append(form)
        out=list(frames)
        for predicate in candidates[:2]:
            if any(frame.time==row.time and
                   self.lexemes(frame.predicate)&self.lexemes(predicate)
                   for frame in out):
                continue
            future=bool({'future','modal','otherwise'}&set(row.concepts))
            negative=bool(self.negative&set(row.concepts))
            out.append(self.k.add_frame(predicate,{'subject':subject},time=row.time,
                phase='hypothetical' if future else 'actual',
                modality=Epistemic.PREDICTED if future else Epistemic.REPORTED,
                polarity=-1 if negative else 1,confidence=row.confidence,
                evidence=(evidence,)))
        return tuple(out)

    def _spatial(self,row,evidence):
        """Ground local prepositional topology without flattening it to text."""
        tokens=row.tokens
        for index,(marker,tags) in enumerate(tokens):
            if _role(marker) not in ('location','target') or not (
                    'locative' in set(tags) or _form_tags(marker)&{'locative','inside','on_top'}):
                continue
            subjects=[]
            for form,subject_tags in reversed(tokens[:index]):
                if not ({'person','animate','proper','person_ref','subject_ref'}&
                        set(subject_tags)):
                    continue
                identity=self._entity(form)
                if identity:
                    subjects.append(identity); break
                if 'subject_ref' in subject_tags and self.current_actor is not None:
                    subjects.append(self.current_actor); break
            if not subjects: continue
            phrase=[]; target_types=set()
            for form,next_tags in tokens[index+1:index+5]:
                if _form_tags(form)&{'definite','indefinite','drop'} or _role(form)=='possessor': continue
                _bt=set(next_tags)|_form_tags(form)
                if _bt&{'comma','conj','clause_link'} or _role(form) in ('target','purpose'): break
                if {'verb_like','predicates','motion','travel','communication'}&set(next_tags):
                    break
                phrase.append(form)
                target_types.update(set(next_tags)&{'place','thing','location_ref'})
            if not phrase: continue
            label=' '.join(phrase[-2:])
            candidates=self.k.candidates(label)
            target=(candidates[0][0] if candidates else
                    self.k.new_entity(label,target_types or {'thing'},(evidence,)))
            relation='support' if _form_tags(marker)&{'on_top'} else 'location'
            subject=subjects[0]
            if any(x.relation==relation and x.subject==subject and x.value==target and
                   x.start==row.time for x in self.k.states):
                continue
            self.k.add_state(relation,subject,target,time=row.time,
                             epistemic=Epistemic.REPORTED,
                             confidence=row.confidence,evidence=(evidence,))

    def _numeric(self,row,frames,evidence):
        forms=[x[0] for x in row.tokens]
        spans=number_spans(forms)
        if not spans: return
        subject=self.current_actor or self._subject(row,frames)
        if sum(1 for f in forms if _role(f)=='agent')>=2 and len(spans)>=3:
            amount=1.
            for _,_,value in spans[:3]: amount*=value
            container=next((self._entity(form) for form in forms
                            if self._entity(form) and _form_tags(form)&{'container','place'}),None)
            if container:
                quantity,transition=self.k.add_quantity(
                    container,'capacity',amount,unit='cubic',operation='set',
                    time=row.time,evidence=(evidence,))
                self.k.add_frame('measure',{'subject':container},time=row.time,
                    phase='actual',modality=Epistemic.REPORTED,evidence=(evidence,),
                    parent=transition.identity)
                if self.pending_capacity_removal:
                    self.k.add_quantity(container,'capacity',self.pending_capacity_removal,
                        unit='cubic',operation='remove',time=row.time,evidence=(evidence,))
                    self.pending_capacity_removal=0.
                return
        entries=[]; consumed=set()
        for index,(start,end,value) in enumerate(spans):
            following=forms[end:end+2]
            _money=[x for x in following if _form_tags(x)&{'currency'}]
            _minor=_lexicon().data.get('currency_minor','')
            _major=[x for x in _money if _lexicon().lemma.get(x,x)!=_minor]
            _major_unit=_lexicon().data.get('currency_major','money')
            if _major:
                amount=value
                if index+1<len(spans):
                    a,b,cents=spans[index+1]
                    if a-end<=4 and any(_form_tags(x)&{'currency'} for x in forms[b:b+2]):
                        amount+=cents/100.; consumed.add(index+1)
                entries.append((start,end,amount,'money',_major_unit))
            elif _money:
                if index not in consumed: entries.append((start,end,value/100.,'money',_major_unit))
            else:
                entries.append((start,end,value,'count','count'))
        for start,end,amount,dimension,unit in entries:
            boundaries=[i for i in range(start)
                        if set(row.tokens[i][1])&{'comma','conj','clause_link'}]
            left=(boundaries[-1]+1) if boundaries else 0
            local=set(forms[left:end+2])
            operation='set'; owner=subject
            if any(_form_tags(f)&{'acquire','receive','take','another'} for f in local):
                operation='add'
            if any(_form_tags(f)&{'loss','consume','transfer'} for f in local):
                operation='remove'
            if any(_form_tags(f)&{'price'} for f in local):
                dimension='price'; operation='set'
                nouns=[form for form,tags in row.tokens[left:start]
                       if {'thing','object'}&set(tags)]
                if nouns:
                    owner=self._entity(nouns[-1]) or owner
            if any(_form_tags(f)&{'guess'} for f in local):
                dimension='guess'; operation='set'; owner=self.current_actor or owner
            head_form=next((form for form,_ in row.tokens[end:end+3]
                            if not _form_tags(form)&{'definite','indefinite','drop','conj'}
                            and _role(form)!='possessor'),None)
            if head_form and _form_tags(head_form)&{'person'}:
                dimension='population'; operation='set'
                label=' '.join((forms[start],head_form))
                candidates=self.k.candidates(label)
                owner=(candidates[0][0] if candidates else self.k.new_entity(
                    label,('collective','person'),(evidence,)))
            if dimension=='count':
                head=next(((form,tags) for form,tags in row.tokens[end:end+3]
                           if not _form_tags(form)&{'definite','indefinite','drop','conj'}
                           and _role(form)!='possessor'),None)
                if head:
                    form,tags=head; label=' '.join((forms[start],form))
                    candidates=self.k.candidates(label)
                    owner=(candidates[0][0] if candidates else self.k.new_entity(
                        label,set(tags)&{'person','animate','thing','place'}|{'collective'},
                        (evidence,)))
            if owner is None: continue
            quantity,transition=self.k.add_quantity(
                owner,dimension,amount,unit=unit,operation=operation,
                time=row.time,evidence=(evidence,))
            if dimension=='count' and not any(
                    x.predicate=='count' and dict(x.roles).get('subject')==owner and
                    x.time==row.time for x in self.k.frames.values()):
                self.k.add_frame('count',{'subject':owner},time=row.time,
                    phase='actual',modality=Epistemic.REPORTED,
                    confidence=row.confidence,evidence=(evidence,),
                    parent=transition.identity)
            if dimension=='population' and any(_form_tags(f)&{'take','receive','acquire'} for f in forms) and any(
                    f in _lexicon().data.get('nominal_quantities',()) or _form_tags(f)&{'food'}
                    for f in forms):
                capacities=[x for x in self.k.quantities
                            if x.dimension=='capacity' and x.active(row.time)]
                if capacities:
                    target=max(capacities,key=lambda x:x.start)
                    self.k.add_quantity(target.subject,'capacity',amount,unit=target.unit,
                        operation='remove',time=row.time,evidence=(evidence,))
                else:
                    self.pending_capacity_removal+=amount

    def _link(self,cause,effect,kind,evidence,direction=1,confidence=.85):
        if cause.identity==effect.identity: return
        if any(x.cause==cause.identity and x.effect==effect.identity and x.kind==kind
               for x in self.k.causes.values()):
            return
        self.k.add_cause(cause.identity,effect.identity,kind=kind,direction=direction,
                         confidence=confidence,evidence=(evidence,))

    def _within_clause_cause(self,row,frames,evidence):
        positioned=sorted(((self._position(x.predicate,row),x) for x in frames
                           if self._position(x.predicate,row) is not None),key=lambda x:x[0])
        forms=[x[0] for x in row.tokens]
        for split in (i for i,f in enumerate(forms) if _form_tags(f)&{'is_reason'}):
            effects=[x for pos,x in positioned if pos<split]
            causes=[x for pos,x in positioned if pos>split]
            for cause in causes:
                for effect in effects:
                    self._link(cause,effect,'physical',evidence)
        for split in (i for i,f in enumerate(forms) if _form_tags(f)&{'is_consequence'}):
            causes=[x for pos,x in positioned if pos<split]
            effects=[x for pos,x in positioned if pos>split]
            # A consequence marker with no following event is not a cause.
            for cause in causes:
                for effect in effects:
                    self._link(cause,effect,'result',evidence)
        for index,(form,tags) in enumerate(row.tokens):
            if _role(form) not in ('purpose','target') or 'purpose' not in tags: continue
            actions=[x for pos,x in positioned if pos<index]
            goals=[x for pos,x in positioned if pos>index]
            if _role(form)=='purpose':
                for cause in goals:
                    for effect in actions[-1:]:
                        self._link(cause,effect,'evidence',evidence,confidence=.8)
                continue
            for goal in goals:
                roles=dict(goal.roles); owner=roles.get('subject')
                if owner:
                    try:
                        native=self.k.add_goal(owner,(('frame',goal.identity,goal.predicate),),
                            confidence=goal.confidence,evidence=(evidence,))
                    except ValueError:
                        continue
                    for action in actions[-1:]:
                        # Goals explain actions; actions may subsequently
                        # produce goals, but reversing these two dependencies
                        # makes "why" questions causally incoherent.
                        self._link(goal,action,'motivate',evidence,confidence=.7)

    def _goal_actions(self,rows):
        """Connect explicit preparation/practice to an earlier active goal."""
        frames=sorted(self.k.frames.values(),key=lambda x:(x.episode,x.time))
        goals=[(goal,self.k.frames.get(next((c[1] for c in goal.constraints
                                             if c and c[0]=='frame'),'')))
               for goal in self.k.goals.values()]
        for goal,target in goals:
            if target is None: continue
            owner=self._resolved(goal.owner)
            for action in frames:
                if action.time<=target.time or action.time-target.time>12: continue
                if not any(_form_tags(x)&{'preparation','move_item','locate','goal'}
                           for x in self.lexemes(action.predicate)): continue
                participants=set().union(*(self._identity_options(x)
                                           for x in dict(action.roles).values()))
                if not (self._identity_options(owner)&participants): continue
                if any(x.cause==target.identity and x.effect==action.identity
                       for x in self.k.causes.values()): continue
                evidence=(action.evidence[0] if action.evidence else
                          Evidence('goal-action','goal_motivation',.72))
                self._link(target,action,'motivate',evidence,confidence=.78)

    def _desire_goals(self,rows):
        """Turn experiential preference language into explicit active goals."""
        # Want/plan/hope are already compiled by explicit purpose syntax.
        # This pass fills the experiential preference gap only; reprocessing
        # every mental verb would duplicate and cross-link unrelated goals.
        for row in rows:
            frames=self._frames(row)
            positioned=sorted(((self._position(x.predicate,row),x) for x in frames
                               if self._position(x.predicate,row) is not None),
                              key=lambda x:x[0])
            desires=[(pos,x) for pos,x in positioned
                     if any(_form_tags(w)&{'preference'} for w in self.lexemes(x.predicate))]
            for position,mental in desires:
                owner=dict(mental.roles).get('subject')
                if owner is None: continue
                targets=[x for pos,x in positioned if pos>position and x.identity!=mental.identity]
                for target in targets[:1]:
                    owner=dict(target.roles).get('subject',owner)
                    exists=any(g.owner==owner and
                               ('frame',target.identity,target.predicate) in g.constraints
                               for g in self.k.goals.values())
                    if not exists:
                        evidence=(target.evidence or mental.evidence)
                        self.k.add_goal(owner,(('frame',target.identity,target.predicate),),
                                        confidence=min(mental.confidence,target.confidence),
                                        evidence=evidence)

    @staticmethod
    def _participants(frame):
        return set(dict(frame.roles).values())

    def _cross_clause_causes(self,rows):
        """Bind explicit response and demonstrative consequences across clauses."""
        indexed=[(row,self._frames(row)) for row in rows]
        for index,(row,current) in enumerate(indexed):
            if not current: continue
            concepts=set(row.concepts); forms={x[0] for x in row.tokens}
            effects=[x for x in current if self._reaction(x.predicate) or
                     any(self._reaction(w) for w in self.lexemes(x.predicate))]
            explicit=bool((concepts|forms)&{'cause','is_reason','is_consequence'}
                          or any(_form_tags(f)&{'cause','is_consequence','demonstrative'}
                                 for f in forms))
            response_cue=explicit or any(_form_tags(f)&{'affect'} or _role(f)=='purpose'
                                         for f in forms)
            if not effects or not index: continue
            prior=[]
            for _,frames in indexed[max(0,index-2):index]:
                prior.extend(x for x in frames
                             if x.phase in {'actual','completed','result','prevented'})
            for effect in effects:
                effect_people=self._participants(effect)
                ranked=sorted(prior,key=lambda x:(
                    bool(effect_people&self._participants(x)),x.time),reverse=True)
                if not ranked: continue
                if explicit:
                    # Demonstratives such as "This made Ana nervous" point to
                    # the immediately preceding situation, which may be a
                    # crowd or quantity and need not share Ana as a role.
                    best_time=max(x.time for x in prior)
                    viable=[x for x in prior if x.time==best_time]
                else:
                    best_shared=bool(effect_people&self._participants(ranked[0]))
                    best_time=ranked[0].time
                    viable=[x for x in ranked if x.time==best_time and
                            (not best_shared or effect_people&self._participants(x))]
                if response_cue or best_shared:
                    evidence=Evidence(row.source,'response_schema',.9 if explicit else .7)
                    for cause in viable:
                        self._link(cause,effect,'physical' if explicit else 'evidence',
                                   evidence,confidence=(.9 if explicit else .7)/len(viable))

        # Affect can motivate a following decision or abandonment, but only
        # when the participant and local event boundary agree.  This captures
        # reasoned action (sad -> quit) without turning ordinary adjacency into
        # a generic causal rule.
        for (prior_row,prior_frames),(row,current) in zip(indexed,indexed[1:]):
            if row.time-prior_row.time!=1: continue
            affects=[x for x in prior_frames if
                     self._reaction(x.predicate) or
                     any(self._reaction(w) for w in self.lexemes(x.predicate))]
            actions=[x for x in current if
                     any(_form_tags(w)&{'aspectual','motion','goal'}|{'aspect:cessation'}
                         for w in self.lexemes(x.predicate))]
            for affect in affects:
                for action in actions:
                    shared=self._participants(affect)&self._participants(action)
                    if shared:
                        evidence=Evidence(row.source,'affect_motivation',.82)
                        self._link(affect,action,'motivate',evidence,confidence=.82)

    def _avoidance_causes(self,rows):
        """Represent projected bad outcomes as motives for preventative acts."""
        indexed=[(row,self._frames(row)) for row in rows]
        for index,(row,current) in enumerate(indexed):
            forms={x[0] for x in row.tokens}
            if not any(_form_tags(f)&{'alternative'} for f in forms) or not current or not index: continue
            risks=[x for x in current if x.phase in {'hypothetical','intended'}]
            prior=[x for _,frames in indexed[max(0,index-2):index] for x in frames
                   if x.phase in {'actual','intended','attempted'}]
            actions=[x for x in prior if any(_form_tags(w)&{'motion','travel','goal'}
                                             for w in self.lexemes(x.predicate))]
            for risk in risks:
                for action in actions[-1:]:
                    evidence=Evidence(row.source,'avoidance_goal',.86)
                    self._link(risk,action,'motivate',evidence,confidence=.86)
                    # Time pressure is an executable consequence of acting to
                    # avoid lateness, not a synonym lookup.  Retain it as an
                    # inferred frame so later language can name the situation
                    # ("hurry", "rush") without rewriting the observed act.
                    if any(_form_tags(w)&{'attribute'} for w in self.lexemes(risk.predicate)):
                        roles=dict(action.roles)
                        urgency=self.k.add_frame('hurry',roles,time=action.time,
                            phase=action.phase,modality=Epistemic.INFERRED,
                            confidence=min(.78,action.confidence*risk.confidence),
                            evidence=(evidence,),parent=action.identity)
                        self._link(risk,urgency,'motivate',evidence,confidence=.86)

    def _goal_outcomes(self,rows):
        frames=sorted(self.k.frames.values(),key=lambda x:(x.episode,x.time))
        for goal in tuple(self.k.goals.values()):
            constraints=goal.constraints
            target=next((x for x in constraints if x and x[0]=='frame'),None)
            if not target or len(target)<3: continue
            _,planned,predicate=target
            plan=self.k.frames.get(planned)
            if plan is None: continue
            plan_roles=dict(plan.roles)
            for outcome in frames:
                if outcome.time<=plan.time or outcome.phase not in {'actual','completed','result'}:
                    continue
                if not any(name==predicate and mass>=.5
                           for name,mass in self.k.operator_meanings(outcome.predicate)):
                    continue
                shared=set(plan_roles.values())&set(dict(outcome.roles).values())
                if not shared: continue
                self.k.goals[goal.identity]=replace(goal,status='achieved',
                    evidence=(*goal.evidence,*outcome.evidence))
                evidence=outcome.evidence[0] if outcome.evidence else None
                if evidence: self._link(plan,outcome,'result',evidence,confidence=.9)
                break

    def _analogical_reenactments(self,rows):
        """Link an imagined relational pattern to its later enactment.

        The match ignores actor identity but requires the same operation plus
        a shared non-agent role (or an explicit LIKE comparison). This is the
        native operation behind learning a move from demonstration, rehearsal
        or a dream; lexical co-occurrence alone is insufficient.
        """
        frames=sorted(self.k.frames.values(),key=lambda x:(x.time,x.identity))
        imagined=[x for x in frames if x.phase=='hypothetical' or
                  x.modality==Epistemic.COUNTERFACTUAL]
        actual=[x for x in frames if x.phase in {'actual','completed','result'}]
        for source in imagined:
            source_roles=dict(source.roles)
            for target in actual:
                if target.time<=source.time: continue
                if not (self._predicate_roots(source.predicate)&
                        self._predicate_roots(target.predicate)):
                    continue
                target_roles=dict(target.roles)
                shared=False
                for role in set(source_roles)&set(target_roles)-{'subject','agent','owner'}:
                    a=self._identity_options(source_roles[role])
                    b=self._identity_options(target_roles[role])
                    if a&b or self._identity_words(source_roles[role])&self._identity_words(
                            target_roles[role]):
                        shared=True; break
                partial=next((r for r in rows if r.time==target.time),None)
                explicit=bool(partial and any(_form_tags(x[0])&{'preference'}
                                              for x in partial.tokens))
                if not (shared or explicit): continue
                evidence=Evidence(target.evidence[0].source if target.evidence else
                                  'analogy','relational_transfer',.88,
                                  (source.identity,target.identity))
                self._link(source,target,'enable',evidence,confidence=.88)
                # A reenacted operation followed by an explicit completion
                # involving the same actor is a supported outcome, not mere
                # adjacency. This closes the executable analogy -> action ->
                # result chain used by causal queries.
                actor=target_roles.get('subject') or target_roles.get('agent')
                for outcome in actual:
                    if not 0<outcome.time-target.time<=2: continue
                    if not any(_form_tags(w)&{'tally','acquire','aspectual'}
                               for w in self.lexemes(outcome.predicate)):
                        continue
                    if actor and actor not in dict(outcome.roles).values(): continue
                    self._link(target,outcome,'result',evidence,confidence=.9)
                break

    def compile(self,partials,source):
        rows=sorted(tuple(partials),key=lambda x:x.time)
        if not rows: return
        first=Evidence(rows[0].source,'event_boundary',rows[0].confidence)
        if not any(x.episode==rows[0].episode and x.kind=='start' for x in self.k.boundaries):
            self.k.add_boundary('start',('discourse',),time=rows[0].time,evidence=(first,))
        for row in rows:
            evidence=Evidence(row.source,'structured_clause',row.confidence)
            self._update_actor(row)
            self._typed_ontology(row,evidence)
            frames=self._surface_frames(row,evidence)
            frames=self._state_frames(row,frames,evidence)
            forms=[x[0] for x in row.tokens]
            if self.imagined_scope and any(_form_tags(f)&{'skip','end','latest','time_hint'}
                                           for f in forms[:3]):
                self.imagined_scope=False
            begins_imagining=any(_form_tags(f)&{'imagining'} for f in forms)
            for frame in frames:
                phase,modality,polarity=self._phase(frame,row)
                if self.imagined_scope and not self._mental(frame.predicate):
                    phase,modality='hypothetical',Epistemic.COUNTERFACTUAL
                if (phase,modality,polarity)!=(frame.phase,frame.modality,frame.polarity):
                    frame=replace(frame,phase=phase,modality=modality,polarity=polarity)
                    self.k.frames[frame.identity]=frame
                self._learn_roles(frame,source)
            if begins_imagining:
                self.imagined_scope=True
            concepts=set(row.concepts)
            if concepts&self.goal_cues:
                self.k.add_boundary('goal',tuple(sorted(concepts&self.goal_cues)),
                                    time=row.time,evidence=(evidence,))
            if concepts&self.completion:
                self.k.add_boundary('outcome',tuple(sorted(concepts&self.completion)),
                                    time=row.time,evidence=(evidence,))
            if concepts&{'location_ref','destination','origin'}:
                self.k.add_boundary('setting',tuple(sorted(
                    concepts&{'location_ref','destination','origin'})),
                    time=row.time,confidence=.65,evidence=(evidence,))
            self._collection(row,frames,evidence)
            self._spatial(row,evidence)
            frames=self._setting_scope(row,frames,evidence)
            self._sports_ledger(row,frames,evidence)
            self._numeric(row,frames,evidence)
            self._within_clause_cause(row,frames,evidence)
            self._conditionals(row,frames,evidence)
        last=Evidence(rows[-1].source,'event_boundary',rows[-1].confidence)
        self.k.add_boundary('end',('discourse',),time=rows[-1].time,evidence=(last,))
        self._cross_clause_causes(rows)
        self._avoidance_causes(rows)
        self._desire_goals(rows)
        self._goal_actions(rows)
        self._goal_outcomes(rows)
        self._analogical_reenactments(rows)
