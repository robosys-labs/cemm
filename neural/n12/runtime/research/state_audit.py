"""Authored, separately scored state interventions, with no causal connective in the source."""
import sys,json,hashlib
from pathlib import Path
root,folder=map(Path,sys.argv[1:3])
sys.path.insert(0,str(root.resolve()))
from engine import Machine
from bilateral import Reader
from scoring import metric
from questions import ask
from dataclasses import asdict
out=[]
reader=Reader()
def trial(m,q,at=None):
    b=m.dump()
    z=reader.read(m,q,asof=at)
    assert m.dump()==b
    return dict(answer=z.reply.a,status=z.reply.status,metrics=z.metrics,
        hash=hashlib.sha256(json.dumps(asdict(z),sort_keys=True,default=str).encode()).hexdigest())
for a,b,c,item in [('Ava','Bea','Cal','violin'),('Uma','Tor','Rem','flute'),('Lea','Noa','Pia','badge'),
 ('Ana','Sia','Jan','tablet'),('Finn','Mira','Ella','ticket'),('Max','Ray','Jules','suitcase')]:
    for op in ['gave','handed']:
        for gap in ['A bell rang.','The lights flickered.']:
            text=f'{a} owned the {item}. {a} {op} the {item} to {b}. {gap} {b} gave the {item} to {c}.'
            m=Machine();m.retain(text)
            target=f'Why could {b} give the {item} to {c}?'
            probe=f'Who owns the {item} now?'
            at=m.clock
            expect=f'{a} {op} the {item} to {b}'
            z=trial(m,target);owner=trial(m,probe)
            old=ask(m,target,0,audit=True)
            view=m.view(0)
            cuts=[]
            for site in (1,2,3,4):
                fresh=Machine.load(m.dump())
                fresh.withdraw(site,'document')
                row=trial(fresh,target)
                prev=trial(fresh,target,at)
                cuts.append(dict(withdraw=site,answer=row['answer'],status=row['status'],sites=row['metrics']['sites'],
                    historical_match=prev['hash']==z['hash']))
            out.append(dict(text=text,q=target,expect=expect,recipient=c,current=probe,
                explanation=z,owner=owner,interventions=cuts,
                source=[dict(id=k,phase=d.phase,held=d.reasons,writes=d.writes) for k,d in view.decisions.items()],
                native=old.a,top=[(x.get('text'),x.get('support')) for x in (old.details or {}).get('candidates',[])[:3]],
                correct=metric(z['answer'],[expect])[0],state_correct=metric(owner['answer'],[c])[0]))
summary=dict(n=len(out),exact=sum(x['correct'] for x in out),owner=sum(x['state_correct'] for x in out),
    held=sum(z['status']!='guess' for x in out for z in x['interventions'] if z['withdraw']!=3),
    irrelevant_unchanged=sum(x['interventions'][2]['answer']==x['explanation']['answer'] for x in out),
    replay=sum(z['historical_match'] for x in out for z in x['interventions']))
print(root,summary)
(folder/(root.name.lower()+'-state.json')).write_text(json.dumps(dict(summary=summary,cases=out),indent=1))
