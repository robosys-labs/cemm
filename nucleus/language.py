"""A deliberately small compositional adapter. No document-specific rules.
The grammar recognizes a bounded fragment; gaps are retained and replayable.
"""
from copy import deepcopy
import re
from .model import Atom, Form, Ref, Var, Number, atom, encode
from .world import World, Gap
from .decoding_trace import traced, source_tokens
from .reading_replay_dependencies import nominal_reader

ARTICLE={'a','an','the'}
QUESTION_WORDS={'who','whom','whose','what','which','where','when','why','how'}
DETERMINERS=ARTICLE|{'my','your','his','her','its','our','their','this','that','these','those'}
# Prepositions that can introduce a location/place adjunct. The operand's
# independently supported type still decides; this is not a role assertion.
PLACE_MARKERS={'from','in','on','at','into','to','toward','towards','away-from'}
BE={'is','are','was','were','be','am'}
HAVE={'have','has','had'}
AUX={'do','does','did'}
PRONOUN={'i','you','he','she','it','they','him','her','them','me'}
FUNCTION_WORDS=ARTICLE|{'and','or','if','unless','until','while','because','although','though','which','who','that','to','of','in','on','at','by','for','with','from','than','as','between','into','through','via','toward','towards','away-from','another','same','nothing','nobody','no-one','none','every','each','all','some','no'}


def alternate_frames(seed,surface,primary):
    """Lexical membership proposes native frames. A frame synonym does not
    automatically inherit every valency of every other surface word."""
    table=seed.get('surface_alternatives')
    return tuple(table.get(surface,())) if table is not None else tuple(seed.get('frame_alternatives',{}).get(primary,()))


def word_candidates(world,surface):
    # Surface decomposition proposes related meanings, never equivalence.
    result=[]
    for prefix,relation in world.seed.get('word_parts',{}).items():
        if surface.startswith(prefix) and surface[len(prefix):] in world.forms:
            base=surface[len(prefix):];frame=world.forms[base]
            # This hypothesis API proposes a bare frame. A learned
            # composition must not lose its parameters and nested scopes by
            # being reduced to that frame during morphological guessing.
            if base in world.seed.get('predicate_expressions',{}):continue
            result.append({'surface':base,'frame':frame,'parts':[prefix,base],
                           'relation':relation,'evidence':'known_word_part','status':'hypothesis'})
    return result


def lexical_candidates(world,surface,roles):
    from .grounding import constraints
    out=[]
    for candidate in word_candidates(world,surface):
        frame=candidate['frame']; spec=world.seed['frames'][frame]
        compatible=set(roles)==set(spec['roles']) and constraints(world,atom(frame,**roles))
        out.append({**candidate,'compatible_roles':compatible,
                    'candidate_meaning':encode(atom(frame,**roles)) if compatible else None})
    return out


OPEN_PREDICATES={'unresolved_action','unresolved_fragment','unresolved_property','unresolved_nominal'}


def unresolved(node):
    from .grounding import atoms
    return any(a.predicate in OPEN_PREDICATES for a in atoms(node))


NOMINAL_ES_ENDINGS=('ses','xes','zes','ches','shes')
# A failed what+BE classification may fall through to a bounded open-clause
# reading. Each cut forks a world, so the frontier is explicit and small.
COPULAR_FALLBACK_CUTS=6


def source_query_context(g,text,error):
    """Recognize an explicit deictic source envelope after a failed query.

    This is English surface adaptation, not a new query/proof operator. It
    can never select a different collection, repair an ambiguous reference,
    or erase a concrete location/condition. The caller retries the ordinary
    constructor with the original body tokens and preserves the exact span.
    """
    from .decoding_trace import unowned_quotation
    if error.detail.get('resolution_status')=='ambiguous' or 'ambiguous' in str(error):return None
    words=g.tokens(text);low=[w.lower() for w in words]
    if not low or low[0] not in {'what','who','where','when','why','how'}|BE|AUX|set(g.w.seed['modal_forms']):return None
    if len(words)>80 or unowned_quotation(words):return None
    if low[-2:-1]!=['this'] or low[-1] not in {'passage','excerpt','text','description','document','example','source'}:return None
    if low[-4:-2]==['according','to']:cut=len(words)-4
    elif low[-3:-2]==['in'] and low[-1] in {'passage','excerpt','description','example'}:cut=len(words)-3
    else:return None
    if cut<3:return None
    if words[cut-1]==',':cut-=1
    if cut<3:return None
    return {'kind':'selected_reading_source','surface':text[words[cut].start:words[-1].end],
            'span':[words[cut].start,words[-1].end],'body_tokens':cut,
            'scope_basis':'explicit_deictic_source_in_selected_collection'}


