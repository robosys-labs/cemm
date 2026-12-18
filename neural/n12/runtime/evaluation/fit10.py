"""Fit only on frozen training IDs. No passage title, support label, ID or answer enters a feature."""
import os,sys,hashlib,json
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='3',MKL_NUM_THREADS='1')
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from concurrent.futures import ProcessPoolExecutor
from scoring import norm
from continuity import Context
from prose import split,cut_features
from nucleus.decoder import logits, refine
from alignment import domain

def build(d):
    text,q=d['text'],d['q']
    from activation import Recall
    from engine import Machine
    from session import Session
    from reading import charts_for
    m=Machine()
    m.retain(text)
    view=m.view(0)
    docs,charts,_=charts_for(view,'local')
    events=next(iter(docs.values()))
    c=Context(events,next(iter(charts.values())))
    recall=Recall(Session(view,docs,'local',charts),c,q)
    ws=c.words
    l,r,x,_,roles,contact=cut_features(ws,q)
    allowed=domain(ws,q,l,r,contact).mask
    l,r,x=l[allowed],r[allowed],x[allowed]
    if not len(l):return
    values=refine(x,logits(x))
    idx,features,_=c.features(q,l,r,x,values)
    features=np.column_stack((features,[recall.participant_features(l[i],r[i]) for i in idx]))
    ref={norm(a) for a in d['refs']}
    y=np.array([norm(text[ws[l[i]].start:ws[r[i]].end]) in ref for i in idx])
    if y.any():return features.astype('float32'),y

if __name__=='__main__':
    p=Path(sys.argv[1])/'fit7.jsonl'
    assert hashlib.sha256(p.read_bytes()).hexdigest()==json.loads(Path(__file__).with_name('frozen9.json').read_text())[p.name]
    training=p.read_text().splitlines()
    if '--single' not in sys.argv:
        adjacent=p.with_name('mix7.jsonl')
        assert hashlib.sha256(adjacent.read_bytes()).hexdigest()=='8c25ee727c90c6258476a07c57911e229b7dfcd7afacbb7ccca5604e7d7a8d0b'
        training+=adjacent.read_text().splitlines()
    with ProcessPoolExecutor(5) as pool:
        rows=[d for d in pool.map(build,map(json.loads,training),chunksize=4) if d is not None]
    from train_prose import export,HistGradientBoostingClassifier
    x=np.concatenate([row[0] for row in rows])
    y=np.concatenate([row[1] for row in rows])
    print('Training groups with an eligible reference',len(rows),x.shape,y.sum(),flush=True)
    learner=HistGradientBoostingClassifier(max_iter=155,max_leaf_nodes=15,max_depth=6,learning_rate=.075,
                       l2_regularization=2.5,min_samples_leaf=20,random_state=72,early_stopping=False)
    learner.fit(x,y)
    export(learner,x[::29],np.arange(x.shape[1]),'context10')


