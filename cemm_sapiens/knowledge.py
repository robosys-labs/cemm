"""Reversible induction from aligned utterances and verified demonstrations."""
from collections import Counter,defaultdict
from dataclasses import dataclass
import re
from functools import lru_cache

@lru_cache(maxsize=65536)
def tokens(text):
    return tuple(re.findall(r"[\w'-]+",str(text).casefold()))

def align(text,slots):
    seq=tokens(text)
    replacements={}
    used=set()
    for role,label in sorted(slots.items(),key=lambda x:-len(tokens(x[1]))):
        target=tokens(label)
        if not target:raise ValueError('empty slot')
        hits=[i for i in range(len(seq)) if seq[i:i+len(target)]==target and not used.intersection(range(i,i+len(target)))]
        if len(hits)!=1:raise ValueError(f'nonunique grounding of {role}')
        i=hits[0]
        replacements[i]='$'+role
        used.update(range(i,i+len(target)))
    return [replacements.get(i,w) for i,w in enumerate(seq) if i in replacements or i not in used]


def match(pattern,text):
    # Consume the full construction. Adjacent unmarked slots each take one token.
    seq=tokens(text)
    def walk(i,j,bindings):
        if i==len(pattern):
            if j==len(seq):yield bindings
            return
        if j>=len(seq):return
        part=pattern[i]
        if part.startswith('$'):
            role=part[1:]
            limit=1 if (role=='op' or i+1<len(pattern) and pattern[i+1].startswith('$')) else min(10,len(seq)-j)
            for n in range(1,limit+1):
                term=' '.join(seq[j:j+n])
                if bindings.get(role,term)==term:
                    yield from walk(i+1,j+n,{**bindings,role:term})
        elif seq[j]==part:
            yield from walk(i+1,j+1,bindings)
    it=walk(0,0,{})
    first=next(it,None)
    return first if next(it,None) is None else None


@dataclass(frozen=True)
class Construction:
    pattern:tuple
    op:str
    requested:str
    source:str


class Knowledge:
    def __init__(self,records):
        self.votes=defaultdict(Counter)
        self.origins=defaultdict(set)
        self.rules=[]
        self.effects=defaultdict(list)
        self.labels={}
        self.references={}
        self.pronouns=defaultdict(set)
        self.local={}
        self.roles={}
        self.weights=defaultdict(Counter)
        self.evidence=defaultdict(list)
        active={r.rev:r for r in records}
        for r in records:
            if r.kind!='lesson':continue
            body=r.data
            k=body['type']
            key=body.get('key','').casefold()
            value=body.get('value')
            self.evidence[k,key].append(r.source)
            if k=='operator':
                if body.get('requires'):
                    premise=active.get(body['requires'])
                    if not premise:continue
                    self.origins[key,value].add(premise.source)
                self.votes[key][value]+=body.get('weight',1.)
                self.origins[key,value].add(r.source)
            elif k=='construction':
                self.rules.append(Construction(tuple(body['pattern']),body.get('op',''),body.get('requested',''),r.source))
            elif k=='effect':self.effects[key].append((body['effect'],r.source))
            elif k=='role':self.roles[key]=value
            elif k=='label':self.labels[key]=value
            elif k=='reference':self.references[key]=value
            elif k=='resolve':self.local[key]=(value,r.source)
            elif k=='pronoun':self.pronouns[key].add(value)
            elif k=='preference':self.weights[key][value]+=body['weight']
        self.lexicon={}
        for word,votes in self.votes.items():
            leaders=[k for k,n in votes.items() if n==max(votes.values()) and n>0]
            if len(leaders)==1:self.lexicon[word]=leaders[0]
    def posterior(self,word):
        votes=self.votes.get(word.casefold(),{})
        total=sum(votes.values())+1.
        return {**{v:n/total for v,n in votes.items()},'unresolved':1./total}
    def parse(self,text,question=False):
        for rule in reversed(self.rules):
            if bool(rule.requested)!=question:continue
            roles=match(rule.pattern,text)
            if roles is not None:
                if rule.op:roles['op']=rule.op
                if 'op' not in roles:continue
                yield roles,rule.requested,rule.source
