from pathlib import Path
import sys,json,collections,hashlib
from check_panels import rows,lock,digest
root,d,base,out=map(Path,sys.argv[1:])
assert digest(base/'lock.json')=='864e40fa771b1c2b566d0e9690ea90cf899c67229890d8969750a4ed60dff88d'
assert lock(root)==json.loads((base/'lock.json').read_bytes())['n5']
sys.path.insert(0,str(root.resolve()))
from engine import Machine
from bilateral import Reader
import grounded5 as g
from semantic_math.truth import _match
from debug_nucleus import capture,render
reader=Reader()
src='Mira was a pilot. A train arrived. She repaired the radio.'
q='Which pilot repaired the radio?'
u=capture(src,q,['Mira'],limit=100)
(out/'original.json').write_text(json.dumps([u],default=str))
(out/'original.html').write_text(render([u]),encoding='utf8')
cases=json.loads((base/'failure-locations.json').read_bytes())
log=[];orig=g.project
audit=[]
def trace(es,rules,*a,**kw):
    for rule in rules:
        if len(rule.premises)<2:continue
        bindings=[{}];steps=[]
        for prem in rule.premises:
            hits=[];linked=[]
            for z in chart.facts:
                if not z.positive:continue
                for b in bindings:
                    c=_match(prem,z.literal,b)
                    if c is not None:hits.append(c);linked.append(z.site)
            steps.append(dict(operator=prem.atom.operator,roles=dict(prem.atom.args),support=linked,bindings=hits))
            bindings=hits
        audit.append(dict(rule=rule.ref,steps=steps))
    return orig(es,rules,*a,**kw)
g.project=trace
for k in ('sq','mc','race'):
    wanted={z['id']:z for z in cases[k]['questions'] if z['joins']}
    for r,b in zip(rows(d,k),map(json.loads,(base/('n5-'+k+'.jsonl')).read_bytes().splitlines()),strict=True):
        if r['id'] not in wanted:continue
        m=Machine();m.retain(r['text']);before=m.dump();v=m.view(0)
        ev=next(iter(g.live(v,'local').values()))
        chart=g.Chart([(e['id'],e['raw']) for e in ev])
        audit.clear();z=reader.read(m,r['q'],choices=r.get('options'))
        assert m.dump()==before and audit and z.metrics['route']==b['meta']['route']
        assert (z.reply.a if z.reply.status=='guess' else '')==b['answer']
        refs=r['refs'] if k=='sq' else [r['options'][r['correct']]]
        hits=[e['id'] for e in ev if any(s.casefold() in e['raw'].casefold() for s in refs)]
        case=dict(panel=k,id=r['id'],q=r['q'],text_sha=hashlib.sha256(r['text'].encode()).hexdigest(),original=wanted[r['id']],rules=list(audit),
            clauses={e['id']:e['raw'] for e in ev},facts=[(x.site,x.positive,x.literal.atom.operator,dict(x.literal.atom.args)) for x in chart.facts],
            skipped=chart.unknown,ref_sites=hits,refs=refs,reply=z.reply.a,correct=b.get('forced',b['exact']),sites=z.metrics['sites'],raw=z.metrics.get('neural'),rank=b['rank'])
        log.append(case)
        print(r['id'],len(audit[0]['steps'][0]['support']),int(case['correct']),r['q'][:78],'=>',refs[0][:27])
assert len(log)==73
(out/'original-joins.json').write_text(json.dumps(log,default=str,indent=1))
