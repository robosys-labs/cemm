"""Regularized logistic forecasts of exactness. Only training-article disagreements are fitted."""
import sys,json,numpy as np
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from calibration8 import features
r=[z for z in map(json.loads,Path(sys.argv[1]).read_bytes().splitlines()) if not z['same']]
x=np.array([features(z['meta'])+[1] for z in r])
y=np.array([[z['raw'],z['native']] for z in r])
dev=np.array([z['dev'] for z in r])
def fit(x,y):
    w=np.zeros(x.shape[1]);reg=np.eye(len(w))*2;reg[-1,-1]=.01
    for _ in range(20):
        p=1/(1+np.exp(-x@w))
        w-=np.linalg.solve(x.T@((p*(1-p))[:,None]*x)+reg,x.T@(p-y)+reg@w)
    return w
weights=np.stack([fit(x[~dev],t) for t in y[~dev].T])
pred=1/(1+np.exp(-x[dev]@weights.T))
print('fit',sum(~dev),'validation',sum(dev),'hits',y[dev].sum(0),'brier',((y[dev]-pred)**2).mean(0),'constant',((y[dev]-y[~dev].mean(0))**2).mean(0))
(root/'weights/calibration8.json').write_text(json.dumps(weights.tolist(),indent=1))
