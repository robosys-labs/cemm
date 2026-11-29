"""Constructed participant-description recovery after runtime freeze; not external prose."""
import json,random,sys,inspect,hashlib
from pathlib import Path
from cemm_grounded import Engine,Ref,atom
from cemm_grounded.model import encode
from cemm_grounded.inspection import source_coverage
from diagnose21 import source_reasoner,check
K=lambda n:Ref(n,'kind')
rng=random.Random(302026)
def label():return 'z'+''.join(rng.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(7))+'a'
def owned(b,content,role):return atom('participant_description',subject=K(b),content=content,role=Ref(role,'role'))
def case(mode,index):
    name=label()
    if mode=='origin':
        base,category=[('water','river'),('air','room'),('heat','machine'),('water','container')][index]
        rel=atom('originate',subject=K(base),source=K(name));operand=owned(base,rel,'subject');text=f'{base.capitalize()} from a {name} travels through space.';q=atom('motion',subject=operand,route=K('space'));foil=rel
    elif mode=='production':
        base,verb,category=[('heat','produced','device'),('water','created','machine'),('heat','created','machine'),('water','produced','device')][index]
        rel=atom('produce' if verb=='produced' else 'create',subject=K(name),object=K(base));operand=owned(base,rel,'object');text=f'{base.capitalize()} {verb} by a {name} travels through space.';q=atom('motion',subject=operand,route=K('space'));foil=rel
    else:
        base,category=[('battery','vehicle'),('device','room'),('machine','building'),('container','room')][index]
        operand=atom('located',subject=K(base),location=K(name),relation=Ref('in','spatial'));text=f'A {base} in a {name} becomes hot.';q=atom('acquire_state',subject=operand,condition=atom('state',subject=operand,dimension='hot',value=True));foil=atom('state',subject=K(base),dimension='hot',value=True)
    definition=f'A {name} is a {category}.'
    with Engine() as e:
        reads=[]
        for t in (text,definition):
            reads.append({'text':t,'before':source_coverage(e.w,t)});e.read(t)
            if t==text:initial=e.ask_meaning(q);gaps_before=list(e.w.gaps)
        a=e.ask_meaning(q);evidence={t['input'] for t in a.get('trace',{}).values() if t['rule'] in ('source_meaning','retained_meaning')};positive=check(e,q,source_reasoner(e,'u1r1'));f=e.ask_meaning(foil);no_actual=not(e.w.entities or e.w.events or e.lessons);sim=e.simulate_interaction(q);e.withdraw(2);revoked=e.ask_meaning(q)['status']!='supported'
        obligations={'initially_unproved':initial['status']!='supported','complete_source_proof':positive['source_support'] and positive['complete_verified'] and {'u1r1','u2r1'}<=evidence,'foil_not_supported':f['status'] not in ('supported','conflict'),'compatible_rehearsal':sim['status']=='compatible','no_actual_instances_or_lessons':no_actual,'withdrawal_revokes':revoked}
        return dict(mode=mode,reads=reads,query=encode(q),foil=encode(foil),gaps_before=gaps_before,positive=positive,source_inputs=sorted(evidence),simulation=sim,obligations=obligations,passed=all(obligations.values()))
rows=[case(m,i) for m in ('origin','production','location') for i in range(4)]
cov=[r['before'] for row in rows for r in row['reads']];s={'sessions':len(rows),'passed':sum(r['passed'] for r in rows),'by_mode':{m:sum(r['passed'] for r in rows if r['mode']==m) for m in ('origin','production','location')},'words':sum(c['word_count'] for c in cov),'available':sum(c['available_words'] for c in cov),'content_words':sum(c['nonfunction_words'] for c in cov),'content_available':sum(c['available_nonfunction_words'] for c in cov)}
result={'profile':Engine.PROFILE,'evaluation':'constructed nonce-label recovery; native participant_description introduced in M30, thus cross-version capability comparison rather than representation-independent comprehension measure','runtime_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(inspect.getfile(Engine)).parent.iterdir()) if p.suffix in {'.py','.json'}},'summary':s,'rows':rows}
Path(sys.argv[1]).write_text(json.dumps(result,ensure_ascii=False,indent=2,default=encode)+'\n');print(s);print('failures',[(r['mode'],r['reads'][0]['text'],r['obligations']) for r in rows if not r['passed']])
