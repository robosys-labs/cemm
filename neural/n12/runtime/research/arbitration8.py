"""Identify the first externally observable disagreement without coaching the reader."""
from pathlib import Path
from check_panels import rows
import csv,json,sys
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scoring import metric
d,f=map(Path,sys.argv[1:])
def data(m):return list(map(json.loads,(f/(m+'-sq.jsonl')).read_bytes().splitlines()))
panel=rows(d,'sq')
summary={}
with (f/'arbitration.csv').open('w',encoding='utf-8-sig',newline='') as file:
    writer=csv.writer(file)
    writer.writerow(['Reader','ID','Decision','Status','Arbitration','Route','Review','Evidence IDs','Raw exact','Final exact','MiniLM exact','Tagged role failure'])
    for m in ['n7','n8']:
        x=Counter();lost=Counter();g=Counter();ok=Counter()
        for r,z,b in zip(panel,data(m),data('mini'),strict=True):
            assert z['id']==r['id']==b['id']
            a=z['meta'];p=a.get('neural') or ''
            net=metric(p,r['refs'])[0];x['raw']+=net
            if net and not z['exact']:
                lost[a['arbitration']]+=1
                x['held' if z['status']!='guess' else 'replaced']+=1
            if b['exact'] and not z['exact']:
                g['right span' if net else 'wrong span' if p else 'no raw span']+=1
            if z['exact'] and not net:ok[a['arbitration']]+=1
            if bool(net)!=bool(z['exact']):
                writer.writerow([m,z['id'],'lost' if net else 'recovered',z['status'],a['arbitration'],a['route'],
                    (a.get('review') or {}).get('decision'),a.get('sites'),int(net),int(z['exact']),int(b['exact']),a.get('projection',{}).get('failed7')])
        summary[m]=dict(count=x,lost=lost,mini_only=g,new=ok)
(f/'span-audit.json').write_text(json.dumps(summary,indent=1))
