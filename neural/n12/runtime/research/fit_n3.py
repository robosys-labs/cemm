import os,sys,hashlib,json,concurrent.futures as cf
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from engine import Machine
from questions import ask
from neuro_infer import predict,ROOT,surface
from option_review import matrix
from disagreement import vector,chains
from scoring import metric
def extract(x):
    t,q,opt=x
    p=predict(t,q,True)
    if opt:
        z=np.column_stack([matrix(p,opt),chains(p,opt)])
        return z-z.mean(0),None
    m=Machine();m.retain(t)
    r=ask(m,q,0,audit=True)
    a=r.a if r.status=='guess' else ''
    return vector(p,r.details or {},a),(a,surface(p,*p.spans[0][:2]))
def train(x,y,mode,weights):
    x=np.asarray(x,float);y=np.asarray(y,float)
    axis=(0,1) if mode=='option' else 0
    mu=x.mean(axis);sd=x.std(axis).clip(.075)
    x=((x-mu)/sd).clip(-5,5)
    if mode=='span':x=np.c_[x,np.ones(len(x))]
    solved=[]
    for t in ([y] if mode=='option' else y.T):
        w=np.zeros(x.shape[-1])
        for j in range(12):
            if mode=='option':
                p=np.exp(x@w);p/=p.sum(1,keepdims=True)
                g=(x*(p-t)[:,:,None]).sum((0,1))
                d=x-(x*p[:,:,None]).sum(1,keepdims=True)
                h=d.reshape(-1,len(w)).T@(p[:,:,None]*d).reshape(-1,len(w))
            else:
                p=1/(1+np.exp(-x@w));g=x.T@(p-t)
                h=x.T@(x*(p*(1-p))[:,None])
            reg=35 if mode=='option' else 15
            w-=np.linalg.solve(h+reg*np.eye(len(w)),g+reg*w)
        solved.append(w)
    w=np.stack(solved).T
    weights.update({mode+'mean':mu,mode+'scale':sd,mode+'w':w[:-1] if mode=='span' else w[:,0],
                    mode+'bias':w[-1] if mode=='span' else np.array(0.)})
if __name__=='__main__':
    sq,mc=map(Path,sys.argv[1:3])
    assert hashlib.sha256(sq.read_bytes()).hexdigest()=='3527663986b8295af4f7fcdff1ba1ff3f72d07d61a20f487cb238a6ef92fd955'
    assert hashlib.sha256(mc.read_bytes()).hexdigest()=='229f8ce9afa6231724a2f83362b49ebb8490a5d10983ab4ef6414e78f381e12c'
    rows=[(p['context'],q['question'],None,[a['text'] for a in q['answers']]) for k,a in enumerate(json.loads(sq.read_bytes())['data'])
        if k%31==0 for p in a['paragraphs'] for q in p['qas'] if len(p['context'])<3000 and len(q['question'])<500]
    opts=[(r['text'],r['q'],r['options'],r['correct']) for r in map(json.loads,mc.read_text().splitlines()) if r['split'].endswith('.train')]
    weights={}
    with cf.ProcessPoolExecutor(4) as pool:
        for mode,data in [('option',opts),('span',rows)]:
            X=[];Y=[]
            for i,((x,answers),r) in enumerate(zip(pool.map(extract,[z[:3] for z in data],chunksize=8),data,strict=True)):
                X.append(x)
                if mode=='option':Y.append(np.eye(4)[r[3]])
                else:Y.append([metric(a,r[3])[0] for a in answers])
                if i%500==0:print(mode,i,flush=True)
            print(mode,len(X),np.shape(X),np.sum(Y,0),flush=True)
            train(X,Y,mode,weights)
    np.savez(ROOT/'agreement.npz',**weights)
