"""Unedited inputs shared with U9, with labels kept outside inference."""
from pathlib import Path
import sys,json,hashlib
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base))
from debug_nucleus import capture,render

if __name__=='__main__':
    cases=json.loads((base/'evaluation/debug_cases.json').read_text())
    old=json.loads((base/'evidence/nucleus_traces.json').read_text())
    diagnoses=json.loads((base/'evaluation/diagnoses.json').read_text(encoding='utf-8-sig'))
    data=[]
    for j,(x,before) in enumerate(zip(cases,old,strict=True)):
        if x['id']=='locked':continue
        current=capture(x['text'],x['question'],x['expected'],limit=100)
        assert current['source']==before['source'] and current['question']==before['question']
        current.update(id=x['id'],title=x['title'],before=before,group='Authored control' if j==1 or j>=11 else 'Inspected external case')
        print(x['title'],before['answer'],'->',current['answer'],current['rank'],current['omitted'],flush=True)
        assert all(c['restored'] for c in current['cuts'])
        data.append(current)
    (base/'evidence10/traces.json').write_text(json.dumps(data,separators=(',',':'),allow_nan=False),encoding='utf8')
    (base/'TRACES.html').write_text(render(data),encoding='utf8')

