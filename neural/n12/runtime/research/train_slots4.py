"""Inverse renderings of the local engine contracts. No test passages."""
from pathlib import Path
import sys,random,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine import BUILTINS
from event_slots import vector,predicate,labels
from neuro_infer import ROOT
import torch
torch.manual_seed(413);torch.set_num_threads(2)
g=random.Random(413)
patterns=['A owned D I','A owns D I','A gave D I to B','A handed B D I','A lent D I to B',
    'A lent B D I','B received D I from A','D I was given to B by A','D I was handed to B by A',
    'A went to D B','A traveled to B','A moved to D B','A walked to D B to G','A went to B to G',
    'A reached D B','A visited D B','A was in D B','A is at B','A needed D I','A wanted to I',
    'A placed D I in D B','A put D I on D B','A carried D I to D B','A left her I at B','A forgot his I at B']
xs=[];ys=[]
for n in range(5200):
    pat=g.choice(patterns)
    w=[];l=[]
    for t in pat.split():
        k={'A':'actor','I':'item','B':'to','G':'goal'}.get(t,'skip')
        default={'D':g.choice(['a','the','an'])}.get(t,t)
        size=g.choice([1,1,1,2]) if t in ['A','B'] else g.randint(1,3)
        toks=(['entity']*size if k!='skip' else [default])
        if t=='G':toks=['get','a','permit']
        if t=='A' and pat.startswith('A') and g.random()<.23:toks=['she']
        for term in toks:w.append(term);l.append(labels.index(k))
    j,op=predicate(w)
    if op=='want' and 'to' in w:l[w.index('to')]=0
    contract={'owner':'observe','at':'observe','arrive':'move','leave':'place','past':'give','received':'give'}.get(op,op)
    if contract!='observe':
        required=set(BUILTINS[contract]['required'])
        assert required=={labels[y] for y in l if y and labels[y]!='goal'}
    xs.append(vector(w,j,op));ys.extend(l)
x=torch.tensor(np.concatenate(xs));y=torch.tensor(ys)
model=torch.nn.Sequential(torch.nn.Linear(x.shape[1],40),torch.nn.Tanh(),torch.nn.Linear(40,len(labels)))
optim=torch.optim.AdamW(model.parameters(),lr=.012)
for epoch in range(12):
    for ix in torch.randperm(len(y)).split(512):
        z=model(x[ix]);loss=torch.nn.functional.cross_entropy(z,y[ix]);optim.zero_grad();loss.backward();optim.step()
    if epoch in (0,5,11):print(epoch,float((model(x).argmax(1)==y).float().mean()),len(y),flush=True)
a,b,c,d=[t.detach().numpy() for t in model.parameters()]
np.savez(ROOT/'slots4.npz',a=a.T,b=b,c=c.T,d=d)
