"""Authored controls for explicit positive, negative and contested reviews."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine import Machine
from bilateral import Reader
from interpretation7 import Reviews
f=Path(sys.argv[1])
def read(t,q,bank=None,d='lab',past=False):
    m=Machine();m.retain(t);before=m.dump()
    z=Reader(domain=d,reviews=bank).read(m,q,asof=m.clock if past else None)
    assert before==m.dump()
    return z
def show(z):
    return dict(answer=z.reply.a,route=z.metrics['route'],status=z.reply.status,sites=z.metrics['sites'],
        audit=z.metrics['projection'].get('binding7'))
lesson='Nora found the keys. She hid them.'
prompt='What did Nora hide?'
z=read(lesson,prompt)
assert z.metrics['projection']['binding7']['outcome']=='uncertain'
bank=Reviews();bank.teach(z,'approved','lab',True)
p=f/'review-bank.json'
p.write_text(bank.dump())
assert all(x not in p.read_text() for x in ['Nora','keys','hid'])
out=[]
for name,verb,base,noun in [('Tina','packed','pack','books'),('Lena','washed','wash','cups'),('Alice','sold','sell','tickets'),('Dina','opened','open','boxes'),('Sara','collected','collect','coins'),('Mina','cleaned','clean','plates')]:
    t=f'{name} found the {noun}. She {verb} them.'
    q=f'What did {name} {base}?'
    bank=Reviews.load(p.read_text())
    before=show(read(t,q))
    after=read(t,q,bank)
    row=dict(t=t,q=q,gold=noun,before=before,after=show(after),other=show(read(t,q,bank,'book')),past=show(read(t,q,bank,past=True)))
    if after.metrics['route']=='meaning' and after.metrics['projection'].get('binding7'):
        bank.reject(after,'rejected','lab')
        row['conflict']=show(read(t,q,bank))
        bank.revoke('approved')
        row['rejected']=show(read(t,q,bank))
        bank.revoke('rejected')
    else:bank.revoke('approved')
    row['revoked']=show(read(t,q,bank))
    assert row['revoked']==row['past']==before
    assert row['other']['answer']==before['answer']
    print(name,before['route'],row['after']['route'],row['after']['answer'])
    out.append(row)
(f/'review.json').write_text(json.dumps(out,indent=1))
