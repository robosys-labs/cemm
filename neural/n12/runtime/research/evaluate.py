"""Same questions and policies, fresh state per item. Never read references in reader inference."""
import os,sys,json,time,hashlib,concurrent.futures as cf
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
root,data,dest=map(Path,sys.argv[1:4])
sys.path.insert(0,str(root.resolve()))
from engine import Machine
from questions import ask
from scoring import metric
mode=sys.argv[4]
brain=None
def run(x):
    global brain
    m=Machine()
    m.retain(x['text'])
    before=m.dump()
    q=x['q'];o=x.get('options')
    start=time.perf_counter()
    if mode=='reference':
        a=ask(m,q,0,choices=o,audit=True)
        rank=-1
        if o:
            g=m.view(0).choices(q,o)
            rank=max(range(len(o)),key=lambda j:g.scores[j])
        meta={}
    else:
        if brain is None:
            from bilateral import Reader
            brain=Reader(mode=mode)
        z=brain.read(m,q,choices=o)
        a=z.reply;rank=z.rank;meta=z.metrics
        if o and rank<0:
            g=m.view(0).choices(q,o)
            rank=max(range(len(o)),key=lambda j:g.scores[j])
            meta['forced_fallback']=True
    assert before==m.dump()
    chosen=next((j for j,y in enumerate(o or []) if a.a in [y,'My best guess is '+y+'.']),-1)
    return dict(id=x['id'],status=a.status,answer=a.a if a.status=='guess' else '',choice=chosen,rank=rank,ms=round(1000*(time.perf_counter()-start),2),meta=meta)
if __name__=='__main__':
    dest.mkdir(exist_ok=True)
    for key,sha in [('mc','0edcca5a0d8ca4cb04bf4e12cb62b4c57d4754648264f4567d68fc53184906f8'),('sq','c7e0c801daa14ada40e273c734d687481a43fd82edbcd58729a83ae57f75bbd6')]:
        p=data/(key+'.jsonl')
        assert hashlib.sha256(p.read_bytes()).hexdigest()==sha
        rows=list(map(json.loads,p.read_text(encoding='utf8').splitlines()))
        if key=='mc':rows=rows[:840]
        inputs=[{k:x[k] for k in ('text','q','id','options') if k in x} for x in rows]
        target=dest/(mode+'-'+key+'.jsonl')
        if target.exists() and len(target.read_text().splitlines())==len(rows): continue
        with cf.ProcessPoolExecutor(int(sys.argv[5])) as pool, target.open('w') as f:
            for i,(s,y) in enumerate(zip(rows,pool.map(run,inputs,chunksize=8),strict=True)):
                assert y['id']==s['id']
                if key=='sq': y['exact'],y['f1']=metric(y['answer'],s['refs'])
                else:
                    y['exact']=y['choice']==s['correct']
                    y['forced']=y['rank']==s['correct']
                print(json.dumps(y),file=f)
                if i%250==0:f.flush();print(key,i,flush=True)
        print(key,len(rows),flush=True)
