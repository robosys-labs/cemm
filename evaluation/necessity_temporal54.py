"""Matched development probes through shared read/ask/planning APIs."""
import json,sys
from pathlib import Path
from cemm_grounded import Engine,Ref,Form,atom
rows=[]
def turn(e,text,speaker='customer',addressee='helper'):return e.read(text,speaker=speaker,addressee=addressee)
def ref(e,k):return next(r for r,v in e.w.entities.items() if v.kind==k and not v.provisional)
def add(label,expected,actual,**evidence):
    rows.append({'case':label,'expected':expected,'actual':actual,'passed':expected==actual,**evidence});print(label,expected,actual,flush=True)
def query(e,label,text,expected='supported',at=None):
    r=e.ask(text,at=at);v=r['status'];add(label,expected,v if v=='unknown' or (e.verify_support(r) if v=='conflict' else e.verify(r)) else 'unverified',answer=r)
with Engine(chronological=True,diagnostics=False) as e:
    turn(e,'My account is locked. I want my account to be unlocked.')
    docs=[{'id':'plan','text':'If your account is locked, access it, then check it.'},{'id':'req','text':'A password is required to access an account.'}]
    e.acquire_support(docs,topics=['account','password']);q='Do I need a password to access my account?'
    query(e,'specialized_requirement',q);query(e,'no_invented_requirement','Do I need a key to access my account?','unknown');query(e,'no_retroactive_requirement',q,'unknown',at=1)
    turn(e,'I do not need a password to access my account.');a=atom('access',subject=e.w.speaker,object=ref(e,'account'));p=e.ask_meaning(atom('prerequisite',subject=Ref('password','kind'),object=a));add('local_conflict','conflict',p['status'] if e.verify_support(p) else 'unverified',answer=p)
    plan=e.support_progress({'person':e.w.speaker,'account':ref(e,'account')})['plans'][0];add('planner_blocks_disputed_requirement','disputed_requirement',plan['status'],plan=plan)
    add('no_invented_access',0,len(e.w.events))
with Engine(chronological=True,diagnostics=False) as e:
    turn(e,'My printer is offline.');turn(e,'I restarted it again.');add('first_report_preserved',1,len(e.w.events));q='Did I restart my printer again?';query(e,'no_fabricated_previous_occurrence',q,'unknown')
    turn(e,'I restarted it again.');add('distinct_report_preserved',2,len(e.w.events));query(e,'two_occurrence_repetition',q);query(e,'historical_repetition_unknown',q,'unknown',at=2)
    e.withdraw(2);query(e,'withdrawal_reopens_repetition',q,'unknown')
with Engine(chronological=True,diagnostics=False) as e:
    turn(e,'My printer is already online.');query(e,'already_state','Is my printer online?');turn(e,'It is not online yet.');query(e,'not_yet_state','Is my printer online?','denied');add('no_fabricated_state_event',0,len(e.w.events))
result={'profile':Engine.PROFILE,'passed':sum(r['passed'] for r in rows),'total':len(rows),'rows':rows};Path(sys.argv[1]).write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n');print({k:v for k,v in result.items() if k!='rows'})
