"""Freeze open predictions using a label-free subprocess. Score the two readers on matching IDs."""
from pathlib import Path
import json, argparse,hashlib,sys,subprocess,collections,os,csv
from concurrent.futures import ProcessPoolExecutor
from statistics import mean
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def fingerprint():
    return hashlib.sha256(json.dumps([(p.name,sha(p)) for p in sorted((ROOT/'cemm_sapiens').glob('*.py'))]).encode()).hexdigest()
def read(path):return list(map(json.loads,path.open()))
def byid(items):return {x['id']:x for x in items}
def predict(d):
    from cemm_sapiens import Sapiens
    m=Sapiens()
    rows=[]
    try:
        m.read(d['story'])
    except Exception as e:
        return [dict(id=k,status='error',answer=None,error=repr(e)) for k,q in d['questions']]
    for k,q in d['questions']:
        try:
            a=m.decide(q)
            rows.append(dict(id=k,answer=a.value,status=a.status,evidence=a.evidence,plan=bool(a.program),
               expressions=a.program,candidate_count=len(a.alternatives),truncated=a.truncated,proof=a.proof_hash))
        except Exception as e:rows.append(dict(id=k,status='error',answer=None,error=repr(e)))
    return rows
def runner(args):
    file=args.out/'predictions.jsonl'
    prompts=args.out/'inputs.tmp'
    before=fingerprint()
    if args.step=='worker':
        with file.open('w') as out,ProcessPoolExecutor(args.workers) as pool:
            for rows in pool.map(predict,read(prompts)):
                for r in rows:print(json.dumps(r,ensure_ascii=False),file=out)
        assert before==fingerprint()
        (args.out/'seal.json').write_text(json.dumps(dict(prompts=sha(prompts),predictions=sha(file),engine=before),indent=2))
        return
    b=args.bundle.resolve()
    src=b/'lab'/('expanded.jsonl' if args.panel=='dev' else 'test.jsonl')
    args.out.mkdir(exist_ok=True,parents=True)
    grouped=collections.defaultdict(list)
    for x in read(src):
        if args.panel=='dev' and x['split']!='mc_dev':continue
        grouped[x['text']].append((x['id'],x['q']))
    if args.panel!='dev':assert sum(map(len,grouped.values()))==3575
    if args.step=='all':
        prompts.write_text(''.join(json.dumps(dict(story=t,questions=qs))+'\n' for t,qs in grouped.items()))
        subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'--step','worker','--workers',str(args.workers),'--out',str(args.out)],check=True)
        prompts.unlink()
    seal=json.load(open(args.out/'seal.json'))
    assert seal['predictions']==sha(file) and seal['engine']==before
    old=byid(read(b/'u5lab/pred.jsonl'))
    sys.path.insert(0,str(b/'U5'))
    from scoring import metric
    idx=byid(read(src))
    opts={}
    for j,raw in enumerate((b/'mc160'/('mc160.'+('dev' if args.panel=='dev' else 'test')+'.tsv')).read_text().splitlines()):
        row=raw.split('\t')
        for ix in range(4):
            k=('D' if args.panel=='dev' else 'T')+str(j*4+ix+1)
            opts[k]=row[4+ix*5:8+ix*5]
    # Options and keys enter only after the free-response file is sealed.
    from cemm_sapiens.decision import option_key
    data=read(file)
    assert {x['id'] for x in data}=={k for ts in grouped.values() for k,q in ts} and len(data)==sum(map(len,grouped.values()))
    groups=collections.defaultdict(list)
    for r in data:
        k=r['id']
        x=idx[k]
        a=r['answer']
        surface=('yes' if a else 'no') if isinstance(a,bool) else str(a) if a is not None else ''
        em,f1=metric(surface,x['refs'])
        r.update(em=int(em),f1=f1)
        if k in opts:
            lookup=[opt for opt in opts[k] if a is not None and option_key(a)==option_key(opt)]
            r['choice']=lookup[0] if len(lookup)==1 else None
            r['choice_hit']=int(r['choice'] in x['refs'])
            groups[x['kind']].append(r)
        groups[x['split']].append(r)
        if k in old and k[0]!='D':
            u=metric(old[k]['answer'],x['refs'])
            r['u5']=int(u[0])
            r['u5f1']=u[1]
            if x['cohort']:groups['previous_failures'].append(r)
    summary={}
    for name,items in groups.items():
        stats=dict(n=len(items),answered=sum(r['answer'] is not None for r in items),exact=sum(r['em'] for r in items),
            em=round(100*mean(r['em'] for r in items),3),f1=round(100*mean(r['f1'] for r in items),3),
            compiled=sum(r.get('plan',False) for r in items),statuses=collections.Counter(r['status'] for r in items))
        if all('choice' in r for r in items):
            stats.update(choices=sum(r['choice'] is not None for r in items),choice_hits=sum(r['choice_hit'] for r in items))
        if all('u5' in r for r in items):
            stats.update(u5_exact=sum(r['u5'] for r in items),u5_f1=round(100*mean(r['u5f1'] for r in items),3),
                gains=sum(r['em']>r['u5'] for r in items),losses=sum(r['em']<r['u5'] for r in items))
        summary[name]=stats
    (args.out/'scores.json').write_text(json.dumps(summary,indent=2))
    (args.out/'scored.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in data))
    print(json.dumps(summary,indent=1))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--bundle',type=Path,default=ROOT.parent/'bundle')
    p.add_argument('--panel',choices=['dev','test'],default='test')
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--step',default='all',choices=['worker','all','score'])
    p.add_argument('--out',type=Path,default=ROOT/'results'/'common')
    runner(p.parse_args())
