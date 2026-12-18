"""Authored diagnostic controls. Kept separate from all external scores."""
import sys,json,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from bilateral import Reader
from engine import Machine
from questions import ask
from dataclasses import asdict
target=Path(sys.argv[1])
reader=Reader()
def trial(m,q,**kw):
    raw=m.dump()
    old=ask(m,q,0,audit=True,**kw)
    d=old.details or {}
    z=reader.read(m,q,**kw)
    assert raw==m.dump()
    return dict(q=q,cut=kw.get('asof',m.clock),old=old.a,status=old.status,
        candidates=d.get('candidates',[])[:3],ordinary=z.reply.a,new_status=z.reply.status,
        meta=z.metrics,audit=hashlib.sha256(json.dumps(asdict(z.reply),sort_keys=True,default=str).encode()).hexdigest())
m=Machine();m.retain('Nell is a painter. Nell designed Moss.')
q='Which painter designed Moss?'
cut=m.clock
res={'before':trial(m,q)}
m.withdraw(2,'document')
res.update(withdraw_event=trial(m,q),historical=trial(m,q,asof=cut))
assert res['before']==res['historical']
assert res['withdraw_event']['new_status']=='clarify'
m.retain('Nell designed Moss.')
res['restore_event']=trial(m,q)
for name,text in [
    ('denial','Nell is a painter. Nell did not design Moss.'),
    ('ambiguous','Nell is a painter. Joy is a painter. She designed Moss.'),
    ('fresh','Nell is a painter.'),
    ('competing','Nell is a painter. Ari designed Moss.'),
    ('other','Nell is a painter. Nell designed Moss. It was near a tower.'),
    ('pronoun','Nell is a painter. She designed Moss.'),
    ('possible','Nell is a painter. Nell might have designed Moss.'),
    ('renamed','Tia is a painter. Tia designed Moss.')]:
    n=Machine();n.retain(text)
    res[name]=trial(n,q)
m=Machine();m.retain('Nell introduced Ava to Ben. Ari introduced Ben to Ava.')
for j,question in enumerate(('Who introduced Ava to Ben?','Who introduced Ben to Ava?')):
    res['direction'+str(j)]=trial(m,question,choices=['Nell','Ari'])
(target/'controls.json').write_text(json.dumps(res,indent=2,default=str))
for k,v in res.items():print(k,v['ordinary'],v['new_status'],v['meta']['sites'])
rows=[]
for pred in ['glorped','vexaled','skiffed','plenned','zarpled','florped','marked','painted']:
    for tail in ['Siri @ Tess.', 'During spring, Siri @ Tess.', 'Siri @ Tess in Oslo.', 'Siri @ Tess before Leon arrived.']:
        m=Machine()
        txt=f'Tara {pred} Alda. '+tail.replace('@',pred)
        m.retain(txt)
        lesson=f'Who {pred} Alda?'
        q=f'Who {pred} Tess?'
        z=reader.read(m,q)
        try:
            norm=reader.learn(m,lesson);method='distill'
        except ValueError:
            norm=reader.teach(m,lesson,'Tara',sites=[1]);method='explicit'
        learned=reader.read(m,q)
        assert learned.metrics['feedback']>0
        m.withdraw(1,'document')
        now=reader.read(m,q)
        assert not now.metrics['feedback']
        rows.append(dict(text=txt,lesson=lesson,target=q,expected='Siri',method=method,norm=norm,
             raw=z.metrics['neural'],slot_only=learned.metrics.get('slot_only'),adjusted=learned.metrics.get('learned_proposal'),
             before=z.reply.a,after=learned.reply.a,after_removal=now.reply.a,active_after_removal=now.metrics['feedback']))
(target/'transfer.json').write_text(json.dumps(rows,indent=2))
print('distill',sum(t['method']=='distill' for t in rows),'of',len(rows))
print({k:sum(t[k]==t['expected'] for t in rows) for k in ['raw','slot_only','adjusted','before','after','after_removal']})
