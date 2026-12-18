"""Manually reconstructed, post-evaluation obstruction. Never part of predictions."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from semantic_math.truth import atom,Literal,Rule,Evidence,Validity,project
from semantic_math.programs import Ref
from semantic_math.values import q
from meaning_bridge import request,qwords
from check_panels import rows
from engine import Machine
d,f=map(Path,sys.argv[1:3])
r=next(x for x in rows(d,'mc') if x['id']=='mc160.test.6.2')
pred=next(x for x in map(json.loads,(f/'n3-mc.jsonl').read_text().splitlines()) if x['id']==r['id'])
assert not request(qwords(r['q']))
m=Machine();m.retain(r['text'])
assert 'left it at home' in m.record(6)['raw']
assert 'got her money' in m.record(9)['raw']
def state(what,axis,where=True):
    return atom('op:state',**{'role:subject':Ref('entity:'+what),'role:dimension':Ref('axis:'+axis),
                         'role:value':Ref('entity:'+where) if isinstance(where,str) else where})
home=state('cash','location','home')
there=state('buyer','location','truck')
cash=state('buyer','cash_in_hand')
savings=state('buyer','sufficient_savings')
truck=state('truck','present')
pay=state('buyer','can_pay_with_this_cash')
purchase=state('buyer','can_buy_from_this_truck')
def rule(name,premises,conclusion):
    return Rule('rule:'+name,tuple(premises),Literal(conclusion,False),1,'analyst:'+name)
# Analyst assumptions: same cash, different places, cash required, no other tender.
rules=[rule('apart',[Literal(home),Literal(there)],cash),
       rule('payment',[Literal(cash,False)],pay),
       rule('no-payment',[Literal(pay,False)],purchase),
       rule('no-seller',[Literal(truck,False)],purchase)]
def run(t,exclude=None):
    time=q(t,'s')
    facts=[(5,1,there,True),(6,1,home,True),(9,2,cash,True),(9,2,truck,False)]
    inputs=[Evidence(f'e:{site}-{i}',Literal(cell,positive),'ctx:case',Validity(q(moment,'s')),q(moment,'s'),
        'source:analysis','placement:manual',mode='attributed') for i,(site,moment,cell,positive) in enumerate(facts) if site!=exclude]
    view=project(inputs,rules,'ctx:case',time,time,1)
    assert view.complete
    return dict(visit=t,removed=exclude,cash=view.status(cash),savings=view.status(savings),
                payment=view.status(pay),purchase=view.status(purchase),rules=[p.rule_ref for p in view.proofs if p.rule_ref])
cases=[run(1),run(1,6),run(1,5),run(2),run(2,9)]
assert [x['purchase'] for x in cases]==['denied','unknown','unknown','denied','unknown']
assert all(x['savings']=='unknown' for x in cases)
print(cases)
(f/'manual.json').write_text(json.dumps(dict(id=r['id'],analyst_assumptions=True,
    prediction=pred['rank'],reference=r['correct'],states=cases),indent=2))
