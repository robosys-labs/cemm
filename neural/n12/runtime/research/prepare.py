import sys,json,hashlib,collections,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from neuro_features import encode_text,TOKEN,lex
import numpy as np
src,data,dst=map(Path,sys.argv[1:4]);dst.mkdir(exist_ok=True)
assert hashlib.sha256(src.read_bytes()).hexdigest()=='3527663986b8295af4f7fcdff1ba1ff3f72d07d61a20f487cb238a6ef92fd955'
held={x['text'] for x in map(json.loads,open(data/'sq.jsonl'))}
articles=json.loads(src.read_bytes())['data']
cnt=collections.Counter()
def count(t):cnt.update(lex(m[0]) for m in TOKEN.finditer(t))
for a in articles:
    for p in a['paragraphs']:
        if p['context'] in held:continue
        count(p['context'])
        for q in p['qas']:count(q['question'])
vocab={t:i+2 for i,(t,n) in enumerate(cnt.most_common(30000)) if n>=6}
(dst/'vocab.json').write_text(json.dumps(vocab))
print('vocab',len(vocab),flush=True)
del cnt
meta=[];offset=0;skips=collections.Counter()
with (dst/'tokens.bin').open('wb') as f:
    def add(tokens):
        global offset
        np.asarray(tokens,dtype=np.int16).tofile(f)
        off=offset;offset+=len(tokens)
        return off
    for j,a in enumerate(articles):
        for p in a['paragraphs']:
            t=p['context']
            if t in held:skips['held']+=1;continue
            tok,rows=encode_text(t,vocab);pi=add(rows)
            for q in p['qas']:
                gold=q['answers'][0];l=gold['answer_start'];r=l+len(gold['text'])
                ix=[k for k,m in enumerate(tok) if m.start()<r and m.end()>l]
                _,qs=encode_text(q['question'],vocab)
                if not ix or not qs or len(ix)>36:skips['unaligned']+=1;continue
                left=max(0,min(ix[0]-140,len(rows)-320))
                size=min(len(rows)-left,320)
                qs=qs[:48];qi=add(qs)
                meta.append([pi+left,size,qi,len(qs),ix[0]-left,ix[-1]-left,int(j%31==0)])
        if j%80==0:print('article',j,len(meta),offset,flush=True)
np.save(dst/'index.npy',np.array(meta,np.int32))
print('done',len(meta),sum(x[-1] for x in meta),skips,flush=True)