class Grounder:
    def __init__(self, world, *, accommodate_named=False):self.w=world;self.accommodate_named=accommodate_named
    def tokens(self,text):
        contractions={"isn't":"is not","aren't":"are not","wasn't":"was not","weren't":"were not","didn't":"did not","doesn't":"does not","don't":"do not","can't":"can not","cannot":"can not","couldn't":"could not","won't":"will not","wouldn't":"would not","shouldn't":"should not","mustn't":"must not","hasn't":"has not","haven't":"have not","hadn't":"had not","i'm":"I am","i've":"I have","i'll":"I will","you're":"you are","you've":"you have","we're":"we are","they're":"they are"}
        return source_tokens(text,{**contractions,**self.w.seed.get('contractions',{})})
    def singular(self,w):
        if w in self.w.seed['plurals']:return self.w.seed['plurals'][w]
        if w in self.w.seed['kinds']:return w
        # Productive -es is licensed only by an already registered whole
        # head. Do not invent a singular concept by suffix stripping.
        if w.endswith(NOMINAL_ES_ENDINGS):
            if w[:-2] in self.w.seed['kinds']:return w[:-2]
            # Reuse the same native kind evidence as nominal_head. A kind
            # learned from earlier prose is no less available than a seed
            # kind, but an exact label or two possible heads must not merge.
            edges=self.w.kind_edges()
            if Ref(w[:-2],'kind') in edges:
                if Ref(w,'kind') in edges or Ref(w[:-1],'kind') in edges:return w
                return w[:-2]
        return w[:-1] if w.endswith('s') and len(w)>3 and not w.endswith(('ss','us','is')) else w
    def nominal_head(self,w,*,singular_marked=False):
        # A definitional introduction can deliberately establish a new label.
        # Ordinary operands use graded lexical access, including unfamiliar
        # inflections and spelling variants; no permanent alias is installed.
        if singular_marked and not getattr(self.w,'inquiry_scope',False):return w
        from .lexical_reconciliation import select_form
        candidate=select_form(self.w,w,category='kind')
        return candidate['target'] if candidate is not None else w
    def graded_action_boundary(self,word):
        """Expose lexical candidates before committing a predicate boundary.

        This is only a construction proposal. The ordinary transactional
        predicate constructor still checks roles, retains competing meanings
        and records whichever approximate interpretation is actually used.
        """
        word=str(word).lower()
        if word in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN:return False
        from .lexical_reconciliation import rank_forms,MIN_SCORE
        return any(row['score'] >= (MIN_SCORE-.05 if row['basis'].startswith('owned_encounter:') else MIN_SCORE)
                   for row in rank_forms(self.w,word,category='action'))
    def nominal_label(self,words,*,singular_marked=False):
        """Morphology acts on the attested whole concept, not just its head."""
        exact=' '.join(words)
        if len(words)==1:return self.nominal_head(words[0],singular_marked=singular_marked)
        if singular_marked and not getattr(self.w,'inquiry_scope',False):return exact
        from .lexical_reconciliation import select_form
        selected=select_form(self.w,exact,category='kind')
        if selected is not None:return selected['target']
        head=self.singular(words[-1])
        if head!=words[-1]:
            from .concepts import attestation
            edges=self.w.kind_edges()
            def known(label):
                return label in self.w.seed['kinds'] or Ref(label,'kind') in edges or (not self.w.chronological and attestation(self.w,Ref(label,'kind')))
            candidate=' '.join([*words[:-1],head])
            if exact in self.w.seed['kinds'] or Ref(exact,'kind') in edges or self.w.candidates(exact):return exact
            # An independently attested whole singular can stabilize later
            # references without rewriting an earlier opaque plural root.
            # Earlier uses are reconsidered only through the guarded native
            # inflection queue, never by a global alias substitution.
            if not self.w.chronological:
                from .concepts import attested_nominal_inflections
                if attested_nominal_inflections(self.w,Ref(exact,'kind'),exclude_source=self.w.input_id):return candidate
            if known(exact):return exact
            if known(candidate):return candidate
        return ' '.join([*words[:-1],self.nominal_head(words[-1])])
    def number(self,t):
        from .quantities import exact_number
        try:value=exact_number(t)
        except ValueError as exc:raise Gap(str(exc))
        if value is not None:return int(value) if value.denominator==1 else value
        return self.w.seed['numbers'].get(t)
    def participle_base(self,word):
        """Regular morphology proposes only an existing native verb sense."""
        word=word.lower();known=self.w.seed.get('gerunds',{}).get(word)
        if known:return known
        if not word.endswith('ing') or len(word)<5:return None
        stem=word[:-3];bases={stem,stem+'e'}
        if len(stem)>2 and stem[-1]==stem[-2]:bases.add(stem[:-1])
        candidates={base for base in bases if base in self.w.forms}
        if len(candidates)!=1:return None
        base=next(iter(candidates))
        if getattr(self.w,'active_reading',False):
            marker='morphology:participle:'+word
            if marker not in self.w.interpretation_refs:self.w.interpretation_refs.append(marker)
        declarations=getattr(self.w,'reading_action_declarations',{}).get(word,())
        # An independently declared whole surface owns its unresolved or
        # conflicting sense. An absent exact form is then not missing evidence.
        if word not in self.w.forms and any(row['positive'] for row in declarations):return None
        for row in declarations:
            if row['positive']:continue
            from .acquisition import definition_entries
            declaration={'surface':base,'known':row['known'],'infinitive':True,'exact':True,
                         'id':row['source'],'text':row['text'],'definition_object':row['definition_object'],'source_owned_expression':True}
            try:definition_entries(self.w.seed,{},declaration,property_lessons=getattr(self.w,'property_lessons',{}))
            except Gap as exc:
                # Reuse the compiler's full lexical contract comparison. A
                # denial of a different sense does not veto this base; an
                # unresolved RHS does not establish that distinction.
                if str(exc) in {'conflicting_lesson','conflicting_lexical_meaning','conflicting_action_domain',
                                'conflicting_operator_meaning','conflicting_valency_meaning','conflicting_expression_meaning'}:
                    known=self.w.seed.get('predicate_phrases',{}).get(row['known'],row['known'])
                    for surface in (row['known'],known):
                        marker=self.w.learned_forms.get(surface)
                        if marker and marker not in self.w.interpretation_refs:self.w.interpretation_refs.append(marker)
                    continue
            return None
        return base
    def participle_owns_predicate(self,word):
        """Whether an inflected surface already heads its predicate.

        Used only to keep an inversion from inserting a second auxiliary
        directly after a participle/completed form. This reads existing
        morphology evidence and records no interpretation: a candidate is
        not a lexical definition.
        """
        low=str(word).lower()
        if low in self.w.seed.get('gerunds',{}):return True
        for field in ('passive_forms','completed_forms','activity_participles'):
            if low in self.w.seed.get(field,()):return True
        if low.endswith('ing') and len(low)>=5:
            stem=low[:-3];bases={stem,stem+'e'}
            if len(stem)>2 and stem[-1]==stem[-2]:bases.add(stem[:-1])
            if len({base for base in bases if base in self.w.forms})==1:return True
        return False
    def inversion_options(self,rest,aux):
        """Place one auxiliary after a subject boundary, never after a
        participle that already owns the predicate.

        An ``-ing`` surface immediately after a determiner may be a gerund
        noun ("the building"), so it is not excluded merely by morphology.
        """
        options=[]
        for i in range(1,len(rest)):
            previous=rest[i-1]
            from .lexical_reconciliation import rank_labels
            epistemic=rank_labels(str(previous),self.w.seed.get('epistemic_adverbs',{}))
            if epistemic and i>1:
                # An epistemic modifier belongs with its following predicate.
                # A speculative inversion must not invent a longer noun by
                # absorbing it ("the panel likely"). An independently owned
                # whole nominal/name can still license that competing sense.
                from .concepts import attestation
                nominal=[str(word).lower() for word in rest[:i]]
                if nominal[:1] and nominal[0] in ARTICLE:nominal=nominal[1:]
                label=' '.join(nominal)
                if (label not in self.w.seed['kinds'] and not self.w.candidates(label)
                        and not attestation(self.w,Ref(label,'kind'))):continue
            if self.participle_owns_predicate(previous):
                gerund_noun=(str(previous).lower().endswith('ing') and i>=2
                             and rest[i-2].lower() in DETERMINERS)
                if not gerund_noun:continue
            options.append(rest[:i]+[aux]+rest[i:])
        return options
    @traced('category','tokens')
    def kind(self,tokens,*,allow_label=False):
        words=[w.lower() for w in tokens]; singular_marked=bool(words and words[0] in {'a','an'}); words=words[1:] if words and words[0] in ARTICLE else words
        # A classification wrapper denotes its operand, not a new kind.
        while len(words)>2 and words[:2] in (['type','of'],['kind','of'],['sort','of']):
            words=words[2:]; allow_label=True; singular_marked=bool(words and words[0] in {'a','an'})
            if words and words[0] in ARTICLE:words=words[1:]
        if words in (['this'],['that'],['these'],['those'],['another']):raise Gap('demonstrative_reference_unresolved')
        if words and words[0] in {'same','none','every','each','all','no','nothing','nobody','no-one','some'}:raise Gap('quantified_or_relative_nominal_unresolved')
        if not words or any(not all(part.isalpha() for part in x.split('-')) for x in words): raise Gap('invalid_kind')
        if words[-1] in ARTICLE|BE|HAVE|AUX|PRONOUN|{'not','to','which','who','that','if','because','before','after','although','unless'}:raise Gap('nominal_scope_unresolved:'+' '.join(words))
        if not allow_label and len(words)==1 and words[0] in self.w.forms and words[0] not in self.w.seed['kinds'] and words[0] not in self.w.learned_kinds:
            raise Gap('nominal_requires_unlicensed_sense:'+words[0])
        if len(words)>4:raise Gap('nominal_budget')
        if len(words)>1 and words[-1] in self.w.seed['modal_forms']:
            label=' '.join(words)
            if label not in self.w.seed['kinds'] and Ref(label,'kind') not in self.w.kind_edges():
                raise Gap('nominal_scope_unresolved:'+label)
        if 'of' in words:
            i=words.index('of')
            if i!=1 or len(words)!=3:raise Gap('nominal_relation_unresolved')
            label=self.nominal_head(words[0],singular_marked=singular_marked)+' of '+self.nominal_head(words[2])
            from .nominals import shape
            if not shape(self.w.seed,label):raise Gap('nominal_relation_unresolved')
            return label
        label=self.nominal_label(words,singular_marked=singular_marked)
        if len(words)>1 and label not in self.w.seed['kinds'] and Ref(label,'kind') not in self.w.kind_edges():
            from .nominals import shape
            # Unknown modifiers are allowed only around a grounded head, not
            # as a catch-all for unconsumed clauses or relational syntax.
            reserved=ARTICLE|BE|HAVE|AUX|PRONOUN|(set(self.w.forms)-set(self.w.seed['kinds']))|set(self.w.seed['modal_forms'])|{'and','or','which','who','that','to','in','of','for','by','with','without','because','from','at','than','as','if','used','means','between','into','through','via','on'}
            if any(w in reserved for w in words[:-1]):raise Gap('nominal_scope_unresolved:'+label)
            if not allow_label and not shape(self.w.seed,label) and any(w not in self.w.seed['modifiers'] for w in words[:-1]):raise Gap('unresolved_nominal:'+label)
        return label
    @nominal_reader
    @traced('nominal','words')
    def np(self,words,text,*,expected='entity',query=False,as_kind=False,subject=False,allow_new=True,concept=False,relation=None,allow_label=False):
        before=len(self.w.interpretation_refs)
        value=self._np(words,text,expected=expected,query=query,as_kind=as_kind,subject=subject,
                       allow_new=allow_new,concept=concept,relation=relation,allow_label=allow_label)
        owners=getattr(self.w,'_conditional_operand_owners',None)
        if owners is not None and isinstance(value,Ref) and value.sort=='kind':
            from .concepts import _ConditionalOperand
            # Distinct source occurrences can denote the same kind while
            # having different binding obligations in a conditional result.
            marker='conditional_participant:'+value.name
            mode=('bound' if marker in self.w.interpretation_refs[before:] else
                  'fresh' if words[0].lower() in {'a','an'} else
                  'constant' if words[0].lower() not in ARTICLE|PRONOUN else 'open')
            value=Ref(value.name,value.sort)
            owners.append(_ConditionalOperand((value,mode)))
        return value

    def _np(self,words,text,*,expected='entity',query=False,as_kind=False,subject=False,allow_new=True,concept=False,relation=None,allow_label=False):
        if not words:raise Gap('missing_operand')
        if len(words)==1 and words[0] in self.w.bound_refs:return self.w.bound_refs[words[0]]
        if query and len(words)==1 and words[0].startswith("\0"):
            return Var(words[0][1:],"any" if concept or subject else "entity")
        from .narrative import group_operand,titled_operand,titled_pronoun,counted_operand
        counted=counted_operand(self,words,expected=expected)
        if counted is not None:return counted
        from .counted_reference import singleton_operand
        singleton=singleton_operand(self,words,expected=expected,query=query,as_kind=as_kind,subject=subject)
        if singleton is not None:return singleton
        pronoun=titled_pronoun(self,words,query=query,expected=expected)
        if pronoun is not None:return pronoun
        group=group_operand(self,words,expected=expected,query=query,as_kind=as_kind)
        if group is not None:return group
        titled=titled_operand(self,words,text,expected=expected,query=query,as_kind=as_kind,
            subject=subject,allow_new=allow_new,concept=concept,relation=relation,allow_label=allow_label)
        if titled is not None:return titled
        low=[x.lower() for x in words]; phrase=' '.join(low).replace(' ,',',')
        if low[0] in {'nothing','nobody','no-one'} or low[:2]==['no','one']:
            raise Gap('negative_quantifier_domain_unresolved',{'surface':phrase})
        # Identity comparison names an existing discourse participant, not a
        # new category or a recency-based identity guess. Plural equivalence
        # needs an explicit group identity; leave that case unresolved.
        if self.w.chronological and low[:2]==['the','same']:
            if len(words)<3 or self.nominal_head(low[-1])!=low[-1]:raise Gap('same_identity_domain_unresolved')
            kind=self.kind(words[2:]);target=Ref(kind,'kind')
            from .relational import kind_evidence
            if kind not in self.w.seed['kinds'] and target not in self.w.kind_edges():raise Gap('same_identity_kind_unresolved')
            if self.w.discourse_step not in {self.w.step,self.w.step-1}:raise Gap('same_identity_antecedent_unresolved')
            rows=[]
            for r in self.w.discourse_participants:
                if r not in self.w.entities or self.w.entities[r].provisional:continue
                state,deps=kind_evidence(self.w,r,kind,self.w.step)
                if state is True and self.w.compatibility(r,expected) is not False:rows.append((r,deps))
                elif state is None and self.w.compatibility(r,expected) is not False:raise Gap('same_identity_antecedent_unresolved')
            if len(rows)!=1:raise Gap('same_identity_antecedent_unresolved')
            ref,deps=rows[0]
            self.w.interpretation_refs.extend(deps)
            self.w.interpretation_refs.append('discourse:same_identity:'+self.w.discourse_input+':'+ref.name)
            return self.w.mention(ref)
        if self.w.chronological and low[0] in {'this','that'} and len(words)>1:
            kind=self.kind(words[1:])
            if kind not in self.w.seed['kinds'] and Ref(kind,'kind') not in self.w.kind_edges():raise Gap('demonstrative_category_unresolved',{'category':kind})
            rows=[row for row in self.w.candidates(kind,expected) if not self.w.entities[row[0]].provisional and row[2] is True]
            if not rows:raise Gap('demonstrative_reference_unresolved',{'category':kind})
            return self.w.mention(self.w.defer(rows,kind,expected))
        label_words=low[1:] if low[0] in ARTICLE else low
        instructional=getattr(self.w,'instructional_scope',False) and not self.w.chronological
        conversation=getattr(self.w,'conversational_reading',False)
        if conversation and len(words)>1 and low[0] in {'my','your','his','her','our','their'}:
            # Explicit turn participants already ground this owner. Resolve
            # through the existing native possession contract before the
            # conceptual operand chart treats the determiner as a modifier.
            if low[0] in {'my','your'}:
                owner=self.w.speaker if low[0]=='my' else self.w.addressee
                if owner not in self.w.entities or not self.w.reference_visible(owner):raise Gap('speaker_unbound')
            scoped=any(getattr(self.w,key,False) for key in
                       ('descriptive_scope','conditional_participants','generic_condition_scope',
                        'modal_operand_scope','instructional_scope','functional_scope','inquiry_scope'))
            try:return self.possessive(words,text,expected=expected,query=query,allow_new=allow_new and not scoped)
            except Gap as exc:
                if not scoped:raise
                return self.possession_description(words,exc,expected)
        if instructional and low[0]=='your' and len(words)>1:
            # Generic reader possession is a scoped native operand, not an
            # actual entity or an assertion of customer ownership.
            item=self.np(words[1:],text,as_kind=True,concept=True,allow_new=False,expected=expected)
            return self.possessed_operand(item,Ref('person','kind'),'generic_reader_possession')
        local=getattr(self.w,'conditional_participants',())
        if (local or getattr(self.w,'_conditional_reference_scope',False)) and (low[0]=='the' or phrase in {'it','he','she','him','her'}):
            # Scope-owned reference, not a new scene witness or recency guess.
            # Only an actual conditional owner may claim this nominal/pronoun;
            # otherwise ordinary scoped decoding below owns it.
            domains=getattr(self.w,'_conditional_participant_domains',{})
            if low[0]=='the':
                matches=[r for r in local if (getattr(domains.get(r,r),'name',None) if isinstance(r,(Ref,Var)) else getattr(dict(r.roles).get('subject'),'name',None))==' '.join(label_words) and self.w.compatibility(domains.get(r,r),expected) is not False]
                if not matches and not self.w.chronological and getattr(self.w,'generic_condition_scope',False):
                    # An explicitly named distinct category can be a new
                    # participant of a generic rule, never a scene witness.
                    label=' '.join(label_words)
                    ref=Ref(label,'kind')
                    if label in self.w.seed['kinds'] and not self.w.candidates(label) and self.w.compatibility(ref,expected) is not False:
                        return ref
            else:
                matches=[r for r in local if self.w.compatibility(domains.get(r,r),expected) is not False and
                    (self.w.compatibility(domains.get(r,r),'person') is not True if phrase=='it' else self.w.compatibility(domains.get(r,r),'person') is not False)]
            if matches:
                # A source-local exploratory decoder can enumerate these native
                # bindings. The normal reader still abstains; no recency choice.
                if len(matches)>1 and getattr(self.w,'_decode_scoped_operations',False):
                    span=(getattr(words[0],'start',-1),getattr(words[-1],'end',-1))
                    chosen=getattr(self.w,'_decode_local_bindings',{}).get(span)
                    if chosen not in matches:
                        raise Gap('conditional_reference_ambiguous',{'resolution_status':'ambiguous',
                            'local_span':list(span),'local_choices':[encode(r) for r in matches]})
                    matches=[chosen]
                if len(matches)!=1:raise Gap('conditional_reference_ambiguous')
                ref=matches[0]
                self.w.interpretation_refs.append('conditional_participant:'+ (ref.name if isinstance(ref,(Ref,Var)) else dict(ref.roles)['subject'].name))
                return ref
        reply_context=getattr(self.w,'reading_reply_context',None)
        from .clarification import reading_reply_reference_length
        if (not query and isinstance(reply_context,dict)
                and reading_reply_reference_length(self.w,words)==len(words)):
            from .clarification import reading_reply_operand,reading_reply_requires_scope
            owner=reading_reply_operand(self.w)
            # The dedicated reply candidate restores the bound scope. A
            # normal noun phrase must never return this variable as free.
            if isinstance(owner,Var) or reading_reply_requires_scope(self.w):raise Gap('reading_reply_bound_scope_required')
            if (self.w.compatibility(owner,expected) is False
                    or phrase in {'he','she','him','her'} and self.w.compatibility(owner,'person') is not True):
                raise Gap('meaning_topic_role_mismatch')
            return owner
        unavailable=getattr(self.w,'reading_reply_unavailable',None)
        if phrase in {'it','he','she','him','her'} and unavailable is not None:
            topic=getattr(self.w,'meaning_focus',None)
            # A withdrawn exact owner cannot turn a targeted answer into a
            # claim about some other recent entity. The helper clears native
            # discourse; only a later decoded clause can supply a new focus.
            fresh=(self.w.discourse_input and self.w.focus is not None and self.w.focus!=unavailable
                   and (self.w.compatibility(self.w.focus,'person') is not True if phrase=='it'
                        else self.w.compatibility(self.w.focus,'person') is True))
            if topic in (None,unavailable) and not fresh:raise Gap('reading_reply_owner_unavailable')
        if as_kind and allow_label and label_words[:2] in (['type','of'],['kind','of'],['sort','of']):
            return Ref(self.kind(words,allow_label=True),'kind')
        local=getattr(self.w,'native_operand_owner',None)
        if (getattr(self.w,'active_reading',False) and (concept or as_kind or subject) and
                len(words)>1 and low[0]=='its' and local is not None and
                self.w.compatibility(local,'person') is not True):
            # An explicit source role supplies a preferred local possessor,
            # never a new kind literally named "its <noun>". Keep competing
            # discourse owners visible; this is reference evidence, not fact.
            item=self.np(words[1:],text,query=query,as_kind=True,concept=True,allow_new=False,allow_label=True)
            from .relational import head_relations,bind
            relations=head_relations(self.w,item) if isinstance(item,Ref) else ()
            value=bind(self.w,item,local,relation=relations[0]) if len(relations)==1 else atom('possessed',subject=item,owner=local)
            candidates=[local,*getattr(self.w,'native_operand_candidates',()),*getattr(self.w,'discourse_participants',())]
            candidates=list(dict.fromkeys(v for v in candidates if isinstance(v,(Ref,Atom,Var)) and self.w.compatibility(v,'person') is not True))
            self.w.active_decisions.setdefault(self.w.input_id,[]).append({'kind':'possessive_reference','source':self.w.input_id,
                'selected':encode(local),'alternatives':[encode(v) for v in candidates],
                'basis':'owned_native_role','status':'preferred_hypothesis'})
            return value
        if getattr(self.w,'active_reading',False) and not self.w.chronological:
            from .reading import numeric_identifier_operand
            identified=numeric_identifier_operand(self,words,text)
            if identified is not None:
                if self.w.compatibility(identified,expected) is False:raise Gap('identifier_role_mismatch')
                return identified
        if (getattr(self.w,'active_reading',False) and not self.w.chronological
                and (subject or not as_kind and low[0] in {'the','these','those','this','that'})):
            if low[0] not in {'a','an'} and (subject or low[0]=='the'):
                from .lexical_reconciliation import owned_descriptor
                owned=owned_descriptor(self.w,' '.join(label_words),expected)
                if owned is not None:return owned
            from .concepts import active_concept_reference
            active_ref=active_concept_reference(self,words,expected,subject=subject,generic=as_kind,query=query)
            if active_ref is not None:return active_ref
        from .partitives import operand as portion_operand
        portion=portion_operand(self,words,text,query=query)
        if portion is not None:return portion
        from .relational import descriptor
        relation_value=descriptor(self,words,text,query)
        if relation_value is not None:return relation_value
        if concept and any(low[i:i+3] in ([',','such','as'],[',','for','example']) for i in range(len(low)-2)):
            head=low[1] if low[0] in ARTICLE and len(low)>1 else low[0]
            if 'property dimension' in self.w.ancestors(head):
                from .relational import descriptive_operand
                description=descriptive_operand(self,words,text,query=query,as_kind=as_kind,allow_new=allow_new,relation=relation)
                if description is not None:return description
        genitive=(getattr(self.w,'active_reading',False) and not self.w.chronological
                  and "'" in words and (subject or not allow_new))
        if concept or as_kind or genitive:
            from .reading import semantic_operand
            semantic=semantic_operand(self,words,text,query=query,as_kind=as_kind or genitive,allow_new=allow_new,relation=relation)
            if semantic is not None:return semantic
        if not as_kind and (low[0] in {'my','your','his','her','its','our','their'} and len(words)>1 or len(words)>3 and "'" in words):
            return self.possessive(words,text,expected=expected,query=query,allow_new=allow_new)
        # The surface adapter only exposes two possible slot orders. The
        # native contract, not an exact compound label, licenses the relation.
        if concept:
            from .relational import descriptive_operand
            description=descriptive_operand(self,words,text,query=query,as_kind=as_kind,allow_new=allow_new,relation=relation)
            if description is not None:return description
            from .relational import bind, head_relations
            words0=words[1:] if low[0] in ARTICLE else words
            low0=[w.lower() for w in words0]
            pair=None
            if 'of' in low0:
                i=low0.index('of')
                if i==1 and len(low0)>2:pair=(low0[0],words0[i+1:])
            elif len(low0)==2 and all(re.fullmatch('[a-z]+',x) for x in low0) and low0[0] not in self.w.seed.get('non_head_modifiers',()) and (low0[0] not in self.w.seed['modifiers'] or low0[0] in self.w.seed['kinds']):
                # An unmarked noun/property compound can name a bearer, as
                # in "blood pressure". An unfamiliar modifier cannot supply
                # that noun merely because its following head is relational.
                # Preserve such whole nominals through the ordinary pending
                # constructor; explicit "humidity of X" remains a relation.
                from .lexical_reconciliation import kind_inventory,select_form
                strong,_=kind_inventory(self.w)
                candidate=select_form(self.w,low0[0],category='kind',record=False)
                if (self.w.candidates(low0[0]) or
                        candidate is not None and candidate['target'] in strong):
                    pair=(low0[-1],words0[:-1])
            if pair:
                head,operand=pair
                known=head_relations(self.w,Ref(head,'kind'))
                reserved=ARTICLE|BE|HAVE|AUX|PRONOUN|{'and','or','which','who','that','to','in','of','for','by','with','because','from','at','than','as','if','used','means','not'}
                if (known or relation and head not in self.w.seed['kinds']) and head not in reserved and head not in self.w.forms and not any(x.lower() in reserved-ARTICLE-{'of'} for x in operand):
                    # Known kinds can be used without introducing a physical
                    # witness. Unknown bare nouns retain their own kind IDs.
                    generic=as_kind or not self.w.chronological and (operand[0].lower() in {'a','an'} and (not allow_new or getattr(self.w,'active_reading',False)) or not getattr(self.w,'active_reading',False) and operand[0].lower()=='the' and ' '.join(x.lower() for x in operand[1:]) in self.w.seed['mass_nouns'])
                    label=' '.join(w.lower() for w in operand).removeprefix('the ')
                    if getattr(self.w,'active_reading',False) and self.w.candidates(label):generic=False
                    bearer=self.np(operand,text,query=query,allow_new=allow_new,concept=True,as_kind=generic)
                    return bind(self.w,Ref(head,'kind'),bearer,relation=known[0] if len(known)==1 else relation if not known else None)
        if phrase in PRONOUN:
            self.w.interpretation_refs.append('discourse:'+phrase)
            personal_topic=(phrase in {'he','she','him','her'} and getattr(self.w,'reading_reply_context',None) is not None)
            if (phrase=='it' or personal_topic) and not self.w.chronological and getattr(self.w,'meaning_focus',None) is not None:
                value=self.w.meaning_focus
                # The selected question owns this referent. Personal forms
                # constrain it to a person; they neither infer gender nor
                # select the reply's speaker when the constraint fails.
                if (self.w.compatibility(value,expected) is False
                        or phrase=='it' and self.w.compatibility(value,'person') is True
                        or personal_topic and self.w.compatibility(value,'person') is not True):
                    raise Gap('meaning_topic_role_mismatch')
                prior=[(self.w.traces[tr].step,tr) for tr,(n,_) in self.w.claims.items() if isinstance(n,Atom) and dict(n.roles).get('subject')==value]
                if prior:self.w.interpretation_refs.append('meaning_reference:'+max(prior)[1])
                return value
            local=getattr(self.w,'semantic_antecedents',None)
            if phrase in {'they','them'} and local is not None:
                from .grounding import atoms
                from .composition import controlled_subject
                controller=controlled_subject(local)
                candidates={v for a in atoms(local) for role,v in a.roles
                            if role in {'subject','object'} and isinstance(v,Ref) and v!=controller
                            and self.w.compatibility(v,expected) is not False}
                if len(candidates)!=1:raise Gap('plural_semantic_reference_unresolved')
                value=next(iter(candidates));self.w.interpretation_refs.append('semantic_participant:'+value.name)
                return value
            if phrase in ('i','me','you'):
                r=self.w.speaker if phrase in ('i','me') else self.w.addressee
                if r is None and phrase=='you' and not self.w.chronological and (getattr(self.w,'functional_scope',False) or getattr(self.w,'generic_addressee',False) or instructional):
                    self.w.interpretation_refs.append('generic_participant:person')
                    return Ref('person','kind')
                if r is None:raise Gap('speaker_unbound')
                return self.w.mention(r)
            if phrase in ('they','them'):raise Gap('plural_or_singular_reference_unresolved')
            if phrase=='it' and isinstance(self.w.focus,Ref) and self.w.focus.sort=='kind':
                if self.w.compatibility(self.w.focus,expected) is False or self.w.compatibility(self.w.focus,'person') is True:
                    raise Gap('meaning_topic_role_mismatch')
                if getattr(self.w,'active_reading',False):
                    # A generic topic is also an identity hypothesis. Inspect
                    # the immediately preceding source-owned participants,
                    # not the union of nested or nonasserting content.
                    from .concepts import concept_source_occurrences,concept_reference_current
                    from .situations import occurrence_guards_at,source_only_steps
                    boundary=getattr(self.w,'active_episode_start',-1)
                    horizon=getattr(self.w,'active_reference_horizon',self.w.step)
                    recent=[(uid,rec) for uid,rec in self.w.active_roots.items()
                            if rec.get('trace') in self.w.traces and boundary<self.w.traces[rec['trace']].step<horizon]
                    if recent:
                        uid,rec=recent[-1];step=self.w.traces[rec['trace']].step
                        if step==horizon-1 or set(range(step+1,horizon))<=source_only_steps(self.w):
                            choices={self.w.focus}
                            for ref,path,nested,matrix in concept_source_occurrences(self.w,rec):
                                participant_path=path
                                if path and path[-1]=='identity':
                                    from .situations import native_at
                                    from .nominals import is_pending
                                    try:description=native_at(rec['root'],path[:-1])
                                    except (KeyError,IndexError,TypeError,AttributeError):description=None
                                    if is_pending(description):participant_path=path[:-1]
                                if nested or not participant_path or participant_path[-1] not in {'subject','object','owner','source'}:continue
                                if (self.w.compatibility(ref,expected) is not False and self.w.compatibility(ref,'person') is not True
                                        and all(concept_reference_current(self.w,d) for d in occurrence_guards_at(self.w,uid,rec,path))):
                                    choices.add(ref)
                            if len(choices)>1:
                                raise Gap('concept_reference_ambiguous',{'resolution_status':'ambiguous',
                                    'candidates':[encode(r) for r in sorted(choices,key=lambda r:r.name)],'source':uid})
                return self.w.focus
            if phrase in ('he','she','him','her'):expected='person'
            antecedent=self.w.discourse_reference(phrase,expected=expected,nonperson=phrase=='it')
            if antecedent is not None:return self.w.mention(antecedent)
            if phrase in {'he','she','him','her'}:
                rows=[row for row in self.w.candidates(expected=expected) if row[0] not in {self.w.speaker,self.w.addressee}]
                return self.w.mention(self.w.defer(rows,phrase,expected))
            return self.w.mention(self.w.resolve(expected=expected,nonperson=phrase=='it',defer=True))
        article=low[0] if low[0] in ARTICLE else None
        label=' '.join(low[1:] if article else low).replace(' ,',',')
        if not label:raise Gap('nominal_label_missing')
        aliases=self.w.designations(label)
        if aliases:
            refs={r for r,_ in aliases}
            exact={r for r,e in self.w.entities.items() if e.label==label and self.w.reference_visible(r)}
            if len(refs|exact)!=1:raise Gap('ambiguous_designation:'+label)
            r=next(iter(refs))
            if self.w.compatibility(r,expected) is False:raise Gap('designation_role_mismatch')
            self.w.interpretation_refs.extend('designation:'+tr for _,tr in aliases)
            if r.sort=='entity':
                if as_kind or article in {'a','an'}:raise Gap('designation_instance_scope')
                return self.w.mention(r)
            if as_kind or not self.w.chronological or article is None:return r
            # A named kind in an ordered episode is still an instance noun.
            words=([article] if article else [])+r.name.split();low=[x.lower() for x in words];phrase=' '.join(low)
        # An active generic question may name an already owned whole concept
        # with an indefinite article. Reuse that exact identity; rebuilding a
        # pending modifier here would disconnect the question from its source.
        # This does not ground the compound's head or change live introductions.
        if (not self.w.chronological and not self.w.candidates(label)
                and (article not in {'a','an'} or query and getattr(self.w,'active_reading',False))):
            from .concepts import attestation
            candidate=self.nominal_label(low[1:] if article else low) if len(low[1:] if article else low)>1 else label
            prior=attestation(self.w,Ref(candidate,'kind')) if candidate not in self.w.seed['kinds'] else None
            if prior and not self.w.candidates(candidate):
                self.w.interpretation_refs.append(prior[0])
                return Ref(candidate,'kind')
        if article is None and subject and not self.w.chronological and len(words)==1 and self.singular(low[0])!=low[0] and not self.w.candidates(phrase):
            k=Ref(self.singular(low[0]),'kind')
            if k==self.w.focus or k.name in self.w.seed['kinds'] or k in self.w.kind_edges():return k
        name_words=words[1:] if article=='the' else words
        named=(article is None and low[0] not in self.w.seed['kinds'] or article=='the' and (len(name_words)>1 or getattr(self,'classified_name',False) and subject and len(name_words)==1 and label not in self.w.seed['kinds'] and Ref(label,'kind') not in self.w.kind_edges())) and all(w[:1].isupper() and re.fullmatch(r'[^\W\d_]+(?:-[^\W\d_]+)*',w) or expected=='place' and w==',' for w in name_words) and name_words[-1]!=','
        # Preserve a known name exactly (James is not Jame).
        known_label=bool(self.w.candidates(phrase)) if article is None else False
        try:kind=label if (named or known_label) and not as_kind else self.kind(words,allow_label=allow_label)
        except Gap as exc:
            if not (getattr(self.w,'active_reading',False) and (concept or as_kind or subject or query)
                    and str(exc).startswith(('unresolved_nominal:','nominal_budget','invalid_kind'))):raise
            from .nominals import pending
            bare=low[1:] if article else low
            # Commas between nominal modifiers preserve their source span,
            # but are not part of the noun's lexical address. Coordinators
            # and clause markers are still rejected by the typed boundary.
            if ',' in bare:
                if bare[0]==',' or bare[-1]==',' or any(a==b==',' for a,b in zip(bare,bare[1:])):raise
                bare=[word for word in bare if word!=',']
            candidate=self.nominal_label(bare,singular_marked=article in {'a','an'})
            value=pending(self.w,candidate,words,expected)
            if value is None:raise
            return value
        # In approved generic instructions only, a definite known category
        # can designate the relevant participant without inventing a witness.
        if instructional and article=='the' and not self.w.candidates(kind) and (kind in self.w.seed['kinds'] or Ref(kind,'kind') in self.w.kind_edges()):
            return Ref(kind,'kind')
        # Kinds are concepts, not individuals. Reading mode is explicitly supplied.
        if as_kind or (query and article in ('a','an') and not self.w.chronological):
            from .nominals import pending
            return (None if allow_label else pending(self.w,kind,words,expected)) or Ref(kind,'kind')
        if query and article in ('a','an'):raise Gap('query_existential_unresolved')
        if article is None and isinstance(self.w.focus,Ref) and self.w.focus.sort=='kind' and self.w.focus.name==kind:return self.w.focus
        if article=='the' and isinstance(self.w.focus,Ref) and self.w.focus.sort=='kind' and self.w.focus.name==kind:return self.w.focus
        candidates=self.w.candidates(kind,expected)
        if article in ('a','an') and not query:
            if not allow_new: raise Gap('scoped_witness_unresolved')
            return self.w.mention(self.w.introduce(kind,kind,text=text))
        if candidates:
            return self.w.mention(self.w.defer(candidates,kind,expected))
        if self.w.candidates(kind):raise Gap('literal_kind_mismatch:'+kind+':'+expected)
        if article=='the' and not named and len(name_words)>1:
            head=self.nominal_head(name_words[-1].lower())
            retained=self.w.candidates(head)
            if retained:
                raise Gap('descriptive_reference_unresolved',{'resolution_status':'ambiguous','label':kind,
                    'candidates':[encode(r) for r,_,_ in retained]})
            if getattr(self.w,'active_reading',False) and not self.w.chronological and not query:
                # A definite descriptive expansion of an earlier concept is
                # not evidence for another individual. Even a guarded prior
                # mention is enough to block accommodation, but not to prove
                # equivalence or the new head classification.
                from .reasoning import _references
                prior=Ref(self.nominal_label([x.lower() for x in name_words[:-1]]),'kind')
                boundary=getattr(self.w,'active_episode_start',-1)
                sources=[uid for uid,record in list(self.w.active_roots.items())[-8:]
                         if record.get('trace') in self.w.traces and self.w.traces[record['trace']].step>boundary
                         and prior in _references(record['root'])]
                if sources:
                    self.w.active_decisions.setdefault(self.w.input_id,[]).append({
                        'kind':'descriptive_reference','source':self.w.input_id,'label':kind,
                        'candidates':[encode(prior)],'sources':sources,'status':'unresolved_identity'})
                    return atom('unresolved_nominal',identity=Ref(kind,'kind'),head=Ref(head,'kind'),
                                surface=' '.join(words),expected=Ref(expected,'kind'),conceptual=True)
        if (article=='the' or query and article is None) and not self.w.chronological:
            # A definite can resume a concept already mentioned inside a
            # description, including a property with its original bearer.
            from .grounding import atoms
            from .relational import contract
            from .reasoning import free_vars
            candidates={}
            for trace,(claim,_) in self.w.claims.items():
                terms=atoms(claim)
                if getattr(self.w,'active_reading',False):
                    # Retained source claims are not an alternate route around
                    # owned reference retrieval. Visit only actual referable
                    # roles, including their enclosing relational descriptors.
                    from .concepts import owned_concept_occurrences
                    from .situations import active_description_view,native_at
                    record=self.w.active_roots.get(self.w.traces[trace].input_id)
                    if record:
                        view=active_description_view(self.w,self.w.traces[trace].input_id,record)
                        if view is None or view[3]:continue
                        claim=view[0];trace=record['trace']
                    terms=tuple(dict.fromkeys(native_at(claim,path[:-1])
                        for _,path in owned_concept_occurrences(self.w,claim) if path))
                for term in terms:
                    if not isinstance(term,Atom):continue
                    roles=dict(term.roles);spec=contract(self.w,term) or {}
                    if spec.get('head') and not free_vars(term) and roles[spec['head']]==Ref(kind,'kind') and self.w.compatibility(term,expected) is not False:
                        candidates[term]=trace
                    for role,value in term.roles:
                        if role in {'subject','object','source'} and value==Ref(kind,'kind') and self.w.compatibility(value,expected) is not False:
                            candidates[value]=trace
            if len(candidates)>1:raise Gap('ambiguous_concept_reference:'+kind)
            if candidates:
                value,trace=next(iter(candidates.items()))
                self.w.interpretation_refs.append('concept_reference:'+trace)
                return value
        if query and article is None and not self.w.chronological:
            known=Ref(kind,'kind')
            from .nominals import references
            if kind in self.w.seed['kinds'] or known in self.w.kind_edges() or any(known in references(n) for n,_ in self.w.claims.values()):return known
        if article is None and kind in self.w.seed.get('mass_nouns',[]):return Ref(kind,'kind')
        if concept and article is None and not named:
            from .nominals import pending
            return (None if allow_label else pending(self.w,kind,words,expected)) or Ref(kind,'kind')
        # A lexically unfamiliar simple noun in a native descriptive role
        # is an open concept, not grounds for abandoning the relationship.
        # No category assertion is made; multiword/structural uncertainty
        # still belongs to the ordinary operand composer.
        if (getattr(self.w,'active_reading',False) and not query and not self.w.chronological
                and article is None and not named and not subject and len(words)==1
                and re.fullmatch(r"[^\W\d_]+(?:-[^\W\d_]+)*",kind)
                and kind not in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN and kind not in self.w.forms):
            ref=Ref(kind,'kind')
            self.w.interpretation_refs.append('active_open_concept:'+kind)
            return ref
        if query or not allow_new and not (named and self.accommodate_named):raise Gap('missing_reference:'+kind)
        if (getattr(self.w,'active_reading',False) and article is None
                and low[0] in QUESTION_WORDS):
            # Interrogative grammar is not evidence for a new namesake
            # individual. Existing participants/designations have already
            # been resolved above; preserve an unhandled question as open.
            raise Gap('question_word_reference_open',{'surface':' '.join(words)})
        # Accommodation: an explicitly used definite description introduces a
        # local referent, not a claim of global uniqueness. Bare known nouns
        # can denote a substance or kind only when explicitly used as a kind.
        if article=='the' or named:
            return self.w.mention(self.w.introduce(' '.join(name_words).replace(' ,',',') if named else kind,'entity' if named else kind,text=text,named=named))
        if kind in self.w.seed['kinds'] and article is None:return Ref(kind,'kind')
        raise Gap('unresolved_bare_reference:'+kind)

    def possessed_operand(self, item, owner, marker=None):
        """Kind-level possession owns no entity and asserts no has fact."""
        if marker is not None:self.w.interpretation_refs.append(marker)
        return atom('possessed', subject=item, owner=owner)

    def generic_possessor(self, kind):
        """The unique current generic antecedent compatible with this head."""
        from .relational import bind,head_relations
        relational=bool(head_relations(self.w,Ref(kind,'kind')))
        candidates=[]
        for candidate in getattr(self.w,'generic_antecedents',()):
            if not isinstance(candidate,Ref) or candidate.sort!='kind':continue
            if relational:
                try:bind(self.w,Ref(kind,'kind'),candidate)
                except Gap:continue
            candidates.append(candidate)
        candidates=list(dict.fromkeys(candidates))
        if len(candidates)>1:raise Gap('ambiguous_generic_possessor')
        return candidates[0] if candidates else None

    def generic_possession_operand(self, words, text, owner, *, query, marker):
        """Decode one possessed nominal for a kind-level owner.

        A marker that follows a complete nominal prefix belongs to the action
        suffix; the frontier then owns it. A marker inside the nominal remains
        part of it.
        """
        from .reading import event_marker_inventory
        markers=event_marker_inventory(self)
        cut=next((i for i, word in enumerate(words)
                  if i and word.lower() in markers
                  and self.nominal_boundary(words[:i])), None)
        if cut is not None:
            detail={'owner':encode(owner)}
            try:detail['kind']=encode(self.kind(words[:cut]))
            except Gap:detail['kind']=' '.join(str(word).lower() for word in words[:cut])
            raise Gap('plural_possessor_unresolved', detail)
        item=self.np(words, text, query=query, allow_new=False, as_kind=True, concept=True)
        return self.possessed_operand(item, owner, marker + ':' + owner.name)

    def possessive(self,words,text,*,expected,query,allow_new):
        """Local association with an explicit possessor; no global ownership.
        Resolve through retained has/owner evidence before accommodating a noun.
        """
        low=[w.lower() for w in words]
        pronouns={'my':'i','your':'you','his':'he','her':'she','its':'it'}
        owner_words=None
        if low[0]=='our':
            # First-person plural ownership is a group, never the speaker
            # alone and never the addressee. The speaker is an explicit
            # member when the turn establishes them; the other member is a
            # generic person operand, so membership stays unresolved without
            # inventing an individual identity. This deliberately returns a
            # kind-level possessed operand (no has/owner fact) like generic
            # possession rather than entering the individual-accommodation
            # branch below.
            speaker=self.w.speaker
            if speaker is None:
                raise Gap('plural_possessor_unresolved',{'kind':self.kind(words[1:])})
            group=atom('collection',content=Form('and',(
                atom('member',subject=speaker),
                atom('member',subject=Ref('person','kind')))))
            item=self.np(words[1:],text,query=query,allow_new=False,as_kind=True,concept=True)
            value=atom('possessed',subject=item,owner=group)
            if self.w.compatibility(value,expected) is False:raise Gap('possessive_role_mismatch')
            self.w.interpretation_refs.append('group_owner:first_person_plural')
            return value
        if low[0]=='their':
            # A current generic antecedent may own a kind-level possession.
            # Never select one by recency; zero or several remain unresolved.
            if not any(isinstance(a,Ref) and a.sort=='kind'
                       for a in getattr(self.w,'generic_antecedents',())):
                raise Gap('plural_possessor_unresolved')
            tail=words[1:]
        elif low[0] in pronouns:owner_words=[pronouns[low[0]]];tail=words[1:]
        else:
            i=words.index("'")
            if i==0 or low[i+1:i+2]!=['s'] or i+2>=len(words):raise Gap('possessive_scope_unresolved')
            owner_words=words[:i];tail=words[i+2:]
        if owner_words is not None:
            owner=self.np(owner_words,text,query=query,allow_new=False)
        kind=self.kind(tail)
        if low[0]=='their':
            owner=self.generic_possessor(kind)
            if owner is None:raise Gap('plural_possessor_unresolved',{'kind':kind})
        from .relational import bind,head_relations
        relations=head_relations(self.w,Ref(kind,'kind'))
        if relations:
            if owner_words==['it'] and not self.w.chronological:
                candidate=self.generic_possessor(kind)
                if candidate is not None:owner=candidate
            value=bind(self.w,Ref(kind,'kind'),owner)
            if self.w.compatibility(value,expected) is False:raise Gap('possessive_role_mismatch')
            return value
        if not isinstance(owner,Ref) or owner.sort!='entity':
            domain=self.w.holes.get(owner) or getattr(self.w,'_decode_open_domains',{}).get(owner)
            raise Gap('possessor_unresolved',{'resolution_status':'ambiguous' if domain else 'open',
                'candidates':[encode(r) for r,_,_ in domain.candidates] if domain else []})
        # Resolve signed, source-visible possession before accommodation.
        # A category hint or role expectation is not an ownership observation.
        from .relational import kind_evidence
        from .reasoning import negate
        candidates={r for r,_,_ in self.w.candidates(kind)}
        members=[];disputed=[];blocked=[]
        graph=self.w.kind_edges()
        # A negative existential concerns the owner/category, even if there
        # is no individual to retrieve. It must block accommodation too.
        denial=[]
        for _,claim,tr in self.w.assertions:
            if isinstance(claim,Form) and claim.op=='not' and len(claim.args)==1:
                part=claim.args[0]
                if isinstance(part,Form) and part.op=='exists' and part.domain==Ref(kind,'kind') and part.args==(atom('has',subject=owner,object=part.var),):
                    denial.append(tr)
        for ref in sorted(candidates,key=lambda r:r.name):
            known,_=kind_evidence(self.w,ref,kind,self.w.step,graph=graph)
            association=atom('has',subject=owner,object=ref)
            ownership=atom('owner',subject=ref,object=owner)
            positive=[tr for _,n,tr in self.w.assertions if n in (association,ownership)]
            positive.extend(tr for value,tr in self.w.values(ref,'owner') if value==owner)
            negative=[tr for _,n,tr in self.w.assertions if n in (negate(association),negate(ownership))]
            if positive and (negative or known is not True):disputed.append(ref)
            elif positive:members.extend((ref,tr) for tr in positive)
            elif negative:blocked.append(ref)
        refs={r for r,_ in members}
        owner_label=self.w.entities[owner].display or self.w.entities[owner].label
        detail={'owner':encode(owner),'owner_label':owner_label,'kind':kind,
                'candidates':[encode(r) for r in sorted(candidates,key=lambda r:r.name)]}
        if denial or len(refs)>1 or disputed or not refs and candidates:
            # Existing same-kind participants must be reconciled. Do not
            # silently alias them, infer shared ownership, or invent a second
            # individual. A later explicit source can distinguish them.
            detail.update(resolution_status='ambiguous',
                          disputed=[encode(r) for r in disputed],denied=[encode(r) for r in blocked],category_denials=denial)
            raise Gap('ambiguous_possession',detail)
        if refs:
            ref=next(iter(refs));self.w.interpretation_refs.extend('possession:'+tr for r,tr in members if r==ref)
        else:
            if query or not allow_new:raise Gap('missing_possession',detail)
            ref=self.w.introduce(kind,kind,text=text)
            self.w.admit(atom('has',subject=owner,object=ref),text)
        if self.w.compatibility(ref,expected) is False:raise Gap('possessive_role_mismatch')
        return self.w.mention(ref)
    def counts(self,s,words):
        parts=[]; start=0
        for i,k in enumerate(words+['and']):
            if k.lower()=='and':
                chunk=words[start:i];start=i+1
                if not chunk or self.number(chunk[0].lower()) is None:raise Gap('counted_nominal_required')
                n=self.number(chunk[0].lower())
                # A cardinal already owns its complete nominal argument.
                # Retain an unfamiliar whole label in source reading, so the
                # known count and its exact operand remain available to the
                # existing nominal attention/inflection machinery. This does
                # not project a head, license modifiers, or create witnesses.
                try:kind=self.kind(chunk[1:])
                except Gap as exc:
                    if not (getattr(self.w,'active_reading',False) and not self.w.chronological
                            and str(exc).startswith('unresolved_nominal:')):raise
                    kind=self.kind(chunk[1:],allow_label=True)
                if n<0 or getattr(n,'denominator',1)!=1:raise Gap('count_requires_nonnegative_integer')
                parts.append(atom('count',subject=s,object=Ref(kind,'kind'),count=Number(n)))
        return parts[0] if len(parts)==1 else Form('and',tuple(parts))
    def count_bound(self,s,words):
        low=[w.lower() for w in words]
        bounds={'least':'minimum','most':'maximum'}
        if len(low)<2 or low[0]!='at' or low[1] not in bounds:return None
        n=self.number(low[2]) if len(low)>3 else None
        if n is None or n<=0 or 'and' in low[3:] or ' '.join(low[3:]) in self.w.seed.get('mass_nouns',()):raise Gap('count_bound_unresolved')
        return atom('count_bound',subject=s,object=Ref(self.kind(words[3:]),'kind'),count=Number(n),order=Ref(bounds[low[1]],'order'))

    def with_relation(self,s,words,text,query,scoped):
        if words and words[0].lower() in ARTICLE:
            return self.pred(s,['has']+words,text,query,scoped)
        return self.counts(s,words)
    def relational_complement(self,words,text,value,query=False):
        """A seeded relational noun exposes a value role and a complement.
        Copular inversion and WH selection bind those same native roles.
        """
        if words and words[0].lower() in ARTICLE:words=words[1:]
        if not words:return None
        qualifiers=[];spec=None
        for i in range(min(3,len(words))):
            candidate=self.w.seed.get('relational_nouns',{}).get(words[i].lower())
            if candidate and all(w.lower() in candidate.get('qualifiers',{}) for w in words[:i]):
                spec=candidate;qualifiers=[w.lower() for w in words[:i]];words=words[i:];break
        if not spec:return None
        if len(words)<3 or words[1].lower() not in spec['markers']:raise Gap('relational_complement_unresolved')
        label=' '.join(w.lower() for w in words[2:]);label=label[4:] if label.startswith('the ') else label
        generic=not self.w.chronological and not self.w.candidates(label)
        operand=self.np(words[2:],text,query=query,as_kind=generic,concept=True,allow_new=False)
        from .model import decode
        roles={spec['value_role']:value,spec['complement_role']:operand}
        for qualifier in qualifiers:roles.update({k:decode(v) for k,v in spec['qualifiers'][qualifier].items()})
        return atom(spec['relation'],**roles)
    @traced('classification_group','words')
    def example_classification(self,words,text):
        """Explicit category examples introduce labels, not scene witnesses.

        The adapter supplies agreement and enumeration; the native classifier
        handles distribution. A stated count describes the listed examples,
        not the total number of subtypes in the category.
        """
        if self.w.chronological:return None
        low=[w.lower() for w in words];forms=self.w.seed.get('classification_examples',{})
        matches=[i for i in range(1,len(low)-2) if low[i] in forms and low[i+1]=='of']
        if len(matches)!=1:return None
        i=matches[0];cuts=[j for j in range(1,i) if low[j] in {'is','are'}]
        if len(cuts)!=1:return None
        cut=cuts[0];qualifiers=low[cut+1:i];count=None;frequency='unspecified'
        if qualifiers and qualifiers[0] in {'a','an'}:qualifiers=qualifiers[1:];count=1
        elif qualifiers and self.number(qualifiers[0]) is not None:count=self.number(qualifiers[0]);qualifiers=qualifiers[1:]
        if len(qualifiers)==1 and qualifiers[0] in self.w.seed.get('example_qualifiers',{}):
            frequency=self.w.seed['example_qualifiers'][qualifiers[0]];qualifiers=[]
        if qualifiers:return None # includes negation; never assert its body
        plural=forms[low[i]]=='plural'
        if plural!=(low[cut]=='are'):return None
        chunks=[];start=0
        for j in [k for k in range(cut) if low[k] in {'and',','}]+[cut]:
            if j>start:chunks.append(words[start:j])
            elif j==cut or low[j]!='and' or low[j-1]!=',':raise Gap('example_member_missing')
            start=j+1
        if not chunks or len(chunks)>8 or (count is not None and count!=len(chunks)) or not plural and len(chunks)!=1:
            raise Gap('example_cardinality_mismatch')
        if plural and len(chunks)<2:raise Gap('example_member_scope_unresolved')
        members=[]
        for chunk in chunks:
            bare=chunk[1:] if chunk[0].lower() in ARTICLE else chunk
            if not bare or any(w.lower() in PRONOUN|FUNCTION_WORDS|BE|HAVE|AUX|{'not'} for w in bare):
                raise Gap('example_category_unresolved')
            label=self.kind(chunk,allow_label=True)
            known=label in self.w.seed['kinds'] or Ref(label,'kind') in self.w.kind_edges()
            if not known and chunk[0].lower() not in {'a','an'} and (not plural or all(w[:1].isupper() for w in chunk)):
                raise Gap('example_category_identity_unresolved')
            if self.w.candidates(label) or self.w.candidates(' '.join(w.lower() for w in chunk)):
                raise Gap('example_instance_scope_unresolved')
            # Bare plural agreement plus an explicit category enumeration
            # licenses the regular noun inflection, not a general rewrite of
            # unknown singular labels. Known irregular/exact labels win.
            if plural and chunk[0].lower() not in ARTICLE and label not in self.w.seed['kinds'] and Ref(label,'kind') not in self.w.kind_edges():
                parts=label.split();head=parts[-1]
                if head==chunk[-1].lower() and self.singular(head)!=head and not head.endswith(('ies','ses','xes','zes','ches','shes')):
                    parts[-1]=self.singular(head);label=' '.join(parts)
                elif not (head in self.w.seed['kinds'] or Ref(label,'kind') in self.w.kind_edges()):
                    raise Gap('example_plural_identity_unresolved')
            if plural and chunk[0].lower() not in ARTICLE and self.singular(chunk[-1].lower())==chunk[-1].lower():
                raise Gap('example_plural_identity_unresolved')
            members.append(Ref(label,'kind'))
        target=self.np(words[i+2:],text,as_kind=True,concept=True,allow_new=False)
        from .relational import classify
        collection=members[0] if len(members)==1 else atom('collection',content=Form('and',tuple(atom('member',subject=m) for m in members)))
        node=classify(self.w,collection,target,example_frequency=Ref(frequency,'frequency'))
        self.w.focus=target if isinstance(target,Ref) else None
        return node,False

    @traced('nominal_application','words')
    def nominal_classification(self,s,words,text,query=False,*,allow_label=False):
        """Apply the shared nominal builder to a classification's bearer."""
        from .relational import classify
        def activate(reason,operand=None):
            # The copula already owns this nominal operand. A failed whole
            # nominal must not prevent the existing chart from activating a
            # known head and local property contracts. Keep that activation
            # preferred and source-owned; an unknown modifier is not evidence
            # of an intersective meaning or an independently assertable type.
            if (query or self.w.chronological or not getattr(self.w,'active_reading',False)
                    or getattr(self,'_activating_nominal',False)):
                return None
            from .reading import activate_nominal_properties,open_attachment
            trial=self.w.fork();gg=type(self)(trial);gg._activating_nominal=True
            owner=s
            if isinstance(s,Atom) and s.predicate=='unresolved_nominal':
                fields=dict(s.roles);identity=fields.get('identity')
                if fields.get('conceptual') and isinstance(identity,Ref) and identity.sort=='kind':owner=identity
            candidates=activate_nominal_properties(gg,owner,words,text,owned=operand is None)
            if len(candidates)!=1:return None
            content,_,_,_,_=candidates[0]
            self.w.__dict__.update(trial.__dict__)
            return open_attachment(s,words,'native_nominal_preference',content=content,
                                   obligation=reason,**({'operand':operand} if operand is not None else {}))
        low=[w.lower() for w in words]
        bare=low[1:] if low and low[0] in ARTICLE else low
        # An explicit category label is source evidence about that exact
        # identity. It does not require guessing how its words compose.
        label=bare[:2] in (['type','of'],['kind','of'],['sort','of'])
        from .reading import coordinated_classifier_operand
        owned=None if query else coordinated_classifier_operand(self,words)
        try:value=self.np(words,text,query=query,as_kind=True,concept=True,allow_new=False,allow_label=label)
        except Gap as exc:
            if allow_label and str(exc).startswith('unresolved_nominal:'):
                # An explicitly requested category can name an unfamiliar
                # whole class. Prefer ordinary composition first, retaining
                # its open modifier dependencies whenever they are available.
                # Naming the whole class supplies no evidence for its head.
                value=self.np(words,text,query=query,as_kind=True,concept=True,allow_new=False,allow_label=True)
            elif owned is not None:value=owned
            else:
                preferred=activate(str(exc))
                if preferred is None:raise
                return preferred
        # A grounded cardinal operator is not the name of a new category.
        # Preserve its original competing operand without admitting the
        # opaque string as an independent class assertion.
        if not query and getattr(self.w,'active_reading',False) and not self.w.chronological:
            from .reading import nominal_cardinality
            if any(nominal_cardinality(self,w) is not None for w in bare[:-1]):
                preferred=activate('nominal_cardinality_operator',value)
                if preferred is not None:return preferred
        try:classified=classify(self.w,s,value)
        except Gap as exc:
            if str(exc)!='classification_descriptor_unresolved':raise
            # A failed relational compound interpretation is not a veto on
            # independently licensed cardinal/property constituents. Retain
            # the original competing operand in the preferred chart.
            if owned is not None:
                value=owned;classified=classify(self.w,s,value)
            else:
                preferred=activate(str(exc),value)
                if preferred is not None:return preferred
                return atom('unresolved_fragment',subject=s,content=value,
                            surface=' '.join(words),reason=str(exc))
        # An already retained pending nominal is not a certification barrier
        # either. Keep its original identity/obligation while its independently
        # available properties participate in the same preferred native view.
        if unresolved(value):
            preferred=activate('nominal_operand_open',value)
            if preferred is not None:return Form('and',(classified,preferred))
        return classified

    def property_state(self,subject,surface):
        """Use the same signed or typed property value in clauses and replies."""
        property_value=self.w.seed['properties'].get(surface)
        if property_value is None:
            from .lexical_reconciliation import kind_inventory,select_form
            if surface in kind_inventory(self.w)[0]:return None
            selected=select_form(self.w,surface,category='property')
            if selected is None:return None
            surface=selected['target'];property_value=self.w.seed['properties'][surface]
        lesson=getattr(self.w,'property_lessons',{}).get(surface)
        if lesson:self.w.interpretation_refs.append(lesson['id'])
        dimension,value=property_value
        if isinstance(value,dict):
            from .model import decode
            return atom('state',subject=subject,dimension=dimension,value=decode(value))
        node=atom('state',subject=subject,dimension=dimension,value=True)
        return node if value else Form('not',(node,))

    @traced('predicate','words')
    def pred(self,s,words,text,query=False,scoped=False):
        if not words:raise Gap('missing_predicate')
        low=[x.lower() for x in words]; head=low[0]; tail=words[1:]
        if head=='(':
            from .reading import groups
            base,items=groups(words)
            if base or len(items)!=1:raise Gap('predicate_group_scope_unresolved')
            return self.pred(s,items[0][1],text,query,scoped)
        for phrase,surface in self.w.seed.get("predicate_phrases",{}).items():
            parts=phrase.split()
            if low[:len(parts)]==parts:
                if phrase in self.w.learned_forms:self.w.interpretation_refs.append(self.w.learned_forms[phrase])
                return self.pred(s,[surface]+words[len(parts):],text,query,scoped)
            modifier=self.w.seed.get('predicate_modifiers',{}).get(low[1]) if len(low)>1 else None
            if len(parts)>1 and modifier and low[0]==parts[0] and low[2:len(parts)+1]==parts[1:] and self.w.forms.get(surface)==modifier['frame']:
                from .model import decode
                node=self.pred(s,[surface]+words[len(parts)+1:],text,query,scoped)
                def modified(n):
                    if isinstance(n,Form) and n.op=='exists':return Form(n.op,(modified(n.args[0]),),n.var,n.domain)
                    if not isinstance(n,Atom) or n.predicate!=modifier['frame']:raise Gap('predicate_modifier_scope_unresolved')
                    value=atom(n.predicate,**{**dict(n.roles),modifier['role']:decode(modifier['value'])})
                    self.w.check_frame(value);return value
                return modified(node)
        expression=self.w.seed.get('predicate_expressions',{}).get(head)
        if expression is not None and expression.get('kind')=='meaning':
            # A learned predicate is a typed composition, not its lexical
            # carrier frame. Lower parameters into the native algebra before
            # admission, preserving observation, report and effect boundaries.
            from .grounding_contracts import instantiate_contract
            from .cognitive_language import topic,proposition
            parameters=expression['parameters'];bindings={};binders=[]
            if 'subject' in parameters:bindings['subject']=s
            operands=set(parameters)-{'subject'}
            if len(operands)>1:raise Gap('expression_argument_shape_unavailable')
            if operands:
                role=next(iter(operands));contract=parameters[role]
                if not tail:raise Gap('expression_operand_missing')
                if contract['type']=='meaning':
                    body=tail[1:] if tail[0].lower()=='that' else tail
                    bindings[role]=proposition(self,body,text)
                elif contract['type']=='reference':
                    if contract['accepts_open']:
                        bindings[role]=topic(self,tail,text,query=query)
                    else:
                        domains=[domain for domain in contract['domains'] if domain!='any']
                        expected=domains[0] if len(domains)==1 else 'entity'
                        bindings[role]=self.operand(tail,text,key=role,binders=binders,
                            owner=s,query=query,scoped=scoped,expected=expected,
                            concept=False,allow_label=False)
                else:
                    bindings[role]=self.quantity(tail)
            elif tail:raise Gap('expression_unconsumed_operands')
            node=instantiate_contract(self.w,expression,bindings)
            if head in self.w.learned_forms:self.w.interpretation_refs.append(self.w.learned_forms[head])
            self.w.interpretation_refs.extend(expression.get('dependencies',()))
            return self.bind_arguments(node,binders)
        if expression is not None:
            # Bind the declared native parameters through the existing
            # nominal/role constructor, not textual substitution. The
            # template's complete nested result, polarity and scope survive.
            from .model import decode
            from .reasoning import free_vars
            from .grounding import compose_result,conceptual_operand
            from .transitions import state_rows
            template=decode(expression['template']);controller=Var('@expression_subject','entity');patient=Var('@expression_object','entity')
            parameters=free_vars(template)
            if not isinstance(s,(Ref,Var)) or parameters not in ({controller},{controller,patient}):raise Gap('invalid_expression_controller')
            affected=s;binders=[]
            if patient in parameters:
                if not tail:raise Gap('expression_operand_missing')
                generic=conceptual_operand(self.w,s) and not self.w.chronological
                affected=self.operand(tail,text,key='affected',binders=binders,owner=s,query=query,scoped=scoped,
                    concept=True,as_kind=generic and tail[0].lower() in ARTICLE,allow_label=self.nominal_boundary(tail,open_label=True))
            elif tail:raise Gap('expression_unconsumed_operands')
            # Result frames license conceptual kinds as well as situated
            # individuals and open binders. Do not widen the reasoner's
            # grounded-only substitution contract to instantiate them.
            result=dict(template.roles).get('effect') if template.predicate=='cause' else template
            if not isinstance(result,Atom):raise Gap('invalid_expression_result')
            contract=self.w.seed['frames'].get(result.predicate,{})
            complement=contract.get('state_complement')
            if not complement:raise Gap('invalid_expression_result')
            fields=dict(result.roles);rows=state_rows(fields.get(complement[1]))
            expected=patient if patient in parameters else controller
            if not rows or len(rows)!=1 or rows[0][0]!=expected or fields.get(complement[0])!=expected:raise Gap('invalid_expression_result')
            _,dimension,value=rows[0]
            node=compose_result(self.w,template.predicate,s,affected,atom('state',subject=affected,dimension=dimension,value=value),causal=template.predicate=='cause')
            if head in self.w.learned_forms:self.w.interpretation_refs.append(self.w.learned_forms[head])
            self.w.interpretation_refs.extend(expression.get('dependencies',()))
            return self.bind_arguments(node,binders)
        if (not query and not self.w.chronological and getattr(self.w,'active_reading',False)
                and len(low)>3 and low[1] in self.w.seed.get('predicate_particles',())
                and low[2] in self.open_markers() and head not in BE|HAVE|AUX|PRONOUN):
            # A post-verbal particle belongs to an open compound predicate.
            # Keep its marked argument and lexical role without inventing a
            # nominal object called BACK/OFF/etc. A learned phrase above can
            # later replace this carrier with its implemented composition.
            from .reading import event_marked_arguments
            roles=event_marked_arguments(self,tail[1:],text)
            return atom('unresolved_action',surface=' '.join(low[:2]),subject=s,
                        particle=Ref(low[1],'particle'),**roles)
        if head=='not' or head in AUX and tail and tail[0].lower()=='not':
            body=tail if head=='not' else tail[1:]
            if not query and not self.w.chronological and getattr(self.w,'active_reading',False):
                # The negative operator already owns this child. Recover
                # its native interaction transactionally, then retain that
                # same polarity; never recover an affirmative outer clause.
                trial=self.w.fork();gg=type(self)(trial)
                try:content=gg.scoped_predicate(s,body,text,query)
                except Gap as exc:
                    from .reading import recover_event_predicate
                    trial=self.w.fork();gg=type(self)(trial)
                    content=recover_event_predicate(gg,s,body,text,exc)
                self.w.__dict__.update(trial.__dict__)
            else:content=self.scoped_predicate(s,body,text,query)
            return Form('not',(Form('past',(content,)) if head=='did' else content,))
        modal=self.modal(s,words,text,query)
        if modal is not None:return modal
        # Aspectual operators on an explicitly grounded state reuse the
        # existing native result contract. They do not manufacture a prior
        # observation, and under negation or modality do not execute effects.
        phase=self.w.seed.get('aspectual_state_forms',{}).get(head)
        if phase and len(tail)==1:
            surface=tail[0].lower();prop=self.w.seed['properties'].get(surface)
            bearers=self.w.seed.get('operational_state_bearers',{}).get(surface,())
            if surface in self.w.seed.get('gerunds',{}) and prop and type(prop[1]) is bool and any(self.w.compatibility(s,k) is True for k in bearers):
                dim,value=prop;result=not value if phase=='cessation' else value
                from .grounding import compose_result
                return compose_result(self.w,'acquire_state',s,s,atom('state',subject=s,dimension=dim,value=result))
        change=self.qualitative_change(s,words,text,query)
        if change is not None:
            if head in self.w.learned_forms:self.w.interpretation_refs.append(self.w.learned_forms[head])
            return change
        if head in self.w.seed.get('resource_need_forms',()) and 'to' in low[2:]:
            cuts=[i for i in range(2,len(low)-1) if low[i]=='to']
            if len(cuts)==1 and low[1] in {'a','an'}:
                i=cuts[0];resource=self.np(words[1:i],text,query=query,as_kind=True,concept=True,allow_new=False)
                action=self.pred(s,words[i+1:],text,query,True)
                if not isinstance(action,Atom) or action.predicate not in self.w.seed['frames'] or self.w.seed['frames'][action.predicate].get('stative'):raise Gap('prerequisite_action_unresolved')
                return atom('prerequisite',subject=resource,object=action)
        if head in self.w.seed['intent_forms']:
            bound=self.count_bound(s,tail)
            if bound is not None:return atom('goal',owner=s,content=bound)
            if tail and tail[0].lower()=='to':
                return atom('goal',owner=s,content=self.pred(s,tail[1:],text,query,True))
            # An explicitly owned desired state is not a present state. Use
            # the same nominal resolver and state predicate decoder as facts.
            boundaries=[i for i in range(1,len(tail)-2) if [w.lower() for w in tail[i:i+2]]==['to','be']]
            if len(boundaries)==1:
                i=boundaries[0];bearer=self.np(tail[:i],text,query=query,allow_new=False)
                content=self.pred(bearer,['is']+tail[i+2:],text,query,True)
                from .transitions import state_rows
                if state_rows(content) is not None:return atom('goal',owner=s,content=content)
            # A relative resource nominal is a desired possession/availability,
            # not an actual possession or an invented resource instance.
            from .relational import descriptor
            described=descriptor(self,tail,text,query)
            if isinstance(described,Atom) and described.predicate in {'described_group','measured_group'}:
                group=dict(described.roles).get('group',described)
                if dict(group.roles).get('quantity') in {Ref('additional','quantity'),Ref('reduced','quantity')}:
                    return atom('goal',owner=s,content=atom('has',subject=s,object=described))
            raise Gap('goal_content_unresolved')
        # Coordinated transitive verbs can share one explicit final object.
        # The same frame contracts license this inside assertions and scopes.
        heads=[head];i=1;join=None
        while i+1<len(words) and low[i] in {'and','or'} and low[i+1] in self.w.forms:
            if join is not None and join!=low[i]:raise Gap('coordination_scope_ambiguous')
            join=low[i];heads.append(low[i+1]);i+=2
        if len(heads)>1:
            specs=[self.w.seed['frames'].get(self.w.forms.get(h),{}) for h in heads]
            if all(spec.get('pattern')==['object'] and set(spec.get('roles',{}))=={'subject','object'} for spec in specs):
                later=next((j for j in range(i+1,len(words)-1) if low[j] in {'and','or'} and low[j+1] in self.w.forms),None)
                if later is not None:
                    if low[later]!=join:raise Gap('coordination_scope_ambiguous')
                    return Form(join,(self.pred(s,words[:later],text,query,scoped),self.pred(s,words[later+1:],text,query,scoped)))
                return Form(join,tuple(self.pred(s,[h]+words[i:],text,query,scoped) for h in heads))
        if scoped:
            # A shared-subject conjunction stays inside the modality, intention
            # or negation that introduced it. No asserted child is projected.
            finite=BE|HAVE|set(self.w.forms)|set(self.w.seed['modal_forms'])|{'not'}
            joins=[i for i in range(1,len(words)-1) if low[i] in {'and','or'} and low[i+1] in finite and not (head in BE and low[i+1] in self.w.seed['properties'])]
            if len({low[i] for i in joins})>1:raise Gap('coordination_scope_ambiguous')
            if joins:
                i=joins[0];return Form(low[i],(self.pred(s,words[:i],text,query,True),self.pred(s,words[i+1:],text,query,True)))
        if head in BE:
            if not tail:raise Gap('missing_complement')
            rest=[x.lower() for x in tail]
            epistemic_forms=self.w.seed.get('epistemic_adverbs',{})
            epistemic_index=1 if rest[0] in self.w.seed.get('epistemic_degree_forms',{}) else 0
            epistemic=None;epistemic_choice=None
            if len(rest)>epistemic_index+1:
                from .lexical_reconciliation import rank_labels,record_selection,MIN_MARGIN
                candidates=rank_labels(rest[epistemic_index],epistemic_forms)
                if candidates and (len(candidates)==1 or candidates[0]['score']-candidates[1]['score']>=MIN_MARGIN):
                    epistemic_choice=candidates[0]
                    if (not epistemic_index or epistemic_choice['target'] in
                            self.w.seed['epistemic_degree_forms'][rest[0]]):
                        epistemic=epistemic_forms[epistemic_choice['target']]
            if (epistemic and not self.w.chronological
                    and getattr(self.w,'active_reading',False)):
                # The epistemic operator owns the complete tensed complement:
                # 'was probably locked' is possible(past(state)), never
                # past(possible(state)). This nesting is decided here, not by
                # the was/were branch happening to run first. The exact
                # surface stays in the source and the seed provenance; there
                # is no probability operator or score.
                operator=epistemic['operator']
                content=self.pred(s,[head]+tail[epistemic_index+1:],text,query,True)
                record_selection(self.w,{**epistemic_choice,'category':'epistemic_operator','role_conditioned':True})
                self.w.interpretation_refs.append(
                    'seed:epistemic_context:'+' '.join(rest[:epistemic_index+1])+':'+operator)
                return Form(operator,(content,))
            if (head in {'was','were'} and not self.w.chronological
                    and getattr(self.w,'active_reading',False)):
                # Tense scopes the complete copular complement, including
                # its negation, coordination and any still-open descriptor.
                # Use the ordinary present constructor under that native
                # operator; a past observation is never today's state.
                present='are' if head=='were' else 'is'
                return Form('past',(self.pred(s,[present]+tail,text,query,scoped),))
            if rest[0]=='not':return Form('not',(self.scoped_predicate(s,[head]+tail[1:],text,query),))
            from .comparative_language import measured_predicate
            measurement=measured_predicate(self,s,tail,text,query=query)
            if measurement is not None:return measurement
            from .nominal_slots import copular_apposition
            apposition=copular_apposition(self,s,tail,text,query=query)
            if apposition is not None:return apposition
            if not query and not self.w.chronological and getattr(self.w,'active_reading',False):
                from .reading import naming_predicate,passive_method_predicate,passive_marked_head
                named=naming_predicate(s,tail)
                if named is not None:return named
                method=passive_method_predicate(self,s,words,text)
                if method is not None:return method
                participle=passive_marked_head(self,words)
                if participle is not None and low[participle] not in self.w.forms:
                    # A bounded participial marked role is not an opaque
                    # copular category. Retain the established passive owner
                    # before nominal classification can hide its operands.
                    from .reading import recover_event_predicate
                    try:return recover_event_predicate(self,s,words,text,Gap('passive_marked_role_open'))
                    except Gap as exc:
                        from .grounding import blocking_gap
                        if blocking_gap(exc):raise
            if isinstance(s,Atom) and s.predicate=='property_of':
                from .relational import property_dimension
                from .transitions import state_value
                dimension=property_dimension(self.w,s)
                if dimension is not None and dimension.name in self.w.seed.get('property_units',{}):
                    interval=self.property_range(s,tail)
                    if interval is not None:return interval
                    try:value=self.quantity(tail)
                    except Gap:value=None
                    if isinstance(value,Number):
                        return atom('state',subject=dict(s.roles)['subject'],dimension=dimension.name,
                                    value=state_value(self.w.seed,dimension.name,value))
            # Copula and bearer are shared by a list of atomic state clauses.
            # Every child owns its surface; a missing property stays a hole.
            # Leading negation retains its pre-existing whole-complement scope.
            joins=[i for i,x in enumerate(rest) if x in {'and','or'}]
            if joins and len({rest[i] for i in joins})==1:
                chunks=[];start=0
                for i in joins+[len(rest)]:
                    chunks.append(tail[start:i]);start=i+1
                def state_surface(chunk):
                    key=[x.lower() for x in chunk]
                    return key[-1] if len(key)==1 or len(key)==2 and key[0]=='not' else None
                surfaces=[state_surface(c) for c in chunks]
                reserved=ARTICLE|BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS|set(self.w.seed['modal_forms'])|{'not'}
                if all(x and x not in reserved and (x in self.w.seed['properties'] or x not in self.w.forms and x not in self.w.seed['kinds'] and x.isalpha()) for x in surfaces):
                    terms=tuple(self.pred(s,[head]+c,text,query,True) for c in chunks)
                    return Form(rest[joins[0]],terms)
            from .relational import contract
            if (contract(self.w,s) or {}).get('referential_slot'):
                mode=getattr(self.w,'discourse_mode','assertion')
                if rest[0] in self.w.seed.get('discourse_adverbs',{}):mode=rest[0];tail=tail[1:];rest=rest[1:]
                degree='unspecified';evaluation=rest
                for phrase,level in self.w.seed.get('evaluative_degrees',{}).items():
                    if rest[:len(phrase.split())]==phrase.split():degree=level;evaluation=rest[len(phrase.split()):];break
                if len(evaluation)==1 and evaluation[0] in self.w.seed.get('evaluative_properties',{}):
                    return atom('assessment',subject=s,property=Ref(evaluation[0],'evaluation'),degree=Ref(degree,'degree'),observer=Ref(self.w.source+':author','discourse'))
                label=' '.join(rest)
                value=self.np(tail,text,query=query,as_kind=not self.w.chronological and not self.w.candidates(label),concept=True,allow_new=False)
                if mode in self.w.seed.get('discourse_prefixes',{}):
                    prior=[(self.w.traces[tr].step,dict(n.roles)['value'],tr) for tr,(n,_) in self.w.claims.items() if isinstance(n,Atom) and n.predicate in {'description_value','refinement'} and dict(n.roles).get('subject')==s]
                    if not prior:raise Gap('refinement_without_prior_value')
                    latest=max(step for step,_,_ in prior);values={v for step,v,_ in prior if step==latest}
                    if len(values)!=1:raise Gap('refinement_prior_ambiguous')
                    self.w.interpretation_refs.extend('meaning_reference:'+tr for step,_,tr in prior if step==latest)
                    return atom('refinement',subject=s,prior=next(iter(values)),value=value,mode=Ref(mode,'discourse'))
                return atom('description_value',subject=s,value=value,mode=Ref(mode,'discourse'))
            relational=self.relational_complement(tail,text,s,query)
            if relational is not None:return relational
            if getattr(self.w,'active_reading',False) and not self.w.chronological:
                from .spatial_frontier import spatial_complement
                spatial=spatial_complement(self,s,tail,text,query)
                if spatial is not None:
                    return Form('past',(spatial,)) if head in {'was','were'} else spatial
            # A copular relation is a description of endpoints, not a
            # performed transitive action or a passive with a guessed actor.
            relation=self.w.seed.get('relational_state_forms',{}).get(rest[0])
            if relation and len(rest)>2 and rest[1]==relation['marker']:
                frame=relation['frame'];spec=self.w.seed['frames'][frame]
                if set(spec['roles'])!={'subject','object'}:raise Gap('relational_state_roles_unresolved')
                from .grounding import conceptual_operand
                generic=not self.w.chronological and conceptual_operand(self.w,s)
                other=self.np(tail[2:],text,expected=spec['roles']['object'],query=query,
                              allow_new=not scoped,concept=generic,as_kind=generic)
                node=atom(frame,subject=s,object=other);self.w.check_frame(node)
                return Form('past',(node,)) if head in {'was','were'} else node
            if len(rest)>2 and rest[0] in self.w.seed['comparatives'] and rest[1]=='than':
                return self.comparison(s,tail,text,query)
            if rest[:2] in (['used','to'],['used','for']):
                return atom('function',subject=s,content=self.function_content(s,tail[2:],text,query))
            # A bare lexical state adjective uses its typed state contract;
            # an article still explicitly selects the category sense.
            # Some phase words name both a state and a substance class.
            if len(rest)==1 and rest[0] in self.w.seed['properties']:
                return self.property_state(s,rest[0])
            if ' '.join(rest) in self.w.seed['kinds']:
                return self.nominal_classification(s,tail,text,query)
            operational=(len(rest)==1 and rest[0] in self.w.seed['properties'] and any(self.w.compatibility(s,k) is True
                         for k in self.w.seed.get('operational_state_bearers',{}).get(rest[0],())))
            progressive=self.w.seed.get('gerunds',{}).get(rest[0])
            if (getattr(self.w,'active_reading',False) and not self.w.chronological
                    and rest[0].endswith('ing') and rest[0] not in self.w.seed['kinds']
                    and rest[0] not in self.w.seed['properties']):
                # Reuse a unique active native sense without installing an
                # alias. An independently taught whole surface keeps its own
                # meaning; otherwise the existing morphology resolves its base.
                progressive=rest[0] if rest[0] in self.w.forms else self.participle_base(rest[0])
            if progressive is not None and not operational:
                ongoing=Form('ongoing',(self.pred(s,[progressive]+tail[1:],text,query,True),))
                return Form('past',(ongoing,)) if head in {'was','were'} else ongoing
            if not query and not self.w.chronological and len(rest)>1 and rest[0].endswith('ing') and rest[0].isalpha() and rest[0] not in self.w.seed['kinds'] and rest[0] not in self.w.seed['properties']:
                # The independent operand boundary distinguishes an open
                # progressive predicate from a bare adjectival complement.
                trial=self.w.fork();gg=type(self)(trial)
                try:
                    content=gg.pred(s,tail,text,False,True)
                    if isinstance(content,Atom) and (content.predicate!='unresolved_action' or set(dict(content.roles))-{'subject','surface'}):
                        self.w.__dict__.update(trial.__dict__)
                        ongoing=Form('ongoing',(content,))
                        return Form('past',(ongoing,)) if head in {'was','were'} else ongoing
                except Gap:pass
            if len(rest)>2 and rest[1]=='by' and rest[0] in self.w.seed.get('passive_forms',[]):
                return self.passive(s,rest[0],tail[2:],text,query,scoped,head in {'was','were'})
            if (not query and not self.w.chronological and head in {'is','are'} and len(rest)>2
                    and rest[1]=='by' and rest[0].endswith('ed') and rest[0] not in self.w.forms
                    and rest[0] not in self.w.seed['properties']):
                from .grounding import conceptual_operand
                if conceptual_operand(self.w,s) and self.nominal_boundary(tail[2:],open_label=True):
                    agent=self.np(tail[2:],text,concept=True,as_kind=True,allow_new=False,allow_label=True)
                    return atom('unresolved_action',surface=rest[0],subject=agent,object=s)
            if len(rest)==1 and rest[0] in self.w.seed.get('agentless_passives',{}):
                frame=self.w.seed['agentless_passives'][rest[0]];spec=self.w.seed['frames'][frame]
                if set(spec['roles'])!={'subject','object'}:raise Gap('passive_roles_unresolved')
                agent=Var('@passive_agent','entity');node=atom(frame,subject=agent,object=s)
                self.w.check_frame(node)
                meaning=Form('exists',(node,),agent,Ref(spec['roles']['subject'],'kind'))
                return Form('past',(meaning,)) if head in {'was','were'} else meaning
            if len(rest)==1:
                property_value=self.property_state(s,rest[0])
                if property_value is not None:return property_value
            # An already attested conceptual label can be reused as a
            # copular category before its own definition is complete. An
            # unknown free adjective still requires its own meaning.
            if len(rest)==1 and not self.w.chronological and not self.w.candidates(rest[0]):
                from .concepts import attestation
                from .nominals import retained_category_head
                category=self.nominal_head(rest[0])
                # A grounded plural complement under plural copula supplies
                # a category, not an unknown state adjective.
                if (attestation(self.w,Ref(rest[0],'kind')) or retained_category_head(self.w,rest[0]) or head=='are' and category!=rest[0]
                        and (category in self.w.seed['kinds'] or Ref(category,'kind') in self.w.kind_edges())):
                    return self.nominal_classification(s,tail,text,query)
            if rest[0]=='in':return atom('in',subject=s,object=self.np(tail[1:],text,expected='place',query=query,allow_new=not scoped))
            if rest[0] in ARTICLE or (head=='are' and 'with' in rest and rest.index('with')>1):
                # A typed description and optional count compression.
                cut=rest.index('with') if 'with' in rest else len(rest)
                from .reading import coordinated_classifier_operand
                owned=None if query else coordinated_classifier_operand(self,tail[:cut])
                if 'and' in rest[:cut] and owned is None:
                    groups=[];begin=0
                    for i in [j for j,v in enumerate(rest[:cut]) if v=='and']+[cut]:
                        part=tail[begin:i];begin=i+1
                        if not part:raise Gap('empty_kind_conjunct')
                        kind=self.kind(part)
                        if (groups and part[0].lower() not in ARTICLE and kind not in self.w.seed['kinds']):raise Gap('coordinated_kind_unresolved')
                        groups.append(self.nominal_classification(s,part,text,query))
                    if cut<len(rest):groups.append(self.with_relation(s,tail[cut+1:],text,query,scoped))
                    return Form('and',tuple(groups))
                isa=self.nominal_classification(s,tail[:cut],text,query)
                if cut<len(rest):
                    trial=self.w.fork()
                    try:extra=type(self)(trial).with_relation(s,tail[cut+1:],text,query,scoped)
                    except Gap as exc:
                        if query or self.w.chronological or not getattr(self.w,'active_reading',False):raise
                        from .grounding import blocking_gap
                        from .reading import open_attachment,coordinated_possession
                        extra=None if blocking_gap(exc) else coordinated_possession(self,s,tail[cut+1:],text)
                        if extra is None:extra=open_attachment(s,tail[cut:],'nominal_relation_open:'+str(exc))
                    else:self.w.__dict__.update(trial.__dict__)
                    return Form('and',(isa,extra))
                return isa
            reserved=ARTICLE|BE|HAVE|AUX|PRONOUN|set(self.w.forms)|set(self.w.seed['modal_forms'])|{'to','of','by','on','at','for','with','from','as','than','and','or','if','unless','which','who','that','not'}
            if len(rest)==1 and rest[0] not in reserved and all(part.isalpha() for part in rest[0].split('-')) and tail[0]==rest[0]:
                return atom('unresolved_property',subject=s,surface=rest[0])
            phrase=next((surface for phrase,surface in self.w.seed.get('predicate_phrases',{}).items()
                         if rest[:len(phrase.split())]==phrase.split() and surface in self.w.forms),None)
            if phrase is not None:
                # A declared multiword predicate is a predicate, not a nominal
                # compound: 'logged in' belongs to its own frame.
                return self.pred(s,tail,text,query,scoped)
            if len(rest)>1:
                # The nominal constructor validates boundaries and preserves
                # unresolved modifiers inside the classification operand.
                return self.nominal_classification(s,tail,text,query)
            raise Gap('copular_complement_unresolved')
        if head in HAVE:
            if not tail:raise Gap('missing_object')
            if head=='had':
                # Native possession/count/state relations have tense just as
                # action frames do. An earlier possession is descriptive;
                # it does not become an unqualified current association.
                return Form('past',(self.pred(s,['has']+tail,text,query,scoped),))
            if tail[0].lower()=='not':return Form('not',(self.pred(s,[head]+tail[1:],text,query,True),))
            if tail[0].lower() in self.w.seed.get('passive_forms',()) or tail[0].lower() in self.w.seed['completed_forms']:
                return Form('perfect',(self.pred(s,tail,text,query,True),))
            bound=self.count_bound(s,tail)
            if bound is not None:return bound
            if tail[0].lower()=='enough' and len(tail)>1:
                if not query:raise Gap('sufficiency_requires_reference_goal')
                if ' '.join(w.lower() for w in tail[1:]) in self.w.seed.get('mass_nouns',()):raise Gap('sufficiency_amount_unresolved')
                return atom('sufficient_count',subject=s,object=Ref(self.kind(tail[1:]),'kind'))
            relative=self.w.seed.get('group_descriptors',{}).get(tail[0].lower(),{})
            than=[i for i,w in enumerate(tail) if w.lower()=='than']
            if relative.get('comparison') and than:
                if len(than)!=1 or not 1<than[0]<len(tail)-1:raise Gap('relative_quantity_baseline_unresolved')
                from .relational import descriptor,bind
                i=than[0];group=descriptor(self,tail[:i],text,query)
                if not isinstance(group,Atom) or group.predicate!='described_group':raise Gap('relative_quantity_operand_unresolved')
                kind=dict(group.roles)['kind']
                other=self.np(tail[i+1:],text,query=query,allow_new=False)
                left=bind(self.w,Ref('amount','kind'),atom('possessed',subject=kind,owner=s),relation='property_of')
                right=bind(self.w,Ref('amount','kind'),atom('possessed',subject=kind,owner=other),relation='property_of')
                return atom('ordered_comparison',left=left,right=right,order=Ref(relative['comparison'],'order'))
            # A declared quantitative property is a state operand, not a
            # possessed object or count of items. The native dimension table
            # determines admissible units independently of the surface form.
            measure=tail[1:] if tail[0].lower() in ARTICLE else tail
            names=[v.lower() for v in measure]
            dimension=self.w.seed.get('dimensions',{}).get(names[0]) if names else None
            if not dimension and names and names[0] in self.w.seed.get('property_units',{}):
                dimension={'unit':self.w.seed['property_units'][names[0]]}
            if dimension and 'unit' in dimension and len(names)>2 and names[1]=='of':
                from .transitions import state_value
                from .relational import bind
                interval=self.property_range(bind(self.w,Ref(names[0],'kind'),s,relation='property_of'),measure[2:])
                if interval is not None:return interval
                value=state_value(self.w.seed,names[0],self.quantity(measure[2:]))
                return atom('state',subject=s,dimension=names[0],value=value)
            if self.number(tail[0].lower()) is not None:
                if not query and not scoped and head in {'have','has'}:
                    from .reading import counted_attachment
                    attached=counted_attachment(self,words,text,s)
                    if attached is not None:return attached[0]
                if len(tail)==2 and tail[1].lower() in self.w.seed.get('quantity_surfaces',{}):
                    raise Gap('quantity_bearer_dimension_unresolved')
                return self.counts(s,tail)
            if not query and not self.w.chronological and getattr(self.w,'active_reading',False):
                from .reading import coordinated_possession
                coordinated=coordinated_possession(self,s,tail,text)
                if coordinated is not None:return coordinated
            if not query and not scoped and head in {'have','has'}:
                from .reading import association_members
                members=association_members(self,s,tail,text)
                if members is not None:return members
            relative_indefinite=(not query and not scoped and self.w.chronological and head in {'have','has'} and tail[0].lower()=='another')
            baseline=None
            if relative_indefinite:
                # An explicit additional member licenses the indefinite
                # possession, not a guessed identity for its comparison base.
                end=next((i for i,w in enumerate(tail) if w.lower()=='with'),len(tail))
                category=self.kind(tail[1:end])
                if category not in self.w.seed['kinds'] and Ref(category,'kind') not in self.w.kind_edges():raise Gap('relative_identity_kind_unresolved')
                # The comparison domain is the possessor's devices, not all
                # similarly typed identities in the episode.
                from .relational import kind_evidence
                claims={n for _,n,_ in self.w.assertions}
                candidates=[]
                for candidate,_,_ in self.w.candidates(category):
                    association=atom('has',subject=s,object=candidate)
                    if association not in claims:continue
                    state,deps=kind_evidence(self.w,candidate,category,self.w.step)
                    if state is not True or self.w.entities[candidate].provisional or Form('not',(association,)) in claims:raise Gap('relative_identity_baseline_unresolved')
                    candidates.append((candidate,deps,association))
                if len(candidates)>1:raise Gap('relative_identity_baseline_ambiguous')
                if candidates:
                    baseline,deps,association=candidates[0]
                    self.w.interpretation_refs.extend(deps)
                    self.w.interpretation_refs.extend('possession:'+tr for _,n,tr in self.w.assertions if n==association)
                tail=['a',*tail[1:]]
            def possession_root(obj):
                root=atom('has',subject=s,object=obj)
                if relative_indefinite and baseline is None:
                    from .reading import partial,conjunction
                    missing=partial(obj,['another'],'relative_identity_baseline_unresolved')
                    return conjunction((root,False),missing)[0]
                return root
            bare=tail[0].lower() not in ARTICLE and not tail[0].startswith('\0')
            if len(tail)<2 and tail[0].lower() in ARTICLE:raise Gap('missing_object')
            generic=isinstance(s,Ref) and s.sort=='kind'
            # A mass/bare nominal is the object of the same native relation.
            # It denotes its concept unless discourse already owns an actual
            # named individual; no article or fabricated portion is required.
            bare_kind=(bare and not self.w.candidates(' '.join(x.lower() for x in tail))
                       and not any(x[:1].isupper() for x in tail))
            if (query or scoped) and not generic and tail[0].lower() in {'a','an'}:
                from .partitives import operand as portion_operand
                portion=portion_operand(self,tail,text,query=query)
                if portion is not None:return possession_root(portion)
                v=Var('@possessed','entity')
                return Form('exists',(atom('has',subject=s,object=v),),v,Ref(self.kind(tail),'kind'))
            markers=[i for i,w in enumerate(tail) if w.lower()=='with']
            # Only a positive, indefinite possession licenses its head alone.
            # Snapshot before attempting the full nominal, not after failure.
            eligible=(not query and not scoped and not generic and self.w.chronological and head in {'have','has'}
                and tail[0].lower() in {'a','an'} and len(markers)==1 and 2<=markers[0]<len(tail)-1)
            before=self.w.fork() if eligible else None
            descriptive_before=(self.w.fork() if not query and not self.w.chronological
                                and getattr(self.w,'active_reading',False) else None)
            try:obj=self.np(tail,text,query=query,as_kind=generic or bare_kind,allow_new=not scoped,concept=generic or bare)
            except Gap as exc:
                if descriptive_before is not None:
                    from .grounding import blocking_gap
                    if blocking_gap(exc):raise
                    from .reading import recursive_owned_operand,open_attachment
                    self.w.__dict__.update(descriptive_before.__dict__)
                    trial=self.w.fork();g=type(self)(trial)
                    try:obj=recursive_owned_operand(g,tail,text)
                    except Gap as child_failure:
                        if blocking_gap(child_failure):raise
                        obj=open_attachment(s,tail,'possession_object_open:'+str(exc))
                    else:self.w.__dict__.update(trial.__dict__)
                    return possession_root(obj)
                if before is None or not str(exc).startswith(('nominal_scope_unresolved','unresolved_nominal','nominal_budget')):raise
                i=markers[0];trial=before;g=type(self)(trial)
                kind=g.kind(tail[:i])
                if kind not in trial.seed['kinds'] and Ref(kind,'kind') not in trial.kind_edges():raise
                obj=g.np(tail[:i],text,expected='entity')
                from .reading import partial,conjunction
                attachment,_=partial(obj,tail[i:],'nominal_attachment:'+str(exc))
                # Retain an independently resolvable complement in the open
                # attachment, without asserting which relation connects it.
                nested=trial.fork();gg=type(self)(nested)
                try:
                    try:value=gg.np(tail[i+1:],text,allow_new=False)
                    except Gap as missing:value=gg.possession_description(tail[i+1:],missing,'entity')
                    if isinstance(value,Var):raise Gap('attachment_reference_open')
                    attachment=atom('unresolved_fragment',**dict(attachment.roles),operand=value)
                    # A declared nominal context attachment preserves the head
                    # and the explicitly described context as separate claims.
                    # It is not a cause or an assertion of the context's existence.
                    spec=trial.seed.get('nominal_context_relations',{}).get(tail[i].lower(),{})
                    if spec and nested.compatibility(obj,spec['head_kind']) is True:
                        from .relational import description_report
                        candidate=atom(spec['relation'],subject=obj,context=value)
                        if description_report(nested,candidate)[0] is True:attachment=candidate
                    trial=nested
                except Gap:pass
                self.w.__dict__.update(trial.__dict__)
                return conjunction((possession_root(obj),False),(attachment,False))[0]
            if tail[:1] and [w.lower() for w in tail[:2]]==['the','same'] and isinstance(obj,Ref) and self.w.chronological:
                # "I have the same phone" can mean the same model rather
                # than joint possession of the previously mentioned object.
                associations=[dict(n.roles)['subject'] for _,n,_ in self.w.assertions if isinstance(n,Atom) and n.predicate=='has' and dict(n.roles).get('object')==obj]
                if s not in associations:raise Gap('same_identity_vs_kind_unresolved')
            return possession_root(obj)
        if self.w.forms.get(head)=='become' and tail:
            condition=[x.lower() for x in tail]
            if len(condition)==1 and condition[0] in self.w.seed['properties'] or len(condition)==2 and condition[0]=='not' and condition[1] in self.w.seed['properties']:
                from .grounding import compose_result
                return compose_result(self.w,'acquire_state',s,s,self.pred(s,['is']+tail,text,query,True))
        from .cognitive_language import predicate as cognitive_predicate
        cognitive=cognitive_predicate(self,s,head,tail,text,query=query)
        if cognitive is not None:return cognitive
        frame=self.w.forms.get(head)
        if frame and self.w.seed['frames'][frame].get('interval_relation'):
            return self.interval(s,frame,tail,text,query)
        variation=self.state_variation(s,head,tail,text,query)
        if variation is not None:return variation
        higher=self.higher_order(s,head,tail,text,query,scoped)
        if higher is not None:
            if head in self.w.learned_forms:self.w.interpretation_refs.append(self.w.learned_forms[head])
            return higher
        frame=self.w.forms.get(head)
        if frame is None:
            if (getattr(self.w,'active_reading',False) and not self.w.chronological
                    and head not in self.w.seed['kinds'] and head not in self.w.seed['properties']):
                base=self.participle_base(head)
                if base is not None and base!=head:
                    # The base path preserves lexical dependencies, valency,
                    # parameters and ambiguity checks owned by its teaching.
                    return self.pred(s,[base]+tail,text,query,scoped)
            return self.unknown_predicate(s,head,tail,text,query,scoped)
        if head in self.w.learned_forms:self.w.interpretation_refs.append(self.w.learned_forms[head])
        frequency=None
        if (not query and not self.w.chronological and getattr(self.w,'active_reading',False)
                and not self.w.seed['frames'][frame].get('stative')):
            from .reading import split_event_frequency,open_attachment
            frequency=split_event_frequency(self,tail)
            if frequency is not None:
                cut,_=frequency;tail=tail[:cut]+tail[cut+1:]
        def with_frequency(node):
            if frequency is None:return node
            return open_attachment(s,words,'native_event_modifier_open',
                                   content=node,modifier=frequency[1])
        alternatives=alternate_frames(self.w.seed,head,frame)
        if not alternatives:return with_frequency(self.frame_arguments(s,frame,tail,text,query,scoped,surface=head))
        # A word may denote multiple native valencies. The explicit operands
        # and typed world contracts select the reading, not a preferred string.
        choices=[];errors=[]
        from .grounding import constraints
        from .reasoning import semantic_key
        for candidate in (frame,*alternatives):
            trial=self.w.fork()
            try:
                node=Grounder(trial).frame_arguments(s,candidate,tail,text,query,scoped,surface=head)
                if not constraints(trial,node):raise Gap('incompatible_roles')
                choices.append((node,trial,candidate))
            except Gap as exc:errors.append(exc)
        if choices:
            # A second sense is selected only by independently supported
            # participant evidence, never by the surface alone. Score only the
            # candidate frame's own roles, and ignore expectations that every
            # entity satisfies. Equal support leaves the senses competing for
            # the ordinary ambiguity gate.
            from .relational import kind_evidence
            vacuous={'entity','meaning','any'}
            def supported(node,trial,frame):
                body=node
                while isinstance(body,Form) and body.op=='exists':body=body.args[0]
                if not isinstance(body,Atom) or body.predicate!=frame:return 0
                spec=trial.seed['frames'].get(frame,{})
                score=0
                for role,value in body.roles:
                    expected=spec.get('roles',{}).get(role)
                    if (not expected or expected in vacuous or expected.startswith('sort:')):continue
                    if kind_evidence(trial,value,expected,trial.step)[0] is True:score+=1
                return score
            ranked=[(node,trial,supported(node,trial,candidate))
                    for node,trial,candidate in choices]
            best=max(score for _,_,score in ranked)
            choices=[(node,trial) for node,trial,score in ranked if score==best]
            if alternatives and best==0:
                # No sense has specific participant evidence. A sense that
                # only survives because its competitor was rejected is not
                # thereby established; keep every attempted sense open.
                from .model import decode
                nodes=[node for node,_ in choices]
                for exc in errors:
                    meaning=exc.detail.get('meaning')
                    if meaning is None:continue
                    try: value=decode(meaning)
                    except (ValueError,TypeError,KeyError):continue
                    if isinstance(value,(Atom,Form)):nodes.append(value)
                nodes=list(dict.fromkeys(nodes))
                if len(nodes)>1:
                    raise Gap('action_valency_ambiguous',{
                        'alternatives':[{'meaning':encode(n),'occurrence':False}
                                        for n in nodes],
                        'commitments_equivalent':False,
                        'insufficient_role_evidence':True,
                        'resolution_status':'ambiguous'})
        from .grounding import select_interpretation
        selected=select_interpretation(self.w,[(n,False,t) for n,t in choices],errors,
            missing='action_valency_unresolved',ambiguous='action_valency_ambiguous')[0]
        return with_frequency(selected)

    def scoped_predicate(self,s,words,text,query=False):
        """Compose within an already owned predicate scope, retaining its owner.

        The same recursive composer used for positive clauses supplies the
        child; its caller keeps negation/modality outside the complete result.
        This is descriptive construction, never execution of the child.
        """
        if not query and not self.w.chronological and getattr(self.w,'active_reading',False):
            from .composition import compose
            previous=self.w.__dict__.get('descriptive_scope')
            had='descriptive_scope' in self.w.__dict__
            self.w.descriptive_scope=True
            try:composed=compose(self,words,text,anchor=s)
            finally:
                if had:self.w.descriptive_scope=previous
                else:self.w.__dict__.pop('descriptive_scope',None)
            if composed is not None:
                node,occurrence=composed
                return Form('past',(node,)) if occurrence else node
        return self.pred(s,words,text,query,True)

    def modal(self,s,words,text,query):
        low=[w.lower() for w in words];head=low[0];outer=False;inner=False
        phrases=self.w.seed.get('modal_phrases',{'is able to':'capable','is allowed to':'permitted','is required to':'obligatory'})
        selected=None
        for phrase,op in sorted(phrases.items(),key=lambda x:-len(x[0].split())):
            parts=phrase.split();n=len(parts)
            if low[:n]==parts:selected=(op,words[n:]);break
            if len(parts)>1 and low[:n+1]==parts[:1]+['not']+parts[1:]:
                selected=(op,words[n+1:]);outer=True;break
            if parts[-1:] == ['to'] and low[:n+1]==parts[:-1]+['not','to']:
                selected=(op,words[n+1:]);inner=True;break
        if selected is None:
            if head not in self.w.seed['modal_forms']:return None
            selected=(self.w.seed['modal_forms'][head],words[1:])
        op,tail=selected
        negated_word=tail[0] if tail and tail[0].lower()=='not' else None
        neg=negated_word is not None;tail=tail[1:] if neg else tail
        # A contraction ('cannot', "can't") owns one source span for both
        # tokens, so its negation is the outer negation of the modal. A
        # separated 'can not' keeps the scope unresolved.
        contracted=(neg and getattr(negated_word,'start',None) is not None
                    and negated_word.start==getattr(words[0],'start',None)
                    and negated_word.end==getattr(words[0],'end',None))
        previous=getattr(self.w,'modal_operand_scope',False);self.w.modal_operand_scope=True
        try:content=self.scoped_predicate(s,tail,text,query)
        finally:
            if previous:self.w.modal_operand_scope=previous
            else:self.w.__dict__.pop('modal_operand_scope',None)
        if op=='modal_unspecified':
            from .grounding import digest
            node=atom('modal_unspecified',form=head,content=content,**({'negated':True} if neg else {}))
            lesson=self.w.modal_senses.get(digest([self.w.input_id,encode(node)]))
            if lesson:
                self.w.interpretation_refs.append(lesson['id']);op=lesson['sense']
                outer=neg and lesson.get('scope')=='outer';inner=neg and lesson.get('scope')=='inner'
            else:
                pred=content.predicate if isinstance(content,Atom) else None
                default=self.w.seed.get('declarative_modal_senses',{}).get(pred,{}).get(head)
                if not default:
                    from .exemplification import classification_modal
                    default=classification_modal(self.w,s,content,head)
                if not default and (pred=='function' or getattr(self.w,'functional_scope',False)):
                    default=self.w.seed.get('functional_modal_senses',{}).get(pred,{}).get(head)
                if not default:
                    if neg and contracted:
                        return Form('not',(atom('modal_unspecified',form=head,content=content),))
                    return node
                self.w.interpretation_refs.append('seed:modal_context:'+pred+':'+head)
                op=default;inner=neg
        elif neg:inner=True
        node=Form(op,(Form('not',(content,)) if inner else content,))
        node=Form('not',(node,)) if outer else node
        return Form('past',(node,)) if head in {'was','were'} else node

    def function_content(self,s,words,text,query=False):
        """Purpose binds a recursive action without executing it. Gerund
        alternatives share the same operand only under compatible contracts."""
        if not words:raise Gap('function_operand_missing')
        low=[w.lower() for w in words];gerunds=self.w.seed.get('gerunds',{})
        heads=[gerunds.get(low[0],low[0])];i=1;join=None
        while i+1<len(words) and low[i] in {'and','or'} and low[i+1] in gerunds:
            if join is not None and join!=low[i]:raise Gap('function_coordination_ambiguous')
            join=low[i];heads.append(gerunds[low[i+1]]);i+=2
        if len(heads)>1 and any(self.w.seed['frames'][self.w.forms[h]]['pattern']!=['object'] for h in heads):raise Gap('function_shared_operand_unresolved')
        from .composition import compose
        previous=getattr(self.w,'functional_scope',None);self.w.functional_scope=True
        try:
            parts=[]
            for h in heads:
                tokens=[h]+words[i:]
                composed=compose(self,tokens,text,query,anchor=s)
                parts.append(composed[0] if composed is not None else self.pred(s,tokens,text,query,True))
        finally:
            if previous is None:self.w.__dict__.pop('functional_scope',None)
            else:self.w.functional_scope=previous
        return Form(join,tuple(parts)) if join else parts[0]

    @traced('operand','words')
    def operand(self,words,text,*,key,binders,query=False,scoped=False,as_kind=False,owner=None,kind_literal=False,**options):
        """A scoped indefinite binds a description, never an actual witness."""
        from .grounding import conceptual_operand
        expected=options.get('expected','entity')
        if expected.startswith('quantity:'):
            value=self.quantity(words)
            if self.w.compatibility(value,expected) is not True:raise Gap('quantity_operand_type:'+key)
            return value
        scoped=scoped or not self.w.chronological and (conceptual_operand(self.w,owner) or getattr(self.w,'descriptive_scope',False))
        conditional=getattr(self.w,'_conditional_participant_scope',None)
        if conditional and not query and not self.w.chronological and not getattr(self.w,'instructional_scope',False):
            if kind_literal:
                # A declared kind slot names its fixed domain. Its article
                # cannot introduce a new participant or bind a same-named one.
                return self.np(words[1:] if words and words[0].lower() in ARTICLE else words,
                    text,query=query,as_kind=True,allow_new=False,**options)
            if words and words[0].lower() in {'a','an'}:scoped=True;as_kind=False
        if as_kind and words:
            label=' '.join(w.lower() for w in words);label=label[4:] if label.startswith('the ') else label
            if self.w.candidates(label):as_kind=False
        if len(words)>2 and [w.lower() for w in words[:2]]==['their','own'] and isinstance(owner,Ref) and owner.sort=='kind' and not self.w.chronological:
            return self.generic_possession_operand(words[2:],text,owner,query=query,marker='reflexive_possession')
        if (len(words)>1 and words[0].lower()=='their' and isinstance(owner,Ref)
                and owner.sort=='kind' and not self.w.chronological):
            # Generic plural possession is a kind-level description of the
            # matrix owner, not a new participant or an ownership assertion.
            return self.generic_possession_operand(words[1:],text,owner,query=query,marker='generic_possession')
        if words and words[0].lower() in {'a','an'} and not as_kind and not kind_literal and (scoped or query):
            value=Var('@argument:'+key,'entity')
            if conditional:
                from .grounding import digest
                value=Var('@argument:'+key+':'+digest([self.w.input_id,conditional,owner,
                    getattr(words[0],'start',None),getattr(words[-1],'end',None),list(map(str,words))])[:16],'entity')
            domain=self.np(words[1:] if conditional else words,text,query=query,as_kind=True,concept=True,allow_new=False)
            if self.w.compatibility(domain,options.get('expected','entity')) is False:raise Gap('scoped_argument_type')
            binders.append((value,domain))
            return value
        trial=self.w.fork() if getattr(self.w,'operand_activation',False) and not query and not self.w.chronological and scoped and (as_kind or getattr(self.w,'active_reading',False)) and options.get('concept') and any(w.lower() in self.open_markers() for w in words) else None
        had_owner='native_operand_owner' in self.w.__dict__;prior_owner=getattr(self.w,'native_operand_owner',None)
        if getattr(self.w,'active_reading',False) and owner is not None:self.w.native_operand_owner=owner
        try:return self.np(words,text,query=query,allow_new=not scoped,as_kind=as_kind,**options)
        except Gap as exc:
            if trial is not None:
                self.w.__dict__.update(trial.__dict__)
                from .reading import retain_owned_operand
                try:return retain_owned_operand(self,words,text,expected,exc)
                except Gap:pass
            # A scoped possessive can be a description without an instantiated
            # referent. The modal never asserts possession or creates an event.
            if not ((query and getattr(self.w,'inquiry_scope',False)) or (not query and scoped)):raise
            return self.possession_description(words,exc,expected)
        finally:
            if had_owner:self.w.native_operand_owner=prior_owner
            else:self.w.__dict__.pop('native_operand_owner',None)

    def possession_description(self,words,error,expected):
        """Retain an explicit owner and kind without inventing an instance."""
        if (not (self.w.chronological or getattr(self.w,'conversational_reading',False)) or str(error)!='missing_possession'
            or not words):raise error
        from .model import decode
        owner=decode(error.detail['owner']);kind=Ref(error.detail['kind'],'kind')
        if not isinstance(owner,Ref) or owner not in self.w.entities or not self.w.reference_visible(owner):raise error
        if kind.name not in self.w.seed['kinds'] and kind not in self.w.kind_edges():raise error
        value=self.possessed_operand(kind,owner)
        if self.w.compatibility(value,expected) is False:raise error
        self.w.interpretation_refs.append('scoped_possession:'+owner.name)
        return value

    @staticmethod
    def bind_arguments(node,binders):
        for variable,domain in reversed(binders):node=Form('exists',(node,),variable,domain)
        return node

    def passive(self,patient,surface,words,text,query,scoped,past):
        """Invert the same frame roles. Present generic use is type-level
        description, never an assertion about all members or an occurrence."""
        frame=self.w.forms.get(surface);spec=self.w.seed['frames'].get(frame,{})
        if set(spec.get('roles',{}))!={'subject','object'}:raise Gap('passive_roles_unresolved')
        chunks=[];start=0
        for i in [i for i,w in enumerate(words) if w.lower()=='and']+[len(words)]:
            chunks.append(words[start:i]);start=i+1
        if past and len(chunks)>1:raise Gap('passive_group_event_unresolved')
        parts=[];prior=[]
        for chunk in chunks:
            if not chunk:raise Gap('passive_agent_missing')
            other=chunk[0].lower()=='other';chunk=chunk[1:] if other else chunk
            from .grounding import conceptual_operand
            generic=conceptual_operand(self.w,patient) and not past and bool(chunk) and not all(w[:1].isupper() for w in chunk)
            agent=self.np(chunk,text,expected=spec['roles']['subject'],query=query,as_kind=generic,allow_new=not scoped,concept=generic)
            if other:
                if not generic or len(prior)!=1 or not isinstance(agent,Ref) or prior[0].sort!='kind':raise Gap('other_group_unresolved')
                agent=atom('other_kind',kind=agent,excluded=prior[0])
            else:prior.append(agent)
            parts.append(atom(frame,subject=agent,object=patient))
        return parts[0] if len(parts)==1 else Form('and',tuple(parts))

    def comparison(self,subject,words,text,query):
        """Bind a comparative to its property and a typed reference point.
        A label names a threshold without supplying a numeric measurement.
        """
        from .relational import bind,property_dimension,report
        dimension,direction=self.w.seed['comparatives'][words[0].lower()]
        generic=words[0].lower() in self.w.seed.get('generic_comparatives',())
        known=property_dimension(self.w,subject)
        if known is None:
            if generic:raise Gap('comparison_property_unresolved')
            left=bind(self.w,Ref(dimension,'kind'),subject,relation='property_of')
        else:
            if not generic and known!=Ref(dimension,'kind'):raise Gap('comparison_dimension_mismatch')
            left=subject
        tail=words[2:]
        if tail and tail[0].lower() in ARTICLE:tail=tail[1:]
        if tail and tail[0].lower()=='certain':tail=tail[1:]
        if len(tail)>2 and tail[0].lower() in {'point','level','threshold'} and tail[1].lower()=='called':
            label=self.kind(tail[2:],allow_label=True)
            right=atom('scalar_threshold',property=left,label=Ref(label,'label'))
        else:right=self.np(words[2:],text,query=query,concept=True,allow_new=False)
        node=atom('ordered_comparison',left=left,right=right,
                  order=Ref('less' if direction=='decrease' else 'greater','order'))
        if report(self.w,node)[0] is False:raise Gap('comparison_dimension_mismatch')
        return node

    def qualitative_change(self,subject,words,text,query=False):
        """A signed property difference, without an invented size or value.

        Comparative result clauses and ordinary intransitive change verbs
        bind the same property operand. Alternatives retain their scope.
        """
        low=[w.lower() for w in words];head=low[0]
        comparisons=self.w.seed['comparatives'];choices=[];join=None;rate_tail=False
        if self.w.forms.get(head)=='become' and len(low)>1 and low[1] in comparisons:
            tail=low[1:]
            for i,word in enumerate(tail):
                if i%2==0:
                    if word not in comparisons:raise Gap('qualitative_complement_unresolved')
                    choices.append(comparisons[word])
                elif word in {'and','or'} and (join is None or join==word):join=word
                else:raise Gap('qualitative_complement_scope')
            if len(tail)%2==0:raise Gap('qualitative_complement_missing')
        else:
            spec=self.w.seed.get('qualitative_verbs',{}).get(head)
            if not spec and self.w.forms.get(head)=='change' and low[1:2]==['from']:
                # A known property supplies the intransitive operand of the
                # existing change concept; no agent/object guess is needed.
                from .relational import property_dimension
                if property_dimension(self.w,subject) is not None:
                    spec={'dimension':'context','direction':'unspecified'}
            if not spec:return None
            # Explicit property target and from/to endpoints are the same
            # native transition even in a controlled infinitival description.
            # A transitive actor is retained as an unresolved operation, not
            # an inferred cause or executed state change.
            if (getattr(self.w,'active_reading',False) and not query and not self.w.chronological
                    and spec['dimension']=='context' and low.count('from')==1 and low.index('from')>1):
                i=low.index('from');trial=self.w.fork();gg=type(self)(trial)
                prior=trial.__dict__.get('native_operand_owner');had='native_operand_owner' in trial.__dict__
                trial.native_operand_owner=subject;transition=None
                try:
                    prop=gg.np(words[1:i],text,as_kind=True,concept=True,allow_new=False)
                    from .relational import property_dimension
                    if property_dimension(trial,prop) is not None:
                        transition=gg.property_transition(prop,words[i:],spec['direction'],text,query)
                except Gap as exc:
                    from .grounding import blocking_gap
                    if blocking_gap(exc):raise
                finally:
                    if had:trial.native_operand_owner=prior
                    else:trial.__dict__.pop('native_operand_owner',None)
                if transition is not None:
                    self.w.__dict__.update(trial.__dict__)
                    return atom('unresolved_action',surface=head,subject=subject,content=transition)
            if len(low)==4 and low[1]==low[3] and low[2]=='and':
                repeated=self.w.seed.get('progressive_comparatives',{}).get(low[1])
                if repeated:
                    from .relational import property_dimension,bind,report
                    if spec['direction']!=repeated['direction']:raise Gap('progressive_direction_conflict')
                    known=property_dimension(self.w,subject)
                    contexts={d for k,d in spec.get('context_dimensions',{}).items() if self.w.compatibility(subject,k) is True}
                    if known is not None:dimension=known.name
                    elif len(contexts)==1:dimension=next(iter(contexts))
                    elif spec['dimension']!='context':dimension=spec['dimension']
                    else:
                        default=self.w.seed.get('surface_role_defaults',{}).get(head,{})
                        if default.get('frame')!='motion' or default.get('roles',{}).get('direction',{}).get('name')!=repeated['spatial_direction'] or self.w.compatibility(subject,'spatial participant') is not True:raise Gap('progressive_dimension_unresolved')
                        dimension=repeated['spatial_property']
                    # Do not use a generic higher/lower modifier to change a
                    # non-ordered or semantically incompatible property.
                    if dimension not in {'height','level',repeated['spatial_property']}:raise Gap('progressive_dimension_mismatch')
                    prop=subject if known is not None else bind(self.w,Ref(dimension,'kind'),subject,relation='property_of')
                    node=atom('property_change',property=prop,direction=Ref(repeated['direction'],'change'))
                    if report(self.w,node)[0] is False:raise Gap('progressive_property_grounding')
                    return Form('ongoing',(node,))
            rate_tail=low[1:2]==['by'] and 'every' in low[2:]
            transition_tail=low[1:2]==['from']
            if low[1:] and not rate_tail and not transition_tail and low[1:] not in [[x] for x in spec.get('particles',())]:return None
            choices=[(spec['dimension'],spec['direction'])]
        from .relational import bind,property_dimension,report
        known=property_dimension(self.w,subject);nodes=[]
        for dimension,direction in choices:
            if dimension=='context':
                if known is None:
                    licenses={d for k,d in spec.get('context_dimensions',{}).items() if self.w.compatibility(subject,k) is True}
                    if len(licenses)!=1:
                        alternatives=alternate_frames(self.w.seed,head,self.w.forms.get(head))
                        if not licenses and any(self.w.seed['frames'][f].get('roles')=={'subject':'spatial participant'} for f in alternatives) and self.w.compatibility(subject,'spatial participant') is True:
                            return None
                        raise Gap('change_property_dimension_unresolved')
                    dimension=next(iter(licenses))
                else:dimension=known.name
            if known is not None:
                if known!=Ref(dimension,'kind'):raise Gap('change_property_dimension_mismatch')
                prop=subject
            else:prop=bind(self.w,Ref(dimension,'kind'),subject,relation='property_of')
            if low[1:2]==['from']:
                node=self.property_transition(prop,words[1:],direction,text,query)
            elif rate_tail:
                if low.count('every')!=1:raise Gap('rate_interval_boundary')
                i=low.index('every');amount=self.quantity(words[2:i]);interval=self.quantity(words[i+1:])
                from .quantities import canonical,as_difference
                if not isinstance(amount,Number) or not isinstance(interval,Number) or amount.value<=0 or direction not in {'increase','decrease'}:raise Gap('rate_quantity_unresolved')
                amount=as_difference(amount);interval=canonical(interval)
                node=atom('rate_change',property=prop,delta=Number(amount.value if direction=='increase' else -amount.value,amount.unit),duration=interval)
            else:node=atom('property_change',property=prop,direction=Ref(direction,'change'))
            if report(self.w,node)[0] is False:raise Gap('change_property_grounding')
            nodes.append(node)
        return nodes[0] if len(nodes)==1 else Form(join,tuple(nodes))

    def quantity(self,words):
        from .quantities import parse_quantity,split_quantity
        words=words[1:] if words and words[0].lower() in ARTICLE else words
        try:value=parse_quantity(words,self.w.seed.get('quantity_surfaces',{}),self.w.seed['numbers'])
        except ValueError as exc:raise Gap(str(exc))
        if value is not None:return value
        parts=split_quantity(words,self.w.seed.get('quantity_surfaces',{}))
        if parts is None:raise Gap('quantity_unit_unresolved:'+(' '.join(words) or '<missing>'))
        prefix,unit=parts
        scale=self.w.seed.get('quantity_scales',{}).get(' '.join(w.lower() for w in prefix))
        if scale:return atom('quantity_scale',unit=Ref(unit,'unit'),scale=Ref(scale,'quantity_scale'))
        raise Gap('quantity_bound_unresolved')

    def quantity_operand(self,words,owner,role,*,query=False):
        """Keep exact scalar evidence local to an unresolved unit or bound."""
        try:return self.quantity(words)
        except Gap as exc:
            if query or not getattr(self.w,'active_reading',False):raise
            from .reading import open_attachment
            from .quantities import exact_number
            if len(words)>24:
                return open_attachment(owner,words,role+':quantity_operand_budget',exploration='incomplete')
            number=None;unit=None
            for end in range(len(words),0,-1):
                try:number=exact_number(words[:end])
                except ValueError:number=None
                if number is None:continue
                suffix=words[end:]
                reserved=FUNCTION_WORDS|BE|AUX|HAVE|PRONOUN|{'not','never','before','after','then','so'}|set(self.w.seed['modal_forms'])|set(self.w.seed['intent_forms'])
                if suffix and len(suffix)<=3 and sum(map(len,suffix))<=128 and all(w.isalpha() or w in {'°','/'} for w in suffix) and not any(w.lower() in reserved for w in suffix):
                    unit=' '.join(suffix)
                break
            if number is not None and unit is not None:return Number(number,unit)
            return open_attachment(owner,words,role+':'+str(exc),**({'value':Number(number)} if number is not None else {}))

    def quantity_bounds(self,lower_words,upper_words):
        """Decode two explicit endpoints, sharing only an omitted unit.

        The right endpoint's unit can scope a bare numeric left endpoint
        (20 to 35 grams). An explicit left unit is never replaced, and the
        native interval still checks dimensions, ordering and valid values.
        """
        upper=self.quantity(upper_words)
        try:lower=self.quantity(lower_words)
        except Gap:
            from .quantities import exact_number,split_quantity
            try:value=exact_number(lower_words)
            except ValueError:value=None
            if value is None and len(lower_words)==1:value=self.w.seed['numbers'].get(lower_words[0].lower())
            suffix=split_quantity(upper_words,self.w.seed.get('quantity_surfaces',{}))
            if value is None or suffix is None or not isinstance(upper,Number):raise
            lower=Number(value,upper.unit)
        return lower,upper

    def property_range(self,prop,words):
        """Use the existing property interval for an explicitly owned range."""
        low=[w.lower() for w in words]
        start=1 if low[:1] in (['from'],['between']) else 0
        separator='and' if low[:1]==['between'] else 'to'
        cuts=[i for i,w in enumerate(low) if w==separator]
        if not cuts:return None
        if len(cuts)!=1 or cuts[0]<=start or cuts[0]+1>=len(words):raise Gap('interval_boundary_unresolved')
        if any(w in {'or','if','unless','while','when','because','not'} for w in low):raise Gap('interval_endpoint_scope')
        i=cuts[0];lower,upper=self.quantity_bounds(words[start:i],words[i+1:])
        from .relational import report
        node=atom('property_interval',property=prop,lower=lower,upper=upper)
        if report(self.w,node)[0] is False:raise Gap('interval_incompatible_bounds')
        return node

    @traced('property_transition','words')
    def property_transition(self,prop,words,direction,text,query=False):
        """Bind source-owned ordered endpoints, retaining each local gap.

        A transition is not a range and neither endpoint is a current-state
        assertion. Native checks own dimension, direction and value validity.
        """
        from .reading import open_attachment
        from .relational import report
        low=[w.lower() for w in words]
        cuts=[i for i,w in enumerate(low) if w=='to']
        if low[:1]!=['from'] or len(cuts)!=1:raise Gap('transition_endpoint_boundary')
        i=cuts[0];chunks=(words[1:i],words[i+1:]);values=[]
        for role,chunk in zip(('initial','final'),chunks):
            if any(w.lower() in {'and','or','if','unless','because','while','when'} for w in chunk):
                raise Gap('transition_endpoint_scope')
            values.append(self.quantity_operand(chunk,prop,'transition_'+role,query=query))
        node=atom('property_transition',property=prop,initial=values[0],final=values[1],direction=Ref(direction,'change'))
        state,_,missing=report(self.w,node)
        if state is False:
            if query or not getattr(self.w,'active_reading',False):raise Gap('transition_incompatible',{'obligations':missing})
            return open_attachment(prop,words,'transition_incompatible',initial=values[0],final=values[1],
                                   direction=Ref(direction,'change'),relation=Ref('property_transition','relation'))
        return node

    def interval(self,subject,frame,tail,text,query):
        """Surface boundary extraction; the native interval owns all checks."""
        low=[w.lower() for w in tail]
        starts=[i for i,w in enumerate(low) if w in {'from','between'}]
        if len(starts)!=1:raise Gap('interval_boundary_unresolved')
        i=starts[0];sep='to' if low[i]=='from' else 'and'
        ends=[j for j in range(i+1,len(low)) if low[j]==sep]
        if len(ends)!=1 or i+1>=ends[0] or ends[0]+1>=len(low):raise Gap('interval_boundary_unresolved')
        from .relational import bind, property_dimension, report
        dimension=property_dimension(self.w,subject)
        if i:
            if low[0]!='in' or i<2:raise Gap('interval_property_boundary')
            d=Ref(self.kind(tail[1:i]),'kind')
            if dimension is not None and dimension!=d:raise Gap('interval_property_dimension_mismatch')
            prop=subject if dimension is not None else bind(self.w,d,subject,relation='property_of')
        elif dimension is not None:prop=subject
        else:raise Gap('interval_property_unresolved')
        j=ends[0];lower,upper=self.quantity_bounds(tail[i+1:j],tail[j+1:])
        node=atom(self.w.seed['frames'][frame]['interval_relation'],property=prop,lower=lower,upper=upper)
        if report(self.w,node)[0] is False:raise Gap('interval_incompatible_bounds')
        return node

    def state_variation(self,s,head,tail,text,query):
        spec=self.w.seed['frames'].get(self.w.forms.get(head),{}).get('state_range')
        if not spec:return None
        low=[w.lower() for w in tail];marker=spec['marker']
        if marker not in low:return None
        i=low.index(marker);dimension=spec['dimensions'].get(' '.join(low[:i]))
        if dimension is None:return None
        from .transitions import state_value
        from .grounding import constraints
        enum=self.w.seed['dimensions'][dimension];words=low[i+1:]
        if query or 'and' not in words or any(w in {'or',marker} for w in words):raise Gap('state_range_boundary')
        values=[];start=0
        for j in [k for k,w in enumerate(words) if w in {',','and'}]+[len(words)]:
            if j==start:
                if j<len(words) and words[j]=='and' and j>0 and words[j-1]==',':start=j+1;continue
                raise Gap('state_range_operand_missing')
            label=' '.join(words[start:j]);start=j+1
            value=Ref(enum.get('aliases',{}).get(label,label),enum['sort'])
            try:values.append(state_value(self.w.seed,dimension,value))
            except Gap:raise Gap('state_range_value_unresolved:'+label)
        if len(set(values))<2 or len(values)>16:raise Gap('state_range_cardinality')
        domain=Form('or',tuple(atom('state',subject=s,dimension=dimension,value=v) for v in dict.fromkeys(values)))
        node=atom('state_variation',subject=s,domain=domain)
        if not constraints(self.w,node):raise Gap('state_range_incompatible')
        return node

    def higher_order(self,s,head,tail,text,query,scoped):
        """An operator takes a situation operand; its controller is bound
        by the same nominal adapter. Never execute embedded consequences."""
        low=[w.lower() for w in tail]
        frame=self.w.forms.get(head);frame_spec=self.w.seed['frames'].get(frame,{})
        if query and tail==['\0answer'] and frame_spec.get('roles')=={'subject':'entity','effect':'meaning'}:
            return atom(frame,subject=s,effect=Var('answer','meaning'))
        for spec in self.w.seed.get('complement_operators',{}).values():
            if head not in spec['forms']:continue
            binders=[];generic=isinstance(s,Ref) and s.sort=='kind'
            if spec['content']=='appearance':
                cuts=[i for i,w in enumerate(low) if w in spec['marker'] and 0<i<len(low)-1]
                if not cuts:continue
                if len(cuts)!=1:raise Gap('complement_boundary_ambiguous')
                i=cuts[0];obj=self.operand(tail[:i],text,key='affected',binders=binders,owner=s,query=query,scoped=scoped,concept=True,as_kind=generic and tail[0].lower() in {'a','an'})
                qualities=tail[i+1:]
                if query and qualities==['like','\0answer']:content=Var('answer','meaning')
                else:
                    if not qualities or any(w.lower() not in self.w.seed['comparatives'] and w not in {',','and'} for w in qualities):raise Gap('comparison_grounding_unresolved')
                    comparisons=[self.w.seed['comparatives'][w.lower()] for w in qualities if w not in {',','and'}]
                    if not comparisons:raise Gap('comparison_grounding_unresolved')
                    nodes=[atom('relative_quality',dimension=d,direction=v) for d,v in comparisons]
                    content=nodes[0] if len(nodes)==1 else Form('and',tuple(nodes))
                effect=atom('appearance',subject=obj,content=content)
            elif spec['content']=='acquire_property':
                if len(low)<2 or 'property dimension' not in self.w.ancestors(low[-1]):continue
                obj=self.operand(tail[:-1],text,key='affected',binders=binders,owner=s,query=query,scoped=scoped,concept=True,as_kind=generic and tail[0].lower() in {'a','an'})
                effect=atom('acquire_property',subject=obj,property=Ref(low[-1],'kind'))
            elif spec['content']=='acquire_state':
                if not low:continue
                start=len(tail)-2 if len(tail)>1 and low[-2]=='not' else len(tail)-1
                if low[-1] not in self.w.seed['properties']:
                    # An unknown complement may be a state *or* a nominal
                    # modifier. Preserve a property hole only when the patient
                    # has an independent grounded boundary and the entire
                    # span is not already a licensed nominal.
                    if (query or start<=0 or not low[-1].isalpha() or low[-1] in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN
                            or low[-1] in self.w.seed['kinds'] or low[-1] in self.w.forms
                            or self.nominal_boundary(tail)):
                        continue
                    if not self.nominal_boundary(tail[:start]):
                        # A fully unfamiliar patient span cannot distinguish
                        # creation of a named thing from causing a new state.
                        # Expose the native result reading as a *candidate*,
                        # not a retained source claim or a lexical assertion.
                        if self.nominal_boundary(tail[:start],open_label=True):
                            obj=self.operand(tail[:start],text,key='affected',binders=binders,owner=s,
                                query=query,scoped=scoped,concept=True,as_kind=generic,allow_label=True)
                            condition=self.pred(obj,['is']+tail[start:],text,query,True)
                            from .grounding import compose_result
                            candidate=self.bind_arguments(compose_result(self.w,spec['relation'],s,obj,condition,causal=True),binders)
                            raise Gap('result_boundary_unresolved',{'surface':low[-1],
                                'patient_surface':' '.join(tail[:start]),'candidate_meaning':encode(candidate)})
                        continue
                if start==0:
                    if not query:raise Gap('causal_affected_role_unresolved')
                    obj=Var('affected','any')
                else:obj=self.operand(tail[:start],text,key='affected',binders=binders,owner=s,query=query,scoped=scoped,concept=True,as_kind=generic and tail[0].lower() in {'a','an'},allow_label=low[-1] in self.w.seed['properties'])
                condition=self.pred(obj,['is']+tail[start:],text,query,True)
                from .grounding import compose_result
                return self.bind_arguments(compose_result(self.w,spec['relation'],s,obj,condition,causal=True),binders)
            elif spec['content']=='controlled_transition':
                cuts=[i for i,w in enumerate(low) if w in spec['marker'] and 0<i<len(low)-1]
                if not cuts:continue
                if len(cuts)!=1:raise Gap('transition_boundary_ambiguous')
                i=cuts[0];generic=not self.w.chronological and (isinstance(s,Ref) and s.sort=='kind' or getattr(self.w,'descriptive_scope',False))
                obj=self.operand(tail[:i],text,key='affected',binders=binders,owner=s,query=query,scoped=scoped,concept=True,as_kind=generic)
                target=self.operand(tail[i+1:],text,key='target',binders=binders,owner=obj,query=query,scoped=True,concept=True,as_kind=not self.w.chronological)
                effect=atom('become',subject=obj,object=target)
                self.w.check_frame(effect)
            elif spec['content']=='controlled_clause':
                cuts=[i for i,w in enumerate(low) if w in spec['marker'] and 0<i<len(low)-1]
                if not cuts:continue
                if len(cuts)!=1:raise Gap('controlled_complement_boundary')
                i=cuts[0]
                obj=self.operand(tail[:i],text,key='affected',binders=binders,owner=s,query=query,scoped=True,concept=True,
                                 as_kind=not self.w.chronological)
                if query:effect=self.pred(obj,tail[i+1:],text,query,True)
                else:
                    from .composition import scoped_child
                    def controlled(tokens,owner):return self.pred(owner,tokens,text,False,True),False
                    effect,_=scoped_child(self,controlled,tail[i+1:],obj,'controlled_effect',no_witness=True)
            else:raise Gap('unknown_complement_operator')
            return self.bind_arguments(atom(spec['relation'],subject=s,effect=effect),binders)
        return None

    def nominal_boundary(self, words, *, open_label=False):
        """A possible *surface span*, not a claim about its type or identity.

        Unknown labels are permitted only at an explicit nominal boundary;
        arbitrary word sequences cannot masquerade as a grounded noun.
        """
        low=[w.lower() for w in words]
        if not low:return False
        if len(low)==1 and low[0] in PRONOUN:return True
        # A possessive determiner is a nominal boundary, not a possible
        # unknown verb. The existing possession decoder still establishes
        # the owner and the actual participant (or returns a gap).
        if len(low)>1 and low[0] in {'my','your','his','her','its','our','their'}:
            return self.nominal_boundary(['the',*words[1:]],open_label=open_label)
        marked=low[0] in ARTICLE
        bare=low[1:] if marked else low
        if not bare:return False
        if not self.w.chronological and len(bare)<=10:
            markers={'in','on','at'}|set(self.w.seed.get('nominal_participant_markers',{}))
            cuts=[i for i,w in enumerate(low) if 0<i<len(low)-1 and w in markers]
            passive=[i for i,w in enumerate(low[:-1]) if i>0 and w in self.w.seed.get('passive_forms',()) and low[i+1]=='by' and i+2<len(low)]
            if len(cuts)==1 and not passive:
                i=cuts[0]
                if self.nominal_boundary(words[:i],open_label=open_label) and self.nominal_boundary(words[i+1:],open_label=True):return True
            if len(passive)==1 and not cuts:
                i=passive[0]
                if self.nominal_boundary(words[:i],open_label=open_label) and self.nominal_boundary(words[i+2:],open_label=True):return True
        if len(bare)>4:return False
        label=self.nominal_label(bare,singular_marked=low[0] in {'a','an'})
        if label in self.w.seed['kinds'] or Ref(label,'kind') in self.w.kind_edges() or self.w.candidates(label):return True
        if not self.w.chronological:
            from .concepts import attestation
            if attestation(self.w,Ref(label,'kind')):return True
        if any(w in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN|{'not'} or w in self.w.seed['modal_forms'] for w in bare):return False
        from .nominals import shape
        spec=shape(self.w.seed,label)
        if spec and (spec['licensed'] or getattr(self.w,'active_reading',False) and not spec['blocked']):return True
        if not marked and all(w[:1].isupper() for w in words) and all(w.isalpha() for w in words):return True
        return (open_label and (marked or getattr(self.w,'active_reading',False) and 1<len(bare)<=3) and 1<=len(bare)<=3 and all(w.isalpha() for w in bare)
                and not any(w in self.w.forms for w in bare)
                and bare[-1] not in self.w.seed['properties'] and bare[-1] not in self.w.seed['modifiers'])

    def open_markers(self):
        markers={m for spec in self.w.seed['frames'].values() for m in spec.get('marked_roles',{})}
        markers.update(m for spec in self.w.seed['frames'].values() for item in spec.get('adjuncts',{}).values() for m in item.get('markers',()))
        markers.update(m for spec in self.w.seed.get('complement_operators',{}).values() for m in spec.get('marker',()))
        markers.update(m for spec in self.w.seed['frames'].values() for part in spec.get('pattern',[]) if isinstance(part,list) for m in part)
        return markers & FUNCTION_WORDS

    def argument_markers(self,tail,phrases=None):
        # Normalize only unambiguous functional marker aliases, not lexical senses.
        if phrases is None:
            choices={}
            for spec in self.w.seed['frames'].values():
                for k,v in spec.get('argument_phrases',{}).items():choices.setdefault(k,set()).add(v)
            phrases={k:next(iter(v)) for k,v in choices.items() if len(v)==1}
        result=[];i=0
        options=sorted(((k.split(),v) for k,v in phrases.items()),key=lambda x:-len(x[0]))
        while i<len(tail):
            match=next(((k,v) for k,v in options if [x.lower() for x in tail[i:i+len(k)]]==k),None)
            if match:result.append(match[1]);i+=len(match[0])
            else:result.append(tail[i]);i+=1
        return result

    def constituent_frontier(self, words, *, limit=12, max_cuts=6):
        """Return ascending (cut, structural evidence) hypotheses, never roles.

        Evidence reuses the marked-operand inventory, known finite/predicate
        forms and pronoun boundaries. A boundary inside an owned quotation or
        brackets, after ``of``, a relative marker or a coordinator, and
        immediately after a determiner is not a constituent boundary.
        """
        from .reading import RELATIVE, event_marker_inventory
        from .decoding_trace import quotation_regions
        low=[str(word).lower() for word in words]
        regions=quotation_regions(words)
        if regions is None:return [] # an unowned quotation is not a split point
        markers=event_marker_inventory(self)
        possessives={'my','your','his','her','its','our','their'}
        cuts=[];depth=0
        for i in range(1,min(len(low),limit)):
            word=low[i]
            if word in {'(',')'}:
                depth=max(0,depth+(1 if word=='(' else -1));continue
            if depth or any(start<i<=end for start,end in regions):continue
            if (word=='of' or word in {'and','or','nor','but',',',';',':'}
                    or word in RELATIVE):continue
            previous=low[i-1]
            if (previous in ARTICLE or previous in possessives
                    or previous=='of' or previous in RELATIVE
                    or previous in {'and','or','nor','but',',',';',':'}):continue
            evidence=None
            if word in markers:evidence='attachment_marker:'+word
            elif word in BE or word in HAVE or word in AUX:evidence='finite_form:'+word
            elif word in self.w.seed.get('modal_forms',{}):evidence='modal_form:'+word
            elif word in self.w.forms:evidence='predicate_form:'+word
            elif previous in PRONOUN:evidence='pronoun_boundary:'+previous
            if evidence is not None:cuts.append((i,evidence))
            if len(cuts)>=max_cuts:break
        return cuts

    def frontier_operand(self, words, text, *, validate=None, **options):
        """Return (value, consumed_count); the full operand wins before a split.

        Only active descriptive reading is eligible. After a non-blocking
        failure, at most six evidenced cuts are tried; every prefix must decode
        or become one pending nominal, satisfy native constraints and the
        caller's validation. Distinct successful meanings are ambiguous.
        """
        from .grounding import blocking_gap, constraints
        from .reasoning import semantic_key
        query=options.get('query',False)
        if (not words or query or self.w.chronological
                or not getattr(self.w,'active_reading',False)):
            value=self.operand(words,text,**options)
            return value,len(words)
        owner=options.get('binders')
        prior=len(owner) if owner is not None else 0
        def attempt(tokens,pending=False):
            trial=self.w.fork();gg=type(self)(trial)
            local=list(owner) if owner is not None else []
            opts=dict(options);opts['binders']=local
            try:
                try:value=gg.operand(tokens,text,**opts)
                except Gap:
                    if not pending:raise
                    # The failed operand may have mutated its trial; the
                    # pending constructor starts from the same clean branch.
                    trial=self.w.fork();gg=type(self)(trial)
                    local=list(owner) if owner is not None else []
                    opts=dict(options);opts['binders']=local
                    value=gg.pending_operand(tokens,opts)
                    if value is None:raise
                if not constraints(trial,value):raise Gap('constituent_frontier_constraints')
                if validate is not None:validate(trial,value)
            except Gap as exc:return None,exc
            return (value,local,trial),None
        result,error=attempt(words)
        if result is not None:
            value,local,trial=result
            self.w.__dict__.update(trial.__dict__)
            if owner is not None:owner.extend(local[prior:])
            return value,len(words)
        if blocking_gap(error):raise error
        successes=[]
        def bound_key(value,local):
            return (semantic_key(value),
                    tuple((variable.name,semantic_key(domain))
                          for variable,domain in local[prior:]))
        for cut,_evidence in self.constituent_frontier(words):
            result,cut_error=attempt(words[:cut],pending=True)
            if result is None:
                if blocking_gap(cut_error):raise cut_error
                continue
            value,local,trial=result
            # The bound meaning, not the bare value, distinguishes the
            # hypotheses: the same variable under different domains is not
            # one interpretation.
            successes.append((bound_key(value,local),value,local,trial,cut))
        if len({key for key,_,_,_,_ in successes})>1:
            raise Gap('constituent_frontier_ambiguous',{
                'resolution_status':'ambiguous',
                'candidates':[encode(value) for _,value,_,_,_ in successes],
                'domains':[[encode(domain) for _,domain in local[prior:]]
                           for _,_,local,_,_ in successes]})
        if not successes:raise error
        _key,value,local,trial,cut=successes[0]
        self.w.__dict__.update(trial.__dict__)
        if owner is not None:owner.extend(local[prior:])
        return value,cut

    def pending_nominal_eligible(self, label):
        """Whether the existing pending constructor may own this label.

        Returns (has_shape, eligible), mirroring pending()'s early exits so a
        later constructor cannot bypass a licensed, specialized or already
        grounded head.
        """
        from .nominals import shape, specialization, grounded_head
        spec=shape(self.w.seed,label)
        if spec is None:return False,False
        eligible=not (spec['licensed'] or specialization(self.w,label)
                      or grounded_head(self.w,{'reason':'unresolved_nominal_modifier',
                                               'detail':spec}))
        return True,eligible

    def pending_operand(self, words, options):
        """One bounded pending nominal for an unresolved prefix, or None.

        This reuses the existing nominal constructors: a known head suffix may
        keep an unknown determiner/modifier open, and a bounded article phrase
        may survive an unavailable taxonomy. No category, witness or role fit
        is asserted.
        """
        from .nominals import pending
        expected=options.get('expected','entity')
        if options.get('as_kind') or options.get('kind_literal') or not words:return None
        low=[str(word).lower() for word in words]
        label=' '.join(low[1:] if low[0] in ARTICLE else low)
        has_shape,eligible=self.pending_nominal_eligible(label)
        if has_shape:
            return pending(self.w,label,words,expected) if eligible else None
        if not self.owned_nominal_boundary(words):return None
        # A known article nominal keeps its native identity. Never hide a
        # known type incompatibility behind an unresolved nominal wrapper.
        identity=Ref(' '.join(low[1:] if low[0] in ARTICLE else low),'kind')
        if self.w.compatibility(identity,expected) is False:return None
        try:return self.retain_owned_subject(words)
        except Gap:return None

    def quantity_argument_start(self, words):
        """An independently recognizable scalar supplies a role boundary."""
        if len(words)<2:return False
        from .quantities import exact_number
        try:return exact_number(words[0]) is not None
        except ValueError:return False

    def owned_nominal_boundary(self, words):
        """Explicit bounded noun phrase; not evidence for its category."""
        low=[w.lower() for w in words]
        if len(low)<2 or len(low)>8 or low[0] not in ARTICLE:return False
        body=low[1:];reserved=(FUNCTION_WORDS|ARTICLE|BE|HAVE|AUX|PRONOUN|
                  set(self.w.forms)|set(self.w.seed['modal_forms']))-{'of'}
        if (any(not all(part.isalpha() for part in w.split('-')) or w in reserved for w in body) or
                body.count('of')>1 or body[0]=='of' or body[-1]=='of'):return False
        return True

    def retain_owned_subject(self, words):
        """A bounded source-owned nominal survives an unavailable taxonomy.

        Reuse the pending nominal rather than creating an asserted class or
        physical witness. Keep the original descriptor and candidate head.
        """
        if not self.owned_nominal_boundary(words):raise Gap('owned_subject_boundary_unresolved')
        from .reading import open_attachment
        low=[w.lower() for w in words];bare=low[1:]
        head=bare[bare.index('of')-1] if 'of' in bare else bare[-1]
        fields=dict(open_attachment(None,words,'owned_nominal').roles)
        fields.pop('reason',None)
        return atom('unresolved_nominal',**fields,identity=Ref(' '.join(bare),'kind'),
                    head=Ref(head,'kind'),expected=Ref('entity','kind'),conceptual=True)

    def quantitative_operand(self, words, owner, text, *, query=False):
        """Retain a quantity or measured nominal without assigning verb sense."""
        if query or self.w.chronological or not getattr(self.w,'active_reading',False) or not self.quantity_argument_start(words):return None
        low=[w.lower() for w in words]
        if low.count('to')==1 and not any(w in {'and','or','if','unless','before','after','when','while','not','because'} for w in low):
            i=low.index('to')
            if 0<i<len(words)-1:
                try:lower,upper=self.quantity_bounds(words[:i],words[i+1:])
                except Gap:return None
                # Bounds are retained as an argument of the unknown action.
                # A physical unit does not establish which property that
                # action reports, changes, consumes or merely mentions.
                from .reading import open_attachment
                from .quantities import quantity_unit
                from .relational import bind,report
                unit=quantity_unit(lower)
                candidates=[]
                if unit is not None and unit==quantity_unit(upper):
                    for name,expected in self.w.seed.get('property_units',{}).items():
                        if quantity_unit(Number(1,expected))!=unit:continue
                        try:
                            prop=bind(self.w,Ref(name,'kind'),owner,relation='property_of')
                            candidate=atom('property_interval',property=prop,lower=lower,upper=upper)
                            if report(self.w,candidate)[0] is not False:candidates.append(candidate)
                        except Gap:continue
                fields={'lower':lower,'upper':upper}
                if len(candidates)==1:fields['candidate']=candidates[0]
                elif candidates:fields['candidates']=Form('or',tuple(candidates))
                return open_attachment(owner,words,'quantity_interval_property_open',**fields)
        if any(w in {'and','or','if','unless','before','after','when','while','to','not','because'} for w in low):return None
        if 'of' in low:
            if low.count('of')!=1:return None
            from .reading import semantic_operand
            return semantic_operand(self,words,text,as_kind=True,allow_new=False)
        value=self.quantity_operand(words,owner,'open_quantity',query=query)
        return value if isinstance(value,Number) and value.unit else None

    def open_clause_cuts(self, words):
        """Generate missing predicate boundaries from nominal anchors.

        The language adapter supplies ordering and function words. A novel
        predicate is a hole, never a guessed synonym or executable frame.
        """
        low=[w.lower() for w in words];out=[]
        owned=set()
        for phrase in {p for spec in self.w.seed['frames'].values() for p in spec.get('argument_phrases',{})}:
            parts=phrase.split()
            for j in range(len(low)-len(parts)+1):
                if low[j:j+len(parts)]==parts:owned.update(range(j,j+len(parts)))
        for i in range(2,len(low)-1):
            if (low[i] in self.w.seed.get('predicate_particles',()) and low[i+1] in self.open_markers()
                    and low[i-1] not in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN
                    and self.nominal_boundary(words[:i-1],open_label=True)):
                owned.add(i)
        for i in range(1,min(len(words),12)):
            if i in owned:continue
            head=low[i];tail=words[i+1:]
            if (not head.isalpha() or head in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN|{'not'}
                    or head in self.w.seed['modal_forms'] or head in self.w.seed['properties']):continue
            # Known noun senses do not authorize an invented verb sense.
            # A reviewed action binding can still supply that alternative.
            if (head in self.w.seed['kinds'] or self.singular(head) in self.w.seed['kinds']) and head not in self.w.forms:continue
            if (getattr(self.w,'active_reading',False) and not self.w.chronological and
                    head.endswith(('s','ed')) and self.quantity_argument_start(tail) and
                    (self.owned_nominal_boundary(words[:i]) or self.nominal_boundary(words[:i],open_label=True))):
                out.append(i);continue
            if not self.nominal_boundary(words[:i],open_label=True):continue
            if tail and not self.nominal_boundary(tail,open_label=True):
                # An explicit final state can modify the preceding entity.
                n=2 if len(tail)>1 and tail[-2].lower()=='not' else 1
                result_shaped=len(tail)>n and tail[-1].lower() in self.w.seed['properties'] and self.nominal_boundary(tail[:-n],open_label=True)
                # A marked operand is independently testable by the same
                # native nominal/controlled-clause decoder. Do not demand a
                # complete noun phrase before allowing that candidate.
                marks=[w for w in self.argument_markers(tail)[:-1] if w.lower() in self.open_markers()]
                timed=self.w.chronological and len(tail)>=3 and tail[-3].lower()=='for' and tail[-1].lower() in self.w.seed['time_units'] and self.number(tail[-2].lower()) is not None and (len(tail)==3 or self.nominal_boundary(tail[:-3],open_label=True))
                # A delimited object list or repeated time unit can supply
                # argument-boundary evidence without a closed noun phrase.
                active=getattr(self.w,'active_reading',False) and not self.w.chronological
                tl=[v.lower() for v in tail]
                listed=active and ',' in tl and ('and' in tl or 'or' in tl)
                cadence=active and len(tl)>2 and tl[-2]=='each' and tl[-1] in self.w.seed['time_units']
                reciprocal=(active and len(tl)==3 and tl[1:] in (['one','another'],['each','other'])
                            and tl[0].isalpha() and tl[0] not in BE|HAVE|AUX|PRONOUN|set(self.w.seed['modal_forms']))
                if not result_shaped and not marks and not timed and not listed and not cadence and not reciprocal:continue
            # No evidence for the verb/noun boundary in a bare new phrase.
            if not tail and low[0] in ARTICLE and not getattr(self.w,'active_reading',False) and not self.nominal_boundary(words[:i]):continue
            out.append(i)
        return out

    def unknown_predicate(self,s,head,tail,text,query,scoped,*,_reconcile=True):
        if head in FUNCTION_WORDS:raise Gap('function_word_in_predicate:'+head)
        if not head.isalpha():raise Gap('unknown_action:'+head)
        if _reconcile:
            from .lexical_reconciliation import rank_forms,record_selection,MIN_SCORE,MIN_MARGIN
            from .reasoning import semantic_key
            from .grounding import blocking_gap
            ranked=rank_forms(self.w,head,category='action');viable=[]
            # Native valency is evidence for lexical access. A nearby CREATE
            # form cannot win an intransitive slot merely through spelling;
            # an owned, still-open intransitive predicate remains a candidate.
            for proposal in ranked:
                if proposal['target']==head:break
                minimum=MIN_SCORE-.05 if proposal['basis'].startswith('owned_encounter:') else MIN_SCORE
                if proposal['score']<minimum:continue
                trial=self.w.fork();g=type(self)(trial);target=proposal['target']
                try:
                    node=(g.pred(s,[target]+tail,text,query,scoped) if target in trial.forms
                          else g.unknown_predicate(s,target,tail,text,query,scoped,_reconcile=False))
                except Gap as exc:
                    if blocking_gap(exc):raise
                    continue
                viable.append((proposal,node,trial))
            if viable:
                first,node,trial=viable[0]
                close=[row for row in viable if first['score']-row[0]['score']<MIN_MARGIN]
                if len({semantic_key(row[1]) for row in close})==1:
                    record_selection(trial,{**first,'role_conditioned':True,'candidates':ranked})
                    self.w.__dict__.update(trial.__dict__)
                    return node
                # A role-valid tie remains a finite lexical interpretation,
                # even though its native predicate is still left open. The
                # fallback carrier must not erase these useful alternatives.
                record_selection(self.w,{'source':head,'target':None,
                    'category':'action','basis':'competing_forms',
                    'approximate':True,'selection':'unresolved','role_conditioned':True,
                    'candidates':[{**proposal,'meaning':encode(value)}
                                  for proposal,value,_ in close]})
        # Only a bounded argument shape is retained. Complex unknown syntax
        # stays unresolved rather than being converted to invented referents.
        # A duration qualifies the reported interaction, not a noun or an
        # inferred occurrence. Use the same native quantity algebra for known
        # and open meanings. Keep temporal scope on the original fragment.
        duration=None
        if self.w.chronological and len(tail)>=3 and tail[-3].lower()=='for' and tail[-1].lower() in self.w.seed['time_units']:
            from .quantities import canonical
            duration=canonical(self.quantity(tail[-2:]))
            if not isinstance(duration,Number) or duration.unit!='s' or duration.value<=0:raise Gap('invalid_action_duration')
            tail=tail[:-3]
        measured=self.quantitative_operand(tail,s,text,query=query)
        if measured is not None:
            return atom('unresolved_action',surface=head,subject=s,object=measured)
        proposals=[]
        for c in word_candidates(self.w,head):
            trial=self.w.fork()
            try:
                n=Grounder(trial).frame_arguments(s,c['frame'],tail,text,query,scoped)
                def unresolved_action(value):
                    if isinstance(value,Form) and value.op=='exists':
                        return Form('exists',(unresolved_action(value.args[0]),),value.var,value.domain)
                    if not isinstance(value,Atom):raise Gap('unknown_action_scope')
                    return atom('unresolved_action',surface=head,**dict(value.roles),**({'duration':duration} if duration is not None else {}))
                proposals.append((unresolved_action(n),trial))
            except Gap:pass
        if proposals:
            from .reasoning import semantic_key
            keys={semantic_key(node) for node,_ in proposals}
            if len(keys)!=1:raise Gap('unknown_action:'+head)
            node,trial=proposals[0];self.w.__dict__.update(trial.__dict__);return node
        else:
            roles={'subject':s};binders=[];tail=self.argument_markers(tail)
            if duration is not None:roles['duration']=duration
            if tail:
                n=2 if len(tail)>1 and tail[-2].lower()=='not' else 1
                state_tail=len(tail)>n and tail[-1].lower() in self.w.seed['properties'] and self.nominal_boundary(tail[:-n],open_label=True)
                operand=tail[:-n] if state_tail else tail
                if not self.nominal_boundary(operand,open_label=True):
                    # Preserve a controlled/marked attachment in its own
                    # scope without selecting a lexical relationship. A
                    # uniquely placed marker is necessary but never enough
                    # to certify the underlying action.
                    if query or self.w.chronological:raise Gap('unknown_action:'+head)
                    positions=[i for i,w in enumerate(tail[:-1]) if w.lower() in self.open_markers()]
                    # An infinitival delimiter after a nominal relative owns
                    # its complement; any earlier prepositions may be inside
                    # that nominal, not independent action slots.
                    control=[i for i in positions if tail[i].lower()=='to' and i>0 and tail[i+1].lower().isalpha() and (tail[i+1].lower() in self.w.forms or tail[i+1].lower() not in self.w.seed['kinds'] and tail[i+1].lower() not in FUNCTION_WORDS and tail[i+1].lower() not in self.w.seed['modifiers'] and tail[i+1].lower() not in self.w.seed['properties'])]
                    if len(control)==1:
                        i=control[0];trial=self.w.fork();gg=type(self)(trial)
                        try:
                            obj=gg.np(tail[:i],text,concept=True,as_kind=True,allow_new=False)
                            from .composition import scoped_child
                            effect,_=scoped_child(gg,lambda tokens,owner:(gg.pred(owner,tokens,text,False,True),False),tail[i+1:],obj,'open_controlled_content',no_witness=True)
                            node=atom('unresolved_action',surface=head,subject=s,object=obj,content=effect)
                            self.w.__dict__.update(trial.__dict__);return node
                        except Gap:pass
                    if len(positions)!=1:raise Gap('unknown_action:'+head)
                    i=positions[0];trial=self.w.fork();gg=type(self)(trial)
                    try:
                        if i:roles['object']=gg.np(tail[:i],text,concept=True,as_kind=True,allow_new=False)
                        value=gg.np(tail[i+1:],text,concept=True,as_kind=True,allow_new=False,allow_label=gg.nominal_boundary(tail[i+1:],open_label=True))
                    except Gap:raise Gap('unknown_action:'+head)
                    roles['attachment']=atom('marked_argument',marker=tail[i].lower(),value=value)
                    self.w.__dict__.update(trial.__dict__)
                    return atom('unresolved_action',surface=head,**roles)
                from .grounding import conceptual_operand
                generic=conceptual_operand(self.w,s) and not self.w.chronological
                roles['object']=self.operand(operand,text,key='object',binders=binders,owner=s,
                    query=query,scoped=scoped,as_kind=generic,concept=generic,allow_label=True)
                # A post-verbal spatial PP may describe the action or the
                # object. Keep the marker unowned until the missing action's
                # semantics or a clarification selects its role.
                value=roles['object']
                if not query and not self.w.chronological and isinstance(value,Atom) and value.predicate=='located' and dict(value.roles)['relation']==Ref('in','spatial'):
                    location=dict(value.roles);roles['object']=location['subject']
                    roles['attachment']=atom('marked_argument',marker='in',value=location['location'])
                if state_tail:roles['condition']=self.pred(roles['object'],['is']+tail[-n:],text,query,True)
            return self.bind_arguments(atom('unresolved_action',surface=head,**roles),binders)

    @traced('role_binding','tail')
    def frame_arguments(self,s,frame,tail,text,query,scoped,*,surface=None):
        spec=self.w.seed['frames'][frame]; roles={spec.get('surface_subject','subject'):s}; pos=0;binders=[]
        from .grounding import conceptual_operand
        generic=not self.w.chronological and (conceptual_operand(self.w,s) or getattr(self.w,'descriptive_scope',False))
        marked=spec.get('marked_roles')
        if marked and tail and tail[0].lower() in marked:
            from .transitions import role_types
            types=role_types(spec);cuts=[i for i,w in enumerate(tail) if w.lower() in marked]
            for i,end in zip(cuts,cuts[1:]+[len(tail)]):
                role=marked[tail[i].lower()]
                if role in roles or i+1==end:raise Gap('marked_role_boundary:'+role)
                if (query and tail[i+1:end]==['\0answer']
                        and role in set(spec.get('kind_roles',()))|set(spec.get('concept_roles',()))):
                    roles[role]=Var('answer','any')
                    continue
                roles[role]=self.operand(tail[i+1:end],text,key=role,binders=binders,owner=s,
                    expected=types[role],query=query,scoped=scoped,concept=generic or role in spec.get('concept_roles',()),
                    as_kind=generic,kind_literal=role in spec.get('category_roles',()))
            node=atom(frame,**roles);self.w.check_frame(node);return self.bind_arguments(node,binders)
        # A maintained/result condition is a meaning-valued argument, not a
        # postcondition to execute merely because the phrase was mentioned.
        if spec.get('state_complement'):
            object_role,condition_role=spec['state_complement']
            if not tail:raise Gap('state_complement_missing:'+frame)
            if object_role=='subject':obj=s;condition=tail
            else:
                start=len(tail)-2 if len(tail)>1 and tail[-2].lower()=='not' else len(tail)-1
                if start==0:
                    if not query or tail[-1].lower() not in self.w.seed['properties']:raise Gap('state_complement_missing:'+frame)
                    obj=Var('affected','any')
                else:obj=self.operand(tail[:start],text,key=object_role,binders=binders,owner=s,expected=spec['roles'][object_role],query=query,scoped=scoped,
                                     concept=object_role in spec.get('concept_roles',()),as_kind=generic and tail[0].lower() in {'a','an'},
                                     kind_literal=object_role in spec.get('category_roles',()),allow_label=self.nominal_boundary(tail[:start],open_label=True))
                condition=tail[start:]
            from .grounding import compose_result
            node=compose_result(self.w,frame,s,obj,self.pred(obj,['is']+condition,text,query,True))
            return self.bind_arguments(node,binders)
        # Seeded manner meanings are optional typed operands of the same frame.
        # They do not change the patient's physical state.
        adverbials={word:(role,value) for role,item in spec.get('adjuncts',{}).items()
                    for word,value in item.get('adverbials',{}).items()}
        # Unmarked typed adjuncts may occur at a predicate boundary, not just
        # at sentence end. Do not strip words inside a nominal operand.
        while tail:
            marked_start=(not spec['pattern'] or len(tail)>1 and
                (tail[1].lower() in self.w.seed.get('deictic_place_adverbials',{})
                 or isinstance(spec['pattern'][0],list) and tail[1].lower() in spec['pattern'][0]))
            index=-1 if tail[-1].lower() in adverbials else 0 if marked_start and tail[0].lower() in adverbials else None
            if index is None:break
            from .model import decode
            role,value=adverbials[tail[index].lower()];value=decode(value)
            if role in roles and roles[role]!=value:raise Gap('conflicting_action_adjunct:'+role)
            roles[role]=value;tail=tail[:-1] if index==-1 else tail[1:]
        # Optional, typed arguments keep one action identity. The required
        # role projection is licensed by the native contract, not string matching.
        # Multi-token functional markers expose the same native role as
        # single-token markers. Normalize before slicing the owned operands.
        phrases=spec.get('argument_phrases',{})
        rewritten=False
        if phrases:
            normalized=self.argument_markers(tail,phrases)
            # A multi-token alias merge changes token identity; the frontier
            # may not cut through an operand whose surface was rewritten.
            rewritten=(len(normalized)!=len(tail)
                       or any(a!=b for a,b in zip(normalized,tail)))
            tail=normalized
        marks={m:role for role,item in spec.get('adjuncts',{}).items() for m in item['markers']}
        cuts=[(i,marks[w.lower()]) for i,w in enumerate(tail) if w.lower() in marks]
        if cuts:
            if len({r for _,r in cuts})!=len(cuts) or any(r in roles for _,r in cuts):raise Gap('duplicate_action_adjunct')
            # A leading optional adjunct must stop at the explicitly marked
            # required role. Otherwise WITH X IN Y consumes the place inside
            # the companion, then leaves the native frame without its IN Y.
            # Only an actual contract delimiter licenses this boundary; do
            # not guess where an unmarked nominal object might begin.
            required_start=None
            if cuts[0][0]==0 and spec['pattern'] and isinstance(spec['pattern'][0],list):
                required_markers=set(spec['pattern'][0])
                boundaries=[j for j,w in enumerate(tail) if j>0 and w.lower() in required_markers]
                if len(boundaries)==1:required_start=boundaries[0]
                elif boundaries:raise Gap('ambiguous_role_boundary:'+frame)
            for j,(i,role) in enumerate(cuts):
                end=cuts[j+1][0] if j+1<len(cuts) else len(tail)
                if required_start is not None and i<required_start<end:end=required_start
                span=tail[i+1:end]
                if query and span==['\0answer']:
                    roles[role]=Var('answer','any')
                    continue
                before=self.w.fork()
                try:roles[role]=self.operand(span,text,key=role,binders=binders,owner=s,expected=spec['adjuncts'][role]['kind'],query=query,scoped=scoped,concept=True,as_kind=generic and role in spec.get('kind_roles',()),kind_literal=role in spec.get('category_roles',()))
                except Gap as exc:
                    from .grounding import blocking_gap
                    if query or self.w.chronological or not getattr(self.w,'active_reading',False) or blocking_gap(exc):raise
                    self.w.__dict__.update(before.__dict__)
                    from .reading import owned_event_operand,owned_nominal_hole
                    try:roles[role]=owned_event_operand(self,span,text,expected=spec['adjuncts'][role]['kind'])
                    except Gap as child_failure:
                        if blocking_gap(child_failure):raise
                        roles[role]=owned_nominal_hole(self,span,spec['adjuncts'][role]['kind'])
            if required_start is None:tail=tail[:cuts[0][0]]
            else:
                trailing=next((i for i,_ in cuts if i>required_start),len(tail))
                tail=tail[required_start:trailing]
        pattern=spec['pattern']
        frontier_base=None
        for i,part in enumerate(pattern):
            if isinstance(part,list):
                if pos>=len(tail) or tail[pos].lower() not in part:
                    following=pattern[i+1] if i+1<len(pattern) else None
                    deictic=(len(tail[pos:])==1 and tail[pos].lower() in self.w.seed.get('deictic_place_adverbials',{}))
                    if deictic and isinstance(following,str) and spec['roles'].get(following)=='place':continue
                    raise Gap('frame_separator:'+frame)
                pos+=1;continue
            nextpart=pattern[i+1] if i+1<len(pattern) else None
            stop=len(tail)
            if isinstance(nextpart,list):
                indices=[j for j in range(pos,len(tail)) if tail[j].lower() in nextpart]
                if len(indices)!=1:raise Gap('ambiguous_role_boundary:'+frame)
                stop=indices[0]
            if spec['roles'][part]=='meaning':
                if query and tail[pos:stop]==['\0answer']:roles[part]=Var('answer','meaning')
                else:
                    clause=tail[pos:stop]
                    if clause and clause[0].lower()=='that':clause=clause[1:]
                    if not clause:raise Gap('clause_complement_required:'+frame)
                    from .composition import compose
                    prior=set(self.w.entities)
                    # Attributed content has its own participants. A generic
                    # antecedent from the enclosing clause cannot own a
                    # pronoun inside a say/believe complement.
                    prior_antecedents=getattr(self.w,'generic_antecedents',None)
                    had_antecedents='generic_antecedents' in self.w.__dict__
                    self.w.__dict__.pop('generic_antecedents',None)
                    try:meaning,done=compose(self,clause,text,query) or self.clause(clause,text,query)
                    finally:
                        if had_antecedents:self.w.generic_antecedents=prior_antecedents
                        else:self.w.__dict__.pop('generic_antecedents',None)
                    if set(self.w.entities)!=prior:raise Gap('scoped_clause_witness_unresolved')
                    roles[part]=Form('past',(meaning,)) if done else meaning
            else:
                chunk=tail[pos:stop];low_chunk=[w.lower() for w in chunk]
                if (query and chunk==['\0answer']
                        and part in set(spec.get('kind_roles',()))|set(spec.get('concept_roles',()))):
                    # The role contract admits native descriptions as well as
                    # individual identities. Keep its answer variable broad
                    # enough to return that typed description; the enclosing
                    # native role still supplies the compatibility constraint.
                    roles[part]=Var('answer','any');pos=stop
                    continue
                place=(self.w.seed.get('deictic_place_adverbials',{}).get(low_chunk[0])
                       if len(low_chunk)==1 and spec['roles'][part]=='place' else None)
                if place and place.get('anchor')=='subject':
                    # A deictic destination is a typed description relative to
                    # its actual controller, not a new shared place identity.
                    roles[part]=atom('contextual_place',anchor=s,
                        relation=Ref(place['relation'],'place_context'))
                    pos=stop
                    continue
                # Explicit indefinite role pairs are local binders, not two
                # kinds named 'one place' and 'another'. The native frame
                # must require the operands to be distinct. No witness is made.
                if generic and low_chunk[:1]==['one'] and len(chunk)>1 and any(part in pair for pair in spec.get('distinct',())):
                    if not any(w.lower()=='another' for w in tail[stop:]):raise Gap('unpaired_role_quantifier')
                    domain=self.np(chunk[1:],text,as_kind=True,concept=True,allow_new=False,query=query)
                    if self.w.compatibility(domain,spec['roles'][part]) is not True:raise Gap('role_domain_unresolved:'+part)
                    value=Var('@role:'+part,'entity');binders.append((value,domain));roles[part]=value
                elif low_chunk[:1]==['another']:
                    pairs=[(v,d) for v,d in binders if v.name.startswith('@role:') and any(set(pair)=={v.name[6:],part} for pair in spec.get('distinct',()))]
                    if not generic or len(pairs)!=1:raise Gap('distinct_role_antecedent_unresolved')
                    prior,domain=pairs[0]
                    if len(chunk)>1:
                        other=self.np(chunk[1:],text,as_kind=True,concept=True,allow_new=False,query=query)
                        if other!=domain:raise Gap('distinct_role_domain_unresolved')
                    if self.w.compatibility(domain,spec['roles'][part]) is not True:raise Gap('role_domain_unresolved:'+part)
                    value=Var('@role:'+part,'entity');binders.append((value,domain));roles[part]=value
                else:
                    options=dict(key=part,binders=binders,owner=s,expected=spec['roles'][part],query=query,scoped=scoped,concept=part in spec.get('concept_roles',()) or getattr(self.w,'active_reading',False) and generic,relation=spec.get('relational_arguments',{}).get(part),kind_literal=part in spec.get('category_roles',()),as_kind=generic and (part in spec.get('kind_roles',()) or part in spec.get('concept_roles',()) and bool(chunk) and (chunk[0].lower() in ARTICLE or chunk[0]==chunk[0].lower())))
                    if getattr(self.w,'active_reading',False) and generic and not query and any(w in {'and','or'} for w in low_chunk):
                        # A coordinated nominal belongs to the existing native
                        # collection algebra, not an opaque compound label.
                        options.update(concept=True,as_kind=True)
                    if (i==len(pattern)-1 and not rewritten
                            and getattr(self.w,'active_reading',False)
                            and not query and not self.w.chronological):
                        # Only the final pattern part may end early at an
                        # evidenced constituent boundary. The remainder block
                        # below still owns the unconsumed suffix.
                        frontier_base=self.w.fork()
                        def valid(branch,value):
                            branch.check_frame(atom(frame,**{**roles,part:value}))
                        roles[part],consumed=self.frontier_operand(
                            chunk,text,validate=valid,**options)
                        stop=pos+consumed
                    else:
                        # A scoped action with a delimited but ungrounded adjunct
                        # should keep the known action and role, not lose its root.
                        # Do not project a bare action, occurrence, or modal sense.
                        markers=[j for j,w in enumerate(low_chunk) if w in {'with','without'}]
                        recover=(not query and scoped and self.w.chronological and pattern==['object'] and set(spec['roles'])=={'subject','object'} and set(roles)=={'subject'} and not self.w.seed.get('surface_role_defaults',{}).get(surface) and not self.w.seed.get('action_role_domains',{}).get(surface) and not binders and len(markers)==1 and 0<markers[0]<len(chunk)-1 and self.nominal_boundary(chunk[:markers[0]]))
                        before=self.w.fork() if recover else None
                        try:roles[part]=self.operand(chunk,text,**options)
                        except Gap as exc:
                            if before is None or not str(exc).startswith(('nominal_scope_unresolved','unresolved_nominal','nominal_budget','invalid_kind')):raise
                            j=markers[0];g=type(self)(before);local=[]
                            value=g.operand(chunk[:j],text,**{**options,'binders':local})
                            content=atom(frame,**{**roles,part:value});before.check_frame(content)
                            from .grounding import constraints
                            if not constraints(before,g.bind_arguments(content,local)):raise Gap('incompatible_roles')
                            self.w.__dict__.update(before.__dict__)
                            return atom('unresolved_fragment',subject=s,content=g.bind_arguments(content,local),surface=' '.join(chunk[j:]),reason='action_attachment_unresolved')
            pos=stop
        remainder=tail[pos:] if pos!=len(tail) else ()
        defaults=self.w.seed.get('surface_role_defaults',{}).get(surface,{})
        if defaults.get('frame')==frame:
            from .model import decode
            for role,value in defaults['roles'].items():
                value=decode(value)
                if role in roles and roles[role]!=value:raise Gap('lexical_role_conflict:'+role)
                roles.setdefault(role,value)
        try:
            node=atom(frame,**roles);self.w.check_frame(node)
            if self.w.seed.get('action_role_domains',{}).get(surface):
                from .relational import kind_evidence
                for role,expected in self.w.seed['action_role_domains'][surface].items():
                    value=roles.get(role);typed=dict(binders).get(value,value)
                    if isinstance(typed,Atom) and typed.predicate=='possessed':typed=dict(typed.roles)['subject']
                    if kind_evidence(self.w,typed,expected,self.w.step)[0] is not True:
                        raise Gap('lexical_action_domain_unresolved',{'surface':surface,'role':role,'expected':expected,'operand':encode(value)})
        except Gap:
            # A committed frontier branch is not a source meaning if the
            # complete frame fails its later native checks.
            if frontier_base is not None:self.w.__dict__.update(frontier_base.__dict__)
            raise
        if not query and not self.w.chronological and not binders:
            from .situations import qualified
            for role,value in roles.items():
                if role=='subject' or role in spec.get('local_patient_roles',()) or not isinstance(value,Atom) or value.predicate!='located':continue
                loc=dict(value.roles)
                if loc['relation']!=Ref('in','spatial') or not isinstance(loc['location'],Ref):continue
                alternate=qualified(atom(frame,**{**roles,role:loc['subject']}),place=loc['location'])
                return atom('unresolved_fragment',subject=s,content=node,alternative=alternate,
                            surface=' '.join(str(w) for w in tail),reason='spatial_attachment_ambiguous')
        if remainder:
            # A complete licensed head survives an argument this frame could
            # not consume. The remainder stays an owned open obligation, and
            # the enclosing modal/negation envelope is composed by the caller.
            # Queries remain strict: an unconsumed query argument is no fact.
            if query:raise Gap('unconsumed_action_arguments:'+frame)
            from .reading import event_marked_arguments, open_attachment
            from .grounding import blocking_gap
            extra=None;branch=None
            if 'attachment' not in roles:
                # The marked operand is an optional suffix. Decode it on a
                # branch so a discarded attachment cannot leave mentions or
                # other side effects behind.
                branch=self.w.fork();gg=type(self)(branch)
                try:extra=event_marked_arguments(gg,remainder,text)
                except Gap as exc:
                    if blocking_gap(exc):raise
                    extra=None
                if scoped and branch.entities!=self.w.entities:extra=None
            content=self.bind_arguments(node,binders)
            if extra and set(extra)<={'attachment'}:
                # The marker and its operand are owned by the same nominal
                # algebra as any other marked argument. The frame has no
                # declared attachment role, and an extra role must not be
                # invented. A fully grounded marked reference is supportive
                # context for the action, so it is logged as a decision and
                # does not restrict the head. An ungrounded one stays open.
                marked=extra['attachment'];value=dict(marked.roles).get('value')
                from .grounding import atoms as meaning_atoms, constraints
                from .reasoning import free_vars
                def references(n):
                    from .model import Ref
                    if isinstance(n,Ref):yield n
                    elif isinstance(n,Atom):
                        for _,child in n.roles:yield from references(child)
                    elif isinstance(n,Form):
                        for child in n.args:yield from references(child)
                        yield from references(n.domain)
                def attested_ref(ref):
                    # A kind label may be a hypothesis; an entity must
                    # actually exist in this source world.
                    if ref.sort=='entity':return ref in self.w.entities
                    if ref.sort!='kind':return True
                    return ref.name in self.w.seed['kinds'] or ref in self.w.kind_edges()
                attested=all(attested_ref(ref) for ref in references(value)) if value is not None else False
                grounded=(value is not None and attested and not free_vars(value)
                          and not any(a.predicate.startswith('unresolved_')
                                      for a in meaning_atoms(value))
                          and constraints(branch if branch is not None else self.w,value))
                if grounded:
                    # The raw source keeps the phrase; the action core is the
                    # meaning. No invented role and no structural question.
                    # A place-compatible adjunct is an explicit situation
                    # qualifier, not a method or a frame role. The operand's
                    # own supported type must agree; the marker alone is not
                    # evidence ("from Dana" or "in five minutes" stays out).
                    marker=str(dict(marked.roles).get('marker'))
                    from .relational import kind_evidence
                    view=branch if branch is not None else self.w
                    if (marker in PLACE_MARKERS and isinstance(value,Ref)
                            and kind_evidence(view,value,'place',self.w.step)[0] is True):
                        if branch is not None:self.w.__dict__.update(branch.__dict__)
                        self.w.interpretation_refs.append('adjunct:place:'+marker+':'+value.name)
                        return qualified(content,False,place=value)
                    return content
                if branch is not None:self.w.__dict__.update(branch.__dict__)
                return open_attachment(s,remainder,'action_attachment_unresolved',
                                       content=content,attachment=marked)
            return open_attachment(s,remainder,'action_attachment_unresolved',content=content)
        return self.bind_arguments(node,binders)
    def reading_property_reply(self,words,text):
        """Bind a value or owned pronoun clause to its selected native bearer.

        The question supplies the participant, not a lexical equivalence for
        its unfamiliar property. Whole clauses and marked force keep their
        ordinary candidates; only one value and its explicit negation are
        completed here, without rewriting the raw source.
        """
        context=getattr(self.w,'reading_reply_context',None)
        if (not isinstance(context,dict) or context.get('kind') not in {'reading_property','reading_relationship','reading_structure'}
                or not getattr(self.w,'active_reading',False) or self.w.chronological
                or not self._owns_source(words,text,getattr(self.w,'_decode_owned_span',None))
                or text.rstrip().endswith('?')
                or any(getattr(self.w,k,False) for k in ('descriptive_scope','instructional_scope','functional_scope','inquiry_scope','conditional_participants'))):
            return None
        from .clarification import (reading_reply_operand,reading_reply_scoped,
                                    reading_reply_reference_length,reading_reply_requires_scope)
        from .model import decode
        low=[word.lower() for word in words]
        owned=bool(context.get('topic',{}).get('source_owner'))
        prefix=reading_reply_reference_length(self.w,words) if owned else None
        clause=prefix is not None and len(words)>prefix
        negative=low[:1]==['not'];values=low[1:] if negative else low
        if not clause and (context['kind']!='reading_property' or len(values)!=1 or values[0] not in self.w.seed['properties']):return None
        # The ordinary clause decoder already uses the selected unscoped
        # reference through np(). A duplicate candidate would differ only in
        # discourse bookkeeping. This completion path is for a supplied
        # value or a controller that must retain its surrounding native scope.
        if clause and not isinstance(decode(context['topic']['value']),Var) and not reading_reply_requires_scope(self.w):return None
        target=reading_reply_operand(self.w)
        if target is None:return None
        if clause:
            if low[0] in {'he','she'} and self.w.compatibility(target,'person') is not True:
                raise Gap('meaning_topic_role_mismatch')
            node=self.pred(target,words[prefix:],text)
        else:
            node=self.property_state(target,values[0])
            if negative:node=Form('not',(node,))
        node=reading_reply_scoped(self.w,node)
        self.w.mention(target);self.w.focus=target if isinstance(target,Ref) else None;self.w.meaning_focus=None
        self.w.remember_discourse(node,focus=target if isinstance(target,Ref) else None)
        return node,False

    def reading_category_reply(self,words,text):
        """Complete only the category operand of a retained chat question.

        The source unit owns its untouched nominal text. The validated reply
        context supplies the named subject and relation; an ordinary fragment
        or a later unit has no such context. This remains an ordinary native
        interpretation candidate, with the same ambiguity and source admission.
        """
        context=getattr(self.w,'reading_reply_context',None)
        if (not isinstance(context,dict) or context.get('kind')!='reading_category'
                or not getattr(self.w,'active_reading',False) or self.w.chronological
                or not self._owns_source(words,text,getattr(self.w,'_decode_owned_span',None))
                or text.rstrip().endswith('?')
                or any(getattr(self.w,k,False) for k in ('descriptive_scope','instructional_scope','functional_scope','inquiry_scope','conditional_participants'))):
            return None
        from .model import decode
        target=decode(context.get('value'))
        if not isinstance(target,Ref) or target.sort!='kind':return None
        if len(words)==1 and words[0].lower() in PRONOUN:return None
        if not self.nominal_boundary(words,open_label=True):return None
        node=self.nominal_classification(target,words,text,allow_label=True)
        self.w.focus=target;self.w.meaning_focus=None
        self.w.remember_discourse(node,focus=target)
        return node,False

    def _owns_source(self,words,text,span=None):
        """True when words are the whole source or its exact owned slice."""
        if span is None:return list(words)==self.tokens(text)
        start,end=span
        if not words or not all(hasattr(w,'source') and w.source==text for w in words):return False
        if words[0].start!=start or words[-1].end!=end:return False
        return [str(w) for w in words]==[str(t) for t in self.tokens(text[start:end])]

    def _clause_initial_epistemic(self,words,text,query,reader=None):
        """A seeded epistemic adverb before the subject owns the whole clause.

        The native ``possible`` operator is the same one used after a copula;
        this adapter only supplies its clause-initial position. The comma is
        punctuation of the same scope, not a discourse-address boundary. The
        complete remainder is decoded before the operator is applied, so no
        part of the clause is left outside it.
        """
        if query or self.w.chronological or len(words)<2:return None
        low=[w.lower() for w in words]
        spec=self.w.seed.get('epistemic_adverbs',{}).get(low[0])
        if spec is None:return None
        rest=words[1:]
        if rest and str(rest[0])==',':rest=rest[1:]
        if not rest:return None
        trial=self.w.fork()
        try:
            gg=type(self)(trial)
            span=((rest[0].start,rest[-1].end)
                  if all(hasattr(w,'source') and w.source==text for w in rest)
                  else None)
            prior_span=trial.__dict__.get('_decode_owned_span')
            had_span='_decode_owned_span' in trial.__dict__
            if span is not None:trial._decode_owned_span=span
            try:
                content,occurrence=(reader(gg,rest) if reader is not None
                                    else gg.decode_words(rest,text,query))
            finally:
                if had_span:trial._decode_owned_span=prior_span
                else:trial.__dict__.pop('_decode_owned_span',None)
        except Gap:return None
        operator=spec['operator']
        trial.interpretation_refs.append(
            'seed:epistemic_context:'+low[0]+':'+operator)
        self.w.__dict__.update(trial.__dict__)
        # An epistemic operator is never an occurrence, even when its
        # complement is a completed action. The past scope moves inside.
        if occurrence and not (isinstance(content,Form) and content.op in {'past','perfect'}):
            content=Form('past',(content,))
        return Form(operator,(content,)),False

    def _address_envelope_cut(self,words,query=False):
        """First comma after a clause-initial span with no finite predicate.

        This proposes a discourse boundary; it is not evidence that the span
        is an address. The comma must lie outside balanced quotation regions,
        and the body after it must still contain a finite predicate. Whether
        the matrix may be exported independently is decided separately by
        positive address evidence.
        """
        if query or len(words)<3:return None
        comma=next((i for i,w in enumerate(words) if w==',' and i>0),None)
        if comma is None or comma+1>=len(words):return None
        from .decoding_trace import quotation_mark,quotation_regions
        regions=quotation_regions(words)
        # An unbalanced or mismatched delimiter is not an owned boundary.
        if regions is None or any(start<comma<end for start,end in regions):return None
        span=words[:comma]
        if any(quotation_mark(w) is not None for w in span):return None
        # Structural shape only: numbers and bracketed material are not
        # clause-initial address spans. This is not a word blocklist.
        for word in span:
            value=str(word).lower()
            if any(char.isdigit() for char in value):return None
            if value in {'(',')','[',']','{','}',';',':','!','?'}:return None
        low=[w.lower() for w in words]
        finite=(BE|HAVE|AUX|set(self.w.forms)|set(self.w.seed.get('modal_forms',{}))
                |set(self.w.seed.get('intent_forms',{}))|{'not'})
        phrases=tuple(p.split() for p in self.w.seed.get('predicate_phrases',{}))
        def finite_at(i):
            return (low[i] in finite
                    or i+1<len(low) and (low[i] in AUX and low[i+1]=='not'
                                         or low[i]=='did' and low[i+1] in self.w.forms)
                    or any(low[i:i+len(p)]==p for p in phrases))
        if any(finite_at(i) for i in range(comma)):return None
        if not any(finite_at(i) for i in range(comma+1,len(low))):return None
        return comma

    def _positive_address(self,span_words,text):
        """Independent nominal/name evidence for an address span.

        The span must have no operator reading, and the ordinary nominal
        decoder must resolve it in an isolated fork without creating
        participants or claims. Unknown capitalized words such as 'Hi' do not
        qualify; a mere absence of blocked words is not address evidence.
        """
        low=[str(w).lower() for w in span_words]
        if not low:return False
        from .meaning_search import SCOPE
        if any(w in PRONOUN or w in SCOPE or w in self.w.seed.get('modal_forms',{})
               or w in self.w.seed.get('epistemic_adverbs',{}) for w in low):return False
        if ' '.join(low) in self.w.seed.get('discourse_interjections',()):return True
        trial=self.w.fork()
        entities=set(trial.entities);claims=dict(trial.claims)
        try:value=type(self)(trial).np(span_words,text,subject=True,allow_new=False)
        except Gap:return False
        if set(trial.entities)!=entities or dict(trial.claims)!=claims:return False
        return isinstance(value,Ref) and value.sort in {'kind','entity'}

    def _envelope_span(self,words):
        """Exact source-owned surface and offsets for a discourse span."""
        if words and all(isinstance(w,str) and hasattr(w,'source') and w.source==words[0].source for w in words):
            return words[0].source[words[0].start:words[-1].end],words[0].start,words[-1].end
        # Without an owned source occurrence there are no real offsets to claim.
        return ' '.join(str(w) for w in words),None,None

    def _decode_address_envelope(self,words,text,query,cut):
        """Offer ordinary and address-enveloped readings transactionally.

        A successful ordinary reading is returned untouched. When it fails,
        the body is decoded only inside the unresolved address envelope; it is
        never exported as an independent conjunct merely because an address
        candidate exists. Positive address evidence may export the matrix,
        with the address retained as a diagnostic rather than a claim.
        """
        surface,start,end=self._envelope_span(words[:cut])
        body_words=words[cut+1:]
        ordinary=None;ordinary_error=None
        trial=self.w.fork()
        try:ordinary=(*type(self)(trial).decode_words(words,text,query),trial)
        except Gap as exc:ordinary_error=exc
        if ordinary is not None:
            self.w.__dict__.update(ordinary[2].__dict__)
            return ordinary[0],ordinary[1]
        envelope=None;envelope_error=None
        trial=self.w.fork()
        try:
            g=type(self)(trial)
            span=(body_words[0].start,body_words[-1].end) if body_words and all(
                hasattr(w,'source') and w.source==text for w in body_words) else None
            if span is not None:trial._decode_owned_span=span
            try:body,occurrence=g.decode_words(body_words,text,query)
            finally:trial.__dict__.pop('_decode_owned_span',None)
            envelope=(body,occurrence,trial)
        except Gap as exc:envelope_error=exc
        if envelope is None:
            if ordinary_error is not None and envelope_error is not None:
                ordinary_error.detail.setdefault('rejected_alternatives',[]).append(
                    {'reason':str(envelope_error),'detail':envelope_error.detail})
            raise ordinary_error or envelope_error
        body,occurrence,trial=envelope
        self.w.__dict__.update(trial.__dict__)
        if self._positive_address(words[:cut],text):
            # The address is diagnostic provenance, not a claim, participant,
            # focus or second root. The matrix keeps its own occurrence.
            decision={'kind':'discourse_address','surface':surface,'status':'attested'}
            if start is not None:decision.update(start=start,end=end)
            self.w.active_decisions.setdefault(self.w.input_id,[]).append(decision)
            return body,occurrence
        # The body is usable only through this guarded content address. A bare
        # query cannot answer it, and no positive descriptive address unwraps it.
        fields={'surface':surface,'reason':'discourse_address_envelope',
                'mode':Ref('address','discourse'),'content':body}
        if start is not None:fields.update(start=Number(start),end=Number(end))
        return atom('unresolved_fragment',**fields),False

    def decode(self,text,query=False):
        if getattr(self.w,'language_adapter','en')=='native':
            from .native_pieces import decode_text
            return decode_text(self.w,text,query)
        words=self.tokens(text);low=[w.lower() for w in words]
        if not query and len(low)>3 and low[0] in self.w.seed.get('discourse_labels',()) and low[1] in {':','-','—','–'}:
            return self.decode_words(words[2:],text,query)
        for phrase in self.w.seed.get('discourse_prefixes',{}):
            parts=phrase.split()
            if not query and low[:len(parts)+1]==parts+[',']:
                prior=getattr(self.w,'discourse_mode',None);self.w.discourse_mode=phrase
                try:return self.decode_words(words[len(parts)+1:],text,query)
                finally:
                    if prior is None:self.w.__dict__.pop('discourse_mode',None)
                    else:self.w.discourse_mode=prior
        epistemic=self._clause_initial_epistemic(words,text,query)
        if epistemic is not None:return epistemic
        cut=self._address_envelope_cut(words,query)
        if cut is not None:return self._decode_address_envelope(words,text,query,cut)
        return self.decode_words(words,text,query)
    @traced('interpretation','words')
    def decode_words(self,words,text,query=False):
        if query:return self._decode_words(words,text,True)
        from .grounding import select_interpretation
        # A caller may own an exact slice of a larger source. It is not the
        # whole text, but equality checks may compare it with that slice.
        span=getattr(self.w,'_decode_owned_span',None)
        # A ranked type selector explicitly names the category before its
        # member. Do not classify the selector phrase itself as an entity.
        low=[w.lower() for w in words]
        if getattr(self.w,'active_reading',False):
            from .reading import source_question_boundary
            question=source_question_boundary(self,words,text)
            if question is not None:return question,False
        from .contextual_composition import comparative_selector
        ranked=(len(low)>4 and low[0]=='the' and comparative_selector(self.w.seed,low[1]) is not None)
        if (getattr(self.w,'active_reading',False) and not self.w.chronological
                and (ranked or len(low)>6 and low[:3] in (['the','most','common'],['the','least','common'])
                     and low[3] in {'type','kind','sort'} and low[4]=='of')
                and self._owns_source(words,text,span)
                and not any(getattr(self.w,k,False) for k in ('descriptive_scope','instructional_scope','functional_scope','inquiry_scope','conditional_participants'))):
            from .reading import candidate_classification
            trial=self.w.fork();g=type(self)(trial)
            try:result=candidate_classification(g,words,text,selector_only=True)
            except Gap:result=None
            if result is not None:
                return select_interpretation(self.w,[(*result,trial)],[],missing='source_meaning_unresolved',ambiguous='source_force_ambiguous',source_text=text)
        candidates=[];errors=[];category_reply=None;imperative=None
        operations=('instruction','_decode_words')
        if getattr(self.w,'reading_reply_context',None) is not None:
            operations+=('reading_category_reply','reading_property_reply')
        def fresh_open_split(node):
            if not isinstance(node,Atom) or node.predicate!='unresolved_action':return False
            fields=dict(node.roles);subject=fields.get('subject')
            from .concepts import attestation
            return (set(fields)=={'subject','surface'} and isinstance(subject,Ref) and subject.sort=='kind'
                    and subject.name not in self.w.seed['kinds'] and subject not in self.w.kind_edges()
                    and not attestation(self.w,subject))
        for operation in operations:
            # Existing native clauses own their participants even when their
            # predicate remains open. Context only competes with an entirely
            # new, argument-free subject/predicate split of the nominal span.
            if (operation=='reading_category_reply' and candidates
                    and not all(not occurrence and fresh_open_split(node) for node,occurrence,_ in candidates)):
                continue
            trial=self.w.fork();g=type(self)(trial)
            try:
                result=getattr(g,operation)(words,text)
                if result is None:continue
                node,occurrence=(result,False) if operation=='instruction' else result
                if getattr(self.w,'instructional_scope',False) and trial.entities!=self.w.entities:continue
                if operation=='_decode_words' and imperative is not None and isinstance(node,Atom) and node.predicate=='unresolved_action':
                    subject=dict(node.roles).get('subject');created=trial.entities.get(subject)
                    if (created is not None and subject not in self.w.entities
                            and created.label==low[0]):
                        # An established imperative already owns this verb.
                        # A fallback cannot beat it by inventing a namesake
                        # subject and treating its object as an unknown verb.
                        # Existing names and complete declarative predicates
                        # remain ordinary independent alternatives.
                        imperative[2].interpretation_refs.append('instruction_reconciliation:known_verb_before_new_name')
                        continue
                candidates.append((node,occurrence,trial))
                if operation=='instruction':imperative=candidates[-1]
                if operation=='reading_category_reply':category_reply=candidates[-1]
            except Gap as exc:errors.append(exc)
        if category_reply is not None and len(candidates)>1:
            # A requested whole category can compete with the generic open
            # clause fallback's newly invented subject/predicate split. Keep
            # that alternative in the existing preferred nominal wrapper.
            # The guard above keeps already owned clauses unchanged. Any
            # different source/world commitment retains normal ambiguity;
            # a complete clause is never displaced here.
            others=[c for c in candidates if c is not category_reply]
            protected=('entities','claims','assertions','history','events','seed','active_decisions','active_roots',
                       'active_open_context','reading_reply_context','input_id','speaker','addressee',
                       'descriptive_scope','instructional_scope','functional_scope','inquiry_scope','conditional_participants')
            if (all(fresh_open_split(n) for n,_,_ in others)
                    and all(not occurrence and all(getattr(trial,key,None)==getattr(self.w,key,None) for key in protected)
                            for _,occurrence,trial in candidates)):
                node,_,trial=category_reply
                alternatives=tuple(dict.fromkeys(n for n,_,_ in others))
                preferred=atom('unresolved_fragment',surface=text,reason='native_nominal_preference',content=node,
                               alternative=alternatives[0] if len(alternatives)==1 else Form('or',alternatives))
                candidates=[(preferred,False,trial)]
        if not candidates and not any(str(e) in {'ambiguous_reference','binding_budget','composition_depth','token_budget'}
                or e.detail.get('resolution_status') in {'ambiguous','exhausted'} for e in errors):
            from .reading import candidate_classification
            trial=self.w.fork();g=type(self)(trial)
            try:
                result=candidate_classification(g,words,text)
                if result is not None:candidates.append((*result,trial))
            except Gap as exc:errors.append(exc)
        # Reuse the existing native nominal operand chart in the active
        # reader as well as the legacy graph reader. The chart's partial
        # head/property computation is a preference, not a certified source.
        from .grounding import blocking_gap, atoms
        if (not candidates and getattr(self.w,'active_reading',False) and not self.w.chronological
                and span is None and list(words)==self.tokens(text) and not any(blocking_gap(e) for e in errors)
                and not any(getattr(self.w,k,False) for k in ('descriptive_scope','instructional_scope','functional_scope','inquiry_scope','conditional_participants'))):
            from .source_review import activate_nominal_matrix
            group,receipt=activate_nominal_matrix(self.w,text,())
            if group and receipt.get('status')=='native_property_activation' and any(
                    a.predicate=='isa' and isinstance(k:=dict(a.roles).get('kind'),Ref) and k.name in self.w.seed['kinds']
                    for a in atoms(group[0].node)):
                # Restrict the shared chart to a seed-grounded head for now;
                # learned head preferences need their own revision target.
                # Its base candidate retains the shared category/property
                # structure. Additional relation guesses stay in alternatives.
                roles={'surface':text,'reason':'native_nominal_preference','content':group[0].node}
                if len(group)>1:
                    alternatives=tuple(dict.fromkeys(c.node for c in group[1:]))
                    roles['alternative']=alternatives[0] if len(alternatives)==1 else Form('or',alternatives)
                self.w.interpretation_refs.extend(receipt.get('lexical_dependencies',()))
                return atom('unresolved_fragment',**roles),False
        return select_interpretation(self.w,candidates,errors,
            missing='source_meaning_unresolved',ambiguous='source_force_ambiguous',collect_failures=True,source_text=text)

    def quantified_state(self,words,text,*,report=True,query=False):
        """Ground explicit quantified domains; source reports are not timeless rules.
        Only the known, positively associated members of a present possession
        domain receive state observations. An existential never picks a witness.
        """
        low=[w.lower() for w in words]
        if low[0] not in {'all','every','each','no','none','some','most'} or len(low)<3:return None
        if low[0]=='most' and (self.w.chronological or not getattr(self.w,'active_reading',False)):return None
        if getattr(self.w,'active_reading',False) and not self.w.chronological:
            from .reading import quantified_description
            retained=quantified_description(self,words,text,query=query)
            if retained is not None:return retained
        if low[0]=='most':return None
        owner=None;start=1
        if low[start:start+1]==['of']:start+=1
        if low[start:start+1] in (['my'],['your']):
            owner=self.w.speaker if low[start]=='my' else self.w.addressee;start+=1
            if owner not in self.w.entities:raise Gap('quantifier_owner_unresolved')
        elif low[0]=='none' or start!=1:raise Gap('quantifier_domain_unresolved')
        cuts=[i for i in range(start+1,len(low)) if low[i] in {'is','are'}]
        if len(cuts)!=1:raise Gap('quantifier_predicate_unresolved')
        cut=cuts[0];rest=low[cut+1:];neg=rest[:1]==['not'];rest=rest[1:] if neg else rest
        prop=self.w.seed['properties'].get(rest[0]) if len(rest)==1 else None
        if not prop or type(prop[1]) is not bool:raise Gap('quantifier_state_unresolved')
        kind=self.kind(words[start:cut]);k=Ref(kind,'kind')
        if kind not in self.w.seed['kinds'] and k not in self.w.kind_edges():raise Gap('quantifier_kind_unresolved')
        from .reasoning import negate,substitute
        v=Var('@quantified_member','entity');domain=k
        if owner is not None:domain=Form('and',(atom('isa',subject=v,kind=k),atom('has',subject=owner,object=v)))
        dimension,value=prop;value=value!=neg
        body=atom('state',subject=v,dimension=dimension,value=True)
        if not value:body=negate(body)
        if low[0] in {'no','none'}:body=negate(body)
        op='exists' if low[0]=='some' else 'forall'
        root=Form(op,(body,),v,domain)
        if not self.w.chronological or not report:return root,False
        # The native report is permanently available as source meaning, but
        # its universal cannot be used as a rule over future scene members.
        root=Form('reported',(root,));rows=[root]
        if owner is not None and op=='forall':
            from .relational import kind_evidence
            claims={n for _,n,_ in self.w.assertions}
            for r,e in self.w.entities.items():
                association=atom('has',subject=owner,object=r)
                if not self.w.reference_visible(r) or e.provisional or association not in claims or negate(association) in claims:continue
                state,deps=kind_evidence(self.w,r,kind,self.w.step)
                if state is not True:continue
                self.w.interpretation_refs.extend(deps)
                self.w.interpretation_refs.extend('possession:'+tr for _,n,tr in self.w.assertions if n==association)
                rows.append(substitute(body,{v:r}))
        return (Form('and',tuple(rows)) if len(rows)>1 else root),False

    def open_quantifier(self,words,text):
        """Keep a quantified body even when the discourse domain is unknown."""
        low=[w.lower() for w in words]
        start=2 if low[:2]==['no','one'] else 1 if low[0] in {'nothing','nobody','no-one'} else 0
        if not start:return None
        v=Var('@quantified_member','entity');tail=words[start:]
        # Separate a delimited contextual restriction from the predicate
        # even if the underlying configuration/set cannot yet be grounded.
        restriction=words[:start];owner=None
        if tail and tail[0].lower() in {'in','of','on','with'}:
            cuts=[i for i,w in enumerate(tail) if i>1 and w.lower() in BE|HAVE|set(self.w.forms)|set(self.w.seed['modal_forms'])]
            if cuts:
                i=cuts[0];restriction+=tail[:i]
                if len(tail[:i])>1 and tail[1].lower() in {'my','your'}:owner=self.w.speaker if tail[1].lower()=='my' else self.w.addressee
                tail=tail[i:]
        domain=atom('unresolved_fragment',subject=v,surface=' '.join(restriction),reason='quantifier_domain_unresolved',**({'owner':owner} if owner in self.w.entities else {}))
        trial=self.w.fork()
        try:
            body=type(self)(trial).pred(v,tail,text,scoped=True)
            if trial.entities!=self.w.entities:raise Gap('quantifier_witness_unresolved')
        except Gap:
            body=atom('unresolved_fragment',subject=v,surface=' '.join(tail),reason='quantifier_predicate_unresolved')
        from .reasoning import negate
        root=Form('forall',(negate(body),),v,domain)
        raise Gap('negative_quantifier_domain_unresolved',{'surface':' '.join(words),'meaning':encode(root)})

    @traced('declarative','words')
    def owned_open_child(self,node,subject):
        """The single unresolved descendant owned by ``subject``, or None.

        A reordered copular trial may close to a Form (progressive, past,
        conjunction, ...) around the open child. Only an outermost unresolved
        atom whose explicit subject is the already owned subject can license
        the retained post-subject span; a different or missing owner is
        rejected rather than borrowed.
        """
        found=[]
        opaque_forms={'not','possible','exists','forall'}
        def visit(part,path,opaque=False):
            if isinstance(part,Atom):
                if part.predicate in OPEN_PREDICATES:
                    if not opaque and dict(part.roles).get('subject')==subject:
                        found.append(part)
                    return
                for role,value in part.roles:visit(value,path+(role,),opaque)
            elif isinstance(part,Form):
                nested=opaque or part.op in opaque_forms
                for index,arg in enumerate(part.args):visit(arg,path+(index,),nested)
                if part.domain is not None:visit(part.domain,path+('domain',),nested)
        visit(node,())
        # Two occurrences are two obligations even when their values are
        # equal; only one exact owned child licenses the retained span.
        return found[0] if len(found)==1 else None

    @traced('declarative','words')
    def copular_clause_fallback(self,words,text):
        """Retain a bounded open clause after what+BE classification fails.

        The ordinary clause order is restored with the copula after the
        subject. Only an unresolved, occurrence-free partial over an already
        owned subject is accepted; a complete declarative meaning is not a
        question answer and is never projected as one. The returned fragment
        owns only the contiguous post-subject span, never a reordered surface.
        """
        from .grounding import blocking_gap
        from .reading import open_attachment
        aux=words[1];rest=words[2:]
        def predicate_shaped(tail):
            for index,word in enumerate(tail):
                if self.participle_owns_predicate(word) or word.lower() in self.w.forms:
                    return True
                # An unfamiliar -ing surface is predicate evidence only with
                # an explicit following marker; a bare suffix is not enough.
                if (word.lower().endswith(('ing','ed')) and index+1<len(tail)
                        and tail[index+1].lower() in FUNCTION_WORDS):
                    return True
            return False
        for cut in range(1,min(len(rest),COPULAR_FALLBACK_CUTS+1)):
            if cut>=len(rest):break
            trial=self.w.fork()
            try:
                subject=type(self)(trial).np(rest[:cut],text,query=True,
                    concept=True,as_kind=True,allow_label=True)
            except Gap as exc:
                if blocking_gap(exc):raise
                continue
            tail=rest[cut:]
            if not predicate_shaped(tail):continue
            option=rest[:cut]+[aux]+tail
            trial.focus=subject
            try:node,occurrence=type(self)(trial).clause(option,text,False)
            except Gap as exc:
                if blocking_gap(exc):raise
                continue
            if occurrence or not unresolved(node):continue
            if any(getattr(trial,field)!=getattr(self.w,field)
                   for field in ('entities','claims','assertions','history','events')):
                continue
            child=self.owned_open_child(node,subject)
            if child is None:continue
            self.w.interpretation_refs.extend(trial.interpretation_refs)
            roles=dict(child.roles)
            reason=roles.get('reason') or 'predicate_open:'+child.predicate
            return open_attachment(subject,tail,reason)
        return None

    @traced('declarative','words')
    def _decode_words(self,words,text,query=False):
        if not words or len(words)>80:raise Gap('token_budget')
        low=[x.lower() for x in words]
        from .narrative import decode as narrative_decode
        narrative=narrative_decode(self,words,text,query)
        if narrative is not None:return narrative
        from .composition import compose, wh, completed_query
        from .conversation_language import designation, value_query, intention_query
        named = designation(self, words, text, query)
        if named is not None:return named
        marker=self.w.seed.get('relative_temporal_adverbs',{}).get(low[0],{})
        if (not query and not self.w.chronological and getattr(self.w,'active_reading',False)
                and marker.get('scope')=='current_state'):
            from .situations import qualified
            body=words[1:]
            if body[:1]==[',']:body=body[1:]
            if not body:raise Gap('relative_state_scope_unresolved')
            trial=self.w.fork();node,occ=type(self)(trial).decode_words(body,text)
            self.w.__dict__.update(trial.__dict__)
            return qualified(node,occurrence=occ,
                time=Ref(f'{self.w.source}:{self.w.input_id}:{marker["label"]}','relative_time')),False
        if (not query and not self.w.chronological and getattr(self.w,'active_reading',False)
                and marker.get('scope')=='past_action'):
            # A fronted past expression ('Yesterday, I reset it') licenses the
            # same native past operator as its suffix position. The operator is
            # composed from the expression, never guessed from the verb alone.
            body=words[1:]
            if body[:1]==[',']:body=body[1:]
            if not body:raise Gap('relative_past_scope_unresolved')
            trial=self.w.fork();trial.leading_past_marker=marker
            try:node,occ=type(self)(trial).decode_words(body,text)
            except Gap:pass
            else:
                trial.__dict__.pop('leading_past_marker',None)
                self.w.__dict__.update(trial.__dict__)
                from .situations import qualified
                return qualified(node,occurrence=occ,
                    time=Ref(f'{self.w.source}:{self.w.input_id}:{marker["label"]}','relative_time')),False
        if getattr(self.w,'active_reading',False) and not self.w.chronological:
            from .reading import existential_description
            existential=existential_description(self,words,text,query=query)
            if existential is not None:return existential
        if not query and getattr(self.w,'active_reading',False) and low[:2] in (['there','is'],['there','are']):
            # Existential force binds a witness; "there" is not an entity.
            # Unknown/complex quantifier domains stay open, not guessed.
            # The qualitative cardinality contract already retains a domain
            # without introducing individuals. Do not bypass it merely because
            # the active reader handles existential force earlier.
            from .composition import qualitative_existence
            if low[2:3] and low[2] in self.w.seed.get('qualitative_quantifiers',()):
                # The native nominal decoder can own a structured domain even
                # when the flat nominal-boundary test rejects its surface.
                cuts=[i for i,t in enumerate(words) if t==',']
                end=cuts[0] if len(cuts)==1 else len(words)
                trial=self.w.fork();gg=type(self)(trial)
                try:
                    described=qualitative_existence(gg,words[:end],text)
                    if described is not None and trial.entities==self.w.entities and trial.claims==self.w.claims:
                        domain=dict(described[0].roles)['subject']
                        structured=isinstance(domain,Atom) and domain.predicate in {'described_group','subtypes_of'}
                        if end==len(words) and (structured or self.nominal_boundary(words[3:],open_label=True)):
                            self.w.__dict__.update(trial.__dict__);return described
                        if structured and end<len(words):
                            # An explicit supplemental nominal may be retained
                            # without pretending to understand its ranking or
                            # asserting membership in the quantified domain.
                            from .reading import open_attachment,conjunction,selected_subtype
                            tail=words[end+1:];tl=[t.lower() for t in tail]
                            if tl.count('being')==1 and tl.index('being')>0 and not any(t in {'not','or','if','unless'} for t in tl):
                                pos=tl.index('being');member=gg.np(tail[pos+1:],text,concept=True,as_kind=True,allow_new=False,allow_label=True)
                                if isinstance(member,Ref) and member.sort=='kind' and trial.entities==self.w.entities and trial.claims==self.w.claims:
                                    fragment=open_attachment(member,tail,'quantified_domain_member_open',operand=domain)
                                    self.w.__dict__.update(trial.__dict__)
                                    preference=selected_subtype(gg,domain,member,tail)
                                    return conjunction(described,(fragment,False),*((preference,False),) if preference is not None else ())
                except Gap:pass
            v=Var('@existential','entity')
            if low[2:3] in (['a'],['an']) and self.nominal_boundary(words[2:],open_label=True):
                domain=self.np(words[2:],text,concept=True,as_kind=True,allow_new=False,allow_label=True)
                return Form('exists',(atom('isa',subject=v,kind=domain),),v,domain),False
            from .reading import open_attachment
            return Form('exists',(open_attachment(v,words[2:],'existential_domain_open'),),v),False
        if not query:
            self.open_quantifier(words,text)
            quantified=self.quantified_state(words,text)
            if quantified is not None:return quantified
        if query:
            from .cognitive_language import question as cognitive_question
            cognitive=cognitive_question(self,words,text)
            if cognitive is not None:return cognitive
            from .comparative_language import property_question
            measurement=property_question(self,words,text)
            if measurement is not None:return measurement,False
            value_goal=self.computation_goal(words,text)
            if value_goal is not None:return value_goal,False
            categorical_value = value_query(self, words, text)
            if categorical_value is not None:return categorical_value
            intention = intention_query(self, words, text)
            if intention is not None:return intention
            from .concepts import active_passive_question
            passive_question=active_passive_question(self,words,text)
            if passive_question is not None:return passive_question
            if len(low)>2 and low[0] in {'who','what'} and low[1] in BE:
                from .relational import descriptor,contract
                slot=descriptor(self,words[2:],text,True)
                if slot is not None and (contract(self.w,slot) or {}).get('referential_slot'):
                    return atom('description_value',subject=slot,value=Var('answer','any'),mode=Var('@mode','any')),False
                relational=self.relational_complement(words[2:],text,Var('answer','any'),True)
                if relational is not None:return relational,False
            if len(low)>3 and low[0] in {'who','what'} and low[1] in self.w.seed.get('descriptive_questions',{}):
                spec=self.w.seed['descriptive_questions'][low[1]]
                if low[2]!=spec['marker']:raise Gap('description_question_separator')
                operand=self.np(words[3:],text,query=True,concept=True,as_kind=True)
                content=atom(spec['predicate'],**{spec['answer_role']:Var('answer','any'),spec['operand_role']:operand})
                return atom('described_part',content=content,context=Var('@context','meaning')),False
            if low[0]=='what' and not self.w.chronological:
                # A question about asking/requesting selects the content of a
                # retained directive. It is not a goal and supplies no policy.
                forms=self.w.seed.get('request_content_forms',())
                index=next((i for i in range(3,len(words))
                            if low[i] in forms and low[i+1:] in ([],['for'])),None)
                if index is not None:
                    # Only a successful owner decode may commit; otherwise
                    # the ordinary WH path keeps its own unresolved nominal.
                    # Request content is selected for the current speaker's
                    # own directive, never for an unrelated nominal.
                    trial=self.w.fork()
                    try: owner=type(self)(trial).np(words[2:index],text,query=True)
                    except Gap: pass
                    else:
                        if self.w.speaker is not None and owner==self.w.speaker:
                            self.w.__dict__.update(trial.__dict__)
                            return atom('request_content',owner=owner,
                                        content=Var('answer','meaning')),False
            answer=wh(self,words,text)
            if answer is not None:return answer
        else:
            from .exemplification import source as example_source
            examples=example_source(self,words,text)
            if examples is not None:return examples
            composed=compose(self,words,text)
            if composed is not None:return composed
        # Native clock offset; only in an explicitly ordered episode.
        if len(words)>=4 and self.number(low[0]) is not None and low[1] in self.w.seed['time_units'] and low[2]=='later':
            if query or not self.w.chronological:raise Gap('relative_time_without_episode')
            if not self.w.events:raise Gap('clock_anchor_missing')
            from .quantities import canonical
            delay=canonical(Number(self.number(low[0]),low[1]))
            # The native occurrence clock stores whole seconds. Reject a
            # lossy or backwards offset before changing its state; fractional
            # units are valid when they convert exactly (0.5 minutes = 30 s).
            if delay.unit!='s' or delay.value<0 or delay.value.denominator!=1:
                raise Gap('relative_time_requires_nonnegative_whole_seconds')
            self.w.delay_seconds=int(delay.value)
            base=self.w.events[-1].elapsed_seconds
            self.w.elapsed_seconds=None if base is None else base+self.w.delay_seconds
            words=words[3:];words=words[1:] if words and words[0]==',' else words;low=[x.lower() for x in words]
        if words and words[0].lower()=='then':
            if not self.w.chronological:raise Gap('sequence_without_episode')
            words=words[1:];low=low[1:]
        if query and low[:2]==['how','many']:
            ix=next((i for i in range(2,len(low)) if low[i] in AUX),-1)
            if ix<0 or low[-1] not in HAVE:raise Gap('count_query_unresolved')
            subject=self.np(words[ix+1:-1],text,query=True)
            return atom('count',subject=subject,object=Ref(self.kind(words[2:ix]),'kind'),count=Var('count','number')),False
        if query and low[0]=='where' and len(low)>2 and low[1] in BE:
            # Containment stays the literal question. If the nominal is only
            # partially understood, retain a source-owned kind subject and
            # keep the place an explicit variable: no location is invented.
            trial=self.w.fork()
            try:
                subject=type(self)(trial).np(words[2:],text,query=True)
            except Gap as exc:
                from .grounding import blocking_gap
                if blocking_gap(exc):raise
                span=words[2:];span_low=[word.lower() for word in span]
                # Recovery never asserts a flat kind over a predicate,
                # negation, modal, pronoun, function word or named span.
                if (not span
                        or span_low[0] in FUNCTION_WORDS and span_low[0] not in DETERMINERS
                        or any(word[:1].isupper() and word.lower() not in DETERMINERS
                               and word.lower() not in FUNCTION_WORDS for word in span)
                        or any(word in BE|HAVE|AUX|{'not'}|set(self.w.seed['modal_forms'])
                               for word in span_low)
                        or any(word in PRONOUN for word in span_low)
                        or any(word in FUNCTION_WORDS for word in span_low[1:])
                        or any(self.participle_owns_predicate(word)
                               and not (index and span_low[index-1] in DETERMINERS)
                               for index,word in enumerate(span_low))
                        or len(span)>1 and not self.nominal_boundary(span,open_label=True)):
                    raise exc
                trial=self.w.fork()
                try:
                    subject=type(self)(trial).np(words[2:],text,query=True,
                        concept=True,as_kind=True,allow_label=True)
                except Gap as retry:
                    if blocking_gap(retry):raise retry
                    raise exc
            self.w.__dict__.update(trial.__dict__)
            node=atom('in',subject=subject,object=Var('place'))
            # A past copula owns explicit past scope; a present state cannot
            # satisfy it merely because the question shape matches.
            if low[1] in {'was','were'}:node=Form('past',(node,))
            return node,False
        if query and low[0]=='what' and len(low)>2 and low[1] in BE:
            # Nominal classification is tried first. A non-blocking failure
            # continues to ordinary clause decoding instead of turning one
            # open nominal into the whole question's meaning.
            trial=self.w.fork()
            try:
                subject=type(self)(trial).np(words[2:],text,query=True)
                self.w.__dict__.update(trial.__dict__)
                return atom('isa',subject=subject,kind=Var('kind','kind')),False
            except Gap as exc:
                from .grounding import blocking_gap
                if blocking_gap(exc):raise
                fallback=self.copular_clause_fallback(words,text)
                if fallback is not None:return fallback,False
                raise
        if query and low[0] in BE|AUX|set(self.w.seed['modal_forms']):
            aux=words[0]; key=low[0]; rest=words[1:]; options=[]
            if key in BE:
                options=self.inversion_options(rest,aux)
            else:
                for i in range(1,len(rest)):
                    if key not in AUX and self.participle_owns_predicate(rest[i-1]):continue
                    if rest[i].lower() in self.w.forms or self.graded_action_boundary(rest[i]) or rest[i].lower() in HAVE|BE|{'not'} or rest[i].lower() in self.w.seed['intent_forms'] or any([x.lower() for x in rest[i:i+len(p.split())]]==p.split() for p in self.w.seed.get('predicate_phrases',{})):
                        options.append(rest[:i]+([] if key in AUX else [aux])+rest[i:])
            successes=[];pending=[];successful_options=[]
            for option in options:
                trial=self.w.fork();trial.past_query=key in {'did','was','were'}
                try:
                    parser=Grounder(trial)
                    n,o=compose(parser,option,text,True) or parser.clause(option,text,True)
                    successes.append((n,o,trial));successful_options.append(option)
                except Gap as e:
                    from .grounding import blocking_gap
                    if blocking_gap(e):pending.append(e)
            if pending:raise pending[0]
            if not successes:
                from .concepts import active_symbolic_question
                symbolic=active_symbolic_question(self,words,text)
                if symbolic is not None:return symbolic
                raise Gap('question_inversion_unresolved')
            from .reasoning import semantic_key
            if (key in BE and not self.w.chronological and getattr(self.w,'active_reading',False)
                    and len({semantic_key(n) for n,_,_ in successes})>1):
                # A known relation at an explicit participant boundary is not
                # an unattested noun suffix. Suppress only the competing
                # inversion which invents that longer nominal as a category
                # subject; an independently attested label stays ambiguous.
                from .spatial_frontier import spatial_surfaces
                from .concepts import attestation
                surfaces=spatial_surfaces(self.w)
                spatial=[]
                for i,((node,_,_),option) in enumerate(zip(successes,successful_options)):
                    if not isinstance(node,Atom) or node.predicate not in {'spatial_order','spatial_topology'}:continue
                    cut=next((j for j,w in enumerate(option) if w is aux),None)
                    if cut is None:continue
                    tail=[w.lower() for w in option[cut+1:]]
                    subj=dict(node.roles).get('subject')
                    if (not isinstance(subj,Ref) or subj.sort!='kind' or
                            not (subj.name in self.w.seed['kinds'] or attestation(self.w,subj))):continue
                    for surface in surfaces:
                        span=surface.split()
                        if tail[:len(span)]==span and tail[len(span):len(span)+1] and tail[len(span)] in ARTICLE:
                            spatial.append((i,cut,span,subj));break
                if len(spatial)==1:
                    i,cut,span,subj=spatial[0];others=[]
                    for j,((node,_,_),option) in enumerate(zip(successes,successful_options)):
                        if j==i:continue
                        boundary=next((k for k,w in enumerate(option) if w is aux),None)
                        fabricated=dict(node.roles).get('subject') if isinstance(node,Atom) and node.predicate=='isa' else None
                        if (boundary==cut+len(span) and isinstance(fabricated,Ref) and fabricated.sort=='kind'
                                and fabricated.name==' '.join((subj.name,*span))
                                and fabricated.name not in self.w.seed['kinds']
                                and not self.w.candidates(fabricated.name) and not attestation(self.w,fabricated)):
                            others.append(j)
                    if len(others)==len(successes)-1:successes=[successes[i]]
            if len({semantic_key(n) for n,_,_ in successes})!=1:raise Gap('question_meaning_ambiguous')
            n,occ,trial=successes[0];self.w.interpretation_refs.extend(trial.interpretation_refs)
            if getattr(self.w,'_decode_open_mode',False):
                from .reasoning import free_vars
                def domains(t):return {v:d for v,d in {**getattr(t,'_decode_open_domains',{}),**t.holes}.items() if v in free_vars(n)}
                live=domains(trial)
                if any(domains(other)!=live for _,_,other in successes):raise Gap('question_meaning_ambiguous')
                self.w._decode_open_domains={**self.w._decode_open_domains,**live}
            if key in {'did','was','were'}:n=completed_query(trial,n)
            return n,False
        return self.clause(words,text,query)

    @traced('value_goal','words')
    def computation_goal(self,words,text):
        """Questions and cognitive requests select a native expression value.

        Symbols denote existing primitive operations. Other operation surfaces
        require current reviewed bindings; no English arithmetic synonym list
        or source-derived result table supplies computation semantics.
        """
        low=[w.lower() for w in words]
        if low[:2]==['what','is']:body=list(words[2:])
        elif low[:1]==['calculate']:body=list(words[1:])
        else:return None
        operations={'+':('add',None),'-':('sub',None),'−':('sub',None),
                    '*':('mul',None),'×':('mul',None),'/':('div',None),'÷':('div',None),'^':('pow',None)}
        for surface,row in getattr(self.w,'native_words',{}).items():
            piece=row.get('piece',{})
            if piece.get('type')=='computation':operations[surface]=(piece['operation'],row['id'])
        if not body:return None
        # Do not reinterpret an ordinary nominal question as arithmetic merely
        # because a category has an unfamiliar label.
        def owned_operand(chunk):
            # An explicit quantitative property head licenses a candidate.
            # Use the existing owned nominal constructor, not a second parser.
            low=[str(t).lower() for t in chunk]
            if low and low[0] in ARTICLE:low=low[1:]
            if 'of' not in low:return None
            head=' '.join(low[:low.index('of')])
            if head not in self.w.seed.get('property_units',{}):return None
            value=self.np(chunk,text,query=True,concept=True,allow_new=False)
            if isinstance(value,Atom) and value.predicate=='property_of':return value
            return None
        numeric=any(self.number(str(t).lower()) is not None or str(t).lower() in {'true','false'} for t in body)
        # Without a numeric token or operator, only a licensed property
        # selector can enter arithmetic. Other nominal questions are unchanged.
        if not numeric and not any(str(t).lower() in operations for t in body):
            owned=owned_operand(body)
            return atom('computation_value',expression=owned,value=Var('answer','value')) if owned is not None else None
        from .decoding_trace import SourceToken
        from .quantities import exact_number
        if not numeric and not any(str(t).lower()=='of' for t in body):return None
        tokens=[]
        for token in body:
            surface=str(token)
            # The shared tokenizer preserves signed scalar literals. After a
            # completed operand, that sign is an infix operation with its own
            # original character span, as in "2 +3".
            if (tokens and str(tokens[-1]).lower() not in operations and str(tokens[-1])!='('
                    and len(surface)>1 and surface[0] in '+-−' and exact_number(surface) is not None):
                if isinstance(token,SourceToken):
                    tokens.extend((SourceToken(surface[0],token.start,token.start+1,token.source),
                                   SourceToken(surface[1:],token.start+1,token.end,token.source)))
                else:tokens.extend((surface[0],surface[1:]))
            else:tokens.append(token)
        if not any(str(t).lower() in operations for t in tokens):
            scalar=self.number(str(tokens[0]).lower()) if len(tokens)==1 else None
            if scalar is None:
                try:quantity=self.quantity(tokens)
                except Gap:
                    owned=owned_operand(tokens)
                    return atom('computation_value',expression=owned,value=Var('answer','value')) if owned is not None else None
                if not isinstance(quantity,Number):return None
        precedence={'or':0,'and':1,'lt':2,'le':2,'eq':2,'ge':2,'gt':2,
                    'add':3,'sub':3,'mul':4,'div':4,'pow':5}
        budget=[80]
        def parse(start,end,depth=0):
            budget[0]-=1
            if budget[0]<0 or depth>12:raise Gap('numeric_expression_budget')
            if start>=end:raise Gap('numeric_operand_missing')
            nesting=0;cuts=[];outer_end=None
            for index in range(start,end):
                word=str(tokens[index]).lower()
                if word=='(':nesting+=1
                elif word==')':
                    nesting-=1
                    if nesting<0:raise Gap('numeric_expression_boundary')
                    if nesting==0 and outer_end is None:outer_end=index
                elif nesting==0 and word in operations:
                    previous=str(tokens[index-1]).lower() if index>start else None
                    unary=(word in {'+','-','−'} and (index==start or previous in operations or previous=='('))
                    if not unary:cuts.append((precedence[operations[word][0]],index,word))
            if nesting:raise Gap('numeric_expression_boundary')
            if str(tokens[start])=='(' and outer_end==end-1:return parse(start+1,end-1,depth+1)
            if cuts:
                rank=min(row[0] for row in cuts);choices=[row for row in cuts if row[0]==rank]
                _,index,surface=choices[0] if operations[choices[0][2]][0]=='pow' else choices[-1]
                operation,dependency=operations[surface]
                left=parse(start,index,depth+1);right=parse(index+1,end,depth+1)
                if dependency:self.w.interpretation_refs.append(dependency)
                return atom('compute:'+operation,left=left,right=right)
            if str(tokens[start]) in {'+','-','−'}:
                value=parse(start+1,end,depth+1)
                return value if str(tokens[start])=='+' else atom('compute:sub',left=Number(0),right=value)
            chunk=tokens[start:end]
            try:value=exact_number(chunk)
            except ValueError as exc:raise Gap(str(exc)) from exc
            if value is not None:return Number(value)
            if len(chunk)==1:
                value=self.number(str(chunk[0]).lower())
                if value is not None:return Number(value)
                if str(chunk[0]).lower() in {'true','false'}:return str(chunk[0]).lower()=='true'
            owned=owned_operand(chunk)
            if owned is not None:return owned
            try:value=self.quantity(chunk)
            except Gap as exc:raise Gap('computation_operand_unresolved',{'surface':' '.join(chunk),'reason':str(exc)}) from exc
            if not isinstance(value,Number):raise Gap('computation_scalar_unresolved')
            return value
        expression=parse(0,len(tokens))
        return atom('computation_value',expression=expression,value=Var('answer','value'))

    @traced('numeric_composition','words')
    def numeric_relation(self,words,text):
        """Recursive owned property expressions, not named scientific laws.

        The left-hand operand supplies a local antecedent only when unique.
        No scene entities, numeric values, or proportionality coefficient are
        introduced by this descriptive construction.
        """
        table=self.w.seed.get('algebraic_forms',{});low=[w.lower() for w in words]
        matches=[]
        for i in range(1,len(low)-1):
            if low[i] not in BE:continue
            for surface,relation in table.get('relations',{}).items():
                tokens=surface.split()
                if low[i+1:i+1+len(tokens)]==tokens:matches.append((i,i+1+len(tokens),relation))
        if not matches:return None
        if len(matches)!=1:raise Gap('numeric_relation_boundary')
        i,j,relation=matches[0];antecedents=set()
        def operand(tokens,depth=0):
            if depth>12:raise Gap('numeric_expression_budget')
            if tokens and tokens[0] in ARTICLE:tokens=tokens[1:]
            if not tokens:raise Gap('numeric_operand_missing')
            if tokens[0] in table.get('powers',{}) and tokens[1:2]==['of']:
                return atom('compute:pow',left=operand(tokens[2:],depth+1),right=Number(table['powers'][tokens[0]]))
            if 'of' in tokens:
                k=tokens.index('of');head=Ref(self.kind(tokens[:k],allow_label=True),'kind')
                if self.w.compatibility(head,'property dimension') is False:raise Gap('numeric_property_incompatible:'+head.name)
                bearer=owner(tokens[k+1:],depth+1)
                from .relational import bind
                return bind(self.w,head,bearer,relation='property_of')
            raise Gap('numeric_property_owner_required')
        def owner(tokens,depth):
            if depth>12 or not tokens:raise Gap('numeric_owner_boundary')
            if tokens[0]=='its':
                if len(antecedents)!=1:raise Gap('numeric_possessor_ambiguous')
                head=self.np(tokens[1:],text,as_kind=True,concept=True,allow_new=False)
                return atom('possessed',subject=head,owner=next(iter(antecedents)))
            # A nested non-property description owns its own bearer. Keep the
            # entire relation rather than flattening the final noun into a label.
            if 'of' in tokens:
                k=tokens.index('of');head=self.np(tokens[:k],text,as_kind=True,concept=True,allow_new=False)
                return atom('possessed',subject=head,owner=owner(tokens[k+1:],depth+1))
            value=self.np(tokens,text,as_kind=True,concept=True,allow_new=False)
            antecedents.add(value);return value
        left=operand(low[:i]);right=operand(low[j:]);node=atom(relation,left=left,right=right)
        from .relational import report
        if report(self.w,node)[0] is False:raise Gap('numeric_relation_incompatible')
        return node

    @traced('force','words')
    def instruction(self,words,text):
        """Imperative force with an explicit addressee and scoped purpose.
        A known main instruction survives an unknown purpose, never its effects.
        """
        if not words:return None
        low=[w.lower() for w in words];main=words;purpose=None;terminal=None
        generic=getattr(self.w,'instructional_scope',False) and not self.w.chronological
        if generic and any(w in {'if','unless','then'} for w in low):return None # recursive connective owns the directive
        if low[0]=='to' and ',' in words:
            i=words.index(',');purpose=words[1:i];main=words[i+1:]
        if not main:return None
        head=main[0].lower()
        for phrase,surface in self.w.seed.get('predicate_phrases',{}).items():
            if [x.lower() for x in main[:len(phrase.split())]]==phrase.split():head=surface;break
        frame=self.w.forms.get(head)
        if frame is None or head not in {self.w.seed['frames'][frame]['forms'][0],*self.w.seed.get('imperative_aliases',())} or self.w.candidates(main[0].casefold()):return None
        recipient=self.w.addressee or (Ref('person','kind') if generic else None)
        if recipient is None:raise Gap('request_addressee_missing')
        trial=self.w.fork();g=type(self)(trial)
        bounds=[i for i,w in enumerate(main) if w.lower()=='until']
        if bounds:
            if len(bounds)!=1 or bounds[0] in {0,len(main)-1}:raise Gap('termination_clause_unresolved')
            i=bounds[0];terminal=main[i+1:];main=main[:i]
        if purpose is None:
            for i in range(1,len(main)-1):
                if main[i].lower()!='to':continue
                try:
                    probe=type(self)(trial.fork());probe.pred(recipient,main[:i],text,scoped=True)
                except Gap as exc:
                    if str(exc)!='missing_possession':continue
                head=main[i+1].lower()
                reserved=ARTICLE|PRONOUN|BE|HAVE|AUX|{'my','your','his','her','its','our','their','and','or','if','when','which','that','in','on','at','of','from','for','with','by','to'}
                plausible=head in self.w.forms or main[i+1]==head and head.isalpha() and head not in reserved and head not in self.w.seed['kinds']
                if plausible:
                    # A declared participant separator belongs to its frame.
                    if any('to' in x for x in self.w.seed['frames'][frame]['pattern'] if isinstance(x,list)) or any('to' in x['markers'] for x in self.w.seed['frames'][frame].get('adjuncts',{}).values()):continue
                    purpose=main[i+1:];main=main[:i];break
        action=g.pred(recipient,main,text,scoped=True)
        from .grounding import resolve
        action=resolve(trial,action);trial.holes.clear()
        if purpose:
            before=trial.fork()
            try:goal=g.pred(recipient,purpose,text,scoped=True);goal=resolve(trial,goal);trial.holes.clear()
            except Gap as exc:
                trial.__dict__.update(before.__dict__)
                from .reading import partial
                goal=partial(recipient,purpose,'instruction_purpose:'+str(exc))[0]
            action=Form('purpose',(action,goal))
        if terminal:
            before=trial.fork()
            try:
                from .composition import compose
                condition,completed=compose(g,terminal,text) or g.clause(terminal,text)
                if set(trial.entities)!=set(before.entities):raise Gap('terminal_witness_unresolved')
                if completed:condition=Form('past',(condition,))
            except Gap as exc:
                trial.__dict__.update(before.__dict__)
                from .reading import partial
                condition=partial(None,terminal,'instruction_terminal:'+str(exc))[0]
            action=Form('until',(action,condition))
        self.w.__dict__.update(trial.__dict__)
        return Form('request',(action,))
    # Subset of native unary scope operators that keep an enclosed state owned
    # by the same situation. Deliberately excludes past/perfect/future/ongoing:
    # a temporal or aspectual envelope is a different situation and is never
    # unwrapped by the relative-time qualifier.
    TEMPORAL_STATE_ENVELOPES={'not','possible','capable','permitted','obligatory','necessary'}

    def temporal_state_scope(self,node,depth=0):
        """Whether a state stays owned beneath explicit unary qualification.

        A bounded scope test for the existing temporal qualifier: it accepts a
        state or unresolved property atom under unary not/possible/capable/
        permitted/obligatory/necessary envelopes. It is not proof of the
        state, and the complete original node is qualified, never unwrapped.
        """
        if isinstance(node,Atom) and node.predicate in {'state','unresolved_property'}:return True
        if (depth>=4 or not isinstance(node,Form) or node.op not in self.TEMPORAL_STATE_ENVELOPES
                or len(node.args)!=1):return False
        return self.temporal_state_scope(node.args[0],depth+1)

    @traced('binding','words')
    def anchored(self,s,words,text,query=False):
        """Resolve a predicate against an already established subject."""
        if not words:raise Gap('missing_predicate')
        # Relative temporal words qualify the existing native situation. They
        # are not part of its noun or property label, and a continuation does
        # not license inventing an earlier observation. Historical reports do
        # not execute past effects against today's ordered state.
        low=[w.lower() for w in words]
        if (not query and getattr(self.w,'leading_past_marker',None) is not None
                and low and low[0] in self.w.forms
                and low[0] not in self.w.seed['completed_forms']):
            # The fronted expression states the past, so any known verb surface
            # without an already-completed past form is read under the same
            # native past operator. This applies the pattern to unknown
            # same-form verbs instead of consulting a fixed tense list.
            words=['did']+list(words);low=['did']+low
        if (self.w.chronological or getattr(self.w,'active_reading',False)) and not query and len(low)>2:
            present=low[0] in {'is','are','am'};markers=self.w.seed.get('relative_temporal_adverbs',{})
            prefix=markers.get(low[1],{});suffix=markers.get(low[-1],{})
            ongoing=(present and prefix.get('scope') in {'continuing_state','prior_to_expectation'}
                     and prefix.get('position')=='after_copula' and low[2] not in {'and','or'})
            current=present and suffix.get('scope') in {'current_state','pending_transition'} and suffix.get('position')=='suffix' and (suffix.get('scope')!='pending_transition' or 'not' in low[1:-1])
            historical=suffix.get('scope')=='past_action' and suffix.get('position')=='suffix' and (low[0] in self.w.seed.get('same_form_tenses',()) or low[0] in self.w.seed['completed_forms'])
            repeated=suffix.get('scope')=='repeated_action' and suffix.get('position')=='suffix' and low[0] in self.w.seed['completed_forms']
            if ongoing or current or historical or repeated:
                from .situations import qualified
                body=words[:-1] if current or historical or repeated else words
                if ongoing:body=body[:1]+body[2:]
                if historical and low[0] in self.w.seed.get('same_form_tenses',()):body=['did']+body
                trial=self.w.fork();n,occ=type(self)(trial).anchored(s,body,text,query)
                signed=n.args[0] if isinstance(n,Form) and n.op=='not' else n
                if repeated:
                    if not occ or not isinstance(n,Atom):raise Gap('repetition_scope_unresolved')
                    self.w.__dict__.update(trial.__dict__)
                    return qualified(n,occurrence=True,time=Ref(f'{self.w.source}:{self.w.input_id}:{suffix["label"]}','relative_time')),False
                if historical:
                    if isinstance(n,Form) and n.op=='past' and not occ:
                        # A past state already carries temporal scope and
                        # does not become an acquisition/event occurrence.
                        pass
                    elif occ and isinstance(n,Atom):n=Form('past',(n,))
                    else:raise Gap('relative_past_scope_unresolved')
                    label=suffix['label']
                else:
                    # The old bare-state check still governs live/chronological
                    # reading. Active descriptive reading may keep the complete
                    # state under explicit unary qualification; it is never
                    # unwrapped into an asserted state.
                    strict=(isinstance(signed,Atom) and signed.predicate in {'state','unresolved_property'})
                    bounded=(not self.w.chronological and getattr(self.w,'active_reading',False)
                             and self.temporal_state_scope(n))
                    if occ or not (strict or bounded):raise Gap('relative_state_scope_unresolved')
                    label=(prefix if ongoing else suffix)['label']
                self.w.__dict__.update(trial.__dict__)
                return qualified(n,time=Ref(f'{self.w.source}:{self.w.input_id}:{label}','relative_time')),False
        if query and self.w.chronological and getattr(self.w,'past_query',False) and len(low)>1 and self.w.seed.get('relative_temporal_adverbs',{}).get(low[-1],{}).get('scope')=='repeated_action' and low[0] in self.w.forms:
            trial=self.w.fork();n,occ=type(self)(trial).anchored(s,words[:-1],text,True)
            if not isinstance(n,Atom) or n.predicate not in self.w.seed['frames'] or self.w.seed['frames'][n.predicate].get('stative'):raise Gap('repetition_scope_unresolved')
            self.w.__dict__.update(trial.__dict__)
            return atom('repeated_action',content=n),False
        from .grounding import conceptual_operand
        if not query and self.w.chronological and low[:1] and low[0]=='now' and len(low)>1 and low[1] in {'have','has'}:
            return self.anchored(s,words[1:],text,query)
        explicit_past=not query and len(words)>1 and words[0].lower()=='did' and words[1].lower() in self.w.forms
        if explicit_past:words=words[1:]
        scoped=getattr(self.w,'functional_scope',False) or getattr(self.w,'descriptive_scope',False) or not self.w.chronological and conceptual_operand(self.w,s)
        # Classification composition is owned by the already bound subject,
        # including when it is nested inside a larger native proposition.
        # Do not require the outer source decoder to fail before exposing it.
        low=[x.lower() for x in words]
        recoverable=(not query and not explicit_past and len(low)>3 and low[0] in {'is','are','am'} and low[1] in {'a','an'}
                     and not getattr(self.w,'functional_scope',False) and not getattr(self.w,'descriptive_scope',False))
        if recoverable:
            from .reading import classified_attachment, nominal_projection
            from .grounding import blocking_gap
            trial=self.w.fork();gg=type(self)(trial)
            failure=None
            try:node=gg.pred(s,words,text,query,scoped=scoped)
            except Gap as exc:
                if blocking_gap(exc):raise
                failure=exc;node=None
            # Do not replace an owned, usable nominal preference with a
            # weaker opaque compound just because some local role is open.
            usable_preference=(isinstance(node,Atom) and node.predicate=='unresolved_fragment'
                               and dict(node.roles).get('reason')=='native_nominal_preference')
            if node is None or isinstance(node,Atom) and node.predicate=='unresolved_fragment' and not usable_preference:
                projected=classified_attachment(self,s,words[1:],text)
                if projected is None and isinstance(s,Ref) and s.sort=='kind' and not self.w.chronological:
                    projected=nominal_projection(self,s,words[1:],text)
                if projected is not None:node=projected
                elif failure is not None:raise failure
                else:self.w.__dict__.update(trial.__dict__)
            else:self.w.__dict__.update(trial.__dict__)
        elif (not query and not self.w.chronological and getattr(self.w,'active_reading',False)
              and words[0].lower() in self.w.forms and self.quantity_argument_start(words[1:])):
            from .grounding import blocking_gap
            from .reading import open_attachment
            trial=self.w.fork();gg=type(self)(trial)
            try:node=gg.pred(s,words,text,query,scoped=scoped)
            except Gap as exc:
                if blocking_gap(exc):raise
                quantity=self.quantitative_operand(words[1:],s,text,query=query)
                if quantity is None:raise
                fields=dict(open_attachment(s,words,'open_quantitative_role:'+str(exc)).roles)
                node=atom('unresolved_fragment',**fields,argument=quantity,relation=Ref(self.w.forms[words[0].lower()],'frame'))
            else:self.w.__dict__.update(trial.__dict__)
        elif not query and not self.w.chronological and getattr(self.w,'active_reading',False):
            # Preserve the native controller at a failed predicate boundary.
            # The failed trial cannot leak witnesses or role commitments.
            from .reading import recover_event_predicate
            trial=self.w.fork();gg=type(self)(trial)
            try:node=gg.pred(s,words,text,query,scoped=scoped)
            except Gap as exc:node=recover_event_predicate(self,s,words,text,exc)
            else:self.w.__dict__.update(trial.__dict__)
        else:node=self.pred(s,words,text,query,scoped=scoped)
        low=[x.lower() for x in words];head=low[0]
        for phrase,surface in self.w.seed.get("predicate_phrases",{}).items():
            if low[:len(phrase.split())]==phrase.split():head=surface;break
        frame=self.w.seed['frames'].get(self.w.forms.get(head),{})
        expression=self.w.seed.get('predicate_expressions',{}).get(head)
        stative=(bool(expression.get('stative')) if expression and expression.get('kind')=='meaning'
                 else bool(frame.get('stative')))
        occurrence=head in self.w.seed['completed_forms'] and bool(frame) and not stative
        compound_past=(expression and expression.get('kind')=='meaning' and not isinstance(node,Atom)
                       and (head in self.w.seed['completed_forms'] or explicit_past))
        if compound_past:
            # One lexical tense does not license a single event flag over
            # mixed states, observations and actions. Retain each native
            # scope as a historical description; execution needs an explicit
            # occurrence contract for each actual event.
            from .composition import completed_query
            node=completed_query(self.w,node);occurrence=False
        if stative and not compound_past and (head in self.w.seed['completed_forms'] or explicit_past):
            # Tense scopes a descriptive state. It neither drops the past
            # marker nor executes the state's slot projection in the present.
            if not (isinstance(node,Form) and node.op=='past'):
                node=Form('past',(node,))
        if explicit_past:
            if stative or compound_past:
                occurrence=False
            else:
                if not isinstance(node,Atom) or node.predicate not in self.w.seed['frames']:raise Gap('explicit_past_scope_unresolved')
                occurrence=True
        if len(low)>3 and low[0] in {'was','were'} and low[2]=='by' and low[1] in self.w.seed.get('passive_forms',[]):occurrence=True
        if (not self.w.chronological and getattr(self.w,'active_reading',False)
                and isinstance(node,Form) and node.op=='past'):
            occurrence=False
        if not query:
            from .transitions import reported_completion
            node,occurrence=reported_completion(self.w,node,occurrence)
        from .grounding import resolve
        from .reasoning import free_vars
        from .grounding import constraints
        # A shared controller is an actual native variable until every owned
        # predicate has supplied its constraints. Do not resolve (or erase)
        # its domain prematurely. Ordinary atomic reads retain the old path.
        pending=getattr(self.w,'joint_binding',False) and any(v in self.w.holes for v in free_vars(node))
        if pending:
            if not constraints(self.w,node):raise Gap('incompatible_roles')
            return node,occurrence
        node=resolve(self.w,node,occurrence=occurrence and not query)
        # An unresolved matrix subject is not a known contextual focus.
        # Preserve its domain in the same local discourse participants; do
        # not let an earlier focus masquerade as this subject.
        if isinstance(s,Var) and s in getattr(self.w,'_decode_open_domains',{}):
            self.w.focus=None;self.w.meaning_focus=None
            self.w.remember_discourse(node)
            self.w.holes.clear()
            return node,occurrence
        # Bind focus from the resolved root, not the discarded hole.
        if isinstance(s,Var):
            from .grounding import atoms
            vals=[dict(a.roles).get('subject') for a in atoms(node)]
            s=next((v for v in vals if isinstance(v,Ref)),None)
        from .grounding import atoms
        for a in atoms(node):
            for _,v in a.roles:
                if isinstance(v,Ref):
                    self.w.mention(v)
                    if v in self.w.entities and self.w.entities[v].provisional:
                        self.w.interpretation_refs.append('provisional:'+self.w.entities[v].introduction)
        if not getattr(self.w,'joint_binding',False):self.w.holes.clear()
        if isinstance(s,Ref):self.w.focus=s
        elif (not query and not self.w.chronological
                and getattr(self.w,'active_reading',False)):
            from .nominals import is_pending
            if is_pending(s):
                # An owned whole noun remains a discourse participant while
                # its modifiers/type are open. Keep its exact identity as
                # the conceptual focus; never substitute the guessed head or
                # introduce an instance. The ordinary IT resolver retains
                # competing source participants and reference dependencies.
                identity=dict(s.roles).get('identity')
                if isinstance(identity,Ref) and identity.sort=='kind':
                    self.w.focus=identity
                    self.w.interpretation_refs.append('owned_nominal_focus:'+self.w.input_id)
        from .relational import contract
        self.w.meaning_focus=s if (contract(self.w,s) or {}).get('referential_slot') else None
        self.w.remember_discourse(node,focus=s)
        return node,occurrence
    @traced('clause','words')
    def clause(self,words,text,query=False,*,_open=False):
        epistemic=self._clause_initial_epistemic(
            words,text,query,reader=lambda gg,rest: gg.clause(rest,text,query))
        if epistemic is not None:return epistemic
        if not query and not self.w.chronological:
            relation=self.numeric_relation(words,text)
            if relation is not None:return relation,False
        if words:
            self.open_quantifier(words,text)
            quantified=self.quantified_state(words,text,report=False,query=query)
            if quantified is not None:return quantified
        low=[x.lower() for x in words]; finite=BE|HAVE|set(self.w.forms)|set(self.w.seed['modal_forms'])|set(self.w.seed['intent_forms'])|{'not'}
        # Source clauses already enumerate owned open predicate boundaries.
        # Questions must reach the same constructor for an inflected or
        # misspelled known/retained action, before any exact finite-form gate.
        if query:finite|={word for word in low[1:] if self.graded_action_boundary(word)}
        finite|={low[i] for i in range(1,len(low)-1) if low[i] in AUX and low[i+1]=='not' or low[i]=='did' and low[i+1] in self.w.forms}
        # A declared pre-finite temporal modifier qualifies the proposition,
        # not the subject's nominal head. Reuse the ordinary clause after
        # removing only the owned modifier; its participant introductions and
        # past scope remain native and source-owned.
        markers=self.w.seed.get('relative_temporal_adverbs',{})
        for i in range(1,len(words)-1):
            modifier=markers.get(low[i],{})
            if modifier.get('position')!='before_predicate' or low[i+1] not in finite:continue
            from .situations import qualified
            trial=self.w.fork()
            node,occ=type(self)(trial).clause(words[:i]+words[i+1:],text,query,_open=_open)
            if modifier.get('scope')=='past_action' and not occ:
                from .composition import completed_query
                node=completed_query(trial,node)
            self.w.__dict__.update(trial.__dict__)
            return qualified(node,occurrence=occ,time=Ref(f'{self.w.source}:{self.w.input_id}:{modifier["label"]}','relative_time')),False
        cuts=[i for i in range(1,len(words)) if low[i] in finite or any(low[i:i+len(p.split())]==p.split() for p in self.w.seed.get('predicate_phrases',{}))]
        if not query and self.w.chronological:
            cuts=[i-1 if i>1 and low[i-1]=='now' and low[i] in {'have','has'} else i for i in cuts]
        if not query and (_open or not cuts):cuts=self.open_clause_cuts(words)
        successes=[]; errors=[]; partial_subjects=[]
        for cut in cuts:
            trial=self.w.fork();g=Grounder(trial)
            try:
                literal_classification=(low[cut] in {'is','are'} and
                    (' '.join(low[cut+1:]) in trial.seed['kinds'] or
                     low[cut+1:cut+4] in (['a','kind','of'],['a','type','of'],['a','sort','of'])))
                if low[cut] in {'is','are'}:
                    prefix=words[:cut];head=prefix[1].lower() if prefix[0].lower() in ARTICLE and len(prefix)>1 else prefix[0].lower()
                    if head in trial.seed.get('relational_nouns',{}):
                        label=' '.join(low[cut+1:]);label=label[4:] if label.startswith('the ') else label
                        value=g.np(words[cut+1:],text,query=query,as_kind=not trial.chronological and not trial.candidates(label),concept=True,allow_new=False)
                        node=g.relational_complement(prefix,text,value,query)
                        if node is not None:
                            successes.append((node,False,trial));continue
                # Only an indefinite subject in a definitional/expository input
                # yields a class-level description. Never an unrestricted universal.
                is_kind=(not trial.chronological and (low[0] in ('a','an') or (cut==1 and self.singular(low[0])!=low[0] and low[cut] not in {'is','was','has'} and not any(e.label==low[0] and e.display for e in trial.entities.values()))) and low[cut] in BE|HAVE|set(trial.seed['modal_forms'])|{'do','does'})
                if not trial.chronological and low[cut] in trial.forms and low[cut] not in trial.seed['completed_forms'] and (low[0] in ('a','an') or cut==1 and words[0].lower()==words[0] and self.singular(low[0])!=low[0]):is_kind=True
                if not trial.chronological and cut>1 and low[0] not in ARTICLE|PRONOUN and low[cut] in BE|HAVE|set(trial.forms) and low[cut] not in trial.seed['completed_forms'] and self.singular(low[cut-1])!=low[cut-1]:
                    from .nominals import shape
                    try:description=shape(trial.seed,g.kind(words[:cut]))
                    except Gap:description=None
                    if description and description['licensed']:is_kind=True
                if not query and trial.chronological and low[0] in ('a','an') and (low[cut] in trial.seed['modal_forms'] or low[cut]=='not'):
                    raise Gap('indefinite_scope_unresolved')
                # Sentence-initial capitalization is not a name when plural
                # morphology and present agreement both license a generic kind.
                if not trial.chronological and cut==1 and self.singular(low[0])!=low[0] and low[cut] in trial.forms and not trial.candidates(low[0]):
                    forms=trial.seed['frames'][trial.forms[low[cut]]]['forms']
                    if low[cut]+'s' in forms or low[cut]+'es' in forms:is_kind=True
                if not query and not trial.chronological and low[cut]=='is' and not trial.candidates(' '.join(low[:cut])):
                    from .concepts import claim_concept_attested
                    label=Ref(' '.join(low[:cut]),'kind')
                    if low[cut+1:cut+4] in (['a','kind','of'],['a','type','of']) or (low[0] not in ARTICLE and (label.name in trial.seed['kinds'] or claim_concept_attested(trial,label))):is_kind=True
                if (not query and not trial.chronological and low[cut] not in finite and
                        low[0] in {'a','an'} and not (len(low[cut])>4 and low[cut].endswith('ed'))):is_kind=True
                if (not query and not trial.chronological and low[cut] not in finite
                        and low[0] not in ARTICLE|PRONOUN and not (len(low[cut])>4 and low[cut].endswith('ed'))
                        and self.singular(low[cut-1])!=low[cut-1]
                        and not trial.candidates(' '.join(low[:cut]))):is_kind=True
                if (not query and not trial.chronological and low[cut] not in finite
                        and low[0] not in ARTICLE|PRONOUN
                        and any(low[cut-1].endswith(suffix) and len(low[cut-1])>len(suffix)+2
                                for suffix in trial.seed.get('abstract_nominal_suffixes',()))
                        and not trial.candidates(' '.join(low[:cut]))):is_kind=True
                if not query and not trial.chronological and low[0] not in ARTICLE|PRONOUN and low[cut] not in trial.seed['completed_forms']:
                    # A previously described kind is reusable in later prose.
                    # Capitalization alone cannot create a new named witness.
                    try:label=g.kind(words[:cut]);known=label in trial.seed['kinds'] or Ref(label,'kind') in trial.kind_edges()
                    except Gap:known=False
                    if known and not trial.candidates(' '.join(low[:cut])):is_kind=True
                    # An abstract nominal in an explicitly controlled causal
                    # proposition can be retained as an open concept, rather
                    # than manufacturing a provisional named person. This is
                    # lexical scope evidence only: no process/type is inferred.
                    if (not known and cut==1 and not trial.candidates(low[0])
                            and any(low[0].endswith(suffix) and len(low[0])>len(suffix)+2 for suffix in trial.seed.get('abstract_nominal_suffixes',()))
                            and any(spec['content']=='controlled_clause' and low[cut] in spec['forms']
                                    and any(word in spec.get('marker',()) for word in low[cut+2:])
                                    for spec in trial.seed.get('complement_operators',{}).values())):
                        is_kind=True
                if (not query and not trial.chronological and low[cut] in {'is','are'}
                        and low[0] not in ARTICLE|PRONOUN and not trial.candidates(' '.join(low[:cut]))):
                    # A grounded mass category on the defining side establishes
                    # a conceptual description, not a fabricated named witness.
                    # The label is independent of the meaning it will acquire.
                    try:
                        label=g.kind(words[:cut],allow_label=True)
                        complement=g.kind(words[cut+1:],allow_label=True)
                        from .nominals import specialization, shape
                        composed=specialization(trial,complement)
                        candidate=shape(trial.seed,complement)
                        if (complement in trial.seed['mass_nouns'] or composed and
                                composed[1].name in trial.seed['mass_nouns'] or candidate and
                                candidate['head'] in trial.seed['mass_nouns']):is_kind=True
                    except Gap:pass
                if (not query and not trial.chronological and low[0] not in ARTICLE|PRONOUN
                        and low[cut] not in trial.seed['completed_forms'] and not trial.candidates(' '.join(low[:cut]))):
                    from .concepts import attestation
                    try:label=g.kind(words[:cut],allow_label=True)
                    except Gap:label=None
                    if label and label not in trial.seed['kinds'] and attestation(trial,Ref(label,'kind')):is_kind=True
                    elif label and (literal_classification or low[cut] in {'is','are'} and low[cut+1:cut+2] in (['a'],['an'])):
                        from .concepts import constituent_attestation
                        evidence=constituent_attestation(trial,label)
                        if evidence:
                            is_kind=True
                            trial.interpretation_refs.append('concept_constituent:'+evidence)
                if low[cut] in {'was','were'} and low[cut+2:cut+3]==['by']:is_kind=False
                if not query and not trial.chronological and low[0]=='the' and low[cut] not in trial.seed['completed_forms']:
                    try:
                        category=g.kind(words[:cut]);label=' '.join(low[1:cut])
                        if category in trial.seed['kinds'] and not trial.candidates(label) and not trial.candidates(category):
                            # Only descriptive child scope (e.g. a temporal condition) licenses the kind reading.
                            if getattr(trial,'descriptive_scope',False):is_kind=True
                    except Gap:pass
                described=getattr(trial,'descriptive_scope',False) and not trial.chronological and low[0] not in PRONOUN|{'my','your','his','her','its','our','their'} and "'" not in words[:cut] and not all(w[:1].isupper() for w in words[:cut]) and not trial.candidates(' '.join(low[:cut]))
                if described and getattr(trial,'generic_condition_scope',False):
                    label=' '.join(low[1:cut] if low[0] in ARTICLE else low[:cut])
                    if trial.candidates(label):described=False;is_kind=False
                episodic_indefinite=(not query and low[0] in {'a','an'}
                    and low[cut] in {'had','was','were'}|set(trial.seed['completed_forms'])
                    and not described and not any(getattr(trial,key,False) for key in
                        ('functional_scope','instructional_scope','inquiry_scope','conditional_participants')))
                if episodic_indefinite:is_kind=False
                genitive_kind=False
                if not query and not trial.chronological and "'" in words[:cut] and low[cut] not in trial.seed['completed_forms']:
                    i=words[:cut].index("'")
                    if i>0 and low[i+1:i+2]==['s'] and i+2<cut:
                        try:
                            bearer,head=g.kind(words[:i]),g.kind(words[i+2:cut])
                            known=lambda x:x in trial.seed['kinds'] or Ref(x,'kind') in trial.kind_edges()
                            genitive_kind=known(bearer) and known(head) and not trial.candidates(bearer) and not trial.candidates(' '.join(low[:i]))
                        except Gap:pass
                # The same native nominal builder serves bare descriptive
                # subjects and explicit concept operands. Evidence from its
                # contract licenses scope; capitalization alone does not.
                descriptor=None
                # An addressed category reply names the exact selected kind.
                # Do not reinterpret its surface as a new individual or
                # a differently structured compound. Keep the original
                # category independent of the relation that prompted inquiry.
                reply=getattr(trial,'reading_reply_context',None)
                if (not query and not trial.chronological and getattr(trial,'active_reading',False)
                        and reply and reply.get('kind')=='reading_category'
                        and g._owns_source(words,text,getattr(trial,'_decode_owned_span',None)) and low[cut] in {'is','are'}
                        and low[cut+1:cut+2] in (['a'],['an'])
                        and g.nominal_boundary(words[cut+1:],open_label=True)
                        and not any(getattr(trial,k,False) for k in ('descriptive_scope','instructional_scope','functional_scope','inquiry_scope','conditional_participants'))):
                    from .model import decode
                    target=decode(reply['value'])
                    label=' '.join(low[1:cut] if low[0] in {'a','an'} else low[:cut])
                    if isinstance(target,Ref) and target.sort=='kind' and label==target.name and not trial.candidates(label):
                        descriptor=target;is_kind=True
                postmodified=(cut==3 and low[0]=='the' and len(low[2])>3 and low[2].endswith('ed')
                              and low[2] not in trial.forms and g.nominal_head(low[1]) in trial.seed['kinds'])
                structured_subject=low[0]=='the' and (postmodified or any(w in {'in','on','at','by','of'}|set(trial.seed.get('nominal_participant_markers',{})) for w in low[1:cut]))
                bare=words[1:cut] if low[0] in ARTICLE else words[:cut]
                property_head=(bare[0].lower() if len(bare)>2 and bare[1].lower()=='of' else
                               bare[-1].lower() if "'" in bare else None)
                if (descriptor is None and getattr(trial,'active_reading',False) and not trial.chronological and property_head is not None and
                        'property dimension' in trial.ancestors(property_head)):
                    # The native property contract owns its bearer even when
                    # that bearer is provisional or the predicate is past.
                    # Preserve actual individual identity instead of forcing
                    # every property owner through generic kind decoding.
                    nominal_trial=trial.fork();ng=type(self)(nominal_trial)
                    try:
                        descriptor=ng.np(words[:cut],text,query=query,concept=True,subject=True,as_kind=described or is_kind)
                        trial.__dict__.update(nominal_trial.__dict__)
                    except Gap:descriptor=None
                if (descriptor is None and getattr(trial,'active_reading',False) and not query and not trial.chronological):
                    from .concepts import active_concept_reference
                    descriptor=active_concept_reference(g,words[:cut],'entity',subject=True)
                # A native action delimits the queried subject. Extending this
                # recovery across arbitrary copular inversion would manufacture
                # open nominal alternatives from parts of the predicate.
                if (descriptor is None and (not query or getattr(trial,'active_reading',False) and low[cut] in trial.forms)
                        and not trial.chronological and (low[0] not in ARTICLE|PRONOUN or structured_subject)
                        and low[cut] not in trial.seed['completed_forms']
                        and not trial.candidates(' '.join(low[:cut]))
                        and not all(w[:1].isupper() for w in words[:cut])):
                    nominal_trial=trial.fork();ng=type(self)(nominal_trial)
                    try:
                        candidate=ng.np(words[:cut],text,query=query,as_kind=True,concept=True,allow_new=False)
                        from .relational import report
                        from .nominals import shape, is_pending
                        if is_pending(candidate) and literal_classification:
                            is_kind=True
                        elif isinstance(candidate,Atom) and (is_pending(candidate) or report(nominal_trial,candidate)[0] is True or candidate.predicate in {'participant_description','located','restricted'} and report(nominal_trial,candidate)[0] is not False):
                            descriptor=candidate;trial.__dict__.update(nominal_trial.__dict__)
                        elif isinstance(candidate,Ref) and not query:
                            structure=shape(trial.seed,candidate.name)
                            if structure and structure['licensed']:is_kind=True
                    except Gap as exc:
                        # A matrix predicate has already delimited this nominal.
                        # Preserve its native relational head and nested open
                        # dependencies without licensing an actual witness.
                        from .grounding import blocking_gap
                        if (not query and getattr(trial,'active_reading',False) and not blocking_gap(exc)
                                and low[cut] in finite and len(cuts)==1):
                            from .reading import recursive_owned_operand
                            try:
                                candidate=recursive_owned_operand(ng,words[:cut],text)
                                descriptor=candidate;trial.__dict__.update(nominal_trial.__dict__)
                            except Gap:pass
                # A definite category description can be conceptual even
                # before the name has been encountered. Prefer this reading
                # only in the active descriptive world, for an explicit
                # nominal class complement with no individual antecedent.
                # A situated or named witness always keeps its own identity.
                generic_preference=False
                if (descriptor is None and not query and not trial.chronological
                        and getattr(trial,'active_reading',False) and not is_kind
                        and low[0]=='the' and low[cut] in {'is','are'}
                        and low[cut+1:cut+2] in (['a'],['an'],['the'])
                        and len(low[1:cut])<=4 and g.owned_nominal_boundary(words[:cut])
                        and not getattr(trial,'conditional_participants',())
                        and not any(getattr(trial,k,False) for k in ('functional_scope','instructional_scope','inquiry_scope'))):
                    from .reading import explicit_category
                    candidate=explicit_category(g,words[:cut])
                    if candidate is not None and not trial.candidates(candidate.name) and not trial.candidates(' '.join(low[1:cut])):
                        descriptor=candidate;generic_preference=True
                g.classified_name=(not query and not is_kind and low[cut] in {'is','are'} and low[cut+1:cut+2] in (['a'],['an']))
                owned_quantity=(getattr(trial,'active_reading',False) and not query and not trial.chronological and
                                g.quantity_argument_start(words[cut+1:]) and g.owned_nominal_boundary(words[:cut]))
                owned_generic=(getattr(trial,'active_reading',False) and not query and not trial.chronological
                               and is_kind and low[cut] in finite and g.owned_nominal_boundary(words[:cut])
                               and low[0] in {'a','an'} and len(cuts)==1)
                nominal_before=trial.fork() if owned_quantity or owned_generic else None
                fresh_subject=(not query and not trial.chronological
                    and not getattr(trial,'instructional_scope',False)
                    and getattr(trial,'_conditional_participant_scope',())[:1]==('result',)
                    and (low[0] in {'a','an'} or low[:cut]==['something']))
                bound_before=trial.fork() if fresh_subject else None
                subject_binding=None
                query_subject=(query and low[0] in {'a','an'} and
                    (getattr(trial,'past_query',False) or low[cut] in trial.seed['completed_forms']))
                try:
                    if query_subject:
                        domain=g.np(words[:cut],text,query=True,as_kind=True,concept=True,allow_new=False)
                        s=Var('@question_subject','entity');subject_binding=(s,domain)
                    elif fresh_subject:
                        # A consequent's new subject is an owned existential,
                        # not the antecedent's equal-named generic kind. Reuse
                        # the native nominal boundary and participant binder.
                        from .grounding import digest
                        domain=g.np(['entity'] if low[:cut]==['something'] else words[1:cut],
                            text,query=query,as_kind=True,concept=True,allow_new=False,
                            allow_label=is_kind and literal_classification)
                        s=Var('@result:'+digest([trial.input_id,trial._conditional_participant_scope,
                            getattr(words[0],'start',None),getattr(words[cut-1],'end',None),
                            list(map(str,words[:cut]))])[:16],'entity')
                        subject_binding=(s,domain)
                    else:
                        s=descriptor if descriptor is not None else g.np(words[:cut],text,query=query,as_kind=is_kind or described or genitive_kind,subject=True,concept=described or genitive_kind,
                               allow_label=is_kind and (literal_classification or low[cut] not in finite or low[cut] in {'is','are'} and low[cut+1:cut+2] in (['a'],['an'])))
                except Gap as exc:
                    from .grounding import blocking_gap
                    if nominal_before is None or blocking_gap(exc):raise
                    if not owned_quantity and not str(exc).startswith(('unresolved_nominal:','nominal_budget')):raise
                    trial.__dict__.update(nominal_before.__dict__)
                    s=g.retain_owned_subject(words[:cut])
                if (getattr(trial,'active_reading',False) and not query and not trial.chronological
                        and not _open and low[cut] in finite
                        and (isinstance(s,Ref) and s.sort in {'entity','kind'} or
                             isinstance(s,Atom) and s.predicate in {'property_of','unresolved_nominal','restricted','located','participant_description'})):
                    # A successful nominal boundary survives a failed predicate.
                    # Snapshot before the predicate can introduce other operands.
                    partial_subjects.append((s,cut,trial.fork()))
                node,occurrence=g.anchored(s,words[cut:],text,query)
                if subject_binding is not None:
                    if occurrence:raise Gap('quantifier_witness_unresolved')
                    root=g.bind_arguments(node,[subject_binding])
                    if query_subject:node=root
                    else:
                        from .reading import accept_bound_description
                        enclosing=tuple(v for v in getattr(bound_before,'conditional_participants',()) if isinstance(v,Var))
                        g=type(self)(bound_before)
                        node,occurrence=accept_bound_description(g,trial,root,outer_bound=enclosing)
                        trial=g.w
                if generic_preference and not occurrence:
                    from .reading import open_attachment
                    # The alternative is descriptive evidence, not an
                    # asserted class identity or an invented individual.
                    node=open_attachment(s,words[:cut],'native_nominal_preference',content=node,obligation='definite_generic_identity')
                if (not query and trial.chronological and low[:cut] in (['i'],['you'],['we'],['they'])
                        and low[cut] in trial.seed.get('same_form_tenses',()) and isinstance(node,Atom)
                        and node.predicate in trial.seed['frames'] and not trial.seed['frames'][node.predicate].get('stative')):
                    raise Gap('tense_scope_ambiguous',{'surface':low[cut],'meaning':encode(node),
                        'alternatives':[{'meaning':encode(node),'occurrence':False},{'meaning':encode(node),'occurrence':True}],
                        'resolution_status':'ambiguous'})
                if not query and low[cut] not in finite:
                    # A local grammatical prior ranks still-open clause
                    # boundaries. It never supplies the verb's meaning or
                    # erases competing parses. A compact nominal controller
                    # before a marked predicate is stronger than absorbing
                    # that same candidate predicate into an opaque subject.
                    nominal_head=low[cut-1]
                    noun_cue=(self.singular(nominal_head)!=nominal_head
                              or nominal_head in trial.seed['kinds']
                              or any(nominal_head.endswith(suffix) for suffix in trial.seed.get('abstract_nominal_suffixes',())))
                    score=(2 if noun_cue else 0)-(cut-1)*.1
                    score-=2*sum(w in FUNCTION_WORDS for w in low[:cut])
                    if low[cut+1:cut+2] and low[cut+1] in g.open_markers():score+=1
                    if any(low[cut].endswith(suffix) for suffix in trial.seed.get('abstract_nominal_suffixes',())):score-=2
                    trial._decode_clause_preference={'score':score,'basis':'nominal_controller_boundary','cut':cut}
                successes.append((node,occurrence,trial))
            except Gap as e:errors.append(e)
        # An incomplete candidate with live alternatives cannot be silently ignored.
        pending=[e for e in errors if str(e) in {'ambiguous_reference','binding_budget','tense_scope_ambiguous'}]
        if pending and not (successes and not query and getattr(self.w,'active_reading',False) and not self.w.chronological
                and all(str(e)=='binding_budget' for e in pending)):raise pending[0]
        if not successes:
            conflicts=[e for e in errors if str(e).startswith('literal_kind_mismatch:') and 'frame' in e.detail]
            if conflicts and len({str(e.detail) for e in conflicts})==1:raise conflicts[0]
            # A known state may also have a finite verb form (e.g. open).
            # Exhaust its actual role binding before trying open predicates.
            if not query and not _open and set(self.open_clause_cuts(words))-set(cuts):
                try:return self.clause(words,text,query,_open=True)
                except Gap as e:
                    if str(e) in {'ambiguous_reference','binding_budget','clause_meaning_ambiguous'}:raise
            if len(partial_subjects)==1 and errors:
                from .grounding import blocking_gap
                if not any(blocking_gap(e) for e in errors):
                    from .reading import open_attachment,activate_owned_example_operand,conjunction
                    subject,cut,trial=partial_subjects[0]
                    node=open_attachment(subject,words[cut:],'predicate_open:'+str(errors[0]))
                    # The owned nominal chart can survive the failure of its
                    # containing predicate without pretending to settle it.
                    local=activate_owned_example_operand(type(self)(trial),subject,words[cut:],text)
                    if local is not None:node=conjunction((node,False),(local,False))[0]
                    if isinstance(subject,Ref):trial.focus=subject
                    trial.remember_discourse(node,focus=subject)
                    self.w.__dict__.update(trial.__dict__)
                    return node,False
            if not cuts and not query:
                cut=2 if len(low)>2 and low[0] in ARTICLE else 1 if len(low)>1 and (low[0] in PRONOUN or words[0][:1].isupper()) else -1
                if cut>0 and len(low)>cut and re.fullmatch('[a-z]+',low[cut]):
                    if low[cut] in FUNCTION_WORDS:raise Gap('function_word_in_predicate:'+low[cut])
                    known=cut==1 or low[1] in self.w.seed['kinds']
                    raise Gap(('unknown_action:' if known else 'unknown_action_candidate:')+low[cut])
            raise errors[0] if errors else Gap('unknown_finite_predicate')
        from .grounding import select_interpretation
        # A constructor can explicitly own one child span. Its alternatives
        # retain that span, rather than claiming to describe the whole source.
        span=getattr(self.w,'_decode_owned_span',None)
        owned=bool(words) and (tuple(words)==getattr(self.w,'_decode_clause_owner',None)
                               or self._owns_source(words,text,span))
        surface=text
        if owned:
            surface=(words[0].source[words[0].start:words[-1].end]
                     if all(hasattr(w,'source') and w.source==words[0].source for w in words)
                     else ' '.join(words))
        return select_interpretation(self.w,successes,errors,
            missing='unknown_finite_predicate',ambiguous='clause_meaning_ambiguous',source_text=None if query else surface,
            retain_clause=not query and (owned or self._owns_source(words,text,span) and not any(getattr(self.w,k,False) for k in
                ('descriptive_scope','instructional_scope','functional_scope','inquiry_scope','conditional_participants'))))

