"""Paired instance, scope, retrieval, and backward-hypothesis diagnostics.
Use --situated on M103; without it, run against either package's legacy profile.
Authored developmental probes, not a held-out accuracy benchmark.
"""
import argparse,json
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode

CASES=[
 ('two_instances','A container is gray. A container is blue. It is warm.', ['Is a container gray?','Is a container blue?','Is the blue container warm?','Is the gray container warm?','Is it warm?']),
 ('local_attachment','A child opens a box under a table.', ['Does a child open a box?','Does the child open the box?']),
 ('modal_attachment','A child might open a box under a table.', ['Does a child open a box?']),
 ('negative_attachment','A child does not open a box under a table.', ['Does a child open a box?']),
 ('unrelated_state','A child is warm. A box is closed. The child daxes the box. A box is open.', ['Does the child open the box?']),
 ('unknown_modifier','A child carefully opens a box.', ['Does a child open a box?']),
]

def reader(e,situated):return ContinuousMeaning(e,relational_composition=True,incremental=True,**({'situated':True} if situated else {}))
def answers(r,qs):return {q:encode(r.converse(q)) for q in qs}
def snapshot(r):
    s=r.inspect();g=s['graph'];rows=[]
    for u in s['units']:
        a=u.get('source_activation',{})
        rows.append({'source':u['text'],'alternatives':u['alternatives'],'gaps':u['gaps'],'identity':a.get('situated_identity'),'backward':a.get('subsequent_state_hypotheses'),'role_terms':a.get('role_frontier')})
    return encode({'units':rows,'working_entities':list(s['consensus']['working_world'].entities),'work':s['work'],'graph_status':g['status'],'paths':[{'score':p['score'],'roots':[encode(c.node) for c in p['choices']]} for p in g['ranked']+g['pending_hypotheses']]})
def main(out,situated):
    rows=[]
    for name,text,qs in CASES:
        with Engine(diagnostics=False) as e:
            r=reader(e,situated);r.append(text);rows.append({'id':name,'trace':snapshot(r),'answers':answers(r,qs),'durable_entities':len(e.w.entities),'durable_events':len(e.w.events)})
    with Engine(diagnostics=False) as e:
        r=reader(e,situated);r.append('A child is warm. A box is closed. The child daxes the box.');before=snapshot(r);r.append('The box is open.');after=snapshot(r);q=['Does the child open the box?','Does the child close the box?'];prior=answers(r,q);needs=encode(r.learning_needs());r.teach('Daxes means closes.');taught=answers(r,q);taught_trace=snapshot(r);e.withdraw_lesson('daxes');withdrawn=answers(r,q)
        rows.append({'id':'backward_then_teach','before':before,'after':after,'answers':prior,'needs':needs,'taught':taught,'taught_trace':taught_trace,'withdrawn':withdrawn,'durable_entities':len(e.w.entities),'durable_events':len(e.w.events)})
    with Engine(diagnostics=False) as e:
        r=reader(e,situated);r.append('A child opens a box under a table. A child daxes a box.');q=['Does a child close a box?','Does the child close the box?'];before=answers(r,q);r.teach('Daxes means closes.');after=answers(r,q);e.withdraw_lesson('daxes');rows.append({'id':'existential_lesson','before':before,'after':after,'withdrawn':answers(r,q)})
    fresh=[]
    for x in json.loads(Path(__file__).with_name('fresh103_manifest.json').read_text()):
        with Engine(diagnostics=False) as e:
            r=reader(e,situated);r.append(x['text']);fresh.append({**x,'answers':answers(r,[x['question']]),'trace':snapshot(r)})
    Path(out).write_text(json.dumps({'profile':'situated' if situated else 'legacy','cases':rows,'fresh':fresh},indent=2,ensure_ascii=False)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out');p.add_argument('--situated',action='store_true');a=p.parse_args();main(a.out,a.situated)
