"""Counterfactual review, substituting the previous forecast at every score-sensitive call site."""
from pathlib import Path
import sys,json,os
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
root,d,f=map(Path,sys.argv[1:])
sys.path.insert(0,str(root.resolve()))
from check_panels import rows,lock
assert lock(root)==json.loads((f/'lock.json').read_bytes())['n8']
import reconcile8
from bilateral import Reader
from scoring import metric
from engine import Machine
def old_scores(info):return info['estimates'][0],info['estimates'][5]
reconcile8.likelihood=old_scores
r=Reader()
def answers(m):return list(map(json.loads,(f/(m+'-sq.jsonl')).read_bytes().splitlines()))
total=run=gained=lost=wrong=0
with (f/'old-forecasts.jsonl').open('w') as out:
    for question,z in zip(rows(d,'sq'),answers('n8'),strict=True):
        assert question['id']==z['id']
        # Where the call produced no audit the replacement cannot affect control flow.
        if 'resolution8' not in z['meta']:
            total+=z['exact'];wrong+=z['status']=='guess' and not z['exact'];continue
        m=Machine();m.retain(question['text']);b=m.dump()
        a=r.read(m,question['q']);assert b==m.dump()
        guess=a.reply.a if a.reply.status=='guess' else ''
        hit=int(metric(guess,question['refs'])[0])
        print(json.dumps(dict(id=z['id'],forecast=hit,answer=guess,status=a.reply.status,final=z['exact'])),file=out)
        total+=hit;wrong+=bool(guess) and not hit;run+=1
        gained+=z['exact']>hit;lost+=z['exact']<hit
        if run%200==0:print(run,flush=True)
x=dict(replayed=run,old_correct=total,wrong=wrong,new_wins=gained,new_losses=lost)
print(x);(f/'old-forecasts.json').write_text(json.dumps(x))
