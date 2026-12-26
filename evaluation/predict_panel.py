"""Two optional first-response policies, scored only after the predictions are sealed."""
import json,sys,os,subprocess,tempfile,argparse
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import matched
from matched import ROOT,source,prepare,lines,save,encode,digest,actual

def reader_init(path):
    global Reader
    sys.path.insert(0,str(path))
    from cemm_sapiens import Sapiens
    Reader=Sapiens

def run(doc):
    m=Reader().read(doc['text'])
    items=[]
    from cemm_sapiens.proposals import propose,retrieve
    by_id={r.key:r for r in m.current.records}
    for i,q in doc['questions']:
        d=m.decide(q)
        row={'id':i,'decide':{'value':d.value,'status':d.status,'route':d.route}}
        for name,fn in [('predict',propose),('retrieve',retrieve)]:
            p=fn(m.current,q,d) if d.status=='unknown' else d
            if p.status=='tentative':
                assert not p.proof_hash and not p.proofs and p.route in ('ranked','retrieval')
                (k,a,b),=p.spans
                report=by_id[k]
                base=report.data['offset']
                assert p.evidence==(report.source,) and 0<=a-base<b-base<=len(report.data['text'])
                assert p.value==report.data['text'][a-base:b-base]
            row[name]=dict(value=p.value,status=p.status,route=p.route,spans=p.spans,
                           evidence=p.evidence,alternatives=p.alternatives if p.status=='tentative' else ())
        items.append(row)
    return items

def fingerprint(reader):
    return [matched.identity(reader,'candidate'),digest((reader/'cemm_sapiens/proposals/joint.npz').read_bytes())]

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--bundle',type=Path,default=ROOT.parent/'bundle')
    cli.add_argument('--alt',type=Path,default=ROOT.parent/'alternate/cemm-sapiens-1.1.0')
    cli.add_argument('--reader',type=Path,default=ROOT)
    cli.add_argument('--out',type=Path,default=ROOT/'results'/'matched')
    cli.add_argument('--input',type=Path)
    cli.add_argument('--jobs',type=int,default=4)
    args=cli.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    path=args.out/'proposals.jsonl'
    seal=args.out/'proposals.seal.json'
    if args.input:
        origin=args.reader.resolve()
        before=fingerprint(origin)
        with ProcessPoolExecutor(args.jobs,initializer=reader_init,initargs=(origin,)) as pool,path.open('w') as f:
            for batch in pool.map(run,lines(args.input)):
                for item in batch:print(encode(item),file=f)
        assert before==fingerprint(origin)
        save(seal,dict(reader=before,prompts=digest(args.input.read_bytes()),predictions=digest(path.read_bytes())))
        return
    records=source(args)
    with tempfile.TemporaryDirectory() as tmp:
        prompts=Path(tmp)/'prompts.jsonl'
        prompts.write_text(''.join(encode(p)+'\n' for p in prepare(records,False)))
        subprocess.run([sys.executable,'-B',__file__,'--reader',str(args.reader),'--input',str(prompts),'--jobs',str(args.jobs),'--out',str(args.out)],
              env={**os.environ,'PYTHONHASHSEED':'23','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'},check=True)
        sealed=json.loads(seal.read_bytes())
        assert sealed['prompts']==digest(prompts.read_bytes())
    assert sealed['predictions']==digest(path.read_bytes())
    sys.path.insert(0,str(args.bundle.resolve()/'U5'))
    from scoring import metric
    preds={r['id']:r for r in lines(path)}
    assert set(preds)==set(records)
    if (args.out/'candidate.jsonl').exists():
        for r in lines(args.out/'candidate.jsonl'):
            assert (r['answer'],r['status'])==(preds[r['id']]['decide']['value'],preds[r['id']]['decide']['status']),r['id']
    metrics={}
    for panel in ('mc_test','squad_test','audit'):
        ids=[k for k,v in records.items() if v.get('panel',v['split'])==panel]
        metrics[panel]={}
        for mode in ('decide','predict','retrieve'):
            rows=[preds[k][mode] for k in ids]
            scores=[metric(actual(r['value']),records[k]['refs']) for k,r in zip(ids,rows)]
            metrics[panel][mode]=dict(n=len(rows),answers=sum(r['value'] is not None for r in rows),
                 exact=sum(em for em,_ in scores),f1=round(100*sum(f1 for _,f1 in scores)/len(scores),4),
                 tentative=sum(r['status']=='tentative' for r in rows),
                 tentative_exact=sum(em for (em,_),r in zip(scores,rows) if r['status']=='tentative'),
                 oracle_at_5=sum(any(metric(actual(a),records[k]['refs'])[0] for a in
                                  (r.get('alternatives') or [r['value']])) for k,r in zip(ids,rows)))
        print(panel,metrics[panel])
    save(args.out/'policies.json',metrics)
if __name__=='__main__':main()
