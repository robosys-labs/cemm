"""Frozen N9 decisions and paired comparisons. No labels sent to worker processes."""
import os,sys,json,hashlib,time,zipfile,shutil
import concurrent.futures as cf
from pathlib import Path
os.environ.update(OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
from check_panels import lock,digest,rows
D=Path('comprehension');F=Path('release9');R=Path('N9R');B=Path('n8final')
sys.path.insert(0,str(R.resolve()))
from bilateral import Reader
from engine import Machine
from semantic_math.world9 import Memory
from scoring import metric
panels=['sq','mc','race','extra','high']
def read(p):return json.loads(p.read_bytes())
def load(p):return list(map(json.loads,p.read_bytes().splitlines()))
def dataset(k):
 if k in ('extra','high'):
  p=B/(k+'-panel.json')
  assert digest(p)==read(F/'lock.json')['panels'][k]
  return read(p)
 return rows(D,k)
def freeze():
 F.mkdir(exist_ok=True)
 assert digest(B/'lock.json')=='4881d5a0419482039959627c009b3c5b106b74f1424db031408f0daf61ae2a62'
 old=read(B/'lock.json')
 assert lock(Path('N8R'))==old['n8'] and lock(Path('N2'))==old['n2']
 archive=Path('../outputs/CEMM-Neural-N8-evidence.zip')
 assert digest(archive)=='142069d67d02367133e5583d63f8ae30575560a862d2affa765f28d1d6cfd4cf'
 h=dict(previous=digest(B/'lock.json'),archive=digest(archive),n9=lock(R),evidence={},panels={},trainer={},versions=sys.version)
 with zipfile.ZipFile(archive)as z:
  for m in ['n2','n8','mini']:
   for k in panels:
    name=m+'-'+k+'.jsonl'
    assert z.read('runs/'+name)==(B/name).read_bytes()
    h['evidence'][name]=digest(B/name)
  for k in ['extra','high']:
   p=B/(k+'-panel.json')
   assert digest(p)==z.read('runs/'+k+'-hash.txt').decode()
   h['panels'][k]=digest(p)
  for name in ['original-joins.json','historical.json','n7-trace.jsonl']:
   assert z.read('runs/'+name)==(B/name).read_bytes()
 assert digest(Path('runs9/lock.json'))=='4f86bce636e99ae8d29c87953c89265fff9f144c3ac2f564f9c050428bb69837'
 h['first']=digest(Path('runs9/lock.json'))
 for k in ('inputs.json','selection.json','induction.json','quarter.json','ports-quarter.json','port_fit.json'):
  shutil.copyfile(Path('data9')/k,F/k)
  h['trainer'][k]=digest(F/k)
 for name in ('prepare9','induce9','fit9','bind9','run9','acquire9','scenes9','check_panels','speed'):
  h['trainer'][name+'.py']=digest(R/'research'/(name+'.py'))
 assert digest(D/'mini_cpu.onnx')==old['mini_onnx']
 assert all(digest(D/k)==v for k,v in old['mini'].items())
 assert h['trainer']['speed.py']==old['harness']['speed.py']
 if (F/'lock.json').exists():assert h==read(F/'lock.json')
 else:(F/'lock.json').write_text(json.dumps(h,indent=1))
 print('frozen',digest(F/'lock.json'),len(h['n9']),flush=True)
def check():
 h=read(F/'lock.json')
 assert lock(R)==h['n9']and digest(Path(__file__))==h['trainer']['run9.py']
 assert digest(F/'quarter.json')==h['trainer']['quarter.json']
def init():
 global reader
 reader=Reader(counterfactual=Memory.load((F/'quarter.json').read_bytes()))
 from port_english9 import PortModel
 reader.counterfactual.ports=PortModel.load((F/'ports-quarter.json').read_bytes())
def infer(item):
 text,q,opts=item;m=Machine();m.retain(text);saved=m.dump()
 z=reader.read(m,q,choices=opts)
 if opts and z.rank<0:
  v=m.view(0).choices(q,opts);z.rank=max(range(len(opts)),key=lambda i:v.scores[i])
 assert saved==m.dump()
 def reply(t,j):return dict(rank=j,answer=t if z.reply.status=='guess'else '',choice=next((i for i,y in enumerate(opts or []) if t in (y,'My best guess is '+y+'.')),-1),status=z.reply.status)
 actual=reply(z.reply.a,z.rank)
 diag=z.metrics.get('n9')
 pairs={}
 for key in ['masked','quarter','noTemporal','noRequest']:
  val=diag.get(key)if diag else None
  pairs[key]=reply(val['value'],val['rank']) if val else actual.copy()
 return dict(**actual,meta=z.metrics,**pairs)
def run(panels):
 check()
 with cf.ProcessPoolExecutor(4,initializer=init)as pool:
  for k in panels:
   data=dataset(k);start=time.time()
   previous=load(B/('n8-'+k+'.jsonl'))
   with (F/('n9-'+k+'.jsonl')).open('w')as output:
    for i,(r,z,old)in enumerate(zip(data,pool.map(infer,[(r['text'],r['q'],r.get('options'))for r in data],chunksize=7),previous,strict=True)):
     assert r['id']==old['id']
     z['id']=r['id']
     for a in [z,z['masked'],z['quarter'],z['noTemporal'],z['noRequest']]:
      if k in ('sq','extra'):a['exact'],a['f1']=metric(a['answer'],r['refs'])
      else:
       assert a['rank'] in range(4)
       a.update(exact=a['choice']==r['correct'],forced=a['rank']==r['correct'])
     if not z['meta'].get('n9')or z['meta']['n9']['result']['action']=='retain':
      assert all(z[k0]==old[k0]for k0 in ('answer','status','rank','choice')if k0 in old),(k,i,z['id'])
     print(json.dumps(z,default=str),file=output)
     if i%500==0:print(k,i,round(time.time()-start,2),flush=True);output.flush()
   print(k,'done',len(data),round(time.time()-start,2),flush=True)
if __name__=='__main__':
 if sys.argv[1:]and sys.argv[1]=='freeze':freeze()
 else:run(sys.argv[1:]or panels)
