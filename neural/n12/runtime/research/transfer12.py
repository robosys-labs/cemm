"""Independent story learning controls. Neither labels nor questions enter ingestion."""
from run12 import *
from tempfile import TemporaryDirectory
from collections import Counter
examples=[('Leah','London'),('Hugo','Lima'),('Anna','Paris'),('James','Cairo'),('Alfred','Berlin'),('Cora','Tokyo')]
targets=[('Grace','Seoul'),('Omar','Dublin'),('Rita','Vienna'),('Ali','Athens'),('Maya','Lagos'),('Harry','Naples')]
verbs=['glided','sprinted','rushed','hurried','cycled','skated']
def teach(b,verb,samples,kind):
 for j,(person,place)in enumerate(examples[:samples]):
  other=examples[(j+1)%len(examples)][1]
  if kind=='duplicate':person,place=examples[0]
  dest=other if kind=='contradict'or kind=='mixed'and j%2 else place
  event=f'{person} {verb} to {place}.'
  if kind=='reported':event='Maria said that '+event
  text=f'{event} {person} was in {dest}.'
  b.ingest('source'+str(j),text,chapter=1,scope='document'+str(j))
def run():
 assert lock(R)==read(F/'runtime.json')
 out=[]
 with TemporaryDirectory()as d:
  for verb in verbs:
   for kind,n in [('natural',k)for k in (0,1,2,3,6)]+[(x,6)for x in ['duplicate','contradict','mixed','reported']]:
    root=Path(d)/(verb+kind+str(n)+'.db')
    with Reader().library(root)as b:teach(b,verb,n,kind)
    with Reader().library(root)as b:
     learned=b.rules()
     for i,(who,dest)in enumerate(targets):
      text=f'{who} {verb} to {dest}.'
      target='transfer'+str(i)
      b.ingest(target,text,chapter=1,scope=target)
      before=b.clock
      z=b.infer_state(who.casefold(),'location',scope=target)
      answer=z['answer']if z else None
      assert b.state(who.casefold(),'location',scope=target)['status']=='unknown'
      if z:
       y=b.ask(f'Where is {who} now?',scope=target)
       assert y['route']=='learned' and y['answer']==answer
      b.autonomous=False
      assert not b.infer_state(who.casefold(),'location',scope=target)
      b.autonomous=True
      assert before==b.clock
      out.append(dict(verb=verb,treatment=kind,n=n,document=text,target=dest,prediction=answer,correct=answer==dest,rule=(z or {}).get('rule')))
     if n==6 and kind=='natural':
      stamp=b.clock
      for i in range(4):b.withdraw('source'+str(i))
      assert not any(r['active']for r in b.rules()) and b.rules(asof=stamp)==learned
 summaries={}
 for r in out:
  a=summaries.setdefault(r['treatment']+'-'+str(r['n']),Counter())
  a['total']+=1;a['predicted']+=bool(r['prediction']);a['correct']+=r['correct']
 print(summaries,flush=True)
 (F/'learning.json').write_text(json.dumps(dict(summary=summaries,rows=out),indent=1))
if __name__=='__main__':run()
