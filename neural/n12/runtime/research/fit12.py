"""Cross-branch training only on the archived training and development splits."""
import os,json,hashlib,sys
from pathlib import Path
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
import numpy as np,torch
torch.set_num_threads(1);torch.manual_seed(117)
p=Path('data11/sq.npz');data=np.load(p)
x,y,valid,diff=[data[k]for k in 'xyvc']
assert len(x)==2822 and x.shape[2]==40
learn=diff&~valid;hold=valid&diff
# Shared policy evidence, binned by each candidate's structural support and reliability.
def bucket(x):return (x[:,:,1]+2*x[:,:,2]+4*(x[:,:,4]>0)+8*x[:,:,8]+16*(x[:,:,6]>.65)).astype(int)
cells=np.zeros((2,32,2))
for i in np.flatnonzero(learn):
 for j,k in enumerate(bucket(x[i:i+1])[0]):cells[j,k]+=y[i,j],1
a=x.reshape(len(x),-1);mu=a[learn].mean(0);sd=a[learn].std(0).clip(.1)
inp=torch.tensor(((a-mu)/sd).clip(-4,4),dtype=torch.float32)
labels=torch.tensor(y,dtype=torch.float32)
net=torch.nn.Sequential(torch.nn.Linear(80,16),torch.nn.Tanh(),torch.nn.Linear(16,2))
opt=torch.optim.AdamW(net.parameters(),lr=.01,weight_decay=.1)
best=float('inf');stats={}
for i in range(1,101):
 opt.zero_grad()
 out=net(inp);loss=torch.nn.functional.binary_cross_entropy_with_logits(out[learn],labels[learn])
 loss.backward();opt.step()
 with torch.no_grad():
  pred=net(inp)[hold];dev=float(torch.nn.functional.binary_cross_entropy_with_logits(pred,labels[hold]))
  if dev<best:
   best=dev;w,b,v,c=[a.detach().numpy().copy() for a in net.parameters()]
   stats=dict(step=i,loss=dev,neural_only=int(y[hold,0].sum()),structured_only=int(y[hold,1].sum()),pair_hits=int(y[hold][np.arange(hold.sum()),pred.argmax(1).numpy()].sum()))
np.savez('N12/weights/pair12.npz',w=w,b=b,v=v,c=c,mu=mu,sd=sd,cells=cells)
stats.update(train=int(learn.sum()),dev=int(hold.sum()),sha=hashlib.sha256(p.read_bytes()).hexdigest(),train_conflicts=int((learn&(y[:,0]!=y[:,1])).sum()))
print(stats);Path('trial12/fit.json').write_text(json.dumps(stats,indent=2))
