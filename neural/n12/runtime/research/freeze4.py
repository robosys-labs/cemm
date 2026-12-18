"""Run from the lab root before any held-out scores."""
import sys,json,hashlib
from pathlib import Path
from check_panels import rows,digest,lock
from n4_options import fingerprint
a,b,c,d,old,f=map(Path,sys.argv[1:])
assert digest(old/'lock.json')=='653a715bf46261fa6382477ca51fe2a285392e140ab01466058e294b1dd32978'
base=json.loads((old/'lock.json').read_bytes())
assert lock(a)==base['n2'] and lock(b)==base['n3']
assert all(digest(d/k)==v for k,v in base['mini'].items())
assert digest(d/'mini_cpu.onnx')=='a4775d77f3ec323e2a4c3dbda1719400d53f7f4d2d33e6c95f938e8c8ade7643'
base['n4']=lock(c)
base['panels']={k:digest(d/k) for k in ['sq.jsonl','mc.jsonl','middle_test','teach.jsonl','middle_train']}
base['mini_onnx']=digest(d/'mini_cpu.onnx')
base['harness']={n:digest(c/'research'/n) for n in ('speed.py','run_n3.py','mini_ort.py','mini_cpu.py','check_panels.py')}
dest=f/'lock.json'
if not dest.exists():dest.write_text(json.dumps(base,indent=2))
assert json.loads(dest.read_bytes())==base
print('locked',digest(dest))
print('source and weights changed from N3',sorted(n for n,h in base['n4'].items() if h!=base['n3'].get(n)))
for k in ('sq','mc','race'):
    data=rows(d,k)
    print(k,len(data),len(set(fingerprint(p['text']) for p in data)))
