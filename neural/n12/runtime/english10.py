"""English spans and chart observations enter one addressed context, before binding."""
from english9 import render,request,bound,steps,ROLES,KINDS
from dependency5 import lemma
from neuro_infer import content,ROOT
from alignment import qwords
from semantic_math.competition10 import Context,Need,check_event
from semantic_math.validation9 import validate
from semantic_math.completion import assess_scope
from english8 import review_scope
from predictive9 import default
from port_english9 import signature,cues,defaults
from scoring import norm
from functools import lru_cache
from bisect import bisect_right
from collections import defaultdict
import numpy as np,math,re

@lru_cache(1)
def params():
 with np.load(ROOT/'decisions10.npz',allow_pickle=False)as f:return dict(f)

from lex11 import terms,identity,canonical
from semantic_math.truth import atom,Literal
from decode11 import reconstruct,read_request
def words(t):return terms(t)
def plain(s):return {x for x in qwords(s) if x and x[0].isalnum()}
def scene(clauses,offsets,bank):
 doc=render(clauses,offsets)
 doc.world=Context([node[0]for node in doc.index.values()],bank)
 doc.offsets=offsets
 doc.sites=sorted(offsets,key=offsets.get);doc.starts=[offsets[j]for j in doc.sites]
 doc.clauses=clauses
 doc.situation=reconstruct(clauses,doc.index)
 return doc
def goal(q):
 g=request(q);g.text=q
 g.fixed=g.keys
 g.need=Need(set(g.verbs),g.want,g.fixed-set(g.verbs))
 g.request11=read_request(g.clause)
 return g
def site(doc,a):
 i=bisect_right(doc.starts,a)-1
 return doc.sites[i] if i>=0 else None
def observed(chart,u):
 # The legacy solver keeps an older lexical ABI. Decode each observation from its
 # unique local predicate, never expand one truncated key to several operators.
 c=chart.clauses.get(u)
 if not c:return
 for x in chart.facts:
  if x.site!=u or x.literal.atom.operator!='op:event':continue
  args=dict(x.literal.atom.args);old=args.get('role:predicate')
  hits=[j for j,t in enumerate(c.tag) if t.startswith('V') and lemma(c.w[j])==old]
  if len(hits)!=1:continue
  i=hits[0];args['role:predicate']=canonical(c.w[i],c.tag[i])
  yield u,Literal(atom('op:event',**args)),x.positive
def branch(p,doc,g,i,j,text,origin,chart=None):
 a,b=p.ms[i].start(),p.ms[j].end()
 node=bound(doc,p.ms,i,j);x=node[0] if node else None
 v=doc.world.examine(x,g.need)
 u=site(doc,a);c=doc.clauses.get(u)
 live=bool(c and site(doc,b-1)==u and b<=doc.offsets[u]+len(c.raw))
 v.update(origin=origin,text=text,live=live,range=[a,b],record=u,validation='unknown',local=0)
 if live:
  v['local']=len((g.fixed-words(text))&plain(c.raw))
  if x and x.site==u:
   f=review_scope(c,a-doc.offsets[u],b-doc.offsets[u],g.words)
   if f:
    reach=assess_scope(f[0],f[1],f[2])
    if reach!='clear' or x.reach=='clear':v['reach']=reach
   if g.request11:
    v['frame']=doc.situation.by_site.get((x.site,x.occurrence)) is not None
   if chart is not None:
    v['validation'],v['witnesses']=validate(x.operator,x.role,x.identity,observed(chart,u))
    def observations():
     for uid,lit,sign in observed(chart,u):
      args={k.split(':',1)[1]:z for k,z in lit.atom.args}
      op=args.pop('predicate',None)
      yield uid,op,{k:plain(z) for k,z in args.items()},sign
    v['event']=check_event(v,g.need,observations())
    if v['event']in ('denied','conflict'):v['validation']=v['event']
 model=defaults().forecast(cues(g.text),signature(text,node,set(g.words)&set(qwords(text))))
 v['request']=model[1::2]
 v['support']=max(float(p.support[i]),float(p.support[j]))
 v['boundary']=float(p.start[i]+p.end[j])
 v['extent']=j-i+1
 return v
