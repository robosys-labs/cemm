"""Conditional ranking on active evidence. No dataset, answer keys or surface lexicon."""
from dataclasses import dataclass,replace
from functools import lru_cache
from math import log
from pathlib import Path
import json
from .recall import associate,distribution,learn_order

@dataclass(frozen=True)
class Candidate:
    key: object
    tokens: tuple
    sites: tuple=()
    prior: float=1.0
    binding: object=None

@dataclass(frozen=True)
class Order:
    candidates: tuple
    links: tuple
    scores: tuple               # conditional on exactly this set, never truth
    top: tuple
    blank: tuple
    baseline: tuple
    margin: tuple               # log ratios against blank query
    contrast: tuple=()
    agreement: bool=False
    @property
    def offer(self):
        # A question-blind alternative is never an autonomous reading.
        if not self.agreement or self.winner is None:return None
        i=self.top[0]
        if self.margin[i]<=1e-10 or not self.links[i].sources:return None
        return self.winner
    @property
    def winner(self):
        return self.candidates[self.top[0]] if len(self.top)==1 else None

def maxima(values):
    best=max(values)
    return tuple(i for i,v in enumerate(values) if abs(v-best)<1e-10)

@lru_cache(maxsize=1)
def frozen():
    data=json.loads(Path(__file__).with_name('order.json').read_text())
    data['frequency']={int(k):v for k,v in data['frequency'].items()}
    return data

def directed(unit,q,c):
    """Order-sensitive question pairs in a unit that contains candidate evidence."""
    if not any(x in c for x in unit):return 0.
    present=[w for w in q if w in unit and w not in c]
    if len(present)<2:return 0.
    first={w:i for i,w in reversed(list(enumerate(unit)))}
    pairs=[first[x]<first[y] for x,y in zip(present,present[1:]) if x!=y]
    return sum(pairs)/max(1,len(q)-1)

class Competition:
    associate=associate
    distribution=distribution
    learn_order=learn_order

    def features(self,units,q,options,bg):
        links=self.associate(units,q,options,bg)
        result=[]
        for link,o in zip(links,options):
            seen=set(link.overlap)
            order=max((directed(unit,q,seen) for unit in units.values()),default=0.)
            result.append(replace(link,vector=link.vector+(order,)))
        return tuple(result)

    def compete(self,units,query,candidates,model=None,*,conditioned=True, observations=None):
        candidates=tuple(candidates)
        if not candidates:return Order((),(),(),(),(),(),())
        if len(set(x.key for x in candidates))!=len(candidates):raise ValueError('duplicate hypothesis')
        if any(c.prior<=0 for c in candidates):raise ValueError('nonpositive prior')
        if any(i not in units for c in candidates for i in c.sites):raise ValueError('outside evidence cut')
        if observations is not None:
            # Learned joint log odds over source endpoints. They can propose, never commit.
            from .recall import Link
            rows=[]
            for c,x in zip(candidates,observations,strict=True):
                if c.binding is None or not c.sites:raise ValueError('unbound proposal')
                anchors=tuple(set(query).intersection(*(units[i] for i in c.sites)))
                rows.append(Link((float(x),),c.sites,anchors,c.tokens,()))
            scores=self.distribution(rows,(1.,))
            return Order(candidates,tuple(rows),scores,maxima(scores),(),(),())
        profile=frozen() if model is None else model
        bg=(profile['documents'],profile['frequency'])
        options=tuple(c.tokens for c in candidates)
        # A singleton has no contrast. Keep its evidence but do not display certainty.
        if len(options)==1:return Order(candidates,(),(),(),(),(),())
        rows=self.features(units,query,options,bg)
        blank=self.features(units,(),options,bg)
        legacy=self.distribution(tuple(replace(r,vector=r.vector[:7]) for r in rows),profile['original'])
        # Keep the historical forced-choice decision rule. For open proposals
        # subtract blank logits before adding the candidate's prior. This avoids
        # treating the strength of an answer in isolation as question evidence.
        def score(weights):
            dims=len(weights)
            def offset(r,b,c):
                terms=tuple(x-y if conditioned else x for x,y in zip(r.vector[:dims],b.vector[:dims]))
                return replace(r,vector=terms+(log(float(c.prior)),))
            return self.distribution(tuple(offset(r,b,c) for r,b,c in zip(rows,blank,candidates)),
                                     tuple(weights)+(1.,))
        main=score(profile['original'])
        challenge=score(profile['weights'])
        null=self.distribution(tuple(replace(r,vector=r.vector[:7]) for r in blank),profile['original'])
        lift=tuple(log(max(a,1e-300))-log(max(b,1e-300)) for a,b in zip(legacy,null))
        top=maxima(main)
        return Order(candidates,rows,main,top,null,legacy,lift,challenge,
                     len(top)==1 and top==maxima(challenge))
