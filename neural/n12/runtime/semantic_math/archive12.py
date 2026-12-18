"""Context-addressed book history and conservative reversible identity links."""
from .history10 import JOIN
from .autonomy12 import learn,DDL,Autonomous
from .worlds12 import World
from .frames11 import Event
from collections import defaultdict
import json
SCHEMA=DDL+"""
CREATE TABLE IF NOT EXISTS worlds12(rec INTEGER,occ INTEGER,mode TEXT,body TEXT,
 PRIMARY KEY(rec,occ),FOREIGN KEY(rec,occ) REFERENCES frame11(rec,occ));
CREATE INDEX IF NOT EXISTS slice12 ON worlds12(mode,rec);
CREATE TABLE IF NOT EXISTS aliases12(rec INTEGER REFERENCES records(id),full TEXT,short TEXT,kind TEXT,PRIMARY KEY(rec,full,short));
CREATE INDEX IF NOT EXISTS alias12 ON aliases12(short,full);
CREATE TABLE IF NOT EXISTS dates12(rec INTEGER PRIMARY KEY REFERENCES records(id),stamp INTEGER);
"""
class Journal(Autonomous):
 autonomous=True
 def modal_senses(self,entity,operator,**cut):
  """Resolve underspecified force from visible independent observations only."""
  hints=defaultdict(list);todo=[]
  for r in self.contexts(entity,operator,**cut):
   w=r['world'];e=r['event']
   if w.report or w.condition or any(not x.entity for x in e.arguments):continue
   body=tuple(sorted((a.role,a.entity)for a in e.arguments))
   if not e.unique('actor'):continue
   if w.mode=='potential':todo.append((body,r))
   elif w.mode in ('ability','permission'):hints[body].append((w.mode,w.negative,r['id']))
  out=[]
  for key,r in todo:
   anchors=[(mode,neg,i)for mode,neg,i in hints[key]if i!=r['id']]
   options={(mode,neg)for mode,neg,i in anchors}
   chosen=None
   if len(options)==1:
    mode,neg=next(iter(options))
    if neg==r['world'].negative:chosen=mode
   out.append(dict(record=r['id'],index=r['event'].index,resolved=chosen,anchors=anchors,negative=r['world'].negative))
  return out
 def initialize(self):self.db.executescript(SCHEMA)
 def commit(self,owner,rows,scope):
  def stream():
   last=None;participants={};votes=set()
   for row,tagged,aliases,date,observations in rows:
    yield row,[e for _,w,e in tagged]
    rec,=self.db.execute('SELECT id FROM records WHERE owner=? AND tick=? AND seq=?',(owner,*row[:2])).fetchone()
    for _,w,e in tagged:
     self.db.execute('INSERT INTO worlds12 VALUES(?,?,?,?)',(rec,e.index,w.label,json.dumps(w.record(),separators=(',',':'))))
     if self.autonomous and w.factual and e.mode=='clear':
      for x in e.arguments:
       if not x.entity or x.basis!='observed':continue
       previous=participants.get(x.entity)
       if previous and 0<e.site-previous[0]<=6:
        vote=previous[1],previous[2],x.role
        if vote not in votes:
         self.db.execute('INSERT INTO prediction12 VALUES(?,?,?,?)',(rec,*vote));votes.add(vote)
       participants[x.entity]=e.site,e.operator,x.role
    if date:self.db.execute('INSERT INTO dates12 VALUES(?,?)',(rec,date))
    self.db.executemany('INSERT OR IGNORE INTO aliases12 VALUES(?,?,?,?)',((rec,*a)for a in aliases))
    if self.autonomous:learn(self.db,last,rec,observations)
    last=(rec,tagged[0][2]) if len(tagged)==1 and tagged[0][1].factual else None
  return self.store(owner,stream(),scope)
 def identities(self,**cut):
  k=(self.clock,tuple(sorted(cut.items())))
  if getattr(self,'_key12',None)==k:return self._links12
  where,args=self.visible(**cut)
  edges=defaultdict(lambda:defaultdict(list))
  for r in self.db.execute('SELECT f.* FROM aliases12 f'+JOIN+'WHERE '+where,args):
   edges[r['short']][r['full']].append((r['rec'],r['kind']))
  links=defaultdict(dict)
  for short,fulls in edges.items():
   if len(fulls)!=1:continue
   full,records=next(iter(fulls.items()))
   ids=[i for i,kind in records if kind=='explicit']
   if not ids:
    # A shared prefix is only a candidate. Require repeated full mentions
    # in distinct sources plus an independent person-role witness.
    mentions=dict(self.db.execute('SELECT r.owner,min(r.id) FROM names f'+JOIN+'WHERE '+where+' AND f.name=? COLLATE NOCASE GROUP BY r.owner ORDER BY r.owner',args+(full,)))
    if len(mentions)<2:continue
    anchored=self.person_witness(short,**cut)
    if not anchored:continue
    ids=[records[0][0],*list(mentions.values())[:2],anchored]
   links[short][full]=links[full][short]=list(dict.fromkeys(ids))
  self._links12=links;self._key12=k;return links
 def cluster(self,key,**cut):
  links=self.identities(**cut)
  paths={key:[]};queue=[key]
  for t in queue:
   for u,r in links.get(t,{}).items():
    if u not in paths:paths[u]=paths[t]+r;queue.append(u)
  return paths
 def receipt(self,ids):
  return [dict(self.db.execute('SELECT * FROM records WHERE id=?',(i,)).fetchone())for i in sorted(set(ids))]
 def contexts(self,entity=None,operator=None,mode=None,**cut):
  where,args=self.visible(**cut)
  if entity:
   keys=tuple(self.cluster(entity,**cut))
   where+=' AND (f.rec,f.occ) IN (SELECT rec,occ FROM argument11 WHERE entity IN ('+','.join('?'for _ in keys)+'))';args+=keys
  if operator:where+=' AND f.op=?';args+=operator,
  if mode:where+=' AND w.mode=?';args+=mode,
  sql='SELECT r.id,r.owner,r.tick,r.seq,r.offset,f.body,w.body AS lens FROM frame11 f JOIN worlds12 w ON f.rec=w.rec AND f.occ=w.occ '+JOIN+'WHERE '+where+' ORDER BY r.tick,r.seq,r.id,f.occ'
  for row in self.db.execute(sql,args):
   d=dict(row);d['world']=World.load(json.loads(d.pop('lens')));d['event']=Event.restore(json.loads(d.pop('body')));yield d
 def timeline(self,entity,axis=None,*,kind=None,inverse=False,**cut):
  paths=self.cluster(entity,**cut);rows=[]
  for name,links in paths.items():
   for row in super().timeline(name,axis,kind=kind,inverse=inverse,**cut):
    row['identity_evidence']=links;rows.append(row)
  rows.sort(key=lambda x:(x['tick'],x['seq'],x['rec']))
  # Calendar order supersedes discourse order only for comparable dated observations.
  if kind=='state' and len(rows)>1:
   dates=[self.db.execute('select stamp from dates12 where rec=?',(x['rec'],)).fetchone()for x in rows]
   if all(dates) and len({bool(r[0]//10000)for r in dates})==1 and len({r[0]for r in dates})==len(dates):
    ordered=sorted(zip([r[0]for r in dates],rows),key=lambda z:z[0])
    rows=[dict(x,calendar=t)for t,x in ordered]
  yield from rows
 def recall(self,key,axis,when,**cut):
  result=super().recall(key,axis,when,**cut)
  if not result:return
  val,status,refs=result
  used={x['id']for x in refs};ids=[]
  for row in self.timeline(key,axis,kind='state',**cut):
   if row['rec']in used:ids.extend(row['identity_evidence'])
  return val,status,refs+self.receipt(set(ids)-used)
