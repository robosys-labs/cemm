"""Small, authored mechanism checks. Each second story reverses the order of the first."""
import os,sys,json
from pathlib import Path
os.environ.update(OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false')
from check_panels import lock
F=Path('trial12')
m=sys.argv[1]
root=Path('N12')
sys.path.insert(0,str(root.resolve()))
from bilateral import Reader
from scoring import metric
from engine import Machine
assert lock(root)==(json.loads(Path('final10/lock.json').read_bytes())['reader']if m=='n10'else json.loads((F/'runtime.json').read_bytes()))
if m=='mini':
 from mini_ort import build
 predict=build(Path('comprehension'))
else:reader=Reader()
pairs=[
 ('Arun moved to Lisbon.','Arun moved to Oslo.','Where is Arun now?','Oslo','Lisbon'),
 ('Helen was in Madrid.','Helen was in Vienna.','Where was Helen originally?','Madrid','Vienna'),
 ('Victor moved to Cairo.','Victor moved to Dublin.','Where was Victor previously?','Cairo','Dublin'),
 ('The boat was blue.','The boat was yellow.','What color is the boat now?','yellow','blue'),
 ('The kite was orange.','The kite was white.','What color was the kite originally?','orange','white'),
 ('Iris gave the map to Oliver.','Oliver gave the map to Iris.','Who holds the map?','Iris','Oliver'),
 ('Alice handed the key to Oscar.','Oscar handed the key to Alice.','Who held the key previously?','Oscar','Alice'),
 ('Rita moved to Bristol. She moved to Lima.','Rita moved to Delhi. She moved to Naples.','Where is Rita now?','Naples','Lima'),
 ('In March, Flora moved to Prague.','In April, Flora moved to Toronto.','Where is Flora now?','Toronto','Toronto')]
out=[]
for i,(a,b,q,first,second)in enumerate(pairs):
 for j,ref in enumerate((first,second)):
  chapters=[b,a]if j else[a,b]
  text=' '.join(chapters)
  if m=='mini':
   ans,_=predict(text,q,None);path='span'
  elif m.endswith('short'):
   machine=Machine();machine.retain(text)
   z=reader.read(machine,q);ans=z.reply.a if z.reply.status=='guess'else None;path=z.metrics['path']
  else:
   with reader.library()as book:
    list(book.ingest_book('x',chapters))
    z=book.ask(q,scope='x');ans=z['answer'];path=z.get('route')
  out.append(dict(group=i+1,chapters=chapters,question=q,reference=ref,answer=ans,route=path,exact=metric(ans,[ref])[0]))
print(m,sum(x['exact'] for x in out),sum(x['exact']and y['exact']for x,y in zip(out[::2],out[1::2])))
(F/('temporal-'+m+'.json')).write_text(json.dumps(out,indent=1))
