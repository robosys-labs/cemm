"""Run the unchanged first-slice checker and pair probes with the release facade."""
from pathlib import Path
import sys,json,copy
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cemm_sapiens import Sapiens
from cemm_sapiens.decision import option_key
from contracts.check_slice import verify
spec=json.loads((ROOT/'contracts/first_slice.json').read_text())

def structured(variant):
    rows={'r1':dict(op='own',actor='Lina',item='toy'),
          'r2':dict(op='give',actor='Lina',item='toy',to='Amos'),
          'r3':dict(op='move',actor='Amos',origin='Osu',to='Ketu'),
          'r4':dict(op='move',actor='Lina',to='Bam')}
    if variant=='loan':rows['r2']['op']='lend'
    if variant=='plan':rows['r2']['phase']='intended'
    if variant=='denial':rows['r2']['sign']=-1
    if variant=='other_place':rows['r3']['to']='Tema'
    if variant=='ambiguous':rows['r2']['to']='either Amos or Ben'
    if variant=='conflict':rows['r5']={**rows['r2'],'sign':-1}
    return rows

def run(adapter,variant,q,cut):
    m=Sapiens()
    cfg=spec['variants'][variant]
    claims=structured(variant)
    texts={**spec['prefix'],**cfg.get('replace',{}),**cfg.get('append',{})}
    for rid,sen in texts.items():
        if rid in cfg.get('omit',[]):
            m.read('',source=rid)
            m._commit([(rid,m.document,'marker',{},None,'','')])
        elif sen.startswith('withdraw('):m.withdraw(sen[9:-1])
        elif adapter=='structured':
            if variant=='plan' and rid=='r2':
                m.assert_events([dict(op='plan',actor='Lina',item='give the toy to Amos'),claims[rid]],source=rid)
            else:m.assert_event(source=rid,**claims[rid])
        else:m.read(sen,source=rid)
    question=spec['questions'][q]
    view=m.view(as_of=cut)
    before=view.world_hash
    d=m.decide(question,as_of=cut)
    opt=m.choose(question,cfg['choices'],as_of=cut).value if 'choices' in cfg else None
    result=dict(adapter=adapter,as_of=cut,status=d.status,value=d.value,evidence=d.evidence,
        world_before=before,world_after=m.view(as_of=cut).world_hash,semantic_hash=d.semantic_hash,
        plan_hash=d.plan_hash,proof_hash=d.proof_hash,candidate_hash=d.candidate_hash,
        selected=opt,positive=d.positive,negative=d.negative,alternatives=d.alternatives,
        truncated=d.truncated,program=d.program,
        replay=m.verify(question,d,as_of=cut) if d.value is not None or d.status=='disputed' else None)
    return result

def main():
    rows=[{'case':name,**run(a,v,q,cut)} for name,v,q,cut,*_ in spec['checks'] for a in ('structured','prose')]
    (ROOT/'results/slice.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in rows))
    errs=verify(rows)
    print('invalid contract conditions',errs)
    print('replay failures',[x['case'] for x in rows if x['replay'] is False])
    data=[]
    for name,topic,q,*cases in json.loads((ROOT/'contracts/pairs.json').read_text()):
        for i,(story,*refs) in enumerate(cases):
            m=Sapiens().read(story)
            d=m.decide(q)
            hit=d.value is not None and option_key(d.value) in {option_key(x) for x in refs}
            data.append(dict(case=name,variant=i,topic=topic,value=d.value,status=d.status,correct=hit,
                            replay=m.verify(q,d),support=d.evidence,program=d.program))
    (ROOT/'results/contrast.json').write_text(json.dumps(data,indent=2))
    print('contrast',sum(r['correct'] and r['replay'] for r in data),'/',len(data))
    print('failures',[r for r in data if not (r['correct'] and r['replay'])])
    return int(bool(errs or any(x['replay'] is False for x in rows) or not all(r['correct'] and r['replay'] for r in data)))
if __name__=='__main__':sys.exit(main())
