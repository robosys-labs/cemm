"""Listwise conditional choice on frozen training proposals. Hold out whole articles and stories."""
from induce9 import *
import numpy as np,torch
from torch import nn
torch.set_num_threads(2)
from predictive9 import DYNAMIC
def fit(k):
 DYNAMIC=21 if k=='sq' else 9
 raw=np.load(D/(k+'.npz'));x,y,mask,h,val,origin,panel=map(raw.__getitem__,('x','y','mask','h','val','origin','panel'))
 twin=x.copy();twin[:,:,-DYNAMIC:]=h
 arr=x[mask&~val[:,None]]
 mu=arr.mean(0);sd=arr.std(0).clip(.08)
 normalize=lambda z:((z-mu)/sd).clip(-5,5)
 x=normalize(x);twin=normalize(twin);blank=x.copy();blank[:,:,-DYNAMIC:]=0
 train=~val&y.any(1);valid=val&y.any(1)
 xt,yt,active=map(torch.tensor,(x,y,mask))
 seeds=[992,421,390,825,86,102]
 state=dict(mean=mu,scale=sd,seeds=seeds);results=[]
 for i,seed in enumerate(seeds):
  torch.manual_seed(seed)
  n=x.shape[-1]
  a=nn.Linear(n,24);b=nn.Linear(24,1,bias=False);skip=nn.Linear(n,1,bias=False)
  layers=[a,b,skip]
  def run(t):return (b(torch.tanh(a(t)))+skip(t)).squeeze(-1)
  opt=torch.optim.AdamW([w for l in layers for w in l.parameters()],lr=.008,weight_decay=.12)
  best=1e9;ids=torch.tensor(np.where(train)[0])
  for epoch in range(36):
   for sel in ids[torch.randperm(len(ids))].split(128):
    z=xt[sel].clone()
    z[torch.rand(len(z))<.25,:,-DYNAMIC:]=0
    loss=nn.functional.cross_entropy(run(z).masked_fill(~active[sel],-1e4),yt[sel].argmax(-1))
    opt.zero_grad();loss.backward();opt.step()
   with torch.no_grad():
    logits=run(xt[valid]).masked_fill(~active[valid],-1e4)
    loss=float(nn.functional.cross_entropy(logits,yt[valid].argmax(-1)))
    if loss<best:
     best=loss;ep=epoch
     for name,t in [('A',a.weight.T),('b',a.bias),('w',b.weight[0]),('v',skip.weight[0])]:state[name+str(i)]=t.detach().numpy().copy()
  results.append([ep,best])
 np.savez(W/('binding9-'+k+'.npz'),**state)
 def forecast(x):
  return np.where(mask,np.mean([np.tanh(x@state['A'+str(i)]+state['b'+str(i)])@state['w'+str(i)]+x@state['v'+str(i)]for i in range(len(seeds))],0),-1e6)
 ix=np.arange(len(x));base=y[ix,origin].astype(bool)
 out=dict(n=len(y),eligible_training=int(train.sum()),valid=int(val.sum()),valid_with_target=int(valid.sum()),checkpoints=results,series=[])
 for mode,inputs0 in [('blank',blank),('quarter',twin),('full',x)]:
  vals=forecast(inputs0);top=vals.argmax(1);margin=vals[ix,top]-vals[ix,origin]
  for threshold in [0,.10,.25,.5,.75,1,1.5,2,3]:
   changed=np.where(margin>threshold,top,origin)
   hit=y[ix,changed].astype(bool)
   for part in sorted(set(panel)):
    sel=val&(panel==part)
    score=dict(part=str(part),mode=mode,margin=threshold,n=int(sel.sum()),base=int(base[sel].sum()),correct=int(hit[sel].sum()),won=int((sel&hit&~base).sum()),lost=int((sel&base&~hit).sum()))
    out['series'].append(score)
    if mode=='full':print(score,flush=True)
 return out
if __name__=='__main__':
 (D/'selection.json').write_text(json.dumps({k:fit(k)for k in ['sq','opt']},indent=1))
