"""Read-only post-run audit. Replay the native rule bodies against independently parsed live premises."""
import sys,json
from pathlib import Path
from collections import Counter,defaultdict
from check_panels import rows,lock
root,d,f=map(Path,sys.argv[1:])
assert lock(root)==json.loads((f/'lock.json').read_bytes())['n5']
sys.path.insert(0,str(root.resolve()))
import grounded5 as g
from semantic_math.truth import _match
from scoring import norm
from engine import Machine
original=g.project
seen=[]
def observer(evidence,rules,*a,**kw):
    result=original(evidence,rules,*a,**kw)
    seen.extend(rules)
    return result
g.project=observer
def why(rule,chart):
    current=[{}]
    for j,condition in enumerate(rule.premises):
        options=[x.literal for x in chart.facts if x.positive and x.literal.atom.operator==condition.atom.operator]
        if not options:return 'no '+condition.atom.operator[3:]+' premise'
        predicate=g.val(condition,'predicate')
        if predicate and not any(g.val(x,'predicate')==predicate for x in options):return 'predicate absent'
        next_=[z for x in options for c in current if (z:=_match(condition,x,c)) is not None]
        if not next_:
            if j:return 'join variable or later constraint failed'
            if not any(set(dict(condition.atom.args))<=set(dict(x.atom.args)) for x in options):return 'role absent'
            return 'different role values'
        current=next_
    return 'matched'
overall={}
for k in ('sq','mc','race'):
    data=rows(d,k)
    raw=[json.loads(r) for r in (f/('n5-'+k+'.jsonl')).read_bytes().splitlines()]
    causes=Counter();joined=Counter();modes=Counter();misses=Counter();sample=[]
    prior=None
    for r,z in zip(data,raw,strict=True):
        assert z['id']==r['id']
        meta=z['meta'];p=meta['projection']
        if p['path']!='chart' or not p.get('request'):continue
        if prior!=r['text']:
            m=Machine();m.retain(r['text']);v=m.view(0)
            rows_=next(iter(g.live(v,'local').values()))
            chart=g.Chart([(e['id'],e['raw']) for e in rows_]);prior=r['text']
        w=g.qwords(r['q']);choices=r.get('options')
        hyp=g.alternatives(r['q'],w,choices)
        req=('alternatives',None,hyp,choices) if hyp else g.request(w,chart)
        assert req[0]==p['request']
        seen.clear();result=g.query(chart,w,req,v)
        signs=Counter(why(rule,chart) for rule in seen)
        pairs=Counter(why(rule,chart) for rule in seen if len(rule.premises)>1)
        if pairs:joined['questions']+=1;joined.update(pairs)
        modes[req[0]]+=1
        if meta['route']=='meaning':reason='delivered'
        elif p.get('unmatched'):reason='no unique alternative'
        elif result and len(result)==2:reason=result[1]
        elif req[0]=='history':reason='no history binding'
        elif not seen:reason='no executable rule'
        elif signs['matched']:reason='binding failed final checks'
        else:reason=signs.most_common(1)[0][0]
        causes[reason]+=1
        if req[0]=='alternatives' and not seen:misses['no usable option frame']+=1
        sample.append(dict(id=z['id'],mode=req[0],result=reason,rules=signs,joins=pairs))
    overall[k]=dict(causes=causes,joined=joined,modes=modes,misses=misses,questions=sample)
    print(k,causes,joined,modes,flush=True)
(f/'failure-locations.json').write_text(json.dumps(overall,indent=1))
