"""Use the exact locked reference and its two task heads in a single GPU process."""
import os,sys,json,time
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false',HF_HUB_OFFLINE='1')
from check_panels import digest
from extra8 import panel
from mini_cpu import build
root,d,f=map(Path,sys.argv[1:])
sys.path.insert(0,str(root.resolve()))
from scoring import metric
h=json.loads((f/'lock.json').read_bytes())
assert all(digest(d/k)==v for k,v in h['mini'].items())
assert digest(root/'research/mini_cpu.py')==h['harness']['mini_cpu.py']
assert digest(f/'high-panel.json')==(f/'high-hash.txt').read_text()
start=time.time()
net=build(d,gpu=True)
for k,rows in [('high',json.loads((f/'high-panel.json').read_bytes())),('extra',panel(f))]:
    with (f/('mini-'+k+'.jsonl')).open('w') as out:
        for i,row in enumerate(rows):
            a,j=net(row['text'],row['q'],row.get('options'))
            z=dict(id=row['id'],rank=j,choice=j)
            if k=='extra':
                em,f1=metric(a,row['refs'])
                z.update(answer=a,status='guess',meta={},exact=em,f1=f1)
            print(json.dumps(z),file=out)
            if i%500==0:out.flush();print(k,i,round(time.time()-start,2),flush=True)
        print(k,'complete',i+1,flush=True)
