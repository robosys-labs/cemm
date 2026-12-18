"""Compare each alternative to each source clause, including nonliteral matches."""
from functools import lru_cache
from neuro_infer import ROOT,vocabulary
from evidence_map import project,load
from neuro_features import TOKEN
from alignment import DET,PRON,AUX,PREP
import numpy as np,re
STOP=DET|PRON|AUX|PREP|{'and','or','so','what','which','where','how','when','why','who','his','its','my','their','your','our','this','them','as','do','that','also'}
@lru_cache(1)
def reference():
    p=load('lexicon5.npz')['table'].astype('f')
    return p/np.maximum(np.linalg.norm(p,axis=1,keepdims=True),1)
def semantics(text,q,opts):
    lookup=vocabulary();vec=reference()
    def terms(t):
        return [w for w in TOKEN.findall(t.lower()) if w[0].isalnum() and w not in STOP]
    def unit(x):return x/np.maximum(1.e-6,np.linalg.norm(x,axis=-1,keepdims=True))
    def embed(words):return vec[[lookup.get(w,1) for w in words]]
    qs=terms(q);qset=set(qs)
    src=[terms(s) for s in re.split(r'[!?.;\n]+',text)]
    src=[s for s in src if s] or [['']]
    table=embed([w for s in src for w in s])
    ix=np.cumsum([0]+list(map(len,src)))[:-1]
    sent=unit(np.add.reduceat(table,ix,axis=0))
    qv=embed(qs or [''])
    qsim=sent@unit(qv.sum(0))
    attention=np.maximum(0,(table@qv.T).max(1))
    qa=np.add.reduceat(attention,ix)/np.maximum(1,np.array(list(map(len,src))))
    focus=np.maximum(qsim,qa)
    prior=unit(sent.sum(0));peak=int(focus.argmax())
    ctx=set(w for s in src for w in s)
    out=[]
    for option in opts:
        words=terms(option);new=[w for w in words if w not in qset]
        a=embed(new or words or [''])
        av=unit(a.sum(0));q=unit(qv.sum(0))
        sim=sent@av
        align=(table@a.T).clip(0,1)
        coverage=np.maximum.reduceat(align,ix,axis=0).mean(1)
        target=focus+coverage
        unknown=[w for w in new if w not in ctx]
        partial=embed(unknown or [''])
        agreement=(table@partial.T).max(0)
        out.append([sim.max(),sim.mean(),sim[peak],sim.min(),coverage.max(),coverage[peak],float(coverage.mean()),
            (focus*coverage).max(),(focus*sim).max(),(focus+sim).max(),target.max(),
            align.max(0).mean(),align.max(0).min(),np.mean(a@q),np.max(a@q),av@q,av@prior,
            np.max(a@prior),np.max(sent@unit(av+q)),np.max(sent@unit(a.sum(0)+qv.sum(0))),
            agreement.max(),agreement.mean(),len(unknown),len(unknown)/max(1,len(new)),
            sum(w in lookup for w in new)/max(1,len(new))])
    z=np.array(out,'f')
    return z-z.mean(0)
