from pathlib import Path
import json,sys,zipfile,shutil,hashlib
from check_panels import digest,lock
r,n2,n6,d,b,z,f=map(Path,sys.argv[1:])
assert digest(b/'lock.json')=='03f562b2105974dd871d68806a59fb879a58be89881ce6dd53a8b319290fc403'
old=json.loads((b/'lock.json').read_bytes())
for tree,name in [(n2,'n2'),(n6,'n6')]:assert lock(tree)==old[name]
for name in ['mini','panels']:
    for k,v in old[name].items():assert digest(d/k)==v
assert digest(d/'mini_cpu.onnx')==old['mini_onnx']
assert digest(z)=='1fc040f3168541095e01adaeee1d88b8fb11881d881efde37d3d908f32b9e245'
h={k:old[k] for k in ['n2','n6','mini','panels','mini_onnx','harness']}
for k,v in old['harness'].items():assert digest(r/'research'/k)==v
h.update(previous=digest(b/'lock.json'),run7=digest(r/'research/run7.py'),n7=lock(r),inputs={},original=digest(b/'original-joins.json'))
with zipfile.ZipFile(z) as a:
    for name in ['historical.json','original-joins.json','high-hash.txt']+[m+'-'+k+'.jsonl' for k in ['sq','mc','race','high']for m in ['n2','n6','mini']]:
        data=a.read('runs/'+name)
        assert data==(b/name).read_bytes()
        (f/name).write_bytes(data);h['inputs'][name]=digest(b/name)
assert digest(b/'high-panel.json')==(f/'high-hash.txt').read_text()
shutil.copyfile(b/'high-panel.json',f/'high-panel.json')
h['blind_trial']=digest(r/'research/blind7.py')
h['high_trial']=digest(r/'research/high7.py')
h['fresh_trial']=digest(r/'research/fresh7.py')
h['first']=digest(f/'first/lock.json')
assert h['first']=='ca5620811e7d69b2c66d1421f089b59e230d586753d2b02886c64e2be3c0ba44'
first=json.loads((f/'first/lock.json').read_bytes())
assert set(first['n7'])==set(h['n7'])
assert [k for k,v in first['n7'].items() if h['n7'][k]!=v]==['interpretation7.py']
p=f/'lock.json'
if p.exists():assert h==json.loads(p.read_bytes())
else:p.write_text(json.dumps(h,indent=2))
print('locked',digest(p),len(h['n7']))
