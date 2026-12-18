"""Isolate the short proof path since the full panels did not exercise it."""
import sys,json,statistics,time,os,psutil
from pathlib import Path
os.environ.update(OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
root,f=map(Path,sys.argv[1:3])
sys.path.insert(0,str(root.resolve()))
from engine import Machine
from bilateral import Reader
r=Reader()
cases=json.loads((f/'n3-state.json').read_bytes())['cases']
def run(x,k):
    t=time.perf_counter_ns()
    m=Machine();m.retain(x['text'])
    z=r.read(m,x[k])
    return dict(ms=(time.perf_counter_ns()-t)/1e6,route=z.metrics['route'],answer=z.reply.a)
out={}
for key in ['q','current']:
    run(cases[-1],key)
    out[key]=[run(x,key) for x in cases]
    print(root,key,'median',statistics.median(x['ms'] for x in out[key]),'peak MiB',psutil.Process().memory_info().peak_wset/1048576)
(f/(root.name.lower()+'-proofspeed.json')).write_text(json.dumps(out,indent=2))
