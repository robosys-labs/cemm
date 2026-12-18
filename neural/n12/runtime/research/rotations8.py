"""Validate repeated outputs and summarize the fixed CPU workload by execution order."""
from pathlib import Path
import sys,json,statistics
f=Path(sys.argv[1])
def read(p):return list(map(json.loads,p.read_bytes().splitlines()))
orders=[f,f/'round-n8',f/'round-n7']
out={}
for m in ('n2','n7','n8','mini_onnx'):
    rounds=[]
    for d in orders:
        samples=read(d/(m+'-timing.jsonl'))
        if d==f:ref=samples
        assert len(samples)==120
        key=lambda x:(x['panel'],x['id'],x['correct'],x['output'],x['rank'])
        assert [key(x) for x in ref]==[key(x) for x in samples]
        sec=sum(x['ms'] for x in samples)/1000
        rounds.append(dict(qps=120/sec,seconds=sec,peak=max(x['peak'] for x in samples),cpu=sum(x['cpu_ms'] for x in samples)/120,
            hits=sum(x['correct'] for x in samples),p95=sorted(x['ms'] for x in samples)[113]))
    out[m]=dict(rounds=rounds,combined=360/sum(x['seconds'] for x in rounds),median=statistics.median(x['qps'] for x in rounds),
        peak=max(x['peak'] for x in rounds),correct=3*rounds[0]['hits']/sum(x['seconds'] for x in rounds))
    print(m,[round(x['qps'],2) for x in rounds],out[m]['combined'],out[m]['peak'])
(f/'rotations.json').write_text(json.dumps(out,indent=1))
