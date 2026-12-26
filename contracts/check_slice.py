"""Black-box contract on recorded traces. No candidate engine implemented here.
Use --self-test to test the checker on fabricated records. Pass JSONL to validate both adapters.
"""
import json,sys
from pathlib import Path
spec=json.loads(Path(__file__).with_name('first_slice.json').read_text())
checks=spec['checks']
modes=('structured','prose')
def verify(rows):
    seen={}
    errors=[]
    for r in rows:
        key=(r['case'],r['adapter'])
        if key in seen:errors.append([key,'duplicate result'])
        seen[key]=r
    expected={(c[0],m) for c in checks for m in modes}
    if expected!=set(seen):errors.append(['keys',sorted(expected^set(seen))])
    for name,v,q,at,state,value,premises,option in checks:
        for m in modes:
            key=(name,m)
            if key not in seen:continue
            r=seen[key]
            def require(cond,error):
                if not cond:errors.append([key,error])
            require(r.get('status')==state,'status')
            require('value' in r and type(r['value'])==type(value) and r['value']==value,'typed value')
            require('selected' in r and r['selected']==option,'selected option')
            require(r.get('as_of')==at,'as-of cut')
            require(r.get('world_before') and r.get('world_before')==r.get('world_after'),'read-only')
            require(bool(r.get('plan_hash')) and bool(r.get('candidate_hash')),'plan/candidates missing')
            require(r.get('truncated') is False,'truncation')
            sources=set(r.get('evidence',[]))
            require(set(premises)<=sources,'missing premise')
            unavailable=set(spec['variants'][v].get('omit',[]))
            if v=='withdrawn' and at==5:unavailable.add('r2')
            allowed=set(spec['prefix'])-unavailable
            if v=='conflict':allowed.add('r5')
            require(sources<=allowed,'unavailable report')
            if state in ('supported','contradicted','disputed'):
                require(bool(r.get('proof_hash')),'proof missing')
            if state=='unresolved':require(set(r.get('alternatives',[]))=={'Amos','Ben'},'preserve alternatives')
            if state=='disputed':
                require('r2' in r.get('positive',[]) and 'r5' in r.get('negative',[]),'both sides')
            if m=='prose' and (name,'structured') in seen:
                require(r.get('semantic_hash') and r['semantic_hash']==seen[name,'structured'].get('semantic_hash'),'adapter mismatch')
            if name in ('F23','F24','F25') and ('F01',m) in seen:
                for k in ('plan_hash','candidate_hash','proof_hash','world_before','semantic_hash'):
                    require(r.get(k)==seen['F01',m].get(k),'choice mutation '+k)
    return errors
def selftest():
    import copy
    rows=[]
    for name,v,q,at,state,value,premises,option in checks:
        for m in modes:
            rows.append(dict(case=name,adapter=m,as_of=at,status=state,value=value,evidence=premises,
                selected=option,truncated=False,proof_hash='test',candidate_hash='test',plan_hash='test',
                semantic_hash='test',world_before='w',world_after='w',positive=['r2'],negative=['r5'],
                alternatives=['Amos','Ben']))
    assert not verify(rows)
    for c,k,x in [('F01','value','Lina'),('F02','evidence',['r3']),('F03','world_after','mutated'),
                ('F05','value',1),('F14','evidence',['r1','r2']),('F21','negative',[]),('F22','alternatives',[]),
                ('F24','plan_hash','other'),('F25','selected','Lina'),('F25','candidate_hash','other')]:
        bad=copy.deepcopy(rows)
        next(r for r in bad if r['case']==c)[k]=x
        assert verify(bad),[c,k]
    assert verify(rows[:-1]) and verify(rows+rows[:1])
    print('Checker self-test passed on fabricated traces. No reader qualification inferred.')
if __name__=='__main__':
    if sys.argv[1:]==['--self-test']:selftest()
    else:
        errs=verify([json.loads(l) for l in open(sys.argv[1]) if l.strip()])
        print(json.dumps(dict(errors=errs,passed=not errs),indent=2))
        sys.exit(int(bool(errs)))
