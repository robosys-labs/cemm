"""Diagnostic interventions. No change to model weights or default inference."""
from run11 import *
from collections import Counter
import integration10 as mod
compare=mod.compare
choose=mod.choose
def allow(branches,estimates,**kw):
 a=branches[0]
 if a.get('reach')in ('denied','hypothetical')and not kw['choices']and not kw['protected']:
  # Change eligibility only for the leading proposal. Leave validation, native
  # evidence, event scope and downstream restrictions untouched.
  branches=[dict(a,reach='clear'),*branches[1:]]
 return choose(branches,estimates,**kw)
def expand(*args,**kw):
 z=compare(*args,**kw)
 if z['decision']['action']=='frame':
  b=z['branches'][0];f=z['frame11']
  if b.get('live')and b.get('record')==f['record']:
   u,v=b['range']
   if u<=f['start']<f['end']<=v and args[1].text[u:v]==b['text']:
    f.update(start=u,end=v,value=b['text'])
 return z
def evaluate(task):
 kind,text,q=task
 mod.choose=allow if kind=='scope'else choose
 mod.compare=expand if kind=='extent'else compare
 x=infer((text,q,None,False))
 t=x['meta']
 return dict(answer=x['answer'],status=x['status'],path=t['path'],arbitration=t.get('arbitration'),decision=t.get('n10',{}).get('decision'),review=t.get('resolution8',{}).get('action'))
def main():
 check()
 with cf.ProcessPoolExecutor(4,initializer=init)as pool:
  out=[]
  for k in ['sq','extra']:
   rows=[]
   for r,x in zip(dataset(k),load(F/f'n11-{k}.jsonl'),strict=True):
    assert r['id']==x['id']
    t=x['meta'];h=t.get('n10')
    if not h:continue
    a=h['branches'][0]
    if h['decision']['action']=='frame':kind='extent'
    elif h['decision']['reason']=='incomplete or restricted port' and a.get('reach')in ('denied','hypothetical'):kind='scope'
    else:continue
    rows.append((kind,r,x,a))
   counts=Counter()
   for (kind,r,x,a),z in zip(rows,pool.map(evaluate,[(kind,r['text'],r['q'])for kind,r,x,a in rows],chunksize=6),strict=True):
    y=metric(z['answer'],r['refs'])[0];raw=metric(x['meta'].get('neural')or '',r['refs'])[0]
    counts[kind]+=1;counts[kind+'-changed']+=z['answer']!=x['answer']
    counts[kind+'-wins']+=y>x['exact'];counts[kind+'-losses']+=y<x['exact']
    counts[kind+'-rawLost']+=raw and not x['exact']
    counts[kind+'-restored']+=raw and not x['exact'] and y
    out.append(dict(panel=k,id=x['id'],test=kind,reach=a.get('reach'),before=x['answer'],after=z,rawCorrect=raw,was=x['exact'],now=y))
   print(k,counts,flush=True)
 (F/'interventions.json').write_text(json.dumps(out,indent=1))
if __name__=='__main__':main()
