"""Acquire syntax from independent, unlabelled training text. Never parse the test panels with the teacher."""
from pathlib import Path
import os,sys,random,hashlib,json,time
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.modules['torch']=None
import numpy as np
from neuro_features import encode_text
from check_panels import rows,digest
d,sq,cache,out=map(Path,sys.argv[1:])
def key(t):return hashlib.sha256(''.join(c for c in t.casefold() if c.isalnum()).encode()).hexdigest()
exclude={key(x['text']) for k in ('sq','mc','race') for x in rows(d,k)}
import pyarrow.parquet as pq
stream={}
def add(t,q):
    h=key(t)
    if h not in exclude and len(t)<4000 and len(q)<500:
        stream.setdefault(h,[t,[]])[1].append(q)
for r in map(json.loads,(d/'teach.jsonl').read_text().splitlines()):
    if r['split'].endswith('.train'):add(r['text'],r['q'])
rng=random.Random(144)
for r in pq.read_table(d/'middle_train').to_pylist():
    if rng.random()<.20:add(r['article'],r['question'])
for j,a in enumerate(json.loads(sq.read_bytes())['data']):
    if j%31==0:continue
    for r in a['paragraphs']:
        if rng.random()>.30:continue
        for z in r['qas']:add(r['context'],z['question'])
import spacy
from spacy.tokens import Doc
nlp=spacy.load('en_core_web_sm',exclude=['ner','lemmatizer','attribute_ruler'])
vocab=json.loads((cache/'vocab.json').read_bytes())
print('syntax teacher',spacy.__version__,nlp.pipe_names,len(stream),flush=True)
def source():
    for h,(text,qs) in stream.items():
        for t in [text,*qs[:2]]:
            ms,x=encode_text(t,vocab)
            if not x:continue
            yield Doc(nlp.vocab,words=[m[0] for m in ms],spaces=[True]*len(ms)),(x,int(h[:8],16)%16==0)
start=time.time();tags={};deps={};offset=0;meta=[];lemmas={}
with (out/'graph.bin').open('wb') as f:
    for n,(doc,(x,dev)) in enumerate(nlp.pipe(source(),as_tuples=True,batch_size=32)):
        for s in doc.sents:
            if not 3<=len(s)<=90:continue
            arr=[]
            for t in s:
                head=t.head.i-s.start
                assert 0<=head<len(s)
                tag=tags.setdefault(t.tag_,len(tags)+1)
                dep=deps.setdefault(t.dep_,len(deps)+1)
                arr.append((*x[t.i],tag,dep,head))
            np.asarray(arr,np.int16).tofile(f)
            meta.append([offset,len(s),int(dev)]);offset+=len(s)
        if n%3000==0:print(n,len(meta),offset,round(time.time()-start,1),flush=True)
np.save(out/'syntax.npy',np.asarray(meta,dtype='i'))
(out/'schema.json').write_text(json.dumps(dict(tag=tags,dep=deps)))
print('syntax complete',len(meta),offset,round(time.time()-start,1))
