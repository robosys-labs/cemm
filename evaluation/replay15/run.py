from pathlib import Path
import json,re,sys
from dataclasses import asdict
from collections import Counter
from panel import cases
sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from cemm_sapiens import Sapiens
def norm(x):
    if isinstance(x,str):return ' '.join(w for w in re.findall(r"[a-z0-9]+",x.lower()) if w not in ('a','an','the'))
    return (type(x).__name__,x)
def grade(d,expected):
    acceptable=expected if isinstance(expected,list) else [expected]
    statuses=['unresolved','unknown'] if expected is None else ['contradicted'] if expected is False else ['supported']
    if d.status in statuses and norm(d.value) in map(norm,acceptable):return 'pass'
    return 'wrong' if d.value is not None else 'abstain'
def snapshot(c):
    v=c.current
    return dict(blocked=v.blocked,claims=[dict(uid=x.uid,op=x.op,roles={k:v.display(a) for k,a in x.roles},sign=x.sign,time=x.time,context=x.context,phase=x.phase) for x in v.claims],states=[asdict(x) for x in v.k.states])
def check(c,q,e):
    d=c.decide(q)
    return dict(question=q,expected=e,grade=grade(d,e),decision=asdict(d))
def save(path,data):
    Path(path).write_text(json.dumps(data,indent=2,ensure_ascii=False,default=str)+'\n')
if __name__=='__main__':
    rows=[]
    for i,s in enumerate(cases,1):
        c=Sapiens().read(s['story'],source='story')
        items=[check(c,q,e) for q,e in s['items']]
        print(i,s['group'],Counter(x['grade'] for x in items))
        for x in items:
            d=x['decision']
            if x['grade']!='pass':print(' ',x['question'],x['expected'],'=>',d['value'],d['status'],d['missing'],d['alternatives'])
        rows.append(dict(id=i,group=s['group'],story=s['story'],results=items,**snapshot(c)))
    print(Counter(x['grade'] for s in rows for x in s['results']))
    save('fresh.json',rows)
