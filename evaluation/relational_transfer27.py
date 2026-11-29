"""Post-freeze constructed transfer trial. This is not unrestricted external prose.
The same sentences, initial state, and intended participant pairing go to M26/M27.
M26 cannot accept explicit pairing; this is reported rather than emulated.
"""
import json,random,sys,inspect,hashlib
from pathlib import Path
from cemm_grounded import Engine,Ref,Number
from cemm_grounded.model import decode,encode
from cemm_grounded.inspection import source_coverage
from cemm_grounded.quantities import canonical
rng=random.Random(2702026)
R=Ref
props={'hot':('hot',True),'cold':('cold',True),'online':('online',True),'connected':('connected',True),'red':('color',Ref('red','color')),'blue':('color',Ref('blue','color')),'locked':('locked',True),'open':('open',True),'full':('full',True)}
plans=[('transition',a,b,None) for a,b in [('hot','online'),('red','connected'),('cold','locked'),('full','open')]]
plans += [('inference',a,b,None) for a,b in [('online','hot'),('blue','connected'),('locked','cold'),('full','open')]]
plans += [('transfer',q,None,None) for q in ['250 mL','750 milliliters','1 liter','2 L']]

def nonce():return 'z'+''.join(rng.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(7))+'a'
def run(plan):
 mode,mid,end,_=plan;a,b=nonce(),nonce();group=[{a:'left',b:'right'},{a:'otherleft',b:'otherright'}]
 kw={'participants':{'left':a,'right':b,'otherleft':a,'otherright':b},'learned':True}
 initial=[(R('left'),'active',True),(R('otherleft'),'active',False)]
 if mode=='transfer':
  texts=[f'A {a} is a container.',f'A {b} is a container.',f'If a {a} is active, it transfers {mid} to a {b}.']
  num,unit=mid.split();q=Number(num,'mL' if unit.lower() in {'ml','milliliters'} else 'L');q=canonical(q)
  initial.extend([(R('left'),'volume',Number(3,'L')),(R('right'),'volume',Number(1,'L')),(R('otherleft'),'volume',Number(3,'L')),(R('otherright'),'volume',Number(1,'L'))])
 else:
  verb='is' if mode=='inference' else 'becomes'
  texts=[f'A {a} is a device.',f'A {b} is a container.',f'If a {a} is active, a {b} {verb} {mid}.',f'If a {b} is {mid}, a {a} becomes {end}.']
  sm,vm=props[mid];se,ve=props[end]
  initial.append((R('otherright'),sm,not vm if type(vm) is bool else Ref('blue' if vm.name=='red' else 'red','color')))
 with Engine() as e:
  reads=[]
  for text in texts:reads.append({'text':text,'before':source_coverage(e.w,text)});e.read(text)
  available='model_groups' in inspect.signature(e.simulate_sequence).parameters
  unpaired=e.simulate_sequence([],initial=initial,**kw)
  result=e.simulate_sequence([],initial=initial,**kw,**({'model_groups':group} if available else {}))
  values={(decode(x['subject']).name,x['dimension']):decode(x['value']) for x in result['state']}
  inferred={(decode(x['subject']).name,x['dimension'],decode(x['value'])) for rec in result['learned_model']['inference_receipts'] if rec['status']=='compatible' for x in rec['results'] if x['proof_verified']}
  if mode=='transfer':
   first=values.get(('left','volume'))==Number(3-q.value,'L');second=values.get(('right','volume'))==Number(1+q.value,'L')
   foil=values.get(('otherleft','volume'))==Number(3,'L') and values.get(('otherright','volume'))==Number(1,'L')
  else:
   first=(('right',sm,vm) in inferred and ('right',sm) not in values) if mode=='inference' else values.get(('right',sm))==vm
   second=values.get(('left',se))==ve;foil=('otherleft',se) not in values and values.get(('otherright',sm))!=vm
  source_models=bool(result['learned_model']['models']) and all(m['source_proof'] and m['source_trace'] for m in result['learned_model']['models'])
  clean=not(e.w.entities or e.w.events or e.w.history or e.lessons)
  ambiguity=unpaired['status']=='underdetermined' and any(q.get('reason')=='ambiguous_model_binding' for q in unpaired['learned_model']['questions'])
  obligations={'first':first,'second':second,'independent_pair':foil,'source_models':source_models,'no_actual_effect':clean,'detected_pairing_ambiguity':ambiguity}
  return {'mode':mode,'reads':reads,'initial':encode(initial),'scenario_grouping':group,'grouping_api_available':available,'unpaired':unpaired,'simulation':result,'source_gaps':e.w.gaps,'obligations':obligations,'passed':result['status']=='compatible' and all(obligations.values())}
rows=[run(p) for p in plans];cov=[r['before'] for row in rows for r in row['reads']]
summary={'sessions':len(rows),'passed':sum(r['passed'] for r in rows),'by_mode':{m:{'sessions':sum(r['mode']==m for r in rows),'passed':sum(r['mode']==m and r['passed'] for r in rows)} for m in {'transition','inference','transfer'}},'obligations':{k:sum(r['obligations'][k] for r in rows) for k in rows[0]['obligations']},'words':sum(c['word_count'] for c in cov),'available':sum(c['available_words'] for c in cov),'content_words':sum(c['nonfunction_words'] for c in cov),'content_available':sum(c['available_nonfunction_words'] for c in cov)}
result={'profile':Engine.PROFILE,'evaluation':'constructed, bounded multi-participant acquisition and transfer, not an unrestricted prose benchmark','runtime_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(inspect.getfile(Engine)).parent.iterdir()) if p.suffix in {'.py','.json'}},'summary':summary,'rows':rows}
Path(sys.argv[1]).write_text(json.dumps(result,ensure_ascii=False,indent=2,default=encode)+'\n');print(json.dumps(summary,indent=2));print('failures',[(r['mode'],r['simulation']['status'],r['obligations'],r['source_gaps']) for r in rows if not r['passed']])
