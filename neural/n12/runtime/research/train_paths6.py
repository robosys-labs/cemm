"""Train a path residual against a frozen option scorer on passage-disjoint training rows."""
from pathlib import Path
import os,sys
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='2')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np,torch
from torch import nn
from evidence_map import project,load
from option_review import get
from neuro_infer import head,ROOT
torch.manual_seed(615);torch.set_num_threads(2)
previous,cache=map(Path,sys.argv[1:])
z=np.load(previous/'options.npz');p=np.load(cache/'paths.npz');s=np.load(previous/'semantic.npz')
assert np.array_equal(p['meta'],z['meta']) and np.array_equal(z['meta'],s['meta'])
y,g,dev=p['meta'].T
raw=z['x'];h=head();q=(raw[:,:,:len(h['scale'])]/h['scale']).clip(-5,5)
legacy=q@h['linear']+np.tanh(q@h['hidden']+h['bias'])@h['out']
h=get();q=(raw[:,:,:len(h['scale'])]/h['scale']).clip(-5,5)
u=.45*legacy+.55*q@h['w']
base=.5*(.25*u+.75*project(raw,load('options4.npz')))+.5*project(np.concatenate([raw,s['x']],-1),load('options5.npz'))
b=torch.from_numpy(base).float()
labels=torch.tensor(y).long()
wt=torch.tensor(np.where(g,1.,6.)).float()
x=torch.from_numpy(p['x']).float()
idx=torch.tensor(np.where(dev==0)[0])
val=torch.tensor(np.where(dev==1)[0])
a,c=[np.where((dev==1)&(g==k))[0] for k in (0,1)]
class Residual(nn.Module):
    def __init__(self):
        super().__init__()
        self.projection=nn.Linear(26,18)
        self.score=nn.Linear(18,2)
        self.out=nn.Linear(18,1,bias=False)
    def forward(self,x):
        ok=x[:,:,:,0]
        h=torch.tanh(self.projection(x))
        rank=self.score(h)
        att=rank[:,:,:,0].masked_fill(ok==0,-1e4).softmax(-1)*ok
        pooled=(att.unsqueeze(3)*h).sum(2)
        return (att*rank[:,:,:,1]).sum(-1)+self.out(pooled).squeeze(-1)
net=Residual()
opt=torch.optim.AdamW(net.parameters(),lr=.008,weight_decay=.04)
def stats(z):
    nll=nn.functional.cross_entropy(z,labels[val],reduction='none')
    hit=(z.argmax(1)==labels[val]).float()
    return np.array([[float(nll[g[val.numpy()]==k].mean()),float(hit[g[val.numpy()]==k].mean())]for k in (0,1)])
print('base',stats(b[val]))
best=100
for e in range(24):
    for ids in idx[torch.randperm(len(idx))].split(384):
        residual=net(x[ids])
        opt.zero_grad()
        loss=nn.functional.cross_entropy(b[ids]+residual,labels[ids],reduction='none')
        loss=(wt[ids]*loss).mean()+.01*residual.var(1).mean()
        loss.backward();opt.step()
    with torch.no_grad():
        extra=net(x[val])
        for gain in [.25,.5,.75,1.]:
            summary=stats(b[val]+gain*extra);cost=summary[:,0]@[.35,.65]
            if cost<best:
                best=cost;result=(e,gain,summary)
                np.savez(ROOT/'paths6.npz',w=net.projection.weight.numpy().T,a=net.projection.bias.numpy(),
                  h=net.score.weight.numpy().T,b=net.score.bias.numpy(),u=net.out.weight.numpy()[0],gain=np.float32(gain))
print('selected',result)
