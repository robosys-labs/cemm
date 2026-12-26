"""Source-retractable academic language memory.

This component teaches surface forms, concept equivalence, taxonomies and
discourse cues to the language compiler. It deliberately has no passage or
answer-choice reasoner: comprehension and choice evaluation belong to the
shared situation model.
"""
from __future__ import annotations

import json
from pathlib import Path
import re


def _tokens(text):
    return tuple(x.casefold() for x in re.findall(r"[\w']+", str(text)))


class Classroom:
    """Replaceable lessons used only to compile language into native meaning."""

    def __init__(self):
        self.sources={}
        self.forms={}
        self.equivalence={}
        self.taxonomy={}
        self.stop=set()
        self.cues={}
        self.ordinals={}

    def learn(self,data,source):
        if not source or data.get('revision')!=1:
            raise ValueError('revision-one source-labelled classroom lesson required')
        self.sources[source]=json.loads(json.dumps(data))
        self._rebuild()
        return self

    def learn_file(self,path):
        from hashlib import sha256
        blob=Path(path).read_bytes()
        return self.learn(json.loads(blob),sha256(blob).hexdigest())

    def retract(self,source):
        changed=self.sources.pop(source,None) is not None
        if changed: self._rebuild()
        return changed

    def _rebuild(self):
        self.forms={}; groups=[]; taxonomy={}; cues={}; ordinals={}
        self.stop=set()
        for lesson in self.sources.values():
            self.forms.update({str(k).casefold():str(v).casefold()
                               for k,v in lesson.get('forms',{}).items()})
            groups.extend(lesson.get('equivalence',()))
            self.stop.update(str(x).casefold() for x in lesson.get('stopwords',()))
            for parent,children in lesson.get('taxonomy',{}).items():
                taxonomy.setdefault(str(parent).casefold(),set()).update(
                    str(x).casefold() for x in children)
            for kind,words in lesson.get('cues',{}).items():
                cues.setdefault(str(kind),set()).update(str(x).casefold() for x in words)
            ordinals.update({str(k).casefold():int(v)
                             for k,v in lesson.get('ordinals',{}).items()})
        self.equivalence={}
        for group in groups:
            canonical=str(group[0]).casefold()
            for form in group:
                self.equivalence[str(form).casefold()]=canonical
        self.taxonomy={k:frozenset(v) for k,v in taxonomy.items()}
        self.cues={k:frozenset(v) for k,v in cues.items()}
        self.ordinals=ordinals

    def canonical(self,token):
        token=str(token).casefold().strip("'")
        if token.endswith("'s") and len(token)>2: token=token[:-2]
        token=self.forms.get(token,token)
        return self.equivalence.get(token,token)

    def lexical(self,text,*,keep_stop=False,aliases=None):
        aliases=aliases or {}
        words=tuple(aliases.get(self.canonical(x),self.canonical(x)) for x in _tokens(text))
        if not keep_stop: words=tuple(x for x in words if x not in self.stop)
        return tuple(dict.fromkeys(words))

    def concepts(self,text,*,keep_stop=False,aliases=None):
        words=self.lexical(text,keep_stop=keep_stop,aliases=aliases)
        expanded=list(words)
        for parent,children in self.taxonomy.items():
            if any(word in children for word in words): expanded.append(parent)
        return tuple(dict.fromkeys(expanded))

    def export(self):
        return {'revision':1,'sources':self.sources}

    @classmethod
    def load(cls,data):
        if data.get('revision')!=1:
            raise ValueError('incompatible classroom memory')
        result=cls(); result.sources=dict(data.get('sources',{})); result._rebuild()
        return result
