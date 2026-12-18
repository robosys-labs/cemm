"""Comparative evidence for ordered and multi-sentence answers."""
import numpy as np
from functools import lru_cache
from neuro_infer import content,choice_features,ROOT,soft,head
from alignment import key,qwords

def matrix(p,opts):
    legacy=choice_features(p,opts)
    q=set(content(p.q))
    tokens=[key(t[0].casefold()) for t in p.ms]
    ix={}
    for k,w in enumerate(tokens):ix.setdefault(w,[]).append(k)
    passages=[set(tokens[i:j+1]) for i,j,s in p.spans]
    opt=[content(o) for o in opts]
    new=[]
    for j,ans in enumerate(opt):
        focus=set(ans)-q
        positions=[i for a in focus for i in ix.get(a,[])]
        other=set(t for k,terms in enumerate(opt) if k!=j for t in terms)
        distinct=focus-other
        def weight(t):return max((float(p.support[i]) for i in ix.get(t,[])),default=0)
        def avg(v):return sum(v)/max(len(v),1)
        def pair(a,b):
            return max((float(p.support[i])/(1+abs(i-k+1)) for i in ix.get(a,[]) for k in ix.get(b,[]) if i<k),default=0.)
        count=max(1,len(focus))
        qp=[k for t in q for k in ix.get(t,[])]
        starts=[k for k in positions if p.roles[k]==1]
        new.append([avg([weight(t) for t in focus]),min(map(weight,focus),default=0),
            avg([weight(t) for t in distinct]),avg([pair(a,b) for a,b in zip(ans,ans[1:])]),
            len({t for t in focus if t in ix})/count,
            sum(1/(1+len(ix[t])) for t in focus if t in ix)/count,
            len(set(ans)&passages[0])/max(1,len(ans)),
            max((float(p.start[i]+p.end[i]) for i in positions),default=0),
            max((float(p.support[k])/(1+abs(k-i)/8) for i in qp for k in positions),default=0),
            max((float(p.support[i]) for i in starts),default=0),
            float(bool(ans and ans[0] in ix)),float(bool(ans and ans[-1] in ix))])
    return np.column_stack([legacy,new]).astype('float32')

@lru_cache(maxsize=1)
def get():
    with np.load(ROOT/'options2.npz',allow_pickle=False) as f:return dict(f)
def rank(p,opts,trace=False):
    raw=matrix(p,opts)
    h=head();x=raw[:,:len(h['scale'])]
    x=((x-x.mean(0))/h['scale']).clip(-5,5)
    old=x@h['linear']+np.tanh(x@h['hidden']+h['bias'])@h['out']
    h=get()
    x=((raw-raw.mean(0))/h['scale']).clip(-5,5)
    new=x@h['w']
    from evidence_map import inputs,project,load
    x,paths=inputs(p,opts,raw)
    revised=project(x,load('options4.npz'))
    previous=.45*old+.55*new
    from semantic_options import semantics
    semantic=project(np.column_stack((x,semantics(p.text,p.q,opts))),load('options5.npz'))
    baseline=.5*(.25*previous+.75*revised)+.5*semantic
    from paths6 import relations
    data,indices=relations(p.text,p.q,opts,(p.ms,p.x))
    if not p.links:
        data[data[:,:,1]>0]=0
    params=load('paths6.npz')
    hidden=np.tanh(data@params['w']+params['a'])
    vals=hidden@params['h']+params['b']
    ok=data[:,:,0]
    a=np.where(ok>0,vals[:,:,0],-1e4)
    a=np.exp(a-a.max(1,keepdims=True))*ok
    weights=a/np.maximum(1e-8,a.sum(1,keepdims=True))
    correction=(weights*(vals[:,:,1]+hidden@params['u'])).sum(1)*params['gain']
    result=(soft(baseline+correction),int(raw[:,8].argmax()),int(raw[:,14].argmax()))
    if not trace:return result
    top=[ls[row.argmax()] if row.sum() else [] for ls,row in zip(indices,weights)]
    return result+(dict(path=paths,prior=int(previous.argmax()),evidence=int(revised.argmax()),
        connected=top,adjustment=correction.tolist(),before=int(baseline.argmax())),)
