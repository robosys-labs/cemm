"""Run earlier readers on the new holdouts using the U5 review's first-response policies."""
import sys,hashlib,json,time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
profile,src,out=sys.argv[1:4]
sys.path.insert(0,str(Path(src).resolve()))
if profile=='ember':
    from ember_reading import EmberReader
elif profile=='150':
    from sparse112 import Learner
    reader=Learner([]).inquiries()
else:raise ValueError(profile)

def answer(inputs):
    story,q=inputs
    if profile=='ember':return str(EmberReader(story).answer_span(q)[0] or '')
    try:result=reader.document(story).answer(reader.commit(q))
    except KeyError:return None
    return str(result["value"] or next((h["suggestion"] for h in result.get("hypotheses",[])),"") or "")

if __name__=='__main__':
    from collections import Counter,defaultdict
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from scoring import metric
    sources=[]
    for name in ('pairs','links','mc500'):
        p=(Path(out) if name!='mc500' else Path(out).parent/'u7run')/(name+'.jsonl')
        assert hashlib.sha256(p.read_bytes()).hexdigest()==json.loads(Path(__file__).with_name('frozen9.json').read_text())[p.name]
        sources.extend(map(json.loads,p.read_text().splitlines()))
    groups=defaultdict(Counter)
    start=time.perf_counter()
    with ProcessPoolExecutor(3) as pool:
        for s,a in zip(sources,pool.map(answer,[(x['text'],x['q']) for x in sources],chunksize=5),strict=True):
            hit,f1=metric(a or '',s['refs'])
            g=groups[s['split']]
            g.update(exact=hit,n=1,errors=int(a is None),answered=int(bool(a)),f1=f1,
                     multi=int(s.get('kind')=='multiple' and hit))
    for g in groups.values():g['f1']=round(100*g['f1']/g['n'],4)
    report=dict(seconds=round(time.perf_counter()-start,2),results=groups,reader=profile)
    print(report)
    (Path('evidence')/(profile+('2' if len(sys.argv)>4 else '')+'.json')).write_text(json.dumps(report,indent=2),encoding='utf8')

