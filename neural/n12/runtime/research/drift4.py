"""Compare frozen outputs, including prior baselines and effects of independent decisions."""
from pathlib import Path
from collections import Counter
import sys,json
from check_panels import rows
d,f,old=map(Path,sys.argv[1:])
def read(p):return list(map(json.loads,p.read_text(encoding='utf8').splitlines()))
out={}
for k in ['sq','mc','race']:
    panel=rows(d,k)
    g=out[k]={};runs={}
    for m in ('n2','n3','mini','n4'):
        file=m+'-'+k+'.jsonl'
        z=runs[m]=read(f/file)
        if m!='n4':
            past=read(old/file)
            g[m+'_repeated']=sum(all(a[t]==b[t] for t in ('answer','rank','status','choice','id','exact')) for a,b in zip(past,z,strict=True))
    s=Counter()
    for row,x,b,a in zip(panel,runs['n2'],runs['n3'],runs['n4'],strict=True):
        assert a['id']==row['id']
        z=a['meta']
        if z.get('route')=='causal':
            s['causal decisions']+=1
            s['causal correct']+=a['exact']
            s['causal delivered']+=a['status']=='guess'
        if k!='sq':
            if a['forced']!=x['forced']:
                tag='won' if a['forced'] else 'lost'
                s[tag+' via '+('scorer' if z.get('ranking') else 'fallback')]+=1
            if z.get('ranking'):
                s['scorer active']+=1
                s['prior equals N2 rank']+=z['ranking']['prior']==x['rank']
                s['prior vs evidence disagree']+=z['ranking']['prior']!=z['ranking']['evidence']
                s['evidence standalone correct']+=z['ranking']['evidence']==row['correct']
                s['prior standalone correct']+=z['ranking']['prior']==row['correct']
        for name,t in [('n2',x),('n3',b)]:
            def status(r):return 'correct' if r['exact'] else 'wrong' if r['status']=='guess' else 'held'
            s[name+' '+status(t)+' to '+status(a)]+=1
    g['transitions']=s
    print(k,g)
(f/'drift.json').write_text(json.dumps(out,indent=2))
