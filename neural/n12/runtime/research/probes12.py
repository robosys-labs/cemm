"""Predefined controlled worlds, always isolated. Each triple has one question and one target."""
from pathlib import Path
import sys,json,os,hashlib
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
root,mode=sys.argv[1:3];F=Path('trial12')
sys.path.insert(0,str(Path(root).resolve()))
from engine import Machine
from bilateral import Reader
from scoring import metric
from grounded5 import Chart
from decode11 import reconstruct
def probes():
 for actor,cities in [('Mira',['Paris','Lisbon','Vienna','Rome','Oslo']),('Tessa',['Madrid','Cairo','Dublin','Lagos','Lima']),('Peter',['Bristol','Malta','Prague','Abuja','Berlin'])]:
  for swap in (0,1):
   a,b,c,d,e=cities if not swap else cities[::-1]
   rows=[f'{actor} moved to {a}.',f'{actor} might move to {b}.',f'{actor} did not move to {c}.',f'{actor} will move to {d}.',f'Alex said that {actor} moved to {e}.']
   text=' '.join(rows[::-1]if swap else rows)
   for name,q,y in zip(['factual','hypothetical','denied','anticipated','reported'],[f'Where did {actor} move?',f'Where might {actor} move?',f'Where did {actor} not move?',f'Where will {actor} move?',f'According to Alex, where did {actor} move?'],[a,b,c,d,e]):
    yield name,text,q,y
 for name,t,q,y in [
 ('speaker','Owen said that Eva moved to York. Molly said that Eva moved to Leeds.','According to Molly, where did Eva move?','Leeds'),
 ('nested','Alex said that Maya might move to Rome. Alex said that Maya moved to Bern.','According to Alex, where might Maya move?','Rome'),
 ('qualified','Rose travelled to southern Italy.','Where did Rose travel?','southern Italy'),
 ('name','John F. Turner repaired the lock.','Who repaired the lock?','John F. Turner'),
 ('date','Rita arrived on December 12, 2024.','When did Rita arrive?','December 12, 2024'),
 ('condition','If it rains, Vera will move to Oslo. If it snows, Vera will move to York.','Where will Vera move if it snows?','York'),
 ('absence','Mina might move to Paris.','Where did Mina move?',None),
 ('absence','Joel said that Anne moved to Cairo.','Where did Anne move?',None),
 ('absence','Vera will move to Peru.','Where did Vera move?',None),
 ('absence','Tom did not move to Rome.','Where did Tom move?',None)]:yield name,t,q,y
if mode=='mini':
 from mini_ort import build
 predict=build(Path('comprehension'))
reader=Reader()
results=[]
for i,(kind,text,q,y) in enumerate(probes()):
 if mode=='mini':ans,_=predict(text,q,None);path='span'
 elif mode=='book':
  with reader.library()as lib:
   lib.ingest('entry',text,chapter=1)
   z=lib.ask(q);ans=z['answer'];path=z.get('route')
 else:
  m=Machine();m.retain(text)
  z=reader.read(m,q);ans=z.reply.a if z.reply.status=='guess'else None;path=z.metrics['path']
 ok=bool(metric(ans or '',[y])[0])if y else not ans
 results.append(dict(kind=kind,text=text,q=q,y=y,answer=ans,correct=ok,path=path))
 if root=='N11'and mode=='short'and (i==0 or i>=30):
  chart=Chart([(j+1,t)for j,t in enumerate([text])])
  print(text,[(k,w,c.tag[k],c.dep[k],c.head[k])for c in chart.clauses.values()for k,w in enumerate(c.w)])
  print([(e.operator,e.mode,[(a.role,a.entity)for a in e.arguments])for e in reconstruct(chart.clauses).events])
(F/(root+'-'+mode+'.json')).write_text(json.dumps(results,indent=1))
print(root,mode,sum(r['correct']for r in results),[r['answer']for r in results[:5]])
