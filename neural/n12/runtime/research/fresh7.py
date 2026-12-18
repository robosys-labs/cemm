"""Select RACE High passages once, after the release freeze, by a fixed digest order."""
from pathlib import Path
import sys,json,hashlib,os,time
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false',HF_HUB_OFFLINE='1')
from check_panels import digest,lock,rows
d,f=map(Path,sys.argv[1:3])
assert digest(Path(__file__))==json.loads((f/'lock.json').read_bytes())['fresh_trial']
mode=sys.argv[3];p=f/'fresh-panel.json'
def key(text):
    return hashlib.sha256(''.join(x for x in text.casefold() if x.isalnum()).encode()).hexdigest()
if mode=='select':
    import pyarrow.parquet as pq
    assert digest(d/'high_test')=='97ef697f4c81e804eb43e7a667a6ac7bb06c11a99cfa537997ae5e2f6c5db2b7'
    exclude={key(x['text']) for k in ('sq','mc','race') for x in rows(d,k)}
    exclude.update(key(x['article']) for x in pq.read_table(d/'middle_train',columns=['article']).to_pylist())
    exclude.update(key(x['text']) for x in map(json.loads,(d/'teach.jsonl').read_bytes().splitlines()))
    train=Path(sys.argv[4])
    assert digest(train)=='3527663986b8295af4f7fcdff1ba1ff3f72d07d61a20f487cb238a6ef92fd955'
    exclude.update(key(x['context']) for a in json.loads(train.read_bytes())['data'] for x in a['paragraphs'])
    panel=pq.read_table(d/'high_test').to_pylist()
    hashes=sorted({key(x['article']) for x in panel}-exclude)[150:225]
    assert len(hashes)==75
    out=[dict(text=x['article'],q=x['question'],options=x['options'],id='H'+str(i+1),correct='ABCD'.index(x['answer'])) for i,x in enumerate(panel) if key(x['article']) in hashes]
    if p.exists():assert json.loads(p.read_bytes())==out
    else:p.write_text(json.dumps(out))
    print('passages',len(hashes),'rows',len(out),'hash',digest(p))
    (f/'fresh-hash.txt').write_text(digest(p))
    sys.exit()
assert digest(p)==(f/'fresh-hash.txt').read_text()
panel=json.loads(p.read_bytes())
if mode=='score':
    import numpy as np
    ids=np.unique([key(r['text']) for r in panel],return_inverse=True)[1]
    out={};v={}
    for m in ['n2','n6','n7','mini']:
        answers=list(map(json.loads,(f/(m+'-fresh.jsonl')).read_bytes().splitlines()))
        assert all(y['id']==r['id'] and y['rank'] in range(4) for y,r in zip(answers,panel,strict=True))
        v[m]=np.array([z['rank']==r['correct'] for z,r in zip(answers,panel)],int)
        out[m]=dict(forced=int(v[m].sum()),n=len(panel),passages=int(ids.max())+1,ordinary=sum(z['choice']==r['correct']for z,r in zip(answers,panel)))
    for m in ['n2','n6','mini']:
        diff=v['n7']-v[m];ix=np.random.default_rng(6109).integers(0,75,(10000,75))
        delta=100*np.bincount(ids,weights=diff)[ix].sum(1)/np.bincount(ids)[ix].sum(1)
        out[m]['n7_delta_ci']=np.percentile(delta,[2.5,97.5]).tolist()
    (f/'fresh-targets.json').write_text(json.dumps([x['correct'] for x in panel]))
    (f/'fresh.json').write_text(json.dumps(out,indent=1));print(out);sys.exit()
root=Path(sys.argv[4]);sys.path.insert(0,str(root.resolve()))
h=json.loads((f/'lock.json').read_bytes())
if mode=='mini':
    assert all(digest(d/k)==v for k,v in h['mini'].items())
    from mini_cpu import build
    net=build(d,gpu=True)
else:
    assert lock(root)==h[mode]
    from engine import Machine
    from bilateral import Reader
    reader=Reader()
def run(t,q,o):
    if mode=='mini':
        _,j=net(t,q,o);return j,j
    m=Machine();m.retain(t);b=m.dump()
    z=reader.read(m,q,choices=o)
    assert b==m.dump()
    j=z.rank
    if j<0:
        order=m.view(0).choices(q,o)
        j=max(range(4),key=lambda i:order.scores[i])
    chosen=next((i for i,y in enumerate(o) if z.reply.a in [y,'My best guess is '+y+'.']),-1)
    return j,chosen
with (f/(mode+'-fresh.jsonl')).open('w') as out:
    for i,r in enumerate(panel):
        j,a=run(r['text'],r['q'],r['options'])
        print(json.dumps(dict(id=r['id'],rank=j,choice=a)),file=out)
        if i%100==0:print(mode,i,flush=True)
print(mode,len(panel))

