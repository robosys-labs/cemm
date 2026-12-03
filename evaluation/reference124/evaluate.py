"""Default append() vs no references. No question text supplied to retrieval."""
import argparse, json, sys, tempfile, time, traceback
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT),str(ROOT/'evaluation')]
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode
import run_m119 as prior
CAT=HERE/'catalogue.json'

def grade(r,case):
    return [prior.query(r,r.inspect(),q,external=True) for q in case['questions']]

def run(task):
    arm,group,case=task;start=time.perf_counter()
    with tempfile.TemporaryDirectory() as t:
        db=Path(t)/'k.db';row={'arm':arm,'group':group,'id':case['id']}
        with Engine(db,diagnostics=False,reference_library=CAT if arm=='auto' else None) as e:
            r=ContinuousMeaning(e,situated=True,relational_composition=True,incremental=True,source_id='passage')
            if group=='original':
                report=r.inspect()
                for q in case['questions']:
                    a=r._ask_agreed(q['text'],report)
                    if a['status']=='unknown':r._ask_probable(q['text'],report,a)
            receipts=[];t0=time.perf_counter()
            for text in case['paragraphs']:
                result=r.append(text)
                if 'reference_learning' in result:receipts.append(result['reference_learning'])
            row['ingest_seconds']=time.perf_counter()-t0;row['reference_cycles']=receipts
            t0=time.perf_counter();row['questions']=grade(r,case);row['query_seconds']=time.perf_counter()-t0
            row['knowledge']=e.export_knowledge();row['source_preserved']=r.text==' '.join(case['paragraphs'])
            row['graphs']=sum(any(a['provider']=='native_graph' for a in u['alternatives']) for u in r.inspect()['units'])
            row['durable_entities']=len(e.w.entities);row['durable_events']=len(e.w.events)
        if arm=='auto':
            with Engine(db,diagnostics=False) as e:
                r=ContinuousMeaning(e,situated=True,relational_composition=True,incremental=True,source_id='passage')
                row['offline']={'questions':grade(r,case),'knowledge_equal':e.export_knowledge()==row['knowledge'],'source_preserved':r.text==' '.join(case['paragraphs'])}
        row['elapsed_seconds']=time.perf_counter()-start
        return row

def main():
    p=argparse.ArgumentParser();p.add_argument('--workers',type=int,default=3);p.add_argument('--resume',action='store_true');args=p.parse_args()
    cases=[(c,'original') for c in json.loads((ROOT/'evaluation/realistic91_manifest.json').read_text())]+[(c,'natural') for c in json.loads((ROOT/'evaluation/natural121_manifest.json').read_text())['cases']]+[(c,'new') for name in ['ginger_manifest.json','magi_manifest.json'] for data in [json.loads((HERE/name).read_text())] for c in (data if isinstance(data,list) else [data])]
    out=HERE/'results';out.mkdir(exist_ok=True);tasks=[(arm,g,c) for c,g in cases for arm in ('baseline','auto') if not (args.resume and (out/f'{arm}__{c["id"]}.json').exists())]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        fs={pool.submit(run,task):task for task in tasks}
        for f in as_completed(fs):
            a,g,c=fs[f]
            try:r=f.result()
            except Exception:r={'arm':a,'group':g,'id':c['id'],'error':traceback.format_exc()}
            (out/f'{a}__{c["id"]}.json').write_text(json.dumps(encode(r),indent=2,ensure_ascii=False));print(a,c['id'],Counter(q.get('frozen_grade') for q in r.get('questions',[])),r.get('error',''),flush=True)
    (out/'runtime_hashes.json').write_text(json.dumps(prior.runtime_hashes(),indent=2))
if __name__=='__main__':main()
