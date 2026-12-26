"""Targeted counterexamples for the attached Sapiens 0.11 release.

Run with Python 3.12. Pass the directory containing cemm_sapiens/ and curricula/.
The probes are deliberately adversarial development fixtures. Their failure rate
does not estimate the frequency of defects on prose. Only the first three use
the public prose path. The rest isolate kernel, adapter and simulation behavior.
"""
import argparse
import json
import sys
from math import log
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("sapiens", type=Path)
parser.add_argument("--check", action="store_true", help="Return nonzero if a target invariant fails.")
args = parser.parse_args()
root = args.sapiens.resolve()
sys.path.insert(0, str(root))
from cemm_sapiens import BeliefKernel as Kernel, Epistemic as Mode, Evidence, QueryPlan, Sapiens
from cemm_sapiens.world import World

def reader():
    base = root / 'curricula'
    return Sapiens.from_directory(base).teach_comprehension(base / 'child_comprehension.json')

def evidence(source):
    return (Evidence(source, 'report'),)

def rows(results):
    return [dict(value=r.value, status=r.status, p=round(r.probability, 6),
                 sources=[e.source for e in r.evidence]) for r in results]

results = []
def test(key, layer, invariant, observation, valid):
    results.append(dict(id=key, layer=layer, invariant=invariant,
                        observed=observation, holds=bool(valid)))

question = 'Who has the red ball?'
m = reader().read('Mia has the red ball.', source='A')
before = m.ask(question)
m.retract('A')
after = m.ask(question)
test('S01', 'prose', 'Withdrawing the sole report removes its live answer.',
     dict(before=before.value, after=after.value, status=after.status, evidence=after.evidence,
          residual_states=len(m.nucleus.states), residual_events=len(m.nucleus.events)),
     before.value == 'mia' and after.value is None)

m = reader().read('Mia kicked the ball.', source='A')
def event_counts():
    def count(op):
        rs = m.nucleus.solve(QueryPlan(('?v',), (('event','?v',op),), ('count','?v')))
        return rs[0].value if rs else 0
    return [count('kicked'), count('saw')]
sequence = [event_counts()]
m.read('Tom saw a dog.', source='B')
sequence.append(event_counts())
m.retract('B')
sequence.append(event_counts())
test('S02', 'prose + native event count',
     'Counts [kicked, saw] after A, +B, -B must be [[1,0],[1,1],[1,0]].',
     sequence, sequence == [[1,0],[1,1],[1,0]])

m = reader().read('Mia has the red ball. Tom has a cup.', source='A')
open_answer = m.ask(question)
full = m.choose(question, ('mia','tom','zoe'))
absent = m.choose(question, ('tom','zoe','eve'))
test('S03', 'prose',
     'Removing the sole matching option cannot create support for Tom, Zoe or Eve.',
     dict(open=open_answer.value, normal=full.value, omitted=absent.value,
          omitted_status=absent.status, omitted_evidence=absent.evidence),
     open_answer.value == full.value == 'mia' and absent.status != 'native-supported')

k = Kernel()
b = k.new_entity('ball')
k.add_state('color', b, 'red', epistemic=Mode.DENIED, evidence=evidence('witness'))
red = k.classify('color', b, 'red')
query = QueryPlan(('?c',), (('state','color',b,'?c'),))
found = k.solve(query)
test('S04', 'kernel', 'A denied color must not be returned as positive support.',
     dict(classify=red, solve=rows(found)), red == 'contradicted' and
     not any(r.value == 'red' and r.status == 'supported' for r in found))

def move_status(mode):
    k = Kernel()
    b, l = k.new_entity('ball'), k.new_entity('lagos')
    k.teach_schema('moving','move',('item','destination'),
                   effects=(('location','item','destination'),), source='teacher')
    k.add_event('move', {'item':b,'destination':l}, epistemic=mode, evidence=evidence('report'))
    return k.classify('location',b,l)

moves = {mode.value: move_status(mode) for mode in
         (Mode.OBSERVED, Mode.DENIED, Mode.COUNTERFACTUAL, Mode.PREDICTED, Mode.UNRESOLVED)}
test('S05', 'kernel',
     'Only the observed move among these five inputs may establish a factual location.',
     moves, [s for s,v in moves.items() if v == 'supported'] == ['observed'])

k = Kernel()
worlds = []
for color, location, name in [('red','lagos','A'),('blue','enugu','B')]:
    w = World()
    b = w.introduce('ball')
    w.now = 1
    w.record(('color',b,color), True,(name,))
    w.record(('location',b,location), True,(name,))
    worlds.append((w,log(.5)))
k.ingest_worlds(worlds,'story')
found = k.solve(QueryPlan(('?loc',), (('state','color','?x','red'),
                                     ('state','location','?x','?loc'))))
test('S06', 'adapter + kernel',
     'Only Lagos can satisfy the red-ball query within one interpretation.',
     rows(found), {r.value for r in found} == {'lagos'})

