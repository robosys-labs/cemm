"""Language memory proposes constraints, even if the utterance has no full parse."""
from __future__ import annotations
from dataclasses import dataclass, replace
from collections import defaultdict
from pathlib import Path
import json
import re
import unicodedata
from collections.abc import Mapping

from adaptive.morph import Morph

_DEFAULT_LEXICON=None


@dataclass(frozen=True,slots=True)
class Word:
    form: str
    tags: frozenset
    proper: bool=False
    known: bool=False
    inflected: bool=False
    genitive: bool=False

    def has(self,*kinds):
        return any(k in self.tags for k in kinds)

    def role(self):
        return next((s[5:] for s in sorted(self.tags) if s.startswith('prep:')), '')


@dataclass(frozen=True,slots=True)
class Part:
    word: Word
    mods: tuple=()
    owner: Word|None=None
    fresh: bool=False
    det: bool=False

    @property
    def name(self):
        return self.word.form


@dataclass(frozen=True)
class Construction:
    head: Word
    roles: tuple
    tokens: tuple
    flags: frozenset
    request: str=''
    strength: float=1.
    qualifier: str=''
    choice_roles: frozenset=frozenset()

    def values(self,role):
        return [p for r,p in self.roles if r==role]


class Lexicon:
    def __init__(self,path):
        # Language descriptions are memory, not executable source.  Accepting
        # a mapping lets the live learner rebuild this index after a lesson or
        # retraction without generating code or a temporary file.
        d=self.data=(json.loads(json.dumps(path)) if isinstance(path,Mapping)
                     else json.loads(Path(path).read_text(encoding='utf8')))
        self.roles=d['roles']
        self.morph=Morph.load(d['morphology'])
        self.forms=defaultdict(set)
        self.requests={}
        self.phrases={}
        self.families=defaultdict(set)
        self.groups=defaultdict(set)
        self.lemma={}
        self.paradigm_forms={}
        self.form_aspects=defaultdict(set)
        self.actions=set(d['actions'])
        for tag,forms in d['inventory'].items():
            for form in forms:
                if tag.startswith('ask:'):
                    self.requests[tuple(form.split())]=tag[4:]
                elif tag.startswith("prep:") and ' ' in form:
                    self.phrases[tuple(form.split())]=tag
                elif ' ' not in form:
                    self.forms[form].add(tag)
        self.forms=dict(self.forms)
        for group in d['paradigms']:
            # A supplementary group for an already-seen root (for example an
            # archaic inflection of a verb whose main paradigm is listed
            # earlier) extends that paradigm instead of replacing it, and
            # does not re-derive aspect slots from its own short shape.
            supplementary=group[0] in self.paradigm_forms
            merged=tuple(dict.fromkeys(self.paradigm_forms.get(group[0],())+tuple(group)))
            self.paradigm_forms[group[0]]=merged
            for v in group:
                self.lemma.setdefault(v,group[0])
                self.actions.add(v)
            explicit=d.get('paradigm_features',{}).get(group[0],{})
            if explicit:
                for form,tags in explicit.items():
                    self.form_aspects[form].update(tags)
                continue
            if supplementary:
                continue
            slots=d.get('paradigm_slots',{})
            ongoing=int(slots.get('ongoing',-1))
            if group and -len(group)<=ongoing<len(group):
                self.form_aspects[group[ongoing]].add('form:ongoing')
            start=int(slots.get('completed_start',2))
            end=int(slots.get('completed_end',-1))
            end=len(group)+end if end<0 else end
            for v in group[start:max(start,end)]:
                self.form_aspects[v].add('form:completed')
        self.paradigm_tags={root:frozenset().union(
            *(self.forms.get(form,()) for form in forms))
            for root,forms in self.paradigm_forms.items()}
        for grp in d['equivalences']:
            for word in grp:
                self.groups[word].update(grp)
        for name,items in d['categories'].items():
            for item in items:
                self.families[item].add(name)
        self.families=dict(self.families)
        self.groups=dict(self.groups)
        self.edges={a:set(d[a]) for a in ('quotes','separators','pauses')}
        self.ordinal={n:i for i,n in enumerate(d['inventory']['ordinal'])}
        self.quantities={}
        for n in d['inventory']['number']:
            if n.isnumeric():
                continue
            self.quantities.setdefault(n,len(self.quantities))
        # Lexical analysis is a pure function of the (immutable) language
        # description.  A reader replays the same surfaces across every
        # discourse pass, so memoize the pure derivations rather than
        # recomputing morphology for every occurrence.
        self._word_cache={}
        self._variant_cache={}
        self._class_cache={}
        self._match_cache={}
        self._sim_cache={}
        self._chunks_cache={}
        self._singular_cache={}
        # Curriculum-declared surface conventions.  The mechanisms below
        # (leading-token drop, plural alternation, name casing, genitive
        # suffixes) consult only this description, so any language whose
        # curriculum is loaded -- including a runtime lesson that adds
        # inventory forms -- drives the same code paths.  Nothing here is
        # a property of one language's spelling.
        self.pair_ordinals={form:i for i,form in
                            enumerate(d.get('inventory',{}).get('discourse_ordinal',()))}
        self.name_minor_words=frozenset(str(x).casefold()
                                        for x in d.get('name_minor_words',()))
        _rules=[]
        for rule in d.get('plural_alternations',()):
            suffix=str(rule.get('suffix','')).casefold()
            if not suffix:continue
            _rules.append((suffix,str(rule.get('replacement','')).casefold(),
                           int(rule.get('min_length',0)),
                           tuple(str(x).casefold()
                                 for x in rule.get('exclude_endings',()))))
        _rules.sort(key=lambda row:-len(row[0]))
        self._plural_rules=tuple(_rules)
        self._poss_suffixes=tuple(sorted(
            {str(s).replace('’',"'").casefold()
             for s in d.get('suffixes',{}).get('possessive',("'s",)) if s},
            key=len,reverse=True))
        self._tag_forms_cache={}

    def __deepcopy__(self,memo):
        return self

    # -- curriculum-driven surface conventions -----------------------------
    # These small derivations replace the per-language spelling tables that
    # used to live in the situation layer (leading articles/adverbs, plural
    # suffix heuristics, title-case minor words, genitive ``'s``).  Every
    # decision is read from the loaded language description: inventory
    # tags, ``plural_alternations``, ``name_minor_words`` and
    # ``suffixes.possessive``.  A lesson may extend the inventory and the
    # conventions follow without code changes.

    def forms_with(self,tag):
        cached=self._tag_forms_cache.get(tag)
        if cached is None:
            cached=frozenset(form for form,tags in self.forms.items()
                             if tag in tags)
            self._tag_forms_cache[tag]=cached
        return cached

    def is_lead_drop(self,form):
        return 'lead_drop' in self.forms.get(form,())

    def singular_word(self,word):
        cached=self._singular_cache.get(word)
        if cached is not None:
            return cached
        result=word
        for suffix,replacement,min_length,excluded in self._plural_rules:
            if (len(word)>=min_length and word.endswith(suffix)
                    and not any(word.endswith(x) for x in excluded)):
                result=word[:-len(suffix)]+replacement
                break
        self._singular_cache[word]=result
        return result

    def proper_label(self,value):
        minor=self.name_minor_words
        return ' '.join(word if word.casefold() in minor
                        else word[:1].upper()+word[1:]
                        for word in str(value).split())

    def possessive_stem(self,word):
        """(stem, True) when a declared genitive suffix owns this token."""
        for suffix in self._poss_suffixes:
            if len(word)>len(suffix) and word.endswith(suffix):
                return word[:-len(suffix)],True
        return word,False

    def past_form(self,lemma):
        """The completed-aspect surface of a taught paradigm, if any."""
        for form in self.paradigm_forms.get(lemma,()):
            if 'form:completed' in self.form_aspects.get(form,()):
                return form
        pairs=[(score,b) for (a,b),score in self.morph._memory.items()
               if a==lemma and self.morph.inflected(b)>.5]
        return max(pairs)[1] if pairs else lemma

    def joiner_form(self,*required,exclude=()):
        """Shortest declared form carrying all tags and none excluded."""
        best=None
        for form,tags in self.forms.items():
            if all(t in tags for t in required) and not any(
                    t in tags for t in exclude):
                if best is None or (len(form),form)<(len(best),best):best=form
        return best or ''

    def role_form(self,role):
        """Shortest declared single-word form declaring this prep role."""
        best=None
        for form in self.forms:
            if self.word(form).role()==role:
                if best is None or (len(form),form)<(len(best),best):best=form
        return best or ''

    def proper_surface(self,text):
        """Whether this language's chunker flags a token here as a name."""
        if not text:
            return False
        return any(w.proper for chunk in self.chunks(str(text))
                   for w in chunk)

    @classmethod
    def default(cls):
        """The starter curriculum lexicon, merged exactly as the live
        language memory merges its files (inventory/categories and
        paradigm-like lists extend; other keys assign).  Cached: the
        description is immutable once loaded."""
        global _DEFAULT_LEXICON
        if _DEFAULT_LEXICON is None:
            root=Path(__file__).resolve().parent.parent/'curricula'
            scene=json.loads((root/'scene.json').read_text(encoding='utf8'))
            for name in ('orthography.json','compositions.json',
                         'reconstruction.json'):
                memory=json.loads((root/name).read_text(encoding='utf8'))
                for key,value in memory.items():
                    if key=='revision':continue
                    if key in ('inventory','categories'):
                        target=scene.setdefault(key,{})
                        for group,items in value.items():
                            target.setdefault(group,[]).extend(items)
                    elif key in ('paradigms','equivalences','actions'):
                        scene.setdefault(key,[]).extend(value)
                    else:scene[key]=value
            _DEFAULT_LEXICON=cls(scene)
        return _DEFAULT_LEXICON

    def variants(self,n):
        cached=self._variant_cache.get(n)
        if cached is not None:
            return cached
        result={n}
        for suffix in self.data['suffixes']['plural']:
            if len(n)>len(suffix)+2 and n.endswith(suffix):
                result.add(n[:-len(suffix)])
        self._variant_cache[n]=result
        return result

    def classes(self,n):
        cached=self._class_cache.get(n)
        if cached is not None:
            return cached
        result=set().union(*(self.families.get(x,()) for x in self.variants(n)))
        self._class_cache[n]=result
        return result

    def matches(self,a,b):
        pair=(a,b) if a<=b else (b,a)
        cached=self._match_cache.get(pair)
        if cached is not None:
            return cached
        if a==b:
            value=1.
        elif self.variants(a)&self.variants(b):
            value=.91
        # Productive compounds keep the semantic head as their final token
        # (cherry pie, taxi driver, evening train). A class/head question can
        # therefore match the compound without memorizing the phrase.
        elif ' ' not in a and b and self.variants(a)&self.variants(b.split()[-1]):
            value=.91
        elif ' ' not in b and a and self.variants(b)&self.variants(a.split()[-1]):
            value=.91
        elif a in self.classes(b) or b in self.classes(a):
            value=.68
        else:
            value=0.
        self._match_cache[pair]=value
        return value

    def similarity(self,a,b):
        if not a or not b:
            return 0.
        pair=(a,b) if a<=b else (b,a)
        cached=self._sim_cache.get(pair)
        if cached is not None:
            return cached
        a0,b0=self.lemma.get(a,a),self.lemma.get(b,b)
        if a==b or a0==b0:
            value=1.
        elif b0 in self.groups.get(a0,()):
            value=.71
        else:
            # Productive form alternation is a graded hypothesis from
            # reversible morphology (Morph), weaker than a taught
            # paradigm or equivalence.  No orthographic alternation
            # is singled out in code; declared paradigms and the
            # morphology memory supply language-specific ones.
            value=self.morph.similarity(a,b)
        self._sim_cache[pair]=value
        return value

    def word(self,s,proper=False):
        cache_key=(s,proper)
        cached=self._word_cache.get(cache_key)
        if cached is not None:
            return cached
        owned=False
        for suffix in self.data['suffixes']['possessive']:
            if s.endswith(suffix) and len(s)>len(suffix):
                s=s[:-len(suffix)]
                owned=True
                break
        # Productive number variants inherit the learned nominal class.  A
        # plural ending is not evidence that a familiar noun became a verb.
        tags=set().union(*(self.forms.get(v,()) for v in self.variants(s)))
        tags.update(self.form_aspects.get(s,()))
        if s.isnumeric() or (s and s[0].isdigit() and ''.join(
                ch for ch in s if ch.isdigit())==s.translate(
                {ord(c):None for kind in ('separators','pauses')
                 for c in self.edges.get(kind,())})):
            tags.add('number')
        if (not proper and any(s.endswith(x) and len(s)>len(x)+2
                               for x in self.data['suffixes']['adverb'])):
            if not tags & {'attribute','person','thing','person_ref','noun_like'}:
                tags.add('skip')
        known=s in self.actions or bool(tags & {'verb_like','predicates','own_state','direct_state',
                       'pass','move_item','travel','take','locate','give','say','belief','communication',
                       'stable','goal','perceive','contain','receive','lose','own','identify'})
        inflected=self.morph.inflected(s)>.5 or any(
            s.endswith(x) and len(s)>len(x)+2 for k in ('past','ongoing')
            for x in self.data['suffixes'][k])
        result=Word(s,frozenset(tags),proper,known,inflected,owned)
        self._word_cache[cache_key]=result
        return result

    def chunks(self,text):
        cached=self._chunks_cache.get(text)
        if cached is not None:
            return cached
        result=tuple(self._chunks(text))
        if len(self._chunks_cache)>=2048:
            self._chunks_cache.pop(next(iter(self._chunks_cache)))
        self._chunks_cache[text]=result
        return result

    def _chunks(self,text):
        def compact(seq):
            out=[]
            i=0
            while i<len(seq):
                for width in range(min(5,len(seq)-i),1,-1):
                    key=tuple(w.form for w in seq[i:i+width])
                    if key in self.phrases:
                        out.append(Word(' '.join(key),frozenset({self.phrases[key]})))
                        i+=width
                        break
                else:
                    out.append(seq[i])
                    i+=1
            # A finite inflection after a capitalized modal, or a lexical
            # verb after an already finite auxiliary and a capitalized modal,
            # licenses the proper-name reading at the subject position.
            for j,w in enumerate(out[:-1]):
                if not w.proper or not w.has('modal'):continue
                if (j==0 and out[j+1].has('form:completed','tense:past')
                    or j and out[j-1].has('aux') and out[j+1].known):
                    out[j]=Word(w.form,frozenset({'person'}),proper=True)
            return tuple(out)
        seq=[]
        quoted=False
        _raw_toks=re.findall(r"\w+(?:['’\-]\w+)*|[^\s\w]",unicodedata.normalize("NFC",text))
        # A sentence separator between two digit groups is a decimal
        # point, not a clause boundary ("4.5 million", "6.4 metres");
        # which characters are separators is curriculum data, and
        # digit adjacency is orthographic, never lexical.  Default
        # pause punctuation (lists) is untouched.
        _toks=[];_ti=0
        while _ti<len(_raw_toks):
            if (_ti+2<len(_raw_toks) and _raw_toks[_ti+1] in self.edges['separators']
                    and _raw_toks[_ti].isdigit() and _raw_toks[_ti+2].isdigit()):
                _toks.append(_raw_toks[_ti]+_raw_toks[_ti+1]+_raw_toks[_ti+2])
                _ti+=3
            else:
                _toks.append(_raw_toks[_ti]);_ti+=1
        for tok in _toks:
            raw=tok.casefold().replace("’","'")
            if tok in self.edges['quotes']:
                quoted=not quoted
                seq.append(Word(raw,frozenset({'quote'})))
            elif tok in self.edges['separators']:
                # Abbreviations are acquired orthographic units (stems
                # declared in curriculum data).  A separator directly
                # after one is not a clause boundary.
                if seq and seq[-1].form in self.data.get('abbreviations',()):
                    continue
                if quoted:
                    continue
                if seq:
                    yield compact(seq)
                seq=[]
            elif tok in self.edges['pauses']:
                seq.append(Word(raw,frozenset({'comma'})))
            elif len(tok)==1 and unicodedata.category(tok) in ('Ps','Pe'):
                # Bracket punctuation (any script's open/close class)
                # delimits a parenthetical exactly as a comma pair
                # does; previously it vanished, merging the
                # parenthetical nominal into its neighbours.
                seq.append(Word(raw,frozenset({'comma'})))
            elif tok[0].isalnum():
                expansion=self.data['contractions'].get(raw,[raw])
                if isinstance(expansion,str):
                    expansion=expansion.split()
                # Name-case seeding is a curriculum-declared cue
                # (``name_case``): only a language declaring an
                # upper-initial name convention seeds proper flags
                # from token casing; other languages rely on taught
                # forms and lessons alone.
                _name_cased=self.data.get('name_case')=='upper_initial'
                seq.extend(self.word(s,_name_cased and tok[0].isupper() and not i)
                           for i,s in enumerate(expansion))
        if seq:
            yield compact(seq)

    def request(self,row):
        tokens=tuple(w.form for w in row)
        for i in range(min(6,len(row)),0,-1):
            if tokens[:i] in self.requests:
                return self.requests[tokens[:i]],row[i:]
        # A fronted preposition before the wh-phrase (``In what year
        # ...?``) carries no request of its own: retry the phrase
        # lookup on the wh-phrase that follows it (tag-driven, so
        # any language declaring prep-before-wh order works).
        if len(row)>=2 and row[0].role() and row[1].has('interrogative'):
            for i in range(min(6,len(row)-1),0,-1):
                if tokens[1:1+i] in self.requests:
                    return self.requests[tokens[1:1+i]],row[1+i:]
        if row and row[0].has('aux','cop','modal'):
            return 'truth',row
        return '',row

    @staticmethod
    def skip(w):
        return w.has('skip','verb_particle','comma','quote','discourse','neg','assertion','first',
                     'last','modal','all','quantifier','contrast','together','correction')

    def noun(self,w):
        return w.has('person','thing','place','container','animate','food','noun_like',
                     'collective','person_ref','object_ref','unknown_person','unknown_object',
                     'time_hint') or w.genitive

    def roots(self,row,question=False,carry=False):
        """Generate alternative heads. An unseen token in an argument frame stays eligible."""
        options=[]
        content=[]
        for i,w in enumerate(row):
            prior=row[i-1] if i else None
            if ((self.skip(w) and not w.has('aux','cop','modal')) or
                    w.has('drop','link','clause_link','interrogative','quantifier','relative',
                                    'expletive','possessive','pron_person','pron_object','plural_ref',
                                    'unknown_object','unknown_person','time_hint','number')) or w.genitive:
                continue
            if w.role() and not w.has('verb_like','own_state','give','take'):
                continue
            if (prior and not prior.proper and
                    (prior.has('drop','color','possessive','indefinite') or prior.genitive)) and not (
                    prior.has('person_ref','object_ref','subject_ref','singular_ref','plural_ref')):
                if not w.has('cop','aux'):
                    content.append(i)
                    continue
            # Inflection alone cannot turn the head of a measured nominal
            # into an action when a predicate already governs the phrase.
            if (prior and prior.has('number','quantifier') and not w.known
                    and (options or any(t.known for t in row[i+1:]))):
                content.append(i)
                continue
            if w.has('aux','modal') and not w.has('own_state','cop'):
                continue
            if w.has('cop'):
                options.append((3.5,i))
                continue
            if (w.proper and any(x.has('verb_like','take','give','move_item','locate',
                                      'motion','travel','own_state','predicates')
                                 for x in row[i+1:])):
                content.append(i)
                continue
            # Participles are frequently also catalogued as attributes (closed,
            # soaked, painted).  In predicate position their inflection is
            # evidence for an event; determiners still keep attributive uses
            # out of this path above.
            if (w.has('attribute','color') and
                    not (w.inflected or w.has('form:completed','form:ongoing',
                                              'verb_like','predicates','take','give',
                                              'move_item','locate'))):
                continue
            content.append(i)
            if not (w.known or w.inflected):
                continue
            score=4.+float(w.inflected)
            if w.has('own_state') and w.has('aux'):
                score=3.4
            if self.noun(w) and not w.has('verb_like','take','give','move_item','locate'):
                # A plural noun ending in -s must not out-rank the following
                # lexical predicate ("friends met", "plants grew").
                score-=2.5
            if w.proper:
                score-=2.
            if i==0 and not (question or carry):
                # A source may put an inflected predicate before a full noun
                # phrase (postposed attribution: "begged the child").  Keep
                # that reading available; actor compatibility will rank it.
                postposed=(w.inflected and i+1<len(row) and
                           row[i+1].has('drop','definite','indefinite'))
                reduced=w.inflected and w.known
                score-=1. if postposed else 1.5 if reduced else 3.
            if prior and prior.has('subject_ref'):
                score+=.75
            if i+1<len(row) and row[i+1].has('drop','possessive'):
                score+=.45
            if i and row[i-1].has('to','goal_link') and options:
                # ``had to carry`` lexicalizes carry as the executable act;
                # ordinary control verbs such as wanted keep their own head.
                if any(x.has('aux','own_state') for x in row[:i]):
                    score+=2.
                else:
                    score-=2.
            if w.has('say','report','goal') and i:
                score+=2.
            if score>=2.5:
                options.append((score,i))
        # Select the first predicate in a chain, with an exception for
        # auxiliaries that introduce a stronger lexical operation.
        if options:
            peak=max(s for s,_ in options)
            selected=[(s,i) for s,i in options if s>=peak-1. and
                      (s>=peak or not row[i].has('aux','cop'))]
            # In ``the short walk ended`` the nominal can also be a learned
            # operation.  An overtly inflected predicate to its right is the
            # clause head, not a second reading of the modified noun.
            inflected=[i for _,i in selected if row[i].inflected and not self.noun(row[i])]
            if inflected:
                last=max(inflected)
                selected=[(s,i) for s,i in selected if i>=last or not (
                    self.noun(row[i]) or i and row[i-1].has(
                        'drop','definite','indefinite','attribute','color','time_hint'))]
            if selected:
                return [v for _,v in sorted(selected,key=lambda p:p[1])][:3]
        positions=[i for i in content if not (i and row[i-1].has('drop'))]
        if question and any(w.has('aux') for w in row):
            after=[i for i in positions if i>next(j for j,t in enumerate(row) if t.has('aux'))]
            if after:
                return after[min(1,len(after)-1):][:2]
        if not content:
            return []
        if carry or question:
            return positions[:2]
        if row[0].has('person_ref','singular_ref','plural_ref','unknown_person','unknown_object'):
            return positions[:2]
        if len(content)>1:
            return [i for i in positions if i>content[0]][:2]
        return []

    def parts(self,words):
        """Return noun hypotheses with their local descriptors and owner."""
        out=[]
        mods=[]
        owner=None
        fresh=det=False
        for i,t in enumerate(words):
            if t.has('comma'):
                # A clause delimiter closes the current nominal
                # phrase: pending modifiers belong to a completed
                # nominal, never to the head on the far side of
                # the boundary ("V&A), London" must not mint one
                # merged nominal from both sides).
                if mods:
                    out.append(Part(mods[-1],tuple(mods[:-1]),owner,fresh,det))
                mods=[];owner=None;fresh=det=False
                continue
            standalone_ref=(t.has('person_ref','object_ref','subject_ref','singular_ref','plural_ref') and
                            (i+1==len(words) or words[i+1].known or words[i+1].inflected or
                             words[i+1].has('aux','cop','modal')))
            # A possessive owner spans one nominal constituent.
            # Skipped clause material may intervene only before a
            # descriptive modifier; an interrogative placeholder is
            # an open slot, never an owned head.  Otherwise the
            # token stays a standalone participant below.
            _owner_span=False
            if t.genitive or t.has('possessive'):
                _j=i+1
                while _j<len(words):
                    _w=words[_j]
                    if _w.has('comma','quote'):
                        break
                    if _w.has('attribute','color','number','comparative',
                              'ordinal','place','noun_like'):
                        break
                    if (self.skip(_w) or _w.has('clause_link','relative',
                                                'expletive','link','alternative',
                                                'aux','cop')):
                        _j+=1;continue
                    break
                if _j<len(words):
                    _eventual=words[_j]
                    _later=words[_j+1] if _j+1<len(words) else None
                    _prehead=bool(
                        _eventual.has('attribute','color','number',
                                      'comparative','ordinal')
                        or (_later is not None and not _later.role()
                            and not _later.has('interrogative')
                            and (self.noun(_later) or _later.proper
                                 or _later.has('attribute','color','number',
                                               'comparative','ordinal'))))
                    _owner_span=bool(
                        not _eventual.role()
                        and not _eventual.has('interrogative','comma','quote')
                        and (_j==i+1 or _prehead))
            if (t.genitive or t.has('possessive')) and _owner_span:
                if mods:
                    owner=Word(' '.join((*[m.form for m in mods],t.form)),t.tags,t.proper,
                               t.known,t.inflected,t.genitive)
                    mods=[]
                else:owner=t
                continue
            # Some learned forms participate in more than one lexical class.
            # An ordinal modifier may also carry an ``another`` prior, but in a
            # definite NP (``the second child``) it is descriptive content, not
            # an instruction to manufacture a fresh referent.  Preserve the
            # modifier and let the semantic graph decide its identity.
            if (t.has('example','another','indefinite') and
                    not t.has('ordinal','attribute','comparative')):
                fresh=det=True
                continue
            if t.has('drop') and not t.has('person_ref') and not standalone_ref:
                det=True
                continue
            substantival=(det and t.has('ordinal','attribute','comparative') and
                          (i+1==len(words) or words[i+1].has('relative','defining')))
            # ``first`` and ``last`` are useful discourse operators at clause
            # level, but inside a definite NP they are identity-bearing
            # modifiers (``the first child``).  Do not let the generic skip
            # class erase that evidence before entity reconciliation sees it.
            nominal_ordinal=(det and t.has('ordinal','attribute','comparative') and
                             i+1<len(words) and self.noun(words[i+1]))
            if ((self.skip(t) and not standalone_ref and
                    not t.has('place','noun_like') and not substantival and
                    not nominal_ordinal) or
                    t.has('clause_link','relative','expletive','link','alternative','aux','cop')):
                continue
            # Preserve productive nominal compounds without storing English
            # phrases in the nucleus: dance class, taxi driver, work table.
            # The head retains its ordinary type; its leading noun becomes a
            # descriptor that can participate in identity and realization.
            if (i+1<len(words) and (self.noun(words[i+1]) or
                    t.proper and (words[i+1].proper or
                                  not words[i+1].known and not words[i+1].tags)) and not t.role()
                    and not t.has('attribute','color','number','comparative','time_hint')):
                mods.append(t)
                continue
            if t.has('attribute','color','number','comparative','ordinal') and not substantival and not (
                t.has('noun_like','food','thing') and i==len(words)-1 and det):
                mods.append(t)
                continue
            if t.has('time_hint'):
                # Prenominal temporal words identify recurring entities
                # (morning train, Sunday walk).  Clause-level times remain
                # separate event roles in parse().
                if i+1<len(words) and self.noun(words[i+1]):
                    mods.append(t)
                continue
            if t.role():
                continue
            out.append(Part(t,tuple(mods),owner,fresh,det))
            owner=None
            fresh=det=False
            mods=[]
        if mods:
            if out and not any(m.has('attribute','color') for m in mods):
                # Leftover non-predicative modifiers after a complete
                # nominal belong to that nominal (``the hare one day``:
                # ``one`` modifies nothing new); inventing a separate
                # part from them makes the trailing modifier the span's
                # head.  Predicative attribute/color modifiers stay
                # separate parts (copular predicate nominals), and a
                # verb-headed last part is not a nominal host.
                last=out[-1]
                if not (last.word.proper or last.word.has(
                        'person','animate','thing','place','noun_like',
                        'container','food','person_ref','subject_ref')):
                    out.append(Part(mods[-1],tuple(mods[:-1]),owner,fresh,det))
                    return out
                last=out[-1]
                out[-1]=Part(last.word,(*last.mods,*mods),last.owner or owner,
                             last.fresh,last.det)
            else:
                out.append(Part(mods[-1],tuple(mods[:-1]),owner,fresh,det))
        return out

    def transfer_roles(self,span,parts,explicit):
        """Keep coordinated noun phrases in one role unless a separate
        recipient phrase is present. An overt destination outranks adjacency.
        """
        if explicit:
            return [('object',p) for p in parts]
        links=[i for i,w in enumerate(span) if w.has('together')]
        if not links:
            return [('target',parts[0]),('object',parts[-1])]
        def recipient(p):
            return p.word.has('person','person_ref','unknown_person') or (
                    p.word.proper and not p.det and not p.word.has('thing','food'))
        # A bare recipient is separated from the first patient by adjacency,
        # whereas members of a coordinated group share the same role.
        positions={id(t):i for i,t in enumerate(span)}
        split=next((i for i in range(1,len(parts))
                    if not any(positions[id(parts[i-1].word)]<k<positions[id(parts[i].word)]
                               for k in links)),0)
        if not all(recipient(p) for p in parts[:split]):
            split=0
        return [('target' if i<split else 'object',p) for i,p in enumerate(parts)]

    def parse(self,words,*,question=False,carry=False):
        row=tuple(t for t in words if not t.has('quote','comma'))
        flags=frozenset(k for t in row for k in t.tags)
        ask=''
        if question:
            ask,row=self.request(row)
            if not ask:
                return []
        roots=self.roots(row,question,carry)
        # Clause-boundary predicates stay in the lattice even when the
        # score window excludes them: a verb candidate immediately after
        # a comma (appositive/absolute boundary: ``... her voice, set up
        # a loud caw``) or after a complementizer is a genuine head
        # competitor for the beam, not a mid-clause noun.  Guarded by the
        # boundary token itself, so embedded belief complements (which
        # arrive segmented and scoped) are unaffected.
        positions={id(t):i for i,t in enumerate(row)}
        extra=[]
        for i,t in enumerate(words):
            if not (t.has('comma') or t.form.casefold()=='that'):
                continue
            for nxt in words[i+1:i+3]:
                if nxt.has('comma','quote','drop','skip'):
                    continue
                j=positions.get(id(nxt))
                if (j is not None and j not in roots
                        and (nxt.known or nxt.inflected)
                        and not nxt.proper
                        and not nxt.has('aux','cop','modal','interrogative')):
                    extra.append(j)
                break
        if extra:
            roots=sorted(set(roots)|set(extra))
        if not roots:
            roots=[-1]
        proposals=[]
        for j,root in enumerate(roots):
            head=row[root] if root>=0 else Word('',frozenset())
            before=row[:max(root,0)]
            after=row[root+1:]
            roles=[]
            choices=set()
            qualifier=''
            # A fronted noun can constrain the projected slot.
            if question and before:
                boundary=next((i for i,t in enumerate(before) if t.has('aux','cop','modal')),None)
                if boundary and ask in ('object','number','kind','owner','person','color'):
                    lead=self.parts(before[:boundary])
                    qualifier=lead[-1].name if lead else ''
                    before=before[boundary:]
                elif ask in ('object','person','kind','number') and boundary is None and not any(
                        w.has('aux','cop','modal') for w in before):
                    lead=self.parts(before)
                    if lead and (not lead[-1].word.proper or ask=='number'):
                        qualifier=lead[-1].name
                        before=()
            if before:
                attachment=next((i for i,t in enumerate(before) if i and t.has('instrument')),None)
                if attachment:
                    targets=self.parts(before[attachment+1:])
                    if targets:
                        roles.append(('descriptor',targets[-1]))
                    before=before[:attachment]
                relation=next((i for i,t in enumerate(before)
                               if t.role() and not t.has('clause_link')),None)
                if relation is None:
                    # A comma-delimited fronted time segment (``That
                    # evening, Nadia washed …``) times the event even
                    # though it carries no preposition.
                    _comma=next((i for i,t in enumerate(before)
                                 if i and t.has('comma')),None)
                    if _comma:
                        _seg=before[:_comma]
                        if (_seg and all(t.has('drop','demonstrative','time',
                                                'time_hint','number','latest')
                                         for t in _seg)
                                and any(t.has('time','time_hint') for t in _seg)):
                            _tp=self.parts(_seg)
                            if _tp:roles.append(('time',_tp[-1]))
                # A clause-initial setting precedes the grammatical subject:
                # ``At the station a nurse ran ...``. Split the fronted PP at
                # the next determiner instead of discarding its marker.
                fronted=relation==0
                boundary=None
                if fronted:
                    # The first determiner belongs to the PP; a later one
                    # introduces the clause subject (at the farm / the goat,
                    # at the ticket office / a painter).
                    determiners=[i for i,t in enumerate(before[1:],1)
                                 if t.has('drop','definite','indefinite','example')]
                    boundary=determiners[1] if len(determiners)>1 else None
                    if boundary is None and len(determiners)==1 and determiners[0]>1:
                        boundary=determiners[0]
                    if boundary is None:
                        boundary=next((i for i,t in enumerate(before[2:],2)
                                       if t.proper and not t.has('possessive')),None)
                    if boundary is None:
                        # A pronoun subject after the setting (``In the
                        # right pocket she kept coins``) starts the
                        # subject span just like a second determiner.
                        boundary=next((i for i,t in enumerate(before[1:],1)
                                       if t.has('subject_ref','person_ref','plural_ref')
                                       and not t.has('possessive')),None)
                subject_span=(before[boundary:] if boundary is not None else
                              before[:relation] if relation is not None else before)
                if not fronted:
                    # An appositive/absolute parenthetical between subject
                    # and verb ("the Crow, all her vanity aroused ..., set
                    # up a loud caw") is not part of the subject span: the
                    # subject is the nominal before the first comma when
                    # the intervening segment carries its own predicate.
                    head_at=next((i for i,t in enumerate(words) if t is head),None)
                    comma_at=(next((i for i,t in enumerate(words[:head_at])
                                    if t.has('comma')),None)
                              if head_at is not None else None)
                    if comma_at is not None:
                        between=words[comma_at+1:head_at]
                        if any((t.known or t.inflected)
                               and not t.has('aux','cop','modal','drop')
                               for t in between):
                            pre={id(t) for t in words[:comma_at]}
                            trimmed=tuple(t for t in subject_span if id(t) in pre)
                            if trimmed and self.parts(trimmed):
                                subject_span=trimmed
                if not fronted:
                    # A have-auxiliary inside the span governs the
                    # following nominal/infinitive from its own
                    # subject (``a certain man had the good fortune
                    # to possess``): the subject is before it.
                    _aux=next((i for i,t in enumerate(subject_span)
                               if i and t.has('aux','own_state')
                               and not any(x.has('interrogative')
                                           for x in subject_span[:i])),None)
                    if head.known or head.has('form:completed','form:ongoing'):
                        _aux=None
                    if _aux is not None and self.parts(subject_span[:_aux]):
                        subject_span=subject_span[:_aux]
                    # A finite predicate inside the subject span
                    # (a comma-less relative clause) owns what
                    # follows it; the matrix subject is the nominal
                    # before that predicate.
                    _pred=next((i for i,t in enumerate(subject_span)
                                if i and subject_span[i-1].has('relative','defining')
                                and not t.has('aux','cop','modal','drop')
                                and (t.has('form:completed','form:ongoing')
                                     or (t.known and t.has(
                                         'verb_like','predicates','own_state',
                                         'move_item','travel','take','give',
                                         'pass','say','belief','communication',
                                         'cause','locate','identify','stable'))
                                     or self.lemma.get(t.form,t.form)
                                     in self.actions
                                     or t.inflected)),None)
                    if _pred is not None:
                        _trimmed=subject_span[:_pred]
                        if _trimmed and self.parts(_trimmed):
                            subject_span=_trimmed
                    else:
                        # An unseen predicate between a complete
                        # nominal and its governed complement is
                        # tagless: no class, inflection, or role
                        # evidence, directly after a part whose head
                        # is nominally evidenced ("it consists of",
                        # "the ring consists of").  The subject is
                        # the nominal before it; unknown compound
                        # heads stay, because their preceding part
                        # carries no nominal evidence.
                        for _i in range(1,len(subject_span)):
                            _t=subject_span[_i]
                            if (_t.tags or _t.known or _t.inflected
                                    or _t.proper or _t.role()
                                    or _t.has('number','color','attribute',
                                              'comparative','drop','definite',
                                              'indefinite','aux','cop','modal',
                                              'quantifier','time_hint')):
                                continue
                            _pre=self.parts(subject_span[:_i])
                            if not _pre:continue
                            _hw=_pre[-1].word
                            if _hw.has('attribute','color','number',
                                       'comparative','quantifier'):
                                continue
                            if not (self.noun(_hw) or _hw.proper):
                                continue
                            # The candidate must govern what
                            # follows: the next pre-head token
                            # carries a grammatical role or opens
                            # a measured/determined complement.
                            _bpos={id(x):j for j,x in enumerate(before)}
                            _bj=_bpos.get(id(_t),-1)
                            _next=before[_bj+1] if 0<=_bj+1<len(before) else None
                            if _next is None or not (_next.role()
                                    or _next.has('number','definite','indefinite')):
                                continue
                            subject_span=subject_span[:_i]
                            break
                    # A relative clause inside the subject span
                    # carries its own finite predicate: the matrix
                    # subject is the nominal before the relative
                    # opener, not a part inside the relative clause.
                    _rel=next((i for i,t in enumerate(subject_span)
                               if i and t.has('relative','defining')),None)
                    if (_rel is not None and any(
                            (tok.inflected or (tok.known and tok.has(
                                'form:completed','tense:past','verb_like',
                                'predicates')))
                            and not tok.has('aux','cop','modal')
                            for tok in subject_span[_rel+1:])):
                        _pre=self.parts(subject_span[:_rel])
                        if _pre and (self.noun(_pre[-1].word)
                                     or _pre[-1].word.proper):
                            subject_span=subject_span[:_rel]
                    # A finite predicate inside the subject span is
                    # not the subject head: the subject is the nominal
                    # before it.
                    for _i in range(1,len(subject_span)):
                        _t=subject_span[_i]
                        if _t.has('aux','cop','modal','drop',
                                  'form:ongoing'):
                            continue
                        # Finite-verb evidence only: plural and proper
                        # nominals are inflected too, and a nominal head
                        # inside the span is the subject, not a predicate.
                        if _t.proper or _t.has(
                                'thing','food','person','animate','place',
                                'container','noun_like','substance','time',
                                'time_hint','number','color','attribute',
                                'comparative','pron_person','subject_ref',
                                'naming','rename','equal','label'):
                            continue
                        if subject_span[_i-1].has('number'):
                            continue
                        if not _t.has('form:completed','tense:past',
                                      'verb_like'):
                            continue
                        _pre=self.parts(subject_span[:_i])
                        if not _pre:continue
                        _hw=_pre[-1].word
                        if not (self.noun(_hw) or _hw.proper):continue
                        subject_span=subject_span[:_i]
                        break
                    # A wanting verb before a goal-link infinitive
                    # inside the span ("the fox long to possess") is
                    # a predicate, not the subject head: when that
                    # token carries no nominal evidence and the span
                    # before it yields a nominal part, the subject
                    # is that nominal.
                    for _i in range(1,len(subject_span)):
                        _t=subject_span[_i]
                        _bpos={id(x):j for j,x in enumerate(before)}
                        _bj=_bpos.get(id(_t),-1)
                        _next=(before[_bj+1] if 0<=_bj+1<len(before)
                               else None)
                        if not ((_next is not None
                                 and _next.has('goal_link'))
                                or (_i+1<len(subject_span)
                                    and subject_span[_i+1].has('goal_link'))):
                            continue
                        if _t.has('person','animate','thing','place',
                                  'noun_like','container','food',
                                  'person_ref','subject_ref','object_ref'):
                            continue
                        if _t.known and not _t.has('goal','objective'):
                            continue
                        _pre=self.parts(subject_span[:_i])
                        if not _pre:continue
                        _hw=_pre[-1].word
                        if not (self.noun(_hw) or _hw.proper):continue
                        subject_span=subject_span[:_i]
                        break
                sub=self.parts(subject_span)
                if sub:
                    roles.append(('subject',sub[-1]))
                    if any(t.has('together') for t in before):
                        roles.extend(('subject',p) for p in sub[:-1])
                    if any(t.has('disjunction') for t in before):
                        choices.add('subject')
                if relation is not None:
                    # A fronted setting (``In the left pocket lay …``)
                    # locates the event even when the clause has no
                    # overt subject span of its own.
                    stop=boundary if boundary is not None else len(before)
                    # Nested complements are an ordered chain
                    # (``harmlessness of protests toward public
                    # policy goals``): each embedded prepositional
                    # segment contributes its head nominal, chained
                    # under recursive landmark ports, instead of
                    # keeping only the last nominal overall.
                    _segments=[];_cur=[]
                    for _t in before[relation+1:stop]:
                        if _t.role():
                            if _cur:_segments.append(tuple(_cur));_cur=[]
                            continue
                        _cur.append(_t)
                    if _cur:_segments.append(tuple(_cur))
                    described=[]
                    for _seg in _segments:
                        _ps=self.parts(_seg)
                        if _ps:
                            # One segment is one nominal: earlier
                            # parts are its modifiers, not rival
                            # chain links (``public policy goals``).
                            _head=_ps[-1]
                            _mods=tuple(_m for _p in _ps[:-1]
                                        for _m in (*_p.mods,_p.word))+_head.mods
                            described.append(Part(_head.word,_mods,
                                                  _head.owner,_head.fresh,
                                                  _head.det))
                    if described:
                        _base=('location' if fronted
                               else 'descriptor_'+before[relation].role())
                        for _idx,_part in enumerate(described):
                            roles.append((_base+'/landmark'*_idx,_part))
            if 'expletive' in flags and not question and not roles:
                firstrole='subject'
            elif head.has('cop','direct_state') and not roles and question and ask!='person':
                firstrole='subject'
            elif (before and (head.known or head.inflected)
                    and head.has('motion','travel','move_item')
                    and not any(r=='subject' for r,_ in roles)
                    and not any(w.has('neg','negative','aux','modal')
                                for w in before)):
                # Postposed subject after a fronted directional
                # (``down fell the Milk-pot``): the nominal after
                # the finite head is the subject, not its object.
                firstrole='subject'
            else:
                firstrole='object'
            segments=[]
            role=firstrole
            chunk=[]
            # Comma-delimited inserts close the current after-head
            # segment: a nominal on the far side of a clause
            # delimiter is a separate segment, never merged into
            # the governed nominal by modifier leakage.
            _after_boundary=set()
            _pending=False
            for _w in words:
                if _w.has('comma','quote'):
                    _pending=True;continue
                if _pending:
                    _ri=positions.get(id(_w))
                    if _ri is not None:_after_boundary.add(_ri)
                    _pending=False
            for k,w in enumerate(after):
                if (root+1+k) in _after_boundary and chunk:
                    segments.append((role,chunk));chunk=[]
                if w.has('unknown_location'):
                    roles.append(('location',Part(w)))
                    continue
                if w.has('time_hint') and not (k+1<len(after) and self.noun(after[k+1])):
                    # A time-like noun can still be selected by an explicit
                    # purpose/goal marker (``out for dinner``). The marker's
                    # semantic role outranks the noun's lexical time class.
                    if role in ('purpose','target') and chunk:
                        segments.append((role,chunk))
                        chunk=[]
                        roles.append(('time',Part(w)))
                        continue
                    if role not in ('purpose','target'):
                        roles.append((role if role in ('before','after') else 'time',Part(w)))
                        continue
                if w.has('goal_link') and k+1<len(after) and after[k+1].known and not self.noun(after[k+1]):
                    if chunk:
                        segments.append((role,chunk))
                    role='purpose'
                    chunk=[]
                    continue
                category=w.role()
                if w.has('to','destination'):
                    category='target'
                elif w.has('instrument'):
                    category='instrument'
                if category:
                    if chunk:
                        segments.append((role,chunk))
                    chunk=[]
                    role=category
                    continue
                chunk.append(w)
            if chunk:
                segments.append((role,chunk))
            explicit_target=any(k=='target' for k,_ in segments)
            for role,span in segments:
                offset=len(roles)
                pp=self.parts(span)
                if role=='agent' and 'cop' not in flags:
                    role='location'
                if (role=='object' and len(pp)==1 and pp[0].mods
                        and pp[0].word.has('direction','location_ref')
                        and not pp[0].word.proper
                        and head.has('motion','move_item','locate','travel')):
                    # A bare goal adverb after a complete object nominal
                    # (``carried the fish home``) is the destination, not
                    # the object head.  Rebuild the object from its
                    # modifiers (excluding placeholder/number/drop tokens)
                    # and give the direction word its own target port.
                    mods=tuple(m for m in pp[0].mods
                                if not m.has('drop','skip','placeholder',
                                             'wildcard','number'))
                    if mods:
                        nominal=[m for m in mods if m.has(
                            'person','animate','thing','place','noun_like',
                            'container','food')]
                        choice=nominal[-1] if nominal else mods[-1]
                        at=mods.index(choice)
                        item_mods=tuple(mods[:at]+mods[at+1:])
                        roles.append(('object',Part(choice,item_mods,pp[0].owner,
                                                     pp[0].fresh,pp[0].det)))
                        roles.append(('target',Part(pp[0].word)))
                        continue
                if (role=='object' and question and ask=='object'
                        and len(pp)==1 and not pp[0].mods
                        and pp[0].word.has('direction','location_ref')
                        and not pp[0].word.proper
                        and head.has('motion','move_item','locate','travel')):
                    # In a subject-wh question (``What did Ken carry
                    # home?``) a bare goal adverb is the destination; the
                    # asked item stays open.
                    roles.append(('target',pp[0]))
                    continue
                if role=='object' and head.has('cop','direct_state'):
                    for p in pp:
                        rr=next((k for k in ('color','number','attribute','comparative') if p.word.has(k)),'object')
                        roles.append((rr,p))
                elif role=='object' and len(pp)>=2 and (head.has('pass','give','indirect','say')
                        or (not explicit_target
                            and (pp[0].word.proper
                                 or pp[0].word.has('person','person_ref',
                                                   'subject_ref','object_ref','poss_ref'))
                            and (pp[-1].word.proper
                                 or pp[-1].word.has('thing','food','container',
                                                    'place','person','animate',
                                                    'noun_like')))):
                    # Two unmarked objects of a finite head split
                    # positionally (recipient first) unless an
                    # explicit target already took that port;
                    # coordination inside the span still groups.
                    roles.extend(self.transfer_roles(span,pp,explicit_target))
                elif role=='object' and head.has('cause') and len(pp)>=2:
                    # Caused-change construction: patient plus resulting
                    # property.  The semantic labels come from learned word
                    # classes; the executable mechanism is language-neutral.
                    roles.append(('target',pp[0]))
                    roles.extend(('result',p) for p in pp[1:])
                elif role=='object' and len(pp)==1 and pp[0].word.proper and head.has('pass','give') and ask=='object':
                    roles.append(('target',pp[0]))
                else:
                    roles.extend((role,p) for p in pp)
                if any(t.has('disjunction') for t in span):
                    positions={id(t):i for i,t in enumerate(span)}
                    for (k,a),(other,b) in zip(roles[offset:],roles[offset+1:]):
                        if k==other and any(t.has('disjunction') for t in
                                          span[positions[id(a.word)]+1:positions[id(b.word)]]):
                            choices.add(k)
            if 'cop' in flags and not head.has('cop') and any(r=='agent' for r,_ in roles):
                mapping={'subject':'object','agent':'subject'}
                roles=[(mapping.get(r,r),p) for r,p in roles]
                choices={mapping.get(r,r) for r in choices}
            for i,w in enumerate(before):
                if w.has('time_hint') and not (i+1<len(before) and self.noun(before[i+1])):
                    roles.append(('time',Part(w)))
            strength=1/(j+1)
            # Preserve both imperative/ellipsis and postposed-subject
            # hypotheses.  This is deliberately structural: no reporting
            # verbs or English surface strings live in executable code.
            if (root==0 and head.inflected and not before and roles and
                    roles[0][0]=='object' and roles[0][1].word.has('person','animate')):
                actor=(('subject',roles[0][1]),*roles[1:])
                proposals.append(Construction(head,actor,tuple(words),flags,ask,strength,
                                              qualifier,frozenset(choices)))
            # Keep pause tokens in the surface record. They are ignored by
            # role parsing, but remain essential construction evidence for
            # apposition, parenthesis and clause attachment.
            proposals.append(Construction(head,tuple(roles),tuple(words),flags,ask,strength,qualifier,
                                          frozenset(choices)))
        return proposals
