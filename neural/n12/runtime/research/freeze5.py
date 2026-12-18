import json,sys
from pathlib import Path
from check_panels import digest,lock
from shutil import copyfile
r,n2,guard,d,old,original,f=map(Path,sys.argv[1:])
p=old/'lock.json'
assert digest(p)=='e902efd56cd859dcf6975dbe7e0af43d2f84bd1f81714ffaecbecf68a94a4f1d'
h=json.loads(p.read_bytes())
for name,tree in [('n2',n2),('n4guard',guard)]:assert h[name]==lock(tree),name
for name in ('panels','mini'):
    for file,w in h[name].items():assert digest(d/file)==w,file
assert digest(d/'mini_cpu.onnx')==h['mini_onnx']
for name,w in h['harness'].items():assert digest(r/'research'/name)==w,name
h.update(n5=lock(r),off=lock(r),previous_lock=digest(p),baseline_files={})
for m in ('n2','n4guard','mini'):
    for k in ('sq','mc','race'):
        filename=m+'-'+k+'.jsonl'
        src=(old if m=='n4guard' else original)/filename
        h['baseline_files'][filename]=digest(src)
        copyfile(src,f/filename)
copyfile(original/'historical.json',f/'historical.json')
h['run5']=digest(r/'research'/'run5.py')
frozen=f/'lock.json'
if frozen.exists():assert h==json.loads(frozen.read_bytes())
else:frozen.write_text(json.dumps(h,indent=2))
print('Locked',len(h['n5']),digest(frozen))
