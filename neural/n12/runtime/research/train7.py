"""Fit on SQuAD training paragraphs only. Choose checkpoints on held-back training articles."""
from pathlib import Path
import sys,time,json,shutil
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import torch
import torch.nn.functional as F
from safetensors.torch import save_file
from student7 import Interpreter as Grounder
torch.set_num_threads(2)
torch.set_float32_matmul_precision('high')
dev='cuda' if torch.cuda.is_available() else 'cpu'
cache,dst=map(Path,sys.argv[1:3])
dst.mkdir(exist_ok=True)
seed=int(sys.argv[3]) if len(sys.argv)>3 else 317
torch.manual_seed(seed)
rng=np.random.default_rng(seed)
shutil.copyfile(cache/'vocab.json',dst/'vocab.json')
words=json.loads((cache/'vocab.json').read_text())
tokens=torch.as_tensor(np.fromfile(cache/'tokens.bin',np.int16).reshape(-1,10),device=dev)
index=np.load(cache/'index.npy')
index=np.column_stack([index,np.arange(len(index))])
train=index[index[:,6]==0];val=index[index[:,6]==1]
soft=torch.as_tensor(np.load(Path(sys.argv[4])/'soft.npy'),device=dev)
context=torch.as_tensor(np.load(dst/'contexts.npy',mmap_mode='c'),device=dev)
assert not context[val[:,7]].any()
assert (soft[val[:,7]]==-100).all()
prior=torch.tensor(np.load(Path(sys.argv[4])/'prior.npy'),device=dev)
print('prior',tuple(prior.shape),flush=True)
model=Grounder(len(words)+2).to(dev)
with torch.no_grad():
    model.emb[0].weight[2:]=prior[2:]*.88+.12*model.emb[0].weight[2:]
print('start',dev,len(train),len(val),sum(p.numel() for p in model.parameters()),flush=True)
batch=128 if dev=='cuda' else 32
epochs=10
def groups(rows):
    r=rows[np.argsort(rows[:,1]+rng.uniform(0,16,len(rows)))]
    batches=[r[i:i+batch] for i in range(0,len(r),batch)]
    rng.shuffle(batches)
    for z in batches:
        pmax=int(z[:,1].max());qmax=int(z[:,3].max())
        z=torch.as_tensor(z,device=dev).long()
        def get(col,n):
            ids=torch.arange(n,device=dev)[None,:]
            return tokens[(z[:,col,None]+ids).clamp_max(len(tokens)-1)]*(ids<z[:,col+1,None]).unsqueeze(2)
        yield get(0,pmax),get(2,qmax),z[:,4:6],z[:,7]
opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.005,fused=dev=='cuda')
iters=(len(train)+batch-1)//batch
sched=torch.optim.lr_scheduler.OneCycleLR(opt,max_lr=.0025,total_steps=iters*epochs,pct_start=.10,div_factor=5,final_div_factor=10)
def forward(p,q):
    with torch.autocast(device_type=dev,dtype=torch.bfloat16,enabled=dev=='cuda'):
        return model(p,q)
t=time.time()
best=-1
for e in range(epochs):
    model.train();losses=[]
    for j,(p,q,y,idx) in enumerate(groups(train)):
        opt.zero_grad(set_to_none=True)
        scores,roles,semantic=forward(p,q)
        row=torch.arange(len(y),device=dev)
        target=(p[:,:,8]==p[row,y[:,0],8][:,None]).float()
        loc=F.cross_entropy(scores[:,:,:2],y)
        # Native grammatical analysis supervises token roles. Source addresses supervise the evidence selector.
        aux=F.cross_entropy(roles.transpose(1,2),p[:,:,6].long(),ignore_index=0)
        ev=F.binary_cross_entropy_with_logits(scores[:,:,2],target,reduction='none')
        teacher=soft[idx,:scores.shape[1]].float()
        temperature=1.8
        ok=teacher.amax(dim=(1,2))>-90
        dist=-(teacher/temperature).softmax(1)*(scores[:,:,:2]/temperature).log_softmax(1)
        dist=dist.sum(1).mean(1)
        cost=.67*loc+.33*(dist*ok).mean()*temperature**2+.16*aux+.45*(ev*p[:,:,0].ne(0)).sum()/p[:,:,0].ne(0).sum()
        # Independent start/end competitors identify the currently failed bindings.
        # Only annotated training boundaries and offline latent targets give corrections.
        logits=scores[:,:,:2]
        truth=logits.gather(1,y[:,None]).squeeze(1)
        other=logits.detach().argmax(1)
        errors=other.ne(y)
        rival=logits.gather(1,other[:,None]).squeeze(1)
        contrast=(F.softplus(rival-truth+.4)*errors).mean()
        target_context=context[idx,:scores.shape[1]].float()
        valid=target_context.abs().sum(-1).gt(0)
        sem=1-F.cosine_similarity(semantic,target_context,dim=2)
        cost=cost+.12*contrast+1.6*(sem*valid).sum()/valid.sum().clamp_min(1)
        cost.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),4.)
        opt.step();sched.step()
        losses.append(cost.detach())
        if j in (0,100,400):print(e,j,round(float(cost),4),round(time.time()-t,2),flush=True)
    model.eval()
    hit=[]
    with torch.no_grad():
        for p,q,y,idx in groups(val):
            logits,_,_=forward(p,q)
            a=logits[:,:,0];b=logits[:,:,1]
            m=a.size(1)
            start=torch.arange(m,device=dev)[:,None]
            end=start+torch.arange(30,device=dev)
            v=(a[:,:,None]+b[:,end.clamp_max(m-1)]).masked_fill(end>=m,-1e4)
            top=v.flatten(1).argmax(1)
            hit.append(((top//30==y[:,0]) & (top//30+top%30==y[:,1])).float())
    acc=float(torch.cat(hit).mean())
    print('epoch',e+1,'loss',round(torch.stack(losses).mean().item(),3),'validation',round(acc,5),'seconds',round(time.time()-t,1),flush=True)
    if acc>best:
        best=acc
        save_file(model.state_dict(),dst/'student7.safetensors',metadata={'epoch':str(e+1),'valid':str(acc),'seed':str(seed)})
    else:
        if e>=7 and best-acc>.015:break
