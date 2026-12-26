"""Check the distributed diagnostic files, then measure suites and story panels."""
from pathlib import Path
import json,sys,hashlib,subprocess,os
ROOT=Path(__file__).resolve().parent

def seal():
    historical={'results/age5_general_comprehension_1.4.0a7.json',
                'CEMM_Sapiens_1.4.0a7_Age5_General_Comprehension_Audit.md'}
    for line in (ROOT/'AGE5_DIAGNOSTIC_CONTENTS.sha256').read_text().splitlines():
        digest,name=line.split(None,1)
        path=ROOT/name
        if name in historical and not path.exists():
            print('Absent historical artifact:', name,file=sys.stderr)
            continue
        if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError(name)

def check():
    seal()
    for folder in ['checks','acceptance','tests']:
        print('Running',folder,file=sys.stderr,flush=True)
        subprocess.run([sys.executable,'-B','-m','unittest','discover','-s',folder,'-v'],
                       cwd=ROOT,check=True)
    from evaluation.age5_general_comprehension import run as age5
    from evaluation.gutenberg_child import run as child
    from evaluation.transfer_15 import run
    report={'age5':age5()['summary'],'gutenberg':child()['summary']}
    for name,prose in [('transfer',False),('prose',True)]:
        panel=run(prose)
        report[name]={k:v for k,v in panel.items() if k!='results'}
    from evaluation.ordinary_a3 import run as ordinary
    for key,unseen in [('development_64',False),('second_48',True),('final_48',False)]:
        panel=ordinary(unseen,final=key=="final_48")
        report[key]={k:v for k,v in panel.items() if k not in ('records','results')}
    print(json.dumps(report,indent=2))

if __name__=='__main__':
    os.chdir(ROOT)
    check()
