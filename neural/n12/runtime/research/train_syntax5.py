"""Local dependency, part of speech and argument-head learner."""
from pathlib import Path
import os,sys,json,time,random
os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1')
import torch,numpy as np
import torch.nn as nn
import torch.nn.functional as F
torch.manual_seed(8123);torch.set_num_threads(2)
torch.set_float32_matmul_precision('high')
src,out=map(Path,sys.argv[1:])
dev='cuda' if torch.cuda.is_available() else 'cpu'
schema=json.loads((src/'schema.json').read_text())
prior=torch.tensor(np.load(src/'prior.npy')[:,:48])
class Parse(nn.Module):
    def __init__(self):
        super().__init__()
        self.emb=nn.ModuleList([nn.Embedding.from_pretrained(prior,freeze=False,padding_idx=0)]+[
          nn.Embedding(n,d,padding_idx=0) for n,d in [(2049,16),(2049,8),(7,8),(25,8),(7,4),(14,4)]])
        self.layer=nn.GRU(96,64,bidirectional=True,batch_first=True)
        self.next=nn.GRU(128,64,bidirectional=True,batch_first=True)
        self.tags=nn.Linear(128,len(schema['tag'])+1)
        self.dep=nn.Linear(128,len(schema['dep'])+1)
        self.left=nn.Linear(128,48);self.right=nn.Linear(128,48)
        self.bias=nn.Embedding(33,1)
        self.drop=nn.Dropout(.20)
    def forward(self,x):
        embed=torch.cat([e(x[:,:,j]) for e,j in zip(self.emb,[0,2,3,4,5,6,9])],2)
        u=self.layer(self.drop(embed))[0]
        z=self.next(self.drop(u))[0]+u
        idx=torch.arange(x.shape[1],device=x.device)
        pair=self.left(z)@self.right(z).transpose(1,2)/6+self.bias((idx[None,:]-idx[:,None]).clip(-16,16)+16).squeeze(-1)
        pair=pair.masked_fill(~x[:,:,0].ne(0)[:,None,:],-1e4)
        return self.tags(self.drop(u)),self.dep(self.drop(z)),pair
model=Parse().to(dev);rng=np.random.default_rng(564)
raw=torch.tensor(np.fromfile(src/'graph.bin',dtype=np.int16).reshape(-1,13),device=dev)
index=np.load(src/'syntax.npy')
train=index[index[:,2]==0];val=index[index[:,2]==1]
def batch(z,training=False):
    order=np.argsort(z[:,1]+rng.uniform(0,9,len(z)))
    groups=[order[j:j+320] for j in range(0,len(z),320)]
    if training:rng.shuffle(groups)
    for group in groups:
        n=int(z[group,1].max())
        p=torch.tensor(z[group],device=dev).long();ix=torch.arange(n,device=dev)[None,:]
        rows=raw[(p[:,0,None]+ix).clamp_max(len(raw)-1)].long()
        mask=ix<p[:,1,None]
        yield rows[:,:,:10]*mask[:,:,None],rows[:,:,10:].masked_fill(~mask[:,:,None],-100)
print('training sentences',len(train),'validation',len(val),'parameters',sum(t.numel() for t in model.parameters()),flush=True)
opt=torch.optim.AdamW(model.parameters(),lr=.003,weight_decay=.008,fused=dev=='cuda')
epochs=8
sched=torch.optim.lr_scheduler.OneCycleLR(opt,max_lr=.004,total_steps=((len(train)+319)//320)*epochs,pct_start=.10)
best=-1;start=time.time()
for e in range(epochs):
    model.train()
    for x,y in batch(train,True):
        opt.zero_grad(set_to_none=True)
        with torch.autocast(device_type=dev,dtype=torch.bfloat16,enabled=dev=='cuda'):
            outputs=model(x)
            cost=sum(F.cross_entropy(z.transpose(1,2),y[:,:,i]) for i,z in enumerate(outputs))
        cost.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),4.);opt.step();sched.step()
    model.eval();hits=[]
    with torch.no_grad():
        for x,y in batch(val):
            mask=y[:,:,0]!=-100
            hits.append(torch.stack([(z.argmax(2)==y[:,:,i])[mask] for i,z in enumerate(model(x))],1).float())
        acc=torch.cat(hits).mean(0).cpu().numpy()
        print(e+1,acc,round(time.time()-start,2),flush=True)
        if acc.sum()>best:
            best=acc.sum();state={k:v.detach().cpu().clone() for k,v in model.state_dict().items()}
model=model.cpu().eval();model.load_state_dict(state)
axes={k:{0:'batch',1:'length'} for k in ['text','tags','deps','arcs']};axes['arcs'][2]='length'
sample=torch.ones((1,12,10),dtype=torch.long)
torch.onnx.export(model,sample,str(out/'syntax5.onnx'),input_names=['text'],output_names=['tags','deps','arcs'],dynamic_axes=axes,opset_version=17,dynamo=False)
(out/'schema5.json').write_text(json.dumps(schema))
import onnxruntime as ort
s=ort.InferenceSession(str(out/'syntax5.onnx'),providers=['CPUExecutionProvider'])
for n in [7,38,82]:
    x=torch.ones(3,n,10,dtype=torch.long)
    actual=s.run(None,{'text':x.numpy()})
    diff=max(np.max(abs(a-z.detach().numpy())) for a,z in zip(actual,model(x)))
    print('export',n,diff)
    assert diff<.003
