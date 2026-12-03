"""Authored dependency-local diagnostics; not a blind comprehension benchmark.
No query is supplied to source decoding. Preserve raw answer and evidence tiers.
Run unchanged against M115 and M116 using PYTHONPATH.
"""
import argparse,json,time,hashlib
from pathlib import Path
from collections import Counter
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode,decode
from cemm_grounded.grounding import atoms

CASES=[
 ('known_temporal','A child had a box. As the box was blue and warm, the child clented a device.', [('Was the box blue?','known'),('Was the box warm?','known'),('Is the box blue?','unknown')]),
 ('open_matrix','A child had a box. While the box was blue and warm, she frinted a bag.', [('Was the box blue?','known'),('Was the box warm?','known'),('Is the box blue?','unknown'),('Did the child open the bag?','unknown')]),
 ('other_temporal','A machine had a screen. When the screen was gray and cold, it zorned a device.', [('Was the screen gray?','known'),('Was the screen cold?','known'),('Is the screen gray?','unknown')]),
 ('mixed_state','A box was blue and driff.', [('Was the box blue?','known'),('Was the box driff?','partial'),('Is the box blue?','unknown'),('Is the box driff?','unknown')]),
 ('open_state','The water was still and clear.', [('Was the water clear?','partial'),('Was the water still?','partial'),('Is the water clear?','unknown')]),
 ('open_both','As the water was still and clear, he stopped to take a look at it.', [('Was the water clear?','partial'),('Was the water still?','partial'),('Is the water clear?','unknown')]),
 ('signed','A box was not cold and was blue.', [('Was the box blue?','known'),('Was the box cold?','opposing'),('Is the box cold?','unknown')]),
 ('scope_if','A child had a box. If the box was blue and warm, she clented a device.', [('Was the box blue?','unknown')]),
 ('scope_as_if','A child had a box. As if the box was blue and warm, she clented a device.', [('Was the box warm?','unknown')]),
 ('scope_disjunct','A box was blue or warm.', [('Was the box blue?','unknown'),('Was the box warm?','unknown')]),
 ('scope_modal','A box might be blue and warm.', [('Is the box blue?','unknown'),('Is the box warm?','unknown')]),
 ('ambiguous','A box was blue. A box was cold. As the box was blue and warm, she clented a device.', [('Was the box warm?','unknown')]),
 ('nested','A child opened a box. The child glents from the top of the old cabinet to the bottom of the blue shelf.', [('What does the child glent?','unknown')]),
]

def grade(a,target):
    status=a['status'];out=a.get('answer_status',status) if status=='probable' else status
    if target=='known':
        if out=='supported':return 'supported'
        if status=='partial_description' and a.get('matches_description') is True:return 'partial'
    elif target=='partial' and status=='partial_description' and a.get('matches_description') is True and not a.get('support_verified') and not a.get('committed'):return 'partial'
    elif target=='opposing' and (out=='denied' or status=='partial_description' and a.get('matches_description') is False):return 'opposing'
    elif target=='unknown' and status=='unknown':return 'abstained'
    return 'missed' if status=='unknown' else 'unexpected'

def run(output):
    rows=[]
    for label,source,questions in CASES:
        with Engine(diagnostics=False) as e:
            r=ContinuousMeaning(e,situated=True,incremental=True);start=time.perf_counter();report=r.append(source);read_ms=1000*(time.perf_counter()-start)
            start=time.perf_counter();answers=[]
            for q,target in questions:
                a=r.converse(q);answers.append({'text':q,'expected':target,'grade':grade(a,target),'answer':encode(a)})
            row={'id':label,'source':source,'read_ms':round(read_ms,3),'question_ms':round(1000*(time.perf_counter()-start),3),'answers':answers,
                'units':[{'source':u['text'],'graph_diagnostics':u['graph_diagnostics'],'alternatives':[x for x in u['alternatives'] if x['provider']=='native_graph']} for u in report['units']],
                'durable_events':len(e.w.events),'durable_records':len(e.records)}
            if label=='nested':
                attachments=[a for u in row['units'] for x in u['alternatives'] for a in atoms(decode(x['content'])) if a.predicate=='unresolved_fragment' and dict(a.roles).get('reason')=='marked_argument_attachment']
                row['attachment_roots']=[encode(a) for a in attachments]
            rows.append(row);print(label,[(a['expected'],a['grade']) for a in answers],flush=True)
    summary={key:dict(Counter(a['grade'] for row in rows for a in row['answers'] if a['expected']==key)) for key in ('known','partial','opposing','unknown')}
    Path(output).write_text(json.dumps({'manifest_sha256':hashlib.sha256(json.dumps(CASES).encode()).hexdigest(),'rows':rows,'summary':summary},indent=2)+'\n')
    print(summary,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output');run(p.parse_args().output)
