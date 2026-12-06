"""Matched, authored native scope obligations and dependency work counts (M44/M45)."""
import json,sys
from pathlib import Path
from unittest.mock import patch
from cemm_grounded import Engine,atom,verify_transitions,Ref
from cemm_grounded.model import decode,Form
from cemm_grounded.concepts import recovered_bindings
PREFIX='Alex is an entity. Sam is an entity. Target is a door. '
LATE='Alex is a door. Sam is a person.'
CASES=[('conditional','If the entity opens the Target, the Target is open.','if',True),('negation','The entity does not open the Target.','not',True),('temporal','The entity opens the Target before Sam opens the Target.','before',True),('modal','The entity can open the Target.','modal_unspecified',False),('question','Does the entity open the Target?','question',False),('past_occurrence','The entity opened the Target.','qualified',False),('causal_state','The entity opens the Target because the Target is closed.','because',False)]
rows=[]
for name,text,scope,projectable in CASES:
    with Engine(diagnostics=False) as e:
        e.read(PREFIX+text);g=e.w.gaps[-1];options=g['detail'].get('source_roots',[])
        retained=len(options)==2 and all(getattr(decode(r['meaning']),'op',getattr(decode(r['meaning']),'predicate',None))==scope for r in options)
        e.read(LATE);r={v.display:k for k,v in e.w.entities.items()};a=atom('open',subject=r['Sam'],object=r['Target']);b=atom('open',subject=r['Alex'],object=r['Target']);state=atom('state',subject=r['Target'],dimension='open',value=True)
        expected={'conditional':Form('if',(a,state)),'negation':Form('not',(a,)),'temporal':Form('before',(atom('qualified',content=a,occurrence=False),atom('qualified',content=a,occurrence=False)))}.get(name)
        candidates=list(recovered_bindings(e.w,e.w.step));proof=e.ask_meaning(expected) if expected is not None else None
        # Native scope of the exact retained root, not an isolated leaf.
        matched=bool(candidates and expected==candidates[0][1] and proof['status']=='supported' and e.verify(proof)) if projectable else not candidates
        q=e.ask_meaning(a);foil=e.ask_meaning(b);state_answer=e.ask_meaning(state)
        controls=(foil['status']!='supported' and state_answer['status']!='supported' and (name=='temporal' or q['status']!='supported') and not e.w.events and not e.w.history and verify_transitions(e.w)['valid'])
        rows.append({'case':name,'retained_complete_alternatives':retained,'expected_projection':projectable,'matched_projection':matched,'controls':controls,'passed':retained and matched and controls,'original_gap':g,'recovered':[{'meaning':str(n),'dependencies':deps} for _,n,_,deps in candidates],'proof':proof,'bare':q['status'],'foil':foil['status'],'state':state_answer['status']})
with Engine(diagnostics=False) as e:
    e.read(PREFIX+'The entity opens the Target.')
    perf=[]
    def record(label):
        m={}
        with patch.object(e.w,'type_paths',wraps=e.w.type_paths) as spy:
            recovered=list(recovered_bindings(e.w,e.w.step,metrics=m));calls=spy.call_count
        perf.append({'step':label,**m,'all_type_path_calls':calls,'recovered':len(recovered)})
    record('cold');record('unchanged');e.read(LATE);record('relevant_classifications');record('unchanged_after_resolution');e.read('A modem is a device. A phone is a device.');record('unrelated_classifications');e.read('Sam is not a person.');record('relevant_contradiction');record('unchanged_after_contradiction')
result={'profile':Engine.PROFILE,'passed':sum(r['passed'] for r in rows),'total':len(rows),'verified_scope_projections':sum(r['expected_projection'] and r['matched_projection'] for r in rows),'controls_passed':sum(r['controls'] for r in rows),'cases':rows,'dependency_work':perf,'scope':'authored development diagnostic, not an external corpus'}
Path(sys.argv[1]).write_text(json.dumps(result,indent=2));print(result['profile'],result['passed'],result['total'],[(r['case'],r['passed'],r['matched_projection']) for r in rows]);print(perf)
