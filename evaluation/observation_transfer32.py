"""Constructed transfer, not natural-prose holdout. Exact observations in both runtimes.
CEMM must infer one bounded model without reviewing a schema or binding a word.
"""
import sys,json,random,inspect,hashlib,copy
from pathlib import Path
from cemm_grounded import Engine,Ref,Number,atom,Gap,verify_transitions
from cemm_grounded.inspection import source_coverage
from cemm_grounded.model import encode,decode
rng=random.Random(322026)
R=Ref

def name():return 'X'+''.join(rng.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(7))+'a'
def q(n):return str(n)+' mL'
def rows(a,b,kind,x,y,surface):
    def state(label,value):return f'{label} has a volume of {q(value)}.' if kind=='container' else f'{label} is {"online" if value else "offline"}.'
    return [f'{a} is a {kind}.',f'{b} is a {kind}.',state(a,x[0]),state(b,x[1]),f'{a} {surface} {b}.',state(a,y[0]),state(b,y[1])]
def snapshot(e):return copy.deepcopy((e.seq,e.w.claims,e.w.history,e.w.entities,e.w.gaps,e.w.events,e.lessons))
def values(r):return {(decode(s['subject']).name,s['dimension']):decode(s['value']) for s in r.get('state',[])}
def cov(all_rows):
    w=sum(x['word_count'] for x in all_rows);a=sum(x['available_words'] for x in all_rows);c=sum(x['nonfunction_words'] for x in all_rows);b=sum(x['available_nonfunction_words'] for x in all_rows)
    return {'words':w,'available':a,'nonfunction_words':c,'nonfunction_available':b,'available_pct':round(100*a/w,2),'nonfunction_available_pct':round(100*b/c,2)}

def case(mode,i):
    surface=name().casefold()+'ed';a,b,c,d=[name() for _ in range(4)];kind='container';slot='volume';n=250*(i+1)
    if mode=='transfer':
        x=[4*n,n];y=[3*n,2*n];u=[6*n,3*n];v=[5*n,4*n];initial=[8*n,4*n];expected=[7*n,5*n];ops={'subject':'add','object':'add'}
    elif mode=='scale':
        x=[2*n,n];y=[n,n];u=[4*n,3*n];v=[2*n,3*n];initial=[8*n,2*n];expected=[4*n,None];ops={'subject':'mul'}
    elif mode=='assignment':
        x=[2*n,n];y=[n,n];u=[3*n,3*n];v=[n,3*n];initial=[8*n,2*n];expected=[n,None];ops={'subject':'assign'}
    else:
        kind='device';slot='online';x=[False,True];y=[False,False];u=[False,False];v=[False,True];initial=[False,bool(i%2)];expected=[None,not initial[1]];ops={'object':'invert'}
    texts=rows(a,b,kind,x,y,surface)+rows(c,d,kind,u,v,surface)
    with Engine(chronological=True,diagnostics=False) as e:
        reads=[]
        for text in texts:
            reads.append({'text':text,'before':source_coverage(e.w,text)});e.read(text)
        profiles=e.action_models(surface);p=next((p for p in profiles if p.get('mode')=='observational_hypothesis'),None)
        result={};second={};revoked=False;pre=snapshot(e)
        def typed(v):return Number(v,'mL') if kind=='container' else v
        def canon(v):return Number(str(v)+'/1000','L') if kind=='container' else v
        def apply(a,b):
            return e.simulate_sequence([atom('unresolved_action',surface=surface,subject=R(a),object=R(b))],participants={a:kind,b:kind},initial=[(R(a),slot,typed(initial[0])),(R(b),slot,typed(initial[1]))],observed_model=p['id'])
        def wanted(a,b):return {(r,slot):canon(v) for r,v in zip((a,b),expected) if v is not None}
        if p and p['rehearsal_ready']:
            result=apply('a','b');second=apply('x','y')
        unchanged=pre==snapshot(e);audited=verify_transitions(e.w)['valid'];no_events=not e.w.events and not e.lessons and surface not in e.w.forms
        matched=bool(p and p['rehearsal_ready'] and {x['role']:x['op'] for x in p['effects']}==ops)
        predicted=all(r.get('status')=='underdetermined' and r.get('steps',[{}])[0].get('modeled_status')=='compatible' and r.get('completed_steps')==0 and values(r)==wanted(a,b) for r,a,b in ((result,'a','b'),(second,'x','y')))
        if p:
            e.withdraw(12);revoked=not any(m.get('rehearsal_ready') for m in e.action_models(surface))
        obligations={'model_family':matched,'two_correct_partial_rehearsals':predicted,'source_audit':audited,'no_actual_event_or_lesson':no_events,'unchanged_source_world':unchanged,'withdrawal_blocks_rehearsal':revoked}
        return {'mode':mode,'reads':reads,'profile':p,'result':result,'second':second,'expected':encode(expected),'obligations':obligations,'passed':all(obligations.values())}
results=[case(m,i) for m in ('transfer','scale','assignment','toggle') for i in range(4)]
summary={'cases':len(results),'passed':sum(r['passed'] for r in results),'by_mode':{m:sum(r['passed'] for r in results if r['mode']==m) for m in ('transfer','scale','assignment','toggle')},'coverage_all_reads':cov([x['before'] for r in results for x in r['reads']]),'coverage_action_sentences':cov([r['reads'][i]['before'] for r in results for i in (4,11)])}
result={'profile':Engine.PROFILE,'evaluation':'constructed observational hypothesis transfer; not unrestricted comprehension; explicit hypothetical selection; no reviewed schema','runtime_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(inspect.getfile(Engine)).parent.iterdir()) if p.suffix in {'.py','.json'}},'summary':summary,'rows':results}
Path(sys.argv[1]).write_text(json.dumps(result,ensure_ascii=False,indent=2,default=encode)+'\n');print(summary);print('failures',[(r['mode'],r['obligations']) for r in results if not r['passed']])
