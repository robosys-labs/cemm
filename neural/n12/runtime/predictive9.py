"""Joint comparison of tentative completions. Scores never promote a reading to a world fact."""
import numpy as np
from functools import lru_cache
from types import SimpleNamespace
from collections import Counter,defaultdict
from bisect import bisect_right
import math
from dependency5 import lemma,parse
from neuro_infer import ROOT,surface,soft,content
from english9 import request,render,bound,ROLES,KINDS
from scoring import norm
from semantic_math.world9 import Memory
from alignment import DET,AUX,PRON,PREP
from english8 import review_scope
from semantic_math.completion import assess_scope
from port_english9 import defaults,cues,signature,qwords
@lru_cache(1)
def default():
    return Memory.load((ROOT/'world9.json').read_bytes())
@lru_cache(2)
def network(kind):
    with np.load(ROOT/('binding9-'+kind+'.npz'),allow_pickle=False)as d:return dict(d)
DYNAMIC=21
def project_port(node,doc,bank,query,text,options=False):
    features,audit=world_features(node,doc,bank)
    if not options:
        sig=signature(text,node,set(query.words)&set(qwords(text)))
        forecast=bank.ports.forecast(cues(query.text),sig) if hasattr(bank,'ports')else defaults().forecast(cues(query.text),sig)
        features+=forecast
        audit['request_lift']=round(float(forecast[1]),5)
        audit['kind_lift']=round(float(forecast[3]),5)
    return features,audit
def world_features(node,doc,bank):
    if not node:return [0.]*9,{}
    s=node[0];other=doc.byid.get(s.identity,())
    audit=bank.branch(s,other)
    row=[]
    for key in ('kind','future','previous'):
        p,n,lift=audit.get(key,(0,0,0))
        row.extend([p,math.log1p(n),lift])
    return row,audit
