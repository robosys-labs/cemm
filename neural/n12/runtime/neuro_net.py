"""CEMM's local reading network. No pretrained embeddings, remote inference or external tokenizer."""
import torch
from torch import nn
from torch.nn import functional as F

class Grounder(nn.Module):
    def __init__(self,n,hidden=64):
        super().__init__()
        self.emb=nn.ModuleList(nn.Embedding(size,dim,padding_idx=0) for size,dim in
            [(n,80),(2049,16),(2049,12),(7,6),(25,8),(7,6),(4,4),(14,4)])
        self.drop=nn.Dropout(.15)
        d=hidden*2
        self.project=nn.Sequential(nn.Linear(136,d),nn.LayerNorm(d),nn.GELU())
        self.read=nn.GRU(d,hidden,bidirectional=True,batch_first=True)
        self.qfocus=nn.Linear(d,1)
        self.align=nn.Linear(d,d,bias=False)
        self.mix=nn.Sequential(nn.Linear(5*d+8,d),nn.LayerNorm(d),nn.GELU())
        self.integrate=nn.GRU(d,hidden,bidirectional=True,batch_first=True)
        self.query=nn.Linear(d,d,bias=False)
        self.mem=nn.Sequential(nn.Linear(3*d,d),nn.LayerNorm(d),nn.GELU())
        self.solve=nn.GRU(d,hidden,bidirectional=True,batch_first=True)
        self.out=nn.Sequential(nn.Linear(d*3,d),nn.GELU(),nn.Dropout(.12),nn.Linear(d,3))
        self.roles=nn.Linear(d,7)
    def embed(self,t):
        x=torch.cat([emb(t[...,i]) for emb,i in zip(self.emb,(0,2,3,4,5,6,7,9))],-1)
        return self.project(self.drop(x))*t[:,:,0].ne(0).unsqueeze(-1)
    def forward(self,p,q):
        p=p.long();q=q.long()
        pm=p[:,:,0].ne(0);qm=q[:,:,0].ne(0)
        x=self.read(self.embed(p))[0]
        y=self.read(self.embed(q))[0]
        eq=(p[:,:,None,1]==q[:,None,:,1])&qm[:,None]
        exact=(p[:,:,None,0]==q[:,None,:,0])&q[:,None,:,0].gt(1)
        key=eq&q[:,None,:,5].ge(15)
        links=eq.float()
        a=self.align(x)@y.transpose(1,2)/6+links*2
        a=a.masked_fill(~qm[:,None],-1e4)
        att=a.softmax(-1)@y
        qvec=self.qfocus(y).squeeze(-1).masked_fill(~qm,-1e4).softmax(-1)
        focus=(qvec[:,None]@y).expand_as(x)
        b=key.any(-1).float()
        avg=lambda n:F.avg_pool1d(b[:,None],n,1,n//2).squeeze(1)
        side=torch.stack((eq.any(-1),exact.any(-1),b,avg(7)*4,avg(21)*6,
             (links*qvec[:,None]).sum(-1),links[:,:,0],a.max(-1).values/5),-1)
        u=self.mix(torch.cat((x,att,x*att,focus,x*focus,side),-1))
        z=self.integrate(self.drop(u)*pm[...,None])[0]
        w=(self.query(z)@z.transpose(1,2))/7
        w=w.masked_fill(~pm[:,None],-1e4).softmax(-1)
        ctx=w@z
        m=self.mem(torch.cat((z,ctx,z*ctx),-1))
        h=self.solve(self.drop(m)*pm[...,None])[0]
        logits=self.out(torch.cat((z,h,u),-1)).float().masked_fill(~pm[...,None],-1e4)
        return logits,self.roles(h).float()
