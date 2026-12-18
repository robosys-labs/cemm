"""Matched BM25 contexts, native book queries, chapter/source checks, no answer-conditioned retrieval."""
from pathlib import Path
import os,sys,re,psutil,time,json,hashlib,statistics
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false')
from check_panels import digest,lock
tag=sys.argv[1]
cross=tag.endswith('x')
model=tag.removesuffix('x')
F=Path('trial11')
def read(p):return json.loads(Path(p).read_bytes())
def sha(s):return hashlib.sha256(s.encode('utf8')).hexdigest()
r=Path('N10B' if model=='n10' else 'N11')
sys.path.insert(0,str(r.resolve()))
from scoring import metric,norm
from neuro_features import TOKEN
from bilateral import Reader
from engine import Machine
assert lock(r)==(read('final10/lock.json')['reader']if model=='n10'else read(F/'runtime.json'))
assert digest(F/'runtime.json')=='61aa86cc819299cf48b6e3d8bdf2226f5ca6c5c5e9717862dbe4cb82196b2499'
for name in ['data10/novel.txt','final10/book-questions.json','trial11/supplement.json']:
 assert digest(Path(name))==read(F/'lock.json')['training'][name]
raw=Path('data10/novel.txt').read_text(encoding='utf-8-sig').split('*** END OF THE PROJECT')[0]
chapters=re.split(r'(?im)^chapter [ivxlcdm]+\.?\]?\s*$',raw)[1:]
assert len(chapters)==61
questions=read('final10/book-questions.json')+read(F/'supplement.json')
assert len(questions)==24
def addr(x):
 a=x['offset'];t=x['raw']
 assert chapters[x['tick']-1][a:a+len(t)]==t
 return [x['tick'],x['seq'],a,len(t),sha(t)]
def get(lib,q):
 sel=[];words=0;size=0
 for x in lib.find(q,limit=10,scope='novel'):
  n=len(TOKEN.findall(x['raw']))
  if n+words>670 or len(x['raw'])+size>5600:continue
  sel.append(x);words+=n;size+=len(x['raw'])+1
 sel.sort(key=lambda x:(x['tick'],x['seq'],x['id']))
 return sel,'\n'.join(x['raw'].strip()for x in sel)
def total(qa):
 return dict(n=len(qa),exact=sum(x['exact']for x in qa),f1=statistics.mean(x['f1']for x in qa),median_ms=statistics.median(x['ms']for x in qa))
db=Path('data11/final.db' if model=='n11'else 'data10/novel.db')
stats={};ctx={'scope':'novel'}
if model=='n11'and not db.exists():
 start=time.perf_counter()
 with Reader().library(db)as lib:
  for i in lib.ingest_book('novel',chapters):
   if i%10==0:print(i,round(time.perf_counter()-start,2),flush=True)
  stats['import_s']=time.perf_counter()-start
 (F/'import.json').write_text(json.dumps(stats))
if model=='n11':stats.update(read(F/'import.json'))
if model=='mini':
 from mini_ort import build
 predict=build(Path('comprehension'))
# Mini uses the unchanged N10 index. Do not migrate the N10 database.
if model=='mini':
 from narrative10 import Library
 lib=Library(db,None)
else:lib=Reader().library(db)
with lib:
 assert lib.clock==61
 if model!='mini':
  scalar=lambda s:lib.db.execute(s).fetchone()[0]
  counts={k:scalar('SELECT count(*) FROM '+k)for k in ('records','ports','facts','names')}
  counts.update(parsed=scalar('SELECT sum(parsed) FROM records'),identities=scalar("SELECT count(distinct identity) FROM ports WHERE identity<>''"),words=sum(len(s.split())for s in chapters),types=dict(lib.db.execute('select kind,count(*) from facts group by kind')))
  counts['different']=scalar("SELECT count(*) FROM (SELECT a,p FROM facts WHERE kind='state' AND sign=1 GROUP BY a,p HAVING count(distinct b)>1)")
  stats.update(counts=counts,size_mib=db.stat().st_size/1048576,names=lib.characters(**ctx))
  start=time.perf_counter();digest_rows=lib.summary(limit=12,**ctx)
  stats['digest_ms']=(time.perf_counter()-start)*1000
  stats['summary']=[addr(r)for r in digest_rows]
  for r0 in lib.db.execute('SELECT * FROM records'):addr(r0)
  if model=='n11':
   counts['modes']=dict(lib.db.execute('select mode,count(*) from frame11 group by mode'))
   counts['axes']=dict(lib.db.execute("select p,count(*) from facts where kind='state'group by p"))
   spans=borrow=0
   for row in lib.occurrences(**ctx):
    e=row['event']
    for x in e.arguments:
     raw=lib.db.execute('select raw from records where owner=? and seq=?',(row['owner'],x.site)).fetchone()[0]
     assert raw[x.start:x.end]==x.surface
     spans+=1;borrow+=x.site!=e.site
   counts.update(arguments=spans,borrowed=borrow)
   stats['changes']=[dict(r)for r in lib.db.execute("select a,p,b,tick,seq from facts join records on rec=id where kind='state'order by tick,seq")]
   assert not list(lib.occurrences(scope='local'))
 qa=[]
 for i,(q,refs)in enumerate(questions):
  hits,text=get(lib,q)
  if cross:
   index=read(F/'novel-n11.json')['qa'][i]
   hits=[dict(tick=t,seq=n,offset=a,raw=chapters[t-1][a:a+l])for t,n,a,l,h in index['retrieved']]
   text='\n'.join(x['raw'].strip()for x in hits)
   assert sha(text)==index['context']
  elif model=='mini':assert sha(text)==read(F/'novel-n10.json')['qa'][i]['context']
  start=time.perf_counter()
  if model=='mini':
   answer,_=predict(text,q,None) if text else ('',-1)
   z=dict(answer=answer,route='span',status='guess',sources=[])
  elif cross:
   m=Machine();m.retain(text)
   out=lib.reader.read(m,q) if text else None
   z=dict(answer=out.reply.a if out and out.reply.status=='guess'else None,route='span',status=out.reply.status if out else 'unknown',sources=[])
  else:
   z=lib.ask(q,**ctx)
   if z.get('route')=='retrieved':assert z['retrieved']==[x['id']for x in hits]
  ms=1000*(time.perf_counter()-start)
  exact,f1=metric(z['answer']or '',refs)
  available=any(' '+norm(s)+' 'in ' '+norm(text)+' 'for s in refs)
  qa.append(dict(question=q,answer=z['answer'],route=z.get('route'),status=z['status'],ms=ms,context=sha(text),retrieved=[addr(x)for x in hits],sources=[addr(x)for x in z['sources']],available=available,exact=exact,f1=f1))
 assert lib.clock==61
 stats.update(qa=qa,all=total(qa),old=total(qa[:12]),new=total(qa[12:]),available=sum(x['available']for x in qa),peak=psutil.Process().memory_info().peak_wset/1048576)
 print(model,stats.get('counts'),stats['all'],stats['old'],stats['new'],stats['available'])
 (F/f'novel-{tag}.json').write_text(json.dumps(stats,indent=1))
