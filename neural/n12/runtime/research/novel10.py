"""Full-text ingestion and independently scored probes. No novel-specific extraction rules."""
from run10 import *
import re,statistics
from scoring import norm
from collections import Counter
import psutil
def parts():
 p=Path('data10/novel.txt')
 assert digest(p)=='3f6bb9d6f78e0293b56acd4714dd68cb7d6d1d293402031ce9d5a216bcaf9d75'
 raw=p.read_text(encoding='utf-8-sig').split('*** END OF THE PROJECT')[0]
 chapters=re.split(r'(?im)^chapter [ivxlcdm]+\.?\]?\s*$',raw)[1:]
 assert len(chapters)==61,len(chapters)
 return chapters
def run():
 check()
 chapters=parts()
 db=Path('data10/novel.db')
 assert not db.exists()
 start=time.perf_counter()
 with Reader().library(db)as lib:
  for i in lib.ingest_book('novel',chapters):
   if i%10==0:print(i,round(time.perf_counter()-start,2),flush=True)
  sec=time.perf_counter()-start
  def scalar(s):return lib.db.execute(s).fetchone()[0]
  counts={k:scalar('SELECT count(*) FROM '+k)for k in ('records','ports','facts','names')}
  counts.update(parsed=scalar('SELECT sum(parsed) FROM records'),identities=scalar("SELECT count(distinct identity) FROM ports WHERE identity<>''"),name_forms=scalar("SELECT count(distinct name) FROM names"))
  counts['types']=dict(lib.db.execute('select kind,count(*) from facts group by kind'))
  counts['chars']=sum(map(len,chapters));counts['words']=sum(len(z.split())for z in chapters)
  counts['different']=scalar("SELECT count(*) FROM (SELECT a,p FROM facts WHERE kind='state' AND sign=1 GROUP BY a,p HAVING count(distinct b)>1)")
  stats=dict(import_s=sec,counts=counts,size_mib=db.stat().st_size/1048576)
  print(stats,flush=True)
 with Reader().library(db)as lib:
  ctx=dict(scope='novel');assert lib.clock==61
  stats['names']=lib.characters(**ctx)
  start=time.perf_counter();stats['digest']=lib.summary(limit=12,**ctx)
  stats['digest_ms']=(time.perf_counter()-start)*1000
  stats['central']=lib.summary(5,subject=stats['names'][0]['name'],**ctx)
  for r in stats['digest']+stats['central']:
   assert chapters[r['tick']-1][r['offset']:r['offset']+len(r['raw'])]==r['raw']
  stats['qa']=[]
  for q,refs in read(F/'book-questions.json'):
   start=time.perf_counter();z=lib.ask(q,**ctx);elapsed=time.perf_counter()-start
   for r in z['sources']:assert chapters[r['tick']-1][r['offset']:r['offset']+len(r['raw'])]==r['raw']
   exact,f1=metric(z['answer']or '',refs)
   stats['qa'].append(dict(question=q,answer=z['answer'],route=z.get('route'),status=z['status'],exact=exact,f1=f1,seconds=elapsed,sites=[[r['tick'],r['seq']]for r in z['sources']]))
  stats['exact']=sum(r['exact']for r in stats['qa'])
  stats['f1']=statistics.mean(r['f1'] for r in stats['qa'])
  stats['peak']=psutil.Process().memory_info().peak_wset/1048576
  print('exact',stats['exact'],'F1',stats['f1'],flush=True)
  stats['sample_roles']={}
  for k in stats['names'][:6]:
   key=k['name'].lower().split()[-1]
   z=lib.predict_roles(key,**ctx);stats['sample_roles'][key]=dict(records=len(z['records']),roles=len(z['roles']),links=sum('future'in r for r in z['roles']))
  assert lib.clock==61
  (F/'novel.json').write_text(json.dumps(stats,indent=1))
if __name__=='__main__':run()
