import json,sys,time
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
cases=[
('temporal','A dog once had a bone. Then the dog went home. It was warm.',['Did the dog have a bone?','Did the dog go home?','Was the dog warm?','Does the dog have a bone?']),
('adverb','A child opened a box. Then the child closed the box. Afterwards the child went to a room.',['Did the child open the box?','Did the child close the box?','Did the child go to a room?','Does the child close the box?']),
('conjunction','A child opened a box, but the child did not close the box. The box was blue.',['Did the child open the box?','Did the child close the box?','Was the box blue?']),
('named','Ada took a box. She bought a bag. She went home.',['Did Ada take a box?','What did Ada buy?','Did Ada go home?','Did Ada buy a box?']),
('inflect','A child clent a box. The box is blue.',['What did the child clent?','What does the child clent?','Is the box blue?']),
('regular','A child stopped a device. The child is blue.',['What did the child stop?','What does the child stop?','Did the child stop the device?']),
('part','A machine has a screen. The screen is blue.',['Is the screen of the machine blue?','Is the machine’s screen blue?','Is the machine blue?','Does the machine have a screen?']),
('near','A child opened a box near a door. The box was warm.',['Did the child open a box?','Was the box warm?','Where was the box?']),
('alias','A dog went to a room. The dog returned home.',['Did the dog go home?','Did the dog return home?','Where did the dog go?']),
('generic','Every glinter is a device. A glinter is warm.',['Is every glinter a device?','Is a glinter a device?','Are glinters devices?','Are devices glinters?']),
('scope','A child might open a box. Then the child opened a door.',['Did the child open the box?','Did the child open the door?','Might the child open a box?']),
('long','A child had a box. The box was blue. The child went to a room. A machine was warm. The child opened the box. The box was closed. The child closed the box. The box was cold.',['Did the child have the box?','Was the box blue?','Did the child open the box?','Did the child close the box?','Was the box cold?','Is the box cold?']),
]
if len(sys.argv)>1:cases=[c for c in cases if c[0] in sys.argv[1:]]
for name,text,qs in cases:
 with Engine(diagnostics=False) as e:
  s=ContinuousMeaning(e,situated=True,incremental=True);t=time.perf_counter();r=s.append(text);out=[]
  for q in qs:
   try:
    a=s.converse(q);out.append((q,a['status'],a.get('answer_status'),a.get('reason'),a.get('bindings',a.get('native_answer',{}).get('bindings'))))
   except Exception as exc:out.append((q,'error',repr(exc)))
  print(name,round(time.perf_counter()-t,2),json.dumps(out),flush=True)
  for u in r['units']:
   print(' ',u['text'],[g['reason'] for g in u['gaps']],[(a['content'],a.get('scope_open')) for a in u['alternatives'] if a['provider']=='native_graph'][:4],flush=True)
