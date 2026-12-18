"""English book ingestion. Keep learning, source evidence and subject resolution distinct."""
from narrative11 import Library as Previous,batches,names,steps,claims,Chart,extract,TITLES
from narrative10 import Library as Search,qwords
from semantic_math.archive12 import Journal
from semantic_math.worlds12 import select
from context12 import addressed,request,calendar,SCOPE
from decode11 import state_query
from dataclasses import replace
from lex11 import identity
import re
NAME=r"(?:[A-Z][a-z]+\.\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}"
ALIAS=re.compile(r'^\s*('+NAME+r')\s*,?\s*(?:(?:is|was)\s+)?(?:also known as|also called|nicknamed|known as|called by friends)\s+["“]?('+NAME+r')["”]?(?:[,.!]|$)')
REL=r'(sister|brother|child|daughter|son|friend|wife|husband|aunt|uncle|mother|father|cousin|partner|neighbour|neighbor|guardian|teacher|owner)'
RELATION=re.compile(r"^\s*("+NAME+r")\s+(?:is|was|became)\s+(not\s+)?("+NAME+r")['’]s\s+"+REL+r"\s*[.!]?\s*$")
QUESTION=re.compile(r"^Who (?:is|was) (.+?)['’]s "+REL+r"\??$",re.I)
def key(v):return ' '.join(qwords(v))
def extra(text,events):
 aliases=set();facts=[]
 a=ALIAS.search(text)
 if a and not SCOPE.search(text[a.end():]):aliases.add((key(a[1]),key(a[2]),'explicit'))
 m=RELATION.match(text)
 if m:facts.append(('relation',key(m[3]),m[4],key(m[1]),not m[2]))
 for _,w,e in events:
  for x in e.arguments:
   if x.kind!='named' or x.role not in ('actor','recipient','partner','patient'):continue
   words=x.entity.split()
   if len(words)==2 and words[0]not in TITLES|{'the','and','his','her','my','dear','your','our','their'}and x.surface.istitle() and all(v.isalpha()for v in words):
    aliases.add((x.entity,words[0],'given name'))
  if not w.factual or e.mode!='clear':continue
  a=e.unique('actor');b=e.unique('patient')
  if a and b and e.operator=='marry'and a.kind==b.kind=='named'and a.entity!=b.entity:
   facts.extend([('relation',a.entity,'spouse',b.entity,True),('relation',b.entity,'spouse',a.entity,True)])
 return sorted(aliases),facts
def decode(text,tick):
 prior=None;agents=set()
 for batch in batches(text):
  clauses=Chart([(n,t)for n,a,t in batch]).clauses
  for n,a,t in batch:
   c=clauses.get(n);pairs=list(steps(c))if c else []
   events=extract(c,prior,pairs)if c else []
   prior=events[0]if len(events)==1 else None
   tagged=[addressed(c,e)for e in events]
   aliases,facts=extra(t,tagged)
   for _,w,e in tagged:
    if w.factual:
     for slot in ('partner','recipient')+(('actor',)if e.operator!='be'else ()):
      agents.update(x.entity for x in e.values(slot)if x.kind=='named')
     facts.extend(claims(e,c,agents))
    elif w.negative and not w.report and w.mode=='factual' and not w.condition:
     facts.extend(claims(replace(e,mode='denied'),c,agents))
   # Supervision must come from a separate explicit predication, never a forecast.
   observations=[]
   if len(tagged)==1 and tagged[0][1].factual and tagged[0][2].operator=='be':
    observations=[(s,p,b)for kind,s,p,b,yes in facts if kind=='state' and yes]
   stamp=calendar(t);stamp=stamp[0]*10000+stamp[1]*100+stamp[2] if stamp else None
   reach={e.index:w.label for _,w,e in tagged if not w.factual}
   ports=[replace(p,reach=reach[p.occurrence])if p.occurrence in reach else p for i,p in pairs]
   yield (tick,n,a,t,bool(c),facts,ports,list(names(c,t))),tagged,aliases,stamp,observations

class Library(Journal,Previous):
 def __init__(self,path,reader):
  super().__init__(path,reader);self.initialize()
 def ingest(self,owner,text,*,chapter,scope='local'):
  return self.commit(owner,decode(text,chapter),scope)
 def person_witness(self,short,**cut):
  from semantic_math.history10 import JOIN
  where,args=self.visible(**cut)
  sql="SELECT r.id,f.op FROM ports f"+JOIN+"WHERE "+where+" AND f.identity=? AND f.role='actor' ORDER BY r.id"
  for rec,op in self.db.execute(sql,args+(short,)):
   if op in {'say','reply','cry','ask','tell','answer','hear','think','know','feel','wish','laugh','speak','smile','agree','desire','understand'}:return rec
 def next_roles(self,operator,role,**cut):
  from predictive9 import default
  return self.adapt(default(),**cut).distribution(operator,role)
 def predict_roles(self,entity,**cut):
  from predictive9 import default
  base=self.reader.experience
  bank=base.model if base and cut.get('scope','local')=='local' and (cut.get('asof') is None or base.pinned) else default()
  return self.forecast(key(entity),self.adapt(bank,**cut),**cut)
 def ask(self,q,**cut):
  m=QUESTION.match(q.strip())
  if m:
   subject=key(m[1]);role=m[2].lower();values=self.related(subject,role,**cut)
   if len(values)==1:
    val=next(iter(values));row=next(x for x in reversed(list(self.timeline(subject,role,kind='relation',**cut)))if x['b']==val)
    name=RELATION.match(row['raw'])
    return dict(answer=name[1]if name else val,status='observed',route='relationship',sources=self.receipt([row['rec'],*row['identity_evidence']]))
  state=state_query(qwords(q))
  if state:
   z=self.recall(*state,**cut)
   if z:
    value,status,refs=z
    return dict(answer=value,status=status,route='history',sources=refs)
   if state[2]=='current':
    prediction=self.infer_state(*state[:2],**cut)
    if prediction:return prediction
   if state[2]!='current'or any(not row['world'].factual and any(a.entity==state[0]for a in row['event'].values('actor'))for row in self.contexts(state[0],**cut)):
    return dict(answer=None,status='unknown',route='history',sources=[])
  target,req=request(q)
  if req and not req.open:
   mapped={};items=[];refs={}
   for slot,text in req.fixed:
    for alias,path in self.cluster(text,**cut).items():mapped[slot,alias]=(text,path)
   for row in self.contexts(req.fixed[0][1],**cut):
    event=row['event']
    if event.operator not in req.operators:continue
    i=(row['id'],event.index);row['paths']=[];args=[]
    for a in event.arguments:
     text,path=mapped.get((a.role,a.entity),(a.entity,[]))
     row['paths']+=path;args.append(replace(a,entity=text))
    refs[i]=row;items.append((i,row['world'],replace(event,arguments=tuple(args))))
   status,yes,no=select(target,req,items)
   if yes or no:
    supports={}
    for i,w,e,a in yes or no:
     row=refs[i]
     for r in self.support(row,e)+self.receipt(row['paths']):supports[r['id']]=r
    if len({i[1].speaker for i in yes})>1 and not target.speaker:status='ambiguous'
    return dict(answer=yes[0][3].surface if status=='matched'else None,status=status,route='frame',world=target.record(),sources=list(supports.values()))
  return Search.ask(self,q,**cut)
