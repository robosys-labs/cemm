"""Rebuild the comparison and material-unit audit from the two raw run files."""
from pathlib import Path
import json,csv,sys
from collections import Counter
p=Path(__file__).resolve().parents[1]/'results'/'1.5.0a6'
case='first' if '--first' in sys.argv else 'second' if '--second' in sys.argv else 'literal'
if case!='literal':p=p/case
last=3 if case=='literal' else 4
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
gold=json.loads(Path(__file__).with_name({'first':'important.json','second':'keyfinal.json','literal':'litkey.json'}[case]).read_text())
hits=Counter()
with (p/'retelling.csv').open('w',encoding='utf-8',newline='') as f:
    w=csv.writer(f)
    w.writerow(['title','story','salient','selected','hits','summary','replay','context_gaps','protagonist','qa_before','qa_after'])
    for j,(old,new,target) in enumerate(zip(a['records'],b['records'],gold,strict=True)):
        assert old['text']==new['text']
        report=new['summary']
        selected=[int(s[1:]) for s in report['records']]
        assert len(selected)<=2 and len(set(target))==2
        correct=len(set(target)&set(selected))
        def n(data):return sum(r['grade']=='pass' for r in data['results'][4*j:4*j+4])
        hits.update(dict(salient=correct,exact=correct==2,first_two=len(set(target)&{1,2}),
                        last_two=len(set(target)&{last-1,last}),first_last=len(set(target)&{1,last}),
                        verified=new['summary_verified'],direct=new['open']['verified'],
                        direct_before=old['open']['verified'],missing=bool(report['missing_context']),
                        identical=new['open']['value']==report['text'],
                        compressed=len(report['points'])<len(selected),
                        improved=n(b)>n(a),declined=n(b)<n(a),
                        unchanged=n(b)==n(a),full_and_both=n(b)==4 and correct==2))
        w.writerow([new['id'],new['text'],target,selected,correct,report['text'],new['summary_verified'],
                    report['missing_context'],report['protagonist'],n(a),n(b)])
print(dict(hits))
(p/'summary.json').write_text(json.dumps(dict(hits),indent=2))
