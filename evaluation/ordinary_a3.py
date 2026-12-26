"""Replay the frozen prose set; pass either extracted build as a directory."""
from pathlib import Path
import sys,json,hashlib
from collections import Counter
from dataclasses import asdict
if __package__:from .transfer_15 import normalize
else:from transfer_15 import normalize

def run(unseen=False,final=False):
    from cemm_sapiens import Sapiens,__version__
    path=Path(__file__).with_suffix('.txt')
    if unseen:path=path.with_name('unseen_a3.txt')
    if final:path=path.with_name('final_a3.txt')
    checksum=hashlib.sha256(path.read_bytes()).hexdigest()
    if checksum!=('41ee72f9dde12f9df83aae412dabfcaaf9bc17dc2ecd71575143367d67d98e7a' if final else '519a7a7bcf4ea5573d97fc2924c24c021939d4acc57544b677d2328de35f8ec8' if unseen else '7191b39226bb4c278390372c7642acdccc3b337a6e22ee02c6505e93dfe90583'):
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
            continue
        d=c.decide(field)
        verified=c.verify(field,d) if d.value is not None else None
        status=('unknown','unresolved') if key=='?' else ('contradicted',) if key=='no' else ('supported',)
        valid=d.status in status and normalize(d.value) in [normalize(y) for y in key.split('/')]
        passed=valid and (verified if key!='?' else d.value is None)
        rows.append(dict(story=story,question=field,key=key,decision=asdict(d),verified=verified,
                         grade='pass' if passed else 'miss' if d.value is None else 'wrong'))
    if len(rows)!=(48 if unseen or final else 64) or len(records)!=(12 if unseen or final else 16):raise ValueError('incomplete panel')
    return dict(version=__version__,digest=checksum,summary=dict(Counter(r['grade'] for r in rows)),
                complete=sum(all(q['grade']=='pass' for q in rows[i:i+4]) for i in range(0,len(rows),4)),
                records=records,results=rows)
if __name__=='__main__':
    sys.path.insert(0,str(Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()))
    print(json.dumps(run('--unseen' in sys.argv,'--final' in sys.argv),indent=2,ensure_ascii=False))
