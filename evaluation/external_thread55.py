"""Published forum-thread diagnostic, input text supplied separately.

No raw forum body redistributed. Use the three textual posts in their original
order from https://support.mozilla.org/en-US/questions/1471452, excluding
navigation, duplicates, metadata and images; keep version information in the
first post body. Label participants customer_a, customer_b, forum. The result
measures reported grounding/gaps, NOT independent semantic correctness.
Usage: PYTHONPATH=<runtime> python external_thread55.py input.json output.json
"""
import hashlib,json,sys
from collections import Counter
from pathlib import Path
from cemm_grounded import Engine, Ref, Form, Var, atom
from cemm_grounded.model import decode
K=lambda n:Ref(n,'kind')
def source_probe(e,q):
    try:
        r=e.ask_meaning(q);return {'status':r['status'],'verified':r['status']=='supported' and e.verify(r),'source_steps':sorted({t['step'] for t in r.get('trace',{}).values() if t['step']})}
    except Exception as exc:return {'status':'query_error','verified':False,'error_type':type(exc).__name__}
turns=json.loads(Path(sys.argv[1]).read_text());rows=[];probes={}
with Engine(chronological=True,diagnostics=False) as e:
    for i,turn in enumerate(turns,1):
        prior=e.cursor;e.read_transcript([turn]);report=e.grounding_report();sources=report['sources'][prior:]
        rows.append({'post':i,'speaker':turn['speaker'],'sha256':hashlib.sha256(turn['text'].encode()).hexdigest(),'units':len(sources),'statuses':dict(Counter(s['status'] for s in sources)), 'gap_reasons':dict(Counter(g['reason'] for s in sources for g in s['gaps'])),'turn_assessment':e.assess_turn(from_step=prior+1)['status']})
        if i==1:
            actors=[r for r,v in e.w.entities.items() if v.display==turn['speaker'] and not v.provisional];v=Var('computer')
            if len(actors)==1:
                actor=actors[0];receive=atom('receive',subject=actor,object=K('email'))
                probes['first_customer_receives_email_capability']=source_probe(e,Form('capable',(receive,)))
                probes['first_customer_has_computer']=source_probe(e,Form('exists',(atom('has',subject=actor,object=v),),v,K('computer')))
                probes['foil_actual_receiving_event']=source_probe(e,Form('past',(receive,)))
            else:
                for key in ('first_customer_receives_email_capability','first_customer_has_computer','foil_actual_receiving_event'):probes[key]={'status':'unmapped_identity','verified':False}
        if i==3:
            # A report of issue resolution does not itself certify a universal fix.
            actors=[r for r,v in e.w.entities.items() if v.display==turn['speaker'] and not v.provisional]
            issues=[r for r,v in e.w.entities.items() if len(actors)==1 and not v.provisional and v.kind=='issue' and source_probe(e,atom('has',subject=actors[0],object=r))['verified']]
            probes['final_customer_issue_resolved']=source_probe(e,atom('state',subject=issues[0],dimension='resolved',value=True)) if len(issues)==1 else {'status':'unmapped_identity','verified':False}
    final=e.grounding_report();counts=dict(Counter(s['status'] for s in final['sources']))
    result={'profile':Engine.PROFILE,'source_url':'https://support.mozilla.org/en-US/questions/1471452','posts':rows,'final_statuses':counts,'semantic_probes':probes,'note':'source grounding classifications are self-diagnostics, not independent accuracy; three selected native probes and one foil are exploratory; no lessons or seed tuning for this thread'}
Path(sys.argv[2]).write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
