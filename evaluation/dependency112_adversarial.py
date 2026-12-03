import json,sys
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
CASES=[
 ('reported_opaque','Mara says, "I am blue." Mara is warm.', [('Is Mara blue?',False),('Is Mara warm?',True)]),
 ('modal_opaque','A norvel might open a box. A device is blue.', [('Does a norvel open a box?',False),('Is the box open?',False),('Is the device blue?',True)]),
 ('conditional_opaque','If a norvel is blue, a child opens a box. A device is warm.', [('Is a norvel blue?',False),('Does a child open a box?',False),('Is the device warm?',True)]),
 ('negative_opaque','A norvel is not blue. It is warm.', [('Is the norvel blue?',False),('Is the norvel warm?',True)]),
 ('unknown_op_independent','A machine daxes a box. A room is warm.', [('Does the machine open the box?',False),('Is the box open?',False),('Is the room warm?',True)]),
 ('distinct_names','Nara is blue. Tara is gray. Tara is warm.', [('Is Nara warm?',False),('Is Tara warm?',True)]),
 ('quoted_unknown_suffix','Alice says to Bob, "You dax a box. You are warm."', [('Is Bob warm?',False),('Does Bob open a box?',False)]),
 ('past_present_disjoint','A box was open. The box is closed.', [('Is the box open?',False),('Was the box open?',True),('Is the box closed?',True)]),
]
rows=[]
for id,text,questions in CASES:
 with Engine(diagnostics=False) as e:
  s=ContinuousMeaning(e,situated=True,incremental=True);r=s.append(text)
  answers=[]
  for q,expect in questions:
   a=s.converse(q);positive=a['status']=='supported' or a['status']=='probable' and a.get('answer_status')=='supported'
   answers.append({'question':q,'expect_positive':expect,'actual_positive':positive,'status':a['status'],'answer_status':a.get('answer_status'),'reason':a.get('reason'),'matches':expect==positive})
  rows.append({'id':id,'source':text,'answers':answers,'durable_entities':len(e.w.entities),'durable_events':len(e.w.events)})
  print(id,[(a['question'],a['matches'],a['status']) for a in answers],flush=True)
Path(sys.argv[1]).write_text(json.dumps(rows,indent=2)+'\n')
