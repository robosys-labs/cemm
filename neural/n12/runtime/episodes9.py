"""Translate source-owned English demonstrations into independently reversible transition histories."""
from collections import defaultdict
from dataclasses import dataclass
from grounded5 import Chart,val
from english8 import events,reporting
from english9 import request,steps
from dependency5 import lemma
from lex11 import canonical
from prose import split
from semantic_math.completion import assess_scope
from semantic_math.effects9 import Branch,Observation,History,resolve
from semantic_math.world9 import Memory
from predictive9 import default
import json
def decode(chart):
    trials=[]
    for c in chart.clauses.values():
        if reporting(c):continue
        for i,t in enumerate(c.tag):
            if not t.startswith('V')or c.dep[i]!='ROOT' or lemma(c.w[i])=='be':continue
            for z in events(c,lemma(c.w[i])):
                if z.head!=i or assess_scope({i},z.restrictions)!='clear':continue
                roles={key:next(p.value for p in z.ports if p.address==addr)for key,addr in z.frame.holes}
                entity=roles.get('role:patient');actor=roles.get('role:actor')
                j=c.child(i,'nsubj')
                # Never replace an unrecognized named subject with an arbitrary candidate.
                if not entity or not actor and (j is None or c.w[j] not in ('someone','somebody','they','he','she')):continue
                trials.append((c.site,canonical(c.w[i],c.tag[i]),entity,actor))
    if len(trials)!=1:return
    site,kind,item,actor=trials[0]
    features=defaultdict(list);prior=[];observed=[]
    for f in chart.facts:
        if f.literal.atom.operator!='op:state':continue
        name,field,value=[val(f.literal,key)for key in ('subject','dimension','value')]
        if name==item:
            (prior if f.site<site else observed).append((field,value,f.site,f.positive))
        elif f.site<site and f.positive:features[name,field].append((value,f.site))
    if len(prior)!=1 or not prior[0][-1]or not observed:return
    axis,initial,pre,_=prior[0]
    post=[z for z in observed if z[0]==axis and z[2]>site]
    if not post:return
    return kind,item,actor,features,axis,initial,pre,site,post
class Experience:
    """Owned observations only. Revision numbers belong to this journal, never a Machine cut."""
    def __init__(self,events=()):
        self.pinned=False
        self.log=[];self.sources={};self.model=Memory.load(default().dump())
        for x in events:
            if len(x)==1:self.withdraw(x[0])
            else:self.observe(*x)
    def observe(self,owner,text,scope='local',check=False):
        if self.pinned:raise ValueError('fixed history')
        if not owner or not scope or owner in self.sources or not isinstance(text,str)or not text.strip():raise ValueError('independent document required')
        chart=Chart([(i,t)for i,(_,t)in enumerate(split(text),1)])
        episode=decode(chart);row=None
        if episode:
            kind,item,actor,features,axis,initial,_,_,post=episode
            facts=[(field,v[0][0])for (name,field),v in features.items()if actor==name and len(v)==1]
            if len(facts)==1 and len(post)==1 and post[0][3]:
                field,x=facts[0]
                row=(kind,axis,initial,field,x,post[0][1])
        if not check and scope=='local':
            self.model.learn(owner,[z for c in chart.clauses.values()for _,z in steps(c)])
        self.sources[owner]=(scope,row,check)
        self.log.append([owner,text,scope,check])
        return row is not None
    def withdraw(self,owner):
        if self.pinned:raise ValueError('fixed history')
        if owner not in self.sources:raise ValueError('inactive origin')
        if owner in self.model.live:self.model.withdraw(owner)
        del self.sources[owner];self.log.append([owner])
    def dump(self):return json.dumps(self.log)
    @classmethod
    def load(cls,data,asof=None):
        entries=json.loads(data)
        if asof is not None and not 0<=asof<=len(entries):raise ValueError('invalid history')
        restored=cls(entries[:asof])
        restored.pinned=asof is not None
        return restored
    def explain(self,chart,q,choices,scope):
        case=decode(chart)
        if not case:
            # Endpoint changes alone cannot identify the missing participant of a withdrawn occurrence.
            req=request(q)
            if req.words[:1]!=['who'] or req.qualified:return
            relevant={(r[0],r[1],r[2])for ctx,r,check in self.sources.values() if r and not check and ctx==scope and r[0]in req.keys}
            for op,dimension,initial in sorted(relevant):
                if any(canonical(word,tag)==op for c in chart.clauses.values()for word,tag in zip(c.w,c.tag)):continue
                for target in sorted(req.keys):
                    entries=[f for f in chart.facts if f.literal.atom.operator=='op:state' and val(f.literal,'subject')==target and val(f.literal,'dimension')==dimension and f.positive]
                    if len(entries)>1 and val(entries[0].literal,'value')==initial:
                        return dict(pick=None,mode='unresolved',reason='missing occurrence',predicate=op,sites=sorted({f.site for f in entries}))
            return
        kind,item,actor,features,axis,initial,pre,site,post=case
        req=request(q)
        if actor or req.words[:1]!=['who'] or kind not in req.keys or item not in req.words or req.qualified:return
        by=defaultdict(list)
        for owner,(context,row,check)in self.sources.items():
            if context==scope and row and row[:3]==(kind,axis,initial):
                by[row[3]].append((owner,row[4],row[5],check))
        if len(by)!=1:return
        signal,rows=next(iter(by.items()))
        xs=sorted({x for _,x,_,c in rows if not c})
        ys={y for _,_,y,c in rows if not c}-{initial}
        if len(xs)!=2 or len(ys)!=1:return
        if any(x not in xs or y not in ys|{initial} for _,x,y,c in rows):return
        if any(value not in ys|{initial} for _,value,_,_ in post):return
        h=History(kind=kind)
        for owner,x,y,check in rows:
            (h.check if check else h.learn)(owner,x==xs[1],y!=initial)
        names={t.casefold():t for t in choices}if choices else {name:chart.surface_of([v[0][1]],name)for (name,field),v in features.items()if field==signal}
        if not 2<=len(names)<=8 or (choices and len(names)!=len(choices)):return
        slots=[]
        for name in names:
            vals=features.get((name,signal),[])
            if len(vals)!=1 or vals[0][0] not in xs:return
            slots.append(Branch(name,vals[0][0]==xs[1],vals[0][1]))
        obs=[Observation(value!=initial,i,scope,sign=sign)for _,value,i,sign in post]
        z=resolve(h,slots,obs,entity=item,context=scope)
        z.update(predicate=kind,slot='actor',signal_axis=signal,signal_domain=xs,effect_axis=axis,effect_domain=[initial,next(iter(ys))],
            sites=sorted({pre,site,*(s.source for s in slots),*(x.site for x in obs)}))
        if z['pick']:z['surface']=names[z['pick']]
        return z
