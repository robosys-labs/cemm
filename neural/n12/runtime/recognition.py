"""Competing span recognizer and assignment search. Inputs use numeric token IDs."""
from itertools import permutations,product
from dataclasses import dataclass
from primitives import Witness,RoleMemory

@dataclass(frozen=True)
class Span:
    start:int
    end:int
    role:int
    ref:str
    score:object
    support:tuple

def scan(tokens,nominals,operators,witnesses,context):
    memory=RoleMemory(witnesses)
    live=[]
    vocab=[nominals,operators]
    prefixes={form[:n] for table in vocab for form in table for n in range(1,len(form)+1)}
    for pos,token in enumerate(tokens):
        live=[(a,form+(token,)) for a,form in live]+[(pos,(token,))]
        live=[(a,f) for a,f in live if f in prefixes]
        for a,form in live:
            for role,table in enumerate(vocab):
                est=memory.estimate(form,role,context)
                for ref in table.get(form,()):
                    yield Span(a,pos+1,role,ref,est.likelihood,est.support)

def assignments(entities,slots,domains,types,cues):
    # One binding per mention, no token may silently be used twice.
    if len(entities)>len(slots):return
    for ports in permutations(slots,len(entities)):
        for choice in product(*entities):
            if any(types[h.ref] not in domains[k] for k,h in zip(ports,choice)):continue
            if any(h.start in cues and k not in cues[h.start] for k,h in zip(ports,choice)):continue
            roles=dict.fromkeys(slots)
            score=1
            for k,h in zip(ports,choice):
                roles[k]=h.ref
                score*=2*h.score
            yield roles,score
