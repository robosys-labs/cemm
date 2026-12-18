from pathlib import Path
import json,sys,zipfile,shutil,hashlib
from check_panels import digest,lock
r,n2,n5,d,b,z,f=map(Path,sys.argv[1:])
assert digest(b/'lock.json')=='864e40fa771b1c2b566d0e9690ea90cf899c67229890d8969750a4ed60dff88d'
old=json.loads((b/'lock.json').read_bytes())
for tree,name in [(n2,'n2'),(n5,'n5')]:assert lock(tree)==old[name]
for name in ['mini','panels']:
    for k,v in old[name].items():assert digest(d/k)==v
assert digest(d/'mini_cpu.onnx')==old['mini_onnx']
assert digest(z)=='1377c3130f63dd98a05ffd9e909bcac9d5163e2c2aa07cb73a80c0b5404462e7'
h={k:old[k] for k in ['n2','n5','mini','panels','mini_onnx','harness']}
for k,v in old['harness'].items():assert digest(r/'research'/k)==v
h.update(previous=digest(b/'lock.json'),run6=digest(r/'research/run6.py'),n6=lock(r),inputs={},original=digest(f/'original-joins.json'))
with zipfile.ZipFile(z) as a:
    for name in ['historical.json','failure-locations.json']+[m+'-'+k+'.jsonl' for k in ['sq','mc','race']for m in ['n2','n5','mini']]:
        data=a.read('runs/'+name)
        assert data==(b/name).read_bytes()
        (f/name).write_bytes(data);h['inputs'][name]=digest(b/name)
p=f/'lock.json'
if p.exists():assert h==json.loads(p.read_bytes())
else:p.write_text(json.dumps(h,indent=2))
print('locked',digest(p),len(h['n6']))
