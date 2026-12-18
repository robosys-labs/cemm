import os,sys,hashlib,json,time,concurrent.futures as cf
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from neuro_infer import predict
from option_review import matrix
from evidence_map import inputs
from check_panels import rows,digest
def collect(case):
    t,q,opts=case[:3]
    p=predict(t,q,True)
    return inputs(p,opts,matrix(p,opts))[0]
def fingerprint(s):return hashlib.sha256(''.join(c for c in s.casefold() if c.isalnum()).encode()).hexdigest()
if __name__=='__main__':
    data,f=map(Path,sys.argv[1:])
    assert digest(data/'middle_train')=='33a9d28467c326b13684bddd651a3bdc057aea61b35f93258c95efd76a435f63'
    assert digest(data/'teach.jsonl')=='229f8ce9afa6231724a2f83362b49ebb8490a5d10983ab4ef6414e78f381e12c'
    import pyarrow.parquet as pq
    exclude={fingerprint(z['text']) for k in ('sq','mc','race') for z in rows(data,k)}
    raw=[(r['text'],r['q'],r['options'],r['correct'],0) for r in map(json.loads,(data/'teach.jsonl').read_text().splitlines()) if r['split'].endswith('.train')]
    raw.extend((r['article'],r['question'],r['options'],'ABCD'.index(r['answer']),1) for r in pq.read_table(data/'middle_train').to_pylist())
    train=[];skip=0
    for t,q,o,label,g in raw:
        h=fingerprint(t)
        if h in exclude:skip+=1;continue
        if len(t)>4500 or len(q)>600 or len(o)!=4 or not q.strip() or not t.strip():continue
        train.append((t,q,o,label,g,int(h[:8],16)%10==0))
    print('excluded overlaps',skip,'train + dev',len(train),flush=True)
    xs=[];t=time.time()
    with cf.ProcessPoolExecutor(5) as pool:
        for j,x in enumerate(pool.map(collect,train,chunksize=16)):
            xs.append(x)
            if j%2000==0:print(j,round(time.time()-t,1),flush=True)
    np.savez(f/'options.npz',x=np.stack(xs),meta=np.array([z[-3:] for z in train]))
    print('ready',len(xs),round(time.time()-t,1))
