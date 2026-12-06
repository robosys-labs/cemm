"""Matched shared-API development probes (M54 and M55).
Evaluate seek_goal, actual source proofs and the existing sequence simulator.
Never score a route just for the existence of a new method/field.
"""
import json,sys
from pathlib import Path
from cemm_grounded import Engine,Ref,Var,Form,atom
from cemm_grounded.model import decode
K=lambda n:Ref(n,'kind');rows=[]
def turn(e,text):return e.read(text,speaker='customer',addressee='helper')
def ref(e,kind):return next(r for r,v in e.w.entities.items() if v.kind==kind and not v.provisional)
def add(label,expected,actual,**extra):
    rows.append({'case':label,'expected':expected,'actual':actual,'passed':expected==actual,**extra});print(label,expected,actual,flush=True)
def seek(e,k):
    calls=[];r=e.seek_goal(lambda t:calls.append(t) or [],{'person':e.w.speaker,k:ref(e,k)},approved_ids=[])
    return r,calls

def verified_routes(e,r):
    p=r.get('native_plan',{});out=[]
    for route in p.get('routes',[]):
        actions=decode(route['actions']);sim=e.simulate_sequence(actions)
        if sim==route['simulation'] and sim['status']=='compatible' and not sim['committed'] and not sim['actual_occurrence']:out.append([a.predicate for a in actions])
    return out
with Engine(chronological=True,diagnostics=False) as e:
    turn(e,'My door is locked. My door is closed. I want my door to be open.');r,c=seek(e,'door');g=atom('state',subject=ref(e,'door'),dimension='open',value=True)
    add('discover_intermediate_action',[['unlock','open']],verified_routes(e,r),decision=r['status'],simulations=r.get('native_plan',{}).get('simulations'),retrieval_calls=c)
    add('native_route_precedes_retrieval',[],c)
    add('hypothesis_does_not_change_observed_goal','denied',e.ask_meaning(g)['status'])
    add('no_hypothetical_occurrence',0,len(e.w.events))
    turn(e,'My door is unlocked.');r,c=seek(e,'door');add('replan_from_current_state',[['open']],verified_routes(e,r),simulations=r.get('native_plan',{}).get('simulations'),retrieval_calls=c)
    turn(e,'My door is open.');r,c=seek(e,'door');add('stop_on_observed_goal','goal_met',r['status']);add('no_retrieval_after_goal_met',[],c)
with Engine(chronological=True,diagnostics=False) as e:
    turn(e,'My door is closed. I want my door to be open.');r,c=seek(e,'door');add('unknown_lock_prompts_observation','needs_observation',r['status'],retrieval_calls=c)
with Engine(chronological=True,diagnostics=False) as e:
    turn(e,'My door is locked. My door is closed. I want my door to be open. I am not allowed to unlock my door.');r,c=seek(e,'door');add('explicit_permission_denial_blocks_route',[],verified_routes(e,r),decision=r['status'])
with Engine(chronological=True,diagnostics=False) as e:
    turn(e,'My account is locked. I want my account to be unlocked.');r,c=seek(e,'account');add('cross_domain_native_action',[['unlock']],verified_routes(e,r))
    e.acquire_support([{'id':'requirement','text':'A password is required to unlock the account.'}],topics=['password','account']);r,c=seek(e,'account');add('missing_resource_blocks_route',[],verified_routes(e,r));turn(e,'I have a password. My password is available.');r,c=seek(e,'account');add('acquired_resource_allows_hypothetical_route',[['unlock']],verified_routes(e,r))
with Engine(diagnostics=False) as e:
    e.read('A key is required to unlock a door.');v=Var('door');body=Form('exists',(atom('unlock',subject=K('person'),object=v),),v,K('door'));p=e.ask_meaning(atom('prerequisite',subject=K('key'),object=body));add('resource_taxonomy_and_preserved_scope',True,p['status']=='supported' and e.verify(p),status=p['status']);add('no_occurrence_from_prerequisite',0,len(e.w.events))
with Engine(chronological=True,diagnostics=False) as e:
    turn(e,'My door is locked. My door is closed. I want my door to be open.');e.acquire_support([{'id':'key','text':'A key is required to unlock a door.'}],topics=['key','door']);a=atom('unlock',subject=e.w.speaker,object=ref(e,'door'));r=e.assess_action(a)
    add('potentially_relevant_existential_scope_not_ignored','needs_requirement_scope',r['status'])
    p=e.ask_meaning(atom('prerequisite',subject=K('key'),object=a));add('no_universalization_of_existential','unknown',p['status'])
result={'profile':Engine.PROFILE,'passed':sum(r['passed'] for r in rows),'total':len(rows),'rows':rows};Path(sys.argv[1]).write_text(json.dumps(result,indent=2)+'\n');print(result['passed'],result['total'])
