"""Bounded constructed model-transfer trial; not an unrestricted language benchmark.
Runtime frozen before nonce generation. No vocabulary lessons or rule installation.
Initial hypothetical state and an existing native action supplied to both versions.
"""
import hashlib,inspect,json,random,sys
from pathlib import Path
from cemm_grounded import Engine,Ref,atom
from cemm_grounded.model import decode,encode
from cemm_grounded.inspection import source_coverage
rng=random.Random(261128)
# surface, slot, value, contrasting initial value
props={
 'hot':('hot',True,False),'cold':('cold',True,False),'online':('online',True,False),
 'connected':('connected',True,False),'full':('full',True,False),
 'locked':('locked',True,False),'unlocked':('locked',False,True),
 'open':('open',True,False),'closed':('open',False,True),
 'red':('color',Ref('red','color'),Ref('blue','color')),
 'blue':('color',Ref('blue','color'),Ref('red','color'))}
# Four direct chains, four mixed entailment/transition chains, four conjunctive guards.
plans=[('transition',a,b,None) for a,b in [('hot','online'),('red','connected'),('unlocked','open'),('full','cold')]]
plans += [('inference',a,b,None) for a,b in [('hot','online'),('blue','cold'),('online','connected'),('locked','closed')]]
plans += [('conjunction',a,b,c) for a,b,c in [('hot','online','unlocked'),('red','connected','full'),('online','open','hot'),('full','cold','unlocked')]]

def run(plan):
    mode,mid,end,guard=plan
    label='z'+''.join(rng.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(7))+'a'
    qualifier=f' and it is {guard}' if guard else ''
    verb='is' if mode=='inference' else 'becomes'
    texts=[f'A {label} is a device.',f'If a {label} is active{qualifier}, it {verb} {mid}.',f'If a {label} is {mid}, it becomes {end}.']
    a,b,p=Ref('a'),Ref('b'),Ref('p');sm,vm,op=props[mid];se,ve,_=props[end]
    initial=[(a,'active',True),(b,'active',False),(b,sm,op)]
    if guard:
        sg,vg,_=props[guard];initial.append((a,sg,vg))
    with Engine() as e:
        reads=[]
        for text in texts:
            reads.append({'text':text,'coverage':source_coverage(e.w,text)});e.read(text)
        options=dict(participants={'a':label,'b':label,'p':'person'},initial=initial)
        available='learned' in inspect.signature(e.simulate_sequence).parameters
        if available:options['learned']=True
        r=e.simulate_sequence([atom('activate',subject=p,object=a)],**options)
        values={(decode(s['subject']).name,s['dimension']):decode(s['value']) for s in r['state']}
        inferred={(decode(s['subject']).name,s['dimension'],decode(s['value'])) for rec in r.get('learned_model',{}).get('inference_receipts',[]) if rec['status']=='compatible' for s in rec['results'] if s['proof_verified']}
        middle=((a.name,sm,vm) in inferred and (a.name,sm) not in values) if mode=='inference' else values.get((a.name,sm))==vm
        target=values.get((a.name,se))==ve
        foil=(b.name,se) not in values and values.get((b.name,sm))==op
        source_proof=len(r.get('learned_model',{}).get('models',[]))==2 and all(m['source_proof'] and m['source_trace'] for m in r.get('learned_model',{}).get('models',[]))
        clean=not (e.w.entities or e.w.events or e.w.history or e.lessons)
        return {'mode':mode,'reads':reads,'source_gaps':e.w.gaps,'hypothesis':encode(initial),'simulation':r,'obligations':{'intermediate':middle,'target':target,'independent_foil':foil,'source_models':source_proof,'no_actual_effect':clean},'passed':bool(r['status']=='compatible' and middle and target and foil and source_proof and clean)}
rows=[run(p) for p in plans]
covs=[r['coverage'] for row in rows for r in row['reads']]
summary={'sessions':len(rows),'passed':sum(r['passed'] for r in rows),'intermediate':sum(r['obligations']['intermediate'] for r in rows),'target':sum(r['obligations']['target'] for r in rows),'foil_rejected':sum(r['obligations']['independent_foil'] for r in rows),'no_actual_effect':sum(r['obligations']['no_actual_effect'] for r in rows),'words':sum(c['word_count'] for c in covs),'available':sum(c['available_words'] for c in covs),'content_words':sum(c['nonfunction_words'] for c in covs),'content_available':sum(c['available_nonfunction_words'] for c in covs)}
result={'profile':Engine.PROFILE,'evaluation':'constructed model-transfer control, not unrestricted prose or arbitrary causal induction','runtime_sha256':{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(Path(inspect.getfile(Engine)).parent.iterdir()) if f.suffix in ('.py','.json')},'summary':summary,'rows':rows}
Path(sys.argv[1]).write_text(json.dumps(result,ensure_ascii=False,indent=2,default=encode)+'\n')
print(json.dumps(summary,indent=2));print([(r['mode'],r['passed'],r['simulation']['status'],r['obligations']) for r in rows if not r['passed']])
