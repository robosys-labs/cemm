"""Paired authored query parity diagnostic; no questions supplied to reading.
Run unchanged against M116 and M117 with PYTHONPATH selecting the runtime.
A positive requires a verified native proof, with an expected root for WH.
Controls require abstention, not merely an absence of a verified answer.
"""
import argparse, hashlib, json, time
from collections import Counter
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode,decode,Atom

CASES=[
 ('past','A child had a cup of water.', [('Did the child have a cup of water?','yes'),('What did the child have?','filled'),('Did the child have a cup of food?','unknown'),('Does the child have a cup of water?','unknown'),('Did the child have water?','unknown')]),
 ('present','A child has a box of food.', [('Does the child have a box of food?','yes'),('What does the child have?','filled'),('Does the child have a box of water?','unknown')]),
 ('restriction','A child had a cup of cold water.', [('Did the child have a cup of cold water?','yes'),('What did the child have?','filled/state_restriction'),('Did the child have a cup of warm water?','unknown')]),
 ('nested','A child had a box of a cup of water.', [('Did the child have a box of a cup of water?','yes'),('What did the child have?','filled/filled'),('Did the child have a box of a cup of food?','unknown'),('Did the child have a box of water?','unknown')]),
 ('drink','A child drinks a cup of water.', [('Does the child drink a cup of water?','yes'),('What does the child drink?','filled'),('Does the child drink a cup of food?','unknown')]),
 ('see','A child sees a box of food.', [('Does the child see a box of food?','yes'),('What does the child see?','filled'),('Does the child see a box of water?','unknown')]),
 ('multiword','A child opened a blue box.', [('Did the child open a blue box?','yes'),('Did the child open a box?','yes'),('Did the child open a red box?','unknown')]),
 ('time_join','A child had a cup. The cup was blue.', [('Did the child have a cup?','yes'),('Did the child have a blue cup?','unknown'),('Does the child have a blue cup?','unknown')]),
 ('owners','A child has a box of food. A machine has a box of water.', [('Does the child have a box of food?','yes'),('Does the machine have a box of water?','yes'),('What does the machine have?','filled'),('Does the child have a box of water?','unknown'),('Does the machine have a box of food?','unknown')]),
 ('ambiguous','A child has a cup of water. A child has a blue box.', [('Does a child have a cup of water?','yes'),('Does the child have a cup of water?','unknown'),('What does the child have?','unknown')]),
 ('disjunct','A child has a box or a cup of water.', [('Does the child have a box?','unknown'),('Does the child have a cup of water?','unknown')]),
 ('modal','A child might have a cup of water.', [('Might the child have a cup of water?','yes'),('Does the child have a cup of water?','unknown'),('What does the child have?','unknown')]),
 ('continuation','A child has a cup of water. The child goes home.', [('Does the child have a cup of water?','yes'),('What does the child have?','filled'),('Does the child go home?','yes')]),
]


def grade(a,target):
    if target=='unknown':return 'abstained' if a['status']=='unknown' else 'unexpected'
    if a['status']!='supported' or not a.get('native_answer',{}).get('proof_verified') or a.get('committed'):
        return 'missed' if a['status']=='unknown' else 'unexpected'
    if target=='yes':return 'supported'
    bindings=a['native_answer'].get('bindings',[])
    if len(bindings)!=1 or 'answer' not in bindings[0]:return 'unexpected'
    n=decode(bindings[0]['answer'])
    parts=target.split('/')
    for i,p in enumerate(parts):
        if not isinstance(n,Atom) or n.predicate!=p:return 'unexpected'
        if i<len(parts)-1:n=dict(n.roles).get('content')
    return 'supported'


def run(output):
    rows=[]
    for label,source,questions in CASES:
        with Engine(diagnostics=False) as e:
            r=ContinuousMeaning(e,situated=True,incremental=True)
            t=time.perf_counter();report=r.append(source);read_ms=1000*(time.perf_counter()-t)
            t=time.perf_counter();answers=[]
            for q,target in questions:
                a=r.converse(q);answers.append({'text':q,'expected':target,'grade':grade(a,target),'answer':encode(a)})
            row={'id':label,'source':source,'read_ms':round(read_ms,3),'query_ms':round(1000*(time.perf_counter()-t),3),'answers':answers,
                 'units':[{'text':u['text'],'alternatives':[a for a in u['alternatives'] if a['provider']=='native_graph']} for u in report['units']],
                 'durable_events':len(e.w.events),'durable_records':len(e.records)}
            rows.append(row);print(label,[(a['expected'],a['grade']) for a in answers],flush=True)
    summary={'positives':dict(Counter(a['grade'] for row in rows for a in row['answers'] if a['expected']!='unknown')),
             'controls':dict(Counter(a['grade'] for row in rows for a in row['answers'] if a['expected']=='unknown'))}
    Path(output).write_text(json.dumps({'manifest_sha256':hashlib.sha256(json.dumps(CASES).encode()).hexdigest(),'rows':rows,'summary':summary},indent=2)+'\n')
    print(summary,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output');run(p.parse_args().output)
