"""Shared, tentative interpretations. All coordinates refer to this request, never other journals."""
from dataclasses import dataclass
from collections import Counter
from functools import lru_cache
from itertools import groupby
from alignment import qwords,denied,key,NEG,MODAL
from neuro_infer import content,ROOT,soft
import numpy as np

@dataclass(frozen=True,slots=True)
class Fragment:
    site:int
    start:int
    end:int
    text:str
    tokens:tuple
    terms:frozenset
    negative:bool
    uncertain:bool
    confidence:float
    roles:tuple

def fragments(p,locate=None):
    # The neural tokenizer and the source journal need not segment punctuation alike.
    groups=groupby(range(len(p.ms)),lambda i:locate(i) if locate else p.x[i][8])
    out=[]
    for site,ix in groups:
        ix=list(ix);a=ix[0];b=ix[-1]+1
        u=p.ms[a].start();v=p.ms[b-1].end()
        text=p.text[u:v]
        ts=tuple(qwords(text))
        out.append(Fragment(int(site),u,v,text,ts,frozenset(content(text)),denied(ts),
            bool(set(ts)&MODAL),float(p.support[a:b].mean()),tuple(p.roles[a:b])))
    return tuple(out)

def features(p,choices,frags):
    # Ordered source matches, polarity, role alignment, question and answer on a shared path.
    raw=qwords(p.q);q=set(content(p.q))
    terms=[key(x[0].casefold()) for x in p.ms]
    neg=denied(raw) or bool(set(raw)&{'except','least','false','wrong','incorrect','untrue'})
    qrows=[(r,len(q&r.terms)/max(1,len(q))) for r in frags if r.terms&q]
    bags=[set(content(a)) for a in choices]
    freq=Counter(t for b in bags for t in b)
    docs=Counter(t for r in frags for t in r.terms)
    letters=set(t for t in terms)
    ans=[];paths=[]
    for o,bag in zip(choices,bags):
        a=bag-q or bag
        ts=content(o)
        negopt=denied(qwords(o))
        grams=set(zip(ts,ts[1:]));seq=list(zip(terms,terms[1:]))
        length=max(1,len(a))
        pos=[j for j,t in enumerate(terms) if t in a]
        unique={t for t in a if freq[t]==1}
        matches=[(r,len(a&r.terms)/length) for r in frags if r.terms&a]
        single=[];cross=[]
        for r,s in matches:
            local=s*(.4+.6*r.confidence)
            single.append((local*(.3+len(q&r.terms)/max(1,len(q))),r.site))
            for z,h in qrows:
                if r.site==z.site:continue
                join=(r.terms&z.terms)-q-a
                if not join:continue
                link=max(1/docs[t] for t in join)
                cross.append((local*h*link*(1+z.confidence)/(1+.1*abs(z.site-r.site)),r.site,z.site))
        one=max(single,default=(0,None));two=max(cross,default=(0,None,None))
        paths.append(tuple(x for x in (two[1:] if two[0]>one[0]*.4 else one[1:]) if x is not None))
        joint=max((s*r.confidence for r,s in matches),default=0)
        mismatch=sum(t not in letters for t in unique)/max(1,len(unique))
        pol=max((s*r.confidence for r,s in matches if r.negative==negopt),default=0)
        role=[max((float(p.support[j]) for j in pos if p.roles[j]==k),default=0) for k in (1,2,3)]
        rarity=sum(1/docs[t] for t in a if docs[t])/length
        words=set(qwords(o))
        feats=[one[0],two[0],joint,mismatch,pol,joint-pol,rarity,len(grams&set(seq))/max(1,len(grams)),
               float(negopt),len(words&{'always','only','never','must','all','every','none'}),len(words&{'probably','can','some','may','could'}),
               len(a&letters)/length,len(a&letters&q),len(unique&letters)/length,len(bag),len(ts),len(o)/50,
               len(pos)/max(1,len(terms)),sum(docs[z] for z in unique)/length,
               sum(float(p.start[j]) for j in pos),sum(float(p.end[j]) for j in pos),*role,
               sum(float(p.support[j]) for j in pos)/length,
               max((s for r,s in matches if not r.uncertain),default=0)]
        ans.append(feats+[f*int(neg) for f in feats]+[f*int('why' in raw) for f in feats[:8]])
    return np.array(ans,np.float32),paths

def inputs(p,opts,raw):
    f=fragments(p)
    z,paths=features(p,opts,f)
    x=np.column_stack((raw,z)).astype('f')
    return x-x.mean(0),paths

@lru_cache(3)
def load(name):
    with np.load(ROOT/name,allow_pickle=False) as z:return dict(z)
def project(x,h):
    x=((x-h['mean'])/h['scale']).clip(-5,5)
    return x@h['w']+np.tanh(x@h['a']+h['b'])@h['c']+h['bias']
