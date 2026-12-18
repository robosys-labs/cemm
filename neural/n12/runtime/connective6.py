"""Sentence-aware student. The role keys are hypotheses, never evidence admissions."""
import torch
from neuro_net import Grounder
from torch import nn
from torch.nn import functional as F

class Connected(Grounder):
    def __init__(self,n):
        super().__init__(n)
        self.bond=nn.Linear(128,32,bias=False)
        self.message=nn.Linear(128,128,bias=False)
        self.gate=nn.Linear(256,128)
        self.bridge=nn.Linear(128,1)
    @staticmethod
    def edges(p):
        # Match grammatical participants at distinct addresses, never pad or punctuation.
        valid=(p[:,:,0]!=0)&(p[:,:,4]!=5)
        name=(p[:,:,4]==2)|(p[:,:,4]==3)
        c=(p[:,:,6]==1)|(p[:,:,6]==3)
        sent=p[:,:,8].float()
        distance=sent[:,:,None]-sent[:,None,:]
        same=(p[:,:,None,1]==p[:,None,:,1])
        ok=valid&c&(name|(p[:,:,9]>=3))
        shared=same&(distance!=0)&ok[:,:,None]&ok[:,None,:]
        reference=(p[:,:,6]==6)[:,:,None]&name[:,None,:]&(distance>0)&(distance<=3)
        return shared,reference
    def forward(self,p,q,connect=True):
        p=p.long();q=q.long()
        pm=p[:,:,0].ne(0);qm=q[:,:,0].ne(0)
        x=self.read(self.embed(p))[0]
        y=self.read(self.embed(q))[0]
        eq=(p[:,:,None,1]==q[:,None,:,1])&qm[:,None]
        exact=(p[:,:,None,0]==q[:,None,:,0])&q[:,None,:,0].gt(1)
        links=eq.float()
        a=self.align(x)@y.transpose(1,2)/6+links*2
        a=a.masked_fill(~qm[:,None],-1e4)
        att=a.softmax(-1)@y
        qvec=self.qfocus(y).squeeze(-1).masked_fill(~qm,-1e4).softmax(-1)
        focus=(qvec[:,None]@y).expand_as(x)
        b=(eq&q[:,None,:,5].ge(15)).any(-1).float()
        avg=lambda n:F.avg_pool1d(b[:,None],n,1,n//2).squeeze(1)
        side=torch.stack((eq.any(-1),exact.any(-1),b,avg(7)*4,avg(21)*6,
             (links*qvec[:,None]).sum(-1),links[:,:,0],a.max(-1).values/5),-1)
        u=self.mix(torch.cat((x,att,x*att,focus,x*focus,side),-1))
        z=self.integrate(self.drop(u)*pm[...,None])[0]
        if connect:
            shared,pron=self.edges(p)
            admissible=shared|pron
            key=self.bond(z)
            score=(key@key.transpose(1,2))/6
            weights=score.masked_fill(~admissible,-1e4).softmax(-1)*admissible
            signal=weights@self.message(z)
            z=z+torch.sigmoid(self.gate(torch.cat((z,signal),-1)))*signal
        w=(self.query(z)@z.transpose(1,2))/7
        w=w.masked_fill(~pm[:,None],-1e4).softmax(-1)
        ctx=w@z
        m=self.mem(torch.cat((z,ctx,z*ctx),-1))
        h=self.solve(self.drop(m)*pm[...,None])[0]
        logits=self.out(torch.cat((z,h,u),-1)).float().masked_fill(~pm[...,None],-1e4)
        return logits,self.roles(h).float(),self.bridge(h).squeeze(-1).float()
