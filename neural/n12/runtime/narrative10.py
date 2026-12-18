"""English long-document adapter. The history, occurrence comparison and predictions remain language independent."""
import re,math,collections
from dataclasses import replace
from semantic_math.history10 import History,JOIN
from english9 import steps
from english8 import reporting
from grounded5 import Chart
from dependency5 import lemma
from predictive9 import default
from engine import Machine
from alignment import qwords
from neuro_features import TOKEN
from neuro_infer import content

TITLE=re.compile(r'\b(?:Mr|Mrs|Ms|Dr|Rev|St|Capt|Col|Gen|Prof|Lt|Hon|[A-Z])\.$')
BREAK=re.compile(r'''[.?!]+[”’"']*(?=\s|$)|\n\s*\n''')
NAME=re.compile(r"\b(?:(?:Mr|Mrs|Ms|Dr|Rev|Lady|Sir|Miss|Lord|Captain|Colonel|Major|Professor)\.?\s+)?[A-Z][a-z]+(?:[-’'][A-Z][a-z]+)?(?:\s+[A-Z][a-z]+){0,2}\b")
def segments(text):
 a=0
 for m in BREAK.finditer(text):
  if m[0]=='.' and TITLE.search(text[max(0,m.start()-9):m.end()]):continue
  b=m.end()
  if text[a:b].strip():yield a,text[a:b]
  a=b
 if text[a:].strip():yield a,text[a:]
def names(c,raw):
 named={t.start()for t,tag in zip(c.ms,c.tag)if tag.startswith('NNP')} if c else set()
 for x in NAME.finditer(raw):
  name=' '.join(x[0].split())
  if not any(x.start()<=a<x.end()for a in named) and not ('.'in name or len(name.split())>=2):continue
  if len(name)<3 or name.casefold() in ('the','and','but','that','you','this','here','there','they','she','her','his','what','why','how','nothing','every','when','all','yes','now','for','not','then','their','very','well','with','would','had','could','indeed','will','first','last','next','dear'):continue
  yield name
def identities(c):
 # Preserve surface forms at source addresses. Never alias two titles by a shared head.
 mapping={};aliases=collections.defaultdict(set)
 for found in NAME.finditer(c.raw):
  ids=[i for i,m in enumerate(c.ms) if found.start()<=m.start()<found.end() and c.tag[i].startswith('NN')]
  if not ids:continue
  parts=qwords(found[0])
  if not parts:continue
  if len(parts)>1 and parts[0] in ('the','but','and','when','in','at','to','then','as','after','for','with','from','on','by','if','of','that','before','so','while','now','my','his','her','young','dear'):parts=parts[1:]
  key=' '.join(parts)
  for i in ids:
   mapping[i]=key
   aliases[c.w[i]].add(key)
 return mapping,{k:next(iter(v))for k,v in aliases.items()if len(v)==1}
def rows(batch,tick):
 chart=Chart([(n,t)for n,a,t in batch]);facts=collections.defaultdict(list)
 addresses={k:identities(c)for k,c in chart.clauses.items()}
 for f in chart.facts:
  if reporting(chart.clauses[f.site]):continue
  v={k.split(':')[-1]:t for k,t in f.literal.atom.args}
  named,aliases=addresses[f.site]
  for k in ('actor','patient','partner','subject','other','place','origin','destination'):
   if k in v:v[k]=aliases.get(v[k],v[k])
  def place(t):return bool(t and t in named.values() and t not in ('mr','mrs','miss','ms','dr'))
  op=f.literal.atom.operator.split(':')[-1]
  s=v.get('subject');p=v.get('predicate');o=v.get('other')
  def emit(kind,a,p,b):
   if a and p and b and not a.startswith('clause:'):facts[f.site].append((kind,a,p,b,bool(f.positive)))
  if op=='state':emit('state',s,v.get('dimension'),v.get('value'))
  elif op=='relation':
   if p=='in' and place(o):emit('state',s,'location',o)
   else:emit('relation',s,p,o)
  elif op=='event':
   a=v.get('actor')
   for k in ('patient','partner','place','origin','destination'):
    if k in v:emit('event',a,p if k=='patient' else p+'.'+k,v[k])
   if p in ('move','mov','travel','go','arriv','return','relocat') and place(v.get('place')):
    emit('state',a,'location',v['place'])
  elif op=='type':emit('type',s,'type',v.get('category'))
  elif op=='designation':emit('designation',s,'name',v.get('name'))
 for i,a,t in batch:
  c=chart.clauses.get(i)
  ports=[]
  if c:
   mapping,_=addresses[i]
   for j,x in steps(c):
    if x.identity and j in mapping:x=replace(x,identity=mapping[j],kind='named')
    ports.append(x)
  yield tick,i,a,t,bool(c),facts[i],ports,list(names(c,t))
def decoded(text,tick):
 batch=[];size=0
 for n,(a,t)in enumerate(segments(text),1):
  l=len(TOKEN.findall(t))
  if batch and (len(batch)>=36 or size+l>940):
   yield from rows(batch,tick);batch=[];size=0
  batch.append((n,a,t));size+=l
 if batch:yield from rows(batch,tick)

