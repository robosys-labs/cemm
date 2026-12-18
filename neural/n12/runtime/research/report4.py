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
    for m in ['n2','n3','n4','mini']:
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
        if m in ('n3','n4'):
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
    for name in ('n2','n3','mini'):summ['vs_'+name]=compare(ids,vec(name),vec('n4'))
    for name in ('n2','n3'):
        summ['ordinary_'+name]=compare(ids,vec(name,'exact'),vec('n4','exact'))
    for slice_name,sel in [('why',[bool(re.search(r'\b(why|purpose|reason)\b',r['q'],re.I)) for r in panel]),
        ('multiple',[r.get('kind')=='multiple' for r in panel]),('mc160',[str(r['id']).startswith('mc160') for r in panel])]:
        if sum(sel):summ[slice_name]=dict(n=sum(sel),**{m:int(vec(m)[sel].sum()) for m in groups})
    cases=Counter()
    for r,a,b in zip(panel,groups['n2'],groups['n4']):
        if a['exact']!=b['exact']:
            bmeta=b['meta']
            cases[(('win ' if b['exact'] else 'loss ')+bmeta['arbitration'])]+=1
    summ['changes']=cases

    decision=Counter();sources=[];neural=Counter()
    import csv
    for r,a,b in zip(panel,groups['n2'],groups['n4']):
        info=b['meta'];proof=info.get('causal') or {}
        decision[(info.get('interpretation') or {}).get('condition','none')]+=1
        if info.get('route')=='causal':
            sources.append(dict(id=b['id'],kind=proof.get('mode'),state=proof.get('state'),status=b['status'],
                           correct=b['exact'],before=a['exact'],sites=info.get('sites')))
        if k=='sq':
            success=metric(info.get('neural') or '',r['refs'])[0]
            neural[('valid' if success else 'other')+(' delivered' if b['exact'] else ' missed')]+=1
    summ.update(conditions=decision,proof_decisions=sources,neural=neural)
    if k=='sq' and (f/'historical.json').exists():
        old=set(json.loads((f/'historical.json').read_bytes()))
        summ['historical']={m:sum(z['exact'] for z in g if z['id'] in old) for m,g in groups.items()}
        summ['historical_changes']=Counter(str(a['exact'])+' to '+str(b['exact']) for a,b in zip(groups['n2'],groups['n4']) if a['id'] in old)
    if k!='sq':
        summ['two_sites']=Counter('correct' if z['forced'] else 'wrong' for z in groups['n4'] if len(z['meta'].get('option_evidence',[]))>1)
    with (f/(k+'-changes.csv')).open('w',encoding='utf-8-sig',newline='') as file:
        w=csv.writer(file)
        w.writerow(['Question ID','N2 ordinary correct','N3 ordinary correct','N4 ordinary correct','N2 assessment correct','N3 assessment correct','N4 assessment correct','MiniLM assessment correct','N4 route','N4 arbitration','N4 state','N4 sites'])
        for a,b,c,t in zip(*groups.values()):
            w.writerow([a['id'],a['exact'],b['exact'],c['exact'],a[key],b[key],c[key],t[key],c['meta'].get('route'),c['meta'].get('arbitration'),
                c['status'],','.join(str(x) for x in c['meta'].get('sites',[]))])
    print(k,[(m,summ[m]['correct'],summ[m]['ordinary'],summ[m]['wrong'],summ[m].get('timing_matches')) for m in groups])
    print('vs N2',summ['vs_n2'],'vs N3',summ['vs_n3'])
(f/'comparison.json').write_text(json.dumps(out,indent=2))
