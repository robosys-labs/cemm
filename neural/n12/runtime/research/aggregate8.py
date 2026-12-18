from pathlib import Path
import json,sys,numpy as np
from check_panels import rows
d,f=map(Path,sys.argv[1:])
def read(k):return json.loads((f/k).read_bytes())
def lines(k):return list(map(json.loads,(f/k).read_bytes().splitlines()))
summary=read('comparison.json')
models=['n2','n7','mini','n8','off']
out={};n=0
for m in models:
    p=out[m]={k:sum(s[m][k] for s in summary.values()) for k in ('correct','ordinary','wrong','attempts')}
    for endpoint in ['correct','ordinary']:
        p[endpoint+'_relative']=100*(p[endpoint]/out['n2'][endpoint]-1)
    if m=='off':continue
    t='mini_onnx' if m=='mini' else m
    a=read(t+'-speed.json')
    samples=lines(t+'-timing.jsonl')
    assert all(x[m]['timing_matches']==40 for x in summary.values())
    ms=[x['ms'] for x in samples]
    p.update(qps=120000/sum(ms),peak=max(x['peak'] for x in samples),p50=np.median(ms),p95=sorted(ms)[113],
        correct_per_second=1000*sum(x['correct'] for x in samples)/sum(ms))
rng=np.random.default_rng(771)
draws=np.zeros((10000,len(models)+1))
for k in ['sq','mc','race']:
    panel=rows(d,k)
    idx=np.unique([x['text'] for x in panel],return_inverse=True)[1]
    n+=len(panel)
    group=[np.bincount(idx)]
    for m in models:
        group.append(np.bincount(idx,weights=[x['exact' if k=='sq' else 'forced'] for x in lines(m+'-'+k+'.jsonl')]))
    counts=np.array(group).T
    for i in range(0,len(draws),100):draws[i:i+100]+=counts[rng.integers(len(counts),size=(100,len(counts)))].sum(1)
for j,m in enumerate(models,1):
    out[m]['accuracy']=100*out[m]['correct']/n
    out[m]['n8_difference_interval']=np.percentile(100*(draws[:,4]-draws[:,j])/draws[:,0],[2.5,97.5]).tolist()
    for k in ['won','lost']:out[m][k]=sum(s['vs_'+m][k] for s in summary.values()) if m!='n8' else 0
(f/'aggregate.json').write_text(json.dumps(out,indent=2))
print(out)
