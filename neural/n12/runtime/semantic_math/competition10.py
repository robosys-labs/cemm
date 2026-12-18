"""Alternative port assignments on an attributed, read-only cut. No linguistic features."""
from collections import defaultdict
from dataclasses import dataclass
from bisect import bisect_left,bisect_right
@dataclass(frozen=True)
class Need:
 operators:set
 roles:set
 fixed:set
 context:str='reading'

class Context:
 def __init__(self,steps,memory):
  self.frames=defaultdict(list)
  self.memory=memory
  self.time=defaultdict(list)
  self.at=defaultdict(set)
  for x in steps:
   self.frames[x.context,x.site,x.occurrence].append(x)
   if x.reach=='clear' and x.identity:
    self.time[x.context,x.identity].append(x)
    self.at[x.context,x.site].add(x.identity)
  self.index={}
  for k,z in self.time.items():
   z.sort(key=lambda t:(t.site,t.occurrence))
   self.index[k]=[t.site for t in z]
 def examine(self,x,goal):
  if not x or x.context!=goal.context:return dict(state='missing port')
  frame=self.frames.get((x.context,x.site,x.occurrence),())
  others={s.identity for s in frame if s.reach=='clear' and s.operator==x.operator and s.identity and s!=x}
  fixed=goal.fixed-{x.identity}
  op=x.operator in goal.operators
  role=x.role in goal.roles
  bound=fixed&others
  active=x.reach=='clear' and bool(x.identity)
  state=x.reach if not active else 'aligned' if op and role and fixed and fixed<=others else 'partial' if op or role or bound else 'unresolved'
  out=dict(site=x.site,occurrence=x.occurrence,operator=x.operator,role=x.role,identity=x.identity,kind=x.kind,reach=x.reach,
           operator_fit=op,role_fit=role,joined=sorted(bound),unfilled=sorted(fixed-others),state=state)
  if not active:return out
  key=x.context,x.identity
  out['kind_prior']=self.memory.forecast('kind',x,x.kind)
  sites=self.index.get(key,[])
  for name,i in [('previous',bisect_left(sites,x.site)-1),('future',bisect_right(sites,x.site))]:
   if not 0<=i<len(sites):continue
   y=self.time[key][i]
   out[name+'_site']=y.site
   out[name+'_role']=y.role
   out[name+'_matches']=sorted(fixed&self.at[x.context,y.site])
   out[name]=self.memory.forecast(name,x,y.role)
  return out

def evidence_sites(branch):
 return sorted(set(branch[t]for t in ('site','previous_site','future_site')if branch.get(t)))
def eligible(branch):
 return (branch.get('reach') in ('clear','qualified') and branch.get('validation') not in ('denied','conflict','incomplete')
    and branch.get('live',False) and bool(branch.get('identity')))

def check_event(branch,goal,observations):
 """All requested participants must coincide on one observed event.
 Separate observations of the same predicate cannot be spliced into a proof."""
 if not branch.get('operator_fit') or not branch.get('role_fit'):return 'unmatched'
 remaining=goal.fixed-{branch['identity']}
 if not remaining:return 'incomplete'
 signs=set()
 for where,op,args,positive in observations:
  if where!=branch['site'] or op!=branch['operator']:continue
  if branch['identity'] not in args.get(branch['role'],set()):continue
  others=set().union(*(v for k,v in args.items() if k!=branch['role']))
  if remaining<=others:signs.add(bool(positive))
 return 'conflict' if len(signs)>1 else 'matched' if True in signs else 'denied' if signs else 'incomplete'

def choose(branches,estimates,*,protected=None,choices=False):
 """Signed constraints precede preference. Unknown readings remain tentative."""
 if protected:return dict(action='protect',reason=protected)
 a,b=branches[:2]
 if choices:
  order=sorted(range(len(estimates)),key=lambda i:-estimates[i])
  i=order[0];proposal=branches[i+2]
  initial=max(branches[2:],key=lambda t:t['probability'])
  if i!=initial['index']:
   # A new order requires a reason in the observed world, beyond a model score.
   def connection(t):
    return (int(t['validation']=='supported'),int(t.get('operator_fit',False)),
     len(t.get('joined',[])),len(t.get('future_matches',[]))+len(t.get('previous_matches',[])),int(t.get('role_fit',False)))
   if not eligible(proposal) or connection(proposal)<=connection(initial):
    return dict(action='rank',index=initial['index'],reason='no stronger binding')
  if proposal.get('validation') in ('conflict','denied','incomplete'):
   return dict(action='defer',reason='contested option')
  return dict(action='rank',index=i,reason='joint order')
 if not eligible(a):
  return dict(action='defer',reason='incomplete or restricted port')
 supported=lambda r:eligible(r) and r.get('event')=='matched' and r.get('validation')=='supported'
 if supported(b) and not supported(a):return dict(action='native',reason='matched independent occurrence')
 if supported(a) and not supported(b):return dict(action='neural',reason='matched independent occurrence')
 for h in branches[2:]:
  if h.get('margin',0)<=.1 or not eligible(h) or not (h.get('local')or h.get('operator_fit')or h.get('role_fit')):continue
  if a.get('operator_fit') and a.get('role_fit') and not h.get('operator_fit') and not supported(h):continue
  if (h.get('record')==a.get('record') or h.get('operator_fit') or h.get('role_fit') or h.get('validation')=='supported'
      or h.get('local',0)>a.get('local',0)):
   return dict(action='alternative',reason='competing occurrence',index=h['index'],span=h['span'])
 if b.get('live') and estimates[1]>estimates[0]+.7 and b.get('operator_fit') and b.get('joined') and eligible(b):
  return dict(action='native',reason='competing participant')
 if (a['local'] or a.get('joined') or a.get('previous_matches') or a.get('future_matches')) and estimates[0]>max(-1.6,estimates[1] if b.get('live') else -1.6):
  return dict(action='neural',reason='anchored prediction')
 return dict(action='defer',reason='insufficient separation')
