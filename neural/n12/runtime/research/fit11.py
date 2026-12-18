from induce9 import *
import numpy as np
from types import SimpleNamespace
from neuro_features import encode_text
from neuro_infer import vocabulary,surface
from predictive9 import soft,default
from scoring import norm,metric
from english9 import split
from english10 import scene,goal,branch,native,options,vector
out=Path('data11')
def build():
 tasks=list(map(json.loads,(D/'tasks.jsonl').read_bytes().splitlines()))
 reserved={x['tid']for x in tasks};assert not reserved&default().fixed
 docs={r['tid']:(r['text'],a)for r,a in inputs()if r['tid']in reserved}
 ns=iter(map(json.loads,(out/'native.jsonl').read_bytes().splitlines()))
 sq=[];opt=[];recent=None
 with gzip.open(D/'scores.gz','rt')as f:
  for index,(r,s)in enumerate(zip(tasks,f,strict=True)):
   if recent!=r['tid']:
    recent=r['tid'];t,syntax=docs[recent]
    ms,x=encode_text(t,vocabulary())
    doc=scene(restored(t,syntax),{j:a for j,(a,_)in enumerate(split(t),1)},default())
   p=SimpleNamespace(**json.loads(s),ms=ms,x=x,q=r['q'],text=t)
   a,b,c=np.array(p.logits,'f').T;p.start=soft(a);p.end=soft(b);p.support=1/(1+np.exp(-c.clip(-40,40)))
   opts=r['options'];g=goal(r['q'])
   if opts:
    data,items=options(p,doc,g,opts,p.probs)
    opt.append((data,np.array(p.probs),r['labels'],r['valid'],r['panel']))
   else:
    u=next(ns)
    i,j,_=p.spans[0];txt=surface(p,i,j)
    a=branch(p,doc,g,i,j,txt,'neural')
    b=native(p,doc,g,u['native'] or '',[],None)
    sq.append(([vector(a),vector(b)],int(u['path']=='native'),[int(metric(v['text'],r['labels'])[0])for v in [a,b]],r['valid'],bool(b['live'] and norm(b['text'])!=norm(txt))))
   if index%1000==0:print(index,flush=True)
 for name,data in [('sq',sq),('opt',opt)]:
  np.savez(out/(name+'.npz'),**{k:np.array(v)for k,v in zip('xpyvc',zip(*data))})
def fit(name):
 import torch
 torch.set_num_threads(1)
 data=np.load(out/(name+'.npz'));x,p,y,v,c=[data[k]for k in 'xpyvc']
 if name=='opt':x=x-x.mean(1,keepdims=True)
 mu=x[~v].mean((0,1));sd=x[~v].std((0,1)).clip(.1)
 a=((x-mu)/sd).clip(-5,5)
 x=torch.tensor(a,dtype=torch.float32);target=torch.tensor(y)
 report=[]
 for prior in ([.0,.75,1.]if name=='opt' else [0.]):
  for decay in [.01,.05,.2]:
   w=torch.zeros(x.shape[-1],requires_grad=True)
   model=torch.optim.LBFGS([w],max_iter=70,line_search_fn='strong_wolfe')
   logits=torch.tensor(np.log(p.clip(1e-8))) * prior if name=='opt'else 0
   def closure():
    model.zero_grad()
    z=(x@w+logits)[~v]
    loss=torch.nn.functional.cross_entropy(z,target[~v]) if name=='opt'else torch.nn.functional.binary_cross_entropy_with_logits(z,target[~v].float())
    val=loss+decay*(w*w).sum();val.backward();return val
   model.step(closure)
   pred=(x@w+logits).detach().numpy()
   z=dict(prior=prior,decay=decay)
   if name=='opt':
    a0=pred.argmax(1);b=p.argmax(1)
    for group in sorted(set(c)):
     m=(c==group)&v
     z[str(group)]=[int(m.sum()),int((b[m]==y[m]).sum()),int((a0[m]==y[m]).sum())]
    z['loss']=float(torch.nn.functional.cross_entropy(torch.tensor(pred[v]),target[v]))
   else:
    mask=v&c;z['coverage']=int(mask.sum())
    z['loss']=float(torch.nn.functional.binary_cross_entropy_with_logits(torch.tensor(pred[v]),target[v].float()))
    z['pairs']=[int(y[mask,0].sum()),int(y[mask,1].sum()),int(y[mask,pred[mask].argmax(1)].sum())]
   print(name,z,flush=True)
   report.append((z,w.detach().numpy().copy()))
 z,w=min(report,key=lambda a: (-(a[0]['mc'][2]+a[0]['middle'][2]) if name=='opt' else 0,a[0]['loss']))
 return {name+'mu':mu,name+'sd':sd,name+'w':w,name+'prior':z['prior']},dict(training=int((~v).sum()),validation=int(v.sum()),selected=z,trials=[i[0] for i in report])
if __name__=='__main__':
 if 'reuse' not in sys.argv:build()
 a,s=fit('sq');b,t=fit('opt')
 np.savez(W/'decisions10.npz',**a,**b)
 (Path('trial11')/'fit.json').write_text(json.dumps(dict(sq=s,opt=t),indent=1))

