"""Synthetic address and state stress. Structured observations only."""
from run11 import *
from semantic_math.history10 import History
from semantic_math.world9 import Step
from predictive9 import default
from statistics import median
import random,psutil
def run():
 check()
 count=100000;path=Path('data11/world.db');assert not path.exists()
 def batch(t):
  for i in range(count):
   name='e'+str(i)
   target='e'+str((i+1)%count)
   yield (t,0,0,'',True,[('state',name,'mode','v'+str((i+t)%5),True),('relation',name,'link',target,t!=20)],
        [Step(t,0,'update','actor'if t==1 else 'patient',name,'named')],())
 start=time.perf_counter()
 with History(path)as w:
  for t in (1,20,8):
   w.ingest_records('source'+str(t),batch(t))
   print('ingested',t,round(time.perf_counter()-start,1),flush=True)
  assert w.clock==3
 elapsed=time.perf_counter()-start
 checks=0;latencies=[]
 with History(path)as w:
  assert w.db.execute('select count(distinct a) from facts').fetchone()[0]==count
  sample=random.Random(7125).sample(range(count),1000)
  for i in sample:
   e='e'+str(i)
   for at,asof,t in [(None,None,20),(10,3,8),(10,2,1),(1,None,1)]:
    a=time.perf_counter();x=w.state(e,'mode',at=at,asof=asof);latencies.append((time.perf_counter()-a)*1000)
    assert x['value']=='v'+str((i+t)%5)
    assert w.related(e,'link',at=at,asof=asof)==({'e'+str((i+1)%count)}if t!=20 else set())
    checks+=2
   assert len(list(w.transitions(e,'mode')))==3;checks+=1
  w.withdraw('source20')
  for i in sample:
   e='e'+str(i)
   assert w.state(e,'mode')['value']=='v'+str((i+8)%5)
   assert w.state(e,'mode',asof=3)['value']=='v'+str((i+20)%5)
   checks+=2
  roles=w.forecast('e0',default(),asof=3)
  assert len(roles['roles'])==3 and roles['roles'][0]['future_role']=='patient'
 stats=dict(entities=count,records=count*3,observations=count*6,ports=count*3,sample=len(sample),checks=checks,
       seconds=elapsed,median_ms=median(latencies),p95_ms=sorted(latencies)[3799],peak=psutil.Process().memory_info().peak_wset/1048576,
       disk=path.stat().st_size/1048576,example=roles)
 print({k:v for k,v in stats.items()if k!='example'})
 (F/'scale.json').write_text(json.dumps(stats,indent=1))
if __name__=='__main__':run()
