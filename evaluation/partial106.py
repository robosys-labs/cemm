"""Paired development diagnostics of native lane ownership and lexical repair."""
import json,sys
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode

CASES=[
 ('omitted_before','A child eats and opens a box.',['Does a child open a box?','Does a child eat a box?']),
 ('omitted_after','A child opens a box and eats.',['Does a child open a box?','Does a child eat a box?']),
 ('attachment','A child opens a box under a table and closes the box.',['Does a child open a box?','Does the child close the box?']),
 ('workshop','A machine heats water in a metal container and cools food.',['What does the machine heat?','What does the machine cool?']),
 ('unknown','A child opens a box and daxes the box.',['Does a child open a box?','Does a child close a box?']),
 ('transfer','A person heats water and drinks.',['What does the person heat?','Does a person drink water?']),
 ('unknown_only_witness','A child opens a box and daxes a container.',['Does a child open a box?','Does a child close a container?']),
 ('modal','A child might eat and open a box.',['Does a child open a box?']),
 ('disjunction','A child eats or opens a box.',['Does a child open a box?']),
 ('negation','A child does not eat and open a box.',['Does a child open a box?']),
 ('conditional','If a child eats and opens a box, the box is warm.',['Does a child open a box?']),
]
def collect(r,questions):
    s=r.inspect();return {'consensus':s['consensus']['units'],'units':[{'text':u['text'],'identity':u.get('source_activation',{}).get('situated_identity'),'graph':[a for a in u['alternatives'] if a['provider']=='native_graph']} for u in s['units']], 'entities':[{'reference':encode(ref),'kind':v.kind,'provisional':v.provisional} for ref,v in s['scene_base'].entities.items()],'answers':{q:encode(r.converse(q)) for q in questions},'needs':r.learning_needs()}
rows=[]
for name,text,questions in CASES:
    with Engine(diagnostics=False) as e:
        r=ContinuousMeaning(e,situated=True,incremental=True);r.append(text)
        row={'id':name,'text':text,'before':collect(r,questions)}
        if name=='unknown':
            for stage,lesson,correct in [('learned','Daxes means closes.',False),('corrected','Daxes means opens.',True)]:
                try:r.teach(lesson,correct=correct);row[stage]=collect(r,questions)
                except Exception as exc:row[stage]={'error':repr(exc)}
            e.withdraw_lesson('daxes');row['withdrawn']=collect(r,questions)
        row['durable_entities']=len(e.w.entities);row['durable_events']=len(e.w.events);rows.append(row)
Path(sys.argv[1]).write_text(json.dumps(encode(rows),indent=2,ensure_ascii=False)+'\n')
