"""Source-owned, replaceable form-to-situation memory.

The mechanisms in this file know how to index sequences and bind slots.  They
do not contain English words, word classes, inflections, or question forms.
Those are loaded from a curriculum and may be augmented or retracted at run
time.  The output is the same native event/state vocabulary consumed by the
situation graph; there is no second language-specific world model.
"""
from __future__ import annotations
from .meaning import observations, invalidated, predicate_span
from .learning_gate import audit, independent, practice, licensed_effects

from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
from math import log,log1p
from math import exp,fsum
from ast import literal_eval

from .construction import Lexicon, Part
from .lexical_space import LexicalSpace
from .memory_log import canonical_bytes
from .scene import Scene
from .linkage import relative_clauses
from .language import Language
from .schema_algebra import (SchemaAlgebra, SchemaAtom, SchemaTrial,
                             literal, port)


@dataclass(frozen=True,slots=True)
class FormProposal:
    claims: tuple
    sources: tuple
    confidence: float
    score: float=0.
    signature: tuple=()

    @property
    def source(self):return self.sources[0]


@dataclass(frozen=True,slots=True)
class QuestionProposal:
    operator: str
    roles: tuple
    requested: str
    source: str
    confidence: float
    flags: frozenset


class AcquiredLanguageMemory:
    """A rebuildable language model whose every convention has provenance."""

    revision=5

    def __init__(self,curriculum,*,source=None,lessons=None,selections=None,
                 exposures=None,operator_observations=None,
                 construction_observations=None,semantic_retractions=None,
                 semantic_rule_observations=None,schema_memory=None,
                 encountered_forms=None,lexical_space=None):
        if isinstance(curriculum,(str,Path)):
            path=Path(curriculum)
            blob=path.read_bytes()
            data=json.loads(blob)
            source=source or 'curriculum:'+sha256(blob).hexdigest()
        else:
            data=deepcopy(curriculum)
            source=source or 'curriculum:'+sha256(
                json.dumps(data,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        self.base=data
        self.base_source=source
        self.lessons=deepcopy(lessons or {})
        self.selections=deepcopy(selections or {})
        self.exposures=deepcopy(exposures or {})
        self.operator_observations=deepcopy(operator_observations or {})
        self.construction_observations=deepcopy(construction_observations or {})
        self.semantic_retractions=set(semantic_retractions or ())
        self.semantic_rule_observations=deepcopy(semantic_rule_observations or {})
        self.schema_memory=(SchemaAlgebra.load(schema_memory) if isinstance(schema_memory,dict)
                            else SchemaAlgebra.load(schema_memory.export())
                            if isinstance(schema_memory,SchemaAlgebra) else SchemaAlgebra())
        # Surface forms the learner has encountered in its own
        # records, keyed by observing episode identity.  Encounter is
        # discourse attestation for morphology, with the same
        # provenance and retraction lifecycle as exposures.
        self.encountered_forms={str(form):sorted({str(x) for x in ids})
                                for form,ids in (encountered_forms or {}).items()
                                if ids}
        self.lexical_space=lexical_space if lexical_space is not None else LexicalSpace()
        self._lexical_prior_cache={}
        self.operator_posteriors={}
        self.learned_effects={}
        # Bumped whenever derived language state that can change a
        # statement proposal is rebuilt; caches keyed on it are exact.
        self._proposal_version=0
        self.constructions=Language()
        self.template_language=Language()
        self._template_lessons=[]
        self.active_construction_keys=frozenset()
        self._lemma_cache={}
        self._rebuild()

    @classmethod
    def default(cls):
        root=Path(__file__).resolve().parent.parent/'curricula'
        scene=json.loads((root/'scene.json').read_text(encoding='utf8'))
        orth=json.loads((root/'orthography.json').read_text(encoding='utf8'))
        composition=json.loads((root/'compositions.json').read_text(encoding='utf8'))
        reconstruction=json.loads((root/'reconstruction.json').read_text(encoding='utf8'))
        for memory in (orth,composition,reconstruction):
            for name,value in memory.items():
                if name=='revision':continue
                if name in ('inventory','categories'):
                    target=scene.setdefault(name,{})
                    for group,items in value.items():
                        target.setdefault(group,[]).extend(items)
                elif name in ('paradigms','equivalences','actions'):
                    scene.setdefault(name,[]).extend(value)
                else:scene[name]=value
        # A language concept is not part of the mechanism merely because it
        # ships in the starter curriculum.  Pull declared packages out of the
        # anonymous base and replay them as ordinary source-owned lessons.
        # The extraction is driven entirely by curriculum data, so the same
        # mechanism packages another copula, language or construction family.
        lessons={}
        lessons.update({str(src):deepcopy(lesson) for src,lesson in
                        scene.pop('language_lessons',{}).items()})
        for package in scene.pop('language_packages',()):
            source=str(package['source']);lemma=str(package['lemma']).casefold()
            forms={str(x).casefold() for x in package.get('forms',())}
            forms.add(lemma)
            lesson={'revision':1,'forms':{form:lemma for form in sorted(forms)}}

            features=scene.setdefault('paradigm_features',{}).pop(lemma,{})
            if features:lesson['paradigm_features']={lemma:features}

            cues={}
            for tag,items in scene.setdefault('inventory',{}).items():
                owned=[x for x in items if str(x).casefold() in forms]
                if owned:
                    cues[tag]=owned
                    items[:]=[x for x in items if str(x).casefold() not in forms]
            if cues:lesson['cues']=cues

            actions=scene.setdefault('actions',[])
            owned=[x for x in actions if str(x).casefold() in forms]
            actions[:]=[x for x in actions if str(x).casefold() not in forms]
            if owned:lesson['actions']=owned

            paradigms=scene.setdefault('paradigms',[])
            owned=[row for row in paradigms if any(str(x).casefold() in forms for x in row)]
            paradigms[:]=[row for row in paradigms if row not in owned]
            if owned:lesson['paradigms']=owned

            contractions=scene.setdefault('contractions',{})
            owned={key:value for key,value in contractions.items()
                   if any(str(x).casefold() in forms for x in value)}
            for key in owned:del contractions[key]
            if owned:lesson['contractions']=owned

            morphology=scene.setdefault('morphology',{})
            memory=morphology.setdefault('memory',[])
            owned=[row for row in memory if any(str(x).casefold() in forms for x in row)]
            memory[:]=[row for row in memory if row not in owned]
            if owned:lesson['morphology_memory']=owned

            semantic=scene.setdefault('semantic_rules',[])
            owned=[deepcopy(rule) for rule in semantic
                   if (str(rule.get('source','')).startswith(source) or
                       str(rule.get('match',{}).get('operator','')).casefold()==lemma)]
            semantic[:]=[rule for rule in semantic if rule not in owned]
            for rule in owned:rule.pop('source',None)
            if owned:lesson['semantic_rules']=owned

            constructions=scene.setdefault('construction_rules',[])
            owned=[deepcopy(rule) for rule in constructions
                   if str(rule.get('source','')).startswith(source)]
            constructions[:]=[rule for rule in constructions if rule not in owned]
            for rule in owned:rule.pop('source',None)
            if owned:lesson['construction_rules']=owned
            lessons[source]=lesson
        source='curriculum:'+sha256(json.dumps(scene,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        return cls(scene,source=source,lessons=lessons)

    def _rebuild(self):
        # A rebuild always replaces the lexicon, so cached statement
        # proposals from before it are never reused.
        self._proposal_version=getattr(self,'_proposal_version',0)+1
        self._syntax_cache={}
        self._shape_priors={}
        self._lemma_cache={}
        data=deepcopy(self.base)
        inventories=data.setdefault('inventory',{})
        paradigms=data.setdefault('paradigms',[])
        paradigm_features=data.setdefault('paradigm_features',{})
        semantic_rules=data.setdefault('semantic_rules',[])
        semantic_rules[:]=[rule for rule in semantic_rules
                           if str(rule.get('source','')) not in self.semantic_retractions]
        construction_rules=data.setdefault('construction_rules',[])
        construction_rules[:]=[rule for rule in construction_rules
                               if str(rule.get('source','')) not in self.semantic_retractions]
        groups={}
        for observation in self.semantic_rule_observations.values():
            source=str(observation.get('source',''))
            for candidate in observation.get('candidates',()):
                signature=(str(candidate['operator']),str(candidate['relation']),
                           str(candidate['subject_role']),str(candidate['value_role']))
                bucket=groups.setdefault(signature,{'surfaces':set(),'support':set(),'pairs':set()})
                bucket['pairs'].add((source,tuple(candidate.get('binding',()))))
                if source:bucket['surfaces'].add(source);bucket['support'].add(source)
                bucket['support'].update(str(x) for x in candidate.get('ground_sources',()) if x)
        for signature,bucket in sorted(groups.items()):
            support_count=independent(bucket['pairs'])
            if support_count<2:continue
            operator,relation,subject_role,value_role=signature
            identity=sha256(json.dumps(signature,separators=(',',':')).encode()).hexdigest()[:16]
            source='learned:semantic:'+identity
            if source in self.semantic_retractions:continue
            semantic_rules.append({
                'id':'induced.'+identity,'source':source,
                'confidence':support_count/(support_count+1.),
                'match':{'operator':operator,
                         'roles_all':[subject_role,value_role]},
                'emit':[{'op':'state','actor':'$'+subject_role,
                         'relation':relation,'value':'$'+value_role}],
                'support':sorted(bucket['support'])})
        equivalences=data.setdefault('equivalences',[])
        categories=data.setdefault('categories',{})
        # Canonical lesson order: merged lists (paradigms, rules) must
        # not depend on dict insertion order, which JSON round trips
        # reorder (sorted keys) — that order leak broke checkpoint
        # fingerprints after any runtime lesson.
        for lesson_source,lesson in sorted(self.lessons.items()):
            for form,canonical in lesson.get('forms',{}).items():
                paradigms.append([str(canonical).casefold(),str(form).casefold()])
            for lemma,forms in lesson.get('paradigm_features',{}).items():
                target=paradigm_features.setdefault(str(lemma).casefold(),{})
                for form,tags in forms.items():
                    target.setdefault(str(form).casefold(),[]).extend(
                        str(tag).casefold() for tag in tags)
            for raw in lesson.get('semantic_rules',()):
                rule=deepcopy(raw)
                rule['source']=str(rule.get('source') or lesson_source)
                if rule['source'] not in self.semantic_retractions:
                    semantic_rules.append(rule)
            for raw in lesson.get('construction_rules',()):
                rule=deepcopy(raw)
                rule['source']=str(rule.get('source') or lesson_source)
                if rule['source'] not in self.semantic_retractions:
                    construction_rules.append(rule)
            data.setdefault('actions',[]).extend(
                str(x).casefold() for x in lesson.get('actions',()))
            data.setdefault('paradigms',[]).extend(
                [[str(x).casefold() for x in row] for row in lesson.get('paradigms',())])
            data.setdefault('contractions',{}).update(
                {str(key).casefold():[str(x).casefold() for x in value]
                 for key,value in lesson.get('contractions',{}).items()})
            data.setdefault('morphology',{}).setdefault('memory',[]).extend(
                [[str(x).casefold() for x in row]
                 for row in lesson.get('morphology_memory',())])
            data.setdefault('scalar_values',{}).update(
                {str(form).casefold():float(value) if isinstance(value,float) else int(value)
                 for form,value in lesson.get('scalars',{}).items()})
            data.setdefault('scalar_scales',{}).update(
                {str(form).casefold():float(value) if isinstance(value,float) else int(value)
                 for form,value in lesson.get('scalar_scales',{}).items()})
            data.setdefault('event_nominals',{}).update(
                {str(form).casefold():str(value).casefold()
                 for form,value in lesson.get('event_nominals',{}).items()})
            data.setdefault('order_relations',{}).update(
                {str(form).casefold():str(value).casefold()
                 for form,value in lesson.get('order_relations',{}).items()})
            equivalences.extend([[str(x).casefold() for x in row]
                                 for row in lesson.get('equivalence',()) if row])
            for parent,children in lesson.get('taxonomy',{}).items():
                categories.setdefault(str(parent).casefold(),[]).extend(
                    str(x).casefold() for x in children)
            inventories.setdefault('skip',[]).extend(
                str(x).casefold() for x in lesson.get('stopwords',()))
            for tag,forms in lesson.get('cues',{}).items():
                inventories.setdefault(str(tag),[]).extend(str(x).casefold() for x in forms)
            inventories.setdefault('ordinal',[]).extend(
                str(x).casefold() for x in lesson.get('ordinals',{}))
        # Stable de-duplication makes a checkpoint and its replay identical.
        for key,items in inventories.items():
            inventories[key]=list(dict.fromkeys(items))
        for key,items in categories.items():
            categories[key]=list(dict.fromkeys(items))
        for forms in paradigm_features.values():
            for form,tags in forms.items():forms[form]=list(dict.fromkeys(tags))
        self.scene=Scene(data)
        self.lexicon=self.scene.lex
        self._rebuild_operator_posteriors()
        self._rebuild_constructions()
        # Digest the normalized form so the fingerprint is identical
        # before and after a JSON round trip (tuples/sets/keys).
        self.fingerprint=sha256(canonical_bytes(data)).hexdigest()

    def learn(self,lesson,source):
        if not source or lesson.get('revision')!=1:
            raise ValueError('revision-one source-labelled language lesson required')
        self.semantic_retractions.discard(source)
        self.lessons[source]=deepcopy(lesson)
        self._rebuild()
        return self

    def teach_template(self,text,template,anchors,source,weight=1.,goal='T'):
        """Teach one native template construction (tag-free correspondence)."""
        if not source:
            raise ValueError('template source required')
        self.template_language.teach_template(text,template,anchors,str(source),weight,goal=goal)
        self._template_lessons.append((str(source),str(text),goal))
        self._lemma_cache.clear()
        return self

    def _familiar_words(self):
        _familiar=set()
        try:
            _familiar.update(str(x) for x in getattr(self.lexicon,'actions',()))
            _familiar.update(str(x) for x in (self.constructions.words if hasattr(self,'constructions') else ()))
            _familiar.update(str(x) for x in (self.encountered_forms or {}))
            _familiar.update(str(x) for x in getattr(self.template_language,'words',()))
        except Exception:
            pass
        return frozenset(_familiar)

    def _closed_words(self):
        """Function-word predicate declared by this language (empty for tag-free)."""
        _tags = ('aux', 'cop', 'modal', 'interrogative', 'drop', 'conj', 'relative',
                 'expletive', 'discourse', 'link', 'clause_link')
        lex = self.lexicon
        def is_closed(token):
            word = lex.word(str(token))
            return bool(word.has(*_tags) or word.role())
        return is_closed

    def parse_template(self,text,goal='T',limit=8,max_span_tokens=6):
        return self.template_language.parse_template(text,goal=goal,limit=limit,max_span_tokens=max_span_tokens,
                                                     familiar=self._familiar_words(),closed=self._closed_words())

    def parse_template_scored(self,text,goal='T',limit=8,max_span_tokens=6):
        return self.template_language.parse_template_scored(text,goal=goal,limit=limit,max_span_tokens=max_span_tokens,
                                                            familiar=self._familiar_words(),closed=self._closed_words())

    def retract(self,source):
        changed=self.lessons.pop(source,None) is not None
        _tl=getattr(self,'template_language',None)
        if _tl is not None:
            try:_tl.retract(str(source))
            except Exception:pass
            if str(source)=='curriculum:school-grammar':
                try:_tl.retract('induced:question-grammar')
                except Exception:pass
        _before=len(getattr(self,'_template_lessons',()) or ())
        self._template_lessons=[x for x in (self._template_lessons or ()) if x[0]!=str(source)]
        changed=changed or len(self._template_lessons)!=_before
        _ls=getattr(self,'lexical_space',None)
        if _ls is not None and _ls.retract(str(source)):
            changed=True
            self._lexical_prior_cache.clear()
        for lesson_source,lesson in tuple(self.lessons.items()):
            if source in {str(x) for x in lesson.get('requires_sources',())}:
                del self.lessons[lesson_source];changed=True
        changed=self.selections.pop(source,None) is not None or changed
        for store in (self.exposures,self.operator_observations,
                      self.construction_observations):
            for key in tuple(store):
                if key==source or str(key).startswith(source+'#'):
                    del store[key]; changed=True
        for form in tuple(self.encountered_forms):
            kept=[x for x in self.encountered_forms[form]
                  if x!=source and not x.startswith(source+'#')]
            if len(kept)!=len(self.encountered_forms[form]):
                changed=True
                if kept:self.encountered_forms[form]=kept
                else:del self.encountered_forms[form]
        changed=self.schema_memory.retract(source) or changed
        for key,observation in tuple(self.semantic_rule_observations.items()):
            depended=(str(observation.get('source',''))==source or
                      any(source in candidate.get('ground_sources',())
                          for candidate in observation.get('candidates',())))
            if key==source or str(key).startswith(source+'#') or depended:
                del self.semantic_rule_observations[key];changed=True
        active_sources={str(rule.get('source','')) for group in
                        ('semantic_rules','construction_rules') for rule in
                        self.scene.lex.data.get(group,())}
        if source in active_sources:
            self.semantic_retractions.add(source); changed=True
        if changed:self._rebuild()
        return changed

    def export(self,include_lexical=False):
        payload=dict(revision=self.revision,base=self.base,base_source=self.base_source,
                    lessons=self.lessons,selections=self.selections,exposures=self.exposures,
                    operator_observations=self.operator_observations,
                    construction_observations=self.construction_observations,
                    semantic_retractions=sorted(self.semantic_retractions),
                    semantic_rule_observations=self.semantic_rule_observations,
                    encountered_forms=self.encountered_forms,
                    schema_memory=self.schema_memory.export(),
                    template_rules=self.template_language.rules_export(),
                    template_lessons=list(getattr(self,'_template_lessons',()) or ()),
                    template_fingerprint=sha256(canonical_bytes(
                        self.template_language.rules_export())).hexdigest(),
                    fingerprint=self.fingerprint)
        if include_lexical:
            payload['lexical_space']=self.lexical_space.export()
        return payload

    def learn_text(self,source,text,replace=True):
        """Learn distributional contexts for one source-owned text (lemmatized)."""
        if not text:
            return False
        clauses=[]
        for clause in re.split(r'[.\n;!?]+', str(text)):
            toks=[self.lemma(w.casefold()) for w in re.findall(r'\w+', clause)]
            if toks:
                clauses.append(' '.join(toks))
        if not clauses:
            return False
        self.lexical_space.learn(str(source), '. '.join(clauses) + '.', replace=replace)
        self._lexical_prior_cache.clear()
        return True

    def lexical_operator_priors(self,forms,candidate_ops=None,limit=4,
                                  min_similarity=0.15,floor_mass=0.25):
        """Graded canonical-operator posteriors from distributional evidence."""
        if candidate_ops is None:
            pool=sorted({self.lemma(f) for f in getattr(self.lexicon,'actions',())})
        else:
            pool=sorted({self.lemma(c) for c in candidate_ops})
        ls=getattr(self,'lexical_space',None)
        out={}
        cache=getattr(self,'_lexical_prior_cache',None)
        if cache is None:
            cache=self._lexical_prior_cache={}
        for form in forms:
            cache_key=(str(form),tuple(candidate_ops) if candidate_ops is not None else None,
                       int(limit),float(min_similarity),float(floor_mass))
            if cache_key in cache:
                out[str(form)]=cache[cache_key]
                continue
            canon=self.lemma(str(form))
            if ls is None or not getattr(ls,'counts',None):
                out[str(form)]=((canon,1.0),)
                cache[cache_key]=out[str(form)]
                continue
            sims=[]
            for cand in pool:
                if cand==canon:
                    continue
                sim=ls.similarity(canon,cand)
                if sim>=min_similarity:
                    sims.append((cand,float(sim)))
            sims.sort(key=lambda kv:(-kv[1],kv[0]))
            sims=sims[:limit]
            top=sims[0][1] if sims else 0.0
            weights={canon:max(top,0.0)+float(floor_mass)}
            for cand,sim in sims:
                weights[cand]=max(weights.get(cand,0.0),sim)
            total=sum(weights.values()) or 1.0
            out[str(form)]=tuple(sorted(
                ((k,v/total) for k,v in weights.items()),key=lambda kv:(-kv[1],kv[0])))
            cache[cache_key]=out[str(form)]
        return out

    @classmethod
    def load(cls,data):
        if data.get('revision') not in (1,2,3,4,cls.revision):raise ValueError('incompatible language memory')
        result=cls(data['base'],source=data['base_source'],lessons=data.get('lessons',{}),
                   selections=data.get('selections',{}),exposures=data.get('exposures',{}),
                   operator_observations=data.get('operator_observations',{}),
                   construction_observations=data.get('construction_observations',{}),
                   semantic_retractions=data.get('semantic_retractions',()),
                   semantic_rule_observations=data.get('semantic_rule_observations',{}),
                    encountered_forms=data.get('encountered_forms'),
                    schema_memory=data.get('schema_memory'))
        if data.get('fingerprint') and result.fingerprint!=data['fingerprint']:
            raise ValueError('language memory fingerprint mismatch')
        if data.get('lexical_space') is not None:
            result.lexical_space=LexicalSpace.load(data['lexical_space'])
        if data.get('template_rules'):
            result.template_language.rules_load(data['template_rules'])
        if (data.get('template_fingerprint') and
                sha256(canonical_bytes(result.template_language.rules_export())).hexdigest()
                != data['template_fingerprint']):
            raise ValueError('template grammar fingerprint mismatch')
        result._template_lessons=[tuple(x) for x in (data.get('template_lessons') or ())]
        return result

    @property
    def provenance_sources(self):
        """Sources which currently license language-level reconstructions."""
        roots={self.base_source,*self.lessons}
        roots.update(str(rule.get('source','')) for group in
                     ('semantic_rules','construction_rules') for rule in
                     self.scene.lex.data.get(group,()))
        roots.update(str(source) for rule in self.scene.lex.data.get('semantic_rules',())
                     for source in rule.get('support',()))
        roots.update(str(row.get('source','')) for row in
                     self.construction_observations.values())
        roots.update(s for _,_,sources in self.learned_effects.values() for s in sources)
        roots.update(row.source for row in self.schema_memory.trials)
        # Lesson dependencies are provenance too: a confirmed hypothesis
        # cites the pending source that supported it, which may live in
        # another document's journal slice and so escape view records.
        for lesson in self.lessons.values():
            for key in ('support_sources', 'requires_sources'):
                roots.update(str(x) for x in lesson.get(key,()) if x)
        return frozenset(x for x in roots if x)

    @staticmethod
    def _claim_tree(rows):
        return ('claims',*(('claim',str(row['op']).casefold(),*(
            (str(role),str(value).casefold()) for role,value in sorted(row.items())
            if role!='op' and not role.startswith('_'))) for row in rows))

    @staticmethod
    def _tree_claims(tree):
        if not isinstance(tree,tuple) or not tree or tree[0]!='claims':return ()
        out=[]
        for item in tree[1:]:
            if (not isinstance(item,tuple) or len(item)<2 or item[0]!='claim'
                    or not isinstance(item[1],str)):return ()
            row={'op':item[1]}
            for role in item[2:]:
                if (not isinstance(role,tuple) or len(role)!=2 or
                        not all(isinstance(x,str) for x in role)):return ()
                row[role[0]]=role[1]
            if len(row)>1:out.append(row)
        return tuple(out)

    def _construction_key(self,text,rows,anchors):
        """Identity of a transferable form/meaning correspondence.

        Entity spellings are replaced by ordered slots in both form and
        meaning.  Consequently rereadings and independently named episodes
        corroborate one construction without merging actor and patient.
        """
        tokens=list(self.constructions.tokens(text))
        spans=[]
        for phrase,value in anchors.items():
            seq=self.constructions.tokens(phrase)
            if not seq:continue
            for i in range(len(tokens)-len(seq)+1):
                if tuple(tokens[i:i+len(seq)])==seq:
                    spans.append((i,i+len(seq),value));break
        spans.sort(key=lambda x:(x[0],-(x[1]-x[0])))
        selected=[];end=-1
        for start,stop,value in spans:
            if start>=end:selected.append((start,stop,value));end=stop
        values={str(value).casefold():f'@E{n}' for n,(_,_,value) in enumerate(selected)}
        form=[];i=0
        for start,stop,value in selected:
            form.extend(tokens[i:start]);form.append(values[str(value).casefold()]);i=stop
        form.extend(tokens[i:])
        def abstract(node):
            if isinstance(node,tuple):
                if len(node)==2 and isinstance(node[0],str):
                    return (node[0],abstract(node[1]))
                return tuple(abstract(x) for x in node)
            return values.get(str(node).casefold(),node)
        return json.dumps((tuple(form),abstract(self._claim_tree(rows))),
                          sort_keys=True,separators=(',',':'))

    def _schema_executable(self,text,rows):
        """Reject self-training targets which do not cover their own form.

        Confidence is not correctness.  A construction demonstration must
        account for every overt predicate, ground each actor as an entity,
        and avoid role fillers which visibly conflate coordinated arguments.
        This gate prevents rereading from consolidating a fluent but malformed
        first interpretation.
        """
        chunks=tuple(self.lexicon.chunks(text))
        words=tuple(w for chunk in chunks for w in chunk)
        predicates={self.lemma(w.form) for w in words
                    if (w.inflected or w.has('verb_like','predicates','motion',
                                              'travel','action','communication',
                                              'attitude','remain','stable'))
                    and not w.has('aux','modal','cop','drop','relative')}
        operations={self.lemma(row['op']) for row in rows}
        if predicates-operations:return False
        for row in rows:
            actor=str(row.get('actor','')).casefold()
            if not actor:return False
            head=self.lexicon.word(actor.split()[-1])
            if head.has('attribute','ability','number','time_hint','skip') and not head.has(
                    'person','animate','thing','place','noun_like'):return False
            for role,value in row.items():
                if role in ('op','phase','sign','actor','item'):continue
                if ' and ' in str(value).casefold():return False
        return True

    def _rebuild_constructions(self):
        """Compile only corroborated episode correspondences into a chart."""
        model=Language()
        punctuation=set()
        for _group in ('separators','pauses','quotes'):
            punctuation.update(str(x).casefold() for x in
                               self.lexicon.data.get(_group,()))
        model.ignore.update(punctuation)
        groups={}
        for observation in self.construction_observations.values():
            groups.setdefault(observation.get('key',''),[]).append(observation)
        # A role structure may be rehearsed before it can be used to
        # interpret another document. Only independent pairings transfer.
        active={key for key,rows in groups.items() if key and len(rows)>=2
                and all(r.get('certified') for r in rows)}
        self.transfer_keys=frozenset(key for key in active if independent(
            (r['source'],tuple(sorted(v.casefold() for v in r['anchors'])))
            for r in groups[key])>=2)
        # Identifiability guard: with at least four episodes, roles whose
        # observed filler sets are indistinguishable cannot license a
        # unique permutation; demote such correspondences to rehearsal.
        from .identifiability import role_signatures_identifiable
        def _episodes(rows):
            eps=[]
            for row in rows:
                ep={}
                for claim in row.get('claims') or ():
                    if isinstance(claim,dict):
                        for role,value in claim.items():
                            if role!='op' and role not in ep:
                                ep[role]=str(value).casefold()
                eps.append(ep)
            return eps
        self.transfer_keys=frozenset(
            key for key in self.transfer_keys
            if len(groups[key])<4
            or role_signatures_identifiable(_episodes(groups[key]),min_episodes=4))
        executable=Language()
        executable.ignore.update(punctuation)
        for key in sorted(active):
            # Repeated copies establish support but are not duplicated in the
            # grammar.  Distinct demonstrations retain distinct provenance.
            seen=set()
            for row in groups[key]:
                identity=json.dumps((row['text'],row['claims'],row['anchors']),
                                    sort_keys=True,separators=(',',':'))
                if identity in seen:continue
                seen.add(identity)
                anchors={phrase:str(value).casefold()
                         for phrase,value in row['anchors'].items()}
                for chart in ((model,executable) if key in self.transfer_keys else (model,)):
                    try:chart.teach(row['text'],self._claim_tree(row['claims']),
                                    anchors,row['source'],weight=1.)
                    except ValueError:continue
        self.executable_constructions=executable
        self.constructions=model
        self.active_construction_keys=frozenset(active)
        # Bump the proposal version only when the compiled charts'
        # inputs actually changed (keys, transfer set, or row count).
        _sig=(self.active_construction_keys,self.transfer_keys,
              sum(len(rows) for rows in groups.values()))
        if _sig!=getattr(self,'_construction_signature',None):
            self._construction_signature=_sig
            self._proposal_version=getattr(self,'_proposal_version',0)+1

    def _learned_statements(self,text,limit=8,*,transfer=False):
        """Execute corroborated memory schemas on a new surface.

        Temporary entity spans supply referents for the current utterance;
        they never enter durable memory.  The construction—not the adapter—
        determines their semantic roles.
        """
        if not (self.transfer_keys if transfer else self.active_construction_keys):return ()
        model=self.executable_constructions if transfer else self.constructions
        tokens=model.tokens(text)
        temporary='@surface:'+sha256(text.encode()).hexdigest()[:16]
        closed=set(model.ignore)
        # New names and noun phrases must be bindable even when they were not
        # present in a teaching episode.  Limit open spans to four tokens and
        # exclude punctuation-only/function-only intervals.
        for start in range(len(tokens)):
            for stop in range(start+1,min(len(tokens),start+4)+1):
                span=tokens[start:stop]
                if any(x in closed for x in span):continue
                words=[self.lexicon.word(x) for x in span]
                if not any(w.proper or w.has('person','animate','thing','place',
                                              'container','food','noun_like',
                                              'person_ref','subject_ref','plural_ref')
                           or not w.known for w in words):continue
                model.add('E',span,' '.join(span),.04,temporary)
        try:parses=model.chart.parse(tokens,goal='S',limit=limit)
        finally:model.chart.retract(temporary)
        out=[]
        for parsed in parses:
            claims=self._tree_claims(parsed.meaning)
            if not claims:continue
            lexical={self.lemma(x) for x in tokens}
            if any(self.lemma(row['op']) not in lexical for row in claims):continue
            sources=tuple(x for x in parsed.sources if x!=temporary)
            signature=tuple((row['op'],tuple(k for k in row if k!='op'),'')
                            for row in claims)
            # Temporary entity-point weights prevent chart explosion; they
            # are not semantic doubt.  Rank by corroborating construction
            # evidence rather than those disposable lexical weights.
            out.append((claims,2.5+log1p(len(set(sources))),signature,sources))
        return tuple(out)

    def lemma(self,form):
        raw_form=str(form)
        cached=self._lemma_cache.get(raw_form)
        if cached is not None:
            return cached
        value=raw_form.casefold()
        seen=set()
        while value not in seen and value in self.lexicon.lemma:
            seen.add(value); value=self.lexicon.lemma[value]
        value=self.scene.lex.data.get('event_nominals',{}).get(value,value)
        if value==str(form).casefold():
            taught=[]
            for lesson in self.lessons.values():
                for surface,meaning in lesson.get('forms',{}).items():
                    score=self.lexicon.similarity(value,str(surface).casefold())
                    if score>=.9:taught.append((score,str(meaning).casefold()))
            if taught:
                peak=max(score for score,_ in taught)
                meanings={meaning for score,meaning in taught if score==peak}
                if len(meanings)==1:value=next(iter(meanings))
        word=self.lexicon.word(value)
        if value==str(form).casefold() and word.inflected and not word.tags:
            # Morphological reversal is candidate generation, not a decision:
            # an untagged form admits several roots (``watered`` -> ``watere``
            # by undoing only ``d``, ``water`` by undoing ``ed``).  Prefer the
            # first root that is an attested lexeme (known, tagged, or
            # encountered in the learner's own records); an unattested
            # longer root must not win merely by length.
            def attested(candidate):
                seen=self.lexicon.word(candidate)
                return bool(seen.known or seen.tags) or candidate in self.lexicon.lemma \
                    or candidate in set(self.lexicon.lemma.values()) \
                    or candidate in self.operator_posteriors \
                    or bool(self.encountered_forms.get(candidate))
            root=self.lexicon.morph.root(value)
            if root and attested(root):value=root
            elif not root:
                # Competing reversible edits can tie (``loveth`` -> ``lov``
                # by undoing ``eth``, ``love`` by undoing ``eth`` after an
                # e-final stem).  A unique attested licensed root reduces
                # the form; otherwise only a lead-relative attested
                # lexeme may (below), and unrelated ties stay unresolved.
                _ranked=self.lexicon.morph.lemmas(value)
                attested_roots={candidate
                                for candidate in _ranked
                                if attested(candidate)
                                and not self.lexicon.word(candidate).inflected}
                if len(attested_roots)==1:value=next(iter(attested_roots))
                elif _ranked:
                    # The lead reversal carries the same truncation
                    # guard as the rooted branch: the highest-ranked
                    # attested lexeme prefix-related to it resolves
                    # the tie, so unrelated attested variants lower
                    # in the ranking cannot block it.
                    _lead=_ranked[0]
                    for candidate in _ranked:
                        if (attested(candidate)
                                and not self.lexicon.word(candidate).inflected
                                and (candidate.startswith(_lead)
                                     or _lead.startswith(candidate))):
                            value=candidate;break
            elif root:
                # Only a truncation of the leading root may override it
                # (``watere`` -> ``water``): an arbitrary attested
                # alternative is a different lexeme (``beads`` must not
                # become the verb ``beat`` just because it is known).
                for candidate in self.lexicon.morph.lemmas(value):
                    if attested(candidate) and (candidate.startswith(root)
                                                or root.startswith(candidate)):
                        value=candidate;break
                else:value=root
        learned=self.operator_posteriors.get(value,())
        if learned and learned[0][1]>=.75 and (len(learned)==1 or learned[0][1]-learned[1][1]>=.2):
            value=learned[0][0]
        self._lemma_cache[raw_form]=value
        return value

    def operator_meanings(self,form):
        value=str(form).casefold()
        return tuple(self.operator_posteriors.get(value,((self.lemma(value),1.),)))

    def probable_operator_meanings(self,form):
        """Return graded roots licensed by reversible morphology.

        ``Morph.root`` is intentionally conservative when two local edits
        tie. In an independently licensed predicate position (for example
        after an aspectual host), all reduction paths can instead vote for a
        latent event address. Repeated convergence is evidence; an arbitrary
        first suffix reversal is not. The unreduced form retains residual
        mass, so incomplete lexical evidence never becomes a strict mode.
        """
        raw=str(form).casefold()
        learned=self.operator_posteriors.get(raw)
        if learned:return tuple(learned)
        direct=self.lemma(raw)
        if direct!=raw and raw in self.lexicon.lemma:return ((direct,1.),)
        morph=self.lexicon.morph
        roots=morph.lemmas(raw)
        if not roots:return ((direct,1.),)
        paths=[];support={}
        for rank,candidate in enumerate(roots):
            weight=1./(1.+rank*.15);seen=set();depth=0
            path=[]
            while candidate not in seen and depth<4:
                seen.add(candidate);path.append(candidate)
                word=self.lexicon.word(candidate)
                semantic_penalty=(.2 if word.has(
                    'attribute','color','person','thing','place','container','food','noun_like')
                    else .65 if word.inflected else 1.)
                support[candidate]=(support.get(candidate,0.)+
                    weight*semantic_penalty/(1.+depth*.15))
                # A stored lexical concept is an independent semantic anchor,
                # not just another spelling on an arbitrarily long inverse
                # morphology path. Stop reducing at that anchor. This matters
                # for productive category shifts such as a known nominal
                # concept used as an event predicate: without the stop,
                # ``shaping`` can be reduced through ``shape`` to an unattested
                # stem. Other roots remain in the distribution below.
                if word.tags and not word.inflected:break
                reduced=morph.root(candidate)
                if not reduced:break
                candidate=reduced;depth+=1
            paths.append((tuple(path),weight))
        # Collapse spelling hypotheses that converge on the same best-supported
        # latent root. The intermediate spellings are derivations of one
        # meaning, not independent semantic rivals.
        scores={raw:.25}
        decisive=morph.root(raw,copied_only=True)
        if decisive:
            # A witnessed copied stem boundary supplies an additional
            # independent constraint beyond a terminal expansion.  Promote
            # that reconstruction while leaving generic suffix alternatives
            # (``daxed`` -> dax/daxe) to cross-form semantic evidence.
            scores[decisive]=scores.get(decisive,0.)+4.
        for path,weight in paths:
            representative=max(path,key=lambda name:(support.get(name,0.),
                                                      -len(name),name))
            scores[representative]=scores.get(representative,0.)+weight
        # A candidate already represented in lexical-semantic memory has one
        # witness beyond the reversible terminal edit. Keep the bonus finite
        # so a heavily convergent novel stem can still win and every residual
        # spelling hypothesis remains inspectable.
        for candidate in set(roots):
            word=self.lexicon.word(candidate)
            if word.tags and not word.inflected:
                scores[candidate]=scores.get(candidate,0.)+1.
        total=fsum(scores.values())
        return tuple(sorted(((name,score/total) for name,score in scores.items()),
                            key=lambda row:(-row[1],row[0])))

    def _rebuild_operator_posteriors(self):
        """Cross-situationally align unfamiliar acts with learned effects."""
        self._lemma_cache={}
        prototypes={}
        unknown={}
        for source,rows in self.operator_observations.items():
            for row in rows:
                op=str(row['operator'])
                effects={tuple(x) for x in row.get('effects',())}
                if not effects:continue
                target=(prototypes if row.get('known') else unknown)
                binding=tuple(tuple(x) for x in row.get('binding',()))
                target.setdefault(op,[]).append((tuple(row.get('sources',[source.split('#',1)[0]])),effects,
                                                 tuple(row.get('roles',())),binding))
        posteriors={}; learned_effects={}
        for form,observations in unknown.items():
            # Cross-situational evidence means independent bindings, not
            # necessarily independent documents.  A child can infer a novel
            # role pattern from two different transfers in one story; replay
            # of the same binding still counts only once.
            independent={binding for _,_,_,binding in observations}
            if len(independent)<2:continue
            common=set.intersection(*(effects for _,effects,_,_ in observations))
            if common:
                support=tuple(sorted({s for sources,_,_,_ in observations for s in sources}))
                occurrences=len(independent)
                learned_effects[form]=(tuple(sorted(common)),occurrences/(occurrences+1.),support)
            scores={form:0.}
            for candidate,examples in prototypes.items():
                if candidate==form:continue
                likelihood=0.
                for _,effects,roles,_ in observations:
                    for _,known_effects,known_roles,_ in examples:
                        if not set(known_roles)<=set(roles) and not set(roles)<=set(known_roles):continue
                        union=effects|known_effects
                        if effects and effects<=known_effects:likelihood=1.
                        elif union:likelihood=max(likelihood,len(effects&known_effects)/len(union))
                if likelihood:scores[candidate]=likelihood
            if len(scores)==1:continue
            # Keep the surface meaning as an alternative until transferred
            # consequences dominate in more than one independent episode.
            raw={name:(.18 if name==form else max(.01,value)**len(independent))
                 for name,value in scores.items()}
            total=fsum(raw.values())
            posteriors[form]=tuple(sorted(((name,value/total) for name,value in raw.items()),
                                          key=lambda x:(-x[1],x[0])))
        # Only a posterior change can alter statement proposals;
        # effects-only relearns leave the proposal cache valid.
        if posteriors!=self.operator_posteriors:
            self._proposal_version=getattr(self,'_proposal_version',0)+1
        self.operator_posteriors=posteriors
        self.learned_effects=learned_effects
        self._reconstruct_shared_events()

    def _reconstruct_shared_events(self):
        """Reconstruct shared executable event structures from schema trials.

        Schema trials are source-owned observations recorded without
        whole-record admission (see reconcile_effects): a record whose
        predicate is unknown can never be 'transferable', so the licensed
        path alone can never align that predicate, however many episodes
        repeat it.  This reconstruction therefore works from the trials
        themselves: one representative per independent binding, the
        signed effect patterns common to all of them, and alignment to
        known operators whose own trials share those patterns for
        compatible role sets.  With at least four episodes, promotion
        additionally requires pairwise-distinct role filler signatures
        (identifiability): indistinguishable signatures keep the
        structure at projection level only, with no guessed correspondence.
        Promotions merge into the same learned_effects /
        operator_posteriors the licensed path fills; licensed values and
        existing entries are never overwritten, and retraction of a
        supporting source removes the trials, hence the promotion, on the
        next rebuild.
        """
        memory=getattr(self,'schema_memory',None)
        trials=getattr(memory,'trials',()) if memory is not None else ()
        if not trials:return False
        def _known(op):
            word=self.lexicon.word(op)
            return bool(word.known or op in self.lexicon.lemma)
        def _patterns(trial):
            out=set()
            for atom in trial.atoms:
                if atom.predicate.kind!='literal' or len(atom.arguments)!=2:continue
                if any(a.kind!='port' for a in atom.arguments):continue
                rel=str(atom.predicate.value)
                if atom.polarity<0:rel='not:'+rel
                out.add((rel,str(atom.arguments[0].value),str(atom.arguments[1].value)))
            return frozenset(out)
        grouped={}
        for trial in trials:
            grouped.setdefault(str(trial.operator),[]).append(trial)
        # A record holding both a known-operator trial and an unknown-operator
        # rival trial is an aligned reading, not an independent demonstration
        # of the known operator: once a posterior rewrites the unknown form
        # to the known one, its trials would otherwise become prototype
        # evidence for their own promotion.  Exclude such trials from
        # prototypes; the unknown rival trials remain the honest evidence.
        record_unknown={}
        for trial in trials:
            rid=str(trial.occurrence).split('.')[0]
            if not _known(str(trial.operator)):
                record_unknown.setdefault(rid,set()).add(str(trial.operator))
        prototypes={}
        for op,rows in grouped.items():
            if not _known(op):continue
            examples=[]
            for trial in rows:
                if str(trial.occurrence).split('.')[0] in record_unknown:continue
                pats=_patterns(trial)
                if pats:examples.append((pats,tuple(trial.roles)))
            if examples:prototypes[op]=examples
        changed=False;posteriors_changed=False
        for op in sorted(grouped):
            if _known(op) or op in self.operator_posteriors:continue
            reps={}
            for trial in grouped[op]:
                if not trial.binding:continue
                key=tuple(sorted((str(k),str(v).casefold()) for k,v in trial.binding))
                cur=reps.get(key)
                if cur is None or (trial.probability,trial.occurrence)>(cur.probability,cur.occurrence):
                    reps[key]=trial
            episodes=list(reps.values())
            if len(episodes)<2:continue
            patterns=[_patterns(t) for t in episodes]
            if any(not p for p in patterns):continue
            common=set(patterns[0])
            for pats in patterns[1:]:common&=pats
            if not common:continue
            if len(episodes)>=4:
                from .identifiability import role_signatures_identifiable
                sig_eps=[dict(key) for key in reps]
                if not role_signatures_identifiable(sig_eps,min_episodes=4):continue
            support=tuple(sorted({s for t in episodes for s in (t.supports or (t.source,))}))
            if op not in self.learned_effects:
                occurrences=len(episodes)
                self.learned_effects[op]=(tuple(sorted(common)),
                                          occurrences/(occurrences+1.),support)
                changed=True
            scores={op:0.}
            for candidate,examples in prototypes.items():
                if candidate==op:continue
                likelihood=0.
                for pats,roles in zip(patterns,(tuple(t.roles) for t in episodes)):
                    for known_pats,known_roles in examples:
                        if not set(known_roles)<=set(roles) and not set(roles)<=set(known_roles):continue
                        if pats and pats<=known_pats:likelihood=1.
                        else:
                            union=pats|known_pats
                            if union:likelihood=max(likelihood,len(pats&known_pats)/len(union))
                if likelihood:scores[candidate]=likelihood
            if len(scores)<=1:continue
            raw={name:(.18 if name==op else max(.01,value)**len(episodes))
                 for name,value in scores.items()}
            total=fsum(raw.values())
            self.operator_posteriors[op]=tuple(sorted(
                ((name,value/total) for name,value in raw.items()),
                key=lambda x:(-x[1],x[0])))
            changed=True;posteriors_changed=True
        if posteriors_changed:
            self._proposal_version=getattr(self,'_proposal_version',0)+1
        return changed

    def effects(self,form):
        raw=str(form).casefold()
        return self.learned_effects.get(raw,self.learned_effects.get(self.lemma(raw),()))

    def schema_projections(self,form,roles):
        raw=str(form).casefold()
        # Declared operators already have source-owned native consequences.
        # Continuous induction remains available as comparative evidence but
        # does not duplicate those consequences as a second authority.
        word=self.lexicon.word(raw)
        if word.known or raw in self.lexicon.lemma:
            return ()
        rows=self.schema_memory.project(raw,roles)
        return rows or self.schema_memory.project(self.lemma(raw),roles)

    def scalar(self,value):
        """Decode an exact scalar using source-owned numeric memory."""
        if isinstance(value,(int,float)):return value
        raw=str(value).casefold().strip().replace(',','')
        if not raw:return None
        if raw.replace('.','',1).isdigit():
            return float(raw) if '.' in raw else int(raw)
        values=self.scene.lex.data.get('scalar_values',{})
        scales=self.scene.lex.data.get('scalar_scales',{})
        words=raw.replace('-',' ').split()
        _joins=((self.lexicon.forms_with('conj') & self.lexicon.forms_with('together'))
                - self.lexicon.forms_with('alternative')
                - self.lexicon.forms_with('disjunction'))
        def _digit_value(w):
            # A digit-initial token is a numeric literal (integer or
            # decimal) in any orthography; parse it directly instead
            # of requiring a taught scalar entry.
            if not w[:1].isdigit():return None
            try:return float(w)
            except ValueError:return None
        if not words or any(w not in values and w not in scales and w not in _joins
                            and _digit_value(w) is None for w in words):
            return None
        total=partial=0
        for word in words:
            if word in _joins:continue
            if word in values:partial+=values[word];continue
            _dv=_digit_value(word)
            if _dv is not None:partial+=_dv;continue
            scale=scales[word]
            if scale==100:partial=(partial or 1)*scale
            else:total+=(partial or 1)*scale;partial=0
        return total+partial

    def tags(self,form):
        return self.lexicon.word(self.lemma(form)).tags

    def has(self,form,*tags):
        return bool(self.tags(form).intersection(tags))

    def segment(self,text):
        """Segment with learned punctuation and abbreviation memory."""
        abbreviations=set(self.lexicon.data.get('abbreviations',()))
        separators=set(self.lexicon.data.get('separators',()))
        start=0
        for match in re.finditer(r'[^\s]+|\s+',text):
            token=match.group()
            if token.isspace() and '\n' in token:
                boundary=match.start()
            elif token.isspace():
                continue
            else:
                mark=token.rstrip('"”\'')[-1:] if token.rstrip('"”\'') else ''
                if mark not in separators:continue
                stem=token.rstrip('"”\'').rstrip(mark).rsplit('.',1)[-1].casefold()
                if mark=='.' and stem in abbreviations:continue
                boundary=match.end()
            raw=text[start:boundary].strip()
            if raw:yield raw,start+len(text[start:boundary])-len(text[start:boundary].lstrip())
            start=match.end()
        raw=text[start:].strip()
        if raw:yield raw,start+len(text[start:])-len(text[start:].lstrip())

    @staticmethod
    def _surface(part:Part):
        # In a reduced clause such as "the lion struggling", the inflected
        # word describes the overt nominal; it is not the nominal's name.
        # Apply the same eligibility rule to overt and reduced nominals.
        # Capitalization cannot promote a determiner to a participant.
        eligible=[m for m in part.mods if not m.has(
            'color','attribute','number','comparative','drop','possessive','poss_ref','own_state')]
        described=[m for m in eligible if m.proper or m.has('person','animate','thing','place','noun_like')]
        if part.word.inflected and not part.word.proper and len(described)==1:
            return described[0].form
        nominal=[m.form for m in eligible]
        if part.word.has('reflexive') and nominal:return ' '.join(nominal)
        surface=' '.join((*nominal,part.name)).strip()
        if part.owner and part.owner.genitive:
            owner=part.owner.form
            surface=f"{owner}'s {surface}"
        return surface

    def _score(self,frame,carry):
        """Rank structural candidates using type compatibility.

        Word/category membership is learned.  The only built-in bias is that
        an event's actor should be entity-like and its head operator-like.
        """
        score=log(max(frame.strength,1e-9))
        if frame.head.known:score+=1.
        if frame.head.inflected:score+=.75
        if (frame.head.has('person','animate','thing','place','container','food','noun_like') and
                not frame.head.has('verb_like','predicates','motion','travel','introduce')):
            score-=2.5
        subjects=frame.values('subject')
        if not subjects and carry:score+=.5
        for part in subjects:
            tags=part.word.tags
            if tags & {'person','animate','person_ref','subject_ref','pron_person'} or part.word.proper:
                score+=1.5
            if tags & {'attribute','ability','skip','time_hint','number'}:score-=3.
            if not tags and not part.word.proper:score-=.75
        signature=self._signature(frame)
        yes=no=1.
        for observations in self.selections.values():
            for candidate,success in observations:
                if tuple(candidate)==signature:
                    if success:yes+=1
                    else:no+=1
        score+=log(yes/(yes+no))
        shape=self._shape_signature(frame)
        if shape not in self._shape_priors:
            matches=[]
            for exposure in self.exposures.values():
                found=[float(row.get('quality',.5)) for row in exposure.get('candidates',())
                       if shape in {self._stored_shape(x) for x in row.get('shapes',())}]
                if found:
                    matches.append((exposure.get('sample',tuple(exposure['records'])),max(found)))
            weights=practice(matches)
            self._shape_priors[shape]=log((1.+fsum(weights))/(2.+len(weights)))
        return score+self._shape_priors[shape]

    def _signature(self,frame):
        return (self.lemma(frame.head.form),tuple(role for role,_ in frame.roles),frame.request)

    @staticmethod
    def _shape_signature(frame):
        return (tuple(role for role,_ in frame.roles),frame.request,
                bool(frame.head.inflected),bool(frame.head.known))

    @staticmethod
    def _stored_shape(shape):
        """Canonicalize a JSON-safe construction shape for live matching."""
        roles,request,inflected,known=shape
        return (tuple(roles),request,bool(inflected),bool(known))

    def teach_selection(self,text,operator,source):
        """Learn which of competing structural readings succeeded.

        Feedback changes only ranking.  It cannot add facts to an episode or
        turn an answer label into world evidence.
        """
        if not source:raise ValueError('selection feedback needs a source')
        wanted=self.lemma(operator)
        observations=[]
        for chunk in self.lexicon.chunks(text):
            frames=self.lexicon.parse(chunk,carry=True)
            if len(frames)<2:continue
            observations.extend((self._signature(frame),self.lemma(frame.head.form)==wanted)
                                for frame in frames)
        if not observations or not any(success for _,success in observations):
            raise ValueError('chosen operator is not a competing interpretation')
        self._syntax_cache.clear()
        self.selections[source]=observations
        return self

    def invalidate_records(self,hidden):
        _doomed={oid for oid,exp in self.exposures.items()
                 if set(exp.get('records',())) & set(hidden)}
        _encounter_changed=False
        for form in tuple(self.encountered_forms):
            kept=[x for x in self.encountered_forms[form] if x not in _doomed]
            if len(kept)!=len(self.encountered_forms[form]):
                _encounter_changed=True
                if kept:self.encountered_forms[form]=kept
                else:del self.encountered_forms[form]
        stores=(self.operator_observations,self.semantic_rule_observations,
                self.construction_observations,self.exposures)
        changed=invalidated(stores,hidden) or _encounter_changed
        _ls=getattr(self,'lexical_space',None)
        if _ls is not None:
            for _rk in hidden:
                if _ls.retract(str(_rk)):
                    changed=True
                    self._lexical_prior_cache.clear()
        changed=self.schema_memory.invalidate(hidden) or changed
        if changed:
            self._rebuild()
            return True
        return False

    def learning_evidence(self,view):
        return audit(view,{r['source'] for r in self.construction_observations.values()})

    def reconcile_groundings(self,view,changes,admission):
        from .learning_gate import grounded_pairs
        changed=False
        for form,state,observation in grounded_pairs(view,admission,changes):
            uid=observation['source']+'#'+form+':'+state
            if self.semantic_rule_observations.get(uid)!=observation:
                self.semantic_rule_observations[uid]=observation
                changed=True
        if not changed:return False
        before=self.fingerprint
        self._rebuild()
        return self.fingerprint!=before

    def reconcile_effects(self,view,*,admission=None):
        # Refresh the document in one transaction. A later turn can complete
        # a previous event even when it has a different delivery/source.
        before_schema=self.schema_memory.export()
        live={r.key for r in view.records}
        self.schema_memory.invalidate(live)
        records={r.key:r for r in view.records}
        for uid,rows in observations(view,self,continuous=True).items():
            for row in rows:
                atoms=[]
                for relation,subject,value in row.get('effects',()):
                    denied=str(relation).startswith('not:')
                    atoms.append(SchemaAtom('result',literal(
                        str(relation)[4:] if denied else str(relation)),
                        (port(subject),port(value)),-1 if denied else 1))
                if not atoms:continue
                rid=str(row.get('record',uid)).split('.')[0]
                source=records[rid].source if rid in records else row.get('sources',[''])[0]
                self.schema_memory.observe(SchemaTrial(
                    str(row['operator']),tuple(row.get('roles',())),tuple(atoms),
                    str(source),str(row.get('record',uid)),
                    tuple(tuple(x) for x in row.get('binding',())),
                    float(row.get('probability',1.)),float(row.get('residual',0.)),
                    interpretation=str(row.get('interpretation','')),
                    records=tuple(row.get('records',())),
                    supports=tuple(row.get('sources',())),
                ))
        schema_changed=before_schema!=self.schema_memory.export()
        remaining={key:rows for key,rows in self.operator_observations.items()
                   if not any(row['record'].split('.')[0] in live for row in rows)}
        if admission is None:admission=self.learning_evidence(view)
        remaining.update(licensed_effects(view,observations(view,self),admission))
        changed=False
        if remaining!=self.operator_observations:
            self.operator_observations=remaining
            before=(self.operator_posteriors,self.learned_effects)
            self._rebuild_operator_posteriors()
            changed=before!=(self.operator_posteriors,self.learned_effects)
        # Shared-structure reconstruction runs even when no newly licensed
        # observation arrived: schema trials from this view may complete
        # an independently supported pattern on their own.
        reconstructed=self._reconstruct_shared_events()
        changed=changed or reconstructed
        if changed:self._syntax_cache.clear()
        return changed or schema_changed

    def observe_episode(self,view,record_keys,source,*,admission=None):
        """Consolidate cross-situational operator consequences.

        This is self-supervision from the situation graph, not answer-label
        training.  An unfamiliar operation is compared with known operations
        only when later, independently asserted state changes bind to the same
        participants.  Promotion requires transfer across distinct sources.
        """
        if admission is None:admission=self.learning_evidence(view)
        record_keys=set(record_keys)
        texts=[r.data.get('text','').casefold().strip() for r in view.records if r.key in record_keys]
        sample=sha256(repr(texts).encode()).hexdigest()
        claims=[c for c in view.claims if c.uid.split('.')[0] in record_keys]
        if not claims:return False
        observation_id=str(source)+'#'+sha256('|'.join(sorted(record_keys)).encode()).hexdigest()[:16]
        candidates=[]
        by_interpretation={name:[c for c in claims if c.interpretation==name]
                           for name in {c.interpretation for c in claims if c.interpretation}}
        for name,group in by_interpretation.items():
            interpretation=view.k.interpretations.get(name)
            try:signatures=literal_eval(interpretation.construction) if interpretation else ()
            except (ValueError,SyntaxError):signatures=()
            shapes=[]
            for signature in signatures:
                if len(signature)==3 and signature[0]!='gap':
                    op,roles,request=signature
                    word=self.lexicon.word(op)
                    shapes.append([list(roles),request,bool(word.inflected),bool(word.known)])
            scores=[]
            for claim in group:
                roles=dict(claim.roles); actor=roles.get('actor')
                complete=float(bool(actor) and len(roles)>=2)
                actor_score=0.
                if actor:
                    label=str(view.display(actor)); words=label.casefold().split()
                    tags=set().union(*(self.lexicon.word(w).tags for w in words))
                    if tags & {'person','animate','person_ref','subject_ref','pron_person'}:
                        actor_score=1.
                    elif tags & {'attribute','ability','skip','time_hint','number'}:
                        actor_score=0.
                    elif self.lexicon.proper_surface(label):actor_score=.9
                    else:actor_score=.2
                    if actor in view.k.mentions and len(view.k.binding_options(actor))>1:
                        actor_score*=.5
                op_score=1. if self.lexicon.word(claim.op).known else .35
                scores.append(.15+.3*complete+.35*actor_score+.2*op_score)
            quality=sum(scores)/len(scores) if scores else 0.
            candidates.append(dict(interpretation=name,shapes=shapes,quality=quality,
                                   probability=interpretation.probability if interpretation else 1.))
        prior_exposure=deepcopy(self.exposures.get(observation_id))
        repetitions=1+int((prior_exposure or {}).get('repetitions',0))
        self.exposures[observation_id]={
            'records':sorted(record_keys),
            'interpretations':sorted({c.interpretation for c in claims if c.interpretation}),
            'forms':sorted({c.op for c in claims}),
            'sample':sample,
            'rejections':{key:list(admission[key].objections) for key in sorted(record_keys)
                          if key in admission and not admission[key].transferable},
            'candidates':candidates,
            'repetitions':repetitions,
        }
        # Discourse attestation: single-token surfaces in this
        # episode's own records license morphology candidates in
        # lemma(), under this episode's provenance.  New encounters
        # invalidate lemma and parse caches so earlier claims can
        # recanonicalize on the next view build.
        _encounter_changed=False
        for _text in texts:
            for _row in self.lexicon.chunks(_text):
                for _w in _row:
                    if ' ' in _w.form or _w.has('comma','quote'):continue
                    _ids=self.encountered_forms.setdefault(_w.form,[])
                    if observation_id not in _ids:
                        _ids.append(observation_id);_encounter_changed=True
        if _encounter_changed:
            for _form in self.encountered_forms:
                self.encountered_forms[_form]=sorted(
                    set(self.encountered_forms[_form]))
            self._lemma_cache.clear()
            self._syntax_cache.clear()
        # Retrospective corroboration: later independent claims
        # sharing a rival interpretation's operator and actor
        # raise that candidate's stored quality (recomputed from
        # its base each time, so repeated episodes revise rather
        # than accrete).  Shape priors clear so later parses rank
        # the corroborated shape higher.
        _retro_changed=False
        _order={r.key:i for i,r in enumerate(view.records)}
        _texts={r.key:str(r.data.get('text','')).casefold().strip()
                for r in view.records}
        for _oid,_exp in list(self.exposures.items()):
            if _oid==observation_id:continue
            _recs=_exp.get('records') or ()
            if not _recs or not set(_recs)<=set(_order):continue
            _last=max(_order[r] for r in _recs)
            _own_texts={_texts.get(r) for r in _recs}
            _later=[c for c in view.claims
                    if _order.get(c.uid.split('.')[0],-1)>_last
                    and _texts.get(c.uid.split('.')[0]) not in _own_texts]
            if not _later:continue
            _results=[];_exp_changed=False
            for _cand in _exp.get('candidates',[]):
                _name=_cand.get('interpretation')
                _mine=[c for c in view.claims if c.interpretation==_name]
                if not _mine:continue
                _hits=0;_hit_sources=set()
                for _c in _mine:
                    _actor=dict(_c.roles).get('actor')
                    for _l in _later:
                        if _l.op==_c.op and dict(_l.roles).get('actor')==_actor:
                            _hits+=1
                            _rk=_l.uid.split('.')[0]
                            _hit_sources.add(
                                next((r.source for r in view.records
                                      if r.key==_rk),None))
                            break
                _results.append((_cand,_mine,_hits,_hit_sources))
            for _cand,_mine,_hits,_hit_sources in _results:
                _changed=False
                if _hits:
                    _base=_cand.get('base_quality')
                    if _base is None:
                        _base=float(_cand.get('quality',0.))
                        _cand['base_quality']=_base
                    _new=min(1.,_base+.3*(_hits/len(_mine)))
                    if _new!=_cand.get('quality'):
                        _cand['quality']=_new;_retro_changed=True;_changed=True
                        _exp_changed=True
                # Signature-level selection evidence: corroborated
                # candidates succeed, their rivals fail, keyed by
                # the corroborating records' sources.  Recorded
                # only when quality actually moved this pass, so
                # unrelated later episodes never recount it.
                if _changed and len(_mine)==1 and len(_cand.get('shapes') or ())==1:
                    _shape=_cand['shapes'][0]
                    _sig=(self.lemma(_mine[0].op),tuple(_shape[0]),_shape[1])
                    for _src in sorted(s for s in _hit_sources if s):
                        self.selections.setdefault(_src,[]).append((_sig,bool(_hits)))
            if _exp_changed:
                _allsrc=set()
                for _cand,_mine,_hits,_hit_sources in _results:
                    if _hits:_allsrc|={s for s in _hit_sources if s}
                for _cand,_mine,_hits,_hit_sources in _results:
                    if _hits or len(_mine)!=1 or len(_cand.get('shapes') or ())!=1:
                        continue
                    _shape=_cand['shapes'][0]
                    _sig=(self.lemma(_mine[0].op),tuple(_shape[0]),_shape[1])
                    for _src in sorted(_allsrc):
                        self.selections.setdefault(_src,[]).append((_sig,False))
        shape_changed=bool(candidates or (prior_exposure or {}).get('candidates')) or _retro_changed
        if shape_changed:self._shape_priors.clear()
        if _retro_changed:
            # Cached parses were scored under the old priors:
            # invalidate so corroborated shapes actually rerank.
            self._syntax_cache.clear()
            self._proposal_version=getattr(self,'_proposal_version',0)+1
        construction_changed=False
        for record in view.records:
            if record.key not in record_keys or record.kind!='text':continue
            local=[c for c in claims if c.uid.split('.')[0]==record.key]
            if not local:continue
            if not admission[record.key].transferable:continue
            semantic=[]
            for claim in local:
                row={'op':self.lemma(claim.op)}
                row.update((role,str(view.display(value))) for role,value in claim.roles
                           if role!='shade_target')
                if claim.phase!='actual':row['phase']=claim.phase
                if claim.sign<0:row['sign']='-1'
                if len(row)>1:semantic.append(row)
            if not semantic:continue
            text=record.data.get('text','')
            if not self._schema_executable(text,semantic):continue
            surface=self.constructions.tokens(text)
            anchors={}
            for row in semantic:
                for role,value in row.items():
                    if role in ('op','phase','sign','relation') or not value:continue
                    phrase=self.constructions.tokens(value)
                    if phrase and any(surface[i:i+len(phrase)]==phrase
                                      for i in range(len(surface)-len(phrase)+1)):
                        anchors[value]=value
            if not anchors:continue
            key_=self._construction_key(text,semantic,anchors)
            occurrence=f'{observation_id}:{record.key}'
            candidate=dict(source=str(source),records=[record.key],text=text,claims=semantic,
                           anchors=anchors,certified=True,key=key_)
            if self.construction_observations.get(occurrence)!=candidate:
                self.construction_observations[occurrence]=candidate
                construction_changed=True
        before=(self.fingerprint,self.transfer_keys)
        if construction_changed:self._rebuild_constructions()
        changed=(shape_changed or before!=(self.fingerprint,self.transfer_keys)
                 or bool(construction_changed and self.transfer_keys)
                 or _encounter_changed)
        if changed:self._syntax_cache.clear()
        return changed

    def _semantic_outputs(self,rows,frame=None):
        """Execute source-owned form-to-native transformation rules.

        The matcher understands only generic structural evidence: operator
        identity, role presence, definiteness, proper-name status, learned
        lexical tags and token tags.  It contains no copula, relation or
        English-form table; those live in the rule memory itself.
        """
        rules=self.scene.lex.data.get('semantic_rules',())
        if not rules:return ()
        token_tags=(set().union(*(w.tags for w in frame.tokens)) if frame else set())
        out=[]
        for row in rows:
            operator=self.lemma(str(row.get('op',frame.head.form if frame else '')))
            roles={k for k,v in row.items() if not k.startswith('_') and
                   k not in ('op','sign','phase') and v not in (None,'')}
            definite=set(str(row.get('_definite_roles','')).split())
            proper=set(str(row.get('_proper_roles','')).split())
            def value_tags(role):
                value=str(row.get(role,'')).casefold()
                return set().union(*(self.lexicon.word(word).tags
                                     for word in value.split()))
            def suffix_match(spec,positive=True):
                for role,suffixes in spec.items():
                    value=str(row.get(role,'')).casefold()
                    hit=any(value.endswith(str(suffix).casefold()) for suffix in suffixes)
                    if hit!=positive:return False
                return True
            for rule in rules:
                match=rule.get('match',{})
                if match.get('operator') and self.lemma(str(match['operator']))!=operator:
                    continue
                if not set(match.get('roles_all',())).issubset(roles):continue
                if set(match.get('roles_none',()))&roles:continue
                if not set(match.get('definite_all',())).issubset(definite):continue
                if set(match.get('definite_none',()))&definite:continue
                if not set(match.get('proper_all',())).issubset(proper):continue
                if set(match.get('proper_none',()))&proper:continue
                if not set(match.get('token_tags_all',())).issubset(token_tags):continue
                if set(match.get('token_tags_none',()))&token_tags:continue
                if match.get('token_tags_any') and not set(match['token_tags_any'])&token_tags:
                    continue
                required=match.get('role_value_tags_all',{})
                if any(not set(tags).issubset(value_tags(role))
                       for role,tags in required.items()):continue
                excluded=match.get('role_value_tags_none',{})
                if any(set(tags)&value_tags(role) for role,tags in excluded.items()):continue
                if not suffix_match(match.get('role_suffix_all',{})):continue
                if not suffix_match(match.get('role_suffix_none',{}),False):continue
                source=str(rule.get('source',''))
                confidence=float(rule.get('confidence',1.))
                for template in rule.get('emit',()):
                    emitted={k:v for k,v in row.items() if k.startswith('_') or
                             k in ('sign','phase')}
                    valid=True
                    for key_,value in template.items():
                        if isinstance(value,dict) and value.get('concat'):
                            pieces=[];valid_piece=True
                            for piece in value['concat']:
                                bound=(row.get(piece[1:]) if isinstance(piece,str) and
                                       piece.startswith('$') else piece)
                                if bound in (None,''):valid_piece=False;break
                                pieces.append(str(bound))
                            if not valid_piece:
                                if key_ in ('actor','relation','value'):valid=False
                                continue
                            emitted[key_]=''.join(pieces)
                        elif isinstance(value,dict) and value.get('from'):
                            bound=str(row.get(str(value['from']),''))
                            suffix=str(value.get('strip_suffix',''))
                            if suffix and bound.casefold().endswith(suffix.casefold()):
                                bound=bound[:-len(suffix)].rstrip()
                            if value.get('strip_possessive'):
                                bound=bound.removesuffix("'s").removesuffix("’s").rstrip()
                            if bound in (None,''):
                                if key_ in ('actor','relation','value'):valid=False
                                continue
                            emitted[key_]=bound
                        elif isinstance(value,str) and value.startswith('$'):
                            bound=row.get(value[1:])
                            if bound in (None,''):
                                if key_ in ('actor','relation','value'):valid=False
                                continue
                            emitted[key_]=bound
                        else:emitted[key_]=value
                    if not valid or not emitted.get('op'):continue
                    if source:
                        known=str(emitted.get('_semantic_sources','')).split()
                        emitted['_semantic_sources']=' '.join(dict.fromkeys((*known,source)))
                    if rule.get('support'):
                        emitted['_semantic_supports']=' '.join(
                            dict.fromkeys(str(x) for x in rule['support']))
                    emitted['_semantic_confidence']=confidence
                    out.append(emitted)
        distinct={json.dumps(row,sort_keys=True,separators=(',',':')):row for row in out}
        return tuple(distinct.values())

    def _construction_rule(self,frame,head_index):
        """Select a learned auxiliary construction without naming its words."""
        for rule in self.scene.lex.data.get('construction_rules',()):
            match=rule.get('match',{})
            token_tags=set().union(*(w.tags for w in frame.tokens))
            required=set(match.get('head_tags_all',()))
            excluded=set(match.get('head_tags_none',()))
            if not required.issubset(frame.head.tags) or excluded&frame.head.tags:continue
            if not set(match.get('token_tags_all',())).issubset(token_tags):continue
            if set(match.get('token_tags_none',()))&token_tags:continue
            aux_required=set(match.get('auxiliary_before_tags_all',()))
            candidates=[i for i,w in enumerate(frame.tokens[:head_index])
                        if aux_required.issubset(w.tags)]
            if aux_required and not candidates:continue
            if candidates and match.get('intervening_tags_only'):
                allowed=set(match['intervening_tags_only'])
                aux=candidates[-1]
                if (not frame.request and any(not (self.lexicon.skip(w) or w.tags&allowed)
                    for w in frame.tokens[aux+1:head_index])):continue
            return rule
        return None

    def _construction_outputs(self,rows,frame,rule):
        if not rule:return ()
        out=[];source=str(rule.get('source',''))
        for row in rows:
            for template in rule.get('emit',()):
                emitted={k:v for k,v in row.items() if k.startswith('_') or
                         k in ('sign','phase')}
                valid=True
                for key_,value in template.items():
                    if value=='@head_form':emitted[key_]=frame.head.form
                    elif isinstance(value,str) and value.startswith('$'):
                        bound=row.get(value[1:])
                        if bound in (None,''):
                            if key_ in ('actor','relation','value'):valid=False
                            continue
                        emitted[key_]=bound
                    else:emitted[key_]=value
                if not valid:continue
                if source:emitted['_semantic_sources']=source
                if rule.get('support'):
                    emitted['_semantic_supports']=' '.join(
                        dict.fromkeys(str(x) for x in rule['support']))
                out.append(emitted)
        return tuple(out)

    def _semantic_query_outputs(self,row,frame):
        """Open native ports using the inverse side of learned rules."""
        head=self.lemma(frame.head.form)
        # In a passive/event question (``Where was something put?``), a
        # preceding copular token is an auxiliary realization of the event,
        # not a competing state predicate. Once the learned head itself has
        # event force, semantic inversion is therefore anchored to that head.
        # Property-headed clauses still expose their auxiliary operator so
        # acquired copular state rules remain bidirectional.
        if (not frame.head.has('cop','form:ongoing') and frame.head.has(
                'motion','travel','action','verb_like','form:completed',
                'predicates','give','pass','transfer')):
            operators={head}
        else:
            operators={self.lemma(w.form) for w in frame.tokens
                       if w.form and (w.known or not w.proper)}
        token_tags=set().union(*(w.tags for w in frame.tokens))
        roles={k for k,v in row.items() if not k.startswith('_') and
               k not in ('op','sign','phase') and v not in (None,'')}
        definite=set(str(row.get('_definite_roles','')).split())
        proper=set(str(row.get('_proper_roles','')).split())
        out=[]
        for rule in self.scene.lex.data.get('semantic_rules',()):
            rule_match=rule.get('match',{})
            expected=str(rule_match.get('operator',''))
            if expected and self.lemma(expected) not in operators:continue
            if not set(rule_match.get('token_tags_all',())).issubset(token_tags):continue
            if set(rule_match.get('token_tags_none',()))&token_tags:continue
            for template in rule.get('query',()):
                if template.get('request')!=frame.request:continue
                if not set(template.get('roles_all',())).issubset(roles):continue
                if template.get('roles_any') and not set(template['roles_any'])&roles:continue
                if not set(template.get('definite_all',())).issubset(definite):continue
                if set(template.get('definite_none',()))&definite:continue
                if not set(template.get('proper_all',())).issubset(proper):continue
                if set(template.get('proper_none',()))&proper:continue
                if not set(template.get('token_tags_all',())).issubset(token_tags):continue
                if set(template.get('token_tags_none',()))&token_tags:continue
                def tags_for(role):
                    return set().union(*(self.lexicon.word(word).tags for word in
                                         str(row.get(role,'')).split()))
                if any(not set(tags).issubset(tags_for(role)) for role,tags in
                       template.get('role_value_tags_all',{}).items()):continue
                if any(set(tags)&tags_for(role) for role,tags in
                       template.get('role_value_tags_none',{}).items()):continue
                def suffix_match(spec,positive=True):
                    for role,suffixes in spec.items():
                        value=str(row.get(role,'')).casefold()
                        hit=any(value.endswith(str(suffix).casefold()) for suffix in suffixes)
                        if hit!=positive:return False
                    return True
                if not suffix_match(template.get('role_suffix_all',{})):continue
                if not suffix_match(template.get('role_suffix_none',{}),False):continue
                emitted={};valid=True
                for key_,value in template.items():
                    if key_ in ('request','roles_all','roles_any','token_tags_all',
                                'token_tags_none','role_value_tags_all','role_value_tags_none',
                                'definite_all','definite_none','proper_all','proper_none',
                                'role_suffix_all','role_suffix_none'):continue
                    if value=='$subject':
                        bound=row.get('actor') or row.get('item')
                    elif isinstance(value,dict) and value.get('concat'):
                        pieces=[];valid_piece=True
                        for piece in value['concat']:
                            bound=(row.get(piece[1:]) if isinstance(piece,str) and
                                   piece.startswith('$') else piece)
                            if bound in (None,''):valid_piece=False;break
                            pieces.append(str(bound))
                        if not valid_piece:valid=False;break
                        bound=''.join(pieces)
                    elif isinstance(value,dict) and value.get('from'):
                        bound=str(row.get(str(value['from']),''))
                        suffix=str(value.get('strip_suffix',''))
                        if suffix and bound.casefold().endswith(suffix.casefold()):
                            bound=bound[:-len(suffix)].rstrip()
                        if value.get('strip_possessive'):
                            bound=bound.removesuffix("'s").removesuffix("’s").rstrip()
                    elif isinstance(value,str) and value.startswith('$'):
                        bound=row.get(value[1:])
                    else:
                        emitted[key_]=value;continue
                    if bound in (None,''):valid=False;break
                    emitted[key_]=bound
                if not valid:continue
                # Inflection is learned on the surface form, but its temporal
                # force belongs to the native query.  Preserve it so the
                # graph compiler can choose current versus historical state
                # without knowing which lexical operator carried the tense.
                if row.get('_tense'):
                    emitted['_tense']=row['_tense']
                source=str(rule.get('source',''))
                if source:emitted['_semantic_sources']=source
                if rule.get('support'):
                    emitted['_semantic_supports']=' '.join(
                        dict.fromkeys(str(x) for x in rule['support']))
                emitted['_semantic_confidence']=float(rule.get('confidence',1.))
                out.append(emitted)
        distinct={json.dumps(row,sort_keys=True,separators=(',',':')):row for row in out}
        return tuple(distinct.values())

    def _claims(self,frame):
        try:head_index=next(i for i,w in enumerate(frame.tokens) if w is frame.head)
        except StopIteration:head_index=0
        cop=next((i for i in range(head_index-1,-1,-1)
                  if frame.tokens[i].has('cop')),None)
        ongoing=tuple(self.lexicon.data.get('suffixes',{}).get('ongoing',()))
        ongoing_form=(frame.head.has('form:ongoing') or
                      any(frame.head.form.casefold().endswith(x) for x in ongoing))
        completed_form=(frame.head.has('form:completed') or frame.head.inflected and not ongoing_form)
        construction=self._construction_rule(frame,head_index)
        passive=bool(construction and construction.get('kind')=='passive')
        role_map={'subject':'actor','object':'item',
                  'target':'item' if frame.head.has('cause') else 'to','agent':'actor'}
        role_map.update(construction.get('role_map',{}) if construction else {})
        # Matrix scope ends at an embedded-clause opener following
        # the head (interrogative, relative or defining token):
        # tense/modal evidence beyond it belongs to that clause.
        _embedded_at=next((i for i,w in enumerate(frame.tokens)
                           if i>head_index
                           and w.has('interrogative','relative','defining')),
                          len(frame.tokens))
        _matrix_tokens=frame.tokens[:_embedded_at]
        features=set().union(*(w.tags for w in frame.tokens))
        tense=('future' if any(w.has('future') and not w.has('discourse','time_hint')
                               for w in _matrix_tokens)
               else 'past' if 'tense:past' in features
               else 'present' if 'tense:present' in features else '')
        aspects=[]
        if ('aspect:perfect-participle' in features and
                any({'aux','own_state'}<=self.tags(w.form) for w in frame.tokens)):
            aspects.append('perfect')
        if ongoing_form and cop is not None:aspects.append('progressive')
        common={'op':self.lemma(frame.head.form)}
        if tense:common['_tense']=tense
        if aspects:common['_aspect']=' '.join(aspects)
        values={}; definite=set(); proper_roles=set(); fresh_roles=set()
        _item_measured=False
        _role_heads=set()
        _part_desc={}
        _owned_quantities=[];_owned_shades=[];_owned_attributes=[]
        _reflexive_item=False
        def _derive_owned(row):
            # Flat compatibility fields derive from the owned tuples
            # (first entry wins); tuples are the single source of truth.
            quantities=tuple(row.get('_quantities',()) or ())
            if quantities:
                row['amount']=quantities[0][1]
                if quantities[0][2] is not None:row['unit']=quantities[0][2]
                else:row.pop('unit',None)
            else:
                row.pop('amount',None);row.pop('unit',None)
            shades=tuple(row.get('_shades',()) or ())
            if shades:
                row['shade']=shades[0][1];row['_shade_role']=shades[0][0]
            else:
                row.pop('shade',None);row.pop('_shade_role',None)
            for key in list(row):
                if key.endswith('_attribute'):row.pop(key,None)
            seen=set()
            for role,attribute in tuple(row.get('_attributes',()) or ()):
                if role not in seen:
                    row[role+'_attribute']=attribute;seen.add(role)
            return row
        def _remap_owned(row,mapping):
            for key in ('_quantities','_shades','_attributes'):
                if key in row:
                    row[key]=tuple(
                        (mapping.get(t[0],t[0]),*t[1:]) if t else t
                        for t in row[key])
        partitive=None
        for role,part in frame.roles:
            if role in ('subject','target','object') and part.word.has('placeholder','number'):
                # The member is the possessed head, not its
                # descriptor: prefer a plain nominal possessor part
                # over an inflected verbal descriptor part, so a
                # partitive amount binds to the head noun.
                _poss=[p for r,p in frame.roles if r=='possessor']
                member=next((p for p in _poss if not p.word.inflected),None)
                if member is None:
                    member=next((p for r,p in frame.roles
                                 if r=='descriptor_possessor'),None) or (
                        _poss[0] if _poss else None)
                if member:partitive=(role,part,member)
        for role,part in frame.roles:
            # A comparison linker (``than``) is not a referent: it must
            # never become a role filler joined into a nominal surface.
            if part.word.has('comparison_link'):
                continue
            native=role_map.get(role,role)
            # A learned locative marker may introduce a temporal scalar.  The
            # filler type, not the spelling of the preposition, selects the
            # native port ("in Lagos" versus "in 2018").
            if (native=='location' and
                    (part.word.has('number','time','time_hint') or
                     any(mod.has('number','time','time_hint') for mod in part.mods))):
                # A measured concrete nominal (a numeral-plus-scale
                # phrase over a thing head) is the item its amount
                # measures, not a temporal setting: when the item
                # port already holds an unmeasured nominal (``a
                # collection of ...``), that nominal becomes the
                # measured head's modifier instead of displacing it.
                if (values.get('item') and not _item_measured
                        and not part.word.has('number','time','time_hint')
                        and any(mod.has('number') for mod in part.mods)
                        and part.word.has('thing','noun_like','food','substance')):
                    values['item/modifier']=values.pop('item')
                    native='item'
                elif (not values.get('item')
                        and not any(r=='object' for r,_ in frame.roles)
                        and not part.word.has('number','time','time_hint')
                        and any(mod.has('number') for mod in part.mods)
                        and part.word.has('thing','noun_like','food','substance')):
                    # No object segment governs this measured concrete
                    # nominal (an approximator marker opened a governing
                    # segment instead): the nominal is the theme its
                    # amount measures, not a temporal setting.
                    native='item'
                else:
                    native='time'
            # (No place-object remapping here: whether a motion verb's
            # place object is a goal or a theme is a lexical-semantic
            # distinction that must come from declared constructions
            # or semantic rules, not from a code-side verb list.)
            if (partitive and role in ('possessor','descriptor_possessor') and
                    part is partitive[2]):
                continue
            if (partitive and role=='possessor'
                    and part.word.inflected
                    and part is not partitive[2]):
                # A verbal descriptor of the partitive member is its
                # modifier, not a second possessor participant.
                continue
            if (native=='item' and part.word.inflected and
                    (self.lemma(part.word.form) in self.lexicon.actions or
                     part.word.has('motion','verb_like','predicates','remain')) and
                    any(r=='object' and other is not part and not other.word.inflected
                        for r,other in frame.roles)):
                continue
            if (native=='item' and part.word.has('motion','verb_like','predicates') and
                    any(r=='object' and other is not part and
                        (not other.word.known or other.word.has(
                            'own_state','placeholder','thing','food','person','animate'))
                        for r,other in frame.roles)):
                continue
            if native=='item' and part.word.has('reflexive'):
                _reflexive_item=True
            if (native=='item' and part.word.has('own_state') and
                    any(r=='object' and other is not part and
                        not other.word.has('motion','verb_like','predicates','own_state')
                        for r,other in frame.roles)):
                continue
            if (native=='item' and part.word.has('reflexive') and
                    (any(r=='object' and other is not part for r,other in frame.roles)
                     or any(r=='possessor' for r,_ in frame.roles))):
                continue
            value=self._surface(part)
            if not value:continue
            values.setdefault(native,[]).append((value,part.word.proper))
            # A possessive determiner is a material participant, not a word to
            # discard from the nominal surface.  Preserve its owner port so
            # agreement, kinship, identity continuity, and later questions
            # can all reconstruct the same source-owned relation.  A
            # genitive noun possessor (``neighbor's yard``) carries the
            # same ownership claim as a possessive determiner.
            if part.owner and (part.owner.has('poss_ref')
                               or (part.owner.genitive
                                   and (native!='actor'
                                        or part.word.has('thing','noun_like',
                                                         'place','food',
                                                         'container','substance',
                                                         'animate','person')))):
                # An actor-role genitive on a concrete possessed
                # head still introduces its owner as a participant;
                # on an abstract relation head it does not (the
                # relation itself, not an ownership fluent, is the
                # content there).
                owner_role=native+'/owner'
                values.setdefault(owner_role,[]).append(
                    (part.owner.form,part.owner.proper))
                if part.owner.proper:proper_roles.add(owner_role)
            if part.word.proper:proper_roles.add(native)
            if part.det and not part.fresh:definite.add(native)
            if part.fresh:fresh_roles.add(native)
            # Descriptors are explicit native roles, not silently embedded in
            # an entity name.  This lets the situation graph learn and query
            # them without a source-code colour or adjective list.
            _nums=[]
            for mod in part.mods:
                if mod.has('color'):
                    _owned_shades.append((native,mod.form))
                    _part_desc.setdefault(value,{})['shade']=mod.form
                elif mod.has('number'):
                    _nums.append(mod.form)
                elif mod.has('attribute'):
                    _owned_attributes.append((native,mod.form))
                    _part_desc.setdefault(value,{})['attribute']=mod.form
            if _nums:
                # A numeral and its scale compose one amount
                # (``four`` + ``million``); neither token alone is
                # the measured quantity, so last-modifier-wins
                # would silently drop the numeral.  A number-tagged
                # token that no scalar reading can decode (a
                # comparative quantity word) is not part of the
                # amount surface; the decodable tokens are.
                _amount=' '.join(_nums)
                if len(_nums)>1 and self.scalar(_amount) is None:
                    _dec=[_t for _t in _nums if self.scalar(_t) is not None]
                    if _dec:_amount=' '.join(_dec)
                _part_desc.setdefault(value,{})['amount']=_amount
                if native=='item':_item_measured=True
                # A postposed measure nominal (``rope 5 meters``,
                # ``filaments about 5 nanometers``) is not a second
                # filler of the head's role: its head noun is the
                # unit the amount measures in.
                _owned_quantities.append((native,_amount,
                    value if native in _role_heads else None))
            _role_heads.add(native)
        # A fronted demonstrative time segment (``That evening, …``)
        # is the event's time even though it precedes the subject.
        _front=frame.tokens[:head_index]
        _comma=next((i for i,w in enumerate(_front) if w.has('comma')),None)
        if _comma and not values.get('time'):
            _seg=_front[:_comma]
            if _seg and all(w.has('drop','demonstrative','time','time_hint','number','latest')
                            for w in _seg) and any(w.has('time','time_hint') for w in _seg):
                _forms=[w.form for w in _seg if not w.has('drop','quote')]
                if _forms:values['time']=[(' '.join(_forms),False)]
        # A parenthetical/adjacent temporal expression can be grammatically
        # attached without a preposition.  Preserve the complete measured
        # phrase, including grouped digits, as the event's time port.
        tail=frame.tokens[head_index+1:]
        time_at=next((i for i,w in enumerate(tail) if w.has('time','time_hint')),None)
        if time_at is not None and not values.get('time'):
            start=next((i for i,w in enumerate(tail[:time_at+1]) if w.has('number')),None)
            if start is None:
                # A bare trailing time nominal (``last winter``,
                # `a demonstrative time nominal`): extend left over its determiners
                # and modifiers instead of discarding it.
                start=time_at
                while start>0 and (tail[start-1].has(
                        'drop','demonstrative','latest','attribute','number')
                        or tail[start-1].role() in ('before','after','time')):
                    start-=1
            end=time_at+1
            while end<len(tail) and tail[end].has('past','future','time_hint'):end+=1
            forms=[w.form for w in tail[start:end] if not w.has('drop','quote')]
            surface=' '.join(forms).replace(' ,',',')
            surface=re.sub(r'(?<=\d),\s+(?=\d)',',',surface)
            if surface:values['time']=[(surface,False)]
        # A trailing locative adverb the chart did not project
        # (``left his umbrella inside``) still locates the event.
        # Verb particles of phrasal verbs (``turn on``) are not
        # locations: only true locative adverbs attach here.
        if not values.get('location'):
            _surfaces={v for _vals in values.values() for v,_ in _vals}
            _loc=next((w for w in frame.tokens[head_index+1:]
                       if (w.role()=='location' or w.has('location_ref'))
                       and w.has('location_ref')
                       and not w.has('verb_particle')
                       and w.form not in _surfaces),None)
            if _loc:values['location']=[(_loc.form,False)]
        # Declarative construction memory may select or derive surface slots
        # before semantic rules run.  These are generic sequence operations;
        # the package, not this mechanism, chooses their cues and meanings.
        if construction:
            for role,which in construction.get('role_take',{}).items():
                if role in values and values[role]:
                    values[role]=[values[role][0 if which=='first' else -1]]
            for spec in construction.get('role_extract',()):
                role=str(spec.get('role',''))
                if not role:continue
                required=set(spec.get('token_tags_all',()))
                marker=next((i for i,w in enumerate(frame.tokens)
                             if required.issubset(w.tags)),None)
                if marker is None:continue
                if spec.get('mode')=='token':
                    values[role]=[(frame.tokens[marker].form,frame.tokens[marker].proper)]
                elif spec.get('mode')=='after':
                    stop=next((i for i,w in enumerate(frame.tokens[marker+1:],marker+1)
                               if set(spec.get('stop_tags_any',()))&w.tags),len(frame.tokens))
                    parts=self.lexicon.parts(frame.tokens[marker+1:stop])
                    if parts:
                        part=parts[0 if spec.get('take')=='first' else -1]
                        values[role]=[(self._surface(part),part.word.proper)]
        if passive:
            agent=next((i for i,w in enumerate(frame.tokens) if w.role()=='agent'),None)
            if agent is not None:
                stop=next((i for i,w in enumerate(frame.tokens[agent+1:],agent+1)
                           if w.role() in ('location','target','origin','instrument','time')),
                          len(frame.tokens))
                agents=self.lexicon.parts(frame.tokens[agent+1:stop])
                patients=self.lexicon.parts(frame.tokens[:cop]) if cop is not None else ()
                if agents:
                    # ``by`` opens an agent phrase. Its boundary is the next
                    # learned relation marker; a later net/place is not an
                    # actor merely because it is the final noun.
                    values['actor']=[(self._surface(agents[0]),agents[0].word.proper)]
                if patients:
                    values['item']=[(self._surface(patients[-1]),patients[-1].word.proper)]
                elif cop is not None:
                    surface=[w.form for w in frame.tokens[:cop]
                             if not self.lexicon.skip(w) and not w.has('drop','comma','quote')]
                    if surface:values['item']=[(surface[-1],False)]
                locative=next((i for i,w in enumerate(frame.tokens[head_index+1:],head_index+1)
                               if w.role()=='location'),None)
                if locative is not None:
                    end=next((i for i,w in enumerate(frame.tokens[locative+1:],locative+1)
                              if w.role() in ('agent','target','origin','instrument','time')),
                             len(frame.tokens))
                    phrase=[w.form for w in frame.tokens[locative+1:end]
                            if not self.lexicon.skip(w) and
                            not w.has('drop','comma','quote','verb_particle')]
                    if phrase:values['location']=[(' '.join(phrase),False)]
        if partitive:
            role,quantity,member=partitive
            native=role_map.get(role,role)
            member_surface=self._surface(member)
            if role=='subject':
                # A partitive subject denotes an individual constrained by a
                # previously mentioned group; it is not the group itself.
                # Keep the surface relation so reference reconciliation can
                # bind the group without inventing a named individual.
                values[native]=[(f'{quantity.word.form} of {member_surface}',False)]
                common['_partitive_of']=member_surface
            else:
                values[native]=[(member_surface,member.word.proper)]
                _owned_quantities.append((native,quantity.word.form,None))
        # Resultative properties are separate from the affected entity:
        # ``painted the fence blue`` changes the fence's colour; it does not
        # create an entity named "fence and blue".  The property category is
        # learned lexical memory, so newly taught result properties use the
        # same reconstruction.
        patients=[part for role,part in frame.roles if role=='object']
        if (len(patients)>=2 and patients[-1].word.has('color') and
                values.get('item')):
            _owned_shades.append((role_map.get('object','object'),
                                  self._surface(patients[-1])))
            surface=self._surface(patients[-1])
            values['item']=[row for row in values['item'] if row[0]!=surface]
        # An infinitival complement is an embedded operation with its own
        # patient, not a destination string.  Recognition depends on the
        # learned goal-link category and action memory, so a newly taught verb
        # participates without adding another source-code branch.
        targets=[part for role,part in frame.roles if role=='target']
        _goal_at=next((i for i,w in enumerate(frame.tokens)
                       if w.has('goal_link')),None)
        _unknown_inf=bool(targets and _goal_at is not None
                          and _goal_at+1<len(frame.tokens)
                          and frame.tokens[_goal_at+1] is targets[0].word
                          and not targets[0].word.proper
                          and not targets[0].word.has(
                              'person','animate','thing','place','container',
                              'food','noun_like','person_ref','subject_ref',
                              'object_ref'))
        if (len(targets)>=2 and any(w.has('goal_link') for w in frame.tokens) and
                (targets[0].word.form in self.lexicon.actions or _unknown_inf) and
                not frame.head.has('motion','travel','move_item')):
            common['purpose']=self.lemma(targets[0].word.form)
            values.pop('to',None)
            patient=targets[-1]
            values['item']=[(self._surface(patient),patient.word.proper)]
        if 'neg' in frame.flags:common['sign']=-1
        if ('neg' in frame.flags and 'item' not in values and
                not frame.head.has('cop')):
            excluded=next((w.form for w in frame.tokens if w.has('exclude','exclusion')),None)
            if excluded:values['item']=[(excluded,False)]
        # A temporal discourse cue such as "soon" locates an actual event;
        # only a grammatical future/modal in matrix scope (bounded
        # above) projects an intention.
        if any(w.has('irrealis') for w in _matrix_tokens):
            common['phase']='hypothetical'
        elif any(w.has('future') and not w.has('discourse','time_hint')
                 for w in _matrix_tokens):
            common['phase']='intended'
        elif construction and construction.get('phase'):
            common['phase']=construction['phase']
        # Preserve the learned surface relation as a qualifier when its
        # semantic role points to the projected endpoint.  A clause can have
        # several endpoints, so the primary relation belongs to the first
        # locative edge rather than whichever marker happened to occur last.
        # Further locatives are materialised below as a recursive edge chain.
        endpoints={'location','target','origin','instrument','time','before','after'}
        expressed={r for r,_ in frame.roles}
        head_at=next((i for i,w in enumerate(frame.tokens) if w is frame.head),-1)
        markers=[(i,word) for i,word in enumerate(frame.tokens)
                 if word.role() in endpoints and word.role() in expressed]
        # Prefer the first marker governed by the event head. A fronted time
        # phrase may use the same locative spelling (``in the evening ...
        # under the bed``); choosing the first raw marker assigns the temporal
        # preposition to the spatial endpoint. If no post-head marker exists,
        # a fronted locative remains the best available relation.
        relation=(next((word for i,word in markers
                        if i>head_at and word.role()=='location'),None)
                  or next((word for i,word in markers if i>head_at),None)
                  or (markers[-1][1] if markers else None))
        if relation is not None:common['relation']=relation.form
        if _reflexive_item and 'possessor' in values and 'item' not in values:
            # ``possess himself of the flesh``: the reflexive
            # object adds no referent; the of-phrase nominal is
            # the theme, not a possessor.
            values['item']=values.pop('possessor')
        if _owned_quantities:common['_quantities']=tuple(_owned_quantities)
        if _owned_shades:common['_shades']=tuple(_owned_shades)
        if _owned_attributes:common['_attributes']=tuple(_owned_attributes)
        _derive_owned(common)
        # The native event API currently has one filler per role.  A local
        # coordinated phrase is one plural participant, not several unrelated
        # occurrences.  Its members remain recoverable from the surface name.
        rows=[dict(common)]
        for role,items in values.items():
            if role=='actor' and any(proper for _,proper in items):
                items=[x for x in items if x[1]]
            labels=[value for value,_ in items]
            surface_role=next((surface for surface,native in role_map.items()
                               if native==role),role)
            if (role=='item' and len(labels)>1 and frame.head.has('cop') and
                    not any(w.has('conj','together','comma') for w in frame.tokens)):
                # Adjacent predicative nominals form one constituent.  The
                # chart may expose each unknown word as an object port, but
                # inserting an unwritten conjunction (``brass and compass``)
                # is not a probabilistic interpretation of ``brass compass``;
                # it violates source reconstruction.
                labels=[' '.join(labels)]
            if (role=='item' and len(labels)>1 and surface_role not in frame.choice_roles
                    and not frame.head.has('cop')):
                # Contiguous item surfaces with nothing between them are
                # one compound nominal (``tulip bulbs``), not rival
                # fillers: recombine before grouping.
                _forms=[w.form for w in frame.tokens]
                _merged=[];_pos=0;_ok=True
                _freqdata=self.lexicon.data.get('frequency',{})
                for _lab,_proper in items:
                    # Only nominal heads compound; frequency/adverbial
                    # fillers (``box thrice``) stay separate ports.
                    _headform=_lab.casefold().split()[-1]
                    _head=self.lexicon.word(_headform)
                    if (_headform in _freqdata
                            or _head.has('frequency','skip','ignore','number','quantifier')):
                        _ok=False;break
                    _lw=_lab.casefold().split()
                    _hit=next((i for i in range(_pos,len(_forms)-len(_lw)+1)
                               if _forms[i:i+len(_lw)]==_lw),None)
                    if _hit is None:_ok=False;break
                    if _merged and _hit==_merged[-1][1]:
                        _prev,_pend,_pprop=_merged[-1]
                        _merged[-1]=(_prev+' '+_lab,_hit+len(_lw),_pprop or _proper)
                    else:
                        _merged.append((_lab,_hit+len(_lw),_proper))
                    _pos=_hit+len(_lw)
                _can_merge=bool(common.get('amount') or values.get('amount')
                                or any(_part_desc.get(lab,{}).get('shade')
                                       or _part_desc.get(lab,{}).get('attribute')
                                       for lab in labels))
                if _ok and _can_merge and len(_merged)<len(labels):
                    labels=[x for x,_,_ in _merged]
                    items=[(x,p) for x,_,p in _merged]
                # Adjacent nominal fillers do not license a group. Leave
                # unmatched dependents available for further interpretation.
                from .grounding import inventory
                groups=inventory(frame.tokens,labels)
                if groups:
                    for row in rows:
                        if len(groups)>1:
                            row['_unattached']=tuple(labels[j] for g in groups[1:] for j in g)
                        if len(groups[0])>1:
                            row['_patient_group']=tuple(items[j] for j in groups[0])
                    labels=[labels[j] for j in groups[0]]
                    if not any(items[j][1] for j in groups[0]):proper_roles.discard(role)
            if surface_role in frame.choice_roles and len(labels)>1:
                value='either '+' or '.join(labels)
            elif role in ('location','origin','instrument','possessor') or role.endswith('/owner'):
                value=labels[0]
            else:value=labels[0] if len(labels)==1 else ' and '.join(labels)
            for row in rows:row[role]=value
            if role=='location' and len(labels)>1:
                # Repeated locatives are an ordered qualified path, not rival
                # fillers for one flat slot.  The construction parser already
                # retained their order; encode that order as a recursively
                # addressable nominal chain so schema execution and inverse
                # questions can traverse any depth without knowing a list of
                # prepositions or a maximum number of waypoints.
                locative_markers=[word.form for word in frame.tokens
                                  if word.role()=='location']
                for index,label in enumerate(labels[1:],1):
                    parent='location'+'/landmark'*(index-1)
                    child='location'+'/landmark'*index
                    for row in rows:
                        row[child]=label
                        if index<len(locative_markers):
                            row[parent+'/relation']=locative_markers[index]
        order=self.scene.lex.data.get('order_relations',{})
        for row in rows:
            direction=str(row.get('item','')).casefold()
            if direction in order and row.get('possessor'):
                native=order[direction]
                row[native]=row.pop('possessor')
                _remap_owned(row,{'possessor':native})
                row.pop('item',None)
                if 'possessor' in proper_roles:
                    proper_roles.discard('possessor')
                    proper_roles.add(native)
        # Copular identity/classification has two nominal sides.  The parser
        # represents both as subjects because the copula carries no lexical
        # direction; preserve their order as bearer and description.
        if frame.head.has('cop') and len(values.get('actor',()))>=2:
            labels=[value for value,_ in values['actor']]
            for row in rows:
                row['actor']=labels[0]
                row['item']=' and '.join(labels[1:])
        elif frame.head.has('cop'):
            # Inverted copular predication (``How handsome is the Crow``):
            # the surface subject is the predicative adjective and the
            # post-copular nominal is the bearer.  Swap only when the
            # actor head is purely attributive and the item head is a
            # nominal, so ordinary predications are untouched.
            for row in rows:
                actor_words=str(row.get('actor','')).casefold().split()
                item_words=str(row.get('item','')).casefold().split()
                if not actor_words or not item_words:continue
                actor_word=self.lexicon.word(actor_words[-1])
                item_word=self.lexicon.word(item_words[-1])
                # Interrogative inversion (``How handsome is the Crow``):
                # an interrogative immediately before the actor head and
                # a nominal bearer after the copula is positional
                # evidence even when neither word is lexically tagged.
                _head_at=next((i for i,t in enumerate(frame.tokens)
                               if t is frame.head),None)
                _inverted=bool(
                    _head_at is not None and _head_at>=2
                    and frame.tokens[_head_at-1] is not None
                    and not actor_word.has('interrogative')
                    and not actor_word.proper
                    and not actor_word.has('person','animate','thing','place',
                                            'noun_like','container','food',
                                            'person_ref','subject_ref')
                    and any(t.has('interrogative')
                            for t in frame.tokens[:_head_at-1]))
                if ((_head_at is not None and _inverted)
                        or (actor_word.has('attribute','color') and not actor_word.proper
                            and not actor_word.has('person','animate','thing','place',
                                                    'noun_like','container','food',
                                                    'person_ref','subject_ref')
                            and (item_word.proper or item_word.has(
                                'person','animate','thing','place','noun_like',
                                'container','food','person_ref','subject_ref')))):
                    row['actor'],row['item']=row['item'],row['actor']
                    _remap_owned(row,{'actor':'item','item':'actor'})
        if definite:
            for row in rows:row['_definite_roles']=' '.join(sorted(definite))
        if proper_roles:
            for row in rows:row['_proper_roles']=' '.join(sorted(proper_roles))
        if fresh_roles:
            for row in rows:row['_fresh_roles']=' '.join(sorted(fresh_roles))
        if construction and 'actor' not in values and construction.get('missing_roles'):
            for row in rows:row['_missing_roles']=' '.join(construction['missing_roles'])
        for sense in self.scene.lex.data.get('semantic_compositions',{}).get('role_sense',()):
            if self.lemma(frame.head.form)!=self.lemma(sense.get('surface','')):continue
            for row in rows:
                if (all(role in row for role in sense.get('requires',())) and
                        all(role not in row for role in sense.get('excludes',()))):
                    row['op']=self.lemma(sense['operator'])
        # Coordinated patients with per-member descriptors (``a red
        # scarf and a green hat``, ``two fishing boats and one
        # sailboat``) are separate occurrences sharing the event
        # frame, not one group with the last member's descriptors.
        if any(len(row.get('_patient_group',()))>1 for row in rows):
            _split=[]
            for row in rows:
                _group=row.get('_patient_group')
                if not _group or len(_group)<2:
                    _split.append(row);continue
                _descs=[_part_desc.get(surface,{}) for surface,_ in _group]
                if not any(d.get('shade') or d.get('amount') or d.get('attribute')
                           for d in _descs):
                    _split.append(row);continue
                for (surface,_proper),_desc in zip(_group,_descs):
                    _member=dict(row)
                    _member.pop('_patient_group',None)
                    for _key in ('_quantities','_shades','_attributes'):
                        _member.pop(_key,None)
                    _member['item']=surface
                    if _desc.get('shade'):
                        _match=[t for t in row.get('_shades',())
                                if t[0]=='item' and t[1]==_desc['shade']]
                        _member['_shades']=tuple(_match[:1]) or (('item',_desc['shade']),)
                    if _desc.get('amount'):
                        _match=[t for t in row.get('_quantities',())
                                if t[0]=='item' and t[1]==_desc['amount']]
                        _member['_quantities']=tuple(_match[:1]) or (('item',_desc['amount'],None),)
                    if _desc.get('attribute'):
                        _match=[t for t in row.get('_attributes',())
                                if t[0]=='item' and t[1]==_desc['attribute']]
                        _member['_attributes']=tuple(_match[:1]) or (('item',_desc['attribute']),)
                    _derive_owned(_member)
                    _split.append(_member)
            rows=_split
        out=list(rows)
        # A finite possession host and its reduced naming clause are two
        # events ("She had a brother named Ola").  Preserve the matrix event
        # so its subject can carry discourse identity into the embedded one.
        host_at=next((i for i,w in enumerate(frame.tokens[:head_index])
                      if w.has('own_state')),None)
        subjects=(self.lexicon.parts(frame.tokens[:host_at])
                  if host_at is not None else ())
        if (host_at is not None and subjects and frame.head.has('naming') and
                rows and rows[0].get('actor')):
            subject=self._surface(subjects[-1])
            out.insert(0,dict(op=self.lemma(frame.tokens[host_at].form),actor=subject,
                              item=rows[0]['actor'],
                              **({'_proper_roles':'actor'} if subjects[-1].word.proper else {})))
        # Apposition identifies one referent and adds a description.  A
        # previous parse silently replaced the named actor with the appositive
        # class ("Mira, a doctor" became an actor named doctor).  Preserve the
        # identity and materialize the description as an ordinary state.
        commas=[i for i,w in enumerate(frame.tokens[:head_index]) if w.has('comma')]
        if (len(commas)>=2 and not any(
                w.has('conj','together') for w in frame.tokens[commas[0]+1:head_index])):
            identities=self.lexicon.parts(frame.tokens[:commas[0]])
            descriptions=self.lexicon.parts(frame.tokens[commas[0]+1:commas[1]])
            _anchor=identities[-1] if identities else None
            _desc=descriptions[-1] if descriptions else None
            # The anchor is the first nominal when it is a proper
            # name, and symmetrically when the description is the
            # proper name over a nominal, non-temporal, non-setting
            # anchor ("the museum, London, houses ..."): the chart
            # subject is the nearest nominal, so a proper
            # appositive otherwise steals the actor port.  A
            # preposition-initial or temporal identity span is a
            # fronted setting, never an anchor.
            _prep_initial=next((w for w in frame.tokens[:commas[0]]
                                if not w.has('drop','definite','indefinite','comma')),None)
            _fire=bool(_anchor and _desc and (
                _anchor.word.proper
                or (_desc.word.proper
                    and _anchor.word.has('thing','place','person','animate','food',
                                         'container','noun_like','placeholder')
                    and not _anchor.word.has('time','time_hint')
                    and not (_prep_initial is not None and _prep_initial.role()))))
            if _fire:
                identity=self._surface(_anchor)
                description=self._surface(_desc)
                for row in rows:
                    row['actor']=identity
                    proper=set(str(row.get('_proper_roles','')).split())
                    proper.add('actor')
                    row['_proper_roles']=' '.join(sorted(proper))
                _relation=('location' if _desc.word.proper and not _anchor.word.proper
                           else 'kind')
                out.append(dict(op='state',actor=identity,relation=_relation,
                                value=description,_proper_roles='actor'))
        # Reported/perceived content belongs to the reporter's epistemic
        # context.  It must remain queryable without becoming an unqualified
        # world fact.
        if (frame.head.has('attitude','belief','report') and rows and
                rows[0].get('actor') and rows[0].get('item') and
                rows[0].get('location')):
            host=rows[0]
            out.append(dict(op='state',actor=host['item'],relation='location',
                            value=host['location'],speaker=host['actor']))
        projections=self.scene.lex.data.get('semantic_compositions',{}).get(
            'role_projection',{}).get(self.lemma(frame.head.form),{})
        projection=projections.get('passive',{}) if passive else projections.get('active',{})
        if projection:
            for row in rows:
                for target,source in projection.items():
                    if row.get(source):row[target]=row[source]
        out.extend(self._construction_outputs(rows,frame,construction))
        out.extend(self._semantic_outputs(rows,frame))
        state=self.scene.lex.data.get('semantic_compositions',{}).get('state_operation',{})
        if state and frame.head.has(*state.get('host_tags',())):
            forms=state.get('forms',{})
            for row in rows:
                operation=forms.get(str(row.get('item','')).casefold())
                if operation and row.get('actor'):
                    induced={k:v for k,v in row.items() if k!='item'}
                    induced['op']=self.lemma(operation)
                    out.append(induced)
        composition=self.scene.lex.data.get('semantic_compositions',{}).get(
            'postnominal_association',{})
        if composition and frame.head.has(*composition.get('host_tags',())):
            grouped={}
            for role,part in frame.roles:grouped.setdefault(role,[]).append(part)
            head=grouped.get(composition.get('head_role','object'),())
            dependent=grouped.get(composition.get('dependent_role','instrument'),())
            inner=grouped.get(composition.get('inner_role','possessor'),())
            if len(head)==len(dependent)==len(inner)==1:
                marker=next((w.form for w in frame.tokens
                             if w.role()==composition.get('inner_role','possessor')),'')
                item=' '.join(x for x in (self._surface(dependent[0]),marker,
                                          self._surface(inner[0])) if x)
                out.append(dict(op=self.lemma(composition['operator']),
                                actor=self._surface(head[0]),item=item))
        accompaniment=self.scene.lex.data.get('semantic_compositions',{}).get(
            'accompaniment_projection',{})
        if (accompaniment and self.lemma(frame.head.form)!=self.lemma(accompaniment['operator']) and
                frame.head.has(*accompaniment.get('host_tags',()))):
            grouped={}
            for role,part in frame.roles:grouped.setdefault(role,[]).append(part)
            actors=grouped.get('subject',()); carried=grouped.get('instrument',())
            inner=grouped.get('possessor',()); locations=grouped.get('location',())
            if len(actors)==len(carried)==1:
                item=self._surface(carried[0])
                if len(inner)==1:item=f'{item} of {self._surface(inner[0])}'
                projected=dict(op=self.lemma(accompaniment['operator']),
                               actor=self._surface(actors[0]),item=item)
                if len(locations)>1:projected['location']=self._surface(locations[-1])
                out.append(projected)
        return tuple(out)

    @staticmethod
    def _softmax(rows):
        rows=tuple(rows)
        if not rows:return ()
        peak=max(score for _,score in rows)
        weighted=[(value,exp(score-peak)) for value,score in rows]
        total=fsum(weight for _,weight in weighted)
        return tuple((value,weight/total) for value,weight in weighted)

    def _productive_perception(self,text):
        """Construct nested perception/control events without flattening.

        A perceiver, perceived entity and its bare predicate are independent
        situation nodes (``A saw B stand ...``).  A preceding prospective
        infinitive belongs to the perceiver, while a trailing predicate belongs
        to the perceived entity.  All recognition uses learned token classes.
        """
        chunks=tuple(self.lexicon.chunks(text))
        if len(chunks)!=1:return ()
        row=chunks[0]
        perceive=next((i for i,w in enumerate(row) if w.has('perceive')),None)
        if perceive is None:return ()
        embedded=next((i for i in predicate_span(row,perceive+1)
                       if row[i].has('remain','stable','predicates','motion') and
                       not row[i].has('aux','cop') and not row[i].inflected),None)
        if embedded is None:return ()
        # Limit the full complement as well as the predicate search. Keep
        # outer coordinated clauses in the ordinary joint parse.
        if len(predicate_span(row,perceive+1)) < len(row)-perceive-1:return ()
        prospective=next((i for i in range(1,perceive-1)
                          if row[i].has('goal_link') and row[i+1].known),None)
        subject_end=(prospective-1 if prospective is not None else perceive)
        subjects=self.lexicon.parts(row[:subject_end])
        objects=self.lexicon.parts(row[perceive+1:embedded])
        if not subjects or not objects:return ()
        actor=self._surface(subjects[-1]); item=self._surface(objects[-1])
        if not actor or not item:return ()
        proper={'_proper_roles':'actor'} if subjects[-1].word.proper else {}
        out=[]
        if prospective is not None:
            purpose=row[prospective+1]
            stop=next((i for i in range(prospective+2,perceive)
                       if row[i].role()=='location'),None)
            claim=dict(op=self.lemma(purpose.form),actor=actor,phase='intended',**proper)
            if stop is not None:
                places=self.lexicon.parts(row[stop+1:perceive])
                if places:claim['location']=self._surface(places[-1])
            out.append(claim)
        matrix=dict(op=self.lemma(row[perceive].form),actor=actor,item=item,**proper)
        # Polarity belongs to the proposition immediately governed by the
        # auxiliary.  In ``A did not see B move C`` the seeing is denied; the
        # embedded movement is still the content whose occurrence can be
        # independently known.  Flattening the negation made both meanings
        # positive (or, in other parses, both negative).
        if any(w.has('neg','negative') for w in row[:embedded]):matrix['sign']=-1
        out.append(matrix)
        claim=dict(op=self.lemma(row[embedded].form),actor=item)
        location=next((i for i in range(embedded+1,len(row))
                       if row[i].role()=='location'),None)
        trailing=None
        if location is not None:
            trailing=next((i for i in range(location+1,len(row))
                           if row[i].has('predicates','remain','motion') and
                           not row[i].has('noun_like','thing','place')),None)
            places=self.lexicon.parts(row[location+1:trailing]) if trailing else self.lexicon.parts(row[location+1:])
            if places:claim['location']=self._surface(places[-1])
        else:
            patients=self.lexicon.parts(tuple(
                w for w in row[embedded+1:] if not w.has('drop','neg','negative')))
            if patients:claim['item']=self._surface(patients[-1])
        out.append(claim)
        if trailing is not None:
            out.append(dict(op=self.lemma(row[trailing].form),actor=item,
                            **({'location':claim['location']} if claim.get('location') else {})))
        return tuple(out)

    def _productive_state(self,text):
        """Reconstruct every clause-local copular predication.

        A complement can be a learned property or an unfamiliar nominal.  In
        both cases its *position* after a copula is constructional evidence;
        the spelling is not required to be in the curriculum.  Coordinated
        copulas are factored independently so polarity and bearer cannot leak
        from one clause into another.  The result remains a proposal: lexical
        semantic memory decides whether the open complement denotes a kind,
        attribute, colour, or some later-acquired relation.
        """
        chunks=tuple(self.lexicon.chunks(text))
        if len(chunks)!=1:return ()
        row=chunks[0]
        copulas=[i for i,w in enumerate(row) if w.has('cop')]
        if not copulas:return ()
        out=[]
        boundary_tags=('clause_link','conj','contrast','consequence',
                       'is_reason','is_consequence')
        for cop in copulas:
            start=max((i+1 for i,w in enumerate(row[:cop])
                       if w.has(*boundary_tags)),default=0)
            # A finite predicate before this copula owns the following
            # proposition (``meant [the item was ready]``, ``thought [the
            # shell was inside]``). Its state belongs in the content graph,
            # not as an additional document-world assertion. A relative
            # predicate instead modifies the matrix nominal, so a copula
            # following a relative clause remains local to the matrix.
            governors=[i for i,w in enumerate(row[start:cop],start)
                       if not w.has('aux','cop','modal','drop','attribute','color')
                       and (w.has('form:completed','form:ongoing','predicates',
                                  'attitude','belief','report','communication',
                                  'goal','objective','motion','travel') or
                            self.lemma(w.form) in self.lexicon.actions)]
            if governors:
                governor=governors[-1]
                relative_scope=any(w.has('relative','defining')
                                   for w in row[start:governor])
                if not relative_scope:continue
            end=next((i for i,w in enumerate(row[cop+1:],cop+1)
                      if w.has(*boundary_tags)),len(row))
            clause=row[cop+1:end]
            direct_end=next((i for i,w in enumerate(clause) if w.role()),len(clause))
            direct=tuple(w for w in clause[:direct_end]
                         if not w.has('drop','neg','negative','comma','quote',
                                      'time','time_hint','discourse'))
            if not direct:continue
            # A determiner or a noun-like terminal licenses a predicative NP.
            # Its internal words are one contiguous constituent even when the
            # lexicon has never seen either word (``a brass compass``).  Known
            # adjectival prefixes remain independently executable properties;
            # the unclassified remainder stays losslessly inside the nominal.
            indefinite=any(w.has('indefinite') for w in clause[:direct_end])
            complement_definite=any(w.has('definite')
                                    for w in clause[:direct_end])
            subject_definite=any(w.has('definite') for w in row[start:cop])
            determined=indefinite or complement_definite
            descriptor_end=0
            while (descriptor_end<len(direct) and
                   direct[descriptor_end].has('attribute','color')):
                descriptor_end+=1
            descriptors=direct[:descriptor_end]
            core=direct[descriptor_end:]
            terminal=direct[-1]
            nominal=bool(core and (determined or terminal.has(
                'person','animate','thing','place','container','food','noun_like')))
            # Prefer an acquired property category over an open token only
            # when no nominal boundary was licensed. This retains qualifiers
            # such as an unseen shade word as material event roles.
            value=(None if nominal else
                   next((w for w in direct if w.has('color','attribute')),None)
                   or next((w for w in direct
                            if not w.known and not w.inflected and not w.proper),None))
            if not nominal and value is None:continue
            _span=tuple(
                w for w in row[start:cop]
                if not w.has('time','time_hint','clause_link') and
                not w.role() and
                (not w.has('drop') or w.has('relative','defining')))
            # A finite predicate inside the span (a comma-less
            # relative clause) owns what follows it; the copular
            # subject is the nominal before that predicate.
            _pred=next((i for i,w in enumerate(_span)
                        if i and _span[i-1].has('relative','defining')
                        and not w.has('aux','cop','modal','drop')
                        and (w.has('form:completed','form:ongoing')
                             or (w.known and w.has(
                                 'verb_like','predicates','own_state',
                                 'move_item','travel','take','give',
                                 'pass','say','belief','communication',
                                 'cause','locate','identify','stable'))
                             or self.lemma(w.form) in self.lexicon.actions
                             or w.inflected)),None)
            if _pred is not None and self.lexicon.parts(_span[:_pred]):
                _span=_span[:_pred]
            subjects=self.lexicon.parts(_span)
            if not subjects:continue
            # Delimited inserts (appositives, parentheticals) inside
            # the subject span describe the anchor nominal that
            # precedes them; the copular subject is that anchor,
            # not the nearest nominal after the last delimiter.
            # A preposition-initial or temporal first segment is a
            # fronted setting, so the full-span reading stands.
            # The anchor segment precedes every delimited insert in
            # the whole pre-copula span, including inserts that a
            # conjunction inside a coordinated name would otherwise
            # cut the span after.
            _full_span=tuple(
                w for w in row[:cop]
                if not w.has('drop','time','time_hint','clause_link') and
                not w.role())
            _first_comma=next((i for i,w in enumerate(_full_span)
                               if w.has('comma')),None)
            if _first_comma is not None:
                _pre=self.lexicon.parts(_full_span[:_first_comma])
                _anchor=_pre[-1] if _pre else None
                _initial=next((w for w in _full_span[:_first_comma]
                               if not w.has('comma')),None)
                if (_anchor and not _anchor.word.has('time','time_hint')
                        and (_anchor.word.proper or _anchor.word.has(
                            'person','animate','thing','place','container',
                            'food','noun_like','placeholder','person_ref',
                            'subject_ref'))
                        and not (_initial is not None and _initial.role())):
                    subjects=_pre
            # Preserve the exact copular token which licensed this proposal.
            # A sentence may contain several surface-identical copulas, so the
            # generic head finder deliberately cannot choose one afterwards.
            # Keeping the source head here lets discourse binding replay the
            # clauses in utterance order instead of proposal/rank order.
            claim=dict(op=self.lemma(row[cop].form),
                       actor=self._surface(subjects[-1]),_source_head=cop)
            descriptor_states=[]
            if nominal:
                claim['item']=' '.join(w.form for w in core)
                if descriptors:
                    claim['item/modifier']=' '.join(w.form for w in descriptors)
                    descriptor_states=[dict(op='state',actor=claim['actor'],
                        relation='color' if w.has('color') else 'attribute',value=w.form)
                        for w in descriptors]
                if indefinite:claim['_fresh_roles']='item'
                definite_roles=[]
                if subject_definite:definite_roles.append('actor')
                if complement_definite:definite_roles.append('item')
                if definite_roles:
                    claim['_definite_roles']=' '.join(definite_roles)
            elif value.has('color'):
                claim['color']=value.form
            elif value.has('attribute'):
                claim['attribute']=value.form
            else:
                values=self.lexicon.parts(direct)
                if not values:continue
                claim['item']=self._surface(values[-1])
            if not nominal:
                modifiers=[w.form for w in direct if w is not value]
                if modifiers:
                    claim[('color' if value.has('color') else
                           'attribute' if value.has('attribute') else 'item')+
                          '/modifier']=' '.join(modifiers)
            if any(w.has('neg','negative') for w in row[cop+1:end]):
                claim['sign']=-1
            tense=('future' if any(w.has('future') for w in row[start:end]) else
                   next((tag.split(':',1)[1] for w in row[start:end] for tag in w.tags
                         if tag.startswith('tense:')),None))
            if tense:claim['_tense']=tense
            if tense=='future':claim['phase']='intended'
            if (any(w.has('aspect:perfect-participle') for w in row[start:end]) and
                    any({'aux','own_state'}<=self.tags(w.form) for w in row[start:end])):
                claim['_aspect']='perfect'
            time=next((w.form for w in row[start:cop]
                       if w.has('time','time_hint')),None)
            if time:claim['time']=time
            proper=[]
            if subjects[-1].word.proper:proper.append('actor')
            if claim.get('item') and core and core[-1].proper:proper.append('item')
            if proper:claim['_proper_roles']=' '.join(proper)
            semantic=tuple(dict(state,_source_head=cop)
                           for state in self._semantic_outputs((claim,)))
            for state in descriptor_states:
                state['_source_head']=cop
                if proper:state['_proper_roles']='actor'
                if tense:state['_tense']=tense
                if claim.get('sign')==-1:state['sign']=-1
            out.extend((claim,*semantic,*descriptor_states) if semantic else
                       (claim,*descriptor_states))
        return tuple(out)

    def _productive_event(self,text):
        """Propose a finite event from closed argument geometry.

        A child can treat an unfamiliar or category-ambiguous form as a
        probable predicate when it occurs between a complete subject nominal
        and a determiner-headed patient.  The proposal remains probabilistic;
        later selectional, causal and cross-sentence evidence can strengthen
        or reject it.  No word spelling or verb list is encoded here.
        """
        out=[]
        for chunk in self.lexicon.chunks(text):
            row=tuple(chunk)
            # Sentence-initial nominal before the first comma, when that
            # segment carries no predicate, is the matrix subject for
            # dependent segments whose only subject is an adjectival
            # fragment (``anxious to refute ...``).
            _comma=next((i for i,w in enumerate(row) if w.has('comma')),None)
            chunk_subject=''
            if _comma is not None:
                _pre=row[:_comma]
                if not any((w.known or w.inflected) and not w.has(
                        'aux','cop','modal','drop','clause_link','contrast','consequence')
                        for w in _pre):
                    _pp=self.lexicon.parts(tuple(
                        w for w in _pre if not w.has('drop','comma','quote','clause_link')))
                    if _pp:chunk_subject=self._surface(_pp[-1])
            boundaries=[-1,*[i for i,w in enumerate(row)
                              if w.has('comma','clause_link','contrast',
                                       'consequence','is_reason','is_consequence')],
                        len(row)]
            for left,right in zip(boundaries,boundaries[1:]):
                clause=row[left+1:right]
                while clause and clause[0].has('drop','comma','clause_link'):
                    clause=clause[1:]
                if len(clause)<4:continue
                determinant=next((i for i,w in enumerate(clause[2:],2)
                                  if w.has('definite','indefinite')),None)
                if determinant is None or determinant+1>=len(clause):continue
                predicate=determinant-1
                if predicate<1:continue
                head=clause[predicate]
                if head.has('drop','aux','cop','modal','clause_link') or head.role():continue
                # A predicate already licensed as an event belongs to the
                # ordinary construction beam.  This fallback is evidence for
                # a category-ambiguous/unknown form (for example an adjective
                # used transitively), not a second, lower-quality parse of a
                # known motion or transfer verb.  Productive morphology is
                # itself finite-predicate evidence: an inflected unknown such
                # as ``daxed`` is handled by the ordinary event construction,
                # whose adposition roles must not be replaced by a shallower
                # category-coercion proposal.  Coercion remains available for
                # genuinely category-ambiguous bare forms such as ``wet``.
                # Coercion is licensed only by genuine category ambiguity.
                # A known non-nominal/non-attribute predicate (``saw``) and
                # a discourse reference (``him``) already have a category;
                # treating either as an unknown event manufactures a rival
                # occurrence and destroys attachment/reference evidence.
                category_ambiguous=(not head.known or
                    head.has('attribute','color','noun_like'))
                if (not category_ambiguous or
                    head.has('subject_ref','object_ref','person_ref','poss_ref',
                             'pron_person','demonstrative','relative') or
                    head.inflected or head.has('action','verb_like','motion','travel','locate',
                            'move_item','give','pass','transfer','aspectual')):
                    continue
                _sub_span=tuple(
                    w for w in clause[:predicate]
                    if not w.has('drop','time','time_hint') and not w.role())
                # A finite matrix predicate inside the span (the
                # governor of a purpose infinitive) owns what
                # follows it; the embedded subject is the nominal
                # before it, never the matrix verb's own surface.
                _mpred=next((i for i,w in enumerate(_sub_span)
                             if i and (w.has('form:completed','form:ongoing')
                                       or (w.known and not w.has(
                                           'person','animate','thing','place',
                                           'container','food','noun_like',
                                           'person_ref','subject_ref',
                                           'object_ref')))),None)
                if _mpred is not None and self.lexicon.parts(_sub_span[:_mpred]):
                    _sub_span=_sub_span[:_mpred]
                subjects=self.lexicon.parts(_sub_span)
                patients=self.lexicon.parts(tuple(
                    w for w in clause[determinant+1:]
                    if not w.has('drop','comma','clause_link') and not w.role()))
                if not subjects or not patients:continue
                # A subject and patient must each expose nominal evidence.  A
                # bare function word followed by an adjective is not a clause.
                if not any(w.proper or w.has('person','animate','thing','place',
                           'container','food','noun_like','subject_ref','object_ref')
                           or not w.known for w in clause[:predicate]):continue
                actor=self._surface(subjects[-1]);item=self._surface(patients[-1])
                if (chunk_subject and subjects[-1].word.has('attribute','color')
                        and not subjects[-1].word.proper
                        and not subjects[-1].word.has(
                            'person','animate','thing','place','noun_like',
                            'container','food','person_ref','subject_ref')):
                    actor=chunk_subject
                if not actor or not item:continue
                claim=dict(op=self.lemma(head.form),actor=actor,item=item,
                           _surface_operator=head.form,_head_lemma=self.lemma(head.form),
                           _semantic_confidence=.72)
                if subjects[-1].word.proper:claim['_proper_roles']='actor'
                if clause[determinant].has('indefinite'):
                    claim['_fresh_roles']='item'
                else:claim['_definite_roles']='item'
                out.append(claim)
        return tuple(out)

    def _normalize_resultatives(self,text,claims):
        """Canonicalise a surface state transition before graph projection.

        A predicative attribute may be selected as the shallow lexical head
        (``the cloth became wet`` -> ``wet(actor=became)``), especially when
        the clause follows another finite event.  The learned state operator
        and attribute categories provide a complete subject/attribute frame;
        preserve that frame without naming any operator or property form.
        """
        from .grounding import resultative_transition
        claims=[dict(row) for row in claims]
        words=tuple(w for chunk in self.lexicon.chunks(text) for w in chunk)
        for pivot,operator in enumerate(words):
            if not resultative_transition(self,operator):continue
            boundary=next((i for i in range(pivot+1,len(words))
                           if words[i].has('comma','contrast','consequence') or
                           words[i].has('conj') and any(
                               x.has('cop','direct_state','stable')
                               for x in words[i+1:])),len(words))
            value_at=next((i for i in range(pivot+1,boundary)
                           if words[i].has('attribute','color') and
                           not words[i].has('drop')),None)
            if (value_at is None and
                    words[pivot].has('cop','state','equal')):
                # An unfamiliar token in the complement of a learned state
                # transition is still a probable result property.  Syntax
                # proposes the role; execution and later lexical experience
                # may refine its semantic dimension.
                value_at=next((i for i in range(pivot+1,boundary)
                               if not words[i].known and not words[i].inflected and
                               not words[i].proper and not words[i].role() and
                               not words[i].has('drop','comma','clause_link','neg',
                                                'negative','interrogative')),None)
            if value_at is None:continue
            start=max((i+1 for i,w in enumerate(words[:pivot])
                       if w.has('comma','clause_link','contrast','consequence',
                                'is_reason','is_consequence')),default=0)
            # In a finite content clause, the state bearer starts after the
            # governing predicate (``thought [the bird was tired]``).  The
            # predicate remains the content parent; it is not part of the
            # embedded subject surface.
            governor=max((i for i,w in enumerate(words[start:pivot],start)
                          if (w.known or w.inflected) and
                          not w.has('aux','cop','modal','drop','attribute','color')
                          and (w.has('attitude','belief','report','perceive','goal',
                                     'objective','predicates','motion','travel') or
                               self.lemma(w.form) in self.lexicon.actions)),default=-1)
            if governor>=start:start=governor+1
            subject_parts=self.lexicon.parts(tuple(
                w for w in words[start:pivot]
                if not w.has('drop','time','time_hint','clause_link') and
                not w.role()))
            if not subject_parts:continue
            subject=self._surface(subject_parts[-1]);value=words[value_at]
            predicate=self.lemma(operator.form);attribute=value.form
            candidates=[]
            for index,row in enumerate(claims):
                op=str(row.get('op',''))
                actor=str(row.get('actor',''))
                if (op==predicate or op==attribute or
                        actor.casefold()==operator.form.casefold() or
                        str(row.get('actor_attribute','')).casefold()==subject.casefold()):
                    candidates.append(index)
            if not candidates:continue
            # Prefer the malformed attribute-headed reading, then the native
            # state operator.  Do not replace an unrelated event in the same
            # coordinated sentence.
            target=next((i for i in candidates
                         if str(claims[i].get('op',''))==attribute),candidates[-1])
            old=claims[target]
            rebuilt={k:v for k,v in old.items() if k.startswith('_') and
                     k not in ('_alignment','_head_lemma','_shade_role')}
            for field in ('phase','sign'):
                if field in old:rebuilt[field]=old[field]
            rebuilt.update(op=predicate,actor=subject,
                           **({'color':attribute} if value.has('color') else
                              {'attribute':attribute}))
            if subject_parts[-1].word.proper:
                rebuilt['_proper_roles']='actor'
            claims[target]=rebuilt
        # Secondary result predicates (``the gate swung open``) are a normal
        # event plus a source-owned result frame.  Keep the motion/event and
        # add the state transition as a linked node; do not flatten ``open``
        # into the event's patient or let it become the actor of a rival parse.
        for pivot,head in enumerate(words[:-1]):
            if not head.has('form:completed','form:ongoing'):continue
            end=next((i for i,w in enumerate(words[pivot+1:],pivot+1)
                      if w.has('comma','clause_link','conj','contrast')),len(words))
            material=[(i,w) for i,w in enumerate(words[pivot+1:end],pivot+1)
                      if not w.has('drop','skip') and not w.role()]
            if len(material)!=1:continue
            value_at,value=material[0]
            if not value.has('attribute','color'):continue
            # A determiner licenses a nominal patient even when its head is
            # also an attribute name (``ate a peach``).  A bare secondary
            # predicate (``swung open``) has no such nominal boundary.
            if any(w.has('definite','indefinite','determiner')
                   for w in words[pivot+1:value_at]):continue
            start=max((i+1 for i,w in enumerate(words[:pivot])
                       if w.has('comma','clause_link','conj','contrast','consequence',
                                'is_reason','is_consequence')),default=0)
            subjects=self.lexicon.parts(tuple(
                w for w in words[start:pivot]
                if not w.has('drop','time','time_hint') and not w.role()))
            if not subjects:continue
            subject=self._surface(subjects[-1]);event_op=self.lemma(head.form)
            result_op=self.lemma(value.form)
            event=next((row for row in claims if row.get('op')==event_op and
                        (str(row.get('actor','')).casefold()==subject.casefold() or
                         str(row.get('item','')).casefold()==value.form.casefold())),None)
            if event is None:continue
            if str(event.get('item','')).casefold()==value.form.casefold():
                event.pop('item',None)
            event['result']=value.form
            node=event.setdefault('_semantic_node',f'result:{pivot}:event')
            # Remove an attribute-headed inversion of this same source span.
            claims=[row for row in claims if not (
                row is not event and row.get('op')==result_op and
                str(row.get('actor','')).casefold()==head.form.casefold())]
            result=dict(op=result_op,actor=subject,phase='result',
                        _semantic_node=f'result:{pivot}:state',
                        _result_parent=node,_result_surface=value.form)
            if subjects[-1].word.proper:result['_proper_roles']='actor'
            if not any(row.get('op')==result_op and
                       str(row.get('actor','')).casefold()==subject.casefold()
                       for row in claims):claims.append(result)
        return tuple(claims)

    def _productive_ellipsis(self,text):
        """Recover a coordinated predicate omitted after an auxiliary.

        Children do not learn a second meaning for ``Pia did not``.  They
        retain the active event frame and bind its open actor and polarity to
        the second conjunct.  This implements that frame operation for every
        learned predicate, rather than listing English phrases.
        """
        chunks=tuple(self.lexicon.chunks(text))
        if len(chunks)!=1:return ()
        row=chunks[0]
        link=next((i for i,w in enumerate(row) if w.has('conj','together')),None)
        if link is None:return ()
        auxiliary=next((i for i,w in enumerate(row[link+1:],link+1)
                        if w.has('aux','cop','modal')),None)
        if auxiliary is None:return ()
        # Ellipsis is licensed only when no independent lexical predicate
        # follows the auxiliary.
        if any((w.known or w.inflected) and not w.has('aux','cop','modal')
               for w in row[auxiliary+1:]):return ()
        frames=self.lexicon.parse(row[:link],carry=True)
        if not frames:return ()
        left=next((dict(c) for c in self._claims(frames[0])
                   if c.get('op') and c.get('actor')),None)
        actors=self.lexicon.parts(tuple(w for w in row[link+1:auxiliary]
                                        if not w.has('drop')))
        if left is None or not actors:return ()
        left.pop('sign',None)
        right={k:v for k,v in left.items() if not k.startswith('_')}
        right['actor']=self._surface(actors[-1])
        if any(w.has('neg','negative') for w in row[auxiliary+1:]):right['sign']=-1
        if actors[-1].word.proper:right['_proper_roles']='actor'
        return (left,right)

    def _productive_control(self,text):
        """Project controller, affected actor and embedded event.

        Prevention is represented as an event plus a prevented frame and the
        affected actor's goal.  This keeps ``did not occur`` separate from
        ``was not wanted`` and allows both content and intent questions.
        """
        memory=self.scene.lex.data.get('semantic_compositions',{}).get('prevention',{})
        if not memory:return ()
        row=tuple(w for chunk in self.lexicon.chunks(text) for w in chunk)
        pivot=next((i for i,w in enumerate(row) if w.has('prevention')),None)
        if pivot is None:return ()
        origin=next((i for i in range(pivot+1,len(row)) if row[i].role()=='origin'),None)
        if origin is None:return ()
        embedded=next((i for i in range(origin+1,len(row))
                       if row[i].known or row[i].inflected),None)
        if embedded is None:return ()
        controllers=[p for p in self.lexicon.parts(row[:pivot])
                     if p.word.proper or p.word.has('person','animate')]
        affected=list(self.lexicon.parts(row[pivot+1:origin]))
        patients=self.lexicon.parts(row[embedded+1:])
        if not controllers or not affected:return ()
        actor=self._surface(controllers[0]); participant=self._surface(affected[-1])
        operation=self.lemma(row[embedded].form)
        item=next((self._surface(p) for p in patients
                   if not p.word.has('relative','person_ref','plural_ref')),None)
        content=dict(op=operation,actor=participant,phase='prevented')
        if item:content['item']=item
        goal=dict(op=self.lemma(memory['goal_operator']),actor=participant,purpose=operation)
        if item:goal['item']=item
        return (dict(op=self.lemma(memory['operator']),actor=actor,item=participant,
                     purpose=operation),content,goal)

    def _productive_content(self,text,*,goal_control='surface'):
        """Build re-entrant matrix/content frames from learned token classes.

        This is one structural operation for aspectual and attitude
        complements.  Lexical membership and phase consequences come from the
        curriculum; the mechanism contains no verb or story-name list.
        """
        from .grounding import coordinated_nominals
        models=tuple(self.scene.lex.data.get('aspect_models',()))
        rows=[];serial=0;last_content_subject=''
        for chunk in self.lexicon.chunks(text):
            tokens_=tuple(chunk)
            if not tokens_:continue
            semantic_nodes={};parent_rows={};emitted_nodes=set()

            def frame_node(key_):
                nonlocal serial
                if key_ not in semantic_nodes:
                    semantic_nodes[key_]=f'content:{serial}:frame'
                    serial+=1
                return semantic_nodes[key_]

            def append_once(row):
                node=row.get('_semantic_node','')
                if node and node in emitted_nodes:return
                rows.append(row)
                if node:emitted_nodes.add(node)

            def surface(parts):
                return self._surface(parts[-1]) if parts else ''

            def clause_start(index):
                # First isolate the current clause.  Then exempt only a
                # conjunction that is demonstrably inside the immediately
                # pre-predicate coordinated subject.  Treating every ``and``
                # as a boundary loses a two-name subject; treating none as a
                # boundary invents an actor from ``opened the gate and said``.
                base=max((i+1 for i,w in enumerate(tokens_[:index])
                          if w.has('comma','contrast','consequence','is_reason',
                                   'is_consequence')),default=0)
                members=coordinated_nominals(tokens_,base,index)
                if members and max(span[1] for _,_,span in members)==index:
                    return base
                conjunction=max((i for i,w in enumerate(tokens_[base:index],base)
                                 if w.has('conj')),default=-1)
                return conjunction+1 if conjunction>=base else base

            def clause_end(index):
                return next((i for i,w in enumerate(tokens_[index+1:],index+1)
                             if w.has('contrast') or
                             (w.has('conj') and any(x.has('attitude','belief','report')
                                                    for x in tokens_[i+1:]))),len(tokens_))

            def fronted_aspect_boundary():
                """Return one typed adjunct governing all coordinated hosts.

                A preposed temporal nominal precedes every aspectual predicate,
                so attachment to only the first host loses a material boundary.
                License the shared edge from lexical time type plus either its
                overt relation (``at/before/after breakfast``) or a leading
                time expression (``yesterday,``).  A time-like word embedded in
                a subject nominal (``the breakfast cook``) has neither signal
                and therefore remains an ordinary nominal modifier.
                """
                hosts=[i for i,w in enumerate(tokens_)
                       if any(w.has(str(model.get('tag',''))) for model in models)]
                if not hosts:return
                first=min(hosts)
                times=[i for i,w in enumerate(tokens_[:first])
                       if w.has('time','time_hint','time_ref')]
                if not times:return
                start,end=times[0],times[-1]+1
                if any(w.has('conj','contrast') for w in tokens_[start:end]):return
                marker=(start-1 if start and tokens_[start-1].role() else None)
                leading=not any(not w.has('drop','comma') for w in tokens_[:start])
                separated=any(w.has('comma') for w in tokens_[end:first])
                if marker is None and not leading:return
                # With no overt relation, a leading scalar must be delimited
                # from the controller.  ``Yesterday, Nia began`` qualifies;
                # an undelimited time-like compound does not.
                if marker is None and not separated and start!=0:return
                material=[w.form for w in tokens_[start:end]
                          if w.has('time','time_hint','time_ref','number')]
                if not material:return
                relation=(tokens_[marker].role() if marker is not None else 'time')
                if relation not in ('before','after','time'):relation='time'
                return relation,' '.join(material)

            shared_aspect_boundary=fronted_aspect_boundary()

            # Finite complements retain their own subject and predicate
            # inside the matrix event's scoped world. Lexically known
            # attitude/report hosts are direct evidence. The more general
            # structural schema is ``finite predicate + nominal + copula``;
            # it covers newly acquired hosts such as ``X meant [Y was Z]``
            # without teaching the question side another verb list.
            matrices={i for i,w in enumerate(tokens_)
                      if w.has('attitude','belief','report')}
            for cop in (i for i,w in enumerate(tokens_) if w.has('cop')):
                start=clause_start(cop)
                governors=[i for i,w in enumerate(tokens_[start:cop],start)
                           if not w.has('aux','cop','modal','drop','attribute','color')
                           and (w.has('form:completed','form:ongoing','predicates',
                                      'attitude','belief','report','communication',
                                      'goal','objective','motion','travel') or
                                self.lemma(w.form) in self.lexicon.actions)]
                if not governors:continue
                governor=governors[-1]
                if any(w.has('relative','defining')
                       for w in tokens_[start:governor]):continue
                # A bare nominal after a participle is commonly the tail of
                # a reduced relative/apposition (``a boy named Jim was
                # hungry``), not the subject of a finite complement. For an
                # as-yet unclassified host, require an overt nominal boundary
                # or reference form; lexically acquired content hosts remain
                # licensed by their class above.
                complement_span=tokens_[governor+1:cop]
                if (governor not in matrices and not any(
                        w.has('definite','indefinite','subject_ref','object_ref',
                              'plural_ref','person_ref','demonstrative')
                        for w in complement_span)):
                    continue
                subject=self.lexicon.parts(tuple(
                    w for w in complement_span
                    if not w.has('drop','comma','clause_link') and not w.role()))
                if subject:matrices.add(governor)
            matrices=sorted(matrices)
            for matrix in matrices:
                start=clause_start(matrix);end=clause_end(matrix)
                inherited=parent_rows.get(matrix)
                actor_members=coordinated_nominals(tokens_,start,matrix)
                actors=self.lexicon.parts(tuple(w for w in tokens_[start:matrix]
                                                if not w.has('drop','comma','clause_link')))
                actor=(str(inherited.get('actor','')) if inherited else
                       ' and '.join(x[0] for x in actor_members)
                       if actor_members else surface(actors))
                if not actor:continue
                parent_node=frame_node(('matrix',matrix))
                parent=(inherited or dict(op=self.lemma(tokens_[matrix].form),actor=actor,
                                          _semantic_node=parent_node))
                if not inherited and actor_members:
                    parent['_members']=[(label,proper)
                                        for label,proper,_ in actor_members]
                if not inherited and actors and actors[-1].word.proper:
                    parent['_proper_roles']='actor'

                # A finite event complement is a child frame even when it is
                # itself another content host (believe -> want -> paint).
                # Retain that reentrancy instead of flattening the inner event
                # into roles on either matrix predicate.
                cop=next((i for i in range(matrix+1,end) if tokens_[i].has('cop')),None)
                finite=next((i for i in range(matrix+1,cop if cop is not None else end)
                             if (tokens_[i].known or tokens_[i].inflected) and
                             not tokens_[i].has('aux','cop','modal','drop','clause_link') and
                             (tokens_[i].has('attitude','belief','report','goal','objective',
                                             'aspectual','form:ongoing','form:completed',
                                             'motion','travel','predicates') or
                              self.lemma(tokens_[i].form) in self.lexicon.actions)),None)
                if finite is not None:
                    subjects=self.lexicon.parts(tuple(
                        w for w in tokens_[matrix+1:finite]
                        if not w.has('drop','comma','clause_link') and not w.role()))
                    subject=surface(subjects)
                    if subjects and subjects[-1].word.has(
                            'subject_ref','object_ref') and last_content_subject:
                        subject=last_content_subject
                    if not subject:continue
                    child_node=frame_node(('matrix',finite))
                    _mtok=tokens_[matrix]
                    _nominal_matrix=bool(actors and not (
                        actors[-1].word.proper or actors[-1].word.has(
                            'person','animate','thing','place','container',
                            'food','noun_like','person_ref','subject_ref',
                            'object_ref','collective')))
                    _scoped=(_mtok.has('attitude','belief','report','goal',
                                       'objective','form:completed',
                                       'form:ongoing')
                             or not _nominal_matrix)
                    shared=dict(actor=subject,
                                phase=('hypothetical' if _scoped else
                                       str(parent.get('phase','actual'))),
                                _semantic_node=child_node,_content_parent=parent_node,
                                _content_mode=self.lemma(tokens_[matrix].form),
                                _content_factuality='scoped',_content_owner_role='actor',
                                _content_world=parent_node,
                                _content_control=('subject' if
                                    actor.casefold()==subject.casefold() else ''))
                    child=dict(op=self.lemma(tokens_[finite].form),
                               _content_surface=' '.join(
                                   w.form for w in tokens_[finite:end]
                                   if not w.has('drop','comma','clause_link')),
                               **shared)
                    if subjects and subjects[-1].word.proper:
                        child['_proper_roles']='actor'
                    # A controlled infinitive will become a deeper content
                    # edge below.  A direct finite object remains a role of
                    # this child event (dog wanted water).
                    link=next((i for i in range(finite+1,end)
                               if tokens_[i].has('goal_link')),None)
                    if link is None:
                        marker=next((i for i in range(finite+1,end)
                                     if tokens_[i].role()),None)
                        object_end=marker if marker is not None else end
                        objects=self.lexicon.parts(tuple(
                            w for w in tokens_[finite+1:object_end]
                            if not w.role() and not w.has('drop','comma','clause_link')))
                        value=surface(objects)
                        if value:child['item']=value
                        if marker is not None:
                            complements=self.lexicon.parts(tuple(
                                w for w in tokens_[marker+1:end]
                                if not w.role() and
                                not w.has('drop','comma','clause_link')))
                            value=surface(complements)
                            if value:
                                role={'target':'to'}.get(tokens_[marker].role(),
                                                           tokens_[marker].role())
                                child[role]=value
                    else:
                        # Controlled infinitive: the child event's
                        # patient remains a role of the child
                        # (``wanted to carry a silver bell`` ->
                        # want{purpose: carry, item: bell}), mirroring
                        # the purpose shape _claims extracts from
                        # chart frames.
                        _inf=link+1
                        if (_inf<end and not tokens_[_inf].has(
                                'aux','cop','modal','drop')):
                            child['purpose']=self.lemma(tokens_[_inf].form)
                            _marker=next((i for i in range(_inf+1,end)
                                          if tokens_[i].role()),None)
                            _oend=_marker if _marker is not None else end
                            _objects=self.lexicon.parts(tuple(
                                w for w in tokens_[_inf+1:_oend]
                                if not w.role()
                                and not w.has('drop','comma','clause_link')))
                            _value=surface(_objects)
                            if _value:child['item']=_value
                    append_once(parent);append_once(child)
                    parent_rows[finite]=child
                    last_content_subject=subject
                    continue
                if not actor or cop is None:continue
                subjects=self.lexicon.parts(tuple(w for w in tokens_[matrix+1:cop]
                                                  if not w.has('drop','comma','clause_link')))
                subject=surface(subjects)
                if subjects and subjects[-1].word.has('subject_ref','object_ref') and last_content_subject:
                    subject=last_content_subject
                predicate=next((i for i in range(cop+1,end)
                                if (tokens_[i].known or tokens_[i].inflected) and
                                not tokens_[i].has('aux','cop','modal','drop') and
                                not tokens_[i].role()),None)
                marker=(next((i for i in range(cop+1,end) if tokens_[i].role()),None)
                        if predicate is None else None)
                complement_parts=(self.lexicon.parts(tokens_[marker+1:end]) if marker is not None
                                  else self.lexicon.parts(tuple(w for w in tokens_[cop+1:end]
                                      if not w.has('drop','comma','clause_link')))
                                  if predicate is None else ())
                complement=surface(complement_parts)
                if not subject or predicate is None and not complement:continue
                child_node=frame_node(('child',matrix,cop))
                _mtok=tokens_[matrix]
                _nominal_matrix=bool(actors and not (
                    actors[-1].word.proper or actors[-1].word.has(
                        'person','animate','thing','place','container',
                        'food','noun_like','person_ref','subject_ref',
                        'object_ref','collective')))
                _scoped=(_mtok.has('attitude','belief','report','goal',
                                   'objective','form:completed',
                                   'form:ongoing')
                         or not _nominal_matrix)
                shared=dict(actor=subject,
                            phase=('hypothetical' if _scoped else
                                   str(parent.get('phase','actual'))),
                            _semantic_node=child_node,
                            _content_parent=parent_node,
                            _content_mode=self.lemma(tokens_[matrix].form),
                            _content_factuality='scoped',_content_owner_role='actor',
                            _content_world=parent_node,
                            _content_control='subject' if actor.casefold()==subject.casefold() else '')
                if predicate is None:
                    relation=tokens_[marker].role() if marker is not None else 'attribute'
                    child=dict(op='state',relation=relation,value=complement,
                               _content_surface=' '.join(w.form for w in tokens_[cop+1:end]
                                   if not w.has('drop','comma','clause_link')),
                               # The semantic state is licensed by the
                               # copular source token. Preserve both its
                               # surface and direct lemma so alignment and
                               # proof replay can reconstruct the transform.
                               _surface_operator=tokens_[cop].form,
                               _head_lemma=self.lemma(tokens_[cop].form),**shared)
                    if marker is not None:
                        child['qualifier']=tokens_[marker].form
                        nominal=[w for w in tokens_[marker+1:end]
                                 if not w.has('drop','comma','clause_link') and
                                 not w.role()]
                        modifiers=[w.form for w in nominal[:-1]
                                   if w.has('attribute','color')]
                        if modifiers:child['value/modifier']=' '.join(modifiers)
                else:
                    child=dict(op=self.lemma(tokens_[predicate].form),
                               _content_surface=' '.join(w.form for w in tokens_[predicate:end]
                                   if not w.has('drop','comma','clause_link')),**shared)
                    if tokens_[predicate].has('form:ongoing'):child['_aspect']='progressive'
                    marker=next((i for i in range(predicate+1,end) if tokens_[i].role()),None)
                    if marker is not None:
                        objects=self.lexicon.parts(tokens_[marker+1:end])
                        value=surface(objects)
                        if value:child[{'target':'to'}.get(tokens_[marker].role(),tokens_[marker].role())]=value
                    else:
                        objects=self.lexicon.parts(tokens_[predicate+1:end])
                        value=surface(objects)
                        if value:child['item']=value
                append_once(parent);append_once(child);last_content_subject=subject

            # Goals and plans embed a desired event in the same re-entrant
            # content graph.  An overt nominal between the matrix predicate
            # and infinitival link is evidence for object control (``A wanted
            # B to act``); with no such nominal the matrix subject controls
            # the child.  A subject-control rival is emitted by ``_analyse``
            # below, so an unfamiliar lexical item never forces this choice.
            for matrix,word in enumerate(tokens_):
                if not word.has('goal','objective'):continue
                link=next((i for i in range(matrix+1,len(tokens_))
                           if tokens_[i].has('goal_link')),None)
                if link is None:continue
                predicate=next((i for i in range(link+1,len(tokens_))
                                if (tokens_[i].known or tokens_[i].inflected or
                                    i==link+1 and not tokens_[i].proper) and
                                not tokens_[i].has('aux','cop','modal','drop') and
                                not tokens_[i].role()),None)
                if predicate is None:continue
                start=clause_start(matrix)
                inherited=parent_rows.get(matrix)
                actors=self.lexicon.parts(tuple(w for w in tokens_[start:matrix]
                                                if not w.has('drop','comma','clause_link')
                                                and not w.role()))
                actor=str(inherited.get('actor','')) if inherited else surface(actors)
                if not actor:continue
                intervening=self.lexicon.parts(tuple(
                    w for w in tokens_[matrix+1:link]
                    if not w.has('drop','comma','clause_link') and not w.role()))
                embedded_actor=(surface(intervening)
                                if intervening and goal_control=='surface' else actor)
                end=next((i for i,w in enumerate(tokens_[predicate+1:],predicate+1)
                          if w.has('comma','contrast') or w.has('conj')),len(tokens_))
                marker=next((i for i in range(predicate+1,end)
                             if tokens_[i].role()),None)
                object_end=marker if marker is not None else end
                patients=self.lexicon.parts(tuple(w for w in tokens_[predicate+1:object_end]
                                                  if not w.role() and
                                                  not w.has('drop','comma','clause_link')))
                parent_node=frame_node(('matrix',matrix))
                child_node=frame_node(('goal-child',matrix,predicate))
                parent=(inherited or dict(op=self.lemma(word.form),actor=actor,
                                          _semantic_node=parent_node))
                if not inherited and actors and actors[-1].word.proper:
                    parent['_proper_roles']='actor'
                child=dict(op=self.lemma(tokens_[predicate].form),actor=embedded_actor,
                           phase='intended',_semantic_node=child_node,
                           _content_parent=parent_node,
                           _content_mode=self.lemma(word.form),
                           _content_factuality='nonactual',_content_owner_role='actor',
                           _content_world=parent_node,
                           _content_control=('object' if embedded_actor!=actor else 'subject'),
                           _content_temporal='desired',
                           _content_surface=' '.join(w.form for w in tokens_[predicate:end]
                               if not w.has('drop','comma','clause_link')))
                if (intervening and goal_control=='surface' and
                        intervening[-1].word.proper):
                    child['_proper_roles']='actor'
                if patients:child['item']=surface(patients)
                if marker is not None:
                    complements=self.lexicon.parts(tuple(
                        w for w in tokens_[marker+1:end]
                        if not w.role() and not w.has('drop','comma','clause_link')))
                    value=surface(complements)
                    if value:
                        role={'target':'to'}.get(tokens_[marker].role(),
                                                   tokens_[marker].role())
                        child[role]=value
                append_once(parent);append_once(child)

            # Aspectual control shares the matrix subject with an embedded
            # event.  The learned event class supplies onset/completion, while
            # morphology supplies the embedded predicate candidate.
            aspect_actors={}
            for matrix,word in enumerate(tokens_):
                model=next((row for row in models if word.has(str(row.get('tag','')))),None)
                if model is None:continue
                start=clause_start(matrix)
                inherited=parent_rows.get(matrix)
                actors=self.lexicon.parts(tuple(w for w in tokens_[start:matrix]
                                                if not w.has('drop','comma','clause_link')
                                                and not w.role()))
                actor=str(inherited.get('actor','')) if inherited else surface(actors)
                # In coordinated control (``Lami stopped heating and began
                # shaping``) the second host has no repeated subject. The
                # conjunction creates a new clause start, but the two hosts
                # share the controller unless an overt nominal replaces it.
                # Inherit only inside this token chunk and across the immediate
                # coordination, so later sentences remain independent.
                if (not actor and start==matrix and matrix and
                        tokens_[matrix-1].has('conj','together') and aspect_actors):
                    previous=max(aspect_actors)
                    if not any(w.has('comma','contrast','consequence')
                               for w in tokens_[previous+1:matrix]):
                        actor=aspect_actors[previous]
                if not actor:continue
                aspect_actors[matrix]=actor
                ongoing_suffixes=tuple(self.lexicon.data.get(
                    'suffixes',{}).get('ongoing',()))
                def ongoing_candidate(token):
                    return (token.has('form:ongoing') or token.inflected and
                            any(token.form.casefold().endswith(suffix)
                                for suffix in ongoing_suffixes))
                predicate=next((i for i in range(matrix+1,len(tokens_))
                                if (ongoing_candidate(tokens_[i]) or
                                    ((tokens_[i].known or tokens_[i].inflected or
                                      not tokens_[i].proper) and
                                     i>matrix and tokens_[i-1].has('goal_link'))) and
                                not tokens_[i].has('aux','cop','modal')),None)
                if predicate is None:continue
                end=next((i for i,w in enumerate(tokens_[predicate+1:],predicate+1)
                          if w.has('comma','contrast') or w.has('conj')),len(tokens_))
                marker=next((i for i in range(predicate+1,end)
                             if tokens_[i].role()),None)
                object_end=marker if marker is not None else end
                patients=self.lexicon.parts(tuple(w for w in tokens_[predicate+1:object_end]
                                                  if not w.role() and
                                                  not w.has('drop','comma','clause_link')))
                parent_node=frame_node(('matrix',matrix))
                child_node=frame_node(('aspect-child',matrix,predicate))
                parent=(inherited or dict(op=self.lemma(word.form),actor=actor,
                                          _semantic_node=parent_node))
                if not inherited and actors and actors[-1].word.proper:
                    parent['_proper_roles']='actor'
                meanings=self.probable_operator_meanings(tokens_[predicate].form)
                predicate_op,predicate_confidence=meanings[0]
                child=dict(op=predicate_op,actor=actor,
                           phase=str(model.get('phase','ongoing')),
                           _semantic_node=child_node,_content_parent=parent_node,
                           _content_mode=self.lemma(word.form),
                           _content_factuality=str(model.get('factuality','unresolved')),
                           _content_owner_role='actor',_content_world=parent_node,
                           _content_control='subject',
                           _content_temporal=str(model.get('relation','')),
                           _content_surface=' '.join(w.form for w in tokens_[predicate:end]
                               if not w.has('drop','comma','clause_link')),
                           _aspect_phase=str(model.get('relation','')),
                           _semantic_confidence=predicate_confidence,
                           _operator_distribution=meanings,
                           _surface_operator=tokens_[predicate].form,
                           _head_lemma=predicate_op)
                if ongoing_candidate(tokens_[predicate]):child['_aspect']='progressive'
                if patients:child['item']=surface(patients)
                if shared_aspect_boundary:
                    role,value=shared_aspect_boundary
                    parent.setdefault(role,value)
                    child.setdefault(role,value)
                if marker is not None:
                    material=tuple(w for w in tokens_[marker+1:end]
                                   if not w.role() and
                                   not w.has('drop','comma','clause_link'))
                    complements=self.lexicon.parts(material)
                    value=surface(complements)
                    # Nominal parsing deliberately excludes bare temporal
                    # expressions from ordinary entities. A role complement
                    # is different: ``before lunch`` and ``after breakfast``
                    # are complete temporal fillers even when no NP object is
                    # produced. Preserve that typed scalar.
                    if (not value and material and all(
                            w.has('time','time_hint','number') or not w.known
                            for w in material)):
                        value=' '.join(w.form for w in material)
                    if value:
                        role={'target':'to'}.get(tokens_[marker].role(),
                                                   tokens_[marker].role())
                        child[role]=value
                        # The adjunct constrains the aspectual boundary and its
                        # content event. Keeping it on both re-entrant frames
                        # lets an inverse query address the onset directly.
                        if role in ('before','after','time'):
                            parent[role]=value
                append_once(parent);append_once(child)
        return tuple(rows)

    def _productive_ordinals(self,text):
        """Reconstruct repeated copular ranking as parallel state nodes."""
        out=[]
        for chunk in self.lexicon.chunks(text):
            row=tuple(chunk);copulas=[i for i,w in enumerate(row) if w.has('cop')]
            if len(copulas)<2:continue
            for cop in copulas:
                start=max((i for i,w in enumerate(row[:cop])
                           if w.has('comma','conj','clause_link')),default=-1)+1
                stop=next((i for i,w in enumerate(row[cop+1:],cop+1)
                           if w.has('comma','conj','clause_link')),len(row))
                ordinal=next((w for w in row[cop+1:stop] if w.has('ordinal')),None)
                subjects=self.lexicon.parts(tuple(w for w in row[start:cop]
                                                  if not w.has('drop','comma','clause_link')))
                if ordinal is None or not subjects:continue
                actor=self._surface(subjects[-1])
                claim=dict(op='state',actor=actor,relation='ordinal',value=ordinal.form)
                if subjects[-1].word.proper:claim['_proper_roles']='actor'
                out.append(claim)
        return tuple(out) if len(out)>=2 else ()

    def _join_productive_graph(self,claims,reconstruction):
        """Replace reconstructed nodes while retaining the surrounding world.

        Productive content is a subgraph, not a rival reading of the entire
        sentence.  Joining it to a base proposal preserves matrix events and
        discourse anchors outside that subgraph (for example the event on the
        other side of a causal marker).  Nodes whose predicates are rebuilt
        are replaced rather than duplicated; wrappers whose sole purpose is a
        rebuilt child are superseded as well.
        """
        # A productive child may have a newly inferred semantic address while
        # the shallow chart still carries its surface spelling (``polishing``
        # versus ``polish``).  Those are two hypotheses about one token span,
        # not two events.  Match each rebuilt node once by any of its retained
        # lexical addresses so the richer graph replaces the shallow node
        # without deleting unrelated clauses.
        nodes=[]
        for row in reconstruction:
            nodes.append({str(value) for value in
                          (row.get('op',''),row.get('_surface_operator',''),
                           row.get('_head_lemma','')) if value})
        consumed=set()
        retained=[]
        for row in claims:
            op=str(row.get('op',''))
            # A state reconstruction and its eventive lexical reading are
            # rival analyses of the same subordinate material, not two facts
            # to conjoin.  ``was broken`` may denote a copular state or a
            # passive event; joining the matrix clause must preserve those as
            # separate worlds.  Participant overlap prevents a coincidental
            # same-word event elsewhere in the utterance from being removed.
            alternate=next((i for i,node in enumerate(reconstruction)
                if (node.get('op')=='state'
                    or self.has(str(node.get('op','')),'cop')) and
                   self.lemma(str(node.get('value') or
                                  node.get('attribute') or ''))==op and
                   str(node.get('actor','')) in
                   {str(row.get('actor','')),str(row.get('item',''))}),None)
            if alternate is not None:
                consumed.add((alternate,op))
                continue
            match=next((i for i,addresses in enumerate(nodes)
                        if (i,op) not in consumed and op in addresses),None)
            if match is not None:
                # One reconstructed node can subsume a shallow lexical
                # wrapper and its semantic projection (``be`` + ``state``),
                # or a surface and canonical predicate (``painting`` +
                # ``paint``). Consume each address once, not the entire node
                # after the first match.
                consumed.add((match,op))
                # A reconstruction whose actor is only an adjectival
                # fragment (``anxious to refute``) must not erase a frame
                # claim whose actor is an overt nominal (``the Crow ...
                # set up a loud caw``): retain both here and let the
                # bounded-occurrence ranking prefer the nominal actor.
                def _nominal_actor(surface):
                    words=str(surface or '').casefold().split()
                    if not words:return False
                    w=self.lexicon.word(words[-1])
                    return bool(w.proper or w.has(
                        'person','animate','thing','place','noun_like',
                        'container','food','person_ref','subject_ref',
                        'plural_ref','object_ref'))
                if (_nominal_actor(row.get('actor',''))
                        and not _nominal_actor(reconstruction[match].get('actor',''))):
                    retained.append(row)
                continue
            if any(str(row.get('purpose','')) in addresses for addresses in nodes):continue
            retained.append(row)
        return tuple((*retained,*reconstruction))

    def _bounded_occurrences(self,text,claims):
        """Keep at most the source-supported number of each event address.

        Productive reconstruction and a shallow chart may both describe the
        same lexical occurrence.  They are supporting analyses, not two world
        events.  Prefer the re-entrant semantic node, while retaining repeated
        predicates when the source actually repeats them.
        """
        words=tuple(w for chunk in self.lexicon.chunks(text) for w in chunk)
        available={}
        for word in words:
            op=self.lemma(word.form)
            available[op]=available.get(op,0)+1
        grouped={}
        for index,row in enumerate(claims):
            if row.get('op')=='state':continue
            grouped.setdefault(str(row.get('op','')) ,[]).append((index,row))
        drop=set()
        for op,rows in grouped.items():
            limit=available.get(op,0)
            if not limit or len(rows)<=limit:continue
            def _nominal_actor(surface):
                words=str(surface or '').casefold().split()
                if not words:return False
                w=self.lexicon.word(words[-1])
                return bool(w.proper or w.has(
                    'person','animate','thing','place','noun_like',
                    'container','food','person_ref','subject_ref',
                    'plural_ref','object_ref'))
            ranked=sorted(rows,key=lambda pair:(
                _nominal_actor(pair[1].get('actor','')),
                bool(pair[1].get('_semantic_node')),
                bool(pair[1].get('_result_parent')),
                bool(pair[1].get('_alignment')),
                len([k for k in pair[1] if not k.startswith('_')]),
                bool(pair[1].get('_proper_roles'))),reverse=True)
            drop.update(index for index,_ in ranked[limit:])
        return tuple(row for index,row in enumerate(claims) if index not in drop)

    def statements(self,text,limit=8):
        # Sentence proposals have no document identities. Reuse only the
        # source analysis, never the discourse bindings or state execution.
        key=(text,limit)
        if key not in self._syntax_cache:
            if len(self._syntax_cache)>=512:self._syntax_cache.pop(next(iter(self._syntax_cache)))
            self._syntax_cache[key]=self._analyse(text,limit)
        return deepcopy(self._syntax_cache[key])

    def _analyse(self,text,limit=8):
        """Return a beam of correlated executable interpretations.

        No local winner is promoted merely because it was generated first.
        A proposal contains the complete clause sequence so its probability is
        applied once, rather than independently to every entailed claim.
        """
        pieces=[]
        subject_by_first={}
        for chunk in self.lexicon.chunks(text):
            _pieces_before=len(pieces)
            # Fronted settings do not own the actor of a later rhetorical
            # clause ("round the corner, whom should he meet ...").  The
            # punctuation and modality cues are both learned categories.
            comma=next((i for i,w in enumerate(chunk) if w.has('comma')),None)
            tail=chunk[comma+1:] if comma is not None else ()
            nominal_prefix=bool(comma is not None and any(
                w.proper or w.has('person','animate','thing','placeholder',
                                  'person_ref','plural_ref') for w in chunk[:comma]))
            modal_tail=bool(len(tail)>1 and tail[1].has('modal'))
            if (tail and any(w.has('interrogative') for w in tail[:2]) and
                    (not nominal_prefix or modal_tail)):
                chunk=tail
            # Sentence-initial nominal before the first comma, when that
            # segment carries no predicate of its own, is the matrix
            # subject later subjectless pieces inherit (appositives
            # between commas must not displace it).
            _pre=chunk[:comma] if comma is not None else ()
            chunk_subject=''
            if comma is not None and not any(
                    (w.known or w.inflected) and not w.has('aux','cop','modal','drop',
                                                            'clause_link','contrast','consequence')
                    for w in _pre):
                _pre_parts=self.lexicon.parts(tuple(
                    w for w in _pre if not w.has('drop','comma','quote','clause_link')))
                if _pre_parts:chunk_subject=self._surface(_pre_parts[-1])
            if sum(1 for w in chunk if w.has('quote'))>=4:
                # Sandwich dialogue ("How handsome is the Crow," he
                # exclaimed, "in the beauty ...") must not merge into one
                # token stream where the speech verb governs the quoted
                # nominals.  A single trailing quoted span keeps the
                # existing attribution machinery.  Attribution segments
                # parse normally; quoted segments parse as content pieces.
                segments=[];current=[];inside=False
                for w in chunk:
                    if w.has('quote'):
                        segments.append((tuple(current),inside));current=[];inside=not inside
                    else:current.append(w)
                segments.append((tuple(current),inside))
                for seg,quoted in segments:
                    seg=tuple(w for w in seg if not w.has('comma'))
                    if not seg:continue
                    if quoted:
                        pieces.append((seg,'content',None))
                    else:
                        pieces.extend(tuple(relative_clauses(self.scene,seg)) or ((seg,'',None),))
                for _piece,_,_ in pieces[_pieces_before:]:
                    if chunk_subject and _piece:
                        subject_by_first[id(_piece[0])]=chunk_subject
                continue
            pieces.extend(tuple(relative_clauses(self.scene,chunk)) or ((chunk,'',None),))
            for _piece,_,_ in pieces[_pieces_before:]:
                if chunk_subject and _piece:
                    subject_by_first[id(_piece[0])]=chunk_subject
        refined=[]
        for piece,link,anchor in pieces:
            if (piece and piece[0].role()=='purpose' and
                    any(w.has('cop') for w in piece[1:])):
                piece=piece[1:]
            comma=next((i for i,w in enumerate(piece) if w.has('comma')),None)
            if (comma and any(w.has('subject_ref','person_ref') for w in piece[:comma]) and
                    any(w.known and not w.has('aux','cop','modal') for w in piece[:comma]) and
                    any(w.has('modal') for w in piece[comma+1:])):
                refined.extend(((piece[:comma],link,anchor),
                                (piece[comma+1:],'contrast',None)))
                continue
            copulas=[i for i,w in enumerate(piece) if w.has('cop')]
            if (len(copulas)==2 and copulas[0]>0 and
                    any(w.role() in ('target','location','purpose')
                        for w in piece[copulas[0]+1:copulas[1]])):
                # Comparative copular parallelism shares its first nominal:
                # ``what is X to A is Y to B``.  Generate both propositions
                # instead of allowing the latter predicate to become another
                # role on the former.
                subject=piece[:copulas[0]]
                refined.extend(((piece[:copulas[1]],link,anchor),
                                ((*subject,*piece[copulas[1]:]),'parallel',anchor)))
                continue
            # Attitude/report predicates take a complete proposition as
            # content.  Preserve both the attitude event and the embedded
            # situation rather than flattening their participants together.
            embedded=next((i for i in range(1,len(piece)-1)
                           if piece[i].has('subject_ref','object_ref') and
                           piece[i+1].has('cop') and any(
                               w.has('attitude','belief','report','communication')
                               for w in piece[:i])),None)
            if embedded is not None:
                refined.extend(((piece[:embedded],link,anchor),
                                (piece[embedded:],'content',None)))
                continue
            # Resultative matrix wrappers often introduce their actual event
            # with a learned defining link (``all that happened was that X``).
            content=next((i for i in range(1,len(piece)-2)
                          if piece[i].has('defining','relative') and
                          piece[i+1].has('subject_ref','person_ref') and
                          any(w.known and not w.has('aux','cop')
                              for w in piece[i+2:])),None)
            if content is not None:
                refined.extend(((piece[:content],link,anchor),
                                (piece[content+1:],'content',None)))
                continue
            boundary=next((i for i in range(1,len(piece)-1)
                           if piece[i].has('subject_ref','person_ref') and
                           (piece[i+1].has('modal') or
                            piece[i].has('first_person') and any(
                                w.has('person_ref') for w in piece[i+1:])) and
                           any(w.known and not w.has('aux','cop','modal')
                               for w in piece[:i])),None)
            if boundary is not None:
                refined.extend(((piece[:boundary],link,anchor),(piece[boundary:],'content',None)))
                continue
            purpose=next((i for i in range(1,len(piece)-1)
                          if piece[i].has('goal_link') and piece[i+1].known and
                          not self.lexicon.noun(piece[i+1]) and
                          not piece[i-1].has('aux','modal') and
                          self.lexicon.roots(piece[:i],carry=True)),None)
            if purpose is not None:
                refined.extend(((piece[:purpose],link,anchor),(piece[purpose+1:],'purpose',None)))
            else:refined.append((piece,link,anchor))
        pieces=refined
        subjectless_actions=set()
        for piece,_,_ in pieces:
            for frame in self.lexicon.parse(piece,carry=True):
                if (not frame.values('subject') and frame.head.has(
                        'motion','action','verb_like','predicates','remain','stable')):
                    subjectless_actions.add(self.lemma(frame.head.form))
        beam=[((),'',0.,())]
        _pending_purpose=None;_prev_piece=None
        for piece,link,_ in pieces:
            # An adjectival infinitive adjunct piece ("anxious to
            # refute ...") with no finite predicate before its goal
            # link attaches as the purpose of the next same-actor
            # claim instead of standing as an unrelated event.
            _adjunct_op=None
            if link=='purpose' and piece and _prev_piece is not None:
                # A split purpose piece whose prefix carried no
                # finite predicate ("thinking" + to-seize) is an
                # adjunct: its head attaches to the next claim.
                if not any(((w.known or w.inflected) and w.has(
                        'form:completed','tense:past','verb_like',
                        'predicates','motion','travel')
                        and not w.has('aux','cop','modal','form:ongoing'))
                        or w.has('own_state')
                        for w in _prev_piece):
                    _adjunct_op=self.lemma(piece[0].form)
            _goal_at=next((i for i,w in enumerate(piece)
                           if w.has('goal_link')),None)
            if _goal_at is not None and link!='purpose':
                _head=next((w for w in piece[_goal_at+1:]
                            if not w.has('aux','cop','modal','drop',
                                         'definite','indefinite',
                                         'interrogative')
                            and not self.lexicon.noun(w)),None)
                _finite_before=any(
                    (w.known or w.inflected) and w.has(
                        'form:completed','tense:past','verb_like',
                        'predicates','motion','travel')
                    and not w.has('aux','cop','modal','form:ongoing')
                    for w in piece[:_goal_at])
                if _head is not None and not _finite_before:
                    _adjunct_op=self.lemma(_head.form)
            expanded=[]
            for claims,carry,score,signatures in beam:
                frames=self.lexicon.parse(piece,carry=bool(carry))
                if not frames:
                    expanded.append((claims,carry,score-1.25,signatures+(("gap",),)))
                    continue
                for frame in frames[:max(3,limit)]:
                    local=[]; next_carry=carry
                    # A fronted setting or reduced subordinate clause does
                    # not steal discourse focus from the matrix actor.  It may
                    # still contribute its own event hypothesis.
                    dependent=bool(piece and (piece[0].role() or
                        (piece[0].has('clause_link') and not
                         piece[0].has('contrast','together','discourse','sequence',
                                      'is_consequence','result')) or
                        (piece[0].inflected and len(piece)>1 and
                         piece[1].has('goal_link','to','origin','prep:origin','prep:target'))))
                    for claim in self._claims(frame):
                        claim=dict(claim)
                        if (next_carry and frame.head.has('communication','say','attribution') and
                                piece and self.lexicon.skip(piece[0])):
                            try:head_at=next(i for i,w in enumerate(piece) if w is frame.head)
                            except StopIteration:head_at=0
                            stop=next((i for i,w in enumerate(piece[head_at+1:],head_at+1)
                                       if w.has('quote','comma')),len(piece))
                            recipients=self.lexicon.parts(piece[head_at+1:stop])
                            claim['actor']=next_carry
                            if recipients:claim['item']=self._surface(recipients[0])
                        if 'actor' not in claim:
                            # A subjectless piece inherits the sentence's
                            # matrix subject when the carried actor is only
                            # an adjectival fragment of an appositive
                            # (``anxious to refute``); otherwise ordinary
                            # discourse carry applies.
                            matrix_subject=next((subject_by_first[id(t)]
                                                 for t in piece
                                                 if id(t) in subject_by_first),'')
                            carry_word=None
                            if next_carry:
                                _hw=str(next_carry).casefold().split()
                                if _hw:carry_word=self.lexicon.word(_hw[-1])
                            if (matrix_subject and carry_word is not None
                                    and carry_word.has('attribute','color')
                                    and not carry_word.proper
                                    and not carry_word.has(
                                        'person','animate','thing','place',
                                        'noun_like','container','food',
                                        'person_ref','subject_ref')):
                                claim['actor']=matrix_subject
                            elif next_carry:claim['actor']=next_carry
                        elif claim.get('actor') and piece:
                            # An explicit but purely adjectival subject
                            # fragment (``anxious to refute``) is not a
                            # referent: the dependent piece inherits the
                            # sentence matrix subject instead.
                            _hw=str(claim['actor']).casefold().split()
                            _aw=self.lexicon.word(_hw[-1]) if _hw else None
                            _matrix=next((subject_by_first[id(t)]
                                          for t in piece
                                          if id(t) in subject_by_first),'')
                            if (_matrix and _aw is not None
                                    and _aw.has('attribute','color')
                                    and not _aw.proper
                                    and not _aw.has(
                                        'person','animate','thing','place',
                                        'noun_like','container','food',
                                        'person_ref','subject_ref')):
                                claim['actor']=_matrix
                        if claim.get('actor') and not dependent:next_carry=claim['actor']
                        if (_pending_purpose
                                and claim.get('op')!=_pending_purpose[0]
                                and 'purpose' not in claim):
                            # A subjectless adjunct shares the matrix
                            # subject by construction; sequence, not the
                            # (possibly garbled) carried actor surface,
                            # licenses the attachment.
                            claim['purpose']=_pending_purpose[0]
                        if claim.get('op') and len(claim)>1:local.append(claim)
                        if link=='purpose' and claim.get('op'):
                            wrapper=self.scene.lex.data.get('semantic_compositions',{}).get(
                                'purpose_wrapper',{})
                            host=claims[-1].get('op') if claims else ''
                            claim['phase']='actual' if host in wrapper.get('actualizers',()) else 'attempted'
                            if wrapper and claim.get('actor'):
                                attempt=dict(op=self.lemma(wrapper['operator']),actor=claim['actor'],
                                             purpose=claim['op'])
                                if claim.get('item'):attempt['item']=claim['item']
                                local.append(attempt)
                        purpose=claim.get('purpose'); endpoint=claim.get('to')
                        if purpose and endpoint and self.lexicon.word(str(purpose)).known:
                            local.append(dict(op=self.lemma(purpose),item=endpoint,_same_actor=True))
                    structural=self._score(frame,carry)
                    # An incomplete candidate is retained but cannot outrank a
                    # complete executable frame merely through lexical prior.
                    if not local:structural-=1.
                    expanded.append((claims+tuple(local),next_carry,score+structural,
                                     signatures+(self._signature(frame),)))
            _pending_purpose=None
            if _adjunct_op:
                for _claims,_carry,_score,_sigs in expanded:
                    _adj=next((c for c in _claims
                               if c.get('op')==_adjunct_op
                               and c.get('actor')),None)
                    if _adj is None and _claims:
                        # The adjunct claim may only appear via a
                        # later productive reconstruction; the piece's
                        # last built claim still carries its actor.
                        _adj=_claims[-1] if _claims[-1].get('actor') else None
                    if _adj:
                        _pending_purpose=(_adjunct_op,_adj['actor']);break
            _prev_piece=piece
            distinct={}
            for row in sorted(expanded,key=lambda x:-x[2]):
                key=json.dumps(row[0],sort_keys=True,separators=(',',':'))
                distinct.setdefault(key,row)
            beam=list(distinct.values())[:limit]
        productive=self._productive_perception(text)
        if productive:
            peak=max((row[2] for row in beam),default=0.)
            signature=tuple((x['op'],tuple(k for k in x if k not in ('op','phase')),'')
                            for x in productive)
            beam.append((productive,productive[-1].get('actor',''),peak+4.,signature))
        for reconstruction,bonus in ((self._productive_state(text),4.5),
                                     (self._productive_event(text),3.5),
                                     (self._productive_ellipsis(text),5.0)):
            if not reconstruction:continue
            signature=tuple((x['op'],tuple(k for k in x if k not in ('op','phase')),'')
                            for x in reconstruction)
            # Clause-local reconstructions are components of the same
            # utterance.  Join them to every live world instead of forcing a
            # choice between, for example, an aspectual first clause and the
            # copular state after ``but``.  A component is a standalone world
            # only when no compatible base world exists.  Otherwise asserting
            # it both alone and joined duplicates discourse entities and
            # mistakes missing-clause evidence for a complete rival reading.
            # The source tokens and partial graph remain accounted for, and
            # every compatible joined world retains its own probability.
            joined=[]
            for claims,carry,score,_ in tuple(beam):
                merged=self._join_productive_graph(claims,reconstruction)
                if merged==claims:continue
                merged_signature=tuple((x['op'],tuple(k for k in x
                    if k not in ('op','phase')),'') for x in merged)
                joined.append((merged,reconstruction[-1].get('actor',carry),
                               score+bonus,merged_signature))
            if joined:
                beam.extend(joined)
            else:
                peak=max((row[2] for row in beam),default=0.)
                beam.append((reconstruction,reconstruction[-1].get('actor',''),
                             peak+bonus,signature))
            beam=sorted(beam,key=lambda row:-row[2])[:limit]
        reconstruction=self._productive_content(text)
        content_worlds=[]
        if reconstruction:
            content_worlds.append((reconstruction,6.0))
            subject_control=self._productive_content(text,goal_control='subject')
            if subject_control!=reconstruction:
                # Surface object control is the stronger constructional cue,
                # but lexical learning or later executable events may revise
                # it.  Keep that rival in the same probabilistic beam.
                content_worlds.append((subject_control,5.25))
        if content_worlds:
            # Every retained base world gets the same structural repair.  Its
            # prior relative likelihood survives; the reconstruction is not a
            # hidden strict-parse switch and never deletes unrelated clauses.
            prior=tuple(beam)
            for content,bonus in content_worlds:
                for claims,carry,score,_ in prior:
                    merged=self._join_productive_graph(claims,content)
                    signature=tuple((x['op'],tuple(k for k in x
                                      if k not in ('op','phase')),'') for x in merged)
                    beam.append((merged,content[-1].get('actor',carry),
                                 score+bonus,signature))
        reconstruction=self._productive_ordinals(text)
        if reconstruction:
            peak=max((row[2] for row in beam),default=0.)
            signature=tuple((x['op'],tuple(k for k in x if k not in ('op','phase')),'')
                            for x in reconstruction)
            beam.append((reconstruction,reconstruction[-1].get('actor',''),
                         peak+6.0,signature))
        # Reconstruct a reported request as a relation between speaker,
        # addressee and imperative content.  The inference is licensed by a
        # learned communication event plus first/second-person deictics and a
        # subjectless action inside the same quoted episode.  No particular
        # request verb or story phrase is built into the mechanism.
        composed=[]
        tokens_in_text=tuple(w for chunk in self.lexicon.chunks(text) for w in chunk)
        has_first=any(w.has('first_person') for w in tokens_in_text)
        has_second=any(w.has('person_ref','subject_ref') and w.form.casefold() not in
                       {'i','we','us'} for w in tokens_in_text)
        request_memory=self.scene.lex.data.get('semantic_compositions',{}).get(
            'reported_request',{})
        control=self._productive_control(text)
        quote_positions=[i for i,w in enumerate(tokens_in_text) if w.has('quote')]
        # Quoted content and its attribution are two simultaneous semantic
        # frames.  A strong parse of the words inside the quotation must not
        # erase the speaker/addressee frame outside it.  Reconstruct that
        # outer frame independently, using the same learned parser and
        # communication category as ordinary prose.
        outer_report=None
        if quote_positions:
            prefix=tuple(w for w in tokens_in_text[:quote_positions[0]]
                         if not w.has('comma','quote'))
            for frame in self.lexicon.parse(prefix,carry=True):
                candidate=next((dict(c) for c in self._claims(frame)
                                if c.get('actor') and self.lexicon.word(
                                    str(c.get('op',''))).has(
                                        'communication','say','report','attribution')),None)
                if candidate:
                    outer_report=candidate
                    break
        vocative=''
        if len(quote_positions)>=2:
            inside=tokens_in_text[quote_positions[0]+1:quote_positions[1]]
            pause=next((i for i,w in enumerate(inside) if w.has('comma')),len(inside))
            names=[w.form for w in inside[:pause]
                   if w.has('person','animate') and not self.lexicon.skip(w)]
            if names:vocative=' '.join(names)
        exclamative=None
        description_memory=self.scene.lex.data.get('semantic_compositions',{}).get(
            'exclamative_description',{})
        lexical=tuple(w for w in tokens_in_text if not w.has('quote','comma'))
        if (description_memory and lexical and lexical[0].has('interrogative') and
                any(w.has('indefinite','example') for w in lexical[1:3])):
            bearer=next((w for w in reversed(lexical)
                         if w.proper or w.has('person','animate','thing')),None)
            quality=next((w for w in lexical[1:]
                          if w.has('attribute','color') and not self.lexicon.skip(w)),None)
            if bearer and quality is None:
                index=lexical.index(bearer)
                quality=next((w for w in reversed(lexical[1:index])
                              if not self.lexicon.skip(w) and
                              not w.has('interrogative')),None)
            if bearer and quality:
                exclamative=dict(op=self.lemma(description_memory['operator']),
                                 actor=bearer.form,item=quality.form)
        relative_content=None
        relative=next((i for i,w in enumerate(tokens_in_text) if w.has('relative') and
                       any(x.has('first_person') for x in tokens_in_text[i+1:])),None)
        if relative is not None:
            actor_token=next((w for w in tokens_in_text[relative+1:] if w.has('first_person')),None)
            predicate=next((w for w in tokens_in_text[relative+1:]
                            if w.has('remain','predicates','motion') and not w.has('cop')),None)
            antecedent=next((w for w in reversed(tokens_in_text[:relative])
                             if w.proper or w.has('person_ref','animate','person')),None)
            if actor_token and predicate and antecedent:
                relative_content=dict(op=self.lemma(predicate.form),actor=actor_token.form,
                                      item=antecedent.form)
        for claims,carry,score,signatures in beam:
            claims=list(claims)
            if control:claims.extend(control)
            if exclamative:claims.append(exclamative)
            if (outer_report and not any(
                    x.get('op')==outer_report.get('op') and
                    x.get('actor')==outer_report.get('actor') and
                    x.get('item')==outer_report.get('item') for x in claims)):
                claims.append(dict(outer_report))
            report=next((x for x in claims if self.lexicon.word(str(x.get('op',''))).has(
                         'communication','say','report','attribution') and x.get('actor')),None)
            imperative=next((x for x in claims if x.get('op') in subjectless_actions),None)
            if (report and report.get('item') and
                    any(w.has('interrogative') for w in tokens_in_text)):
                claims.append(dict(op=report['op'],actor=report['actor'],
                                   to=report['item'],item='question'))
            if request_memory and report and imperative and has_first and has_second:
                addressee=vocative or next((x.get('item') for x in claims
                                            if x.get('actor') and self.has(str(x.get('actor')),'first_person') and x.get('item')),None)
                request_op=self.lemma(request_memory['operator'])
                request=dict(op=request_op,actor=report['actor'],item=imperative['op'])
                if addressee:request['to']=addressee
                claims.append(request)
                signatures=signatures+((request_op,('actor','item','to'),''),)
                score+=.15
            if relative_content:claims.append(relative_content)
            composed.append((tuple(claims),carry,score,signatures))
        beam=sorted((row for row in composed if row[0]),key=lambda row:-row[2])[:limit]
        words={w.form for chunk in self.lexicon.chunks(text) for w in chunk}
        origins=[self.base_source]
        for source,lesson in self.lessons.items():
            taught=set(map(str.casefold,lesson.get('forms',{})))
            taught.update(str(x).casefold() for row in lesson.get('equivalence',()) for x in row)
            taught.update(str(x).casefold() for rows in lesson.get('cues',{}).values() for x in rows)
            taught.update(str(x).casefold() for x in lesson.get('stopwords',()))
            taught.update(str(x).casefold() for x in lesson.get('ordinals',{}))
            if words&taught:
                origins.append(source)
                origins.extend(str(x) for x in lesson.get('support_sources',()))
        candidates=[]
        for claims,_,score,signature in beam:
            normalized=self._normalize_resultatives(text,claims)
            if normalized!=tuple(claims):
                # Interpretation identity must describe the graph actually
                # written to memory, not the discarded shallow head/roles.
                signature=tuple((row['op'],tuple(k for k in row
                                  if k not in ('op','phase')),'')
                                for row in normalized)
            candidates.append((normalized,score,signature,tuple(origins)))
        candidates.extend(self._learned_statements(text,limit,transfer=True))
        enriched=[]
        for claims,score,signature,sources in candidates:
            # Parsed candidates were already transformed with their full
            # token context.  Re-running them without that context can erase
            # learned exclusions (for example, treating a comparison as an
            # identity).  Only learned form schemas that have not yet emitted
            # semantic evidence need this context-free transfer pass.
            semantic=() if any(row.get('_semantic_sources') for row in claims) else self._semantic_outputs(claims)
            merged={json.dumps(row,sort_keys=True,separators=(',',':')):row
                    for row in (*claims,*semantic)}
            enriched.append((tuple(merged.values()),score,signature,sources))
        candidates=enriched
        distinct={}
        for row in candidates:
            # A learned schema and the live parser may express the same
            # semantic claims with different metadata. They are supporting
            # reconstructions, not competing worlds. Keep the richer reading
            # so tense, definiteness and provenance are not erased by the
            # model's own replay.
            identity=json.dumps(self._claim_tree(row[0]),sort_keys=True,separators=(',',':'))
            # Source-token position is provenance, not semantic coverage.  It
            # must not make a productive fallback displace an otherwise
            # identical grammar-derived reading carrying definiteness or
            # proper-name constraints.
            richness=sum(sum(1 for key in claim
                             if key.startswith('_') and key!='_source_head')
                         for claim in row[0])
            previous=distinct.get(identity)
            if previous is None:
                distinct[identity]=(row,richness)
            else:
                prior,prior_richness=previous
                if (richness,row[1])>(prior_richness,prior[1]):
                    distinct[identity]=(row,richness)
        candidates=[row for row,_ in sorted(distinct.values(),
                    key=lambda item:-item[0][1])[:limit]]
        if not candidates:return ()
        probabilities=dict(self._softmax(((i,row[1]) for i,row in enumerate(candidates))))
        return tuple(FormProposal(claims,sources or (self.base_source,),probabilities[i],
                                  score,signature)
                     for i,(claims,score,signature,sources) in enumerate(candidates))

    def questions(self,text):
        out=[]
        for chunk in self.lexicon.chunks(text):
            # A temporal subordinate clause constrains the matrix question;
            # it must not replace its predicate as the shallow parse head.
            # The compiler can subsequently apply the time anchor to the
            # matrix meaning.
            temporal=next((i for i,w in enumerate(chunk)
                           if i>0 and w.role() in ('before','after')),None)
            if (temporal is not None and
                    (any(w.has('interrogative') for w in chunk[:temporal]) or
                     bool(chunk and chunk[0].has('aux','modal'))) and
                    not any(w.has('quantity','quantifier') for w in chunk[:temporal]) and
                    any(w.has('own_state') for w in chunk[:temporal])):
                chunk=chunk[:temporal]
            perceive=next((i for i,w in enumerate(chunk) if w.has('perceive')),None)
            if perceive is not None and any(w.has('aux','modal') for w in chunk[:perceive]):
                embedded=next((i for i,w in enumerate(chunk[perceive+1:],perceive+1)
                               if w.has('motion','travel','predicates','verb_like') and
                               not w.has('perceive')),None)
                aux=max((i for i,w in enumerate(chunk[:perceive])
                         if w.has('aux','modal')),default=-1)
                actors=self.lexicon.parts(chunk[aux+1:perceive])
                perceived=(self.lexicon.parts(chunk[perceive+1:embedded])
                           if embedded is not None else ())
                if actors and perceived:
                    out.append(QuestionProposal(self.lemma(chunk[perceive].form),(
                        ('actor',self._surface(actors[-1])),
                        ('item',self._surface(perceived[-1]))),'truth',
                        self.base_source,1.,frozenset(
                            tag for word in chunk for tag in word.tags)))
            for frame in self.lexicon.parse(chunk,question=True):
                if not frame.request:continue
                # Reported-state questions contain two predicates and two
                # scopes.  Recover them from learned attitude/copula classes
                # before a shallow head choice can mistake the embedded noun
                # for the matrix operator.
                attitude=next((i for i,w in enumerate(frame.tokens)
                               if w.has('attitude','belief','report')),None)
                copula=next((i for i,w in enumerate(frame.tokens)
                             if attitude is not None and i>attitude and w.has('cop')),None)
                if frame.request in ('location','attribute') and attitude is not None and copula:
                    aux=max((i for i,w in enumerate(frame.tokens[:attitude])
                             if w.has('aux','modal')) ,default=-1)
                    reporter=' '.join(w.form for w in frame.tokens[aux+1:attitude]
                                      if not self.lexicon.skip(w) and not w.has('drop'))
                    subject=' '.join(w.form for w in frame.tokens[attitude+1:copula]
                                     if not self.lexicon.skip(w) and not w.has('drop'))
                    if reporter and subject:
                        out.append(QuestionProposal('state',(
                            ('actor',subject),('relation','location'),
                            ('answer_role','value'),('context',reporter)),
                            frame.request,self.base_source,frame.strength,frame.flags))
                        continue
                # The shallow frame keeps the nominal head but modifiers are
                # identity constraints.  Reconstruct the complete subject
                # constituent so statement and question decoding use the
                # same entity-description language (``red cup`` is not every
                # entity named ``cup``).
                if frame.request in ('location','attribute','color'):
                    cop=next((i for i,w in enumerate(frame.tokens) if w.has('cop')),None)
                    embedded=bool(cop is not None and any(
                        w.has('motion','travel','action','verb_like','form:completed','form:ongoing')
                        and not w.has('cop') for w in frame.tokens[cop+1:]))
                    if cop is not None and not embedded:
                        stop=next((i for i,w in enumerate(frame.tokens[cop+1:],cop+1)
                                   if w.has('time_ref','discourse') or w.role()),len(frame.tokens))
                        nominal=' '.join(w.form for w in frame.tokens[cop+1:stop]
                                         if not self.lexicon.skip(w) and
                                         not w.has('drop','interrogative'))
                        if nominal:
                            relation=('location' if frame.request=='location'
                                      else 'color' if frame.request=='color'
                                      else 'attribute')
                            out.append(QuestionProposal('state',(
                                ('actor',nominal),('relation',relation),
                                ('answer_role','value')),frame.request,
                                self.base_source,frame.strength,frame.flags))
                            continue
                if any(w.has('ordinal') for w in frame.tokens):
                    candidates=[i for i,w in enumerate(frame.tokens)
                                if (w.known or w.inflected) and
                                not w.has('aux','cop','modal','ordinal','attribute','sequence')]
                    if candidates:
                        matrix=candidates[-1]
                        start=next((i+1 for i,w in enumerate(frame.tokens[:matrix])
                                    if w.has('aux','cop','modal')),0)
                        actor=' '.join(w.form for w in frame.tokens[start:matrix]
                                       if not self.lexicon.skip(w) and not w.has('drop'))
                        if actor and frame.request!='person':
                            out.append(QuestionProposal(self.lemma(frame.tokens[matrix].form),
                                (('actor',actor),),frame.request,self.base_source,
                                frame.strength,frame.flags))
                            continue
                        if frame.request=='person':
                            out.append(QuestionProposal(self.lemma(frame.tokens[matrix].form),
                                (),frame.request,self.base_source,frame.strength,frame.flags))
                            continue
                # A relative clause constrains a matrix argument; it must not
                # replace the matrix predicate.  Preserve the whole actor
                # description so the inverse compiler can execute it as a
                # cross-event join.
                predicates=[i for i,w in enumerate(frame.tokens)
                            if (w.known or w.inflected) and
                            not w.has('aux','cop','modal','interrogative')]
                relatives=[i for i,w in enumerate(frame.tokens)
                           if w.has('relative','defining') and
                           # The leading wh form marks the request. An
                           # internal who/which is also tagged interrogative,
                           # but it is the material relative linker.
                           (i>0 or not w.has('interrogative'))]
                if (frame.request in ('location','time') and relatives and
                        len(predicates)>=2 and predicates[-1]>relatives[-1]):
                    matrix=predicates[-1]
                    start=next((i+1 for i,w in enumerate(frame.tokens[:matrix])
                                if w.has('aux','cop','modal')),0)
                    actor=' '.join(w.form for w in frame.tokens[start:matrix]
                                   if not self.lexicon.skip(w) and not w.has('drop'))
                    if actor:
                        out.append(QuestionProposal(self.lemma(frame.tokens[matrix].form),
                            (('actor',actor),),frame.request,self.base_source,
                            frame.strength,frame.flags))
                        continue
                claims=self._claims(frame)
                if not claims:continue
                surface=claims[0]
                # Inverse scope mirrors declarative scope: the requested
                # state is inside the reporter's model, not a property of the
                # reporter ("Where does Nora think the ring is?").
                if (frame.request in ('location','attribute') and
                        self.lexicon.word(str(surface.get('op',''))).has(
                            'attitude','belief','report') and
                        surface.get('actor') and surface.get('item')):
                    out.append(QuestionProposal('state',(
                        ('actor',surface['item']),('relation','location'),
                        ('answer_role','value'),('context',surface['actor'])),
                        frame.request,self.base_source,frame.strength,frame.flags))
                    continue
                native=tuple(row for row in claims[1:] if row.get('op')=='state')
                queries=(native if frame.request=='truth' and native else
                         self._semantic_query_outputs(surface,frame))
                if queries:
                    for query in queries:
                        operator=str(query.get('op','state'))
                        source=str(query.get('_semantic_sources',self.base_source)).split()[0]
                        out.append(QuestionProposal(operator,tuple(
                            (k,v) for k,v in query.items()
                            if k not in ('op','phase') and not k.startswith('_')),
                            frame.request,source,frame.strength,
                            frozenset((*frame.flags,
                                       *(('tense:'+str(query['_tense']),)
                                         if query.get('_tense') else ())))))
                    continue
                claim=dict(surface)
                op=claim.pop('op','')
                if any(w.has('prevention') for w in frame.tokens):
                    embedded=claim.get('origin') or claim.get('purpose')
                    affected=claim.get('item')
                    if embedded and affected:
                        op=self.lemma(str(embedded))
                        claim={'actor':affected,'phase':'prevented'}
                    else:claim['phase']='prevented'
                if frame.head.has('goal','objective') and claim.get('purpose'):
                    _pw=str(claim['purpose']).split();terms=[];_cur=[]
                    for _w in _pw:
                        _wd=self.lexicon.word(_w)
                        if (_wd.has('conj','together')
                                and not _wd.has('alternative','disjunction')):
                            if _cur:terms.append(' '.join(_cur));_cur=[]
                        else:_cur.append(_w)
                    if _cur:terms.append(' '.join(_cur))
                    if len(terms)>1 and self.lexicon.word(terms[0]).known:
                        claim['purpose']=self.lemma(terms[0])
                        _join=self.lexicon.joiner_form(
                            'conj','together',exclude=('alternative','disjunction'))
                        claim['item']=(' '+_join+' ' if _join else ' ').join(terms[1:])
                projected=claim.get('to') or claim.get('purpose')
                if (frame.request=='person' and frame.head.has('cop') and
                        projected and self.lexicon.word(str(projected)).has(
                            'motion','travel','move_item','predicates','verb_like')):
                    op=self.lemma(projected)
                    claim.pop('to',None);claim.pop('purpose',None)
                    claim.pop('item',None);claim.pop('relation',None)
                    claim['phase']='intended'
                if (frame.request=='object' and claim.get('item') and
                        self.lexicon.word(str(claim['item'])).has(
                            'motion','verb_like','predicates') and
                        self.lemma(str(claim['item']))!=self.lemma(op)):
                    claim.pop('item')
                out.append(QuestionProposal(op,tuple((k,v) for k,v in claim.items()
                                                     if not k.startswith('_')),frame.request,
                                            self.base_source,frame.strength,frame.flags))
        if not out:return ()
        peak=max(row.confidence for row in out)
        # Retain genuinely competitive inversions, but do not let a weak
        # alternate lexical head force an otherwise grounded question into an
        # artificial tie.
        return tuple(row for row in out if row.confidence>=peak*.75)
