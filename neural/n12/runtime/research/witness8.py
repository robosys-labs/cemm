"""First unsatisfied premise for each old case and independent withdrawal of native multi-record results."""
from pathlib import Path
from check_panels import rows,lock
import json,sys,csv
from collections import Counter
r,d,f=map(Path,sys.argv[1:])
sys.path.insert(0,str(r.resolve()))
assert lock(r)==json.loads((f/'lock.json').read_bytes())['n8']
import grounded5 as g
from semantic_math.truth import _match
from bilateral import Reader
from engine import Machine
from dataclasses import asdict
import hashlib
original=g.project;traces=[]
def record(facts,rules,*a,**kw):
    res=original(facts,rules,*a,**kw)
    for rule in rules:
        if len(rule.premises)<2:continue
        live=[{}];steps=[]
        for clause in rule.premises:
            if not live:break
            eligible=[z.literal for z in facts if z.literal.positive and z.literal.atom.operator==clause.atom.operator]
            step=[c for b in live for z in eligible if (c:=_match(clause,z,b)) is not None]
            if not eligible:why='absent '+clause.atom.operator[3:]
            elif not any(set(dict(clause.atom.args))<=set(dict(z.atom.args)) for z in eligible):why='missing role'
            elif not step:why='role or identity mismatch'
            else:why='matched'
            live=step;steps.append(dict(needed=dict(clause.atom.args),operator=clause.atom.operator,stage=why,bindings=step))
        traces.append(dict(name=rule.ref,steps=steps,success=bool(live)))
    return res
g.project=record
reader=Reader()
orig={a['id']:a for a in json.loads((f/'original-joins.json').read_bytes())}
out=[];changes=[];cases=[];counts=Counter()
def trial(m,q,o,asof=None):
    before=m.dump();traces.clear()
    v=reader.read(m,q,choices=o,asof=asof)
    assert before==m.dump()
    return v,hashlib.sha256(json.dumps(asdict(v),default=str,sort_keys=True).encode()).hexdigest()
for k in ['sq','mc','race']:
    data=rows(d,k)
    cur=list(map(json.loads,(f/('n8-'+k+'.jsonl')).read_bytes().splitlines()))
    for row,new in zip(data,cur,strict=True):
        id=row['id'];assert id==new['id']
        meta=new['meta'];sites=meta['sites']
        bound=meta['route']=='meaning'
        if id not in orig and not (bound and len(sites)>1):continue
        m=Machine();m.retain(row['text']);t=m.clock;state=m.dump()
        read=lambda h,at=None:trial(h,row['q'],row.get('options'),at)
        result,checksum=read(m)
        assert result.metrics['route']==meta['route'] and (result.reply.a if result.reply.status=='guess' else '')==new['answer']
        diagnostics=list(traces)
        if id in orig:
            old=orig[id];assert old['text_sha']==hashlib.sha256(row['text'].encode()).hexdigest()
            n=max(diagnostics,key=lambda z:(z['success'],len(z['steps'])),default=None)
            stage='no rule' if not n else 'bound' if n['success'] and bound else 'held' if n['success'] else 'step '+str(len(n['steps']))+' '+n['steps'][-1]['stage']
            out.append(dict(id=id,panel=k,q=row['q'],steps=diagnostics,route=meta['route'],conclusion=meta.get('meaning'),
                reached=stage,n5=old['correct'],n8=new.get('forced',new['exact']),reply=result.reply.a,sites=sites,status=result.reply.status))
            changes.append([k,id,row['q'],next(iter(old['original']['joins'])),stage,old['correct'],new.get('forced',new['exact']),meta['route'],sites])
            counts[stage]+=1
        if not bound:continue
        cuts=[]
        incidental=next((k for k in range(1,t+1) if k not in sites),None)
        for site in sites+([incidental] if incidental else []):
            n=Machine.load(state);n.withdraw(site,'document')
            now,_=read(n);_,prior=read(n,t)
            cuts.append(dict(site=site,required=site in sites,status=now.reply.status,answer=now.reply.a,route=now.metrics['route'],
                preserved=now.reply.a==result.reply.a,restored=prior==checksum))
        cases.append(dict(panel=k,id=id,q=row['q'],answer=result.reply.a,correct=new['exact'],records={i:m.view(0).decisions[i].event['raw'] for i in sites},
                   sites=sites,cuts=cuts,proof=meta['meaning'],neural=meta.get('neural')))
assert len(out)==73
(f/'replay.json').write_text(json.dumps(out,indent=1,default=str))
(f/'witnesses.json').write_text(json.dumps(cases,indent=1,default=str))
with (f/'joins.csv').open('w',encoding='utf-8-sig',newline='') as target:
    w=csv.writer(target);w.writerow(['Panel','ID','Request','N5 join failure','N8 join','N5 correct','N8 correct','N8 route','Evidence']);w.writerows(changes)
print(counts)
print('native',len(cases),'cross',[(z['id'],z['correct'])for z in cases if len(z['sites'])>1][:30])
print('replays',Counter(t['restored'] for z in cases for t in z['cuts']))
