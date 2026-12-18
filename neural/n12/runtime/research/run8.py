import os,sys,time,json,concurrent.futures as cf
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false',HF_HUB_OFFLINE='1')
from check_panels import rows,lock,digest as digest_local
from extra8 import panel
root,d,folder=map(Path,sys.argv[1:4])
mode=sys.argv[4]
sys.path.insert(0,str(root.resolve()))
from scoring import metric
from engine import Machine
from bilateral import Reader
reader=None
def run(x):
    global reader
    t,q,opt=x
    if mode=='mini':
        if reader is None:
            from mini_cpu import build
            reader=build(d,gpu=True)
        answer,rank=reader(t,q,opt)
        return dict(answer=answer,choice=rank,rank=rank,status='guess',meta={})
    if reader is None:reader=Reader(reconcile=mode!='off') if mode not in ('n7','n2') else Reader()
    m=Machine();m.retain(t);before=m.dump()
    z=reader.read(m,q,choices=opt)
    a=z.reply;rank=z.rank
    if opt and rank<0:
        g=m.view(0).choices(q,opt)
        rank=max(range(len(opt)),key=lambda j:g.scores[j])
        z.metrics['forced_fallback']=True
    assert m.dump()==before
    chosen=next((j for j,y in enumerate(opt or []) if a.a in [y,'My best guess is '+y+'.']),-1)
    return dict(status=a.status,answer=a.a if a.status=='guess' else '',choice=chosen,rank=rank,meta=z.metrics)
if __name__=='__main__':
    frozen=json.loads((folder/'lock.json').read_text())
    assert lock(root)==frozen[mode if mode in ('n7','n2') else 'n8']
    assert digest_local(Path(__file__))==frozen['run8']
    if mode=='mini':
        from check_panels import digest
        assert all(digest(d/f)==h for f,h in frozen['mini'].items())
    for k in sys.argv[6:] or ['race','mc','sq']:
        data=panel(folder) if k=='extra' else rows(d,k);t=time.time()
        inputs=[(r['text'],r['q'],r.get('options')) for r in data]
        path=folder/(mode+'-'+k+'.jsonl')
        with cf.ProcessPoolExecutor(int(sys.argv[5])) as pool,path.open('w',encoding='utf8') as out:
            answers=map(run,inputs) if mode=='mini' else pool.map(run,inputs,chunksize=6)
            for i,(r,z) in enumerate(zip(data,answers,strict=True)):
                z['id']=r['id']
                if k in ('sq','extra'):z['exact'],z['f1']=metric(z['answer'],r['refs'])
                else:
                    assert z['rank'] in range(4)
                    z.update(exact=z['choice']==r['correct'],forced=z['rank']==r['correct'])
                print(json.dumps(z),file=out)
                if i%400==0:out.flush();print(mode,k,i,round(time.time()-t,2),flush=True)
        print(mode,k,len(data),'complete',round(time.time()-t,2),flush=True)


