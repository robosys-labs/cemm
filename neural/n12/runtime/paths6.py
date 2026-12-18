"""Score candidate evidence paths. Only projected identities can participate in native proof."""
import numpy as np
from collections import Counter,defaultdict
from alignment import key,NEG,MODAL,PRON,AUX,DET,PREP,denied,qwords
from neuro_features import encode_text,lex
from semantic_options import STOP,reference
from neuro_infer import vocabulary

ignore=STOP|set('that also some all one would could have following about according us author passage statement text true each from after before very them their him his hers two into there had been just'.split())
def terms(words):return {key(t) for t in words if t and t[0].isalnum() and t not in ignore}
def unit(x):return x/np.maximum(1e-6,np.linalg.norm(x,axis=-1,keepdims=True))
def relations(text,q,opts,encoded=None):
    vocab=vocabulary()
    ms,x=encoded if encoded else encode_text(text,vocab)
    by=defaultdict(list)
    for m,r in zip(ms,x):by[r[8]].append((lex(m[0]),r))
    sites=[];bags=[];people=[];subjects=[];objects=[];negative=[];weak=[];pron=[];con=[];vec=[];titles=[]
    emb=reference()
    for site,pairs in by.items():
        words=[w for w,_ in pairs];bag=terms(words)
        if not bag:continue
        sites.append(site);bags.append(bag)
        titles.append({key(w) for w,r in pairs if r[4] in (2,3)}&bag)
        subjects.append({key(w) for w,r in pairs if r[6]==1}&bag)
        objects.append({key(w) for w,r in pairs if r[6]==3}&bag)
        negative.append(denied(words));weak.append(bool(MODAL&set(words)))
        pron.append(bool(PRON&set(words[:5])))
        con.append(bool(set(words)&{'because','since','therefore','so','then','instead','but','thus','however','finally'}))
        vec.append(emb[[r[0] for w,r in pairs if key(w) in bag]].sum(0))
        if len(sites)>=64:break
    out=np.zeros((len(opts),8,26),np.float32)
    paths=[[] for _ in opts]
    if not bags:return out,paths
    query=qwords(q);qs=terms(query)
    n=len(sites)
    counts=Counter(t for a in bags for t in a)
    opts_terms=[terms(qwords(o)) for o in opts]
    freq=Counter(t for a in opts_terms for t in a)
    def wordvec(words):return unit(emb[[vocab.get(w,1) for w in words if w not in ignore] or [1]].sum(0))
    sent=unit(np.stack(vec))
    query_sim=sent@wordvec(query)
    cov=[len(qs&a)/max(len(qs),1) for a in bags]
    edge=defaultdict(list)
    for i in range(n):
        if cov[i]==0:continue
        for j in range(max(0,i-8),min(n,i+9)):
            if i==j:continue
            shared=bags[i]&bags[j]
            name=titles[i]&titles[j]
            transition=j==i+1 and (pron[j] or con[j]) and len(titles[i])==1
            if shared or transition:edge[j].append((i,shared,name,transition))
    inverted=bool(set(query)&(NEG|{'except','least','false','incorrect','wrong'}))
    for oi,(answer,bag) in enumerate(zip(opts,opts_terms)):
        a=bag-qs or bag
        if not a:continue
        option=qwords(answer);optneg=denied(option)
        sim=sent@wordvec(option)
        cand=[]
        for j,b in enumerate(bags):
            hits=a&b;coverage=len(hits)/len(a)
            for i,shared,name,ref in [(j,set(),set(),False)]+(edge[j] if hits else []):
                cross=i!=j
                bridge=shared-a-qs
                if cross and not (bridge or ref or name-qs-a):continue
                rare=max((1/counts[t] for t in bridge),default=0)
                role=bool(objects[i]&subjects[j]&bridge or subjects[i]&objects[j]&bridge)
                focus=cov[i] if cross else cov[j]
                rank=(.45*coverage+.33*focus+.12*float(sim[j])+.1*float(query_sim[i])
                    +.1*rare+.08*role-.015*abs(i-j))
                features=[1,cross,coverage,focus,cov[j],len((bags[i]|b)&qs)/max(1,len(qs)),
                    len(hits&{t for t in a if freq[t]==1})/len(a),len(hits&subjects[j])/len(a),
                    len(hits&objects[j])/len(a),sum(1/counts[t] for t in hits)/len(a),
                    bool(name&bridge),role,rare,ref,con[j],negative[j]!=optneg,weak[j],1/(1+abs(i-j)),
                    query_sim[i],query_sim[j],sim[i],sim[j],coverage*focus,
                    float(query_sim[i])*sim[j],int(inverted)*coverage,int(inverted)*sim[j]]
                cand.append((rank,features,[sites[i],sites[j]] if cross else [sites[j]]))
        for t,(_,features,path) in enumerate(sorted(cand,key=lambda z:-z[0])[:8]):
            out[oi,t]=features;paths[oi].append(path)
    return out,paths
