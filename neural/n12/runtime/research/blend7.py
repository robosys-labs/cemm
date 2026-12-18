"""Select encoder blend using held-out SQuAD training articles only."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from neuro_infer import session
import numpy as np
c=Path(sys.argv[1])
x=np.fromfile(c/'tokens.bin',np.int16).reshape(-1,10)
meta=np.load(c/'index.npy');dev=meta[meta[:,6]==1]
out=np.zeros(7)
for i,(a,n,b,m,l,r,_) in enumerate(dev):
    args={'passage':x[None,a:a+n].astype('int64'),'question':x[None,b:b+m].astype('int64')}
    p,q,t=[session(name).run(None,args)[0][0,:,:2] for name in ('connected','student7','distilled')]
    u=np.arange(n)[:,None];v=u+np.arange(30)
    for h,z in enumerate([p,q,.75*p+.25*t,t,.25*p+.75*q,.75*p+.25*q,.5*p+.5*q]):
        scores=np.where(v<n,z[:,0,None]+z[v.clip(max=n-1),1],-1e5)
        j,k=divmod(int(scores.argmax()),30)
        out[h]+=int(j==l and j+k==r)
    if i%600==0:print(i,out,flush=True)
print(len(dev),out,out/len(dev))
