"""Paired source-local identity, incomplete scope and role-query diagnostics.
Run with M103 or M104 on PYTHONPATH. All cases use the situated profile.
These authored controls are not a blind accuracy benchmark.
"""
import json,sys
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode

CASES=[
 ('same_kind','A child sees a child.', ['Does a child see a child?']),
 ('unknown_modifier','A child carefully opens a box. The child is warm.', ['Is the child warm?','Does the child open the box?','Did the child open the box?']),
 ('near_event','A child nearly opens a box.', ['Does a child open a box?']),
 ('unresolved_attribution','A child allegedly opens a box.', ['Does a child open a box?']),
 ('heating','A machine heats water in a metal container.', ['What does the machine heat?','Does the machine heat water?']),
 ('narrated_move','A child carried a box to a room.', ['What did the child carry?','Where did the child carry the box?','What does the child carry?']),
 ('modal','A child might open a box under a table.', ['Does a child open a box?']),
 ('negated','A child does not open a box under a table.', ['Does a child open a box?']),
 ('conditional','If a child opens a box, the box is warm.', ['Does a child open a box?']),
 ('ambiguous','A child nearly opens a box. A child is warm. The child is cold.', ['Is the child cold?']),
]
rows=[]
for name,text,questions in CASES:
    with Engine(diagnostics=False) as e:
        r=ContinuousMeaning(e,situated=True,incremental=True);s=r.append(text)
        rows.append({'id':name,'text':text,'units':[{'source':u['text'],'identity':u.get('source_activation',{}).get('situated_identity'),'graph_alternatives':[a for a in u['alternatives'] if a['provider']=='native_graph'],'gaps':u['gaps']} for u in s['units']],
                     'entities':[{'reference':encode(ref),'kind':v.kind,'provisional':v.provisional} for ref,v in s['scene_base'].entities.items()],
                     'answers':{q:encode(r.converse(q)) for q in questions},'durable_entities':len(e.w.entities),'durable_events':len(e.w.events)})
Path(sys.argv[1]).write_text(json.dumps(encode(rows),indent=2,ensure_ascii=False)+'\n')
