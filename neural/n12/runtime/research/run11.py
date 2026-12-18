import os,sys,time,json,zipfile,concurrent.futures as cf
from pathlib import Path
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false')
from check_panels import rows,lock,digest
F=Path('trial11');D=Path('comprehension');R=Path('N11');B=Path('n8final');P=Path('final10')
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
 assert digest(p)==read(Path('release9/lock.json'))['panels'][k]
 return read(p)
def prior(m,k):return (P if m=='n10' else B)/(m+'-'+k+'.jsonl')
def base():
 return {k:v for k,v in lock(R).items() if k not in ('narrative11.py','book11.py','semantic_math/archive11.py')}
def check():
 fixed=read(F/'lock.json')
 assert base()==fixed['reader']
 for k,v in fixed['research'].items():assert digest(R/'research'/k)==v
def freeze():
 from before11 import frozen
 frozen()
 old=read(B/'lock.json')
 assert lock(Path('N2'))==old['n2'] and all(digest(D/k)==v for k,v in old['mini'].items()) and digest(D/'mini_cpu.onnx')==old['mini_onnx']
 h=dict(reader=base(),original=digest(P/'lock.json'),evidence={},research={},training={})
 for m in ['n2','n10','mini']:
  for k in panels:
   f=prior(m,k);h['evidence'][f.as_posix()]=digest(f)
 for f in ('fit11','lexicon11','before11','run11','check_panels','speed','induce11','trace8','links11','mini_ort'):
  h['research'][f+'.py']=digest(R/'research'/(f+'.py'))
 for f in ['data11/native.jsonl','data11/sources.jsonl','data9/docs.jsonl','data9/syntax.gz','data9/scores.gz','data9/tasks.jsonl','trial11/fit.json','trial11/induction.json','trial11/before.jsonl','trial11/supplement.json','final10/book-questions.json','data10/novel.txt']:
  h['training'][f]=digest(Path(f))
 for k in ['data9/docs.jsonl','data9/tasks.jsonl','data9/syntax.gz','data9/scores.gz']:assert h['training'][k]==read(P/'lock.json')['training'][k]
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
   old=load(prior('n10',k))
   with (F/('n11-'+k+'.jsonl')).open('w')as out:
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
 else:run(sys.argv[1:] or panels)
