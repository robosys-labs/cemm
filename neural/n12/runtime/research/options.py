import sys,json,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from neuro_infer import predict,ROOT
from option_review import matrix
src=Path(sys.argv[1])
assert hashlib.sha256(src.read_bytes()).hexdigest()=='229f8ce9afa6231724a2f83362b49ebb8490a5d10983ab4ef6414e78f381e12c'
rows=list(map(json.loads,src.read_text().splitlines()))
x=[]
for i,r in enumerate(rows):
    assert r['split'].endswith('.train')
    x.append(matrix(predict(r['text'],r['q'],True),r['options']))
    if i%400==0:print('train',i,flush=True)
y=np.eye(4)[[r['correct'] for r in rows]]
x=np.stack(x).astype(float);x-=x.mean(1,keepdims=True)
scale=x.std((0,1)).clip(.04)
x=(x/scale).clip(-5,5)
w=np.zeros(x.shape[2])
for _ in range(14):
    p=np.exp(x@w);p/=p.sum(1,keepdims=True)
    g=(x*(p-y)[:,:,None]).sum((0,1))
    d=x-(x*p[:,:,None]).sum(1,keepdims=True)
    h=d.reshape(-1,len(w)).T@(p[:,:,None]*d).reshape(-1,len(w))
    w-=np.linalg.solve(h+55*np.eye(len(w)),g+55*w)
np.savez(ROOT/'options2.npz',w=w,scale=scale)
print('fit',len(rows),len(w))
