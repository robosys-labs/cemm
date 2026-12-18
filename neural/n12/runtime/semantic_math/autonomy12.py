"""Reversible induction. Only observations following an event can supervise that event."""
from collections import defaultdict
import math,hashlib,json
DDL="""
CREATE TABLE IF NOT EXISTS prediction12(rec INTEGER REFERENCES records(id),verb TEXT,role TEXT,target TEXT,
 PRIMARY KEY(rec,verb,role,target));
CREATE TABLE IF NOT EXISTS lesson12(rec INTEGER REFERENCES records(id), witness INTEGER REFERENCES records(id),
 verb TEXT, subject TEXT, target TEXT, axis TEXT, sample TEXT, subject_id TEXT, object_id TEXT, outcome INTEGER,
 PRIMARY KEY(rec,witness,verb,subject,target,axis,sample,outcome));
CREATE INDEX IF NOT EXISTS rule12 ON lesson12(verb,axis);
"""
def learn(db,prior,rec,changes):
 # No answers, model outputs, or inferences from this learner enter proof generation.
 if not prior:return
 ref,event=prior
 if event.mode!='clear' or not event.arguments:return
 for entity,axis,value in changes:
  for a in event.arguments:
   if a.entity!=entity or a.basis!='observed' or not event.unique(a.role):continue
   for b in event.arguments:
    if not b.entity or b.entity==entity or b.basis!='observed'or not event.unique(b.role):continue
    # Repeated paraphrases of the same binding cast one vote.
    sample=hashlib.sha256(json.dumps([entity,b.entity]).encode()).hexdigest()
    db.execute('INSERT OR IGNORE INTO lesson12 VALUES(?,?,?,?,?,?,?,?,?,?)',
      (ref,rec,event.operator,a.role,b.role,axis,sample,entity,b.entity,int(value==b.entity)))

def unit(pos,neg):
 # A logistic output unit per sparse predicate / port conjunction. Refit from
 # visible sufficient statistics, with a zero-centred Gaussian prior.
 w=0.
 for _ in range(8):
  p=1/(1+math.exp(-w))
  step=(pos-(pos+neg)*p-.5*w)/(.5+(pos+neg)*p*(1-p))
  w+=step
  if abs(step)<1e-7:break
 return w,1/(1+math.exp(-w))
ROLES=('actor','patient','place','time','destination','origin','partner','property','recipient','quantity','relation','attribute','other')
class Adaptive:
 """A softmax layer over grammatical roles, initialized from the frozen transition bank."""
 def __init__(self,prior):
  self.prior=prior;self.shift=defaultdict(lambda:[0.0]*len(ROLES));self.seen=defaultdict(int);self.base={}
 def distribution(self,op,role):
  from .world9 import Step
  key=op,role
  if key not in self.base:
   s=Step(1,0,op,role,'','nominal')
   self.base[key]=[math.log(max(1e-10,self.prior.forecast('future',s,r)[0]))for r in ROLES]
  a=self.shift[role];b=self.shift[key]
  u=[math.exp(z+x+y)for z,x,y in zip(self.base[key],a,b)]
  total=sum(u)
  return {r:x/total for r,x in zip(ROLES,u)}
 def update(self,op,role,target):
  p=self.distribution(op,role)
  for key in [role,(op,role)]:
   self.seen[key]+=1;rate=.28/(1+self.seen[key]/40)**.5
   w=self.shift[key]
   for i,r in enumerate(ROLES):w[i]+=rate*(float(r==target)-p[r]-.025*w[i])
 def forecast(self,family,s,target):
  prob,n,lift=self.prior.forecast(family,s,target)
  if family!='future'or not prob or target not in ROLES:return prob,n,lift
  v=self.distribution(s.operator,s.role)[target]
  return v,n+self.seen[s.operator,s.role],lift+math.log(v/prob)
class Autonomous:
 def adapt(self,prior,scope='local',at=None,asof=None):
  self.visible(scope,at,asof)
  rev=self.clock if asof is None else asof
  key=(rev,scope,at,id(prior),self.autonomous)
  if getattr(self,'_revision12',None)==key:return self._adaptive12
  model=Adaptive(prior)
  if self.autonomous:
   sql="""SELECT l.verb,l.role,l.target FROM prediction12 l JOIN records r ON r.id=l.rec
    JOIN source s ON s.owner=r.owner WHERE s.born<=? AND (s.removed IS NULL OR s.removed>?)
    AND (s.scope!=? OR r.tick<=?) ORDER BY s.born,l.rec,l.verb,l.role,l.target"""
   for op,role,target in self.db.execute(sql,(rev,rev,scope,at if at is not None else 2**63-1)):model.update(op,role,target)
  self._revision12=key;self._adaptive12=model
  return model
 def rules(self,*,operator=None,axis=None,scope='local',at=None,asof=None):
  # Independent books share patterns, never their facts or names. Both sites
  # must be visible. AT restricts the target book, ASOF the entire journal.
  self.visible(scope,at,asof)
  rev=self.clock if asof is None else asof
  sql="""SELECT l.*,s.owner FROM lesson12 l JOIN records r ON l.witness=r.id
   JOIN source s ON s.owner=r.owner WHERE s.born<=? AND (s.removed IS NULL OR s.removed>?)"""
  args=[rev,rev]
  if at is not None:sql+=' AND (s.scope!=? OR r.tick<=?)';args+=[scope,at]
  if operator:sql+=' AND verb=?';args.append(operator)
  if axis:sql+=' AND axis=?';args.append(axis)
  groups=defaultdict(dict)
  for x in self.db.execute(sql+' ORDER BY l.rec,l.witness',args):
   group=groups[x['verb'],x['subject'],x['target'],x['axis']]
   # Contradicting repetitions conservatively count as negatives.
   if x['sample']not in group or not x['outcome']:group[x['sample']]=x
  out=[]
  for (verb,a,b,d),samples in groups.items():
   records=list(samples.values());ok=[x for x in records if x['outcome']]
   n=len(ok);m=len(records)-n;weight,p=unit(n,m)
   diverse=min(len({x[t] for x in ok})for t in ('owner','subject_id','object_id'))
   out.append(dict(operator=verb,subject=a,target=b,axis=d,positive=n,negative=m,weight=weight,probability=p,
    active=bool(diverse>=3 and p>=.70 and n>=4*m),evidence=[[r['rec'],r['witness']]for r in records]))
  return out
 def infer_state(self,entity,axis,**cut):
  if not self.autonomous:return
  known=self.state(entity,axis,**cut)
  if known['status']!='unknown':return
  rules=defaultdict(list)
  for r in self.rules(axis=axis,**cut):
   if r['active']:rules[r['operator']].append(r)
  if not rules:return
  options=[]
  for row in self.contexts(entity=entity,**cut):
   e=row['event']
   if not row['world'].factual or e.mode!='clear':continue
   for rule in rules[e.operator]:
    src=e.unique(rule['subject']);val=e.unique(rule['target'])
    if src and src.entity==entity and val:
     options.append(((row['tick'],row['seq'],e.index),val,row,rule))
  if not options:return
  stamp=max(t for t,*_ in options);live=[r for r in options if r[0]==stamp]
  if len({x.entity for _,x,*_ in live})!=1:return
  _,x,row,rule=live[0]
  return dict(answer=x.surface,status='predicted',route='learned',sources=self.support(row,row['event']),rule=rule)
