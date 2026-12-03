"""Serial descriptive identity microprobe, not a throughput benchmark."""
import json,statistics,time,sys
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
cases=[('simple','A child has a box. The box is blue.',['Is the box blue?','Does the child have a box?']),('described','A child has a cup of water. The cup is blue.',['Does the child have a cup of water?','Is the cup blue?']),('two_owners','A child has a cup of water. A machine has a cup of food. The cup of water is blue.',['Is the cup of water blue?',"Is the child's cup blue?"])]
rows=[]
for name,text,qs in cases:
    runs=[]
    for _ in range(3):
        with Engine(diagnostics=False) as e:
            r=ContinuousMeaning(e,situated=True,incremental=True);t=time.perf_counter();r.append(text);read=1000*(time.perf_counter()-t);t=time.perf_counter();answers=[r.converse(q) for q in qs];query=1000*(time.perf_counter()-t)
            runs.append({'read_ms':read,'query_ms':query,'statuses':[a['status'] for a in answers]})
    rows.append({'id':name,'runs':runs,'read_median_ms':statistics.median(r['read_ms'] for r in runs),'query_median_ms':statistics.median(r['query_ms'] for r in runs)})
open(sys.argv[1],'w').write(json.dumps(rows,indent=2)+'\n')
print([(r['id'],round(r['read_median_ms'],2),round(r['query_median_ms'],2),r['runs'][0]['statuses']) for r in rows],flush=True)
