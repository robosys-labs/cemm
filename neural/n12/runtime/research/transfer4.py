"""Independent journals and explicit review. These templated diagnostics never feed the panels."""
from pathlib import Path
import sys,json,hashlib,tempfile
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine import Machine
from transfer_bank import TransferBank
from bilateral import Reader
from dataclasses import asdict
f=Path(sys.argv[1])
def probe(reader,m,q,**kw):
    before=m.dump();result=reader.read(m,q,**kw)
    assert before==m.dump()
    return dict(answer=result.reply.a,status=result.reply.status,sites=result.metrics['sites'],
                portable=result.metrics.get('portable',[]),raw=result.metrics.get('neural'),proposal=result.metrics.get('learned_proposal'),
                route=result.metrics.get('route'),explanation=result.metrics.get('causal',{}).get('translation',[]))
def story(t):
    m=Machine();m.retain(t);return m
out=[]
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/'bank.json'
    for op in ['zorked','flinted','grepped','jasped','neemed','mipped','veemed','quipped']:
        for person,b,c,item in [('Tia','Uma','Ivo','ring'),('Hugo','Nia','Lea','torch'),('Gabe','Eva','Jan','scarf')]:
            bank=TransferBank()
            tag=bank.demonstrate(f'Alba {op} the hat to Diego.',domain='course',prior=('hat','owner','alba'),effect=('hat','owner','diego'))
            bank.save(path)
            assert not any(name in path.read_text() for name in ('Alba','Diego','hat"'))
            bank=TransferBank.load(path)
            reader=Reader(bank=bank,domain='course')
            m=story(f'{person} owned the {item}. {person} {op} the {item} to {b}. A bell rang. {b} gave the {item} to {c}.')
            q=f'Why could {b} give the {item} to {c}?'
            expect=f'{person} {op} the {item} to {b}'
            row=dict(kind='operation',target=q,expect=expect,initial=probe(Reader(),m,q),after=probe(reader,m,q),
                other=probe(Reader(bank=bank,domain='private'),m,q),old=probe(reader,m,q,asof=m.clock))
            test=Machine.load(m.dump());test.withdraw(1,'document')
            row['missing']=probe(reader,test,q)
            conflict=bank.demonstrate(f'Alba {op} the hat to Diego.',domain='course',prior=('hat','owner','alba'),effect=('hat','custodian','diego'))
            row['conflict']=probe(reader,m,q)
            bank.revoke(conflict);bank.revoke(tag);bank.save(path)
            row['revoked']=probe(Reader(bank=TransferBank.load(path),domain='course'),m,q)
            out.append(row)
        tutor=story(f'Ela White {op} Mina.')
        r=Reader()
        try:r.learn(tutor,f'Who {op} Mina?');method='native'
        except ValueError:r.teach(tutor,f'Who {op} Mina?','Ela White',sites=[1]);method='reviewed'
        bank=TransferBank();tag=bank.export(r,tutor,domain='course');bank.save(path)
        for text in [f'Tia Ford {op} Ivo.',f'Tia Ford {op} Ivo in Mayfair.',f'Nina Grey {op} Lev. Tia Ford {op} Ivo.']:
            fresh=TransferBank.load(path);reader=Reader(bank=fresh,domain='course')
            q=f'Who {op} Ivo?';m=story(text)
            row=dict(kind='role',method=method,target=q,expect='Tia Ford',initial=probe(Reader(),m,q),after=probe(reader,m,q),
                other=probe(Reader(bank=fresh,domain='private'),m,q),old=probe(reader,m,q,asof=m.clock))
            fresh.revoke(tag);row['revoked']=probe(reader,m,q)
            assert all(not row[k]['portable'] for k in ('other','revoked','old'))
            out.append(row)
for kind in ['operation','role']:
    rows=[x for x in out if x['kind']==kind]
    print(kind,len(rows),{k:sum(x[k]['answer']==x['expect'] for x in rows) for k in ['initial','after','other','revoked','old']})
    if kind=='operation':
        print('guesses without valid prerequisites',sum(x[k]['status']=='guess' for k in ('conflict','missing') for x in rows))
    else:print('portable applied',sum(bool(x['after']['portable']) for x in rows),'native',sum(x['method']=='native' for x in rows))
(f/'portable.json').write_text(json.dumps(out,indent=2))
