"""Store whole occurrences with independently addressable participants and evidence."""
import json
from .frames11 import Event
from .history10 import JOIN

class Archive:
 @staticmethod
 def admissible(change,agents,direct):
  # Type evidence is provisional and scoped to the same atomic source.
  # Keep disputed interpretations in the occurrence log, outside the state index.
  if not direct:return False
  actor=change.source.unique('actor')
  if change.field=='holder':
   return actor.kind=='named' and change.value.kind=='named'
  if change.field=='location':
   return change.value.entity not in agents and actor.entity!=change.value.entity
  return True
 def initialize_frames(self):
  self.db.executescript("""
  CREATE TABLE IF NOT EXISTS frame11(rec INTEGER REFERENCES records(id),occ INTEGER,op TEXT,mode TEXT,body TEXT,PRIMARY KEY(rec,occ));
  CREATE INDEX IF NOT EXISTS concept11 ON frame11(op,rec);
  CREATE TABLE IF NOT EXISTS argument11(rec INTEGER,occ INTEGER,role TEXT,entity TEXT,
   FOREIGN KEY(rec,occ) REFERENCES frame11(rec,occ));
  CREATE INDEX IF NOT EXISTS participant11 ON argument11(entity,rec,occ);
  """)
 def store(self,owner,rows,scope):
  # Resume the producer immediately after each parent insert, inside its transaction.
  def source():
   for row,events in rows:
    yield row
    if not events:continue
    rec,=self.db.execute('SELECT id FROM records WHERE owner=? AND tick=? AND seq=?',(owner,row[0],row[1])).fetchone()
    for e in events:
     self.db.execute('INSERT INTO frame11 VALUES(?,?,?,?,?)',(rec,e.index,e.operator,e.mode,json.dumps(e.record(),separators=(',',':'))))
     self.db.executemany('INSERT INTO argument11 VALUES(?,?,?,?)',((rec,e.index,a.role,a.entity)for a in e.arguments if a.entity))
  return self.ingest_records(owner,source(),scope)
 def occurrences(self,entity=None,operator=None,**cut):
  where,args=self.visible(**cut)
  if entity:
   where+=' AND (f.rec,f.occ) IN (SELECT rec,occ FROM argument11 WHERE entity=?)';args+=entity,
  if operator:where+=' AND f.op=?';args+=operator,
  for r in self.db.execute('SELECT r.id,r.owner,r.tick,r.seq,r.offset,f.body FROM frame11 f'+JOIN+'WHERE '+where+' ORDER BY r.tick,r.seq,r.id,f.occ',args):
   z=dict(r);z['event']=Event.restore(json.loads(z.pop('body')));yield z
 def support(self,row,event):
  # All borrowed arguments are strictly local to this observation.
  return [dict(self.db.execute('SELECT * FROM records WHERE owner=? AND tick=? AND seq=?',(row['owner'],row['tick'],site)).fetchone())for site in event.sources()]
 def recall(self,key,axis,when,**cut):
  history=list(self.transitions(key,axis,**cut))
  if not history:return
  if when=='previous'and len(history)<2:return None,'unknown',[]
  at={'first':0,'previous':-2,'current':-1}[when]
  transition=history[at];value=transition['after']
  support={};value_text=value
  for t in ([transition,history[-1]]if when=='previous'else [transition]):
   for r in t['evidence']:
    support[r['rec']]=dict(self.db.execute('SELECT * FROM records WHERE id=?',(r['rec'],)).fetchone())
    for z, in self.db.execute('SELECT body FROM frame11 WHERE rec=?',(r['rec'],)):
     event=Event.restore(json.loads(z))
     if event.mode!='clear':continue
     for a in event.arguments:
      if a.entity==value:value_text=a.surface
     for u in self.support(r,event):support[u['id']]=u
  return (value_text if value else None),'observed'if value else 'unresolved',sorted(support.values(),key=lambda x:(x['tick'],x['seq'],x['id']))
