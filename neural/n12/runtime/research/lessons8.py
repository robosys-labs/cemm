"""Calibrate proposals from the SQuAD training articles withheld from span training. No benchmark labels."""
import os,sys,json,hashlib,concurrent.futures as cf
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
from pathlib import Path
from check_panels import digest,lock
root,sq,d,f=map(Path,sys.argv[1:])
sys.path.insert(0,str(root.resolve()))
from bilateral import Reader
from engine import Machine
from scoring import metric
from alignment import qwords
reader=Reader()
def run(rec):
    text,q,refs,dev=rec
    m=Machine();m.retain(text);z=reader.read(m,q)
    a=z.metrics;b=a.get('neural') or ''
    if not b or not a.get('estimates'):return
    native=a['native_answer']
    return dict(meta=a,question=q,dev=dev,raw=int(metric(b,refs)[0]),native=int(metric(native,refs)[0]),same=native==b)
def key(t):return hashlib.sha256(''.join(c for c in t.casefold() if c.isalnum()).encode()).hexdigest()
if __name__=='__main__':
    assert digest(sq)=='3527663986b8295af4f7fcdff1ba1ff3f72d07d61a20f487cb238a6ef92fd955'
    held={key(r['text']) for r in map(json.loads,(d/'sq.jsonl').read_bytes().splitlines())}
    cases=[(p['context'],q['question'],[a['text'] for a in q['answers']],(k//31)%5==0)
        for k,a in enumerate(json.loads(sq.read_bytes())['data']) if k%31==0 for p in a['paragraphs'] if key(p['context']) not in held
        for q in p['qas'] if len(p['context'])<3000 and len(q['question'])<500]
    print(len(cases),'rows',flush=True)
    with cf.ProcessPoolExecutor(4) as pool,(f/'learning.jsonl').open('w') as out:
        for i,r in enumerate(pool.map(run,cases,chunksize=6)):
            if r:print(json.dumps(r),file=out)
            if i%400==0:print(i,flush=True)
    print('complete')
