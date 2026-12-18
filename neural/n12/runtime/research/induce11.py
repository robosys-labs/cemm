import sys,json,gzip,time,os,math
from pathlib import Path
os.environ.update(OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from english9 import restored,steps
from semantic_math.world9 import Memory,observations,samples
from collections import Counter,defaultdict
from check_panels import digest
D=Path('data9');W=Path(__file__).resolve().parents[1]/'weights'
def read(k):return json.loads((D/k).read_bytes())
def inputs():
 for fn in ['docs','tasks']:assert digest(D/(fn+'.jsonl'))==read('inputs.json')[fn]
 with (D/'docs.jsonl').open()as d,gzip.open(D/'syntax.gz','rt')as syntax:
  for doc,nodes in zip(d,syntax,strict=True):
   r=json.loads(doc);tid,a=json.loads(nodes);assert tid==r['tid']
   yield r,a
def train():
 reserved={r['tid']for r in map(json.loads,(D/'tasks.jsonl').read_bytes().splitlines())}
 valid=[];ctr=Counter();journal={};m=Memory();start=time.time()
 with (Path('data11/sources.jsonl')).open('w') as log:
  for i,(doc,nodes) in enumerate(inputs()):
   k=doc['tid']
   if k in reserved and not doc['valid']:continue
   acts=[z for c in restored(doc['text'],nodes).values()for _,z in steps(c)]
   if doc['valid']:valid.append(acts);continue
   if not acts:continue
   ctr[doc['src']]+=1
   data=samples(acts)
   print(json.dumps([k,data],separators=(',',':')),file=log)
   if int(k[:6],16)%4==0:m.learn(k,acts)
   else:journal[k]=data
   if i%3000==0:print(i,len(m.live),len(journal),round(time.time()-start,2),flush=True)
 report={}
 for key in ['quarter','full']:
  if key=='full':
   for k,data in journal.items():m._apply(data,1);m.live[k]=data
  model=W/'world9.json' if key=='full' else Path('data11/quarter.json')
  model.write_text(m.dump(freeze=True))
  frozen=Memory.load(model.read_bytes())
  losses=defaultdict(Counter)
  for acts in valid:
   for family,a,y in observations(acts):
    p,n,lift=frozen.forecast(family,a,y)
    if not p:continue
    s=losses[family];s['n']+=1;s['nll']-=math.log(p);s['baseline']+=lift-math.log(p);s['support']+=n>0
  for family,s in losses.items():
   for n in ['nll','baseline','support']:s[n]/=s['n']
  report[key]=dict(documents=len(frozen.fixed),cells=len(frozen.counts),bytes=model.stat().st_size,valid_docs=len(valid),losses=losses,digest=digest(model))
  print(report[key],flush=True)
 report['source']=ctr;report['inputs']=read('inputs.json')
 (Path('trial11/induction.json')).write_text(json.dumps(report,indent=1))
if __name__=='__main__':train()

