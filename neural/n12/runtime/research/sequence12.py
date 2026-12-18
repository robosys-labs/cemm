"""One chapter ahead. Observe a chapter's labels only after all its forecasts."""
from run12 import *
import math,statistics,collections
from predictive9 import default
from semantic_math.autonomy12 import Adaptive
assert lock(R)==read(F/'runtime.json')
cold=Adaptive(default());live=Adaptive(default())
data=[];chapters=[]
def score(p,y):
 return [-math.log(p[y]),max(p,key=p.get)==y]
db=Path('data12/release.db');assert db.exists()
with Reader().library(db)as b:
 assert b.clock==61
 for i in range(1,62):
  rows=list(b.db.execute('SELECT verb,role,target FROM prediction12 JOIN records r ON r.id=rec WHERE tick=? ORDER BY rec,verb,role,target',(i,)))
  current=[]
  for op,role,y in rows:
   a=cold.distribution(op,role);s=live.distribution(op,role)
   current.append(dict(chapter=i,operator=op,role=role,target=y,base=score(a,y),adaptive=score(s,y)))
  if current:
   op,role,_=rows[0]
   if i in [1,5,10,20,40,61]:assert b.next_roles(op,role,scope='novel',asof=i-1)==live.distribution(op,role)
  for op,role,y in rows:live.update(op,role,y)
  data.extend(current)
  chapters.append(len(rows))
 def stats(rows):
  return dict(n=len(rows),**{key:dict(nll=statistics.mean(x[key][0]for x in rows),correct=sum(x[key][1]for x in rows))for key in ('base','adaptive')})
 result=dict(all=stats(data),later=stats([x for x in data if x['chapter']>30]),per_chapter=chapters)
 print(result)
 (F/'sequence.json').write_text(json.dumps(dict(summary=result,items=data),indent=1))
