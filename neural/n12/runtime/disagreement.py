"""Relative reliability from native decisions and anchored neural readings."""
from functools import lru_cache
import numpy as np
from neuro_infer import content,surface,ROOT
from exchange import features
from signals import encode
from alignment import key, qwords
from scoring import norm

def vector(p,d,a,base=0):
    i,j,_=p.spans[0];s=surface(p,i,j)
    other=p.logits*2-p.primary
    q=set(content(p.q));normal=norm(a)
    return [*features(p,d,a,base),
        other[:,0].argmax()==i,other[:,1].argmax()==j,len(p.ms)/200,
        bool(a and a in s),bool(a and s in a),len(set(content(a))&q)/max(1,len(q)),
        len(normal.split()),len(a)>0 and a[0].isupper(),any(c.isdigit() for c in a),
        p.text.casefold().count(s.casefold())>1,p.q.split()[0].lower()=='why',
        float(p.start[i]*p.end[j]),bool(d.get('operation'))]

def chains(p,choices):
    # Evidence shared by a question and an option through a third content term.
    q=set(content(p.q))
    groups={}
    for i,x in enumerate(p.x):
        t=key(p.ms[i][0].casefold())
        if len(t)>2 and t[0].isalnum():groups.setdefault(x[8],set()).add(t)
    units=list(groups.values())
    qrows=[(len(s&q)/max(1,len(q)),s) for s in units if s&q]
    prior=set(content(surface(p,*p.spans[0][:2])))
    feats=[]
    for ans in choices:
        a=set(content(ans));new=a-q
        z=max(1,len(new))
        links=[(len(new&s)/z,s) for s in units if s&new]
        pairs=[va*vq*min(1,len((sa&sq)-q-a)/2) for va,sa in links for vq,sq in qrows if sa!=sq]
        single=max((va*len(sa&q)/max(1,len(q)) for va,sa in links),default=0)
        feats.append([single,max(pairs,default=0),len(new&prior)/z,len(prior&new)/max(1,len(prior)),
                      min(4,len(links)),float(bool(new) and all(any(t in s for s in units) for t in new)),
                      (len(a)-len(new))/max(1,len(a)),len(a),len(set(qwords(ans))&{'no','not','never','none'})>0])
    return np.asarray(feats,float)
@lru_cache(1)
def readout():
    with np.load(ROOT/'agreement.npz',allow_pickle=False) as f:return dict(f)
def scores(x,prefix):
    h=readout()
    return ((np.asarray(x,float)-h[prefix+'mean'])/h[prefix+'scale']).clip(-5,5)@h[prefix+'w']+h[prefix+'bias']
def compare(p,d,native,base):
    logit=scores(vector(p,d,native,base),'span')
    return 1/(1+np.exp(-np.clip(logit,-18,18)))
