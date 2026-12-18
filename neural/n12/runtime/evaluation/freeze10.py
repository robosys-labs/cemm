"""Freeze inputs before developing U10. No title, evidence label or answer is posted to the reader."""
from pathlib import Path
import sys,hashlib,random,json
import pyarrow.parquet as pq
old,prior,out=map(Path,sys.argv[1:])
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return map(json.loads,p.read_text(encoding='utf8').splitlines())
def save(name,rows):
    with (out/(name+'.jsonl')).open('x',encoding='utf8',newline='\n') as f:
        for r in rows:print(json.dumps(r),file=f)
manifest=json.loads((old/'frozen7.json').read_text())
for name,h in manifest.items():
    if (old/name).is_file():assert digest(old/name)==h
used=set()
seen=set()
for k in ('inspect','prior7','mc500','blind','fit7','mix7'):
    for r in load(old/(k+'.jsonl')):
        used.add(r['id'])
        seen.update(r['text'].split('\n\n'))
hp=pq.read_table(old/'hotpot.parquet').to_pylist()
titles={t for d in hp if d['id'] in used for t in d['supporting_facts']['title']}
for k in ('practice','practiceB','compare','bridge','order2','bridge2'):
    for r in load(prior/(k+'.jsonl')):
        used.add(r['id'])
        seen.update(r['text'].split('\n\n'))
titles.update(t for d in hp if d['id'] in used for t in d['supporting_facts']['title'])

for k in ('pairs','links'):
    for r in load(out.parent/'u9run'/(k+'.jsonl')):
        used.add(r['id'])
        seen.update(r['text'].split('\n\n'))
titles.update(t for d in hp if d['id'] in used for t in d['supporting_facts']['title'])
rng=random.Random(271889)
rng.shuffle(hp)
for name,kind,n in [('fresh',None,1400)]:
    rows=[]
    for r in hp:
        if r['id'] in used:continue
        facts=r['supporting_facts']
        names=set(facts['title'])
        if len(names)!=2 or names&titles:continue
        docs=[(t,p) for t,p in zip(r['context']['title'],r['context']['sentences']) if t in names]
        if len(docs)!=2:continue
        ps=[''.join(p) for t,p in docs]
        if any(p in seen for p in ps) or sum(map(len,ps))>3000:continue
        positions=[]
        for t,i in zip(facts['title'],facts['sent_id']):
            j=0 if docs[0][0]==t else 1
            p=docs[j][1]
            if i<0 or i>=len(p):positions.append([-1,-1]);continue
            a=j*(len(ps[0])+2)+len(''.join(p[:i]))
            positions.append([a,a+len(p[i])])
        rows.append(dict(id=r['id'],text='\n\n'.join(ps),q=r['question'],refs=[r['answer']],
                         split=name,kind=r['type'],cut=len(ps[0]),positions=positions))
        titles.update(names)
        seen.update(ps)
        if len(rows)==n:break
    print(name,len(rows))

    save(name,rows)
files=[old/(k+'.jsonl') for k in ('inspect','prior7','mc500','blind','fit7','mix7')]+[
       prior/(k+'.jsonl') for k in ('compare','bridge','practice','practiceB','order2','bridge2')]+[old/'hotpot.parquet',out.parent/'u9run/pairs.jsonl',out.parent/'u9run/links.jsonl',out/'fresh.jsonl']
m={p.name:digest(p) for p in files}
(out/'frozen10.json').write_text(json.dumps(m,indent=2),encoding='utf8',newline='\n')
assert {k:v for k,v in m.items() if k!='fresh.jsonl'}==json.loads(Path(__file__).with_name('frozen9.json').read_text())

