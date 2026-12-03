"""Paired authored contextual learning observations; not a release score gate."""
import json,sys,time
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode


def positive(a):return a['status']=='supported' or a['status']=='probable' and a.get('answer_status')=='supported'

CASES=[
 ('actor_dog','A dog had a bone. Blark zorn. He went to a room.','Did the dog go to a room?', ['Does the dog go to a room?','Did the bone go to a room?']),
 ('actor_child','A child had a box. Blark zorn. She went to a room.','Did the child go to a room?', ['Does the child go to a room?','Did the box go to a room?']),
 ('noun_gap','A person has a norvel. Blark zorn. A child had norvel.','Did the child have norvel?',['Does the child have norvel?','Is a norvel a device?']),
 ('noun_adjacent','A container has a tavel. A child had tavel.','Did the child have tavel?',['Does the child have tavel?','Is a tavel a device?']),
 ('two_actors','A dog had a bone. A child had a box. Blark zorn. He went to a room.',None,['Did the dog go to a room?','Did the child go to a room?']),
 ('same_kind','A dog had a bone. A dog had a box. Blark zorn. He went to a room.',None,['Did the dog go to a room?']),
 ('opposition','A dog had a bone. Blark zorn. He went to a room. A dog did not go to a room.',None,['Did the dog go to a room?']),
 ('scope','A dog had a bone. Blark zorn. He went probably home.',None,['Did the dog go home?']),
 ('alternative','A person has a norvel. A child had norvel or water.',None,['Did the child have norvel?','Did the child have water?'])]
rows=[]
for name,text,target,controls in CASES:
    with Engine(diagnostics=False) as e:
        start=time.perf_counter();s=ContinuousMeaning(e,relational_composition=True,incremental=True);r=s.append(text)
        row={'id':name,'source':text,'read_ms':(time.perf_counter()-start)*1000,'target':target,
             'answer':encode(s.converse(target)) if target else None,'strict':encode(s.ask(target)) if target else None,
             'controls':{q:encode(s.converse(q)) for q in controls},'events':len(e.w.events),
             'discourse':encode(r['consensus'].get('discourse_frontier',[])),'units':encode(r['units'])}
        rows.append(row)
        print(name,row['answer']['status'] if target else '-',[(q,a['status']) for q,a in row['controls'].items()],flush=True)
with Engine(diagnostics=False) as e:
    s=ContinuousMeaning(e,relational_composition=True,incremental=True);s.append(CASES[2][1]);q=CASES[2][2];before=s.converse(q)
    lesson=s.acquire([{'id':'lesson','text':'Norvel is a device.'}]);after=s.converse(q)
    for c in lesson['categories']:e.withdraw(c['step'])
    withdrawn=s.converse(q)
learning=encode({'before':before,'lesson':lesson,'after':after,'withdrawn':withdrawn})
summary={'contextual_targets':sum(bool(r['answer']) for r in rows),'recovered':sum(positive(r['answer']) for r in rows if r['answer']),
         'controls':sum(len(r['controls']) for r in rows),'unsupported_positives':sum(positive(a) for r in rows for a in r['controls'].values()),'events':sum(r['events'] for r in rows),
         'learning_evidence':[a.get('evidence_level') for a in (before,after,withdrawn)]}
Path(sys.argv[1]).write_text(json.dumps({'summary':summary,'rows':rows,'learning':learning},indent=2)+'\n');print(summary,flush=True)
