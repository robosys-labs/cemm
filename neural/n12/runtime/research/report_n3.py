from pathlib import Path
import sys,json,re
import numpy as np
from collections import Counter
from check_panels import rows
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scoring import metric
d,f=map(Path,sys.argv[1:3])
def read(p):return list(map(json.loads,p.read_text(encoding='utf8').splitlines()))
def compare(ids,a,b):
    z=np.stack([np.bincount(ids,weights=v) for v in [a,b,np.ones(len(a))]],axis=1)
    gen=np.random.default_rng(810)
    x,y,n=np.concatenate([z[gen.integers(len(z),size=(200,len(z)))].sum(1) for _ in range(50)]).T
    return dict(won=int((b>a).sum()),lost=int((a>b).sum()),delta=100*float(b.mean()-a.mean()),
        relative=100*float(b.sum()/a.sum()-1),error_reduction=100*float((b.sum()-a.sum())/(len(a)-a.sum())),
        ci=np.percentile(100*(y-x)/n,[2.5,97.5]).tolist())
out={}
for k,size in [('sq',3335),('mc',840),('race',1436)]:
    panel=rows(d,k)
    ids=np.unique([r['text'] for r in panel],return_inverse=True)[1]
    assert size==len(panel)==len({r['id'] for r in panel})
    key='exact' if k=='sq' else 'forced'
    out[k]=summ=dict(n=len(panel),passages=int(ids.max())+1)
    groups={}
    for m in ['n2','n3','mini']:
        data=read(f/(m+'-'+k+'.jsonl'))
        groups[m]=data
        for r,x in zip(panel,data,strict=True):
            assert r['id']==x['id']
            if k=='sq':assert metric(x['answer'],r['refs'])==(x['exact'],x['f1'])
            else:
                assert (x['rank']==r['correct'])==x['forced'] and (x['choice']==r['correct'])==x['exact']
                assert 0<=x['rank']<4
                if m!='mini':
                    matches=[j for j,z in enumerate(r['options']) if x['answer'] in [z,'My best guess is '+z+'.']]
                    assert next(iter(matches),-1)==x['choice']
        s=summ[m]=dict(correct=sum(x[key] for x in data),ordinary=sum(x['exact'] for x in data),
            attempts=sum(x['status']=='guess' for x in data),status=Counter(x['status'] for x in data))
        s['wrong']=s['attempts']-s['ordinary']
        if k=='sq':s['f1']=100*np.mean([x['f1'] for x in data])
        if m=='n3':
            s['route']=Counter(x['meta']['route'] for x in data)
            s['mode']=Counter(str((x['meta'].get('causal') or {}).get('mode'))+' '+x['status'] for x in data if x['meta']['route']=='causal')
            s['arbitration']=Counter(x['meta']['arbitration'] for x in data)
            s['holds']=Counter(str((x['meta'].get('review') or {}).get('decision')) for x in data if x['status']!='guess')
        p=f/(('mini_onnx' if m=='mini' else m)+'-timing.jsonl')
        if p.exists():
            idx={x['id']:x for x in data}
            timed=[x for x in read(p) if x['panel']==k]
            if m=='n2':sample=[x['id'] for x in timed]
            assert sample==[x['id'] for x in timed] and len(set(sample))==40
            s['timing_matches']=sum(idx[x['id']]['answer' if k=='sq' else 'rank']==x['output' if k=='sq' else 'rank'] for x in timed)
    def vec(m,t=key):return np.array([r[t] for r in groups[m]],int)
    for name in ('n2','mini'):summ['vs_'+name]=compare(ids,vec(name),vec('n3'))
    if k!='sq':summ['ordinary_change']=compare(ids,vec('n2','exact'),vec('n3','exact'))
    for slice_name,sel in [('why',[bool(re.search(r'\b(why|purpose|reason)\b',r['q'],re.I)) for r in panel]),
        ('multiple',[r.get('kind')=='multiple' for r in panel]),('mc160',[str(r['id']).startswith('mc160') for r in panel])]:
        if sum(sel):summ[slice_name]=dict(n=sum(sel),**{m:int(vec(m)[sel].sum()) for m in groups})
    cases=Counter()
    for r,a,b in zip(panel,groups['n2'],groups['n3']):
        if a['exact']!=b['exact']:
            bmeta=b['meta']
            cases[(('win ' if b['exact'] else 'loss ')+bmeta['arbitration'])]+=1
    summ['changes']=cases
    print(k,json.dumps(summ))
(f/'comparison.json').write_text(json.dumps(out,indent=2))
