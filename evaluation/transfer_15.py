"""Evaluate the pre-written transfer panel. Run as a module or on another extracted build."""
from pathlib import Path
import sys
import hashlib
import json
import re
from dataclasses import asdict
from collections import Counter
PANEL=Path(__file__).with_name('transfer_15_panel.txt')
DIGEST='a17ce353b59afe2dad11d48df0cdbc97efd17dbf4d6573e705bf88c7fa590be0'
def normalize(x):
    if isinstance(x,bool):return 'yes' if x else 'no'
    if x is None or x=='?':return '?'
    return ' '.join(w for w in re.findall(r"[a-z0-9]+",str(x).lower()) if w not in ('a','the','an'))
def run(prose=False):
    from cemm_sapiens import Sapiens,__version__
    panel=PANEL.with_name('prose_15_panel.txt') if prose else PANEL
    digest='e424c62669ba23b6b4bd5d8748943ffa8f74ffc43fb2c7a1f025033f6d1659c9' if prose else DIGEST
    if hashlib.sha256(panel.read_bytes()).hexdigest()!=digest:
        raise ValueError('transfer panel changed')
    rows=[]
    for i,line in enumerate(panel.read_text().splitlines()):
        x,y=line.split('|')
        if i%5==0:
            domain,story=x,y
            c=Sapiens().read(story,source='story')
            continue
        d=c.decide(x)
        status=('unknown','unresolved') if y=='?' else ('contradicted',) if y=='no' else ('supported',)
        ok=normalize(d.value) in [normalize(a) for a in y.split('/')] and d.status in status
        rows.append(dict(id=i//5+1,group=domain,story=story,question=x,key=y,
                         grade='pass' if ok else 'miss' if d.value is None else 'wrong',
                         decision=asdict(d),verified=c.verify(x,d) if d.value is not None else None))
    assert len(rows)==(32 if prose else 64)
    return dict(version=__version__,panel_sha256=digest,summary=dict(Counter(r['grade'] for r in rows)),
                complete=sum(all(x['grade']=='pass' for x in rows[i:i+4]) for i in range(0,len(rows),4)),
                results=rows)
if __name__=='__main__':
    if len(sys.argv)>1:sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
    print(json.dumps(run("--prose" in sys.argv),indent=2,ensure_ascii=False))
