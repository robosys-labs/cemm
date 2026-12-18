from run9 import *
import run9
check()
sys.argv=['trace8.py','N9R','comprehension','release9']
import trace8
data=dataset('sq');old=load(B/'n8-sq.jsonl');new=load(F/'n9-sq.jsonl')
cases={i-1:'prior'for i in [22,122,316,510,2896]}
for label,fn in [('gain',lambda x,y:x['exact']>y['exact']),('loss',lambda x,y:x['exact']<y['exact']),('temporal',lambda x,y:x['answer']!=x['noTemporal']['answer']),('request',lambda x,y:x['answer']!=x['noRequest']['answer'])]:
 for i in [j for j,(x,y)in enumerate(zip(new,old))if fn(x,y)][:2]:cases.setdefault(i,label)
with (F/'traces.jsonl').open('w')as f:
 for i,label in cases.items():
  r=data[i];z=trace8.run((r,label,old[i]))
  assert z['selected']['answer']==new[i]['answer'] and all(t['prior_restored']for t in z['cuts'])
  print(r['id'],label,old[i]['answer'],'=>',new[i]['answer'],len(z['cuts']),flush=True)
  print(json.dumps(z,default=str),file=f)
checks=[]
for k in panels[:3]:
 data=dataset(k);records=load(F/('n9-'+k+'.jsonl'))
 for mode in ['masked','noTemporal','noRequest','quarter']:
  run9.reader=Reader(predictive=mode)
  if mode=='quarter':
   run9.init();run9.reader.experience=None
   from types import SimpleNamespace
   run9.reader.experience=SimpleNamespace(model=run9.reader.counterfactual,pinned=False,explain=lambda *args:None)
   run9.reader.counterfactual=None
  for i in [j for j,x in enumerate(records)if any(x[mode][key]!=x[key]for key in ('answer','rank'))][:3]:
   r=data[i];a=run9.infer((r['text'],r['q'],r.get('options')))
   assert all(a[t]==records[i][mode][t]for t in ('answer','rank','choice','status')),(k,r['id'],mode)
   checks.append([k,mode,r['id']])
(F/'replays.json').write_text(json.dumps(checks))
print(len(checks),'independent runs')
