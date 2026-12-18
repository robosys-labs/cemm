"""Lock and capture the unchanged reader. Native claims and counterfactual withdrawals for diagnostics."""
from pathlib import Path
import sys,json,os,hashlib,concurrent.futures as cf
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
from check_panels import lock,digest,rows
F=Path('run10');R=Path('N9P');D=Path('data9')
sys.path.insert(0,str(R.resolve()))
from bilateral import Reader
from engine import Machine
from scoring import metric
def load(p):return list(map(json.loads,Path(p).read_bytes().splitlines()))
def read(p):return json.loads(Path(p).read_bytes())
def check9():
 assert digest(Path('patch9/lock.json'))=='b0a0473befcae61473162340c6fba098a3ff6c00052fe9fec9e0f02e4692189c'
 assert lock(R)==read('patch9/lock.json')
 assert digest(Path('release9/lock.json'))=='4234383db5fd9ed94581edd0c18daffab124f0f194772f71f75416159edfad9a'
 for k in ['docs','tasks']:assert digest(D/(k+'.jsonl'))==read('release9/inputs.json')[k]
r=Reader(predictive=False)
def task(x):
 t,q=x;m=Machine();m.retain(t);z=r.read(m,q)
 v=z.metrics
 return dict(answer=z.reply.a if z.reply.status=='guess'else '',status=z.reply.status,native=v.get('native_answer'),sites=v['sites'],review=v['review'],path=v['path'],raw=v.get('neural'),validation=v.get('validation'),resolution=v.get('resolution8'))
def capture(root,out):
 sys.argv=['trace8.py',str(root),'comprehension',str(F)]
 import trace8
 assert Path(trace8.bi.__file__).resolve().parent==root.resolve()
 ds=rows(Path('comprehension'),'sq');old=load('release9/n9-sq.jsonl')
 with open(F/out,'w')as f:
  for i in read(F/'expected.json'):
   j=int(i)-1
   y=trace8.run((ds[j],'audit',old[j]))
   if root==R:assert y['selected']['answer']==old[j]['answer']
   assert all(x['prior_restored']for x in y['cuts'])
   print(json.dumps(y,default=str),file=f)
if __name__=='__main__':
 check9()
 expected=read('arch/expected.json')
 (F/'expected.json').write_text(json.dumps(expected,indent=1))
 capture(R,'before.jsonl')
 ts={a['tid']:a['text']for a in load(D/'docs.jsonl')}
 tasks=[z for z in load(D/'tasks.jsonl') if z['panel']=='sq']
 with cf.ProcessPoolExecutor(4)as pool,open('data10/native.jsonl','w')as f:
  for i,z in enumerate(pool.map(task,[(ts[x['tid']],x['q'])for x in tasks],chunksize=8)):
   print(json.dumps(z,default=str),file=f)
   if i%500==0:print(i,flush=True)
 print('done',len(tasks))
