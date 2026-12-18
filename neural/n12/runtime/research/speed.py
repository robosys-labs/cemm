"""Matched one-thread, one-request CPU comparison. No passage cache across questions."""
import os,sys,time,json,hashlib,random,psutil,re,statistics
from pathlib import Path
os.environ.update(OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false',HF_HUB_OFFLINE='1')
mode=sys.argv[1]
base,data,dest=map(Path,sys.argv[2:5])
sys.path.insert(0,str(base.resolve().parent if mode=='qwen' else base.resolve()))
sys.path.insert(1,str(Path(__file__).resolve().parents[1]))
from scoring import metric
samples={}
from check_panels import rows as panel_rows
import subprocess
for k in ('sq','mc','race'):
    if k=='race':
        payload=subprocess.check_output([sys.executable,'-B','-c',
            "import sys,json,pathlib;sys.path.insert(0,sys.argv[1]);from check_panels import rows;print(json.dumps(rows(pathlib.Path(sys.argv[2]),'race')))",
            str(Path(__file__).resolve().parent),str(data)])
        rows=json.loads(payload)
        del payload
    else:rows=panel_rows(data,k)
    pool=list(range(len(rows)))
    random.Random(30261).shuffle(pool)
    seen=set();s=[]
    for i in pool:
        if rows[i]['text'] not in seen:s.append(rows[i]);seen.add(rows[i]['text'])
    samples[k]=s
count=int(sys.argv[5])
proc=psutil.Process()
def peak():return round(proc.memory_info().peak_wset/1048576,2)
t0=time.perf_counter()
if mode=='qwen':
    from llama_cpp import Llama
    llm=Llama(model_path=str(base),n_ctx=2048,n_batch=512,n_threads=1,n_threads_batch=1,n_gpu_layers=0,verbose=False,seed=314)
    def predict(text,q,options):
        if options:
            rule='Answer the question from the passage. Output only the letter A, B, C, or D.'
            q+='\n'+'\n'.join(chr(65+k)+'. '+o for k,o in enumerate(options))
        else:rule='Answer the question using the shortest exact span copied from the passage. Output only that span.'
        prompt='<|im_start|>system\n'+rule+'<|im_end|>\n<|im_start|>user\nPassage:\n'+text+'\nQuestion: '+q+'<|im_end|>\n<|im_start|>assistant\n'
        ids=llm.tokenize(prompt.encode(),add_bos=False,special=True)
        llm.reset()
        out=llm(ids,max_tokens=5 if options else 30,temperature=0,stop=['\n','<|im_end|>','<|endoftext|>'])
        a=out['choices'][0]['text'].strip()
        if options:
            hit=re.match(r'^\s*[\(\[]?([ABCD])\b',a,re.I)
            j=ord(hit[1].upper())-65 if hit else options.index(a) if a in options else -1
        else:j=-1
        return a,j
elif mode in ('mini','mini_onnx'):
    if mode=='mini':from mini_cpu import build
    else:from mini_ort import build
    predict=build(base)
else:
    from engine import Machine
    from questions import ask
    if mode not in ('u10','u10_ordinary'):
        from bilateral import Reader
        reader=Reader()
    def predict(text,q,options):
        m=Machine();m.retain(text)
        if mode in ('u10','u10_ordinary'):
            if options:
                if mode=='u10_ordinary':
                    a=ask(m,q,0,choices=options,audit=True)
                    j=next((j for j,y in enumerate(options) if a.a in [y,'My best guess is '+y+'.']),-1)
                    return a.a,j
                order=m.view(0).choices(q,options)
                return '',max(range(len(options)),key=lambda i:order.scores[i])
            r=ask(m,q,0,audit=True)
            return r.a if r.status=='guess' else '',-1
        z=reader.read(m,q,choices=options)
        if options and z.rank<0:
            order=m.view(0).choices(q,options)
            z.rank=max(range(len(options)),key=lambda j:order.scores[j])
        return z.reply.a if z.reply.status=='guess' else '',z.rank
def run(r):return predict(r['text'],r['q'],r.get('options'))
for s in samples.values():run(s[-1])
load=time.perf_counter()-t0
print(mode,'initialization and two warmups',round(load,2),'peak',peak(),flush=True)
summary=dict(load=load,n=count)
with (dest/(mode+'-timing.jsonl')).open('w') as f:
    for k,s in samples.items():
        rows=[]
        for i,r in enumerate(s[:count]):
            cpu=time.process_time()
            t=time.perf_counter()
            a,j=run(r)
            ms=1000*(time.perf_counter()-t)
            ct=1000*(time.process_time()-cpu)
            ok=(j==r['correct']) if k!='sq' else metric(a,r['refs'])[0]
            y=dict(id=r['id'],panel=k,ms=round(ms,4),cpu_ms=round(ct,4),output=a,rank=j,correct=bool(ok),peak=peak())
            rows.append(y)
            print(json.dumps(y),file=f,flush=True)
            if i%10==0:print(k,i,round(ms,2),peak(),flush=True)
        times=sorted(x['ms'] for x in rows)
        n=len(rows);sec=sum(times)/1000
        hits=sum(x['correct'] for x in rows)
        summary[k]=dict(median=statistics.median(times),p95=times[int(.95*n+.9999)-1],mean=statistics.mean(times),
            qps=n/sec,correct_per_sec=hits/sec,seconds=sec,correct=hits,peak=peak(),cpu=sum(x['cpu_ms'] for x in rows)/n)
        print(k,summary[k],flush=True)
(dest/(mode+'-speed.json')).write_text(json.dumps(summary,indent=2))
