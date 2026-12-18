"""Report the furthest stage reached on the original missing-role set. No hand-labelled causal attribution."""
import json,sys,csv
from pathlib import Path
from collections import Counter
f=Path(sys.argv[1])
def read(m,k):return list(map(json.loads,(f/(m+'-'+k+'.jsonl')).read_bytes().splitlines()))
summary=Counter();rows=[];missing=Counter()
for k in ('sq','mc','race'):
    for old,new in zip(read('n7',k),read('n8',k),strict=True):
        assert old['id']==new['id']
        a=old['meta']['projection'];b=new['meta']['projection']
        if a.get('failed7')!='missing role':continue
        p=b.get('roles8',{});attempts=p.get('attempts',[])
        states={t['state'] for t in attempts}
        absent=sorted({m for t in attempts for m in t.get('missing',[])})
        missing.update(absent)
        if not p:stage='No request'
        elif not attempts:stage='No decoded predicate occurrence'
        elif p['outcome']=='resolved':stage='Completed'
        elif p['outcome']=='restricted':stage='Restricted'
        elif 'missing category' in states:stage='Category unsupported'
        elif 'mismatch' in states:stage='Participant or qualifier mismatch'
        elif 'missing' in states:stage='Required operand absent'
        else:stage='Other unresolved'
        summary[stage]+=1
        rows.append(dict(id=old['id'],panel=k,stage=stage,old=a.get('request_roles'),attempts=attempts,
             role=p.get('slot'),required=p.get('required'),missing=absent,selected=new['meta']['route'],answer=new['answer']))
assert len(rows)==200
print(summary,missing)
(f/'role-audit.json').write_text(json.dumps(dict(summary=summary,missing=missing,cases=rows),indent=1))