def locate(p,text,sites,doc):
 if not text:return None
 spans=[]
 for match in re.finditer(re.escape(text),p.text,re.I):
  a,b=match.span()
  if (a and p.text[a-1].isalnum())or (b<len(p.text)and p.text[b].isalnum()):continue
  if sites and site(doc,a)not in sites:continue
  i=next((i for i,t in enumerate(p.ms)if t.start()==a),None)
  j=next((j for j,t in enumerate(p.ms)if t.end()==b),None)
  if i is not None and j is not None:spans.append((i,j))
 return max(spans,key=lambda pair:float(p.support[pair[0]]),default=None)
def native(p,doc,g,text,sites,chart=None):
 pair=locate(p,text,sites,doc)
 if pair:return branch(p,doc,g,*pair,text,'native',chart)
 return dict(origin='native',text=text,state='unlocated' if text else 'open',live=False,validation='unknown',sources=list(sites))
def vector(v):
 z=[v.get('live',False),v.get('operator_fit',False),v.get('role_fit',False),min(4,len(v.get('joined',()))),min(5,v.get('local',0)),
    v.get('support',0),v.get('boundary',0),min(20,v.get('extent',0))/10,v.get('reach')=='clear',
    *[int(v.get('role')==r)for r in ROLES],*[int(v.get('kind')==r)for r in KINDS]]
 forecasts=[*v.get('request',[0]*6),v.get('kind_prior',[0]*3)[2]]
 for name in ['previous','future']:
  forecasts.extend([name in v,v.get(name,[0]*3)[2],len(v.get(name+'_matches',[]))])
 return z+forecasts
def options(p,doc,g,opts,probs):
 forms=defaultdict(list)
 for i,t in enumerate(p.ms):forms[identity(t[0])].append(i)
 parts={s:plain(c.raw)for s,c in doc.clauses.items()}
 pieces=[words(t) for t in opts];arr=[];audit=[]
 for j,t in enumerate(opts):
  terms=pieces[j];focus=terms-g.fixed or terms
  others=set().union(*(u for k,u in enumerate(pieces)if k!=j))
  ix=[i for w in sorted(focus)for i in forms.get(w,())]
  hits=[(s,len(v&focus),len(v&g.fixed),len(v&focus-others))for s,v in parts.items()if v&focus]
  n=max(1,len(focus));size=max(1,len(g.fixed))
  inds=sorted(ix,key=lambda i:float(p.support[i]+p.start[i]+p.end[i]),reverse=True)
  v=branch(p,doc,g,inds[0],inds[0],t,'option') if inds else dict(origin='option',text=t,state='unlocated',live=False,validation='unknown')
  v['index']=j;v['probability']=float(probs[j]);audit.append(v)
  # Account for all lexical components on one occurrence. A word hit is not a proposition.
  v['component_count']=len(focus)
  v['missing_components']=sorted(focus-forms.keys())
  v['frame_overlap']=max((len(focus&{a.entity for a in ev.arguments}) for ev in doc.situation.events if ev.mode=='clear'),default=0)
  desc=[doc.world.examine(doc.index[p.ms[i].start()][0],g.need) for i in ix if p.ms[i].start()in doc.index]
  gain=lambda f:max((f(s)for s in desc),default=0)
  best=lambda f:max((f(b,c,d)for _,b,c,d in hits),default=0)
  avg=lambda s:sum(s)/max(1,len(s))
  weights=[max((float(p.support[i])for i in forms.get(w,())),default=0.)for w in sorted(focus)]
  arr.append([len(terms),len(terms&g.fixed),len(focus-others),len(focus&forms.keys())/n,len(ix)/n,
   best(lambda b,c,d:b)/n,best(lambda b,c,d:b*c)/n/size,best(lambda b,c,d:d*c)/size,len(hits),
   sum(b*c for s,b,c,d in hits)/n/size,gain(lambda x:x['operator_fit']),gain(lambda x:x['role_fit']),
   gain(lambda x:len(x['joined'])),gain(lambda x:x['state']=='aligned'),avg(weights),min(weights,default=0),
   sum(1 for w in focus if len(forms.get(w,()))==1)/n, float(norm(t)in norm(p.text)),len(terms&others)/n,
   v['frame_overlap']/n,*vector(v)])
 return np.asarray(arr,dtype='f'),audit
def scores(mat,mode,mask=False):
 w=params();x=(np.asarray(mat,'f')-w[mode+'mu'])/w[mode+'sd']
 if mask:x[...,-13:]=0
 return x.clip(-5,5)@w[mode+'w']
