import json,sys,inspect
from pathlib import Path
from check_panels import lock,digest
root,out=map(Path,sys.argv[1:3])
sys.path.insert(0,str(root.resolve()))
from engine import Machine
from bilateral import Reader
from debug_nucleus import capture,render
import binding6,grounded5
from dependency5 import parse
t="Mara carried a lantern. She placed it on the desk."
q="What did Mara place on the desk?"
expected=dict(split="authored diagnostic",owner="local",text=t,question=q,alternatives=["a lantern"],runtime=lock(root),
    required=["record 1 actor Mara, patient lantern","record 2 agent She, theme it, destination desk","agent refers to Mara, theme refers to lantern, require both records"])
def line(fn,s):
    return inspect.getsourcelines(fn)[1]+next(i for i,k in enumerate(inspect.getsourcelines(fn)[0]) if s in k)
name=root.name.lower()
p=out/(name+'-capture')
f=out/(name+'-expected.json')
f.write_text(json.dumps(expected,indent=2))
u=capture(t,q,expected['alternatives'],limit=100)
p.with_suffix('.html').write_text(render([u]),encoding='utf8')
p.with_suffix('.json').write_text(json.dumps(u,default=str))
reader=Reader()
def read(m,at=None):
    before=m.dump()
    z=reader.read(m,q,asof=at)
    assert before==m.dump()
    return dict(answer=z.reply.a,status=z.reply.status,meta=z.metrics)
m=Machine();m.retain(t)
z=read(m)

cuts=[]
for i in (1,2):
    h=Machine.load(m.dump());h.withdraw(i,'document')
    cuts.append(dict(removed=i,live=read(h),restored=read(h,m.clock)==z))
assert all(x['restored'] for x in cuts)
v=grounded5.Chart([(e['id'],e['raw']) for e in next(iter(grounded5.live(m.view(0),'local').values()))])
binding6.enrich(v)
audit=dict(read=z,cuts=cuts,parsed=[c.audit() for c in v.clauses.values()],before_repair=[str(x) for x in v.facts],
    locations={'grounded5.py':line(grounded5.Chart.add,'if not s:continue'),'binding6.py':line(binding6.enrich,'if not patient:continue')})
(out/(name+'-diagnosis.json')).write_text(json.dumps(audit,indent=1))
print(audit['locations'],z['answer'],[(c['removed'],c['live']['answer']) for c in cuts])
