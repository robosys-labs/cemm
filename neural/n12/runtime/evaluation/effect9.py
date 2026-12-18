"""Attribution on all reserved exact answers. Losing either support and recovering the cut."""
from pathlib import Path
import os,sys,json,hashlib
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine import Machine
from questions import ask
from scoring import metric

def test(pair):
    r,x,old,off,plain=pair
    m=Machine()
    ids=m.retain(r['text'])
    cut=m.clock
    def read(m,asof=None):
        state=m.dump()
        a=ask(m,r['q'],0,asof=asof,audit=True)
        assert m.dump()==state and not m.view(0).history
        return a.a if a.status=='guess' else ''
    assert read(m)==x['answer']
    needed=[]
    for first in [True,False]:
        copy=Machine.load(m.dump())
        for n in ids:
            if (copy.record(n)['meta']['start']<r['cut'])==first:copy.withdraw(n,'document')
        answer=read(copy)
        needed.append(not bool(metric(answer,r['refs'])[0]))
        assert read(copy,cut)==x['answer']
    return dict(id=r['id'],split=r['split'],first=needed[0],second=needed[1],both=all(needed),
        both_annotated=all(needed) and x['grounded'],overlap=x['grounded'],dual=x['dual'],
        gained=not old['exact'],needs_activation=not off['exact'],needs_analogy=not plain['exact'],
        strict=all(needed) and x['grounded'] and not old['exact'] and not off['exact'])
if __name__=='__main__':
    out=Path(sys.argv[1])
    manifest=json.loads(Path(__file__).with_name('frozen9.json').read_text())
    def load(k):
        p=out/(k+'.jsonl')
        if p.name in manifest:assert hashlib.sha256(p.read_bytes()).hexdigest()==manifest[p.name]
        return list(map(json.loads,p.read_text().splitlines()))
    cases=[]
    for row in zip(load('pairs')+load('links'),load('u9')[7631:],load('u8'),load('no-activation'),load('no-analogies'),strict=True):
        assert len({r['id'] for r in row})==1
        if row[1]['exact']:cases.append(row)
    with ProcessPoolExecutor(4) as pool:rows=list(pool.map(test,cases,chunksize=3))
    g=Counter()
    for t in rows:g.update({k:int(v) for k,v in t.items() if type(v) is bool})
    print(len(rows),g)
    Path('evidence/withdrawal.json').write_text(json.dumps(dict(n=len(rows),counts=g,rows=rows),indent=2))

