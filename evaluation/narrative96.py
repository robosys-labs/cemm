"""Paired authored historical narrative and bare category learning observations."""
import json, sys, time, tempfile
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.model import encode
from cemm_grounded.continuous_meaning import ContinuousMeaning

def reader(e,text):
    s=ContinuousMeaning(e,relational_composition=True,incremental=True);s.append(text);return s

def ask(s,q):
    try:return encode(s.converse(q))
    except Exception as exc:return {'status':'error','error':repr(exc)}

def positive(a):return a['status']=='supported' or a['status']=='probable' and a.get('answer_status')=='supported'

def episode(e,identifier,text,yes,no):
    t=time.perf_counter();s=reader(e,text);r=s.inspect()
    return {'id':identifier,'text':text,'read_ms':round((time.perf_counter()-t)*1000,3),'positive':{q:ask(s,q) for q in yes},'negative':{q:ask(s,q) for q in no},'events':len(e.w.events),'units':encode(r['units']),'consensus':encode(r['consensus']['units'])}

with Engine(diagnostics=False) as e:
    rows=[
      episode(e,'historical_actor','A dog once had a bone. He went to a room.', ['Did the dog have a bone?','Did the dog go to a room?'],['Does the dog have a bone?','Does the dog go to a room?','Did the bone go to a room?']),
      episode(e,'unmarked_destination','A dog went home. A device was warm.', ['Did the dog go home?','Was the device warm?'],['Does the dog go home?','Is the device warm?']),
      episode(e,'historical_transfer','A child had a box. She went to a room.',['Did the child have a box?','Did the child go to a room?'],['Does the child have a box?','Does the child go to a room?','Did the box go to a room?']),
      episode(e,'unknown_modifier','A dog once had a bone. He went sadly home.',[],['Did the dog go home?']),
      episode(e,'epistemic_modifier','A dog went probably home.',[],['Did the dog go home?','Does the dog go home?']),
      episode(e,'intervening_gap','A dog had a bone. Blark zorn. He went to a room.',['Did the dog have a bone?'],['Did the dog go to a room?','Does the dog have a bone?'])]
    print([(r['id'],[(q,a['status']) for q,a in r['positive'].items()],[(q,a['status']) for q,a in r['negative'].items()]) for r in rows],flush=True)
learning=[]
for lesson in ['Zorp is an ordered property.','zorp is an ordered property.','A zorp is an ordered property.']:
    with tempfile.TemporaryDirectory() as d:
        db=Path(d)/'journal.db';source='A person builds a box to increase zorp of water.';question='Why does a person build a box?';transfer='A person builds a container to decrease zorp of water.';tq='Why does a person build a container?'
        with Engine(db,diagnostics=False) as e:
            s=reader(e,source);r={'lesson':lesson,'before':ask(s,question)}
            t=time.perf_counter();r['acquisition']=encode(s.acquire([{'id':'lesson','text':lesson}]))
            r['lesson_ms']=round((time.perf_counter()-t)*1000,3);r['after']=ask(s,question);r['transfer']=ask(reader(e,transfer),tq)
            r['original_unchanged']=s.text==source
        with Engine(db,diagnostics=False) as e:
            r['retained']=ask(reader(e,transfer),tq)
            for c in r['acquisition']['categories']:e.withdraw(c['step'])
            r['withdrawn']=ask(reader(e,source),question)
        learning.append(r)
        print(lesson,r['before']['status'],r['after']['status'],r['transfer']['status'],r['retained']['status'],r['withdrawn']['status'],flush=True)
summary={'historical_answers':sum(positive(a) for r in rows for a in r['positive'].values()),'historical_targets':sum(len(r['positive']) for r in rows),'unsupported_positives':sum(positive(a) for r in rows for a in r['negative'].values()),'negative_targets':sum(len(r['negative']) for r in rows),'events':sum(r['events'] for r in rows),'acquired_definitions':sum(bool(r['acquisition']['categories']) for r in learning),'definition_variants':len(learning),'retained_definitions':sum(r['retained']['status']=='supported' for r in learning),'withdrawal_returns_provisional':sum(r['withdrawn']['status']=='probable' for r in learning)}
Path(sys.argv[1]).write_text(json.dumps({'summary':summary,'narratives':rows,'learning':learning},indent=2)+'\n');print(summary,flush=True)
