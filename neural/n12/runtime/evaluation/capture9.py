"""Recapture the illustrated cases against both pinned U9 builds, offline."""
import hashlib, json, shutil, subprocess, sys, tempfile
from pathlib import Path
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base))
from debug_nucleus import capture, render

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def verify(folder,target=None):
    for name,digest in read(folder/'lock.json').items():
        file=folder/(name+'.txt')
        if not file.exists():
            file=base/name
        if hashlib.sha256(file.read_bytes()).hexdigest()!=digest:
            raise ValueError(name)
        if target:
            (target/name).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(file,target/name)

def locked(case):
    with tempfile.TemporaryDirectory(prefix='U9-debug-') as temp:
        folder=Path(temp)
        verify(base/'evidence/locked',folder)
        shutil.copyfile(base/'debug_nucleus.py',folder/'debug_nucleus.py')
        runner="from debug_nucleus import *;t,q,r=json.load(sys.stdin);print(json.dumps(capture(t,q,r,limit=100)))"
        return json.loads(subprocess.check_output([sys.executable,'-B','-c',runner],cwd=temp,
                   input=json.dumps([case[k] for k in ('text','question','expected')]).encode()))

def main():
    if (base/'evidence10').is_dir():raise SystemExit('U9 replay requires the unmodified U9 tree. Run evaluation/capture10.py for U10.')
    verify(base/'evidence')
    runs=[]
    for case in read(base/'evaluation/debug_cases.json'):
        first=case['id']=='locked'
        r=locked(case) if first else capture(case['text'],case['question'],case['expected'],limit=100)
        r.update(id=case['id'],title=case['title'],build='U9 locked' if first else 'U9')
        print(r['title'],r['answer'],r['status'],r['rank'],len(r['sessions']),
              [c['site'] for c in r['cuts'] if not c['restored']],flush=True)
        runs.append(r)
    (base/'evidence/nucleus_traces.json').write_text(json.dumps(runs,separators=(',',':'),allow_nan=False),encoding='utf8')
    (base/'TRACES.html').write_text(render(runs),encoding='utf8')

if __name__=='__main__':
    main()
