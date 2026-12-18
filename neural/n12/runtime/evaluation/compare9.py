"""Paired block intervals. Always include nonanswers and unmapped items."""
from pathlib import Path
from collections import Counter, defaultdict
import numpy as np
import json,sys,hashlib
out=Path(sys.argv[1])
def rows(file):
    root=out.parent/'u7run' if file in ('inspect','prior7','mc500','blind') else out.parent/'u8run' if file in ('practice','practiceB','compare','bridge','order2','bridge2','final8') else out
    return list(map(json.loads,(root/(file+'.jsonl')).read_text(encoding='utf8').splitlines()))
def digest(v):return hashlib.sha256(v.encode()).hexdigest()
def summarize(items):
    n=len(items)
    g=Counter()
    for x in items:
        hit=x['exact']
        g.update([x['status'],'mode_'+str(x['mode'])])
        if x.get('basis'):
            g.update(activation=int(bool(x['basis'].get('activated'))),selected=int(bool(x['basis'].get('selected'))),
                     active_hit=int(bool(x['basis'].get('selected')) and hit))
        if x['operation']:
            g.update(computation=int(bool(x['answer'])),computed_hit=int(hit),computed_dual=int(hit and x['dual']),
                     computed_grounded=int(hit and x['grounded']),computed_abstain=int(not x['answer']))
            g.update([x['operation']+'_'+('correct' if hit else 'miss' if x['answer'] else 'pending')])
        g.update(span=int(x['candidate_form']),synthesized=int(x['constructed']),
                 synthesized_hit=int(x['constructed'] and hit),learned=int(x['learned']),exact=hit,available=x['available'],f1=x['f1'],incomplete=x['incomplete'],
            multiple=int(len(x['sites'])>1),multiple_hit=int(len(x['sites'])>1 and hit),
            dual=x['dual'],dual_hit=x['dual'] and hit,evidence_hit=x['grounded'] and hit,
            eligible_questions=int(x['eligible']>0),conditional_hit=hit and x['conditional'],
            attempts=int(x['choice']>=0),correct=x['correct'],hyp=x['hyp'],rawhit=x['rawhit'],
            nonliteral=int(not x['contiguous']),released_miss=int(bool(x['answer']) and not hit),
            seconds=x['sec'],suspended_hit=x.get('suspended_hit',False))
        g.update(['match' if hit else 'nonliteral_miss' if not x['contiguous'] else
                  'selection_miss' if x['available'] else 'coverage_miss'])
    g.update(n=n,median_ms=round(float(np.median([x['sec'] for x in items]))*1000,3))
    g['f1']=round(g['f1']*100/n,4)
    g['seconds']=round(g['seconds'],1)
    return dict(g)

def paired(triples):
    blocks=defaultdict(lambda:np.zeros(4))
    gain=[]
    loss=[]
    for r,a,b in triples:
        assert r['id']==a['id']==b['id']
        blocks[r['text']]+=[1,int(b['exact'])-int(a['exact']),b['f1']-a['f1'],int(b['available'])-int(a['available'])]
        if b['exact'] and not a['exact']:gain.append(r['id'])
        if a['exact'] and not b['exact']:loss.append(r['id'])
    m=np.array(list(blocks.values()))
    rng=np.random.default_rng(87713)
    sims=[]
    for _ in range(50):
        p=m[rng.integers(len(m),size=(100,len(m)))].sum(axis=1)
        sims.extend(100*p[:,1:]/p[:,:1])
    return dict(u8=summarize([a for r,a,b in triples]),u9=summarize([b for r,a,b in triples]),
                gains=len(gain),losses=len(loss),blocks=len(m),
                delta=(100*m.sum(axis=0)[1:]/len(triples)).round(4).tolist(),
                interval=np.percentile(sims,[2.5,97.5],axis=0).T.round(4).tolist(),
                gained_ids=gain,lost_ids=loss)
def compact(x):
    return {**{k:v for k,v in x.items() if k not in ('answer','raw','explanation','sec')},
            'answer_hash':digest(x['answer']) if x['answer'] else None,
            'links':[[s['spans'],s['support']] for s in x['explanation']]}
def compare(old,new,sets,export=None):
    src=sum((rows(k) for k in sets),[])
    a,b=rows(old),rows(new)
    if new=='u9':a+=rows('u8')
    assert len(b)==len(src) and len(a)>=len(b)
    parts=defaultdict(list)
    for i,r in enumerate(src):
        triple=r,a[i],b[i]
        parts[r['split']].append(triple)
        if len(src)==1090 or i>=7631:parts['reserved'].append(triple)
        elif i<5251:parts['original'].append(triple)
        if len(src)==1090:continue
        if i>=7631:continue
        if i>=6631:parts['dev1000'].append(triple)
        elif i>=5531:parts['dev1100'].append(triple)
        if r.get('kind')=='multiple':parts[r['split']+'_multi'].append(triple)
    report={k:paired(v) for k,v in parts.items()}
    for k,d in report.items():
        print(k,*[(x['exact'],round(x['f1'],2),x['available'],x['dual_hit'],x['evidence_hit'],x['correct']) for x in (d['u8'],d['u9'])],d['interval'][0])
    if export:
        with (export/'receipts.jsonl').open('w',encoding='utf8') as f:
            for r,x,y in zip(src,a,b,strict=True):
                print(json.dumps(dict(id=r['id'],block=digest(r['text']),u8=compact(x),u9=compact(y)),separators=(',',':')),file=f)
        (export/'results.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    return report
if __name__=='__main__':
    sets=['inspect','prior7','mc500','blind','practice','practiceB','compare','bridge']
    compare('final8','u9',sets+['order2','bridge2','pairs','links'],Path('evidence'))
    for k in ('no-analogies','no-activation','no-mentions','no-descriptions'):
        temp=out/'matched.jsonl'
        temp.write_text(''.join(json.dumps(x)+'\n' for x in rows('u9')[7631:]))
        report=compare(k,'matched',['pairs','links'])
        for g in report.values():g['disabled']=g.pop('u8')
        Path('evidence',k+'.json').write_text(json.dumps(report,indent=2))
