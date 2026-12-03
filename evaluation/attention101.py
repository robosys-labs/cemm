"""Paired native construction and correction observations, not score gates."""
import json,sys
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode

CASES=[('opening','A child opens a box. A child daxes a box.'),
       ('closing','A child closes a box. A child daxes a box.'),
       ('thermal','A machine heats food. A machine vasks food.'),
       ('no_prior','A child daxes a box.'),
       ('transfer_and_revision','A machine heats food. A machine vasks water.'),
       ('scope','A DOG once had a nice piece of meat for his dinner. the dog had meat in his mouth.')]
def snap(s):
    r=s.inspect();u=r['units'][-1];return {'last_unit':u,'graph_status':r['graph']['status'],'learning_needs':s.learning_needs(),'journal_seq':s._engine.seq,'events':len(s._engine.w.events)}
rows=[]
for key,text in CASES:
    with Engine(diagnostics=False) as e:
        s=ContinuousMeaning(e,relational_composition=True,incremental=True);s.append(text);row={'id':key,'text':text,'before':snap(s)}
        if key=='transfer_and_revision':
            def answers():return {q:s.converse(q) for q in ('Does a machine heat water?','Does a machine cool water?')}
            row['answers_before']=answers();row['lesson']=s.teach('vasks means cools.',kind='action');row['after']=snap(s);row['answers_after']=answers();e.withdraw_lesson('vasks');row['withdrawn']=snap(s);row['answers_withdrawn']=answers()
        if key=='scope':row['answers']={q:s.ask(q) for q in ('Did the dog have meat?','Does the dog have meat?')}
        rows.append(row)
        p=row['before']['last_unit'].get('source_activation',{}).get('operation_predictions',{})
        print(key,[(a['frame'],a['activation']) for a in p.get('alternatives',())],row['before']['graph_status'],flush=True)
Path(sys.argv[1]).write_text(json.dumps(encode(rows),indent=2,ensure_ascii=False)+'\n')
