from pathlib import Path
import sys,os
os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np,torch
from torch import nn
from neuro_infer import ROOT,head
from option_review import get
torch.manual_seed(714);torch.set_num_threads(2)
f=Path(sys.argv[1])
data=np.load(Path(sys.argv[2])/'options.npz')
X=data['x'];y,g,dev=data['meta'].T
extra=np.load(f/'semantic.npz')
assert np.array_equal(data['meta'],extra['meta'])
X=np.concatenate([X,extra['x']],axis=2)
train=dev==0
# MCTest receives higher weight so the larger RACE corpus cannot dominate.
weight=np.where(g,1.,6.)
mean=X[train].mean((0,1));scale=X[train].std((0,1)).clip(.045)
x=torch.tensor(((X-mean)/scale).clip(-5,5))
labels=torch.tensor(y).long()
wt=torch.tensor(weight,dtype=torch.float32)
class Net(nn.Module):
    def __init__(self,n):
        super().__init__();self.a=nn.Linear(n,24);self.c=nn.Linear(24,1);self.w=nn.Linear(n,1,bias=False)
    def forward(self,x):
        return (self.c(torch.tanh(self.a(x)))+self.w(x)).squeeze(-1)
model=Net(x.shape[-1])
opt=torch.optim.AdamW(model.parameters(),lr=.004,weight_decay=.06)
ix=np.where(train)[0]
best=100;weights={}
for epoch in range(16):
    for batch in torch.tensor(ix)[torch.randperm(len(ix))].split(512):
        loss=nn.functional.cross_entropy(model(x[batch]),labels[batch],reduction='none')
        loss=(loss*wt[batch]).mean()
        opt.zero_grad();loss.backward();opt.step()
    with torch.no_grad():
        logits=model(x)
        score=nn.functional.cross_entropy(logits,labels,reduction='none').numpy()
        a,b=[np.where((dev==1)&(g==k))[0] for k in (0,1)]
        h=.35*score[a].mean()+.65*score[b].mean()
        if h<best:
            best=h;ep=epoch
            weights={k:v.detach().numpy().copy() for k,v in dict(w=model.w.weight[0],a=model.a.weight.T,b=model.a.bias,c=model.c.weight[0],bias=model.c.bias[0]).items()}
        if epoch%5==0:print('epoch',epoch,'validation loss',h,flush=True)
np.savez(ROOT/'options5.npz',**weights,mean=mean,scale=scale)
from evidence_map import project
out=project(x.numpy()*scale+mean,dict(weights,mean=mean,scale=scale))
h=head();q=(X[:,:,:len(h['scale'])]/h['scale']).clip(-5,5)
z=q@h['linear']+np.tanh(q@h['hidden']+h['bias'])@h['out']
h=get();q=(X[:,:,:len(h['scale'])]/h['scale']).clip(-5,5)
base=.45*z+.55*q@h['w']
from evidence_map import load
base=.25*base+.75*project(data['x'],load('options4.npz'))
print('selected',ep,'dev sizes',len(a),len(b),'train sizes',[(train&(g==k)).sum() for k in (0,1)])
for ratio in (0,.25,.50,.75,1):
    logits=base*(1-ratio)+out*ratio
    print('blend',ratio,[(logits[idx].argmax(1)==y[idx]).mean() for idx in (a,b)])
