"""Matched semantic diagnostic for M51, preserving original frozen benchmark.
Run unchanged against M50 and M51. Authored mechanism probes, not holdout.
"""
import json, sys
from pathlib import Path
from cemm_grounded import Engine, Ref, Form, atom
from cemm_grounded.model import encode, decode
from cemm_grounded.situations import selection
K=lambda n:Ref(n,'kind')
def action(p,s,o):return atom(p,subject=s,object=o)
def turn(e,t):e.read(t,speaker='customer',addressee='helper')
def probe(e,q):
    p=e.ask_meaning(q)
    return {'meaning':encode(q),'status':p['status'],'verified':bool(e.verify(p)),'proof_verified':bool(p.get('proof_verified')),
            'source':any(t['rule'] in {'source_meaning','retained_meaning'} for t in p.get('trace',{}).values())}
def check(e,name,q,foils):
    yes=probe(e,q);no=[probe(e,f) for f in foils]
    return {'case':name,'positive':yes,'foils':no,'passed':yes['status']=='supported' and yes['verified'] and yes['source'] and not any(r['status'] in {'supported','conflict'} and r['proof_verified'] for r in no) and not e.w.events,'assessment':e.assess_turn()['status']}
def group(k):return atom('described_group',kind=K(k),quantity=Ref('additional','quantity'),distinction=Ref('unspecified','distinction'))
def run():
    rows=[]
    for prior in ['', 'I have a password. ']:
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'I am busy.');turn(e,prior+'How do I reset my password?');s=e.w.speaker
            obj=next((r for r,v in e.w.entities.items() if v.kind=='password' and not v.provisional),atom('possessed',subject=K('password'),owner=s))
            a=action('reset',s,obj);q=atom('inquiry',owner=s,content=selection(a,'how'))
            rows.append(check(e,'method with '+('known' if prior else 'described')+' password',q,[a,atom('inquiry',owner=s,content=selection(a,'why'))]))
    for t,k in [('Could you please provide more details?','detail'),('Please provide more messages.','message')]:
        with Engine(chronological=True,diagnostics=False) as e:
            turn(e,'I am busy.');turn(e,t);a=action('provide',e.w.addressee,group(k));q=Form('request',(a,))
            rows.append(check(e,t,q,[a,Form('request',(action('provide',e.w.addressee,atom('described_group',kind=K(k),quantity=Ref('plural','quantity'),distinction=Ref('distinct','distinction'))),))]))
    for t in ['A customer is permitted to cancel an order unless the order is complete.','A customer can cancel an order unless the order is complete.']:
        with Engine(diagnostics=False) as e:
            e.read(t);a=action('cancel',K('customer'),K('order'));cond=atom('state',subject=K('order'),dimension='complete',value=True);perm=Form('permitted',(a,));q=Form('unless',(cond,perm))
            qs=e.clarifications();initial=[{'kind':p['kind'],'question':p['question']} for p in qs];reply=False
            if 'can cancel' in t and len(qs)==1 and qs[0]['kind']=='modality':
                e.respond(qs[0],{'sense':'permitted'});reply=True
            row=check(e,t,q,[a,perm,cond,Form('unless',(perm,cond))]);row.update(initial_questions=initial,clarification_supplied=reply)
            if 'can cancel' in t:row['passed']=row['passed'] and reply
            rows.append(row)
    stages=[]
    with Engine(chronological=True,diagnostics=False) as e:
        turn(e,'My account is locked. I want my account to be unlocked.')
        e.acquire_support([{'id':'manual','text':'If your account is locked, access it, then check it.'},{'id':'single','text':'If your account is locked, access it.'},{'id':'req','text':'A password is required to access an account.'}],topics=['account','password'])
        for t,expected in [(None,'needs_resource_binding'),('I have a password.','needs_resource_observation'),('My password is available.','candidate'),('My password is unavailable.','resource_obstructed')]:
            if t:turn(e,t)
            b={**{v.kind:r for r,v in e.w.entities.items() if v.kind!='person'},'person':e.w.speaker}
            p=e.support_progress(b)['plans'][0];o=e.support_options(b)['options'][0]
            proof=all(e.verify(r['source_proof']) for r in p['steps'][0].get('prerequisites',[])) and bool(p['steps'][0].get('prerequisites'))
            stages.append({'observation':t,'expected':expected,'plan':p['status'],'option':o['status'],'requirement_verified':proof,'events':len(e.w.events),'passed':p['status']==o['status']==expected and proof and not e.w.events})
    return {'profile':Engine.PROFILE,'semantic':rows,'resource_stages':stages}
if __name__=='__main__':
    report=run();Path(sys.argv[1]).write_text(json.dumps(report,indent=2)+'\n');print(report['profile'],sum(r['passed'] for r in report['semantic']),len(report['semantic']),sum(r['passed'] for r in report['resource_stages']),len(report['resource_stages']))
