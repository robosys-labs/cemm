"""Paired authored development controls for native coordinated ownership and expectations."""
import json,sys
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode

CASES=[
 ('shared_patient','A child opens a box and closes the box.',['Does a child open a box?','Does the child close the box?']),
 ('same_kind','A child opens a box and sees a child.',['Does a child see a child?']),
 ('ambiguous','A child sees a child and the child opens a box.',['Does a child open a box?','Does the child open a box?']),
 ('independent_controller','A child opens a box and a person closes a container.',['Does a person close a container?']),
 ('shared_operation_roles','A machine heats water and cools food.',['What does the machine heat?','What does the machine cool?']),
 ('prior_state','A child is warm. A box is locked. The child daxes the box.',['Does the child unlock the box?']),
 ('both_states','A child is warm. A box is locked. The child daxes the box. The box is unlocked.',['Does the child unlock the box?']),
 ('unrelated_state','A child is warm. A box is locked. A box is open. The child daxes the box.',['Does the child unlock the box?']),
 ('gap_state','A child is warm. A box is locked. Blark zorn. The child daxes the box.',['Does the child unlock the box?']),
 ('modal','A child might open a box and close a container.',['Does a child open a box?']),
 ('disjunctive','A child opens a box or closes a container.',['Does a child open a box?']),
]
rows=[]
for name,text,questions in CASES:
    with Engine(diagnostics=False) as e:
        r=ContinuousMeaning(e,situated=True,incremental=True);s=r.append(text)
        units=[]
        for u in s['units']:
            a=u.get('source_activation',{})
            units.append({'text':u['text'],'identity':a.get('situated_identity'),'prior_state':a.get('prior_state_hypotheses'),'subsequent_state':a.get('subsequent_state_hypotheses'),'alternatives':[v for v in u['alternatives'] if v['provider']=='native_graph']})
        rows.append({'id':name,'text':text,'units':units,'entities':[{'ref':encode(ref),'kind':v.kind,'provisional':v.provisional} for ref,v in s['scene_base'].entities.items()],'answers':{q:encode(r.converse(q)) for q in questions},'needs':encode(r.learning_needs()),'durable_entities':len(e.w.entities),'durable_events':len(e.w.events)})
Path(sys.argv[1]).write_text(json.dumps(encode(rows),indent=2,ensure_ascii=False)+'\n')
