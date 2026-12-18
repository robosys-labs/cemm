"""English-to-meaning adapter. Decode occurrence frames independently of the question."""
from collections import defaultdict
from dataclasses import replace
from lex11 import addresses,identity,canonical,terms
from english8 import reporting,restrictions
from english9 import steps,role
from alignment import qwords,NEG,AUX,DET,PRON
from grounded5 import COLORS
from semantic_math.completion import assess_scope
from semantic_math.frames11 import Argument,Event,Change,Request,Situation

MOTION={'move','arrive','relocate','go','come','travel','return','settle','stay','live','reside','walk','drive','fly','sail','run','head'}
STATE={'be','become','turn','remain','grow','feel','seem'}
TRANSFERS={'give','hand','lend','send','offer','pass','deliver','transfer','sell'}
NOMINAL_ROLES={'actor','patient','property','partner','origin','destination','time','place','recipient','quantity','relation'}
def argument(c,i,r,names,basis='observed'):
 a=i;b=i
 if i in names:
  count=len(names[i].split())
  while a>0 and count>1:
   a-=1
   if c.w[a][0].isalnum():count-=1
  if i+2<len(c.w)and c.w[i+1]=='.'and names.get(i+2,'').startswith(c.w[i]+' '):b=i+2
 raw=c.raw[c.ms[a].start():c.ms[b].end()]
 label=names.get(b,c.w[b])
 kind='reference' if c.w[i]in PRON else 'named' if c.tag[b].startswith('NNP')or raw.istitle()and c.tag[b].startswith('NN')else 'quantity'if c.tag[i]=='CD'else 'nominal'
 return Argument(r,''if kind=='reference'else label,raw,c.site,c.ms[a].start(),c.ms[b].end(),kind,basis)
def extract(c,prior=None,observed=None):
 names=addresses(c);groups=defaultdict(list);result=[]
 marks=list(restrictions(c));reported=reporting(c)
 for i,x in steps(c) if observed is None else observed:
  if x.role not in NOMINAL_ROLES or x.occurrence>=len(c.tag)or not c.tag[x.occurrence].startswith('V'):continue
  r=x.role;op=canonical(c.w[x.occurrence],c.tag[x.occurrence])
  if c.dep[i]in ('dative','iobj')or (r=='destination'and op in TRANSFERS):r='recipient'
  if r=='relation'and op in MOTION|{'leave'}and c.dep[i]=='pobj'and c.head[i]<len(c.w)and c.w[c.head[i]]=='for':r='destination'
  item=argument(c,i,r,names)
  if c.dep[i]=='conj'and r=='actor' and c.head[i]<len(c.w)and c.dep[c.head[i]]!='nsubj':continue
  if not any(a.entity==item.entity and (a.role==item.role or a.start==item.start)for a in groups[x.occurrence]):groups[x.occurrence].append(item)
 for j,tag in enumerate(c.tag):
  if not tag.startswith('V')or c.dep[j]in ('aux','auxpass','cop'):continue
  op=canonical(c.w[j],tag);args=groups[j]
  if not args and c.dep[j]!='conj':continue
  scope=assess_scope({j},marks)
  if scope=='clear' and (reported or '?'in c.raw or any(t in c.raw for t in ('“','”','"'))):scope='reported'
  if scope=='clear' and (c.dep[j]in ('xcomp','ccomp','acl')or set(c.w)&{'either','or','neither','nor'}):scope='embedded'
  if c.dep[j]=='conj'and not any(a.role=='actor'for a in args):
   parent=next((e for e in result if e.index==c.head[j]and e.mode=='clear'),None)
   if parent and parent.unique('actor'):args.append(replace(parent.unique('actor'),basis='shared subject'))
  if prior and prior.site==c.site-1 and prior.mode=='clear' and scope=='clear':
   for k,a in enumerate(args):
    if a.entity or a.role!='actor' or identity(a.surface)not in ('she','he','it'):continue
    who=prior.unique('actor')
    if not who or who.basis!='observed' or (identity(a.surface)=='it')!=(who.kind!='named'):continue
    if any(t.kind==who.kind and t.entity!=who.entity and t.role in ('actor','patient','recipient','partner') for t in prior.arguments):continue
    args[k]=replace(who,basis='adjacent subject')
  from context12 import classify
  if c.dep[j]=='xcomp'and not any(a.role=='actor'for a in args):
   from context12 import INTENT
   h=c.head[j]
   if h<len(c.w)and (c.w[h]in ('able','unable','allowed','permitted')or canonical(c.w[h],c.tag[h])in INTENT):
    parent=c.head[h]if c.w[h]in ('able','unable')else h
    subjects=[i for i,v in enumerate(c.head)if v==parent and c.dep[i]in ('nsubj','nsubjpass')]
    if len(subjects)==1:args.append(argument(c,subjects[0],'actor',names,'controlled subject'))
    scope=classify(c,j,scope).label
  if scope=='clear':
   world=classify(c,j)
   if not world.factual:scope=world.label
  result.append(Event(c.site,j,op,scope,tuple(args)))
 return result
