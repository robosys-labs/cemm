"""Rebuild the comparison and material-unit audit from the two raw run files."""
from pathlib import Path
import json,csv,sys
from collections import Counter
p=Path(__file__).resolve().parents[1]/'results'/'1.5.0a4'
if '--first' in sys.argv:p=p/'first'
a,b=[json.loads((p/(k+'.json')).read_text()) for k in ('original','revised')]
if a['digest']!=b['digest']:raise ValueError('different question panels')
with (p/'paired.csv').open('w',encoding='utf-8',newline='') as f:
    w=csv.writer(f)
    w.writerow(['story','text','question','key']+[k+'_'+item for k in ['original','revised']
               for item in ['grade','status','value','verified']])
    for j,(x,y) in enumerate(zip(a['results'],b['results'],strict=True)):
        if (x['story'],x['question'],x['key'])!=(y['story'],y['question'],y['key']):
            raise ValueError('question or key changed')
        w.writerow([x['story'],a['records'][j//4]['text'],x['question'],x['key']]+
                   [v for r in [x,y] for v in (r['grade'],r['decision']['status'],r['decision']['value'],r['verified'])])
with (p/'units.csv').open('w',encoding='utf-8',newline='') as f:
    w=csv.writer(f)
    w.writerow(['story','channel','record','text','start','end','unit','status','reason','syntax','links'])
    def emit(story,channel,key,book):
        for u in book['units']:
            if book['text'][u['start']:u['end']]!=u['surface']:raise ValueError('offset mismatch')
            w.writerow([story,channel,key,book['text'],u['start'],u['end'],u['surface'],u['status'],
                        u.get('gap',''),json.dumps(u['syntax']),json.dumps(u['links'])])
    for r in b['records']:
        for key,book in r['accounts'].items():emit(r['id'],'text',key,book)
        for i,q in enumerate(x for x in b['results'] if x['story']==r['id']):
            emit(r['id'],'question',i+1,q['account'])
print(a['summary'],b['summary'])
print(Counter((x['grade'],y['grade']) for x,y in zip(a['results'],b['results'])))
print(b['coverage'])
