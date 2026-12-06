"""Matched M52/M53 development diagnostic using shared public interfaces."""
import json,sys
from pathlib import Path
from cemm_grounded import Engine,Form,atom

rows=[]
def turn(e,text,speaker='customer',addressee='helper'):return e.read(text,speaker=speaker,addressee=addressee)
def ref(e,kind):return next(r for r,v in e.w.entities.items() if v.kind==kind and not v.provisional)
def add(label,expected,actual,**evidence):
    rows.append({'case':label,'expected':expected,'actual':actual,'passed':expected==actual,**evidence});print(label,expected,actual,flush=True)
with Engine(chronological=True,diagnostics=False) as e:
    turn(e,'I have a door. My door is locked. I cannot open my door.')
    a=atom('open',subject=e.w.speaker,object=ref(e,'door'));q=next(q for q in e.clarifications() if q['kind']=='modality')
    add('grounded_modal_question','violated',next((g['status'] for g in q.get('native_guards',[])),None),question=q)
    add('no_false_permission','unknown',e.ask_meaning(Form('permitted',(a,)))['status'])
    add('no_asserted_occurrence',0,len(e.w.events))
with Engine(chronological=True,diagnostics=False) as e:
    turn(e,'My door is locked. I want my door to be open.')
    e.acquire_support([{'id':'plan','text':'If your door is locked, open it, then check it.'},{'id':'single','text':'If your door is locked, open it.'}],topics=['door'])
    b={'person':e.w.speaker,'door':ref(e,'door')};p=e.support_progress(b)['plans'][0];o=e.support_options(b)['options'][0]
    add('native_guard_ordered_plan','action_obstructed',p['status'],plan=p);add('native_guard_single_step','action_obstructed',o['status'],option=o)
with Engine(chronological=True,diagnostics=False) as e:
    turn(e,'My account is locked. I want my account to be unlocked.')
    e.acquire_support([{'id':'plan','text':'If your account is locked, access it, then check it.'},{'id':'req','text':'A password is required to access an account.'}],topics=['account','password'])
    b={'person':e.w.speaker,'account':ref(e,'account')}
    turn(e,'I have a password. My password is available.');p=e.support_progress(b)['plans'][0];add('unique_local_resource','candidate',p['status'],plan=p)
    turn(e,'My password is unavailable.');p=e.support_progress(b)['plans'][0];add('unavailable_local_resource','resource_obstructed',p['status'],plan=p)
with Engine(chronological=True,diagnostics=False) as e:
    turn(e,'I have three messages.')
    for label,text,status in [('minimum_inclusive','Do I have at least three messages?','supported'),('minimum_shortfall','Do I have at least four messages?','denied'),('maximum_inclusive','Do I have at most three messages?','supported'),('maximum_exceeded','Do I have at most two messages?','denied')]:
        r=e.ask(text);add(label,status,r['status'] if e.verify(r) else 'unverified',answer=r)
    r=e.ask('Do I have enough messages?');add('no_invented_threshold','unknown',r['status'])
    turn(e,'I need at least three messages.');r=e.ask('Do I have enough messages?');add('goal_relative_sufficiency','supported',r['status'] if e.verify(r) else 'unverified',answer=r)
with Engine(chronological=True,diagnostics=False) as e:
    turn(e,'I have two messages. I need at least three messages.');r=e.ask('Do I have enough messages?');add('goal_relative_shortfall','denied',r['status'] if e.verify(r) else 'unverified',answer=r)
result={'profile':Engine.PROFILE,'passed':sum(r['passed'] for r in rows),'total':len(rows),'rows':rows};Path(sys.argv[1]).write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n');print({k:v for k,v in result.items() if k!='rows'})
