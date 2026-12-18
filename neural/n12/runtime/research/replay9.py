"""Post-freeze adapter fix. Run from the parent of N9P, N9R and release9."""
from pathlib import Path
import sys,json,os,shutil
os.environ.update(OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
sys.path.insert(0,str(Path('N9P').resolve()))
from bilateral import Reader
from engine import Machine
import run9 as r
sys.path.insert(0,str(Path('N9P').resolve()))
from check_panels import lock,digest
out=Path('patch9')
def init():
 global reader
 reader=Reader()
def act(item):
 text,q,opts=item;m=Machine();m.retain(text);before=m.dump()
 z=reader.read(m,q,choices=opts)
 if opts and z.rank<0:
  v=m.view(0).choices(q,opts);z.rank=max(range(len(opts)),key=lambda i:v.scores[i])
 assert m.dump()==before and reader.experience is None and 'episodes9' not in sys.modules
 return z.reply.status,z.reply.a if z.reply.status=='guess' else '',z.rank,z.metrics.get('n9',{}).get('result')
if __name__=='__main__':
 r.check()
 root=Path('N9P')
 assert Path(sys.modules['bilateral'].__file__).resolve().parent==root.resolve()
 assert digest(r.F/'lock.json')=='4234383db5fd9ed94581edd0c18daffab124f0f194772f71f75416159edfad9a'
 a=lock(root);b=r.read(r.F/'lock.json')['n9']
 assert set(a)==set(b) and [k for k in a if a[k]!=b[k]]==['episodes9.py']
 stamp=out/'lock.json'
 if stamp.exists():assert r.read(stamp)==a
 else:stamp.write_text(json.dumps(a,indent=1))
 print('locked',digest(stamp),flush=True)
 if 'scenes' in sys.argv:
  import scenes9 as s
  assert Path(sys.modules['episodes9'].__file__).resolve().parent==root.resolve()
  s.F=out
  shutil.copyfile(r.F/'scene-inputs.json',out/'scene-inputs.json')
  s.capture()
  for pair in r.read(out/'scene-results.json'):
   for cut in pair.get('cuts',[]):
    assert cut['restored'] and cut['response'].endswith('?')
  rows=[]
  for case in r.read(out/'scene-inputs.json'):
   key=case['group']
   if not any(x['group']==key for x in rows):
    readers=[]
    for world in case['training']:
     model=Reader()
     for q in world:assert model.observe(*q)
     readers.append(model)
   for model in readers:
    m=Machine();m.retain(case['text']);m.withdraw(4,'document')
    z=model.read(m,case['q'],choices=case['choices'])
    rows.append(dict(group=key,route=z.metrics['route'],status=z.reply.status,rank=z.rank))
  (out/'withdrawals.json').write_text(json.dumps(rows))
  assert len(rows)==192 and all(x['status']=='clarify' and x['rank']==-1 for x in rows)
 else:
  with r.cf.ProcessPoolExecutor(4,initializer=init)as pool,(out/'replay.jsonl').open('w')as f:
   for k in r.panels:
    data=r.dataset(k);old=r.load(r.F/('n9-'+k+'.jsonl'))
    stream=pool.map(act,[(v['text'],v['q'],v.get('options'))for v in data],chunksize=9)
    for i,(z,p,row)in enumerate(zip(stream,old,data,strict=True)):
     assert row['id']==p['id'] and json.loads(json.dumps(z))==[p['status'],p['answer'],p['rank'],p['meta'].get('n9',{}).get('result')],(k,i,z)
     print(json.dumps([k,row['id'],*z[:3]]),file=f)
     if i%1000==0:print(k,i,flush=True)
    print(k,len(data),'matched',flush=True)
