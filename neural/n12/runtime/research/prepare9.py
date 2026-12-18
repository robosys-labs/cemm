"""Prepare training-only syntax and candidate observations using the frozen pre-N9 models."""
import os,sys,json,hashlib,time,gzip,concurrent.futures as cf
os.environ.update(OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
from pathlib import Path
from check_panels import rows,lock,digest
sys.path.insert(0,str(Path('N8R').resolve()))
from dependency5 import parse
from prose import split
from neuro_infer import predict
from option_review import rank
from types import SimpleNamespace
from neuro_features import TOKEN
import numpy as np
D=Path('data9');C=Path('comprehension')
def key(t):return hashlib.sha256(''.join(x for x in t.casefold()if x.isalnum()).encode()).hexdigest()
def read(p):return json.loads(Path(p).read_bytes())
def select():
 import pyarrow.parquet as pq
 assert lock(Path('N8R'))==read('n8final/lock.json')['n8']
 assert digest(Path('squad_train.json'))=='3527663986b8295af4f7fcdff1ba1ff3f72d07d61a20f487cb238a6ef92fd955'
 test=[r for k in ('sq','mc','race') for r in rows(C,k)]+read('n8final/extra-panel.json')+read('n8final/high-panel.json')
 held={key(x['text']) for x in test};pairs={key(x['text']+x['q'])for x in test}
 passages={};questions=[];seen=set()
 def add(t,src,items,valid,mode):
  tid=key(t)
  if not tid or tid in held or len(t)>5000 or not t.strip():return
  if tid in passages:return
  passages[tid]=dict(text=t,src=src,valid=valid,tid=tid)
  for q,opts,refs in items:
   if not q.strip() or not TOKEN.search(q) or len(q)>500 or len(TOKEN.findall(t))>768:continue
   k=key(t+q)
   if k in pairs or k in seen:continue
   seen.add(k)
   questions.append(dict(tid=tid,q=q,options=opts,labels=refs,valid=valid,panel=mode))
 for i,a in enumerate(read('squad_train.json')['data']):
  for p in a['paragraphs']:
   items=[(z['question'],None,[r['text']for r in z['answers']])for z in p['qas']] if i%31==0 else []
   add(p['context'],'sq',items,i%31==0 and (i//31)%5==0,'sq')
 by={}
 for x in map(json.loads,(C/'teach.jsonl').read_bytes().splitlines()):
  assert x['split'].endswith('.train')
  by.setdefault(x['text'],[]).append((x['q'],x['options'],x['correct']))
 for t,items in by.items():add(t,'mc',items,int(key(t)[:6],16)%5==0,'mc')
 by={}
 for r in pq.read_table(C/'middle_train').to_pylist():
  by.setdefault(r['article'],[]).append((r['question'],r['options'],'ABCD'.index(r['answer'])))
 for t,items in by.items():add(t,'middle',items if int(key(t)[6:10],16)%5==0 else [],int(key(t)[:6],16)%5==0,'middle')
 from collections import Counter
 print('passages',Counter((x['src'],x['valid'])for x in passages.values()),'questions',Counter((x['panel'],x['valid'])for x in questions))
 assert not held&passages.keys()
 for fn,rows0 in [('docs',passages.values()),('tasks',questions)]:
  with (D/(fn+'.jsonl')).open('w')as f:
   for x in rows0:print(json.dumps(x),file=f)
 manifest=dict(held=len(held),overlap=0,docs=digest(D/'docs.jsonl'),tasks=digest(D/'tasks.jsonl'),panels={str(p):digest(p)for p in (C/'middle_train',C/'teach.jsonl',Path('squad_train.json'),Path('n8final/extra-panel.json'),Path('n8final/high-panel.json'))})
 (D/'inputs.json').write_text(json.dumps(manifest,indent=1))
def syntax(x):
 return [x['tid'],[[c.site,c.tag,c.dep,c.head] for c in parse([(i,s)for i,(_,s)in enumerate(split(x['text']),1)])]]
def score(x):
 q,t,opts=x
 p=predict(t,q,pair=True)
 vals=rank(p,opts,trace=True)[0].tolist() if opts else None
 return dict(spans=p.spans,probs=vals,roles=p.roles,logits=p.logits.tolist(),primary=p.primary.tolist(),secondary=p.secondary.tolist(),bridge=p.bridge.tolist())
def cache(label,fn,x,pool):
 start=time.time()
 with gzip.open(D/(label+'.gz'),'wt',compresslevel=1)as f:
  for n,y in enumerate(pool.map(fn,x,chunksize=8),1):
   print(json.dumps(y,separators=(',',':')),file=f)
   if n%1000==0:print(label,n,round(time.time()-start,1),flush=True)
 print(label,n,'done',flush=True)
if __name__=='__main__':
 D.mkdir(exist_ok=True)
 if 'reuse' not in sys.argv:select()
 docs=list(map(json.loads,(D/'docs.jsonl').read_bytes().splitlines()))
 texts={r['tid']:r['text']for r in docs}
 with cf.ProcessPoolExecutor(4)as pool:
  if 'reuse' not in sys.argv:cache('syntax',syntax,docs,pool)
  tasks=[(x['q'],texts[x['tid']],x['options'])for x in map(json.loads,(D/'tasks.jsonl').read_bytes().splitlines())]
  cache('scores',score,tasks,pool)
