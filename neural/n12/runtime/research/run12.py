import os,sys,time,json,zipfile,concurrent.futures as cf
from pathlib import Path
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false')
from check_panels import rows,lock,digest
F=Path('trial12');D=Path('comprehension');R=Path('N12');B=Path('n8final');P=Path('trial11')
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
def prior(m,k):return (P if m=='n11' else B)/(m+'-'+k+'.jsonl')
def base():
 return {k:v for k,v in lock(R).items() if k not in ('narrative12.py','book12.py','semantic_math/archive12.py','semantic_math/autonomy12.py')}
def check():
 fixed=read(F/'lock.json')
 assert base()==fixed['reader']
 for k,v in fixed['research'].items():assert digest(R/'research'/k)==v
def freeze():
 z=Path('../outputs/CEMM-Neural-N11-evidence.zip')
 assert digest(z)=='b2960af0c4c196b823dc069d32dee5cf8899339963508032a83a238474daa056'
 old=read(B/'lock.json')
 assert lock(Path('N2'))==old['n2'] and all(digest(D/k)==v for k,v in old['mini'].items()) and digest(D/'mini_cpu.onnx')==old['mini_onnx']
 assert lock(Path('N11'))==read(P/'runtime.json')
 h=dict(reader=base(),original=digest(z),evidence={},research={},training={})
 with zipfile.ZipFile(z)as archive:
  for m in ['n2','n11','mini']:
   for k in panels:
    f=prior(m,k);assert archive.read(f.as_posix())==f.read_bytes()
    h['evidence'][f.as_posix()]=digest(f)
  for name in ['trial11/runtime.json','trial11/supplement.json','trial11/novel-n11.json','trial11/novel-minix.json','final10/book-questions.json']:
   f=Path(name);assert archive.read(name)==f.read_bytes();h['evidence'][name]=digest(f)
 for f in ['fit12','probes12','run12','check_panels','speed','mini_ort','timing12','analyze12']:
  h['research'][f+'.py']=digest(R/'research'/(f+'.py'))
 for f in ['data11/sq.npz','trial12/fit.json','data10/novel.txt']:
  h['training'][f]=digest(Path(f))
 if (F/'lock.json').exists():assert h==read(F/'lock.json')
 else:(F/'lock.json').write_text(json.dumps(h,indent=1))
 print(digest(F/'lock.json'))
def init():
 global main,untrained
 main=Reader();untrained=Reader(joint='untrained')
def infer(args):
 t,q,opts,ablate=args
 def raw(reader):
  m=Machine();m.retain(t);b=m.dump();z=reader.read(m,q,choices=opts)
  if opts and z.rank<0:
   order=m.view(0).choices(q,opts);z.rank=max(range(len(opts)),key=lambda i:order.scores[i])
  assert b==m.dump()
  return dict(rank=z.rank,answer=z.reply.a if z.reply.status=='guess'else '',choice=next((i for i,y in enumerate(opts or []) if z.reply.a in (y,'My best guess is '+y+'.')),-1),status=z.reply.status,meta=z.metrics)
 a=raw(main)
 if ablate and not opts:
  x=raw(untrained);x.pop('meta');a['untrained']=x
 return a
def run(ks):
 check()
 with cf.ProcessPoolExecutor(6,initializer=init)as pool:
  for k in ks:
   data=dataset(k);start=time.time()
   old=load(prior('n11',k))
   with (F/('n12-'+k+'.jsonl')).open('w')as out:
    stream=pool.map(infer,[(r['text'],r['q'],r.get('options'),k in panels[:3])for r in data],chunksize=7)
    for i,(r,o,z) in enumerate(zip(data,old,stream,strict=True)):
     assert o['id']==r['id']
     z['id']=r['id']
     for v in [z]+([z['untrained']] if 'untrained'in z else []):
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
