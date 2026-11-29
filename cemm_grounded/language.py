"""A deliberately small compositional adapter. No document-specific rules.
The grammar recognizes a bounded fragment; gaps are retained and replayable.
"""
from copy import deepcopy
import re
from .model import Atom, Form, Ref, Var, Number, atom, encode
from .world import World, Gap
from .decoding_trace import traced, source_tokens

ARTICLE={'a','an','the'}
BE={'is','are','was','were','be','am'}
HAVE={'have','has','had'}
AUX={'do','does','did'}
PRONOUN={'i','you','he','she','it','they','him','her','them','me'}
FUNCTION_WORDS=ARTICLE|{'and','or','if','unless','until','while','because','although','though','which','who','that','to','of','in','on','at','by','for','with','from','than','as','between','into','through','via','toward','towards','away-from','another'}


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


def unresolved(node):
    from .grounding import atoms
    return any(a.predicate in {'unresolved_action','unresolved_fragment','unresolved_property','unresolved_nominal'} for a in atoms(node))


class Grounder:
    def __init__(self, world, *, accommodate_named=False):self.w=world;self.accommodate_named=accommodate_named
    def tokens(self,text):
        contractions={"isn't":"is not","aren't":"are not","wasn't":"was not","weren't":"were not","didn't":"did not","doesn't":"does not","don't":"do not","can't":"can not","cannot":"can not","couldn't":"could not","won't":"will not","wouldn't":"would not","shouldn't":"should not","mustn't":"must not","hasn't":"has not","haven't":"have not","hadn't":"had not","i'm":"I am","i've":"I have","i'll":"I will","you're":"you are","you've":"you have","we're":"we are","they're":"they are"}
        return source_tokens(text,{**contractions,**self.w.seed.get('contractions',{})})
    def singular(self,w):
        if w in self.w.seed['plurals']:return self.w.seed['plurals'][w]
        if w in self.w.seed['kinds']:return w
        return w[:-1] if w.endswith('s') and len(w)>3 and not w.endswith(('ss','us','is')) else w
    def nominal_head(self,w,*,singular_marked=False):
        # Morphology proposes a known category; it cannot rename an unknown
        # entity or concept. An explicitly singular label owns its exact form.
        if singular_marked or w in self.w.seed['kinds'] or w in self.w.learned_kinds:return w
        if w in self.w.seed['plurals']:return self.w.seed['plurals'][w]
        candidate=self.singular(w)
        if candidate==w:return w
        edges=self.w.kind_edges()
        if Ref(w,'kind') in edges or self.w.candidates(w):return w
        return candidate if candidate in self.w.seed['kinds'] or Ref(candidate,'kind') in edges else w
    def number(self,t):
        return int(t) if t.isdigit() and len(t)<12 else self.w.seed['numbers'].get(t)
    @traced('category','tokens')
    def kind(self,tokens,*,allow_label=False):
        words=[w.lower() for w in tokens]; singular_marked=bool(words and words[0] in {'a','an'}); words=words[1:] if words and words[0] in ARTICLE else words
        # A classification wrapper denotes its operand, not a new kind.
        while len(words)>2 and words[:2] in (['type','of'],['kind','of'],['sort','of']):
            words=words[2:]; allow_label=True; singular_marked=bool(words and words[0] in {'a','an'})
            if words and words[0] in ARTICLE:words=words[1:]
        if words in (['this'],['that'],['these'],['those'],['another']):raise Gap('demonstrative_reference_unresolved')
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
        label=' '.join(words[:-1]+[self.nominal_head(words[-1],singular_marked=singular_marked)])
        if len(words)>1 and label not in self.w.seed['kinds'] and Ref(label,'kind') not in self.w.kind_edges():
            from .nominals import shape
            # Unknown modifiers are allowed only around a grounded head, not
            # as a catch-all for unconsumed clauses or relational syntax.
            reserved=ARTICLE|BE|HAVE|AUX|PRONOUN|(set(self.w.forms)-set(self.w.seed['kinds']))|set(self.w.seed['modal_forms'])|{'and','or','which','who','that','to','in','of','for','by','with','because','from','at','than','as','if','used','means','between','into','through','via','on'}
            if any(w in reserved for w in words[:-1]):raise Gap('nominal_scope_unresolved:'+label)
            if not allow_label and not shape(self.w.seed,label) and any(w not in self.w.seed['modifiers'] for w in words[:-1]):raise Gap('unresolved_nominal:'+label)
        return label
    @traced('nominal','words')
    def np(self,words,text,*,expected='entity',query=False,as_kind=False,subject=False,allow_new=True,concept=False,relation=None,allow_label=False):
        if not words:raise Gap('missing_operand')
        if len(words)==1 and words[0] in self.w.bound_refs:return self.w.bound_refs[words[0]]
        if query and len(words)==1 and words[0].startswith("\0"):
            return Var(words[0][1:],"any" if concept or subject else "entity")
        low=[x.lower() for x in words]; phrase=' '.join(low).replace(' ,',',')
        label_words=low[1:] if low[0] in ARTICLE else low
        local=getattr(self.w,'conditional_participants',())
        if local and (low[0]=='the' or phrase in {'it','he','she','him','her'}):
            # Scope-owned reference, not a new scene witness or recency guess.
            if low[0]=='the':
                matches=[r for r in local if r.name==' '.join(label_words) and self.w.compatibility(r,expected) is not False]
                if not matches:raise Gap('conditional_reference_unresolved')
            else:
                matches=[r for r in local if self.w.compatibility(r,expected) is not False and
                    (self.w.compatibility(r,'person') is not True if phrase=='it' else self.w.compatibility(r,'person') is not False)]
            if len(matches)!=1:raise Gap('conditional_reference_ambiguous')
            ref=matches[0]
            self.w.interpretation_refs.append('conditional_participant:'+ref.name)
            return ref
        if as_kind and allow_label and label_words[:2] in (['type','of'],['kind','of'],['sort','of']):
            return Ref(self.kind(words,allow_label=True),'kind')
        from .relational import descriptor
        relation_value=descriptor(self,words,text,query)
        if relation_value is not None:return relation_value
        if concept and any(low[i:i+3] in ([',','such','as'],[',','for','example']) for i in range(len(low)-2)):
            head=low[1] if low[0] in ARTICLE and len(low)>1 else low[0]
            if 'property dimension' in self.w.ancestors(head):
                from .relational import descriptive_operand
                description=descriptive_operand(self,words,text,query=query,as_kind=as_kind,allow_new=allow_new,relation=relation)
                if description is not None:return description
        if concept or as_kind:
            from .reading import semantic_operand
            semantic=semantic_operand(self,words,text,query=query,as_kind=as_kind,allow_new=allow_new,relation=relation)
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
                pair=(low0[-1],words0[:-1])
            if pair:
                head,operand=pair
                known=head_relations(self.w,Ref(head,'kind'))
                reserved=ARTICLE|BE|HAVE|AUX|PRONOUN|{'and','or','which','who','that','to','in','of','for','by','with','because','from','at','than','as','if','used','means','not'}
                if (known or relation and head not in self.w.seed['kinds']) and head not in reserved and head not in self.w.forms and not any(x.lower() in reserved-ARTICLE-{'of'} for x in operand):
                    # Known kinds can be used without introducing a physical
                    # witness. Unknown bare nouns retain their own kind IDs.
                    bearer=self.np(operand,text,query=query,allow_new=allow_new,concept=True,
                                   as_kind=as_kind or not self.w.chronological and (not allow_new and operand[0].lower() in {'a','an'} or operand[0].lower()=='the' and ' '.join(x.lower() for x in operand[1:]) in self.w.seed['mass_nouns']))
                    return bind(self.w,Ref(head,'kind'),bearer,relation=known[0] if len(known)==1 else relation if not known else None)
        if phrase in PRONOUN:
            self.w.interpretation_refs.append('discourse:'+phrase)
            if phrase=='it' and not self.w.chronological and getattr(self.w,'meaning_focus',None) is not None:
                value=self.w.meaning_focus
                if self.w.compatibility(value,expected) is False:raise Gap('meaning_topic_role_mismatch')
                prior=[(self.w.traces[tr].step,tr) for tr,(n,_) in self.w.claims.items() if isinstance(n,Atom) and dict(n.roles).get('subject')==value]
                if prior:self.w.interpretation_refs.append('meaning_reference:'+max(prior)[1])
                return value
            local=getattr(self.w,'semantic_antecedents',None)
            if phrase in {'they','them'} and local is not None:
                from .grounding import atoms
                from .composition import subject
                matrix=local
                while isinstance(matrix,Form) and len(matrix.args)==1:matrix=matrix.args[0]
                controller=subject(matrix)
                candidates={v for a in atoms(local) for role,v in a.roles
                            if role in {'subject','object'} and isinstance(v,Ref) and v!=controller
                            and self.w.compatibility(v,expected) is not False}
                if len(candidates)!=1:raise Gap('plural_semantic_reference_unresolved')
                value=next(iter(candidates));self.w.interpretation_refs.append('semantic_participant:'+value.name)
                return value
            if phrase in ('i','me','you'):
                r=self.w.speaker if phrase in ('i','me') else self.w.addressee
                if r is None and phrase=='you' and not self.w.chronological and (getattr(self.w,'functional_scope',False) or getattr(self.w,'generic_addressee',False)):
                    self.w.interpretation_refs.append('generic_participant:person')
                    return Ref('person','kind')
                if r is None:raise Gap('speaker_unbound')
                return self.w.mention(r)
            if phrase in ('they','them'):raise Gap('plural_or_singular_reference_unresolved')
            if phrase=='it' and self.w.focus is not None and self.w.focus.sort=='kind':return self.w.focus
            if phrase in ('he','she','him','her'):expected='person'
            antecedent=self.w.discourse_reference(phrase,expected=expected,nonperson=phrase=='it')
            if antecedent is not None:return self.w.mention(antecedent)
            return self.w.mention(self.w.resolve(expected=expected,nonperson=phrase=='it',defer=True))
        article=low[0] if low[0] in ARTICLE else None
        label=' '.join(low[1:] if article else low).replace(' ,',',')
        aliases=self.w.designations(label)
        if aliases:
            refs={r for r,_ in aliases}
            exact={r for r,e in self.w.entities.items() if e.label==label}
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
        if not self.w.chronological and article not in {'a','an'} and not self.w.candidates(label):
            from .concepts import attestation
            prior=attestation(self.w,Ref(label,'kind')) if label not in self.w.seed['kinds'] else None
            if prior:
                self.w.interpretation_refs.append(prior[0])
                return Ref(label,'kind')
        if article is None and subject and not self.w.chronological and len(words)==1 and self.singular(low[0])!=low[0] and not self.w.candidates(phrase):
            k=Ref(self.singular(low[0]),'kind')
            if k==self.w.focus or k.name in self.w.seed['kinds'] or k in self.w.kind_edges():return k
        name_words=words[1:] if article=='the' else words
        named=(article is None and low[0] not in self.w.seed['kinds'] or article=='the' and len(name_words)>1) and all(w[:1].isupper() and re.fullmatch(r'[^\W\d_]+(?:-[^\W\d_]+)*',w) or expected=='place' and w==',' for w in name_words) and name_words[-1]!=','
        # Preserve a known name exactly (James is not Jame).
        known_label=bool(self.w.candidates(phrase)) if article is None else False
        kind=label if (named or known_label) and not as_kind else self.kind(words,allow_label=allow_label)
        # Kinds are concepts, not individuals. Reading mode is explicitly supplied.
        if as_kind or (query and article in ('a','an') and not self.w.chronological):
            from .nominals import pending
            return (None if allow_label else pending(self.w,kind,words,expected)) or Ref(kind,'kind')
        if query and article in ('a','an'):raise Gap('query_existential_unresolved')
        if article is None and self.w.focus is not None and self.w.focus.sort=='kind' and self.w.focus.name==kind:return self.w.focus
        if article=='the' and self.w.focus is not None and self.w.focus.sort=='kind' and self.w.focus.name==kind:return self.w.focus
        candidates=self.w.candidates(kind,expected)
        if article in ('a','an') and not query:
            if not allow_new: raise Gap('scoped_witness_unresolved')
            return self.w.mention(self.w.introduce(kind,kind,text=text))
        if candidates:
            return self.w.mention(self.w.defer(candidates,kind,expected))
        if self.w.candidates(kind):raise Gap('literal_kind_mismatch:'+kind+':'+expected)
        if (article=='the' or query and article is None) and not self.w.chronological:
            # A definite can resume a concept already mentioned inside a
            # description, including a property with its original bearer.
            from .grounding import atoms
            from .relational import contract
            from .reasoning import free_vars
            candidates={}
            for trace,(claim,_) in self.w.claims.items():
                for term in atoms(claim):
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
        if query or not allow_new and not (named and self.accommodate_named):raise Gap('missing_reference:'+kind)
        # Accommodation: an explicitly used definite description introduces a
        # local referent, not a claim of global uniqueness. Bare known nouns
        # can denote a substance or kind only when explicitly used as a kind.
        if article=='the' or named:
            return self.w.mention(self.w.introduce(' '.join(name_words).replace(' ,',',') if named else kind,'entity' if named else kind,text=text,named=named))
        if kind in self.w.seed['kinds'] and article is None:return Ref(kind,'kind')
        raise Gap('unresolved_bare_reference:'+kind)

    def possessive(self,words,text,*,expected,query,allow_new):
        """Local association with an explicit possessor; no global ownership.
        Resolve through retained has/owner evidence before accommodating a noun.
        """
        low=[w.lower() for w in words]
        pronouns={'my':'i','your':'you','his':'he','her':'she','its':'it'}
        if low[0] in {'our','their'}:raise Gap('plural_possessor_unresolved')
        if low[0] in pronouns:owner_words=[pronouns[low[0]]];tail=words[1:]
        else:
            i=words.index("'")
            if i==0 or low[i+1:i+2]!=['s'] or i+2>=len(words):raise Gap('possessive_scope_unresolved')
            owner_words=words[:i];tail=words[i+2:]
        owner=self.np(owner_words,text,query=query,allow_new=False)
        kind=self.kind(tail)
        from .relational import bind,head_relations
        relations=head_relations(self.w,Ref(kind,'kind'))
        if relations:
            if owner_words==['it'] and not self.w.chronological:
                candidates=[]
                for candidate in getattr(self.w,'generic_antecedents',()):
                    try:bind(self.w,Ref(kind,'kind'),candidate)
                    except Gap:continue
                    candidates.append(candidate)
                if len(candidates)>1:raise Gap('ambiguous_generic_possessor')
                if candidates:owner=candidates[0]
            value=bind(self.w,Ref(kind,'kind'),owner)
            if self.w.compatibility(value,expected) is False:raise Gap('possessive_role_mismatch')
            return value
        if not isinstance(owner,Ref) or owner.sort!='entity':raise Gap('possessor_unresolved')
        members=[]
        for _,node,tr in self.w.assertions:
            if not isinstance(node,Atom):continue
            r=dict(node.roles)
            ref=r.get('object') if node.predicate=='has' and r.get('subject')==owner else None
            if ref in self.w.entities and self.w.compatibility(ref,kind) is True:members.append((ref,tr))
        for ref in self.w.entities:
            if self.w.compatibility(ref,kind) is True:
                members.extend((ref,tr) for value,tr in self.w.values(ref,'owner') if value==owner)
        refs={r for r,_ in members}
        owner_label=self.w.entities[owner].display or self.w.entities[owner].label
        if len(refs)>1:raise Gap('ambiguous_possession',{'owner':encode(owner),'owner_label':owner_label,'kind':kind,'candidates':[encode(r) for r in sorted(refs,key=lambda r:r.name)]})
        if refs:
            ref=next(iter(refs));self.w.interpretation_refs.extend('possession:'+tr for r,tr in members if r==ref)
        else:
            if query or not allow_new:raise Gap('missing_possession',{'owner':encode(owner),'owner_label':owner_label,'kind':kind})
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
                n=self.number(chunk[0].lower());kind=self.kind(chunk[1:])
                parts.append(atom('count',subject=s,object=Ref(kind,'kind'),count=Number(n)))
        return parts[0] if len(parts)==1 else Form('and',tuple(parts))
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
    def nominal_classification(self,s,words,text,query=False):
        """Apply the shared nominal builder to a classification's bearer."""
        from .relational import classify
        low=[w.lower() for w in words]
        bare=low[1:] if low and low[0] in ARTICLE else low
        # An explicit category label is source evidence about that exact
        # identity. It does not require guessing how its words compose.
        label=bare[:2] in (['type','of'],['kind','of'],['sort','of'])
        value=self.np(words,text,query=query,as_kind=True,concept=True,allow_new=False,allow_label=label)
        try:return classify(self.w,s,value)
        except Gap as exc:
            if str(exc)!='classification_descriptor_unresolved':raise
            return atom('unresolved_fragment',subject=s,content=value,
                        surface=' '.join(words),reason=str(exc))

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
            if low[:len(parts)]==parts:return self.pred(s,[surface]+words[len(parts):],text,query,scoped)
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
        if head=='not':return Form('not',(self.pred(s,tail,text,query,True),))
        if head in AUX and tail and tail[0].lower()=='not':
            content=self.pred(s,tail[1:],text,query,True)
            return Form('not',(Form('past',(content,)) if head=='did' else content,))
        modal=self.modal(s,words,text,query)
        if modal is not None:return modal
        change=self.qualitative_change(s,words,text,query)
        if change is not None:
            if head in self.w.learned_forms:self.w.interpretation_refs.append(self.w.learned_forms[head])
            return change
        if head in self.w.seed['intent_forms']:
            if not tail or tail[0].lower()!='to':raise Gap('goal_content_unresolved')
            return atom('goal',owner=s,content=self.pred(s,tail[1:],text,query,True))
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
            joins=[i for i in range(1,len(words)-1) if low[i] in {'and','or'} and low[i+1] in finite]
            if len({low[i] for i in joins})>1:raise Gap('coordination_scope_ambiguous')
            if joins:
                i=joins[0];return Form(low[i],(self.pred(s,words[:i],text,query,True),self.pred(s,words[i+1:],text,query,True)))
        if head in BE:
            if not tail:raise Gap('missing_complement')
            rest=[x.lower() for x in tail]
            if rest[0]=='not':return Form('not',(self.pred(s,[head]+tail[1:],text,query,True),))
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
                if all(x and x not in reserved and (x in self.w.seed['properties'] or x not in self.w.forms and x not in self.w.seed['kinds'] and x.isalpha()) for x in surfaces) and any(x in self.w.seed['properties'] for x in surfaces):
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
            if len(rest)>2 and rest[0] in self.w.seed['comparatives'] and rest[1]=='than':
                return self.comparison(s,tail,text,query)
            if rest[:2] in (['used','to'],['used','for']):
                return atom('function',subject=s,content=self.function_content(s,tail[2:],text,query))
            if ' '.join(rest) in self.w.seed['kinds']:
                return self.nominal_classification(s,tail,text,query)
            if rest[0] in self.w.seed.get('gerunds',{}):
                ongoing=Form('ongoing',(self.pred(s,[self.w.seed['gerunds'][rest[0]]]+tail[1:],text,query,True),))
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
            if len(rest)==1 and rest[0] in self.w.seed['properties']:
                lesson=getattr(self.w,'property_lessons',{}).get(rest[0])
                if lesson:self.w.interpretation_refs.append(lesson['id'])
                dim,val=self.w.seed['properties'][rest[0]]
                if isinstance(val,dict):
                    from .model import decode
                    return atom('state',subject=s,dimension=dim,value=decode(val))
                n=atom('state',subject=s,dimension=dim,value=True)
                return n if val else Form('not',(n,))
            # An already attested conceptual label can be reused as a
            # copular category before its own definition is complete. An
            # unknown free adjective still requires its own meaning.
            if len(rest)==1 and not self.w.chronological and not self.w.candidates(rest[0]):
                from .concepts import attestation
                category=self.nominal_head(rest[0])
                # A grounded plural complement under plural copula supplies
                # a category, not an unknown state adjective.
                if (attestation(self.w,Ref(rest[0],'kind')) or head=='are' and category!=rest[0]
                        and (category in self.w.seed['kinds'] or Ref(category,'kind') in self.w.kind_edges())):
                    return self.nominal_classification(s,tail,text,query)
            if rest[0]=='in':return atom('in',subject=s,object=self.np(tail[1:],text,expected='place',query=query,allow_new=not scoped))
            if rest[0] in ARTICLE:
                # A typed description and optional count compression.
                cut=rest.index('with') if 'with' in rest else len(rest)
                if 'and' in rest[:cut]:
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
                if cut<len(rest):return Form('and',(isa,self.with_relation(s,tail[cut+1:],text,query,scoped)))
                return isa
            reserved=ARTICLE|BE|HAVE|AUX|PRONOUN|set(self.w.forms)|set(self.w.seed['modal_forms'])|{'to','of','by','on','at','for','with','from','as','than','and','or','if','unless','which','who','that','not'}
            if len(rest)==1 and rest[0] not in reserved and all(part.isalpha() for part in rest[0].split('-')) and tail[0]==rest[0]:
                return atom('unresolved_property',subject=s,surface=rest[0])
            if len(rest)>1:
                # The nominal constructor validates boundaries and preserves
                # unresolved modifiers inside the classification operand.
                return self.nominal_classification(s,tail,text,query)
            raise Gap('copular_complement_unresolved')
        if head in HAVE:
            if not tail:raise Gap('missing_object')
            if tail[0].lower()=='not':return Form('not',(self.pred(s,[head]+tail[1:],text,query,True),))
            if tail[0].lower() in self.w.seed.get('passive_forms',()) or tail[0].lower() in self.w.seed['completed_forms']:
                return Form('perfect',(self.pred(s,tail,text,query,True),))
            # A declared quantitative property is a state operand, not a
            # possessed object or count of items. The native dimension table
            # determines admissible units independently of the surface form.
            measure=tail[1:] if tail[0].lower() in ARTICLE else tail
            names=[v.lower() for v in measure]
            dimension=self.w.seed.get('dimensions',{}).get(names[0]) if names else None
            if dimension and 'unit' in dimension and len(names)>2 and names[1]=='of':
                from .transitions import state_value
                value=state_value(self.w.seed,names[0],self.quantity(measure[2:]))
                return atom('state',subject=s,dimension=names[0],value=value)
            if self.number(tail[0].lower()) is not None:
                if len(tail)==2 and tail[1].lower() in self.w.seed.get('quantity_surfaces',{}):
                    raise Gap('quantity_bearer_dimension_unresolved')
                return self.counts(s,tail)
            if tail[0].lower() not in ARTICLE and not (query and tail[0].startswith('\0')):raise Gap('possession_or_perfect_unresolved')
            if len(tail)<2 and not query:raise Gap('missing_object')
            generic=isinstance(s,Ref) and s.sort=='kind'
            if query and not generic and tail[0].lower() in {'a','an'}:
                v=Var('@possessed','entity')
                return Form('exists',(atom('has',subject=s,object=v),),v,Ref(self.kind(tail),'kind'))
            obj=self.np(tail,text,query=query,as_kind=generic,allow_new=not scoped,concept=generic)
            return atom('has',subject=s,object=obj)
        if self.w.forms.get(head)=='become' and tail:
            condition=[x.lower() for x in tail]
            if len(condition)==1 and condition[0] in self.w.seed['properties'] or len(condition)==2 and condition[0]=='not' and condition[1] in self.w.seed['properties']:
                from .grounding import compose_result
                return compose_result(self.w,'acquire_state',s,s,self.pred(s,['is']+tail,text,query,True))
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
            return self.unknown_predicate(s,head,tail,text,query,scoped)
        if head in self.w.learned_forms:self.w.interpretation_refs.append(self.w.learned_forms[head])
        alternatives=alternate_frames(self.w.seed,head,frame)
        if not alternatives:return self.frame_arguments(s,frame,tail,text,query,scoped,surface=head)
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
                choices.append((node,trial))
            except Gap as exc:errors.append(exc)
        from .grounding import select_interpretation
        return select_interpretation(self.w,[(n,False,t) for n,t in choices],errors,
            missing='action_valency_unresolved',ambiguous='action_valency_ambiguous')[0]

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
        neg=bool(tail and tail[0].lower()=='not');tail=tail[1:] if neg else tail
        content=self.pred(s,tail,text,query,True)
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
                if not default and (pred=='function' or getattr(self.w,'functional_scope',False)):
                    default=self.w.seed.get('functional_modal_senses',{}).get(pred,{}).get(head)
                if not default:return node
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
    def operand(self,words,text,*,key,binders,query=False,scoped=False,as_kind=False,owner=None,**options):
        """A scoped indefinite binds a description, never an actual witness."""
        from .grounding import conceptual_operand
        expected=options.get('expected','entity')
        if expected.startswith('quantity:'):
            value=self.quantity(words)
            if self.w.compatibility(value,expected) is not True:raise Gap('quantity_operand_type:'+key)
            return value
        scoped=scoped or not self.w.chronological and (conceptual_operand(self.w,owner) or getattr(self.w,'descriptive_scope',False))
        if as_kind and words:
            label=' '.join(w.lower() for w in words);label=label[4:] if label.startswith('the ') else label
            if self.w.candidates(label):as_kind=False
        if len(words)>2 and [w.lower() for w in words[:2]]==['their','own'] and isinstance(owner,Ref) and owner.sort=='kind' and not self.w.chronological:
            item=self.np(words[2:],text,query=query,allow_new=False,as_kind=True,concept=True)
            self.w.interpretation_refs.append('reflexive_possession:'+owner.name)
            return atom('possessed',subject=item,owner=owner)
        if words and words[0].lower() in {'a','an'} and not as_kind and (scoped or query and self.w.chronological):
            value=Var('@argument:'+key,'entity')
            domain=self.np(words,text,query=query,as_kind=True,concept=True,allow_new=False)
            if self.w.compatibility(domain,options.get('expected','entity')) is False:raise Gap('scoped_argument_type')
            binders.append((value,domain))
            return value
        return self.np(words,text,query=query,allow_new=not scoped,as_kind=as_kind,**options)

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
            if not spec:return None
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
            if low[1:] and not rate_tail and low[1:] not in [[x] for x in spec.get('particles',())]:return None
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
            if rate_tail:
                if low.count('every')!=1:raise Gap('rate_interval_boundary')
                i=low.index('every');amount=self.quantity(words[2:i]);interval=self.quantity(words[i+1:])
                from .quantities import canonical
                if not isinstance(amount,Number) or not isinstance(interval,Number) or amount.value<=0 or direction not in {'increase','decrease'}:raise Gap('rate_quantity_unresolved')
                amount=canonical(amount);interval=canonical(interval)
                node=atom('rate_change',property=prop,delta=Number(amount.value if direction=='increase' else -amount.value,amount.unit),duration=interval)
            else:node=atom('property_change',property=prop,direction=Ref(direction,'change'))
            if report(self.w,node)[0] is False:raise Gap('change_property_grounding')
            nodes.append(node)
        return nodes[0] if len(nodes)==1 else Form(join,tuple(nodes))

    def quantity(self,words):
        low=[w.lower() for w in words]
        if low and low[0] in ARTICLE:low=low[1:]
        if len(low)<2:raise Gap('quantity_bound_unresolved')
        unit=self.w.seed.get('quantity_surfaces',{}).get(low[-1])
        if unit is None:raise Gap('quantity_unit_unresolved:'+low[-1])
        prefix=low[:-1]
        if len(prefix)==1:
            value=self.number(prefix[0])
            if value is not None:return Number(value,unit)
        scale=self.w.seed.get('quantity_scales',{}).get(' '.join(prefix))
        if scale:return atom('quantity_scale',unit=Ref(unit,'unit'),scale=Ref(scale,'quantity_scale'))
        raise Gap('quantity_bound_unresolved')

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
        j=ends[0];lower=self.quantity(tail[i+1:j]);upper=self.quantity(tail[j+1:])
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
        label=' '.join(bare[:-1]+[self.nominal_head(bare[-1],singular_marked=low[0] in {'a','an'})])
        if label in self.w.seed['kinds'] or Ref(label,'kind') in self.w.kind_edges() or self.w.candidates(label):return True
        if not self.w.chronological:
            from .concepts import attestation
            if attestation(self.w,Ref(label,'kind')):return True
        if any(w in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN|{'not'} or w in self.w.seed['modal_forms'] for w in bare):return False
        from .nominals import shape
        spec=shape(self.w.seed,label)
        if spec and spec['licensed']:return True
        if not marked and all(w[:1].isupper() for w in words) and all(w.isalpha() for w in words):return True
        return (open_label and marked and 1<=len(bare)<=3 and all(w.isalpha() for w in bare)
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
        for i in range(1,min(len(words),12)):
            if i in owned:continue
            head=low[i];tail=words[i+1:]
            if (not head.isalpha() or head in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN|{'not'}
                    or head in self.w.seed['modal_forms'] or head in self.w.seed['properties']):continue
            # Known noun senses do not authorize an invented verb sense.
            # A reviewed action binding can still supply that alternative.
            if head in self.w.seed['kinds'] and head not in self.w.forms:continue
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
                if not result_shaped and not marks and not timed:continue
            # No evidence for the verb/noun boundary in a bare new phrase.
            if not tail and low[0] in ARTICLE and not self.nominal_boundary(words[:i]):continue
            out.append(i)
        return out

    def unknown_predicate(self,s,head,tail,text,query,scoped):
        if head in FUNCTION_WORDS:raise Gap('function_word_in_predicate:'+head)
        if not head.isalpha():raise Gap('unknown_action:'+head)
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
                roles[role]=self.operand(tail[i+1:end],text,key=role,binders=binders,owner=s,
                    expected=types[role],query=query,scoped=scoped,concept=generic or role in spec.get('concept_roles',()),
                    as_kind=generic)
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
                                     allow_label=self.nominal_boundary(tail[:start],open_label=True))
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
            index=-1 if tail[-1].lower() in adverbials else 0 if not spec['pattern'] and tail[0].lower() in adverbials else None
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
        if phrases:tail=self.argument_markers(tail,phrases)
        marks={m:role for role,item in spec.get('adjuncts',{}).items() for m in item['markers']}
        cuts=[(i,marks[w.lower()]) for i,w in enumerate(tail) if w.lower() in marks]
        if cuts:
            if len({r for _,r in cuts})!=len(cuts) or any(r in roles for _,r in cuts):raise Gap('duplicate_action_adjunct')
            for j,(i,role) in enumerate(cuts):
                end=cuts[j+1][0] if j+1<len(cuts) else len(tail)
                roles[role]=self.operand(tail[i+1:end],text,key=role,binders=binders,owner=s,expected=spec['adjuncts'][role]['kind'],query=query,scoped=scoped,concept=True,as_kind=generic and role in spec.get('kind_roles',()))
            tail=tail[:cuts[0][0]]
        pattern=spec['pattern']
        for i,part in enumerate(pattern):
            if isinstance(part,list):
                if pos>=len(tail) or tail[pos].lower() not in part:raise Gap('frame_separator:'+frame)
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
                    meaning,done=compose(self,clause,text,query) or self.clause(clause,text,query)
                    if set(self.w.entities)!=prior:raise Gap('scoped_clause_witness_unresolved')
                    roles[part]=Form('past',(meaning,)) if done else meaning
            else:
                chunk=tail[pos:stop];low_chunk=[w.lower() for w in chunk]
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
                else:roles[part]=self.operand(chunk,text,key=part,binders=binders,owner=s,expected=spec['roles'][part],query=query,scoped=scoped,concept=part in spec.get('concept_roles',()),relation=spec.get('relational_arguments',{}).get(part),as_kind=generic and (part in spec.get('kind_roles',()) or scoped and part in spec.get('concept_roles',()) and bool(chunk) and chunk[0].lower() in {'a','an'}))
            pos=stop
        if pos!=len(tail):raise Gap('unconsumed_action_arguments:'+frame)
        defaults=self.w.seed.get('surface_role_defaults',{}).get(surface,{})
        if defaults.get('frame')==frame:
            from .model import decode
            for role,value in defaults['roles'].items():
                value=decode(value)
                if role in roles and roles[role]!=value:raise Gap('lexical_role_conflict:'+role)
                roles.setdefault(role,value)
        node=atom(frame,**roles);self.w.check_frame(node)
        if not query and not self.w.chronological and not binders:
            from .situations import qualified
            for role,value in roles.items():
                if role=='subject' or role in spec.get('local_patient_roles',()) or not isinstance(value,Atom) or value.predicate!='located':continue
                loc=dict(value.roles)
                if loc['relation']!=Ref('in','spatial') or not isinstance(loc['location'],Ref):continue
                alternate=qualified(atom(frame,**{**roles,role:loc['subject']}),place=loc['location'])
                return atom('unresolved_fragment',subject=s,content=node,alternative=alternate,
                            surface=' '.join(str(w) for w in tail),reason='spatial_attachment_ambiguous')
        return self.bind_arguments(node,binders)
    def decode(self,text,query=False):
        if getattr(self.w,'language_adapter','en')=='native':
            from .native_pieces import decode_text
            return decode_text(self.w,text,query)
        words=self.tokens(text);low=[w.lower() for w in words]
        for phrase in self.w.seed.get('discourse_prefixes',{}):
            parts=phrase.split()
            if not query and low[:len(parts)+1]==parts+[',']:
                prior=getattr(self.w,'discourse_mode',None);self.w.discourse_mode=phrase
                try:return self.decode_words(words[len(parts)+1:],text,query)
                finally:
                    if prior is None:self.w.__dict__.pop('discourse_mode',None)
                    else:self.w.discourse_mode=prior
        return self.decode_words(words,text,query)
    @traced('interpretation','words')
    def decode_words(self,words,text,query=False):
        if query:return self._decode_words(words,text,True)
        from .grounding import select_interpretation
        candidates=[];errors=[]
        for operation in ('instruction','_decode_words'):
            trial=self.w.fork();g=type(self)(trial)
            try:
                result=getattr(g,operation)(words,text)
                if result is None:continue
                node,occurrence=(result,False) if operation=='instruction' else result
                candidates.append((node,occurrence,trial))
            except Gap as exc:errors.append(exc)
        return select_interpretation(self.w,candidates,errors,
            missing='source_meaning_unresolved',ambiguous='source_force_ambiguous',collect_failures=True)

    @traced('declarative','words')
    def _decode_words(self,words,text,query=False):
        if not words or len(words)>80:raise Gap('token_budget')
        low=[x.lower() for x in words]
        from .composition import compose, wh
        if query:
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
            answer=wh(self,words,text)
            if answer is not None:return answer
        else:
            composed=compose(self,words,text)
            if composed is not None:return composed
        # Native clock offset; only in an explicitly ordered episode.
        if len(words)>=4 and self.number(low[0]) is not None and low[1] in self.w.seed['time_units'] and low[2]=='later':
            if query or not self.w.chronological:raise Gap('relative_time_without_episode')
            if not self.w.events:raise Gap('clock_anchor_missing')
            from .quantities import canonical
            self.w.delay_seconds=int(canonical(Number(self.number(low[0]),low[1])).value)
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
            return atom('in',subject=self.np(words[2:],text,query=True),object=Var('place')),False
        if query and low[0]=='what' and len(low)>2 and low[1] in BE:
            return atom('isa',subject=self.np(words[2:],text,query=True),kind=Var('kind','kind')),False
        if query and low[0] in BE|AUX|set(self.w.seed['modal_forms']):
            aux=words[0]; key=low[0]; rest=words[1:]; options=[]
            if key in BE:
                options=[rest[:i]+[aux]+rest[i:] for i in range(1,len(rest))]
            else:
                for i in range(1,len(rest)):
                    if rest[i].lower() in self.w.forms or rest[i].lower() in HAVE|BE|{'not'} or rest[i].lower() in self.w.seed['intent_forms'] or any([x.lower() for x in rest[i:i+len(p.split())]]==p.split() for p in self.w.seed.get('predicate_phrases',{})):
                        options.append(rest[:i]+([] if key in AUX else [aux])+rest[i:])
            successes=[];pending=[]
            for option in options:
                trial=self.w.fork()
                try:
                    n,o=Grounder(trial).clause(option,text,True);successes.append((n,o,trial))
                except Gap as e:
                    if str(e) in {'ambiguous_reference','binding_budget'}:pending.append(e)
            if pending:raise pending[0]
            if not successes:raise Gap('question_inversion_unresolved')
            from .reasoning import semantic_key
            if len({semantic_key(n) for n,_,_ in successes})!=1:raise Gap('question_meaning_ambiguous')
            n,occ,trial=successes[0];self.w.interpretation_refs.extend(trial.interpretation_refs)
            if key=='did':
                def completed(node):
                    if isinstance(node,Form) and node.op=='not':return Form('not',(completed(node.args[0]),))
                    if isinstance(node,Form) and node.op=='exists':return Form('exists',(completed(node.args[0]),),node.var,node.domain)
                    return Form('past',(node,)) if isinstance(node,Atom) and node.predicate in self.w.seed['frames'] and not self.w.seed['frames'][node.predicate].get('stative') else node
                n=completed(n)
            return n,False
        return self.clause(words,text,query)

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
        low=[w.lower() for w in words];main=words;purpose=None;terminal=None
        if low[0]=='to' and ',' in words:
            i=words.index(',');purpose=words[1:i];main=words[i+1:]
        if not main:return None
        frame=self.w.forms.get(main[0].lower())
        if frame is None or main[0].lower()!=self.w.seed['frames'][frame]['forms'][0] or self.w.candidates(main[0]):return None
        if self.w.addressee is None:raise Gap('request_addressee_missing')
        trial=self.w.fork();g=type(self)(trial)
        bounds=[i for i,w in enumerate(main) if w.lower()=='until']
        if bounds:
            if len(bounds)!=1 or bounds[0] in {0,len(main)-1}:raise Gap('termination_clause_unresolved')
            i=bounds[0];terminal=main[i+1:];main=main[:i]
        if purpose is None:
            for i in range(1,len(main)-1):
                if main[i].lower()!='to':continue
                try:
                    probe=type(self)(trial.fork());probe.pred(trial.addressee,main[:i],text,scoped=True)
                except Gap as exc:
                    if str(exc)!='missing_possession':continue
                head=main[i+1].lower()
                reserved=ARTICLE|PRONOUN|BE|HAVE|AUX|{'my','your','his','her','its','our','their','and','or','if','when','which','that','in','on','at','of','from','for','with','by','to'}
                plausible=head in self.w.forms or main[i+1]==head and head.isalpha() and head not in reserved and head not in self.w.seed['kinds']
                if plausible:
                    # A declared participant separator belongs to its frame.
                    if any('to' in x for x in self.w.seed['frames'][frame]['pattern'] if isinstance(x,list)) or any('to' in x['markers'] for x in self.w.seed['frames'][frame].get('adjuncts',{}).values()):continue
                    purpose=main[i+1:];main=main[:i];break
        action=g.pred(trial.addressee,main,text,scoped=True)
        from .grounding import resolve
        action=resolve(trial,action);trial.holes.clear()
        if purpose:
            before=trial.fork()
            try:goal=g.pred(trial.addressee,purpose,text,scoped=True);goal=resolve(trial,goal);trial.holes.clear()
            except Gap as exc:
                trial.__dict__.update(before.__dict__)
                from .reading import partial
                goal=partial(trial.addressee,purpose,'instruction_purpose:'+str(exc))[0]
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
    @traced('binding','words')
    def anchored(self,s,words,text,query=False):
        """Resolve a predicate against an already established subject."""
        if not words:raise Gap('missing_predicate')
        from .grounding import conceptual_operand
        explicit_past=not query and len(words)>1 and words[0].lower()=='did' and words[1].lower() in self.w.forms
        if explicit_past:words=words[1:]
        node=self.pred(s,words,text,query,scoped=getattr(self.w,'functional_scope',False) or getattr(self.w,'descriptive_scope',False) or not self.w.chronological and conceptual_operand(self.w,s))
        low=[x.lower() for x in words];head=low[0]
        for phrase,surface in self.w.seed.get("predicate_phrases",{}).items():
            if low[:len(phrase.split())]==phrase.split():head=surface;break
        occurrence=head in self.w.seed['completed_forms'] and head in self.w.forms and not self.w.seed['frames'][self.w.forms[head]].get('stative')
        if explicit_past:
            if not isinstance(node,Atom) or node.predicate not in self.w.seed['frames'] or self.w.seed['frames'][node.predicate].get('stative'):raise Gap('explicit_past_scope_unresolved')
            occurrence=True
        if len(low)>3 and low[0] in {'was','were'} and low[2]=='by' and low[1] in self.w.seed.get('passive_forms',[]):occurrence=True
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
        from .relational import contract
        self.w.meaning_focus=s if (contract(self.w,s) or {}).get('referential_slot') else None
        self.w.remember_discourse(node,focus=s)
        return node,occurrence
    @traced('clause','words')
    def clause(self,words,text,query=False,*,_open=False):
        if not query and not self.w.chronological:
            relation=self.numeric_relation(words,text)
            if relation is not None:return relation,False
        low=[x.lower() for x in words]; finite=BE|HAVE|set(self.w.forms)|set(self.w.seed['modal_forms'])|set(self.w.seed['intent_forms'])|{'not'}
        finite|={low[i] for i in range(1,len(low)-1) if low[i] in AUX and low[i+1]=='not' or low[i]=='did' and low[i+1] in self.w.forms}
        cuts=[i for i in range(1,len(words)) if low[i] in finite or any(low[i:i+len(p.split())]==p.split() for p in self.w.seed.get('predicate_phrases',{}))]
        if not query and (_open or not cuts):cuts=self.open_clause_cuts(words)
        successes=[]; errors=[]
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
                    from .nominals import references
                    label=Ref(' '.join(low[:cut]),'kind')
                    if low[cut+1:cut+4] in (['a','kind','of'],['a','type','of']) or (low[0] not in ARTICLE and (label.name in trial.seed['kinds'] or any(label in references(n) for n,_ in trial.claims.values()))):is_kind=True
                if (not query and not trial.chronological and low[cut] not in finite and
                        low[0] in {'a','an'} and not low[cut].endswith('ed')):is_kind=True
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
                    elif label and literal_classification:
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
                structured_subject=low[0]=='the' and any(w in {'in','on','at','by','of'}|set(trial.seed.get('nominal_participant_markers',{})) for w in low[1:cut])
                if (not query and not trial.chronological and (low[0] not in ARTICLE|PRONOUN or structured_subject)
                        and low[cut] not in trial.seed['completed_forms']
                        and not trial.candidates(' '.join(low[:cut]))
                        and not all(w[:1].isupper() for w in words[:cut])):
                    nominal_trial=trial.fork();ng=type(self)(nominal_trial)
                    try:
                        candidate=ng.np(words[:cut],text,as_kind=True,concept=True,allow_new=False)
                        from .relational import report
                        from .nominals import shape, is_pending
                        if is_pending(candidate) and literal_classification:
                            is_kind=True
                        elif isinstance(candidate,Atom) and (is_pending(candidate) or report(nominal_trial,candidate)[0] is True or candidate.predicate in {'participant_description','located'} and report(nominal_trial,candidate)[0] is not False):
                            descriptor=candidate;trial.__dict__.update(nominal_trial.__dict__)
                        elif isinstance(candidate,Ref):
                            structure=shape(trial.seed,candidate.name)
                            if structure and structure['licensed']:is_kind=True
                    except Gap:pass
                s=descriptor if descriptor is not None else g.np(words[:cut],text,query=query,as_kind=is_kind or described or genitive_kind,subject=True,concept=described or genitive_kind,
                       allow_label=is_kind and (literal_classification or low[cut] not in finite or low[cut] in {'is','are'} and low[cut+1:cut+2] in (['a'],['an'])))
                node,occurrence=g.anchored(s,words[cut:],text,query)
                if (not query and trial.chronological and low[:cut] in (['i'],['you'],['we'],['they'])
                        and low[cut] in trial.seed.get('same_form_tenses',()) and isinstance(node,Atom)
                        and node.predicate in trial.seed['frames'] and not trial.seed['frames'][node.predicate].get('stative')):
                    raise Gap('tense_scope_ambiguous',{'surface':low[cut],'meaning':encode(node),
                        'alternatives':[{'meaning':encode(node),'occurrence':False},{'meaning':encode(node),'occurrence':True}],
                        'resolution_status':'ambiguous'})
                successes.append((node,occurrence,trial))
            except Gap as e:errors.append(e)
        # An incomplete candidate with live alternatives cannot be silently ignored.
        pending=[e for e in errors if str(e) in {'ambiguous_reference','binding_budget','tense_scope_ambiguous'}]
        if pending: raise pending[0]
        if not successes:
            conflicts=[e for e in errors if str(e).startswith('literal_kind_mismatch:') and 'frame' in e.detail]
            if conflicts and len({str(e.detail) for e in conflicts})==1:raise conflicts[0]
            # A known state may also have a finite verb form (e.g. open).
            # Exhaust its actual role binding before trying open predicates.
            if not query and not _open and set(self.open_clause_cuts(words))-set(cuts):
                try:return self.clause(words,text,query,_open=True)
                except Gap as e:
                    if str(e) in {'ambiguous_reference','binding_budget','clause_meaning_ambiguous'}:raise
            if not cuts and not query:
                cut=2 if len(low)>2 and low[0] in ARTICLE else 1 if len(low)>1 and (low[0] in PRONOUN or words[0][:1].isupper()) else -1
                if cut>0 and len(low)>cut and re.fullmatch('[a-z]+',low[cut]):
                    if low[cut] in FUNCTION_WORDS:raise Gap('function_word_in_predicate:'+low[cut])
                    known=cut==1 or low[1] in self.w.seed['kinds']
                    raise Gap(('unknown_action:' if known else 'unknown_action_candidate:')+low[cut])
            raise errors[0] if errors else Gap('unknown_finite_predicate')
        from .grounding import select_interpretation
        return select_interpretation(self.w,successes,errors,
            missing='unknown_finite_predicate',ambiguous='clause_meaning_ambiguous')

