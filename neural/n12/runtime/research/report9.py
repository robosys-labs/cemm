from run9 import *
import numpy as np,csv,collections
check()
h=read(F/'lock.json')
for name,v in h['evidence'].items():assert digest(B/name)==v
for name,v in h['trainer'].items():assert digest((R/'research' if name.endswith('.py')else F)/name)==v
controls=['masked','noTemporal','noRequest','quarter']
models=['n2','n8','mini','first','n9']+controls
hist={'early':set(read(B/'historical.json')),'n7':{a['id']for a in load(B/'n7-trace.jsonl')if a['kind']=='lost'}}
items=[];summary={};boot={};diagnostics={}
for k in panels:
 refs=dataset(k);ex=k in ('sq','extra');bucket={};tab=[];diag=collections.Counter()
 data={m:load(base/(name+'-'+k+'.jsonl'))for m,base,name in [('n2',B,'n2'),('n8',B,'n8'),('mini',B,'mini'),('first',Path('runs9'),'n9'),('n9',F,'n9')]}
 for i,row in enumerate(refs):
  x={m:v[i]for m,v in data.items()}
  assert all(r['id']==row['id']for r in x.values())
  z=x['n9'];x.update({m:z[m]for m in controls})
  def hit(r):
   if ex:
    e,f=metric(r['answer'],row['refs'])
    assert e==r['exact'] and abs(r['f1']-f)<1e-6
   else:
    e=r['rank']==row['correct'];f=r['choice']==row['correct']
    if 'forced'in r:assert e==r['forced']
   return int(e),float(f)
  results={m:hit(x[m])for m in models}
  info=z['meta'];a=info.get('n9',{});v=a.get('result',{});field='answer'if ex else 'rank'
  if a:
   diag['examined']+=1;diag['linked']+=int(a['linked']>0);diag[v['action']]+=1;diag['validation.'+v['validation']]+=1
   if v['action']!='retain':
    diag['admitted.'+v['validation']]+=1
    diag['change.linked']+=int(any(t in a['proposed']['branch']for t in ('previous','future')))
  diag['effect_route']+=int(info.get('route')=='predictive')
  if ex:
   neural=int(metric(info.get('neural')or '',row['refs'])[0])
   diag['correct_neural_final_wrong']+=neural*(1-results['n9'][0])
   diag['wrong_neural_final_correct']+=(1-neural)*results['n9'][0]
  doc=bucket.setdefault(row['text'],len(bucket))
  out=dict(panel=k,id=row['id'],doc=doc,action=v.get('action','skip'),validation=v.get('validation',''),linked=a.get('linked',''),**{m:r[0] for m,r in results.items()},**{'second_'+m:r[1]for m,r in results.items()},**{'diff_'+m:int(x[m][field]!=z[field])for m in models})
  items.append(out);tab.append(out)
 diagnostics[k]=diag
 print(k,len(bucket),dict(diag),flush=True)
 print({m:sum(r[m] for r in tab)for m in models},flush=True)
 if k=='sq':
  summary['cohorts']={key:{m:sum(r[m]for r in tab if r['id'] in ids)for m in models}|{'n':len(ids)} for key,ids in hist.items()}
 del data
def describe(t):
 return {'n':len(t),'passages':len(set((r['panel'],r['doc'])for r in t)),'counts':{m:dict(correct=sum(r[m]for r in t),secondary=sum(r['second_'+m]for r in t)/len(t),gains=sum(r['n9']>r[m]for r in t),losses=sum(r['n9']<r[m]for r in t),changed=sum(r['diff_'+m] for r in t))for m in models}}
rng=np.random.default_rng(909)
for k in panels:
 tab=[r for r in items if r['panel']==k]
 s=summary[k]=describe(tab)
 a=np.zeros((s['passages'],len(models)+1))
 for r in tab:a[r['doc']]+=[1]+[r['n9']-r[m]for m in models]
 n=len(a);boot[k]=np.concatenate([a[rng.integers(n,size=(100,n))].sum(1)for _ in range(100)])
for key,group in [('main',panels[:3]),('other',panels[3:])]:
 summary[key]=describe([r for r in items if r['panel']in group])
 boot[key]=sum(boot[k]for k in group)
for k,b in boot.items():
 for j,m in enumerate(models):summary[k]['counts'][m]['paired95pp']=np.quantile(100*b[:,j+1]/b[:,0],[.025,.975]).tolist()
summary['diagnostics']=diagnostics
with (F/'pairs.csv').open('w',newline='')as f:
 w=csv.DictWriter(f,fieldnames=list(items[0]));w.writeheader();w.writerows(items)
(F/'summary.json').write_text(json.dumps(summary,indent=1))
print(summary['main'])
