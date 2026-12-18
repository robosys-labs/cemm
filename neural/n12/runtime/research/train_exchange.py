"""Train a correctness estimator using articles excluded from the span gradients."""
from pathlib import Path
import sys,json,hashlib,concurrent.futures as cf,os
os.environ['OPENBLAS_NUM_THREADS']='1'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine import Machine
from questions import ask
from neuro_infer import predict,surface,ROOT
from exchange import features
from scoring import metric
import numpy as np
def extract(item):
    text,q=item
    m=Machine();m.retain(text)
    r=ask(m,q,0,audit=True)
    p=predict(text,q,True)
    return features(p,r.details or {},r.a if r.status=='guess' else ''),surface(p,*p.spans[0][:2])
if __name__=='__main__':
    src=Path(sys.argv[1])
    assert hashlib.sha256(src.read_bytes()).hexdigest()=='3527663986b8295af4f7fcdff1ba1ff3f72d07d61a20f487cb238a6ef92fd955'
    dataset=json.loads(src.read_bytes())
    rows=[(para['context'],qa['question'],[a['text'] for a in qa['answers']])
        for k,a in enumerate(dataset['data']) if k%31==0 for para in a['paragraphs'] for qa in para['qas']
        if len(para['context'])<3000 and len(qa['question'])<500]
    del dataset
    X=[];Y=[]
    with cf.ProcessPoolExecutor(4) as pool:
        inputs=[(t,q) for t,q,_ in rows]
        for i,((x,a),(_,_,refs)) in enumerate(zip(pool.map(extract,inputs,chunksize=8),rows,strict=True)):
            X.append(x);Y.append(metric(a,refs)[0])
            if i%500==0:print('article holdout',i,flush=True)
    x=np.array(X,float);y=np.array(Y,float)
    mean=x.mean(0);scale=x.std(0).clip(.15)
    x=np.c_[(x-mean)/scale,np.ones(len(x))]
    w=np.zeros(x.shape[1])
    for _ in range(15):
        p=1/(1+np.exp(-x@w))
        hess=x.T@(x*(p*(1-p))[:,None])+18*np.eye(len(w))
        w-=np.linalg.solve(hess,x.T@(p-y)+18*w)
    np.savez(ROOT/'exchange.npz',mean=mean,scale=scale,w=w[:-1],b=w[-1])
    print('training',len(x),'positive',sum(Y),'parameters',len(w))
