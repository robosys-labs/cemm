"""Frozen development fit -> joint production API -> labels loaded last."""
import json,sys,hashlib
from pathlib import Path
from random import Random
from statistics import mean
from math import log
from fit import data,keys,fit
from nucleus.competition import frozen,maxima
from engine import Machine

def measure(orders,gold):
    s={}
    for model in ('scores','contrast'):
        answers=[getattr(r[0],model) for r in orders]
        winners=[maxima(x) for x in answers]
        correct=[int(g in w)/len(w) for g,w in zip(gold,winners)]
        stats=dict(credit=sum(correct),accuracy=mean(correct),unique=sum(x==1 for x in correct),ties=sum(len(t)>1 for t in winners))
        s[model]=stats
        for j,which in enumerate(['swap','blank','reverse','peer'],1):
            alt=[getattr(r[j],model) for r in orders]
            choices=[maxima(x) for x in alt]
            key=[i%4 for i in range(len(choices))] if j==4 else gold
            stats[which]=dict(credit=sum(int(g in w)/len(w) for g,w in zip(key,choices)),
                same_set=sum(a==b for a,b in zip(winners,choices)),
                unchanged=sum(all(abs(a-b)<1e-10 for a,b in zip(p,z)) for p,z in zip(answers,alt)))
        stats['log_loss']=mean(-log(p[y]) for p,y in zip(answers,gold))
        stats['brier']=mean(sum((v-(i==y))**2 for i,v in enumerate(p)) for p,y in zip(answers,gold))
        stats['high']=sum(max(p)>=.8 for p in answers)
        stats['wrong_high']=sum(max(p)>=.8 and y not in w for p,w,y in zip(answers,winners,gold))
    diff=[]
    for y,r in zip(gold,orders):
        old,new=r[0].top,maxima(r[0].contrast)
        diff.append(int(y in new)/len(new)-int(y in old)/len(old))
    stories=[mean(diff[i:i+4]) for i in range(0,len(diff),4)]
    rng=Random(321)
    draws=sorted(sum(rng.choices(stories,k=len(stories)))/len(stories) for _ in range(5000))
    suggested=[(y,r[0]) for y,r in zip(gold,orders) if r[0].offer is not None]
    s['conditional_offer']=dict(attempts=len(suggested),correct=sum(r.top==(y,) for y,r in suggested))
    s['consensus']=dict(attempts=sum(r[0].agreement for r in orders),correct=sum(
        r[0].agreement and r[0].top==(y,) for y,r in zip(gold,orders)))
    s['paired_story_bootstrap_95']=[draws[125],draws[4874]]
    return s

if __name__=='__main__':
    root=Path(sys.argv[1])
    model=fit(root)
    assert json.loads(json.dumps(model))==json.loads(Path('nucleus/order.json').read_text())
    test=list(data(root,'test'))
    predictions=[]
    for i,(name,text,q,options) in enumerate(test):
        if not i%4:
            m=Machine()
            m.retain(text)
            v=m.view(0)
        other=test[i-i%4+(i+1)%4][2]
        rev=' '.join(reversed(q.split()))
        predictions.append([v.choices(x,options) for x in (q,other,'',rev)])
    # Peer test is a separate stress test that uses labelled options, after freezing primary decisions.
    gold=keys(root,'test')
    for i,(name,text,q,opts) in enumerate(test):
        if not i%4:
            m=Machine()
            m.retain(text)
            v=m.view(0)
            peers=[test[j][3][gold[j]] for j in range(i,i+4)]
        predictions[i].append(v.choices(q,peers))
    stats=measure(predictions,gold)
    assert len(gold)==len(predictions)==240
    assert stats['scores']['credit']==177.25
    stats['data']={x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in root.glob('mc160.*')}
    Path('audit.json').write_text(json.dumps(stats,indent=2))
    Path('predictions.json').write_text(json.dumps([dict(id=i,correct=y,original=r[0].baseline,primary=r[0].scores,contrast=r[0].contrast,
        choice=r[0].top,swap=r[1].top,blank=r[2].top,peer=r[4].top) for i,(r,y) in enumerate(zip(predictions,gold))]))
    print(json.dumps(stats,indent=2))
