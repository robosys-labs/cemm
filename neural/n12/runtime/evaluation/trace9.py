"""Inspect development sources without passing labels, shape or titles to the reader."""
from pathlib import Path
import sys,json,hashlib
from collections import Counter
sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from engine import Machine
from questions import ask
from session import Session
from observations import examples,nominal_examples
from reading import charts_for
from alignment import qwords
from derivation import requested
from scoring import norm
from itertools import chain
root=Path(sys.argv[2])
keys=['inspect','prior7','mc500','blind','practice','practiceB','compare','bridge','order2','bridge2']
manifest=json.loads(Path(__file__).with_name('frozen9.json').read_text())
def rows(name):
    p=root/('u7run' if name in keys[:4] else 'u9run' if name=='links' else 'u8run')/(name+'.jsonl')
    assert hashlib.sha256(p.read_bytes()).hexdigest()==manifest[p.name]
    return map(json.loads,p.read_text().splitlines())
original=list(map(json.loads,(root/'u8run/final8.jsonl').read_text().splitlines()))
cases=[]
counts=Counter()
for idx,(r,was) in enumerate(zip(chain.from_iterable(rows(k) for k in keys),original,strict=True)):
    assert was['id']==r['id']
    q=r['q']
    route=requested(qwords(q))
    counts.update(n=1,custom=int(bool(route)),analogy_request=int(route in ('role','analogy')),
                  selected=int(was['learned']),literal=int(was['contiguous']),span=int(was['candidate_form']),
                  answer=int(was['exact']),missing=int(not was['available']),
                  reference_in_pool_missed=int(bool(was['rank']) and not was['exact']))
    if not any(f in q for f in ['Seal Harris','Wolfgang Becker and Paul','Wheat salad is','Hostel: Part III','does Mommy work','Mulligan or James Foley','How many miles northwest','is how many miles northwest']):continue
    cases.append((r['id'],r['text'],q,r['refs']))
late=next(r for r in rows('links') if r['id']=='5a7cd28c554299452d57ba80')
cases.append((late['id'],late['text'],late['q'],late['refs']))
cases.extend([('role','Ari is a poet. Nell is a dancer. Ari designed Echo. Nell designed Echo.','Which dancer designed Echo?',['Nell']),
              ('transfer','Jo is a dancer. Jo designed Delta. Nell designed Echo.','Which dancer designed Echo?',['Nell']),
              ('chain','Zera was born in Vale. Vale is a village in Pure County.','What county was Zera born in?',['Pure County'])])
def trace(row):
    uid,t,q,refs=row
    m=Machine()
    m.retain(t)
    v=m.view(0)
    d,c,_=charts_for(v,'local')
    s=Session(v,d,'local',c)
    before=m.dump()
    reply=ask(m,q,0,audit=True)
    assert before==m.dump() and not m.view(0).history
    z=reply.details or {}
    edges=s.describe()
    return dict(id=uid,question=q,expected=refs,answer=reply.a,status=reply.status,
         source=hashlib.sha256(t.encode()).hexdigest(),occurrences=edges['occurrences'],disputes=edges['disputes'],
         examples=[(e.operation,e.slot,e.head,e.sites) for owner in s.index for e in chain(examples(s,owner),nominal_examples(s,owner))],
         query=requested(qwords(q)),operation=z.get('operation'),activated=z.get('acquisition'),validation=z.get('validation'),
         reference_rank=next((i for i,(a,b) in enumerate(z.get('spans',()),1) if norm(t[a:b]) in set(map(norm,refs))),None),
         alternatives=[{k:r.get(k) for k in ('text','assumption','support','weight','role','start','end','inputs','acquired')}
                       for r in z.get('candidates',[])[:5]])
data=[trace(c) for c in cases]
print(counts)
print([(z['id'],z['answer'],z['reference_rank']) for z in data])
Path(sys.argv[3]).write_text(json.dumps(dict(baseline=counts,cases=data),indent=2))

