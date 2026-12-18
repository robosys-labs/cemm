import os,sys,json,hashlib,concurrent.futures as cf
os.environ.update(OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from joint_review import vectors
from neuro_infer import ROOT,predict,surface
from engine import Machine
from questions import ask
from scoring import metric
def extract(z):
    t,q,refs,dev=z
    m=Machine();m.retain(t)
    a=ask(m,q,0,audit=True)
    p=predict(t,q,True)
    native=a.a if a.status=='guess' else ''
    x,valid=vectors(p,a.details or {},native)
    opts=[surface(p,i,j) for i,j,_ in p.spans[:5]]
    opts+=['']*(5-len(opts))+[native]
    return (x,valid,np.array([metric(y,refs)[0] for y in opts]),dev)
if __name__=='__main__':
    sq,f=map(Path,sys.argv[1:])
    assert hashlib.sha256(sq.read_bytes()).hexdigest()=='3527663986b8295af4f7fcdff1ba1ff3f72d07d61a20f487cb238a6ef92fd955'
    cases=[(p['context'],q['question'],[a['text'] for a in q['answers']],(k//31)%5==0)
        for k,a in enumerate(json.loads(sq.read_bytes())['data']) if k%31==0 for p in a['paragraphs']
        for q in p['qas'] if len(p['context'])<3000 and len(q['question'])<500]
    cache=f/'review.npz'
    if not cache.exists():
        with cf.ProcessPoolExecutor(5) as pool:
            results=[]
            for i,r in enumerate(pool.map(extract,cases,chunksize=6)):
                if i%500==0:print('review',i,flush=True)
                results.append(r)
        np.savez(cache,**dict(zip(['x','valid','labels','dev'],map(np.stack,zip(*results)))))
    h=np.load(cache)
    import torch
    from torch import nn
    torch.set_num_threads(2);torch.manual_seed(841)
    dev=h['dev'];valid=h['valid'];labels=h['labels'];raw=h['x']
    train=(~dev)[:,None]&valid
    mu=raw[train].mean(0);sd=raw[train].std(0).clip(.1)
    x=torch.tensor(((raw-mu)/sd).clip(-5,5));y=torch.tensor(labels).float()
    model=nn.Sequential(nn.Linear(x.shape[-1],18),nn.Tanh(),nn.Linear(18,1))
    opt=torch.optim.AdamW(model.parameters(),lr=.006,weight_decay=.05)
    best=100
    for epoch in range(35):
        for ix in torch.tensor(np.where(~dev)[0])[torch.randperm(sum(~dev))].split(128):
            z=model(x[ix]).squeeze(2)
            loss=nn.functional.binary_cross_entropy_with_logits(z[valid[ix]],y[ix][valid[ix]])
            opt.zero_grad();loss.backward();opt.step()
        with torch.no_grad():
            mask=dev[:,None]&valid
            z=model(x).squeeze(2)
            loss=float(nn.functional.binary_cross_entropy_with_logits(z[mask],y[mask]))
            if loss<best:
                a,b,c,d=[t.detach().numpy().copy() for t in model.parameters()]
                weights=dict(mean=mu,scale=sd,a=a.T,b=b,c=c[0],bias=d[0],w=np.zeros(len(mu),'f'))
                best=loss;ep=epoch;pred=z.sigmoid().numpy()*valid
    np.savez(ROOT/'review4.npz',**weights)
    print('train',sum(~dev),'validation',sum(dev),'epoch',ep,'loss',best)
    for gap in (0,.10,.20,.30,.50,1):
        ix=pred.argmax(1);ix[pred.max(1)<pred[:,0]+gap]=0
        score=labels[np.arange(len(dev)),ix]
        print(gap,int(score[dev].sum()),'won',int((score&~labels[:,0]&dev).sum()),'lost',int((~score&labels[:,0]&dev).sum()))
