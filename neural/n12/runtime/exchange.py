"""Learn when a passage span deserves review. No gold or identity features at inference."""
import numpy as np
from functools import lru_cache
from neuro_infer import surface,content,ROOT
from alignment import key,qwords,NEG,MODAL,denied,PRON
from signals import encode
import re

def features(p,d,native_answer='',base=0):
    i,j,score=p.spans[0]
    t=surface(p,i,j)
    a,b=p.ms[i].start(),p.ms[j].end()
    allowed=(a+base,b+base) in d.get('spans',())
    val=d.get('validation',{}).get('mode')
    group=p.x[i][8]
    ctx={key(w[0].casefold()) for k,w in enumerate(p.ms) if p.x[k][8]==group and not i<=k<=j}
    q=set(content(p.q));terms=set(content(t))
    overlap=len(ctx&q)/max(1,len(q))
    main=p.primary
    return [min(10,score-p.spans[min(1,len(p.spans)-1)][2]),p.start[i],p.end[j],p.support[i],
       p.support[j],p.support.max()-p.support[i],main[:,0].argmax()==i,main[:,1].argmax()==j,
       p.x[i][7]!=1,p.x[j][8]!=group,overlap,len(terms&q)/max(1,len(terms)),min(j-i,15),
       bool(t[0].isupper()),any(c.isdigit() for c in t),p.roles[i]==1,
       allowed,val=='withheld',val=='constrained',val=='filtered',bool(native_answer),
       encode(t)==encode(native_answer),d.get('state')=='scoped',d.get('state')=='unresolved']

@lru_cache(maxsize=1)
def weights():
    with np.load(ROOT/'exchange.npz',allow_pickle=False) as f:return dict(f)
def confidence(p,d,answer,base):
    h=weights()
    x=(np.array(features(p,d,answer,base))-h['mean'])/h['scale']
    return float(1/(1+np.exp(-np.clip(x@h['w']+h['b'],-20,20))))
