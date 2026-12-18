"""Indexed, reversible world context. Valid order and knowledge revision are independent."""
import sqlite3,itertools
from contextlib import contextmanager
from .world9 import Step
from .competition10 import Context,Need
SCHEMA="""
CREATE TABLE IF NOT EXISTS revisions(id INTEGER PRIMARY KEY,owner TEXT,operation TEXT);
CREATE TABLE IF NOT EXISTS source(owner TEXT PRIMARY KEY,scope TEXT NOT NULL,born INTEGER,removed INTEGER);
CREATE INDEX IF NOT EXISTS visibility ON source(scope,born,removed);
CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY,owner TEXT REFERENCES source(owner),tick INTEGER,seq INTEGER,offset INTEGER,raw TEXT,parsed INTEGER);
CREATE INDEX IF NOT EXISTS ordered ON records(owner,tick,seq);
CREATE TABLE IF NOT EXISTS facts(rec INTEGER REFERENCES records(id),kind TEXT,a TEXT,p TEXT,b TEXT,sign INTEGER);
CREATE INDEX IF NOT EXISTS forward ON facts(a,kind,p,rec);
CREATE INDEX IF NOT EXISTS reverse ON facts(b,kind,p,rec);
CREATE INDEX IF NOT EXISTS by_rec ON facts(rec);
CREATE TABLE IF NOT EXISTS ports(rec INTEGER REFERENCES records(id),occ INTEGER,op TEXT,role TEXT,identity TEXT,kind TEXT,reach TEXT);
CREATE INDEX IF NOT EXISTS trajectory ON ports(identity,rec);
CREATE INDEX IF NOT EXISTS frame ON ports(rec,occ);
CREATE TABLE IF NOT EXISTS names(rec INTEGER REFERENCES records(id),name TEXT);
CREATE INDEX IF NOT EXISTS mentions ON names(name,rec);
CREATE INDEX IF NOT EXISTS by_record ON names(rec);
CREATE VIRTUAL TABLE IF NOT EXISTS search USING fts5(raw,content='records',content_rowid='id');
"""
JOIN=' JOIN records r ON r.id=f.rec JOIN source s ON s.owner=r.owner '
class History:
 def __init__(self,path=':memory:'):
  self.db=sqlite3.connect(path)
  self.db.row_factory=sqlite3.Row
  self.db.execute('PRAGMA foreign_keys=ON')
  self.db.executescript(SCHEMA)
 def close(self):self.db.close()
 def __enter__(self):return self
 def __exit__(self,*_):self.close()
 @property
 def clock(self):return self.db.execute('SELECT coalesce(max(id),0) FROM revisions').fetchone()[0]
 def visible(self,scope='local',at=None,asof=None):
  rev=self.clock if asof is None else asof
  if not isinstance(rev,int) or not 0<=rev<=self.clock:raise ValueError('invalid knowledge revision')
  if at is not None and not isinstance(at,int):raise ValueError('integer world time required')
  return 's.scope=? AND s.born<=? AND (s.removed IS NULL OR s.removed>?) AND r.tick<=?',(scope,rev,rev,at if at is not None else 2**63-1)
 def withdraw(self,owner):
  with self.db as db:
   i=db.execute("INSERT INTO revisions(owner,operation) VALUES(?,'withdraw')",(owner,)).lastrowid
   if db.execute('UPDATE source SET removed=? WHERE owner=? AND removed IS NULL',(i,owner)).rowcount!=1:raise ValueError('inactive source')
   return i
 def add(self,owner,tick,facts,scope='local'):
  return self.ingest_records(owner,[(tick,0,0,'',True,facts,(),())],scope)
 def ingest_records(self,owner,records,scope='local'):
  if not owner or not scope:raise ValueError('scope and owner required')
  with self.db as db:
   rev=db.execute("INSERT INTO revisions(owner,operation) VALUES(?,'observe')",(owner,)).lastrowid
   if db.execute('INSERT OR IGNORE INTO source VALUES(?,?,?,NULL)',(owner,scope,rev)).rowcount!=1:raise ValueError('duplicate owner')
   n=0
   for tick,seq,offset,text,parsed,facts,ports,names in records:
    if not isinstance(tick,int) or not isinstance(seq,int):raise ValueError('integer order required')
    i=db.execute('INSERT INTO records VALUES(NULL,?,?,?,?,?,?)',(owner,tick,seq,offset,text,int(parsed))).lastrowid
    if text:db.execute('INSERT INTO search(rowid,raw)VALUES(?,?)',(i,text))
    for k,a,p,b,sign in facts:
     if k not in ('state','relation','event','type','designation') or not all(isinstance(x,str)and x for x in (a,p,b)) or type(sign)!=bool:raise ValueError('invalid observation')
     db.execute('INSERT INTO facts VALUES(?,?,?,?,?,?)',(i,k,a,p,b,sign))
    db.executemany('INSERT INTO ports VALUES(?,?,?,?,?,?,?)',((i,x.occurrence,x.operator,x.role,x.identity,x.kind,x.reach)for x in ports))
    db.executemany('INSERT INTO names VALUES(?,?)',((i,name) for name in sorted(set(names))))
    n+=1
   if n==0:raise ValueError('empty source')
   return rev
 def timeline(self,entity,axis=None,*,kind=None,inverse=False,scope='local',at=None,asof=None):
  cut,args=self.visible(scope,at,asof)
  sql='SELECT f.*,s.owner,r.tick,r.seq,r.offset,r.raw FROM facts f'+JOIN+'WHERE '+cut+(' AND f.b=?' if inverse else ' AND f.a=?')
  args+=entity,
  for key,v in [('p',axis),('kind',kind)]:
   if v is not None:sql+=' AND f.'+key+'=?';args+=v,
  for row in self.db.execute(sql+' ORDER BY r.tick,r.seq,r.id',args):yield dict(row)
 def state(self,entity,axis,**cut):
  latest=[];last=None
  for z in self.timeline(entity,axis,kind='state',**cut):
   stamp=z['tick'],z['seq']
   if stamp!=last:last=stamp;latest=[]
   latest.append(z)
  yes={z['b']for z in latest if z['sign']};no={z['b']for z in latest if not z['sign']}
  status='conflict' if yes&no or len(yes)>1 else 'observed' if yes else 'denied' if no else 'unknown'
  return dict(status=status,value=next(iter(yes)) if status=='observed'else None,order=last,evidence=latest)
 def related(self,entity,predicate,*,inverse=False,**cut):
  latest={}
  for z in self.timeline(entity,predicate,inverse=inverse,kind='relation',**cut):
   key=z['a' if inverse else 'b'];stamp=z['tick'],z['seq']
   if key not in latest or latest[key][0]!=stamp:latest[key]=(stamp,set())
   latest[key][1].add(z['sign'])
  return {k for k,(_,signs)in latest.items()if signs=={1}}
 def transitions(self,entity,axis,**cut):
  last=None
  for stamp,group in itertools.groupby(self.timeline(entity,axis,kind='state',**cut),key=lambda x:(x['tick'],x['seq'])):
   evidence=list(group);values={x['b'] for x in evidence if x['sign']};denied={x['b'] for x in evidence if not x['sign']}
   value=next(iter(values))if len(values)==1 and not values&denied else None
   if last!=value or value is None:yield dict(order=stamp,before=last,after=value,evidence=evidence)
   last=value
 def forecast(self,entity,bank,*,scope='local',at=None,asof=None):
  """Replay one identity, fetching complete frames only for that trajectory."""
  cut,args=self.visible(scope,at,asof)
  sql='SELECT DISTINCT r.id,r.tick,r.seq,s.owner FROM ports f'+JOIN+'WHERE '+cut+' AND f.identity=? ORDER BY r.tick,r.seq,r.id'
  indices={};addresses={};frames=[]
  for z in self.db.execute(sql,args+(entity,)):
   order=(z['tick'],z['seq']);i=indices.setdefault(order,len(indices)+1)
   addresses.setdefault(i,[]).append(dict(z))
   for v in self.db.execute('SELECT * FROM ports WHERE rec=?',(z['id'],)):
    frames.append(Step(i,(v['rec'],v['occ']),v['op'],v['role'],v['identity'],v['kind'],v['reach'],scope))
  ctx=Context(frames,bank);goal=Need(set(),set(),set(),scope)
  return dict(records=addresses,roles=[ctx.examine(x,goal)for x in frames if x.identity==entity])
