"""Targeted published definition-to-instruction transfer, and authored goal loop.
Not a blind holdout; source fragments are purposively selected. No live crawler.
Run with PYTHONPATH pointing to either M40 or M41.
"""
import sys,json
from pathlib import Path
from cemm_grounded import Engine,Ref,atom,Form
from cemm_grounded.model import encode,decode
from cemm_grounded.external_learning import description_claim
from cemm_grounded.audit import verify_transitions

DEFINITION={'id':'https://www.linfo.org/boot.html','text':'To reboot means to restart a computer.'}
INSTRUCTION={'id':'https://support.google.com/googlecast/answer/3249268?hl=en-NG','text':'Reboot your computer'}
# Exact directive fragment from the Step 1 heading, not the entire document.
FIRST='If your printer is offline, restart it, then if it is offline, check it.'
SECOND='If your printer is offline, check it, then connect it to your computer.'

def turn(e,s):return e.read(s,speaker='customer',addressee='helper')
def refs(e):return {'person':e.w.speaker,**{v.kind:r for r,v in e.w.entities.items() if v.kind in {'computer','printer'}}}
def doc(i,s):return {'id':i,'text':s}
def checked(e,n):
    proof=e.ask_meaning(n);return {'proof':proof,'verified':proof['status']=='supported' and e.verify(proof)}
def published():
    rows={}
    with Engine(chronological=True) as e:
        turn(e,'My computer is offline.');b=refs(e)
        # No definition supplied to the engine unless it requests its topic.
        seen=[];docs={'computer':[INSTRUCTION],'reboot':[DEFINITION]}
        def retrieve(topic):seen.append(topic);return docs.get(topic,[])
        result=e.seek_support(retrieve,approved_ids=[INSTRUCTION['id'],DEFINITION['id']],topics=['computer'])
        generic=Form('request',(atom('restart',subject=Ref('person','kind'),object=atom('possessed',subject=Ref('computer','kind'),owner=Ref('person','kind'))),))
        gold=checked(e,generic)
        no_events_before=not e.w.events
        turn(e,'I rebooted my computer.');event=next((ev for ev in e.w.events if ev.meaning==atom('restart',subject=b['person'],object=b['computer'])),None)
        occurrence=checked(e,atom('occurred',event=event.id,content=event.meaning)) if event else None
        rows['transfer']={'queries':seen,'learning':result,'instruction':gold,'occurrence':occurrence,'no_events_before':no_events_before,'verified':bool(gold['verified'] and occurrence and occurrence['verified'] and no_events_before),'audit':verify_transitions(e.w),'assessment':e.assess_turn()}
        turn(e,'My printer is offline.');turn(e,'I rebooted it.');rows['negative_scope']={'restart_events':len(e.w.events),'assessment':e.assess_turn(),'gaps':e.w.gaps}
    # Separate retrospective acquisition; supply both candidate passages as a
    # corpus and do not identify the correct meaning for the engine.
    with Engine(chronological=True) as e:
        turn(e,'My computer is offline.');turn(e,'I rebooted it.');before=e.assess_turn();r=e.acquire_support([DEFINITION,INSTRUCTION],topics=['computer']);b=refs(e)
        ev=next((ev for ev in e.w.events if ev.meaning==atom('restart',subject=b['person'],object=b['computer'])),None)
        rows['retrospective']={'before':before,'learning':r,'occurrence':checked(e,atom('occurred',event=ev.id,content=ev.meaning)) if ev else None,'after':e.assess_turn(from_step=2),'bundle':e.export_knowledge(),'audit':verify_transitions(e.w)}
    return rows

def goal():
    if not hasattr(Engine,'seek_goal'):return None
    with Engine(chronological=True) as e:
        turn(e,'My printer is offline.');turn(e,'My computer is offline.');turn(e,'I want my printer to be online.');b=refs(e)
        e.acquire_support([doc('authored:first',FIRST)],topics=['printer']);states=[e.support_progress(b)]
        for t in ['I restarted my printer.','My printer is offline.','I checked my printer.','My printer is offline.']:
            turn(e,t);states.append(e.support_progress(b))
        before=tuple(e.w.events);seen=[]
        r=e.seek_goal(lambda t:seen.append(t) or [doc('authored:alternative',SECOND)],b,approved_ids=['authored:alternative'])
        return {'progress':states,'queries':seen,'learning':r,'no_new_events':before==tuple(e.w.events),'audit':verify_transitions(e.w)}

if __name__=='__main__':
    r={'profile':Engine.PROFILE,'definition':DEFINITION,'instruction':INSTRUCTION,'published':published(),'goal':goal()}
    Path(sys.argv[1]).write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n')
    p=r['published'];print(r['profile'],'queries',p['transfer']['queries'],'transfer',p['transfer']['verified'],'retrospective',bool(p['retrospective']['occurrence'] and p['retrospective']['occurrence']['verified']),'goal',r['goal']['learning']['status'] if r['goal'] else None)
