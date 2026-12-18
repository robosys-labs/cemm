"""The English adapter maps chapters into the same occurrences as short passages."""
from narrative10 import Library as Base,segments,names,TOKEN,Chart,qwords
from english9 import steps
from decode11 import extract,effects,read_request,state_query,Situation
from lex11 import bare,terms
import re
from semantic_math.archive11 import Archive

def batches(text):
 batch=[];size=0
 for n,(a,t)in enumerate(segments(text),1):
  l=len(TOKEN.findall(t))
  if batch and (len(batch)>=36 or size+l>940):
   yield batch;batch=[];size=0
  batch.append((n,a,t));size+=l
 if batch:yield batch
TITLES={'mr','mrs','ms','dr','sir','miss','lady','lord','colonel','captain','professor'}
def claims(e,c,agents):
 for x in effects(e):
  i=next((k for k,t in enumerate(c.ms)if t.end()==x.value.end),None)
  if i is None:continue
  head=c.head[i];direct=head==e.index
  if c.dep[i]=='pobj'and head<len(c.w):
   direct=c.head[head]==e.index
  # These constraints apply at the role level, even when the dependency head
  # lies on an honorific or a different token within a compound.
  if x.field=='location':
   if x.value.entity.split()[0]in TITLES or x.entity.endswith("'s"):continue
   if e.operator=='leave' or c.dep[e.index]in ('advcl','relcl','pcomp'):continue
   if e.operator=='be'and (x.value.role!='place'or e.unique('actor').kind!='named'):continue
   if e.unique('actor').kind!='named'and c.tag[e.index] in ('VBG','VBN'):continue
  if not Archive.admissible(x,agents,direct):continue
  if x.field=='quality':
   # Unrelated descriptions are not successive values of one fluent.
   if c.tag[i].startswith('NN'):yield 'type',x.entity,'type',x.value.entity,x.sign
   elif c.tag[i].startswith('JJ'):yield 'relation',x.entity,'description',x.value.entity,x.sign
  else:yield 'state',x.entity,x.field,x.value.entity,x.sign
 if e.mode not in ('clear','denied'):return
 who=e.unique('actor')
 if not who:return
 for x in e.arguments:
  if x.entity and x.role!='actor':
   kind='relation'if e.operator in ('have','own','know','belong','love','like','trust')and x.role=='patient'else 'event'
   yield kind,who.entity,e.operator if x.role=='patient'else e.operator+'.'+x.role,x.entity,e.mode=='clear'
def decode(text,tick):
 prior=None;agents=set()
 for batch in batches(text):
  clauses=Chart([(n,t)for n,a,t in batch]).clauses
  for n,a,t in batch:
   c=clauses.get(n);pairs=list(steps(c))if c else []
   events=extract(c,prior,pairs)if c else []
   prior=events[0]if len(events)==1 else None
   for e in events:
    if e.mode=='clear':
     for slot in ('partner','recipient')+(('actor',)if e.operator!='be'else ()):
      agents.update(x.entity for x in e.values(slot)if x.kind=='named')
   yield (tick,n,a,t,bool(c),[x for e in events for x in claims(e,c,agents)],[p for i,p in pairs],list(names(c,t))),events
class Library(Archive,Base):
 def __init__(self,path,reader):
  super().__init__(path,reader);self.initialize_frames()
 def ingest(self,owner,text,*,chapter,scope='local'):
  return self.store(owner,decode(text,chapter),scope)
 def find(self,q,limit=8,**cut):
  # Expand for search only. Title and possessive markers must not eat the entity.
  words={t for t in terms(re.sub(r"['’]s\b","",q,flags=re.I))if t.isalnum() and len(t)>1 and t not in TITLES}
  aliases={bare(t)for t in words}|words
  if not aliases:return super().find(q,limit,**cut)
  where,args=self.visible(**cut)
  expr=' OR '.join('"'+t+'"'for t in sorted(aliases))
  sql='SELECT r.*,bm25(search) AS weight FROM search JOIN records r ON search.rowid=r.id JOIN source s ON s.owner=r.owner WHERE search MATCH ? AND '+where+' ORDER BY weight,r.tick,r.seq,r.id LIMIT ?'
  rows=[dict(x)for x in self.db.execute(sql,(expr,*args,max(40,limit*6)))]
  def rank(row):
   tokens={t for t in qwords(row['raw'])}
   coverage=sum(bool({w,bare(w)}&tokens)for w in words)
   return (-coverage,row['weight'],row['tick'],row['seq'],row['id'])
  return sorted(rows,key=rank)[:limit]
 def ask(self,q,**cut):
  state=state_query(qwords(q))
  if state:
   z=self.recall(*state,**cut)
   if z or state[-1]!='current':
    answer,status,cites=z or (None,'unknown',[])
    return dict(answer=answer,status=status,route='history',sources=cites)
  req=read_request(Chart([(1,q)]).clauses.get(1))
  if req and not req.open:
   # Fetch by a bound participant before checking all roles on a single predicate.
   positive={};negative={}
   for row in self.occurrences(req.fixed[0][1],**cut):
    ev=row['event']
    if ev.operator not in req.operators:continue
    _,yes,_,no=Situation([ev]).match(req)
    for matches,target in ((yes,positive),(no,negative)):
     for e,a in matches:target[a.entity]=(a,row,e)
   conflict=positive.keys()&negative.keys()
   if conflict or len(positive)>1 or (negative and not positive):
    return dict(answer=None,status='conflict'if conflict else 'ambiguous'if positive else 'denied',route='frame',sources=[r for a,row,e in list(positive.values())+list(negative.values())for r in self.support(row,e)])
   if positive:
    a,row,e=next(iter(positive.values()))
    return dict(answer=a.surface,status='matched',route='frame',sources=self.support(row,e))
  return super().ask(q,**cut)
