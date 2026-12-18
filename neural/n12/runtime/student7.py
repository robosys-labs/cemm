"""Training-only contextual targets. Export only the boundary and role heads."""
from neuro_net import Grounder
import torch
from torch import nn
from torch.nn import functional as F
class Interpreter(Grounder):
    def __init__(self,n):
        super().__init__(n)
        self.semantic=nn.Linear(256,32)
        self.relative=nn.Linear(128,128,bias=False)
        self.compare=nn.Linear(128,128,bias=False)
        self.fuse=nn.Sequential(nn.Linear(384,128),nn.LayerNorm(128),nn.GELU())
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
        # Re-read the question after passage integration. Keep role order asymmetric.
        affinity=self.relative(z)@self.compare(y).transpose(1,2)/9
        response=affinity.masked_fill(~qm[:,None],-1e4).softmax(-1)@y
        z=z+self.fuse(torch.cat([z,response,z*response],-1))
        w=(self.query(z)@z.transpose(1,2))/7
        w=w.masked_fill(~pm[:,None],-1e4).softmax(-1)
        ctx=w@z
        m=self.mem(torch.cat((z,ctx,z*ctx),-1))
        h=self.solve(self.drop(m)*pm[...,None])[0]
        logits=self.out(torch.cat((z,h,u),-1)).float().masked_fill(~pm[...,None],-1e4)
        return logits,self.roles(h).float(),self.semantic(torch.cat([z,h],-1)).float()