k = Kernel()
mia, ada = k.new_entity('Mia'), k.new_entity('Ada')
s = k.mention('she','she',((mia,.5),(ada,.5)))
k.open_identity(s,{mia:.5,ada:.5})
k.update_binding(s,((mia,.99),(ada,.01)),'hint')
def identity():
    return [round(dict(api(s))[mia], 6) for api in (k.resolve_identity, k.binding_options)]
updates = [identity()]
k.retract('hint')
updates.append(identity())
test('S07','kernel',
     'P(Mia) in [resolve_identity, binding_options] should move together to .99 and reset to .5.',
     updates, updates == [[.99,.99],[.5,.5]])

k = Kernel()
box = k.new_entity('box')
k.add_state('color',box,'blue',evidence=evidence('A'))
p = QueryPlan(('?c',), (('state','color',box,'?c'),))
before = rows(k.solve(p))
try:
    restored = Kernel.load(json.loads(json.dumps(k.export())))
    after = rows(restored.solve(p))
except Exception as exc:
    after = f'{type(exc).__name__}: {exc}'
test('S08', 'kernel persistence',
     'Evidence-bearing queries survive the JSON checkpoint with identical results and source.',
     dict(before=before,after=after), before == after and bool(before))

m = Sapiens()
sim = m.simulate().kernel
sim.learn_ranking('counterfactual','rank',1.)
pair = [round(x.ranker.reliability('rank'),6) for x in (m.nucleus, sim)]
test('S09','simulation + learning',
     'A direct branch learning update changes only the branch. [base, branch] should be [.5, .666667].',
     pair, pair == [.5,.666667])

k = Kernel()
for i in range(33):
    player = k.new_entity('player'+str(i+1))
    k.add_state('team', player,'blue')
k.add_state('number',player,'33')
team = ('state','team','?a','blue')
number = ('state','number','?a','33')
cnt = k.solve(QueryPlan(('?a',),(team,),('count','?a')))
forward = k.solve(QueryPlan(('?a',),(team,number)))
reverse = k.solve(QueryPlan(('?a',),(number,team)))
test('S10','kernel',
     'Count 33 certain rows exactly and return the same player in either join order.',
     dict(beam=k.beam,count=rows(cnt),forward=rows(forward),reverse=rows(reverse)),
     len(cnt)==1 and cnt[0].value == 33 and
     [r.value for r in forward] == [r.value for r in reverse] == [player])

k = Kernel()
b = k.new_entity('box')
k.teach_relation('location', functional=True, source='teacher')
k.tick()
k.add_state('location', b, 'lagos',evidence=evidence('A'))
k.add_quantity(b,'coins',10,evidence=evidence('A'))
k.tick()
k.add_state('location', b, 'enugu',evidence=evidence('B'))
k.add_quantity(b,'coins',2,operation='add',evidence=evidence('B'))
def current():
    return dict(location=[v for v,_,_ in k.state('location',b)],
                coins=[x.value for x,_ in k.quantity(b,'coins')])
before = current()
k.retract('B')
after = current()
test('S11','kernel',
     'Withdrawing the second report restores the prior location and 10 coins at t=2.',
     dict(before=before,after=after), after == dict(location=['lagos'],coins=[10.]))

k = Kernel()
k.teach_relation('owner',functional=False,source='A')
k.teach_role('carry','subject',{'person':1.},source='A')
def view():
    role = k.role_constraints['carry','subject']
    return dict(functional=k.relation_schema('owner').functional, types=dict(role.types),
                successes=role.successes, failures=role.failures, sources=role.sources)
before = view()
k.teach_relation('owner',functional=True,source='B')
k.teach_role('carry','subject',{'car':1.},source='B',success=False)
k.retract('B')
after = view()
test('S12','kernel learning',
     'Removing a conflicting lesson restores every surviving schema field and role statistic.',
     dict(before=before,after=after), before == after)

k = Kernel()
d = k.new_entity('door')
k.add_state('open',d,'yes',time=1,epistemic=Mode.UNRESOLVED)
result = k.classify('locked',d,'yes',time=0)
test('S13','kernel',
     'Unresolved open at t=1 gives no evidence about locked at t=0.',
     result, result == 'unknown')

k = Kernel()
k.teach_schema('unlocking','unlock',('key','door'),
               preconditions=(('fits','key','door'),),
               effects=(('open','door','true'),),source='teacher')
key, door = k.new_entity('key'), k.new_entity('door')
k.tick()
k.add_state('fits', key, door, evidence=evidence('A'))
k.add_event('unlock',{'key':key,'door':door},evidence=evidence('B'))
before = k.classify('open',door,'true')
support = [e.source for _,_,r in k.state('open',door) for e in r.evidence]
k.retract('A')
after = k.classify('open',door,'true')
test('S14','kernel',
     'The inferred open state loses support when its sole required fits premise is withdrawn.',
     dict(before=before,proof=support,after=after), before == 'supported' and after != 'supported')

print(json.dumps(results, indent=2, ensure_ascii=False))
if args.check and any(not t['holds'] for t in results):
    sys.exit(1)
