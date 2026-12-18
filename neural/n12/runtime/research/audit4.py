"""Post-evaluation coverage audit. Never supplies data to the readers."""
import sys,json
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from check_panels import rows
from engine import Machine
from reading import live
from bilateral import time_filter
from story_events import translate,question
from meaning_bridge import request,qwords
d,f=map(Path,sys.argv[1:])
out={}
for k in ('sq','mc','race'):
    count=Counter();cases=[];ops=Counter()
    for row in rows(d,k):
        w=qwords(row['q']);count['questions']+=1
        if not w or w[0] not in ('why','who','where') or time_filter(row['q']):continue
        count['eligible']+=1
        req=question(w) or request(w)
        if not req:continue
        count['recognized']+=1
        m=Machine();m.retain(row['text'])
        groups=live(m.view(0),'local')
        if len(groups)!=1:continue
        tr=translate(next(iter(groups.values())))
        if tr:count['any_neural_event']+=1
        ops.update(z.operation for z in tr.values())
        count['proposals']+=len(tr)
        mentioned=req[1] if type(req[1])==str else req[1][1].get('item')
        overlap=any(mentioned in dict(z.arguments).values() for z in tr.values())
        if overlap:count['argument_match']+=1
        cases.append(dict(id=row['id'],mode=req[0],overlap=overlap,proposals=[z.record() for z in tr.values()]))
    print(k,count,ops)
    out[k]=dict(count=count,operations=ops,cases=cases)
(f/'coverage.json').write_text(json.dumps(out,indent=2))
