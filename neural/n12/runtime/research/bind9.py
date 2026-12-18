from induce9 import *
from predictive9 import make,default,soft,surface,DYNAMIC
from english9 import render,split
from neuro_features import encode_text
from neuro_infer import vocabulary
from scoring import metric
import numpy as np
from types import SimpleNamespace
def build():
 bank=default();small=Memory.load((D/'quarter.json').read_bytes())
 from port_english9 import PortModel
 small.ports=PortModel.load((D/'ports-quarter.json').read_bytes())
 tasks=list(map(json.loads,(D/'tasks.jsonl').read_bytes().splitlines()))
 reserved={x['tid']for x in tasks};assert not bank.fixed&reserved
 docs={r['tid']:(r['text'],a)for r,a in inputs()if r['tid'] in reserved}
 out=defaultdict(list);recent=None;start=time.time()
 with gzip.open(D/'scores.gz','rt')as file:
  for i,(z,raw) in enumerate(zip(tasks,file,strict=True)):
   if recent!=z['tid']:
    recent=z['tid'];t,syntax=docs[recent]
    clauses=restored(t,syntax);d=render(clauses,{j:a for j,(a,_)in enumerate(split(t),1)})
    ms,x=encode_text(t,vocabulary())
   p=SimpleNamespace(**json.loads(raw),ms=ms,x=x,q=z['q'],text=t)
   for key in ('primary','secondary','logits','bridge'):setattr(p,key,np.array(getattr(p,key),'f'))
   a,b,c=p.logits.T;p.start=soft(a);p.end=soft(b);p.support=1/(1+np.exp(-c.clip(-40,40)))
   v=make(p,z['options'],p.probs,d,bank)
   if v is None:continue
   from predictive9 import project_port
   from english9 import bound
   h=np.asarray([project_port(bound(d,ms,i0,j0)if i0 is not None else None,d,small,v.query,txt,z['options'])[0]for i0,j0,_,txt,*_ in v.items],'f')
   mode='opt'if z['options']else 'sq'
   y=[int(j==z['labels'])if mode=='opt'else int(metric(item[3],z['labels'])[0])for j,item in enumerate(v.items)]
   start0=np.argmax(p.probs)if mode=='opt'else 0
   out[mode].append((np.column_stack((v.matrix,v.dynamic)),h,y,z['valid'],start0,z['panel']))
   if i%1000==0:print(i,round(time.time()-start,1),flush=True)
 for kind,cases in out.items():
  width=24 if kind=='sq' else 4
  x=np.zeros((len(cases),width,cases[0][0].shape[1]),'f')
  h=np.zeros((*x.shape[:2],DYNAMIC if kind=='sq' else 9),'f')
  y=np.zeros(x.shape[:2],'f');mask=np.zeros_like(y,bool)
  for i,(mat,small,t,_,_,_) in enumerate(cases):
   x[i,:len(t)]=mat;y[i,:len(t)]=t;mask[i,:len(t)]=True;h[i,:len(t)]=small
  np.savez(D/(kind+'.npz'),x=x,y=y,mask=mask,h=h,val=[r[3]for r in cases],origin=[r[4]for r in cases],panel=[r[5]for r in cases])
  print(kind,len(cases))
if __name__=='__main__':build()
