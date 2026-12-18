"""Measure where the translation path stops on development passages. No question labels enter chart generation."""
import sys,json,collections,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from grounded5 import Chart,request,query,qwords,live
from engine import Machine
from scoring import metric
sq,d,f=map(Path,sys.argv[1:])
from n4_options import fingerprint
rows=[]
for i,article in enumerate(json.loads(sq.read_bytes())['data']):
    if i%31:continue
    for p in article['paragraphs']:
        for r in p['qas']:rows.append((p['context'],r['question'],[z['text'] for z in r['answers']]))
rows.extend((r['text'],r['q'],[r['options'][r['correct']]]) for r in map(json.loads,(d/'teach.jsonl').read_text().splitlines())
    if r['split'].endswith('.train') and int(fingerprint(r['text'])[:8],16)%10==0)
count=collections.Counter()
out=[];prior=None
for text,question,refs in rows:
    if prior!=text:
        m=Machine();m.retain(text);v=m.view(0)
        events=next(iter(live(v,'local').values()))
        c=Chart([(e['id'],e['raw']) for e in events]);prior=text
    w=qwords(question);r=request(w,c)
    count['total']+=1
    if not r:continue
    count['request']+=1;z=query(c,w,r,v)
    if z and len(z)==3:
        count['answer']+=1;count['correct']+=int(metric(z[0],refs)[0]);count['multi']+=len(z[1])>1
    out.append([question,refs,r,z[0] if z else None])
(f/'development.json').write_text(json.dumps(out))
print(count)
