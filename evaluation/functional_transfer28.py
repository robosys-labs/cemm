"""Constructed post-freeze transfer check; not a natural-prose holdout."""
import json,random,sys,inspect,hashlib
from pathlib import Path
from fractions import Fraction
from cemm_grounded import Engine,Ref,Number
from cemm_grounded.model import decode,encode
from cemm_grounded.inspection import source_coverage
rng=random.Random(2802026)
R=Ref
nonce=lambda:'z'+''.join(rng.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(8))+'a'
def state(r):return {(decode(x['subject']).name,x['dimension']):decode(x['value']) for x in r['simulation']['state']}
def run(mode,quantity):
 a,b,c=nonce(),nonce(),nonce()
 if mode=='late_grounding':
  texts=[f'A {a} is a device.',f'A {a} moves heat from one place to another using {c}.',f'{c} is energy.']
 else:
  body=f'A {a} uses electricity to transfer {quantity} mL to a {b}.' if mode=='purpose' else f'A {a} transfers {quantity} mL to a {b} by using electricity.'
  texts=[f'A {a} is a container.',f'A {b} is a container.',body]
 with Engine() as e:
  reads=[];available=hasattr(e,'functional_models');before_model=[]
  for i,t in enumerate(texts):
   reads.append({'text':t,'before':source_coverage(e.w,t)});e.read(t)
   if available and mode=='late_grounding' and i==1:before_model=e.functional_models(a)
  result={'mode':mode,'reads':reads,'api_available':available,'source_gaps':e.w.gaps,'passed':False}
  if not available:return result
  models=e.functional_models(a);result['models']=models
  if len(models)!=1:return result
  m=models[0];clean=lambda:not(e.w.entities or e.w.events or e.w.history or e.lessons)
  if mode=='late_grounding':
   r=e.rehearse_function(a,m['id'],participants={'h':a,'x':'place','y':'place'},bindings={'subject':'h','origin':'x','destination':'y'},assume_execution=True)
   obligations={'unresolved_then_grounded':len(before_model)==1 and not before_model[0]['grounded'] and m['grounded'],'retains_identity':len(before_model)==1 and before_model[0]['id']==m['id'],'source_proof':bool(m['source_proof']),'no_unmodeled_physical_effect':r['status']=='underdetermined','no_actual_effect':clean()};result.update(before_model=before_model,simulation=r)
  else:
   args=dict(participants={'left':a,'right':b},bindings={'source':'left','destination':'right'})
   initial=[(R('left'),'volume',Number(3,'L')),(R('right'),'volume',Number(1,'L'))];r=e.rehearse_function(a,m['id'],**args,initial=initial,assume_execution=True);v=state(r) if 'simulation' in r else {};q=Fraction(quantity,1000)
   initial2=[(R('left'),'volume',Number(4,'L')),(R('right'),'volume',Number(0,'L'))];r2=e.rehearse_function(a,m['id'],**args,initial=initial2,assume_execution=True);v2=state(r2) if 'simulation' in r2 else {}
   no=e.rehearse_function(a,m['id'],**args,initial=initial)
   obligations={'source_proof':bool(m['source_proof']) and m['mode']==('purpose' if mode=='purpose' else 'means'),'transfer':r['status']=='compatible' and v.get(('left','volume'))==Number(3-q,'L') and v.get(('right','volume'))==Number(1+q,'L'),'independent_transfer':r2['status']=='compatible' and v2.get(('left','volume'))==Number(4-q,'L') and v2.get(('right','volume'))==Number(q,'L'),'execution_not_guaranteed':no['status']=='underdetermined' and 'simulation' not in no,'resource_not_assumed_available':r['resource_availability']=='not_evaluated','no_actual_effect':clean()};result.update(simulation=r,independent_simulation=r2,unselected=no)
  result.update(obligations=obligations,passed=all(obligations.values()));return result
rows=[run(m,q) for m in ('purpose','method','late_grounding') for q in (250,500,750,1250)]
cov=[r['before'] for row in rows for r in row['reads']];s={'sessions':len(rows),'passed':sum(r['passed'] for r in rows),'api_available':hasattr(Engine,'functional_models'),'by_mode':{m:{'sessions':sum(r['mode']==m for r in rows),'passed':sum(r['mode']==m and r['passed'] for r in rows)} for m in ('purpose','method','late_grounding')},'words':sum(c['word_count'] for c in cov),'available':sum(c['available_words'] for c in cov),'content_words':sum(c['nonfunction_words'] for c in cov),'content_available':sum(c['available_nonfunction_words'] for c in cov)}
result={'profile':Engine.PROFILE,'evaluation':'constructed transfer and delayed resource grounding; API absence is not a baseline comprehension failure','runtime_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(inspect.getfile(Engine)).parent.iterdir()) if p.suffix in {'.py','.json'}},'summary':s,'rows':rows}
Path(sys.argv[1]).write_text(json.dumps(result,ensure_ascii=False,indent=2,default=encode)+'\n');print(s);print('failures',[(r['mode'],r.get('obligations'),r['source_gaps']) for r in rows if not r['passed']])
