"""Constructed, frozen action-outcome model acquisition, not unrestricted prose.
Each scenario is built from new labels after the runtime is frozen. M30 has no
open-action simulation interface; report that capability gap rather than
claiming a representation-independent comprehension comparison.
"""
import random, json, sys, inspect, hashlib
from pathlib import Path
from cemm_grounded import Engine, Ref, atom, Gap
from cemm_grounded.model import decode, encode
from cemm_grounded.inspection import source_coverage
R=Ref;K=lambda name:Ref(name,'kind');rng=random.Random(312026)
def nonce():return 'z'+''.join(rng.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(7))+'a'
def states(r):return {(decode(s['subject']).name,s['dimension']):decode(s['value']) for s in r['state']}
def simulate(e,action,participants,initial=()):
    try:return e.simulate_sequence([action],participants=participants,initial=initial)
    except Gap as exc:return {'status':'unsupported','effect_gap':str(exc),'steps':[],'state':[]}
def case(mode,i):
    surface=nonce()+'s';p1,p2=nonce(),nonce(); properties=[('hot','hot',True),('cold','cold',True),('online','online',True),('closed','open',False)]
    word,slot,value=properties[i]
    if mode=='late_types':
        subject,patient=p1,p2
        texts=[f'If a {subject} {surface} a {patient}, the {patient} becomes {word}.',f'A {subject} is a device.',f'A {patient} is a door.']
    elif mode=='actor_outcome':
        subject,patient='person','door'
        texts=[f'A {subject} {surface} a {patient}.',f'If a {subject} {surface} a {patient}, the {subject} becomes {word}.']
    else:
        subject,patient='person','device'
        texts=[f'If a {subject} {surface} a {patient}, the {patient} is {word}.']
    role='a' if mode=='actor_outcome' else 'b';action=atom('unresolved_action',surface=surface,subject=R('a'),object=R('b'))
    with Engine(diagnostics=False) as e:
        reads=[]
        for t in texts:
            reads.append({'text':t,'before':source_coverage(e.w,t)});e.read(t)
        models=e.action_models(surface) if hasattr(e,'action_models') else []
        participants={'a':subject,'b':patient};initial=[(R(role),slot,not value)]
        results=[simulate(e,action,participants,initial),simulate(e,atom('unresolved_action',surface=surface,subject=R('x'),object=R('y')),{'x':subject,'y':patient},[(R('x' if role=='a' else 'y'),slot,not value)])]
        expected_names=[role,'x' if role=='a' else 'y']
        def verified(result,target):
            steps=result.get('steps',[])
            if not steps:return False
            s=steps[0]
            expected=({(target,slot):value}==states(result) if mode!='inference' else not states(result) and (R(target),slot,value) in decode(s.get('conditional_conclusions',[])))
            return result['status']=='underdetermined' and s.get('modeled_status')=='compatible' and expected and bool(s.get('source_models')) and all(m['proof_verified'] for m in s['source_models']) and not s.get('complete')
        valid=all(verified(r,n) for r,n in zip(results,expected_names));wrong=simulate(e,atom('unresolved_action',surface=surface,subject=R('b'),object=R('a')),participants)
        foil_rejected=not any(s.get('source_models') for s in wrong['steps'])
        no_actual=not(e.w.entities or e.w.events or e.lessons);no_lexical=surface not in e.w.forms
        e.withdraw(1 if mode!='actor_outcome' else 2)
        revoked=not (e.action_models(surface) if hasattr(e,'action_models') else [])
        obligations={'source_backed_model':bool(models),'two_verified_partial_rehearsals':valid,'wrong_roles_rejected':foil_rejected,'no_actual_entities_events_or_lessons':no_actual,'unknown_label_not_bound':no_lexical,'withdrawal_revokes':revoked}
        return {'mode':mode,'reads':reads,'surface':surface,'expected':[role,slot,value],'models':models,'results':results,'foil':wrong,'obligations':obligations,'passed':all(obligations.values())}
rows=[case(mode,i) for mode in ('late_types','actor_outcome','inference') for i in range(4)]
cov=[r['before'] for row in rows for r in row['reads']];first=[row['reads'][0]['before'] for row in rows]
def coverage(c):
    w=sum(x['word_count'] for x in c);a=sum(x['available_words'] for x in c);cw=sum(x['nonfunction_words'] for x in c);ca=sum(x['available_nonfunction_words'] for x in c)
    return {'words':w,'available':a,'nonfunction_words':cw,'nonfunction_available':ca,'available_pct':round(100*a/w,2),'nonfunction_available_pct':round(100*ca/cw,2)}
s={'sessions':len(rows),'passed':sum(r['passed'] for r in rows),'by_mode':{m:sum(r['passed'] for r in rows if r['mode']==m) for m in ('late_types','actor_outcome','inference')},'coverage_all_reads':coverage(cov),'coverage_first_sentence':coverage(first)}
result={'profile':Engine.PROFILE,'evaluation':'constructed exact-role partial action outcome learning; M30 lacked interface; NOT unrestricted comprehension','runtime_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(inspect.getfile(Engine)).parent.iterdir()) if p.suffix in {'.py','.json'}},'summary':s,'rows':rows}
Path(sys.argv[1]).write_text(json.dumps(result,ensure_ascii=False,indent=2,default=encode)+'\n');print(s);print('failures',[(r['mode'],r['reads'][0]['text'],r['obligations']) for r in rows if not r['passed']])
