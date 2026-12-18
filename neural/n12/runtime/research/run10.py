import os,sys,time,json,zipfile,concurrent.futures as cf
from pathlib import Path
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false')
from check_panels import rows,lock,digest
F=Path('final10');D=Path('comprehension');R=Path('N10B');B=Path('n8final');P=Path('release9')
sys.path.insert(0,str(R.resolve()))
from bilateral import Reader
from engine import Machine
from scoring import metric
def read(p):return json.loads(Path(p).read_bytes())
def load(p):return list(map(json.loads,Path(p).read_bytes().splitlines()))
panels=['sq','mc','race','extra','high']
def dataset(k):
 if k in panels[:3]:return rows(D,k)
 p=B/(k+'-panel.json')
 assert digest(p)==read(P/'lock.json')['panels'][k]
 return read(p)
def prior(m,k):return (P if m=='n9' else B)/(m+'-'+k+'.jsonl')
def check():
 fixed=read(F/'lock.json')
 runtime=lock(R)
 assert all(runtime.get(k)==v for k,v in fixed['reader'].items())
 assert all(k in ('semantic_math/history10.py','narrative10.py','book10.py') for k in runtime.keys()-fixed['reader'].keys())
 for k,v in fixed['research'].items():assert digest(R/'research'/k)==v
def freeze():
 from before10 import check9
 check9()
 assert digest(Path('../outputs/CEMM-Neural-N9-evidence.zip'))=='38acc8b89560b2b84423221b62d80df4315fb8e3275159e86e01e4ed741611f0'
 old=read(B/'lock.json')
 assert lock(Path('N2'))==old['n2'] and all(digest(D/k)==v for k,v in old['mini'].items()) and digest(D/'mini_cpu.onnx')==old['mini_onnx']
 h=dict(reader=lock(R),n9=digest(Path('patch9/lock.json')),evidence={},research={},training={})
 with zipfile.ZipFile('../outputs/CEMM-Neural-N9-evidence.zip')as z:
  for m in ['n2','n9','mini']:
   for k in panels:
    p=prior(m,k);assert z.read(p.as_posix())==p.read_bytes()
    h['evidence'][p.as_posix()]=digest(p)
 for k in ['fit10','before10','run10','check_panels','speed','induce9','trace8']:h['research'][k+'.py']=digest(R/'research'/(k+'.py'))
 for p in ['data10/native.jsonl','final10/fit.json','data9/syntax.gz','data9/scores.gz','data9/docs.jsonl','data9/tasks.jsonl','final10/before.jsonl','final10/expected.json','final10/book-questions.json','run10/lock.json']:h['training'][p]=digest(Path(p))
 if (F/'lock.json').exists():assert h==read(F/'lock.json')
 else:(F/'lock.json').write_text(json.dumps(h,indent=1))
 print(digest(F/'lock.json'))
def init():
 global main,masked
 main=Reader();masked=Reader(joint='masked')
def infer(args):
 t,q,opts,ablate=args
 def raw(reader):
  m=Machine();m.retain(t);b=m.dump();z=reader.read(m,q,choices=opts)
  if opts and z.rank<0:
   order=m.view(0).choices(q,opts);z.rank=max(range(len(opts)),key=lambda i:order.scores[i])
  assert b==m.dump()
  return dict(rank=z.rank,answer=z.reply.a if z.reply.status=='guess'else '',choice=next((i for i,y in enumerate(opts or []) if z.reply.a in (y,'My best guess is '+y+'.')),-1),status=z.reply.status,meta=z.metrics)
 a=raw(main)
 if ablate:
  x=raw(masked);x.pop('meta');a['masked']=x
 return a
def run(ks):
 check()
 with cf.ProcessPoolExecutor(4,initializer=init)as pool:
  for k in ks:
   data=dataset(k);start=time.time()
   old=load(prior('n9',k))
   with (F/('n10-'+k+'.jsonl')).open('w')as out:
    stream=pool.map(infer,[(r['text'],r['q'],r.get('options'),k in panels[:3])for r in data],chunksize=7)
    for i,(r,o,z) in enumerate(zip(data,old,stream,strict=True)):
     assert o['id']==r['id']
     z['id']=r['id']
     for v in [z]+([z['masked']] if 'masked'in z else []):
      if k in ('sq','extra'):v['exact'],v['f1']=metric(v['answer'],r['refs'])
      else:
       assert v['rank']in range(4)
       v.update(exact=v['choice']==r['correct'],forced=v['rank']==r['correct'])
     print(json.dumps(z,default=str),file=out)
     if i%500==0:print(k,i,round(time.time()-start,1),flush=True);out.flush()
   print(k,'done',len(data),round(time.time()-start,1),flush=True)
if __name__=='__main__':
 if 'freeze'in sys.argv:freeze()
 elif 'trace'in sys.argv:
  check()
  from before10 import capture
  sys.path.insert(0,str(R.resolve()))
  capture(R,'after.jsonl')
 else:run(sys.argv[1:] or panels)

