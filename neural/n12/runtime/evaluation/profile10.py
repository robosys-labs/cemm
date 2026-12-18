"""Post-lock, inclusive stage timers. The capture reads the same source and question only."""
import sys,os,time,statistics,json,hashlib
from pathlib import Path
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
os.environ.update(OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1')
base=Path(__file__).resolve().parents[1]
src=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(src))
from engine import Machine,View
import activation,session,reading,derivation,continuity,nucleus.decoder
from nucleus import validation,competition
from observations import restricted
from questions import ask
from nucleus.atoms import Kind
from alignment import qwords
from scoring import metric
from time import perf_counter_ns,process_time_ns
timing=Counter()
counts=Counter()
flags=Counter()
seen=set()
def watch(obj,fn,title):
    orig=getattr(obj,fn)
    def timed(*a,**kw):
        t=perf_counter_ns()
        out=orig(*a,**kw)
        timing[title]+=perf_counter_ns()-t
        counts[title]+=1
        if title=='session':
            s=a[0]
            for owner,edges in s.index.items():
                for rel,x,y,ids in edges:
                    k=(owner,rel,x.site,x.l,x.r,y.site,y.l,y.r)
                    if k in seen:continue
                    seen.add(k)
                    flags['relations']+=1
                    if rel[0]=='kind' and not restricted(y):flags['type_rows']+=1
                    if rel[0]=='restriction':flags['restrictions']+=1
        if title=='plan' and out:
            flags['plan_'+out[0]]+=1
        if title=='description':
            s,q,goal,_=a
            for edges in s.index.values():
                for rel,x,y,ids in edges:
                    if rel[0]=='kind' and not restricted(y) and activation.heads(y.label)==goal:
                        flags['matching_full_type']+=1
                    if rel[0]=='restriction' and activation.heads(y.label)[-len(goal):]==goal:
                        flags['matching_restriction']+=1
        if title in ('composition','description') and out is not None:
            flags[title+'_returned']+=1
        if title=='replay':flags['entities_before_query']=len(a[0].a.rows.get(Kind.ENTITY,[]))
        return out
    setattr(obj,fn,timed)
for obj,fn,label in [(Machine,'retain','retain'),(View,'__init__','replay'),
 (reading,'cut_features','enumeration'),(reading,'domain','domain'),
 (reading,'compile_request','request'),(reading,'logits','base_logits'),
 (nucleus.decoder,'refine','shortlist'),(View,'rank','rank'),
 (session.Session,'__init__','session'),(reading,'_spans','spans'),(derivation,'calculate','composition'),
 (activation,'plan','plan'),(activation,'description','description'),
 (continuity.Context,'refine','context'),(competition.Competition,'compete','competition'),
 (reading,'binding','span_binding'),(derivation,'binding','compose_binding')]:
    watch(obj,fn,label)
if (src/'identities.py').exists():
    import identities
    watch(identities.ReadingGraph,'__init__','proposals')
    watch(identities,'local_role','local_role')
    watch(identities,'alias_description','alias')
def measure(row):
    timing.clear()
    counts.clear()
    flags.clear()
    seen.clear()
    t=perf_counter_ns()
    cpu=process_time_ns()
    m=Machine()
    m.retain(row['text'])
    a=ask(m,row['q'],0,audit=True)
    timing['total']=perf_counter_ns()-t
    timing['cpu']=process_time_ns()-cpu
    counts['cpu']=1
    counts['total']=1
    return (row['id'],a.a if a.status=='guess' else '',dict(timing),dict(counts),dict(flags))

if __name__=='__main__':
    folder=Path(sys.argv[2])
    p=folder/'fresh.jsonl'
    assert hashlib.sha256(p.read_bytes()).hexdigest()==json.loads((base/'evaluation/frozen10.json').read_text())[p.name]
    rows=list(map(json.loads,p.read_text().splitlines()))
    expected=list(map(json.loads,(folder/(sys.argv[3]+'.jsonl')).read_text().splitlines()[:len(rows)]))
    with ProcessPoolExecutor(5) as pool:
        results=list(pool.map(measure,rows,chunksize=4))
    assert all((x['id'],x['answer'])==y[:2] for x,y in zip(expected,results,strict=True))
    stages={}
    for k in sorted(set().union(*(set(r[2]) for r in results))):
        vals=sorted(r[2][k]/1e6 for r in results if k in r[2])
        stages[k]=dict(questions=len(vals),calls=sum(r[3].get(k,0) for r in results),
                       median_ms=round(statistics.median(vals),4),p95_ms=round(vals[int(.95*len(vals))],4),
                       mean_ms_per_question=round(sum(vals)/len(results),4))
    flags={k:dict(questions=sum(bool(r[4].get(k)) for r in results),total=sum(r[4].get(k,0) for r in results))
           for k in sorted(set().union(*(set(r[4]) for r in results)))}
    (base/'evidence10'/('profile_'+sys.argv[3]+'.json')).write_text(json.dumps(dict(stages=stages,flags=flags),indent=2))
    print(sys.argv[3],stages['total'],flags)

