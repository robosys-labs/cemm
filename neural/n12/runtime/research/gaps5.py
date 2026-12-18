import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scoring import metric
from check_panels import rows
from collections import Counter
d,a,b,f=map(Path,sys.argv[1:])
def read(p):return list(map(json.loads,p.read_text(encoding='utf8').splitlines()))
out={}
for k in ('sq','mc','race'):
    data=rows(d,k);g=read(a/('n4guard-'+k+'.jsonl'));m=read(b/('mini-'+k+'.jsonl'))
    key='exact' if k=='sq' else 'forced'
    z=out[k]=Counter();sample=[]
    for r,x,y in zip(data,g,m,strict=True):
        assert r['id']==x['id']==y['id']
        if x[key] and not y[key]:z['guard_only']+=1
        if x[key] or not y[key]:continue
        z['mini_only']+=1
        if k=='sq':
            t=x['meta'].get('neural') or ''
            if metric(t,r['refs'])[0]:z['right_neural']+=1
            elif metric(t,r['refs'])[1]:z['partial']+=1
            else:z['zero_overlap']+=1
        else:
            answer=r['options'][r['correct']].strip().casefold()
            z['nonverbatim' if answer not in r['text'].casefold() else 'verbatim']+=1
        if len(sample)<6:sample.append((r['id'],r['q'],x['answer'] if k=='sq' else r['options'][x['rank']],y['answer'] if k=='sq' else r['options'][y['rank']]))
    print(k,z,flush=True)
    for s in sample:print(str(s)[:175])
(f/'gaps.json').write_text(json.dumps(out,indent=2))
