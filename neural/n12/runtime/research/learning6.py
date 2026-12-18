"""Authored controls. Distinguish learning a two-record paraphrase from a rewritten one-document span."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from bilateral import Reader
from engine import Machine
from lexeme6 import Lessons
from transfer_bank import TransferBank
def m(t):
    a=Machine();a.retain(t);return a
def probe(r,n,q,**kw):
    b=n.dump();z=r.read(n,q,**kw)
    assert b==n.dump()
    return dict(reply=z.reply.a,sites=z.metrics['sites'],route=z.metrics['route'],raw=z.metrics.get('neural'),
        gradient=z.metrics.get('learned_proposal'),rule=z.metrics.get('meaning',{}).get('reviewed'),portable=z.metrics.get('portable'))
out=[]
with TemporaryDirectory() as d:
    path=Path(d)/'bank.json'
    for a,b in [('mended','repaired'),('opened','unlocked'),('examined','inspected'),('fixed','repaired')]:
        for actor,role,item in [('Uma','pilot','chair'),('Nia','nurse','bag'),('Tara','baker','radio')]:
            demo=m(f'Iris {a} the gate. Iris {b} the gate.')
            c=Lessons()
            tag=c.review(demo,a,b,domain='studio')
            c.save(path);loaded=Lessons.load(path)
            target=m(f'{actor} is a {role}. {actor} {a} the {item}.')
            q=f'Which {role} {b} the {item}?'
            r=Reader(concepts=loaded,domain='studio')
            row=dict(kind='reviewed',q=q,text=[a,b],expected=actor,before=probe(Reader(),target,q),after=probe(r,target,q),
                historical=probe(r,target,q,asof=target.clock),different=probe(Reader(concepts=loaded,domain='club'),target,q))
            loaded.revoke(tag);loaded.save(path)
            row['revoked']=probe(Reader(concepts=Lessons.load(path),domain='studio'),target,q)
            assert all(not row[k]['rule'] for k in ('historical','different','revoked'))
            out.append(row)
            teacher=m(f'Iris is a pilot. Iris {a} the gate.')
            query=f'Which pilot {a} the gate?'
            reader=Reader();val=reader.learn_connection(teacher,query)
            bank=TransferBank();token=bank.export(reader,teacher,domain='studio')
            bank.save(path);fresh=TransferBank.load(path)
            target=m(f'Ada {a} the door. {actor} {a} the {item}.')
            q=f'Who {a} the {item}?'
            r=Reader(bank=fresh,domain='studio')
            row=dict(kind='gradient',q=q,expected=actor,norm=val,before=probe(Reader(),target,q),after=probe(r,target,q),
              historical=probe(r,target,q,asof=target.clock),different=probe(Reader(bank=fresh,domain='club'),target,q))
            fresh.revoke(token)
            row['revoked']=probe(r,target,q)
            assert all(not row[k]['portable'] for k in ('historical','different','revoked'))
            teacher.withdraw(1,'document')
            try:bank.export(reader,teacher,domain='studio')
            except ValueError:pass
            else:raise AssertionError('Missing premise remained active')
            out.append(row)
for kind in ('reviewed','gradient'):
    group=[x for x in out if x['kind']==kind]
    print(kind,len(group),{k:sum(x[k]['reply']==x['expected'] for x in group) for k in ['before','after','historical','different','revoked']},
        'applied',sum(bool(x['after']['rule'] or x['after']['portable']) for x in group))
Path(sys.argv[1],'learned.json').write_text(json.dumps(out,indent=1))
