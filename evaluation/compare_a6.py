"""Compare the archived first exposures and bracket failures without changing scores."""
import csv,json
from pathlib import Path
from collections import Counter
root=Path(__file__).resolve().parents[1]/'results'/'1.5.0a6'
panels={'a4_development':('a4_original','a4_revised','a4_revised'),
    'ordinary_1':('first/original','first/revised','retest'),
    'ordinary_2':('second/original','second/revised','retest_second'),
    'literal':('original','revised','revised')}
def audit(data):
    counts=Counter()
    for i,r in enumerate(data['results']):
        d=r['decision']
        if r['grade']=='wrong':
            counts['wrong_replayed' if r['verified'] else 'wrong_unverified']+=1
        elif r['grade']=='pass':
            counts['correct_abstention' if r['key']=='?' else 'correct_answer']+=1
        else:
            if d['missing']==['no grounded construction']:category='no_construction'
            elif d['missing']==['source replay failed']:category='replay_rejected'
            elif d['missing']==['no supported binding']:
                category='no_binding'
                ops={c['operator'] for c in data['records'][i//4]['claims']}
                queries={g[2] for p in d['program'] for g in p if g[0] in ('event','frame')}
                if not queries:category+='_other'
                elif queries&ops:category+='_operator_present'
                else:category+='_operator_absent'
            elif d['missing']:category='unresolved_terms'
            else:category=d['status']
            counts[category]+=1
    return {'scores':data['summary'],'complete':data['complete'],'audit':counts,'units':data['coverage']}
all_runs={}
with (root/'comparison.csv').open('w',encoding='utf-8',newline='') as f:
    w=csv.writer(f)
    w.writerow(['panel','story','text','question','key']+[k+'_'+item for k in ['a4','at_evaluation','release']
        for item in ['grade','status','value','verified','missing']])
    for label,files in panels.items():
        runs=[json.loads((root/(x+'.json')).read_text()) for x in files]
        assert len({r['digest'] for r in runs})==1
        all_runs[label]=dict(zip(['a4','at_evaluation','release'],map(audit,runs)))
        for j,rows in enumerate(zip(*(d['results'] for d in runs),strict=True)):
            assert len({(r['story'],r['question'],r['key']) for r in rows})==1
            a=rows[0]
            w.writerow([label,a['story'],runs[0]['records'][j//4]['text'],a['question'],a['key']]+
                 [v for r in rows for v in (r['grade'],r['decision']['status'],r['decision']['value'],
                                            r['verified'],' | '.join(r['decision']['missing']))])
(root/'comparison.json').write_text(json.dumps(all_runs,indent=2))
for label,r in all_runs.items():print(label,r['at_evaluation']['audit'])
