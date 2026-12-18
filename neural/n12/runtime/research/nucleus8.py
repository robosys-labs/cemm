"""Independent native-only captures. Report local atom addresses without joining indices across cuts."""
from pathlib import Path
import sys,json,os
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
from check_panels import rows,lock
root,d,f=map(Path,sys.argv[1:])
assert lock(root)==json.loads((f/'lock.json').read_bytes())['n7']
sys.path.insert(0,str(root.resolve()))
from debug_nucleus import capture
panel={x['id']:x for x in rows(d,'sq')}
with (f/'atoms.jsonl').open('w') as out:
    for i,line in enumerate((f/'n7-trace.jsonl').open()):
        trace=json.loads(line);row=panel[trace['id']]
        c=capture(row['text'],row['q'],row['refs'],limit=0)
        def deref(ref):
            k,n=ref.split('/');return c['atoms'][k][int(n)]
        roots=[]
        for r in c['records']:
            if not r['claim']:continue
            claim=deref(r['claim'])
            occurrences=[j for j,z in enumerate(c['atoms']['OCCURRENCE']) if z['anchor']==claim['evidence']]
            roots.append(dict(site=r['site'],claim=r['claim'],literal=claim,
                proposition=deref(claim['proposition']['ref']),evidence=deref(claim['evidence']['ref']),occurrences=occurrences))
        assert c['writes']==0
        sample={k:c[k] for k in ('status','answer','matches','rank','events','exits','sessions','writes','projections','calls')}
        print(json.dumps(dict(id=trace['id'],roots=roots,**sample),default=str),file=out,flush=True)
        if i%40==0:print(i,flush=True)
print('complete',i+1)
