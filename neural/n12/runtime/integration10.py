"""The chart and recognizer submit uncommitted readings to a single comparison."""
import numpy as np
from english10 import scene,goal,branch,native,options,vector,params,scores,observed
from semantic_math.competition10 import choose,evidence_sites
from neuro_infer import surface
from grounded5 import Chart
from predictive9 import default,make,infer
from scoring import norm
from semantic_math.validation9 import validate
from context12 import classify,plan,complete
from semantic_math.worlds12 import can_read
from preference12 import confidence

def protect(d,info,missing,delta):
 if missing:return 'missing premise'
 if delta or info.get('feedback')or info.get('portable'):return 'lesson'
 if d.get('state') in ('disputed','contradicted','scoped','pending')or d.get('disputes'):return 'signed restriction'
 if d.get('operation') or info.get('validation')=='constrained':return 'structured constraint'
 if any(d.get(k) for k in ('references','reference_groups','alternatives')):return 'competing references'
 if info['review']['decision']in ('dependency','reference','protected','deferred','no question','boundary','no anchor'):return 'unsupported request'

def compare(reader,p,ev,memo,value,sites,scope,protected=None,choices=None,probs=None):
 chart=memo.get('chart')
 if chart is None:chart=Chart([(e['id'],e['raw'])for e in ev])
 offsets={e['id']:e['meta']['start']-ev[0]['meta']['start']for e in ev}
 bank=reader.experience.model if reader.experience is not None and scope=='local'and (not memo.get('historical9')or reader.experience.pinned)else default()
 doc=scene(chart.clauses,offsets,bank);g=goal(p.q)
 i,j,_=p.spans[0]
 a=branch(p,doc,g,i,j,surface(p,i,j),'neural',chart)
 b=native(p,doc,g,value,sites,chart)
 branches=[a,b]
 target,_=plan(p.q)
 context=dict(request=target.record())
 if not choices and a.get('live') and a.get('occurrence') is not None and a.get('site')==a['record']:
  clause=doc.clauses[a['record']]
  occurrence=a['occurrence']
  if type(occurrence)==int and 0<=occurrence<len(clause.tag):
   event0=doc.situation.by_site.get((a['record'],occurrence))
   source=classify(clause,occurrence,event0.mode if event0 else a.get('reach','clear'))
   context['source']=source.record()
   ref=not a.get('operator_fit') and a['local'] and bool(g.keys)
   context['reference']=bool(ref)
   context['readable']=can_read(source,target,'reference'if ref else 'assertion',a['local']or a.get('operator_fit'),a['validation'])
 situation=doc.situation;req=g.request11
 frame=dict(events=len(situation.events),changes=len(situation.changes),state='no frame',partial=0)
 if req:
  state,yes,partial,no=situation.match(req)
  frame.update(state=state,partial=len(partial),fixed=req.fixed,roles=req.roles,open=req.open,operators=req.operators,
     positive=[(e.site,e.index,x.entity)for e,x in yes],negative=[(e.site,e.index,x.entity)for e,x in no])
  if state=='matched':
   event,answer=yes[0]
   whole=complete(doc.clauses[event.site],event).unique(answer.role)
   if whole:answer=whole
   frame.update(value=answer.surface,sites=event.sources(),basis=answer.basis,occurrence=event.index,slot=answer.role,
                start=offsets[answer.site]+answer.start,end=offsets[answer.site]+answer.end,record=answer.site)
   if p.text[frame['start']:frame['end']]!=frame['value']:frame['state']='address mismatch'
   if a.get('live')and a['record']==frame['record']:
    left,right=a['range']
    if left<=frame['start']<frame['end']<=right and p.text[left:right]==a['text']:
     frame.update(value=a['text'],start=left,end=right,basis='shared extent')
 if choices and probs is not None:
  arr,opts=options(p,doc,g,choices,probs)
  for v in opts:
   if v.get('identity'):
    v['validation'],v['witnesses']=validate(v['operator'],v['role'],v['identity'],observed(chart,v['record']))
  branches+=opts
  arr-=arr.mean(0,keepdims=True)
  prior=float(params()['optprior'])*np.log(np.asarray(probs).clip(1e-8))
  kind='opt'
 else:
  arr=[vector(a),vector(b)];prior=0.;kind='sq'
 alternatives={}
 if (not choices and not protected and a.get('live') and len(p.spans)>1
      and p.spans[0][2]-p.spans[1][2]<=5):
  pool=make(p,None,None,doc,bank)
  if pool and norm(pool.items[0][3])==norm(a['text']):
   for mask in (reader.joint=='masked',):
    logits=infer(pool,'sq',not mask);j0=int(logits.argmax())
    if not j0:continue
    u,h=pool.ranges[j0]
    item=branch(p,doc,g,u,h,pool.items[j0][3],'alternative',chart)
    item.update(margin=float(logits[j0]-logits[0]),span=[u,h],index=j0)
    alternatives[mask]=item
 if choices and len(choices)!=4 and not protected:protected='variable choices'
 def vote(mask):
  s=prior+scores(arr,kind,mask)
  items=branches+([alternatives[mask]] if mask in alternatives else [])
  return choose(items,s,protected=protected,choices=kind=='opt'),[round(float(t),6)for t in s]
 decision,weights=vote(reader.joint=='masked')
 if not choices and not protected and reader.joint!='untrained' and norm(a['text'])!=norm(b['text']):
  if b.get('live') or a.get('reach') in ('denied','hypothetical','reported'):
   trust=confidence(*arr);context['trust']=trust
   if context.get('readable') and a.get('identity') and trust[0]>trust[1] and decision['action']=='defer':
    decision=dict(action='neural',reason='contextual evidence')
 if (reader.joint=='masked')in alternatives:branches.append(alternatives[reader.joint=='masked'])
 if not protected and frame['state']=='matched':
  if not choices and frame['slot'] in ('actor','patient','place','destination','time'):
   decision=dict(action='frame',reason='unique complete occurrence')
  elif choices:
   matches=[j for j,t in enumerate(choices)if norm(t)==norm(frame['value'])]
   if len(matches)==1:decision=dict(action='rank',index=matches[0],reason='unique complete occurrence')
 elif decision['action']=='alternative':
  # Do not displace an existing binding merely on agreement with a different surface fragment.
  alt=branches[-1]
  if alt.get('event')!='matched' and not (alt.get('margin',0)>.5 and (alt.get('joined') or (alt.get('role_fit')and not a.get('role_fit')))):
   decision=dict(action='defer',reason='alternative has no independent match')
 return dict(phase='before binding',branches=branches,request=dict(roles=sorted(g.want),operators=g.verbs,fixed=sorted(g.need.fixed)),
   weights=weights,decision=decision,frame11=frame,context12=context,disagree=bool(norm(a['text'])!=norm(b['text'])),base=ev[0]['meta']['start'])
