"""Offline paired replay of first exposures and release. No test keys enter the reader."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import hashlib,json,os,subprocess,sys
root=Path(__file__).resolve().parents[1]
results=root/'results'/'1.5.0a6'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(base,manifest):
    for line in manifest.read_text().splitlines():
        digest,name=line.split(None,1)
        if sha(base/name)!=digest:raise ValueError(name)
def execute(build,script,destination,*flags):
    args=[sys.executable,'-B',str(root/'evaluation'/(script+'.py')),str(build),*flags]
    got=subprocess.check_output(args,cwd=root,env={**os.environ,'PYTHONHASHSEED':'42','OPENBLAS_NUM_THREADS':'1'})
    actual=json.loads(got)
    expected=json.loads((destination.with_suffix('.json')).read_text())
    if actual!=expected:
        raise ValueError(f'Changed output {script} {build} {actual["summary"]}')
    print(script,build.name,actual['summary'],'complete',actual['complete'],flush=True)
def run():
    check(root,results/'frozen.sha256')
    with TemporaryDirectory() as work:
        base=Path(work)/'a4'
        with ZipFile(results/'a4_runtime.zip') as z:z.extractall(base)
        execute(base,'ordinary_a4',results/'a4_original','--final')
        execute(root,'ordinary_a4',results/'a4_revised','--final')
        for folder,script,repeat in [('first','ordinary_a6','retest'),('second','blind_final','retest_second'),('','literal',None)]:
            out=results/folder
            check(root,out/'panel.sha256')
            execute(base,script,out/'original')
            saved=root
            if folder:
                saved=Path(work)/folder
                with ZipFile(out/'snapshot.zip') as z:z.extractall(saved)
                check(saved,out/'frozen.sha256')
            execute(saved,script,out/'revised')
            if repeat:execute(root,script,results/repeat)
if __name__=='__main__':run()
