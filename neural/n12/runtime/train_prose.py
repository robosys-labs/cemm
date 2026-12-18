"""Supervised fit on the archived development split only. Run from U5."""
import os
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='3',MKL_NUM_THREADS='1')
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from time import monotonic
import sys,json,numpy as np
from prose import words, split, cut_features
from scoring import norm
from sklearn.ensemble import HistGradientBoostingClassifier

def rows(d):
    text=d['text']
    w=words([dict(id=i+1,raw=s,meta=dict(start=a)) for i,(a,s) in enumerate(split(text))])
    l,r,x,g,_,_=cut_features(w,d['q'])
    refs={norm(s) for s in d['refs']}
    y=np.array([norm(text[w[i].start:w[j].end]) in refs for i,j in zip(l,r)])
    # Keep joint negatives across every passage, oversample short boundaries.
    if not y.any():return None
    rng=np.random.default_rng(sum(ord(c) for c in text[:50]))
    # Contrast the matched interval with the previous model's strongest competitors.
    # Mining sees only training passages. No pretrained reader is needed at inference.
    from nucleus.decoder import logits
    weak=logits(x,'previous')
    selected=np.argpartition(-weak,min(23,len(weak)-1))[:24]
    keep=y|(rng.random(len(y)) < (40/len(y)+.035/(r-l+1)))
    keep[selected]=True
    return x[keep],y[keep],g,d['split']
def export(model,x,cols,mode):
    nodes=[stage[0].nodes for stage in model._predictors]
    a=np.zeros((len(nodes),max(map(len,nodes)),4))
    for i,tree in enumerate(nodes):
        for j,node in enumerate(tree):
            if node['is_leaf']:a[i,j]=0,node['value'],j,j
            else:a[i,j]=cols[node['feature_idx']],node['num_threshold'],node['left'],node['right']
    out=Path('nucleus')/(mode+'.npz')
    np.savez_compressed(out,nodes=a,base=model._baseline_prediction.item(),depth=model.max_depth)
    from nucleus.decoder import logits
    ref=model.decision_function(x[:,cols])
    diff=abs(logits(x,mode)-ref).max()
    print(mode,'max diff',diff,flush=True)
    assert diff<1.e-8
if __name__=='__main__':
    start=monotonic()
    data=[json.loads(r) for r in open(sys.argv[1])]
    fit=[r for r in data if r['split']=='squad_fit' or r['split']=='mc_dev' and int(r['id'][1:])<=56]
    assert len(fit) in (1399,6963)
    if '--teach' in sys.argv:
        from curriculum import curriculum
        fit=fit+list(curriculum(fit))
    with ProcessPoolExecutor(5) as p:
        batches=[r for r in p.map(rows,fit,chunksize=12) if r is not None]
    x=np.concatenate([r[0] for r in batches])
    y=np.concatenate([r[1] for r in batches])
    g=batches[0][2]
    from collections import Counter
    sizes=Counter(r[3] for r in batches)
    wt=np.concatenate([np.full(len(r[0]),(max(sizes.values())/sizes[r[3]])**.5) for r in batches])
    print('family counts',sizes,flush=True)
    del batches
    print(sum(sizes.values()),'representable',x.shape,y.sum(),g,monotonic()-start,flush=True)
    model=HistGradientBoostingClassifier(learning_rate=.083,max_iter=190,max_leaf_nodes=25,max_depth=7,
        l2_regularization=1.5,min_samples_leaf=20,early_stopping=False,random_state=41)
    model.fit(x,y,sample_weight=wt)
    export(model,x[::57],np.arange(x.shape[1]),'joint')
    print(monotonic()-start,flush=True)