def make(p,options,probs,doc,bank):
    query=request(p.q);query.text=p.q
    q=query.keys;w=query.words;ms=p.ms
    forms=[lemma(z[0].casefold())for z in ms]
    by=defaultdict(list)
    for u,t in enumerate(forms):by[t].append(u)
    top=p.spans[0];s0=top[2]
    slotset={};items=[]
    if options:
        for index,text in enumerate(options):
            words=set(lemma(t)for t in content(text));indices=[u for k in words for u in by.get(k,())]
            focus=[u for u in indices if forms[u] not in q] or indices
            i=max(sorted(focus),key=lambda u:float(p.support[u]+p.start[u]+p.end[u]),default=None)
            items.append((i,i,index,text,math.log(max(float(probs[index]),1.e-8)),len(set(forms[u]for u in indices))/max(1,len(words))))
    else:
        for i,j,s in p.spans:
            txt=surface(p,i,j);key=norm(txt)
            if not key:continue
            if key in slotset:continue
            slotset[key]=len(items);items.append((i,j,len(items),txt,s,0))
    if not items:return None
    candidates=[];records=[];projections=[];ranges=[]
    # Local request agreement can reflect alternatives, not just the most frequent event.
    pool=defaultdict(set)
    for i,t in enumerate(forms):pool[p.x[i][8]].add(t)
    bests=[int(p.primary[:,k].argmax()) for k in (0,1)]+[int(p.secondary[:,k].argmax())for k in (0,1)]
    for i,j,k,txt,raw,cov in items:
        node=bound(doc,ms,i,j) if i is not None else None
        s=node[0] if node else None
        proj,audit=project_port(node,doc,bank,query,txt,options)
        projections.append(proj)
        known=i is not None
        if not known:i=j=top[0]
        words=set(forms[i:j+1])if not options else {lemma(t)for t in content(txt)}
        field=s.role if s else None;op=s.operator if s else None
        reach=s.reach if s else 'unknown'
        a=ms[i][0];b=ms[j][0];near=pool[p.x[i][8]]
        external=(near & q)-words
        root,heads,split,orphan,whole=[0]*5
        if node:
            _,c,idx=node
            # Count incoming/outgoing dependencies, independently of span token probability.
            left=ms[i].start();right=ms[j].end()
            origin=next(ms[z].start()for z in range(i,j+1)if doc.index.get(ms[z].start()) is node)-c.ms[idx].start()
            def inside(h):return 0<=h<len(c.ms)and left<=origin+c.ms[h].start()<right
            root=int(c.dep[idx]=='ROOT')
            for h in range(max(0,idx-(j-i)-1),min(len(c.w),idx+(j-i)+2)):
                if not inside(h):continue
                heads+=int(not inside(c.head[h])or c.head[h]==h)
                for child in c.children[h]:
                    if not inside(child):
                        split+=1;orphan+=c.dep[child] in ('compound','poss','nummod','amod','conj','cc')
            whole=1 if heads==1 and orphan==0 else 0
        rolefit=field in query.want
        same_pred=op in query.verbs
        signal=[known,bool(s),reach=='clear',reach in query.qualified,rolefit,same_pred,op in q,root,min(4,heads),min(4,split),min(4,orphan),whole,
             len(q&words)/max(1,len(words)),len(external)/max(1,len(q)),min(6,len(external)),len(q&near)/max(1,len(q)),
             min(6,len(doc.byid.get(s.identity,())))if s else 0, len(words),cov,
             *[float(field==r)for r in ROLES],*[float(bool(s) and s.kind==r)for r in KINDS],
             *[float(p.roles[i]==r)for r in (1,2,3,6)],
             float(p.support[i]),float(p.support[j]),float(p.start[i]),float(p.end[j]),float(p.bridge[i]),
             p.x[i][7]!=1,p.x[i][8]!=p.x[j][8],a[:1].isupper(),a[:1].isdigit(),bool(a and not a[0].isalnum()),
             bool(b and not b[-1].isalnum()),bool(i and ms[i-1][0][:1].isupper()),bool(j+1<len(ms)and ms[j+1][0][:1].isupper()),
             a.casefold()in DET,a.casefold()in PREP,any(t.isdigit()for t in txt),min(20,j-i),
             min(3,txt.count(',')),int(txt.count('(')!=txt.count(')')),min(5,len(txt)/15),float(i/len(ms))]
        if not options:
            signal+=[max(-12,raw-s0),k==0,min(k,8),bests[0]==i,bests[1]==j,bests[2]==i,bests[3]==j,
             i==top[0],j==top[1],i<=top[1] and j>=top[0],
             *[max(-12,float(m[i,0]-m[:,0].max())) for m in (p.primary,p.secondary)],
             *[max(-12,float(m[j,1]-m[:,1].max())) for m in (p.primary,p.secondary)]]
        else:signal+=[raw,float(probs[k])]
        candidates.append(signal)
        records.append(dict(role=field,predicate=op,site=s.site if s else 0,scope=reach,kind=s.kind if s else None,
              role_fit=rolefit,predicate_fit=same_pred,local=len(external),branch=audit,identity=s.identity if s else None,
              occurrence=s.occurrence if s else None,attached=bool(node)))
        ranges.append((i,j))
    return SimpleNamespace(items=items,query=query,matrix=np.asarray(candidates,'f'),dynamic=np.asarray(projections,'f'),audit=records,ranges=ranges,
             verbs=query.verbs,roles=sorted(query.want),qualified=query.qualified)
def infer(batch,kind,world=True):
    h=network(kind);x=np.column_stack((batch.matrix,batch.dynamic))
    x=((x-h['mean'])/h['scale']).clip(-5,5)
    i=-batch.dynamic.shape[1]
    if not world:x[:,i:]=0
    if world=='noTemporal':x[:,i+3:i+9 or None]=0
    if world=='noRequest' and kind=='sq':x[:,-12:]=0
    score=sum((np.tanh(x@h['A'+str(k)]+h['b'+str(k)])@h['w'+str(k)]+x@h['v'+str(k)])for k in range(len(h['seeds'])))/len(h['seeds'])
    return score
