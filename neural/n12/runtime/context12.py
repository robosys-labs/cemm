"""English context recognition and extent reconstruction. The substrate compares decoded values."""
from dataclasses import replace
from functools import lru_cache
from semantic_math.worlds12 import World,select
from english8 import head,ancestors
from lex11 import identity,canonical,addresses
from alignment import qwords,NEG
import re
REPORT={'say','claim','report','tell','state','believe','think','write','announce','suggest','declare','assert','deny','explain','allege','mention','insist'}
FUTURE={'will','shall',"won't","'ll"}
POSSIBLE={'might','may','could','would','should','perhaps','possibly','maybe'}
INTENT={'plan','hope','expect','intend','promise','predict','anticipate','want'}
MONTH=set('january february march april may june july august september october november december'.split())
SCOPE=re.compile(r'\b(?:can|cannot|able|unable|allowed|permitted|must|will|shall|might|would|could|may|should|not|never|if|unless|said|says|believed|reported|claimed|according|plans?|planned|intended|expects?|told|predicted|thought|wrote|promised|hopes?|denied)\b|[“”"]|\b[A-Z]\.\s+[A-Z]',re.I)
PRE=re.compile(r'^\s*according to ([^,?]+),\s*',re.I)
COND=re.compile(r'\b(if|unless)\s+([^,;?.!]+)',re.I)
def condition(t):
 a=COND.search(t)
 return tuple(qwords(a[0]))if a else ()
def modal(words):
 if words&{'cannot','can',"can't"}:return 'potential'
 if words&{'must','should'}:return 'obligation'
 return 'hypothetical'if words&POSSIBLE else 'anticipated'if words&FUTURE else 'factual'
CONTROL=re.compile(r'\b(is|was|were|are)\s+(.+?\s+)?(able|unable|allowed|permitted|expected|planning)\s+to\s+',re.I)
def plan(q):
 m=PRE.match(q);core=q[m.end():]if m else q
 w=set(qwords(core));neg=bool(w&(NEG|{'never','cannot',"can't",'unable'}))
 kind=modal(w);control=CONTROL.search(core)
 if control:
  k=control[3].lower()
  kind='ability'if k in ('able','unable')else 'permission'if k in ('allowed','permitted')else 'anticipated'
  core=CONTROL.sub(lambda m:'can '+(m[2]or ''),core)
 return World(kind,identity(m[1])if m else '',condition(core),bool(m),neg),COND.sub('',core).strip()
def classify(c,j,legacy='clear'):
 key=(j,legacy)
 cache=getattr(c,'_contexts12',None)
 if cache is None:
  cache={}
  try:c._contexts12=cache
  except AttributeError:pass
 if key in cache:return cache[key]
 chain=list(ancestors(c,j))
 local={c.w[i]for i,h in enumerate(c.head)if h==j and c.dep[i]in ('aux','auxpass','neg','advmod','mark')and c.tag[i]!='NNP'}
 mode=modal(local);speaker='';report=False
 negative=bool(local&(NEG|{"n't",'never','cannot',"can't"})) or legacy=='denied'
 cond=condition(c.raw)
 if cond and not (c.dep[j] in ('ROOT','advcl','conj','ccomp')or legacy=='hypothetical'):cond=()
 if legacy=='hypothetical'and mode=='factual'and not cond:mode='hypothetical'
 if legacy=='embedded'and mode=='factual':mode='embedded'
 for k in chain[1:]:
  if c.dep[j]=='xcomp' and c.w[k]in ('able','unable','allowed','permitted'):
   mode='ability'if c.w[k]in ('able','unable')else 'permission'
   negative=negative or c.w[k]=='unable' or any(h==k and c.dep[i]=='neg'for i,h in enumerate(c.head))
  if not c.tag[k].startswith('V'):continue
  op=canonical(c.w[k],c.tag[k])
  if op in INTENT and mode in ('embedded','factual'):mode='anticipated'
  if op in REPORT and c.dep[j]not in ('conj','parataxis'):
   report=True
   if mode=='embedded':mode='factual'
   if op=='deny':negative=True
   subj=next((i for i,h in enumerate(c.head)if h==k and c.dep[i]=='nsubj'),None)
   if subj is not None:speaker=addresses(c).get(subj,c.w[subj])
   break
 m=PRE.match(c.raw)
 if m:report=True;speaker=identity(m[1])
 if legacy=='reported' or '?'in c.raw or any(t in c.raw for t in ('“','”','"')):report=True
 if 'or' in c.w or 'neither'in c.w:mode='embedded'
 w=cache[key]=World(mode,speaker,cond,report,negative)
 return w
