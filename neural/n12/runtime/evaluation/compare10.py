"""Compare locked runs with the delivered U9 and preserve paired outcomes."""
import json,sys,hashlib,math
from collections import Counter
from pathlib import Path
import numpy as np
base=Path(__file__).resolve().parents[1]
e=base/'evidence10'

def load(p):
    return list(map(json.loads,p.read_text(encoding='utf8').splitlines()))

def summarize(z):
    def count(k):return sum(bool(x.get(k)) for x in z)
    def stage(k):return sum(x.get('stages',{}).get(k,0) for x in z)
    return dict(n=len(z),exact=count('exact'),f1=round(100*sum(x['f1'] for x in z)/len(z),4),
                wrong_guess=sum(x['status']=='guess' and not x['exact'] for x in z),
                statuses=dict(Counter(x['status'] for x in z)),reference_span=count('rank'),
                missing_span=len(z)-count('rank'),available=count('available'),literal=count('contiguous'),
                both_articles=count('dual'),both_correct=sum(x['dual'] and x['exact'] for x in z),
                overlap_correct=sum(x['grounded'] and x['exact'] for x in z),
                incomplete=count('incomplete'),composed=sum(x['route']=='composition' for x in z),
                composed_correct=sum(x['route']=='composition' and x['exact'] for x in z),
                conditional=count('conditional'),entities=sum(x.get('entities',0) for x in z) if 'entities' in z[0] else None,
                identity_cases=count('entities'),consulted=stage('used'),slot_fills=stage('bindings'),
                links=stage('linked'),inspected=stage('inspected'),
                joins=sum(bool(x.get('stages',{}).get('joins')) for x in z),
                relation_expressions=stage('relations'),world_writes=sum(x.get('writes',0) for x in z),
                no_query_view=sum(x.get('queried',True)==False for x in z))

def pair(z):
    a,b=[list(y) for y in zip(*z)]
    return dict(u9=summarize(a),u10=summarize(b),wins=sum(y['exact'] and not x['exact'] for x,y in z),
                losses=sum(x['exact'] and not y['exact'] for x,y in z))

def interval(a,b):
    x=np.array([[float(y[k])-float(w[k]) for k in ('exact','f1')] for w,y in zip(a,b,strict=True)])
    rng=np.random.default_rng(100191)
    diffs=np.vstack([x[rng.integers(0,len(x),(500,len(x)))].mean(axis=1) for _ in range(40)])
    return np.round(100*np.quantile(diffs,[.025,.975],axis=0),4).T.tolist()

def compare(folder):
    prior=load(folder/'u9.jsonl')+load(folder.parent/'u9run/release9.jsonl')
    current=load(folder/'final10.jsonl')
    assert len(current)==len(prior)==9423
    rows=list(zip(prior,current,strict=True))
    assert all(x['id']==y['id'] and x['split']==y['split'] for x,y in rows)
    assert all(x['sha']==y['sha'] for x,y in rows[:702])
    assert len({y['sha'] for x,y in rows[:702]})==702
    groups=dict(fresh=rows[:702],original=rows[702:5953],old=rows[702:],previous_1090=rows[-1090:],
                mc500=[p for p in rows if p[0]['split']=='mc500'])
    data={k:pair(z) for k,z in groups.items()}
    data['intervals']=interval(prior[:702],current[:702])
    for k in ['old-selector','masked','no-joins']:
        zz=load(folder/(k+'.jsonl'))
        assert len(zz)==702 and all(x['id']==y['id'] and x['sha']==y['sha'] for x,y in zip(zz,current))
        data[k]=pair(list(zip(zz,current)))
    fields='exact f1 status rank available grounded dual conditional operation incomplete'.split()
    with (e/'paired.jsonl').open('w',encoding='utf8') as f:
        for a,b in rows:
            obj=dict(id=b['id'],split=b['split'],sha=b['sha'],u9=[a[k] for k in fields],
                u10=[b[k] for k in fields],entities=b['entities'],use=b['stages'].get('used',0),
                joins=len(b['stages'].get('joins',[])),writes=b['writes'])
            print(json.dumps(obj,separators=(',',':')),file=f)
    data['fields']=fields
    data['artifacts']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [folder/(k+'.jsonl') for k in
                            ['u9','final10','masked','no-joins','old-selector']]}
    (e/'results.json').write_text(json.dumps(data,indent=2))
    for k in [*groups,'old-selector','masked','no-joins']:
        d=data[k]
        print(k,[(v['exact'],v['f1'],v['wrong_guess'],v['reference_span'],v['incomplete']) for v in [d['u9'],d['u10']]],d['wins'],d['losses'])
    print(data['intervals'],data['fresh']['u10'])
if __name__=='__main__':compare(Path(sys.argv[1]))