def effects(event):
 if event.mode!='clear':return
 person=event.unique('actor');patient=event.unique('patient')
 if not person:return
 op=event.operator
 place=event.unique('destination')or event.unique('place')
 if op in MOTION|{'be','leave'} and place and place.kind=='named'and (not patient or op=='leave'):
  yield Change(person.entity,'location',place,'position',event)
 if op in STATE:
  val=event.unique('property')
  if val:yield Change(person.entity,'color'if val.entity in COLORS else 'quality',val,'description',event)
 if op in TRANSFERS and patient and event.unique('recipient'):
  recipient=event.unique('recipient')
  if person.entity!=recipient.entity and op in ('give','hand','pass','deliver','transfer','sell','lend'):
   yield Change(patient.entity,'holder',recipient,'transfer',event)
 if op=='marry' and patient and person.kind==patient.kind=='named':
  yield Change(person.entity,'spouse',patient,'union',event)
  yield Change(patient.entity,'spouse',person,'union',event)
def reconstruct(clauses,index=None):
 events=[];prior=None
 observed=defaultdict(list)
 if index is not None:
  for x,c,i in index.values():observed[c.site].append((i,x))
 for site,c in sorted(clauses.items()):
  here=extract(c,prior,observed[site] if index is not None else None)
  events.extend(here)
  prior=here[0]if len(here)==1 else None
 return Situation(events,(x for ev in events for x in effects(ev)))
def read_request(c):
 if not c or not c.w:return
 w=c.w
 asked=next((i for i,t in enumerate(w)if t in ('who','what','whom','which','when','where')),None)
 if asked is None:return
 ops=[j for j,t in enumerate(c.tag)if t.startswith('V')and c.dep[j]=='ROOT']
 if len(ops)!=1:return
 j=ops[0];op=canonical(w[j],c.tag[j])
 if op in ('be','have','do')or c.w[asked]=='which':return
 r=role(c.tag[asked],c.dep[asked])
 roles=('place','destination')if w[asked]=='where'else ('time',)if w[asked]=='when'else (r,)
 if 'other'in roles:return
 names=addresses(c);fixed=[];used={asked,j}
 for i,x in steps(c):
  if x.occurrence!=j or x.role not in NOMINAL_ROLES or i==asked:continue
  slot=x.role
  if slot=='destination'and op in TRANSFERS:slot='recipient'
  arg=argument(c,i,slot,names)
  if not arg.entity:continue
  fixed.append((slot,arg.entity));used.update(k for k,t in enumerate(c.ms)if arg.start<=t.start()<arg.end)
 missing=tuple(t for k,t in enumerate(w)if k not in used and t[0].isalnum()and t not in DET|AUX|NEG and c.dep[k]not in ('aux','auxpass','prep','agent','punct'))
 if not fixed:return
 return Request((op,),roles,tuple(sorted(set(fixed))),missing,'denied'if set(w)&NEG else 'clear')
def state_query(w):
 if not w:return
 if w[:2]in (['where','is'],['where','was'],['where','are']):field='location';i=2
 elif w[:3]in (['what','color','is'],['what','colour','is'],['what','color','was'],['what','colour','was']):field='color';i=3
 elif w[:2]in (['who','has'],['who','holds'],['who','had'],['who','held']):field='holder';i=2
 else:return
 rest=[t for t in w[i:]if t not in DET]
 if not rest:return
 where='current'
 if rest[-1]in ('originally','initially','first','previously','before','now','finally','currently'):
  t=rest.pop();where='previous'if t in ('before','previously')else 'first'if t in ('originally','initially','first')else 'current'
 return ' '.join(rest),field,where