def complete(c,e):
 # Extents are separate from role identities. Merge only the same calendar mention.
 args=[];times=[]
 for a in e.arguments:
  if a.site!=c.site:args.append(a);continue
  i=next((k for k,m in enumerate(c.ms)if m.end()==a.end),None)
  if i is None:args.append(a);continue
  left,right=a.start,a.end
  if c.w[i]in MONTH and a.role=='time':
   tail=re.match(r'(?:\s+\d{1,2}(?:st|nd|rd|th)?\b)?(?:,?\s+\d{4}\b)?',c.raw[right:],re.I)
   right+=tail.end()
   if i and c.w[i-1].isdigit()and len(c.w[i-1])<=2:left=c.ms[i-1].start()
   times.append((left,right))
  if a.role in ('actor','patient','recipient','place','destination','origin','partner'):
   k=next((k for k,t in enumerate(c.ms)if t.start()==left),i)
   while k>0 and c.dep[k-1]in ('amod','compound','flat','nummod')and k<=c.head[k-1]<=i:
    k-=1;left=c.ms[k].start()
  args.append(replace(a,start=left,end=right,surface=c.raw[left:right]))
 if times:args=[x for x in args if not any(l<=x.start<x.end<=r and (x.start,x.end)!=(l,r)for l,r in times)]
 return replace(e,arguments=tuple(args))
def request(q):
 from decode11 import read_request
 from english9 import request as parse
 w,core=plan(q)
 c=parse(core).clause
 if c:
  for i,t in enumerate(c.tag):
   if c.dep[i]=='nsubj' and t.startswith('V')and c.ms[i][0][:1].isupper():c.tag[i]='NNP'
 req=read_request(c)
 if req and req.operators[0]in ('visit','enter','reach')and core.lower().startswith('where'):
  req=replace(req,roles=(*req.roles,'patient'))
 return w,req
def addressed(c,e):
 w=classify(c,e.index,e.mode)
 return (e.site,e.index),w,complete(c,e)
def early(q,chart):
 from decode11 import reconstruct
 target,req=request(q)
 if not req or req.open:return
 events=reconstruct(chart.clauses).by_op.get(req.operators[0],())
 status,yes,no=select(target,req,(addressed(chart.clauses[e.site],e)for e in events))
 if not yes and not no:return
 if status=='matched':
  _,w,e,a=yes[0]
  return a.surface,e.sources(),dict(kind='world12',world=w.record(),excluded=len(no),rules=['context match'])
 if no and status in ('different context','conflict'):
  return None,sorted({k for _,w,e,a in no for k in e.sources()}),dict(kind='world12',world=target.record(),excluded=len(no),rules=['context mismatch'])

MONTHS='january february march april may june july august september october november december'.split()
def calendar(text):
 m=re.search(r'\b('+'|'.join(MONTHS)+r')\b(?:\s+(\d{1,2})\b)?(?:,?\s+(\d{4}))?',text,re.I)
 if m and (m[1].lower()!='may' or m[1]=='May'):
  return (int(m[3]or 0),MONTHS.index(m[1].lower())+1,int(m[2]or 0))
def history(clauses,query):
 from decode11 import reconstruct,MOTION
 world=reconstruct(clauses);key,field,which=query
 chain=[x for x in world.changes if x.entity==key and x.field==field]
 dates=[calendar(clauses[x.source.site].raw) for x in chain]
 if len(chain)>1 and all(dates) and len({bool(t[0])for t in dates})==1 and len(set(dates))==len(dates):
  ordered=[]
  for _,x in sorted(zip(dates,chain)):
   if not ordered or ordered[-1].value.entity!=x.value.entity:ordered.append(x)
  if which!='previous'or len(ordered)>1:
   return ordered[dict(first=0,current=-1,previous=-2)[which]].value,sorted({s for x in chain for s in x.sources()}),True
 val,why=world.state(*query)
 restricted=field=='location'and any(e.mode!='clear'and e.operator in MOTION|{'be'}and any(x.entity==key for x in e.values('actor'))for e in world.events)
 return val,why,restricted
