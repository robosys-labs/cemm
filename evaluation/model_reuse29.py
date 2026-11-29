"""Post-freeze constructed subtype transfer, not unrestricted comprehension."""
import json,random,sys,inspect,hashlib
from pathlib import Path
from fractions import Fraction
from cemm_grounded import Engine,Ref,Number
from cemm_grounded.model import decode,encode
from cemm_grounded.inspection import source_coverage
rng=random.Random(2902026)
nonce=lambda:'z'+''.join(rng.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(8))+'a'
R=Ref
def state(r):return {(decode(x['subject']).name,x['dimension']):decode(x['value']) for x in r['simulation']['state']}
def run(mode,q):
    parent,target,child,other=[nonce() for _ in range(4)]
    texts=[f'A {parent} is a container.',f'A {target} is a container.',f'A {parent} uses electricity to transfer {q} mL to a {target}.']
    if mode=='direct':texts.append(f'A {child} is a {parent}.')
    elif mode=='enumeration':texts.append(f'A {child} and a {other} are two common examples of {parent}s.')
    else:texts.extend([f'A {other} is a {parent}.',f'A {child} is a {other}.'])
    with Engine() as e:
        reads=[]
        for t in texts:reads.append({'text':t,'before':source_coverage(e.w,t)});e.read(t)
        models=e.functional_models(child);direct=e.functional_models(parent)
        result={'mode':mode,'reads':reads,'gaps':e.w.gaps,'models':models,'parent_model_count':len(direct),'passed':False}
        if len(models)!=1 or not models[0].get('inheritance'):return result
        m=models[0];kw=dict(participants={'a':child,'b':target},bindings={'source':'a','destination':'b'},initial=[(R('a'),'volume',Number(3,'L')),(R('b'),'volume',Number(1,'L'))],assume_execution=True)
        refused=e.rehearse_function(child,m['id'],**kw)
        simulated=e.rehearse_function(child,m['id'],**kw,assume_applicability=True)
        v=state(simulated) if 'simulation' in simulated else {};fraction=Fraction(q,1000)
        before_withdrawal=not(e.w.entities or e.w.events or e.w.history or e.lessons)
        e.withdraw(4)
        obligations={'classification_proof':bool(m['inheritance']['classification_proof']), 'source_model_proof':bool(m['source_proof']), 'explicit_applicability':refused['status']=='underdetermined' and 'simulation' not in refused,'conserved_transfer':simulated['status']=='compatible' and v.get(('a','volume'))==Number(3-fraction,'L') and v.get(('b','volume'))==Number(1+fraction,'L'),'no_actual_effect':before_withdrawal,'withdrawal_revokes_candidate':not e.functional_models(child) and bool(e.functional_models(parent))}
        result.update(obligations=obligations,simulation=simulated,unconfirmed=refused,passed=all(obligations.values()));return result
rows=[run(m,q) for m in ('direct','enumeration','recursive') for q in (250,500,750,1250)]
cov=[r['before'] for row in rows for r in row['reads']];s={'sessions':len(rows),'passed':sum(r['passed'] for r in rows),'parent_models_found':sum(r['parent_model_count']==1 for r in rows),'by_mode':{m:{'sessions':sum(r['mode']==m for r in rows),'passed':sum(r['mode']==m and r['passed'] for r in rows)} for m in ('direct','enumeration','recursive')},'words':sum(c['word_count'] for c in cov),'available':sum(c['available_words'] for c in cov),'content_words':sum(c['nonfunction_words'] for c in cov),'content_available':sum(c['available_nonfunction_words'] for c in cov)}
result={'profile':Engine.PROFILE,'evaluation':'constructed subtype transfer, explicit applicability assumption, no assertion of inherited capability','runtime_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(inspect.getfile(Engine)).parent.iterdir()) if p.suffix in {'.py','.json'}},'summary':s,'rows':rows}
Path(sys.argv[1]).write_text(json.dumps(result,ensure_ascii=False,indent=2,default=encode)+'\n');print(s);print('failures',[(r['mode'],r.get('obligations'),r['gaps']) for r in rows if not r['passed']])
