from pathlib import Path
import json,sys,zipfile,shutil,hashlib
from check_panels import digest,lock
r,n2,n7,d,b,z,f=map(Path,sys.argv[1:])
assert digest(b/'lock.json')=='9c7573b150c3a6e5d712904c117d716ba76366ae7ebd10598a0d17f69066bb57'
old=json.loads((b/'lock.json').read_bytes())
for tree,name in [(n2,'n2'),(n7,'n7')]:assert lock(tree)==old[name]
for name in ['mini','panels']:
    for k,v in old[name].items():assert digest(d/k)==v
assert digest(d/'mini_cpu.onnx')==old['mini_onnx']
assert digest(z)=='4211e5465aea8c3e152eef58ea65b1678081d5f6276bb29efdaed784d5c70840'
h={k:old[k] for k in ['n2','n7','mini','panels','mini_onnx','harness']}
for k,v in old['harness'].items():assert digest(r/'research'/k)==v
h.update(previous=digest(b/'lock.json'),run8=digest(r/'research/run8.py'),n8=lock(r),inputs={},original=digest(b/'original-joins.json'))
with zipfile.ZipFile(z) as a:
    for name in ['historical.json','original-joins.json']+[m+'-'+k+'.jsonl' for k in ['sq','mc','race' ]for m in ['n2','n7','mini']]:
        data=a.read('runs/'+name)
        assert data==(b/name).read_bytes()
        (f/name).write_bytes(data);h['inputs'][name]=digest(b/name)

for name in ('extra8','trace8','high8'):
    h[name]=digest(r/('research/'+name+'.py'))
h['fit']=digest(d/'fit.jsonl')
h['traces']=digest(f/'n7-trace.jsonl')
h['first']='211a3c24e8d1b4e6ce46bffa061c6d624db829a11a7b8cfe683874acd4531e4f'
assert digest(f/'first/lock.json')==h['first']
first=json.loads((f/'first/lock.json').read_bytes())
assert set(first['n8'])==set(h['n8'])
assert set(k for k in h['n8'] if first['n8'][k]!=h['n8'][k])=={'semantic_math/completion.py','english8.py','reconcile8.py'}
p=f/'lock.json'
if p.exists():assert h==json.loads(p.read_bytes())
else:p.write_text(json.dumps(h,indent=2))
print('locked',digest(p),len(h['n8']))