class Library(History):
 def __init__(self,path,reader):
  super().__init__(path);self.reader=reader
 def ingest(self,owner,text,*,chapter,scope='local'):
  return self.ingest_records(owner,decoded(text,chapter),scope)
 def ingest_book(self,book,chapters):
  for i,text in enumerate(chapters,1):yield self.ingest(book+'/'+str(i),text,chapter=i,scope=book)
 def predict_roles(self,entity,**cut):
  e=self.reader.experience
  bank=e.model if e is not None and cut.get('scope','local')=='local' and (cut.get('asof')is None or e.pinned) else default()
  return self.forecast(' '.join(qwords(entity)),bank,**cut)
 def find(self,q,limit=8,**cut):
  where,args=self.visible(**cut)
  terms={w.casefold()for w in qwords(q) if w.isalnum() and len(w)>2 and w.casefold() not in {'who','when','how','which','where','what','why','whom','whose','did','does','was','were','are','the','and','for','with','from','had','has','this','that','would','could','his','her','their','there'}}
  if not terms:return []
  sql='SELECT r.*,bm25(search) AS weight FROM search JOIN records r ON search.rowid=r.id JOIN source s ON s.owner=r.owner WHERE search MATCH ? AND '+where+' ORDER BY weight,r.tick,r.seq LIMIT ?'
  return [dict(z)for z in self.db.execute(sql,(' OR '.join('"'+w+'"'for w in sorted(terms)),*args,limit))]
 def ask(self,q,**cut):
  w=qwords(q)
  if w[:2] in (['where','is'],['where','was'])or w[:3]in (['what','color','is'],['what','color','was']):
   loc=w[0]=='where';key=' '.join(t for t in w[2 if loc else 3:]if t not in ('a','an','the'))
   z=self.state(key,'location'if loc else 'color',**cut)
   if z['status']!='unknown':return dict(answer=z['value'],status=z['status'],route='history',sources=z['evidence'])
  hits=self.find(q,limit=10,**cut)
  if not hits:return dict(answer=None,status='unknown',sources=[])
  sel=[];words=0;size=0
  for row in hits:
   n=len(TOKEN.findall(row['raw']))
   if n+words>670 or len(row['raw'])+size>5600:continue
   sel.append(row);words+=n;size+=len(row['raw'])+1
  if not sel:return dict(answer=None,status='incomplete',sources=hits)
  sel.sort(key=lambda x:(x['tick'],x['seq'],x['id']))
  m=Machine()
  text='\n'.join(x['raw'].strip()for x in sel)
  m.retain(text)
  # Map the exact resegmented excerpt, never promote a retrieval score to a fact.
  bounds=[];a=0
  for row in sel:
   b=a+len(row['raw'].strip());bounds.append((a,b,row));a=b+1
  back={r['id']:next(row for a,b,row in bounds if a<=r['meta']['start']<b) for r in m._log}
  z=self.reader.read(m,q)
  cites=[back[i]for i in z.metrics.get('sites',[])if i in back]
  return dict(answer=z.reply.a if z.reply.status=='guess'else None,status=z.reply.status,route='retrieved',sources=cites,retrieved=[x['id']for x in sel])
 def characters(self,limit=15,**cut):
  where,args=self.visible(**cut)
  return [dict(x)for x in self.db.execute('SELECT f.name,count(*) AS mentions,count(distinct r.tick) AS chapters FROM names f'+JOIN+'WHERE '+where+' GROUP BY f.name ORDER BY chapters DESC,mentions DESC,f.name LIMIT ?',(*args,limit))]
 def summary(self,limit=8,subject=None,**cut):
  if limit<1:raise ValueError('positive summary budget required')
  where,args=self.visible(**cut)
  if subject:
   where+=' AND EXISTS(SELECT 1 FROM names WHERE rec=r.id AND name=? COLLATE NOCASE)';args+=subject,
  ticks=[x[0]for x in self.db.execute('SELECT DISTINCT r.tick FROM records r JOIN source s ON s.owner=r.owner WHERE '+where+' ORDER BY r.tick',args)]
  if not ticks:return []
  importance={c['name']:math.log1p(c['chapters']*c['mentions'])for c in self.characters(100,**cut)}
  sql="""SELECT r.id,r.tick,r.seq,r.owner,r.raw,r.offset,
    (SELECT group_concat(name,'|') FROM names WHERE rec=r.id) AS people,
    (SELECT count(*) FROM facts WHERE rec=r.id) AS claims
    FROM records r JOIN source s ON s.owner=r.owner WHERE """+where+' ORDER BY r.tick,r.seq,r.id'
  ix={t:i for i,t in enumerate(ticks)};pools=collections.defaultdict(list);n=min(len(ix),limit)
  for x in self.db.execute(sql,args):
   txt=' '.join(x['raw'].split());group=ix[x['tick']]*n//len(ix)
   if not txt or not txt[0].isalnum() and len(txt)<25:continue
   people=(x['people']or '').split('|')
   salience=sum(sorted((importance.get(k,0)for k in people),reverse=True)[:3])
   length=len(txt.split())
   score=salience+min(2,x['claims'])*2.5-.14*abs(26-length)-5*int('“'in txt or '”'in txt)-4*int(not txt[0].isupper())
   if len(pools[group])<limit+10 or score>pools[group][-1][0]:
    pools[group].append((score,x['id'],dict(x)))
    pools[group].sort(reverse=True)
    del pools[group][limit+10:]
  results=[];seen=collections.Counter()
  for j in range(limit):
   group=j%n
   if not pools[group]:continue
   def value(item):return item[0]-sum(1.5*seen[k]for k in (item[2]['people']or '').split('|'))
   item=max(pools[group],key=value);pools[group].remove(item)
   row=item[2];seen.update((row['people']or '').split('|'));results.append(row)
  return sorted(results,key=lambda x:(x['tick'],x['seq']))
