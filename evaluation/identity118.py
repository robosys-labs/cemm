"""Paired authored identity/description diagnostic. Run unchanged against M117 and M118."""
import argparse, hashlib, json, time
from collections import Counter
from pathlib import Path
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode,decode,Atom

CASES=[('unique',
  'A child has a cup of water. The cup is blue.',
  [('Is the cup blue?', 'yes'),
   ('Is the cup of water blue?', 'yes'),
   ("Is the child's cup blue?", 'yes'),
   ('Does the child have a cup?', 'yes'),
   ('Does the child have a blue cup of water?', 'yes'),
   ('What does the child have?', 'filled'),
   ('Is the water blue?', 'unknown'),
   ('Does the child have water?', 'unknown')]),
 ('duplicate',
  'A child has a cup of water. A machine has a cup of water. The cup is blue.',
  [('Does the child have a cup of water?', 'yes'),
   ('Does the machine have a cup of water?', 'yes'),
   ('Is the cup blue?', 'unknown'),
   ("Is the child's cup blue?", 'unknown'),
   ("Is the machine's cup blue?", 'unknown')]),
 ('descriptive_resolution',
  'A child has a cup of water. A machine has a cup of food. The cup of water is blue.',
  [('Is the cup of water blue?', 'yes'),
   ("Is the child's cup blue?", 'yes'),
   ('Is the cup of food blue?', 'unknown'),
   ("Is the machine's cup blue?", 'unknown')]),
 ('owner_resolution',
  "A child has a cup of water. A machine has a cup of food. The child's cup is blue.",
  [('Is the cup of water blue?', 'yes'),
   ("Is the child's cup blue?", 'yes'),
   ('Is the cup of food blue?', 'unknown'),
   ("Is the machine's cup blue?", 'unknown')]),
 ('compound',
  'A child has a blue box. The box is warm.',
  [('Is the box blue?', 'yes'),
   ('Is the box warm?', 'yes'),
   ('Does the child have a warm blue box?', 'yes'),
   ('Does the child have a cold blue box?', 'unknown')]),
 ('past',
  'A child had a blue cup of water.',
  [('Was the cup blue?', 'yes'),
   ('Was the cup of water blue?', 'yes'),
   ('Did the child have a blue cup of water?', 'yes'),
   ('Is the cup blue?', 'unknown'),
   ('Was the water blue?', 'unknown')]),
 ('repeated_nested',
  'A child has a cup of a cup of water.',
  [('Does the child have a cup of a cup of water?', 'yes'),
   ('What does the child have?', 'filled/filled'),
   ('Does the child have a cup of water?', 'unknown')]),
 ('nested',
  'A child has a box of a cup of water. The cup is blue.',
  [('Is the cup blue?', 'yes'),
   ('Does the child have a box of a cup of water?', 'yes'),
   ('Is the box blue?', 'unknown')]),
 ('see',
  'A child sees a box of food. The box is blue.',
  [('Is the box blue?', 'yes'),
   ('Is the box of food blue?', 'yes'),
   ('Does the child see a box of food?', 'yes'),
   ('Does the child have a box?', 'unknown')]),
 ('modal',
  'A child might have a blue cup of water.',
  [('Might the child have a blue cup of water?', 'yes'),
   ('Does the child have a cup of water?', 'unknown'),
   ('Is the cup blue?', 'unknown')]),
 ('disjunct',
  'A child has a cup of water or a cup of food.',
  [('Does the child have a cup of water?', 'unknown'), ('Does the child have a cup of food?', 'unknown')])]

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
