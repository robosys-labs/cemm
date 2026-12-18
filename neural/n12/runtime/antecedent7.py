"""Masked participant recovery. No answer or question enters this model."""
import numpy as np
from functools import lru_cache
from semantic_options import reference
from neuro_infer import vocabulary,ROOT
from dependency5 import lemma
from grounded5 import label,usable
from alignment import PRON,denied
from dataclasses import dataclass

@dataclass(frozen=True,slots=True)
class Mention:
    site:int
    i:int
    name:str
    word:str
    group:str
    role:str
    verb:str
    raw:str
    other:str

def group(t):
    if t=='NNP':return 'named'
    if t=='NN':return 'single'
    if t in ('NNS','NNPS'):return 'plural'

def slots(c):
    for j,d in enumerate(c.dep):
        if d!='ROOT' or not c.tag[j].startswith('V'):continue
        subj=c.child(j,'nsubj','nsubjpass')
        obj=c.child(j,'dobj','obj')
        if subj is None:continue
        if c.dep[subj]=='nsubjpass':subj,obj=c.prep(j,'by'),subj
        yield j,subj,obj

def mentions(c):
    for j,a,b in slots(c):
        for i,k,r in [(a,b,'actor'),(b,a,'patient')]:
            if i is None or not group(c.tag[i]) or c.w[i] in PRON:continue
            raw=c.chunk(i,r=='patient');n=label(raw)
            if not usable(n):continue
            yield Mention(c.site,i,n,c.w[i],group(c.tag[i]),r,c.w[j],raw,label(c.chunk(k)) if k is not None else '')

def features(h,role,v,other,site,group_,count):
    vec=reference();vocab=vocabulary()
    x,y,z=[vec[vocab.get(w,1)] for w in (h.word,h.verb,v)]
    return [int(h.role=='actor'),int(role=='actor'),int(role==h.role),int(site-h.site==1),int(site-h.site==2),
        int(h.group==group_),int(group_=='named'),int(group_=='plural'),int(h.group=='named'),int(h.group=='plural'),
        int(bool(other and other==h.other)),int(lemma(v)==lemma(h.verb)),min(count,4)*.25,
        float(x@y),float(x@z),float(y@z),int(len(h.name.split())>1),int(h.name==other)]
@lru_cache(1)
def params():
    with np.load(ROOT/'participants7.npz',allow_pickle=False) as f:return dict(f)
def scores(x,p=None):
    if p is None:p=params()
    h=np.tanh(np.asarray(x,dtype='f')@p['w']+p['a'])
    return (h@p['u']+p['b']).reshape(-1)
