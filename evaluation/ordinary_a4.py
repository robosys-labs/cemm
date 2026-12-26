"""Replay the frozen prose set; pass either extracted build as a directory."""
from pathlib import Path
import sys,json,hashlib
from collections import Counter
from dataclasses import asdict
if __package__:from .transfer_15 import normalize
else:from transfer_15 import normalize

def run(final=False):
    from cemm_sapiens import Sapiens,__version__
    path=Path(__file__).with_suffix('.txt')
    if final:path=path.with_name('final_a4.txt')
    checksum=hashlib.sha256(path.read_bytes()).hexdigest()
    expected='2c151ae4ad68ab5f8c9773716af8c250cd4e0b54af15692a11fb4ae87c093338' if final else '9b85271af1c2427c6b9557ad97fd7d39920c8242014e00c837646505f20dc122'
    if checksum!=expected:
        raise ValueError('panel changed')
    rows=[]
    records=[]
    for i,line in enumerate(path.read_text(encoding='utf-8').splitlines()):
        field,key=line.split('|')
        if i%5==0:
            story=field
            c=Sapiens().read(key,source='book')
            v=c.current
            claims=[]
            for x in v.claims:
                claims.append({'uid':x.uid,'operator':x.op,'phase':x.phase,'sign':x.sign,
                        'roles':{k:v.display(y) for k,y in x.roles},
                        'confidence':x.confidence,'interpretation':x.interpretation,
                        'reverse':v.k.reconstruct(x.uid) if hasattr(v.k,'reconstruct') else None})
            records.append(dict(id=story,text=key,blocked=v.blocked,claims=claims))
            if hasattr(c,'account'):
                audit=c.account()['records']
                records[-1]['accounts']=audit
                originals=''.join(key.split())
                covered=''.join(u['surface'] for r in audit.values() for u in r['units'])
                if originals!=covered:raise ValueError(('source loss',story))
                if {uid for r in audit.values() for uid in r['claims']}!={x.uid for x in v.claims}:
                    raise ValueError(('unregistered claim',story))
            continue
        d=c.decide(field)
        verified=c.verify(field,d) if d.value is not None else None
        status=('unknown','unresolved') if key=='?' else ('contradicted',) if key=='no' else ('supported',)
        valid=d.status in status and normalize(d.value) in [normalize(y) for y in key.split('/')]
        passed=valid and (verified if key!='?' else d.value is None)
        rows.append(dict(story=story,question=field,key=key,decision=asdict(d),verified=verified,
                         grade='pass' if passed else 'miss' if d.value is None else 'wrong'))
        if hasattr(c,'account'):
            from cemm_sapiens.accounting import query
            q=query(v,field,d)
            rows[-1]['account']=q
            if ''.join(field.split())!=''.join(u['surface'] for u in q['units']):
                raise ValueError(('question loss',field))
    if len(rows)!=64 or len(records)!=16:raise ValueError('incomplete panel')
    def counts(books):
        stats=Counter()
        for b in books:stats.update(b['counts'])
        return dict(counts=dict(stats),total=sum(stats.values()),records=len(books),
                    accounted=sum(b['accounted'] for b in books),
                    with_gaps=sum(not b['targets_complete'] for b in books),
                    damaged=sum(b.get('intact') is False for b in books))
    coverage=None
    if hasattr(c,'account'):
        claims=[x['reverse'] for r in records for x in r['claims']]
        coverage=dict(statements=counts([b for r in records for b in r['accounts'].values()]),
                      questions=counts([q['account'] for q in rows]),
                      claims=len(claims),intact=sum(x['bindings_intact'] for x in claims),
                      with_witness=sum(bool(x['witnesses']) for x in claims),
                      anchored=sum(x['complete'] for x in claims))
    return dict(version=__version__,digest=checksum,summary=dict(Counter(r['grade'] for r in rows)),
                complete=sum(all(q['grade']=='pass' for q in rows[i:i+4]) for i in range(0,len(rows),4)),
                coverage=coverage,records=records,results=rows)
if __name__=='__main__':
    sys.path.insert(0,str(Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()))
    print(json.dumps(run(final="--final" in sys.argv),indent=2,ensure_ascii=False))
