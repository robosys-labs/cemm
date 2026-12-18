"""Fit a small shared option head. Input is restricted to the training split."""
from pathlib import Path
import sys,json,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from neuro_infer import predict,choice_features,ROOT
import numpy as np
import torch
from torch.nn import functional as F
torch.set_num_threads(1)
torch.manual_seed(403)
src=Path(sys.argv[1])
assert hashlib.sha256(src.read_bytes()).hexdigest()=='229f8ce9afa6231724a2f83362b49ebb8490a5d10983ab4ef6414e78f381e12c'
rows=list(map(json.loads,src.read_text().splitlines()))
features=[]
for i,r in enumerate(rows):
    assert r['split'].endswith('.train')
    features.append(choice_features(predict(r['text'],r['q']),r['options']))
    if i%200==0:print('questions',i,flush=True)
x=np.stack(features)
x=x-x.mean(1,keepdims=True)
scale=x.std((0,1)).clip(.035)
x=torch.tensor((x/scale).clip(-5,5))
y=torch.tensor([r['correct'] for r in rows])
d=x.shape[-1]
weights=dict(linear=torch.zeros(d),hidden=torch.randn(d,12)*.08,bias=torch.zeros(12),out=torch.zeros(12))
for v in weights.values():v.requires_grad_()
opt=torch.optim.AdamW(weights.values(),lr=.015,weight_decay=.05)
for i in range(90):
    opt.zero_grad()
    z=F.dropout(x,.18,True)
    scores=z@weights['linear']+torch.tanh(z@weights['hidden']+weights['bias'])@weights['out']
    loss=F.cross_entropy(scores,y,label_smoothing=.05)
    loss.backward()
    opt.step()
print('train',len(rows),'dimensions',d,'parameters',sum(v.numel() for v in weights.values()),flush=True)
np.savez(ROOT/'choices.npz',scale=scale,**{k:t.detach().numpy() for k,t in weights.items()})
