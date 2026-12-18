from induce9 import *
from port_english9 import signature,cues,PortModel,TOKEN,lemma,qwords
from english9 import render,split,bound
from bisect import bisect_left
import hashlib
def textkey(t):return hashlib.sha256(''.join(x for x in t.casefold()if x.isalnum()).encode()).hexdigest()
def acquire():
 fit={};counts=Counter();bags=[PortModel(),PortModel()]
 for i,article in enumerate(read2('squad_train.json')['data']):
  if i%31==0:continue
  for p in article['paragraphs']:fit[textkey(p['context'])]=p
 reserved={r['tid']for r in map(json.loads,(D/'tasks.jsonl').read_bytes().splitlines())}
 for i,(r,syntax)in enumerate(inputs()):
  k=r['tid']
  if k not in fit or r['valid'] or k in reserved:continue
  t=r['text'];p=fit[k]
  if p['context']!=t:continue
  counts['documents']+=1;quarter=int(k[:6],16)%4==0;counts['quarter_docs']+=quarter
  doc=render(restored(t,syntax),{i:a for i,(a,_)in enumerate(split(t),1)})
  ms=list(TOKEN.finditer(t));starts=[z.start()for z in ms]
  for z in p['qas']:
   if not z['answers']:continue
   a=z['answers'][0];answer=a['text'];q=z['question']
   begin=a['answer_start'];end=begin+len(answer)
   if t[begin:end]!=answer:continue
   x=bisect_left(starts,begin);y=bisect_left(starts,end)-1
   if x>y or y>=len(ms):continue
   h=bound(doc,ms,x,y)
   sig=signature(answer,h,set(qwords(q))&set(qwords(answer)))
   bags[0].observe(cues(q),sig);counts['targets']+=1
   if quarter:bags[1].observe(cues(q),sig);counts['quarter_targets']+=1
  if i%4000==0:print(i,counts,flush=True)
 for path,bank in zip([W/'ports9.json',D/'ports-quarter.json'],bags):path.write_text(bank.dump())
 print(counts);(D/'port_fit.json').write_text(json.dumps(counts))
def read2(path):return json.loads(Path(path).read_bytes())
if __name__=='__main__':acquire()
