"""Authored integrated two-paragraph document and ten-turn support episode."""
import sys,json
from pathlib import Path
from cemm_grounded import Engine,Ref,atom
from cemm_grounded.model import decode
MANUAL='A modem is a device. It is used to connect a computer to a network.\n\nRestart your modem. Then if it is offline, check it. Then restart it.'
TURN_TEXT=['I have a modem.','My modem is offline.','I want my modem to be online.','I restarted it.','It is offline.','I checked it.','It is offline.','I restarted it.','It is online.','I have a computer.']
with Engine(chronological=True) as e:
    def turn(text):e.read(text,speaker='customer',addressee='helper')
    for t in TURN_TEXT[:3]:turn(t)
    before=(len(e.w.events),dict(e.w.history));r=e.acquire_support([{'id':'authored:manual','text':MANUAL}],topics=['modem']);no_effect=before==(len(e.w.events),dict(e.w.history))
    b={'person':e.w.speaker,'modem':next(k for k,v in e.w.entities.items() if v.kind=='modem')};rows=[]
    for i,t in enumerate([None,*TURN_TEXT[3:]],3):
        if t:turn(t)
        p=e.support_progress(b);rows.append({'turn':i,'text':t,'progress':p,'plan_status':[x['status'] for x in p['plans']],'verified_goal':bool(p['goal_proof'] and e.verify(p['goal_proof'])),'events':len(e.w.events)})
    funcs=e.functional_models('modem');export=e.export_knowledge();new_result=None
    with Engine(chronological=True) as independent:
        transferred=independent.import_knowledge(export);isolated=not(independent.w.entities or independent.w.events or independent.w.history)
        independent.read('My modem is offline.',speaker='second',addressee='helper');independent.read('I want my modem to be online.',speaker='second',addressee='helper')
        bindings={'person':independent.w.speaker,'modem':next(k for k,v in independent.w.entities.items() if v.kind=='modem')}
        new_result={'import':transferred,'isolated':isolated,'progress':independent.support_progress(bindings),'function_count':len(independent.functional_models('modem'))}
    result={'profile':Engine.PROFILE,'document':MANUAL,'turns':TURN_TEXT,'acquisition':r,'no_acquisition_effect':no_effect,'function_models':funcs,'rows':rows,'independent':new_result}
    Path(sys.argv[1]).write_text(json.dumps(result,indent=2,ensure_ascii=False));print(result['profile'],len(r['descriptions']),len(r['document_gaps']),len(funcs),[x['plan_status'] for x in rows],new_result['isolated'])
