"""Authored name transfer challenge with independent predicates, review, and source withdrawals."""
from pathlib import Path
import sys,json
root,dest=map(Path,sys.argv[1:3])
sys.path.insert(0,str(root.resolve()))
from bilateral import Reader
from engine import Machine
rows=[]
for word in ['charted','drafted','sketched','glorped','zelted','traced']:
    for a,b,o,other in [('Ada Cole','Nia Day','Rio','Fen'),('Jan Oak','Mara Ross','Kema','Vest'),
                        ('Dora Lee Bell','Lou Ann Hill','Kyro','Bant'),('Gina May Mills','Jana Lou Paul','Edin','Reem')]:
        lesson=f'Who {word} {o}?'
        q=f'Who {word} {other}?'
        text=f'{a} {word} {o}. {b} {word} {other} in Oslo.'
        m=Machine();m.retain(text)
        r=Reader();pre=r.read(m,q)
        before=m.dump()
        try:r.learn(m,lesson);mode='native'
        except ValueError:
            try:r.teach(m,lesson,a,sites=[1]);mode='explicit'
            except ValueError:mode='unavailable'
        post=r.read(m,q)
        assert before==m.dump()
        m.withdraw(1,'document')
        after=r.read(m,q)
        assert not after.metrics['feedback']
        rows.append(dict(text=text,question=q,lesson=lesson,expected=b,teacher=mode,raw=pre.metrics['neural'],
            prior=pre.reply.a,slot=post.metrics.get('slot_only'),adjusted=post.metrics.get('learned_proposal'),
            answer=post.reply.a,after_withdrawal=after.reply.a,live=after.metrics['feedback']))
print(root,{k:sum(r[k]==r['expected'] for r in rows) for k in ['raw','prior','slot','adjusted','answer','after_withdrawal']})
print({k:sum(x['teacher']==k for x in rows) for k in ['native','explicit','unavailable']})
dest.write_text(json.dumps(rows,indent=2))
