"""Reconstruct pre-change exits. N1 predictions select cases, never supply input to the reader."""
import json,sys,collections
from pathlib import Path
base,inputs,outputs,dest=map(Path,sys.argv[1:5])
sys.path.insert(0,str(base.resolve()))
from scoring import metric
from engine import Machine
from questions import ask
from bilateral import Reader
from neuro_infer import predict
read=lambda p:map(json.loads,p.read_text().splitlines())
cases=[]
rr=Reader()
for r,y in zip(read(inputs/'sq.jsonl'),read(outputs/'full-sq.jsonl'),strict=True):
    meta=y['meta']
    if y['exact'] or not metric(meta['neural'] or '',r['refs'])[0]:continue
    m=Machine();m.retain(r['text'])
    a=ask(m,r['q'],0,audit=True)
    d=a.details or {};t=d.get('validation',{})
    z=rr.read(m,r['q'])
    assert z.metrics==meta and z.reply.status==y['status']
    why=meta['path']
    if why!='missing relation':
        if meta['validation'] in ['withheld','constrained']:why=meta['validation']
        elif d.get('operation'):why='computed'
        elif d.get('disputes') or d.get('state') in ('contradicted','disputed','pending'):why='conflict'
        elif not meta['validation']:why='no request'
        elif meta['validation']=='filtered' and tuple(meta['range']) not in d['spans']:why='filtered out'
        elif meta['anchor']!=meta['end_site']:why='cross site'
        elif z.metrics['path']=='span':why='reranked'
        else:why='scope or identity'
    row=dict(id=r['id'],cause=why,state=d.get('state'),reason=t.get('reason'),rule=d.get('rule'),mode=t.get('mode'),question=r['q'],neural=meta['neural'],address=meta['range'],site=meta['anchor'],reply=z.reply.a,status=y['status'],support=meta['sites'],native=a.a,alternatives=[(c.get('text'),c.get('support')) for c in d.get('candidates',[])[:3]])
    cases.append(row)
    if len(cases)==1:
        i=meta['anchor'];at=m.clock;m.withdraw(i,'document')
        row['intervention']=rr.read(m,r['q']).reply.a
        restored=rr.read(m,r['q'],asof=at)
        row['replay']=restored.metrics==meta and restored.reply.a==z.reply.a
        assert row['replay']
assert len(cases)==273
(dest/'diagnosis.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in cases))
print(collections.Counter(x['cause'] for x in cases))
print(collections.Counter((x['state'],x['reason']) for x in cases if x['cause']=='withheld').most_common(10))
print(cases[0])
