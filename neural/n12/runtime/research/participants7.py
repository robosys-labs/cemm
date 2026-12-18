"""Mask repeated explicit participants in training passages. The missing class competes at logit 0."""
from pathlib import Path
import os,sys,hashlib,json,time
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from check_panels import rows,digest
from antecedent7 import mentions,features,ROOT,scores
from dependency5 import parse
from grounded5 import scope_safe
from alignment import denied
from prose import split
import numpy as np
sq,d,cache=map(Path,sys.argv[1:])
assert digest(sq)=='3527663986b8295af4f7fcdff1ba1ff3f72d07d61a20f487cb238a6ef92fd955'
def key(t):return hashlib.sha256(''.join(c for c in t.casefold() if c.isalnum()).encode()).hexdigest()
f=cache/'participants.npz'
if not f.exists():
    exclude={key(x['text']) for k in ('sq','mc','race') for x in rows(d,k)}
    texts=[r['text'] for r in map(json.loads,(d/'teach.jsonl').read_bytes().splitlines()) if r['split'].endswith('.train')]
    texts.extend(r['context'] for k,a in enumerate(json.loads(sq.read_bytes())['data']) if k%31 for r in a['paragraphs'])
    seen=set();examples=[];target=[];dev=[];kinds=[]
    def add(items,g,t):
        if not items:return
        examples.append(items+[[0.]*18]*(6-len(items)));target.append(g);dev.append(held);kinds.append(t)
    for i,t in enumerate(texts):
        fingerprint=key(t)
        if fingerprint in exclude or fingerprint in seen:continue
        seen.add(fingerprint)
        held=int(fingerprint[:8],16)%8==0
        history={}
        for c in parse([(j,raw) for j,(_,raw) in enumerate(split(t),1)]):
            if denied(c.w) or not scope_safe(c):history={};continue
            curr=list(mentions(c))
            for x in curr:
                prior=sorted((h for h in history.values() if 0<c.site-h.site<=3),key=lambda z:(-z.site,z.i))[:6]
                def inputs(a):return [features(h,x.role,x.verb,x.other,c.site,x.group,len(a)) for h in a]
                idx=next((j for j,h in enumerate(prior) if h.name==x.name and h.group==x.group),None)
                if idx is not None:
                    add(inputs(prior),idx+1,1)
                    add(inputs(prior[:idx]+prior[idx+1:]),0,2)
                elif int(fingerprint[9:13],16)%25==0:add(inputs(prior),0,3)
            for x in curr:history[x.name]=x
        if i%3000==0:print(i,len(examples),flush=True)
    np.savez(f,x=np.array(examples,'f'),y=np.array(target),dev=np.array(dev),kind=np.array(kinds))
a=np.load(f);x=a['x'];y=a['y'];dev=a['dev'];kind=a['kind']
print('examples train,dev',np.bincount(kind[~dev]),np.bincount(kind[dev]),flush=True)
import torch
from torch import nn
torch.manual_seed(45);torch.set_num_threads(1)
net=nn.Sequential(nn.Linear(18,24),nn.Tanh(),nn.Linear(24,1))
opt=torch.optim.AdamW(net.parameters(),lr=.012)
X=torch.tensor(x);Y=torch.tensor(y,dtype=torch.long)
def logits(i):
    r=net(X[i]).squeeze(2).masked_fill(X[i].abs().sum(2)==0,-100)
    return torch.cat((torch.zeros(len(r),1),r),1)
train=np.where(~dev)[0];val=np.where(dev)[0];best=100
for epoch in range(45):
    for i in torch.tensor(train)[torch.randperm(len(train))].split(128):
        pred=logits(i);err=nn.functional.cross_entropy(pred,Y[i],reduction='none')
        # Failed matches and false attributions contribute a second gradient.
        loss=(err*(1+.5*(pred.detach().argmax(1)!=Y[i]))).mean()
        opt.zero_grad();loss.backward();opt.step()
    with torch.no_grad():
        loss=float(nn.functional.cross_entropy(logits(val),Y[val]))
        if loss<best:
            best=loss
            np.savez(ROOT/'participants7.npz',w=net[0].weight.numpy().T,a=net[0].bias.numpy(),u=net[2].weight.numpy().T,b=net[2].bias.numpy())
r=scores(x[dev]).reshape(-1,6);r[np.abs(x[dev]).sum(2)==0]=-100
pred=np.c_[np.zeros(len(val)),r].argmax(1)
for k in [1,2,3]:
    ok=kind[val]==k
    print(k,'correct',sum(pred[ok]==y[val][ok]),'of',sum(ok),'null',sum(pred[ok]==0),'wrong link',sum((pred[ok]!=0)&(pred[ok]!=y[val][ok])))
print('loss',best)
