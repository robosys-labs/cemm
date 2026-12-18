from run11 import *
from collections import Counter
import numpy as np,csv
check()
for p,v in read(F/'lock.json')['evidence'].items():assert digest(Path(p))==v
ids={k:{x['id']for x in load(Path('release9/gates.jsonl'))if x['cohort']==k}for k in ['lost','addedLoss','saved']}
ids.update(early=set(read(B/'historical.json')),prior={x['id']for x in load(B/'n7-trace.jsonl')if x['kind']=='lost'})
summary={};out=[];boot={}
rng=np.random.default_rng(1024)
def stats(group,draw,models):
 n=len(group);z=dict(n=n,passages=len(set((r['panel'],r['doc'])for r in group)),scores={})
 for j,m in enumerate(models):
  hits=sum(x[m]for x in group)
  z['scores'][m]=dict(correct=hits,pct=round(100*hits/n,3),ordinary=sum(x[m+'_ordinary']for x in group),guesses=sum(x[m+'_guess']for x in group),
      wins=sum(x['n11']>x[m]for x in group),losses=sum(x['n11']<x[m]for x in group),interval=np.quantile(draw[:,j+1]*100/draw[:,0],[.025,.975]).tolist())
  if group[0]['panel'] in ('sq','extra')and all(x['panel']==group[0]['panel']for x in group):
   z['scores'][m]['f1']=round(sum(x[m+'_f1']for x in group)*100/n,3)
 return z
allmodels=['n2','n10','mini','n11']
for k in panels:
 models=allmodels+(['masked']if k in panels[:3]else [])
 ex=k in ('sq','extra');base=dataset(k)
 files=[prior(m,k)for m in models[:3]]+[F/('n11-'+k+'.jsonl')]
 counts=Counter();texts={};part=[]
 def stream(p):
  with open(p)as f:
   for s in f:yield json.loads(s)
 for r,*zs in zip(base,*map(stream,files),strict=True):
  assert all(z['id']==r['id']for z in zs)
  b=zs[-1];t=b['meta'];h=t.get('n10',{})
  if 'masked'in b:zs.append(b['masked'])
  j=texts.setdefault(r['text'],len(texts))
  d=dict(id=r['id'],panel=k,doc=j)
  for m,a in zip(models,zs,strict=True):
   if ex:
    exact,f=metric(a['answer'],r['refs'])
    assert exact==a['exact'] and abs(f-a['f1'])<1e-6
    d[m+'_f1']=f;ordinary=exact
   else:
    exact=a['rank']==r['correct'];ordinary=a['choice']==r['correct']
    if 'forced'in a:assert exact==a['forced']
   d[m]=int(exact);d[m+'_ordinary']=int(ordinary);d[m+'_guess']=int(a.get('status','guess')=='guess')
  d['path']=t['path'];d['action']=h.get('decision',{}).get('action','bypass');d['reason']=h.get('decision',{}).get('reason','')
  counts[d['action']]+=1;counts['compared']+=int(bool(h))
  counts['path_'+d['path']]+=1
  if h:
   a,y=h['branches'][:2]
   counts['native_text']+=bool(y['text'])
   counts['native_located']+=bool(y['live'])
   counts['different']+=int(bool(y['text'])and h['disagree'])
   counts['forecast_link']+=any('future'in v or 'previous'in v for v in h['branches'])
   counts['complete_event']+=any(v.get('event')=='matched'for v in h['branches'])
   counts['alternative_proposed']+=any(v['origin']=='alternative'for v in h['branches'])
   counts['alternative_applied']+=t.get('arbitration')=='joint alternative' and t['path']=='span'
   counts['ordinary_neural_override']+=t.get('arbitration')=='joint neural'
   d['located']=int(y['live']);d['reach']=a.get('reach','unknown')
  if ex:
   raw=metric(t.get('neural')or '',r['refs'])[0]
   d['raw']=raw;d['old_raw']=metric(zs[1]['meta'].get('neural')or '',r['refs'])[0]
   counts['raw_lost']+=int(raw and not d['n11']);counts['raw_saved']+=int(not raw and d['n11'])
   counts['miniWinsN10_recovered']+=int(d['mini']and not d['n10']and d['n11'])
  part.append(d)
 out+=part
 z=np.zeros((len(texts),len(models)+1))
 for r in part:z[r['doc']]+=[1]+[r['n11']-r[m] for m in models]
 n=len(z)
 boot[k]=np.vstack([z[rng.integers(n,size=(100,n))].sum(1)for _ in range(100)])
 s=summary[k]=stats(part,boot[k],models)
 s['paths']=counts
 if k=='sq':
  s['cohorts']={}
  for key,group in ids.items():
   g=[r for r in part if r['id']in group]
   s['cohorts'][key]=dict(n=len(g),compared=sum(r['action']!='bypass'for r in g),correct={m:sum(r[m]for r in g)for m in models},
     misses=Counter(r['reason']for r in g if not r['n11']))
 print(k,{m:a['correct']for m,a in s['scores'].items()},dict(counts),flush=True)
for tag,group in [('main',panels[:3]),('extra_group',panels[3:])]:
 subset=[r for r in out if r['panel']in group]
 summary[tag]=stats(subset,sum(boot[k]for k in group),allmodels+(['masked']if tag=='main'else []))
 print(tag,summary[tag],flush=True)
with open(F/'pairs.csv','w',newline='')as f:
 w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(key for x in out for key in x)))
 w.writeheader();w.writerows(out)
(F/'summary.json').write_text(json.dumps(summary,indent=1))
