"""Backoff predictive distributions for observed fillers conditioned on opaque request cues."""
from collections import Counter,defaultdict
import json,math
class PortModel:
 def __init__(self):self.rows=defaultdict(Counter)
 def observe(self,keys,signature):
  for i,value in enumerate(signature):
   for k in ('',*keys):self.rows[i,k][value]+=1
 def forecast(self,keys,signature):
  predictions=[]
  for i,value in enumerate(signature):
   row=self.rows[i,''];p=(row.get(value,0)+1)/(row.total()+len(row)+1);base=p
   for k in keys:
    z=self.rows.get((i,k))
    if z:p=(z.get(value,0)+24*p)/(z.total()+24)
   predictions.extend([p,math.log(p/base)])
  return predictions
 def dump(self):return json.dumps([[i,k,r]for (i,k),r in sorted(self.rows.items())if r.total()>=14 or k==''],separators=(',',':'),sort_keys=True)
 @classmethod
 def load(cls,b):
  a=cls();a.rows.update({(i,k):Counter(z)for i,k,z in json.loads(b)})
  return a
