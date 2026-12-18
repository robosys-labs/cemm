"""Matched first responses. Only the unchanged passage and question reach open inference."""
from pathlib import Path
import sys,os,json,time,hashlib
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
for var in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[var]='1'
sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from engine import Machine
from questions import ask
from scoring import norm,metric
from prose import words
from itertools import groupby

def configure(mode):
    if mode=='no-mentions':
        # Keep local ports, competing text spans, topic evidence and old links.
        from activation import Recall
        init=Recall.__init__
        def local(self,*args,**kw):
            init(self,*args,**kw)
            self.names.clear()
        Recall.__init__=local
    elif mode=='no-descriptions':
        # Intervention in the ranking view only. No change to original text.
        from activation import Recall
        from copy import copy
        from collections import defaultdict
        init=Recall.__init__
        def remove(self,s,*args,**kw):
            temp=copy(s)
            temp.index=defaultdict(list,{k:[e for e in v if e[0][0]!='kind'] for k,v in s.index.items()})
            temp._learned={}
            init(self,temp,*args,**kw)
        Recall.__init__=remove
    elif mode=='no-analogies':
        from session import Session
        Session.learned=lambda s,source:{}
    elif mode=='no-activation':
        import activation
        from session import Session
        Session.learned=lambda s,source:{}
        activation.plan=lambda q:None
        activation.Recall.features=lambda self,a,b:[0]*28
        import derivation
        from unittest.mock import patch
        original=derivation.conjunction
        def plain(*args):
            for z in original(*args):
                if 'shared modifier' not in z[3]:yield z
        derivation.conjunction=plain
def evaluate(r):
    m=Machine()
    start=time.perf_counter()
    ids=m.retain(r['text'])
    before=m.dump()
    a=ask(m,r['q'],0,audit=True)
    d=a.details or {}
    basis=d.get('acquisition',{})
    elapsed=time.perf_counter()-start
    chosen=-1
    if r.get('options'):
        o=ask(m,r['q'],0,choices=r['options'])
        if o.status=='guess':
            chosen=next((k for k,x in enumerate(r['options']) if o.a in [x,"My best guess is "+x+"."]),-1)
    assert before==m.dump()
    text=r['text']
    refs={norm(s) for s in r['refs']}
    answer=a.a if a.status=='guess' else ''
    exact,f1=metric(answer,r['refs'])
    spans=d.get('spans',[])
    rank=next((i for i,(l,h) in enumerate(spans,1) if norm(text[l:h]) in refs),0)
    candidates=d.get('candidates',[])
    c=candidates[0] if candidates and answer else {}
    support=c.get('support',[])
    locations=[(m.record(i)['meta']['start'],m.record(i)['meta']['start']+len(m.record(i)['raw'])) for i in support]
    pos=r.get('positions',[])
    grounded=bool(pos and all(any(x<h and y>l for l,h in locations) for x,y in pos))
    dual=bool(pos and any(x<r['cut'] for x,y in locations) and any(x>r['cut'] for x,y in locations))
    one=' '+norm(text)+' '
    contiguous=any(' '+ref+' ' in one for ref in refs)
    available=bool(rank or (exact and d.get('route')=='composition'))
    hyp=any(norm(z['text']) in refs and z['state']=='unresolved' for z in d.get('hypotheses',[]))
    return dict(id=r['id'],split=r['split'],kind=r.get('kind'),answer=answer,status=a.status,
                mode=d.get('validation',{}).get('mode'),rule=d.get('rule'),route=d.get('route'),raw=d.get('raw'),
                eligible=len(spans),rank=rank,available=available,hyp=hyp,rawhit=norm(d.get('raw','')) in refs,
                exact=bool(exact),f1=f1,contiguous=contiguous,sites=support,grounded=grounded,dual=dual,
                incomplete=d.get('incomplete',False),conditional=bool(c.get('assumption')),
                choice=chosen,correct=chosen==r.get('correct'),sec=elapsed,
                suspended_hit=any(norm(z['text']) in refs for z in d.get('suspended',[])),
                explanation=c.get('path',[]),documents=len(ids),
                operation=d.get('operation'),learned=d.get('learned',False),basis=basis,
                constructed=bool(answer and not (' '+norm(answer)+' ' in one)),
                candidate_form=bool(rank),all_references_present=contiguous)

def read(out,sets):
    digest=json.loads(Path(__file__).with_name('frozen9.json').read_text())
    for name in sets:
        path=(out if name in ('pairs','links') else out.parent/'u8run' if name in ('compare','bridge','practice','practiceB','order2','bridge2') else out.parent/'u7run')/(name+'.jsonl')
        assert hashlib.sha256(path.read_bytes()).hexdigest()==digest[path.name]
        yield from map(json.loads,path.read_text(encoding='utf8').splitlines())
if __name__=='__main__':
    out=Path(sys.argv[2])
    rows=list(read(out,sys.argv[4:]))
    t=time.perf_counter()
    with (out/(sys.argv[3]+'.jsonl')).open('x',encoding='utf8') as f,ProcessPoolExecutor(5,initializer=configure,initargs=(sys.argv[3],)) as pool:
        for i,result in enumerate(pool.map(evaluate,rows,chunksize=5),1):
            print(json.dumps(result),file=f)
            if not i%100:f.flush()
    print(len(rows),round(time.perf_counter()-t,1))

