"""Audit of all primary SQuAD disagreements. Alternative scores never affect packaged reader replies."""
from run9 import *
from collections import Counter
from scoring import norm
from grounded5 import Chart
from semantic_math.validation9 import validate
from neuro_infer import predict
from predictive9 import make,infer as score,render,default
import integration9
from prose import split
check()
mon=sys.monitoring
reader=Reader()
def probe(row):
 q=row['q'];text=row['text']
 m=Machine();m.retain(text);prev=m.dump()
 hit=[]
 def hook(code,line):hit.append(line)
 mon.use_tool_id(4,'gate')
 mon.register_callback(4,mon.events.LINE,hook)
 code=integration9.decide.__code__
 mon.set_local_events(4,code,mon.events.LINE)
 try:z=reader.read(m,q)
 finally:
  mon.set_local_events(4,code,0);mon.free_tool_id(4)
 assert m.dump()==prev
 records=[(e['id'],e['raw'])for e in m._log]
 chart=Chart(records)
 doc=render(chart.clauses,{e['id']:e['meta']['start']for e in m._log})
 p=predict(text,q,pair=True)
 batch=make(p,None,None,doc,default());s=score(batch,'sq')
 def item(i):
  c=batch.audit[i];sites=[]
  value,sites=validate(c['predicate'],c['role'],c['identity'],((x.site,x.literal,x.positive)for x in chart.facts))
  return dict(**c,span=batch.items[i][3],index=i,score=float(s[i]),status=value,sites=sites)
 return dict(gate=hit[-1]if hit else 'outside',raw=z.metrics.get('neural'),actual=z.reply.a if z.reply.status=='guess'else '',candidates=[item(i)for i in range(len(s))],winner=int(s.argmax()))
summary={}
with (F/'gates.jsonl').open('w')as f:
 for r,b,z in zip(dataset('sq'),load(B/'n8-sq.jsonl'),load(F/'n9-sq.jsonl'),strict=True):
  raw=metric(b['meta'].get('neural')or '',r['refs'])[0]
  key='lost'if raw and not b['exact']else 'saved'if not raw and b['exact']else 'addedLoss'if raw and not z['exact']else None
  if not key:continue
  a=probe(r)
  assert a['actual']==z['answer'] and a['raw']==b['meta']['neural']
  c=summary.setdefault(key,Counter());cand=a['candidates'];winner=cand[a['winner']];base=cand[0]
  c['n']+=1;c['exit.'+str(a['gate'])]+=1;c['validation.'+base['status']]+=1
  c['top_matches']=c['top_matches']+int(norm(base['span'])==norm(a['raw']))
  c['old_in_candidates']+=int(any(norm(b['answer'])==norm(x['span']) for x in cand))
  c['any_valid_candidate']+=int(any(metric(x['span'],r['refs'])[0] for x in cand))
  c['pre_gate_top_correct']+=int(metric(winner['span'],r['refs'])[0])
  c['role_fit']+=int(base['role_fit']);c['predicate_fit']+=int(base['predicate_fit'])
  c['linked']+=int(any(k in base['branch']for k in ('future','previous')))
  print(json.dumps(dict(id=r['id'],cohort=key,prior=b['answer'],**a),default=str),file=f)
print(summary)
(F/'gates.json').write_text(json.dumps(summary,indent=1))
