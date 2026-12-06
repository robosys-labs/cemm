"""Same bounded authored integration diagnostics, runnable on M43 or M44."""
import inspect,json,sys,time,statistics
from pathlib import Path
from unittest.mock import patch
from cemm_grounded import Engine,Ref,atom
from cemm_grounded.concepts import recovered_bindings
import cemm_grounded.relational as relational

PREFIX='Alex is an entity. Sam is an entity. Target is a door. The entity opens the Target.'
LATE='Alex is a door. Sam is a person.'
MANUAL={'id':'manual','text':'Restart your printer. Then check your zindle.'}
DEFINITION={'id':'definition','text':'A zindle is a device.'}

def turn(e,s):return e.read(s,speaker='customer',addressee='helper')
def supported(e,node):
    a=e.ask_meaning(node);return bool(a['status']=='supported' and e.verify(a)),a
rows=[]
with Engine(diagnostics=False) as e:
    e.read(PREFIX);e.read(LATE);tr,node,_,deps=next(recovered_bindings(e.w,e.w.step));e.read('This is called a process.')
    ok,a=supported(e,atom('designation',subject=Ref(tr,'situation'),label='process'))
    rows.append({'case':'recovered_situation_feedback','passed':ok and set(deps)<=set(a.get('trace',{})) and not e.w.events,'answer':a})
with Engine(chronological=True,diagnostics=False) as e:
    for s in ['My printer is offline.','My computer is offline.','I checked my printer.']:turn(e,s)
    e.acquire_support([{'id':'manual','text':'Restart your printer. Restart your computer.'}],topics=['printer','computer']);turn(e,'It is online.')
    refs={v.kind:r for r,v in e.w.entities.items()};ok,a=supported(e,atom('state',subject=refs['printer'],dimension='online',value=True))
    rows.append({'case':'situated_context_across_knowledge_acquisition','passed':ok and [v for v,_ in e.w.values(refs['computer'],'online')]==[False],'answer':a,'gaps':e.w.gaps})
with Engine(chronological=True,diagnostics=False) as e:
    turn(e,'My printer is offline.');kwargs={'source_scope':'manuals'} if 'source_scope' in inspect.signature(e.acquire_support).parameters else {}
    a=e.acquire_support([MANUAL],topics=['printer'],**kwargs);b=e.acquire_support([DEFINITION],topics=['printer'],**kwargs)
    good=False;proof=None
    if len(b['descriptions'])==1:
        from cemm_grounded.model import decode
        good,proof=supported(e,decode(b['descriptions'][0]['meaning']))
    rows.append({'case':'retained_source_without_resupply','passed':good and not e.w.events and not b['document_gaps'],'first':a,'second':b,'answer':proof})

perf=[]
with Engine(diagnostics=False) as e:
    e.read(PREFIX);e.read(LATE)
    def run(repeats=15):
        counts=[];times=[];outputs=[]
        for _ in range(repeats):
            t=time.perf_counter()
            with patch.object(relational,'kind_evidence',wraps=relational.kind_evidence) as spy:
                result=list(recovered_bindings(e.w,e.w.step));counts.append(spy.call_count)
            times.append((time.perf_counter()-t)*1000);outputs.append(len(result))
        return {'role_checks_per_pass':counts,'median_ms':round(statistics.median(times),3),'recovered_counts':outputs}
    for count in (0,8,32,64):
        while len(e.records)<6+count:
            e.observe(atom('isa',subject=Ref('unrelated'+str(len(e.records)),'kind'),kind=Ref('device','kind')))
        perf.append({'unrelated_assertions':count,**run()})
    e.read('Sam is not a person.');perf.append({'after':'contradiction',**run(3)})
result={'profile':Engine.PROFILE,'passed':sum(x['passed'] for x in rows),'total':len(rows),'cases':rows,'role_recovery':perf,'note':'Role-check calls instrumented; timings include Python mock overhead and global graph scans. Not an end-to-end speed claim.'}
Path(sys.argv[1]).write_text(json.dumps(result,indent=2,ensure_ascii=False));print(result['profile'],result['passed'],result['total']);print([(r.get('unrelated_assertions',r.get('after')),r['role_checks_per_pass'][:3],r['median_ms'],r['recovered_counts'][0]) for r in perf])
