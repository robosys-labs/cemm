"""Reversible interpretation of unfilled roles. Never assert a guessed referent as a world fact."""
import json, math
from alignment import denied,PRON,MODAL
from grounded5 import literal,Assertion,val,label,scope_safe,usable,request,query,X,answer_rule,date
from dependency5 import lemma
from antecedent7 import mentions,slots,features,scores,group

GROUP={'he':'named','she':'named','her':'named','him':'named','it':'single','they':'plural','them':'plural'}
class Reviews:
    """Scoped, reversible error gradients. Retain feature vectors, never source or answer text."""
    def __init__(self):self.items={}
    def teach(self,z,tag,domain,accepted=False,role='patient'):
        a=z.metrics.get('projection',{}).get('binding7',{})
        x=[r for r in a.get('links',[]) if r['role']==role and r.get('eligible')==1 and 'features' in r]
        if not tag or not domain or tag in self.items or a.get('domain')!=domain or len(x)!=1 or a.get('outcome') not in ('resolved','uncertain','reviewed rejection'):
            raise ValueError('One reviewable interpretation and a new review ID required')
        r=x[0]
        self.items[tag]=[domain,a['scope'],r['key'],r['features'],int(accepted)]
    def reject(self,z,tag,domain,role='patient'):self.teach(z,tag,domain,False,role)
    def revoke(self,tag):del self.items[tag]
    def dump(self):return json.dumps(self.items,sort_keys=True,allow_nan=False)
    @classmethod
    def load(cls,s):
        z=cls();z.items=json.loads(s)
        if not isinstance(z.items,dict):raise ValueError('Invalid review')
        for d,c,k,x,y in z.items.values():
            if not d or not c or len(x)!=18 or not all(math.isfinite(a) and abs(a)<=1.01 for a in x) or y not in (0,1):raise ValueError('Invalid review')
        return z
    def correction(self,domain,scope,key,x):
        # Online logistic output with a radial basis on participant features.
        votes=[]
        for tag,(d,c,k,u,y) in sorted(self.items.items()):
            if (domain,scope,key)!=(d,c,k):continue
            distance=sum((a-b)**2 for a,b in zip(x,u))
            if distance<=2.5:votes.append((tag,y,math.exp(-distance*.5)))
        return [v[0] for v in votes],sum((2*y-1)*w*4 for _,y,w in votes),{v[1] for v in votes}

def safe(c):
    return scope_safe(c) and not denied(c.w) and not set(c.w)&(MODAL|{'without','no','neither','nor','cannot','unless','will','instead','maybe','never','possibly','whether','seems','seemed','suggested'})

def coordinated(prev,required):
    """A direct adjacent group supplies a single address only when both names are constrained."""
    if not prev or not safe(prev) or not required or prev.w.count('and')!=1:return
    if any(t in ('NNS','NNPS') or w in ('they','them','we','us') for t,w in zip(prev.tag,prev.w)):return
    named=[i for i,t in enumerate(prev.tag) if t=='NNP']
    if len(named)!=2:return
    i,j=named
    if j!=i+2 or prev.w[i+1]!='and' or prev.w[i]==prev.w[j]:return
    if prev.dep[i]!='nsubj' or prev.dep[j]!='conj' or prev.head[j]!=i or prev.dep[prev.head[i]]!='ROOT':return
    if prev.w[i:j+1]!=required.split():return
    return i,j
def diagnose(chart,req):
    if not req or req[0]!='event':return
    _,role,args,kind=req
    events=[f for f in chart.facts if f.literal.atom.operator=='op:event' and val(f.literal,'predicate')==args['predicate']]
    if not events:return 'unparsed event'
    if not any(f.positive for f in events):return 'negative evidence'
    complete=[f for f in events if f.positive and all(val(f.literal,k) for k in (*args,role))]
    if not complete:return 'missing role'
    identity=[f for f in complete if all(val(f.literal,k)==v for k,v in args.items())]
    if not identity:return 'participant mismatch'
    if kind:return 'unresolved category'
    return 'incomplete projection'

def resolve(chart,rows,w,req,v,stats,scope,domain,bank):
    failure=diagnose(chart,req)
    if failure:stats['failed7']=failure
    if len(w)<3 or w[0] not in ('who','what','which','where','whom','when') or set(w)&(MODAL|{'unless','instead','without'}):return
    # Only the source can supply a predicate, even when the old chart lost every argument.
    verbs={lemma(t) for t in w[1:]}
    relevant=[]
    for c in chart.clauses.values():
        if not set(c.w)&GROUP.keys():continue
        for j,a,b in slots(c):
            if lemma(c.w[j]) not in verbs:continue
            if any(i is not None and c.w[i] in GROUP for i in (a,b)):relevant.append((c,j,a,b))
    if not relevant:return
    old=chart.events
    try:
        chart.events=old|{lemma(c.w[j]) for c,j,a,b in relevant}
        r=request(w,chart)
    finally:chart.events=old
    if not r or r[0]!='event':return
    _,answer,args,kind=r
    if answer not in ('actor','patient','place','time','year') or set(args)-{'predicate','actor','patient','place','time','year','partner','origin'}:return
    matches=[x for x in relevant if lemma(x[0].w[x[1]])==args['predicate']]
    if not matches:return
    stats['failed7']=failure or 'untranslated predicate'
    audit=stats['binding7']=dict(domain=domain,scope=scope,links=[],request=r,outcome='incomplete')
    short=len(rows)<=4 and sum(len(c.w) for c in chart.clauses.values())<=40
    def stop(reason):
        audit['outcome']=reason
        if reason in ('reviewed rejection','review conflict') or short and reason in ('no antecedent','ambiguous','denied','uncertain','participant mismatch','incomplete scope'):
            return [],'missing argument'
    if len(matches)>1:return stop('ambiguous')
    c,j,a,b=matches[0]
    if not safe(c):return stop('denied' if denied(c.w) else 'incomplete scope')
    if any(d in ('conj','relcl','ccomp','advcl','xcomp','cc') for d in c.dep):return stop('complex clause')
    if any(x.site!=c.site and val(x.literal,'predicate')==args['predicate'] for x in chart.facts):return stop('other events')
    # A gap or a change of polarity cuts off the search, including on historical replay.
    history={};block=set()
    for site in range(c.site-1,max(0,c.site-4),-1):
        prev=chart.clauses.get(site)
        if not prev or not safe(prev):break
        seen=list(mentions(prev))
        for h in seen:history.setdefault(h.name,h)
        for i,t in enumerate(prev.tag):
            if not group(t) or prev.dep[i] in ('compound','amod','npadvmod'):continue
            if prev.dep[i] in ('conj','poss','appos','pobj','nsubj','dobj','nsubjpass','obj','dative') and not any(h.i==i for h in seen):
                block.add(group(t))
    evidence=[];conditions=[];ev=dict(predicate=args['predicate']);resolved={}
    constraints=args.copy()
    for role,i,k in [('actor',a,b),('patient',b,a)]:
        if i is None:continue
        word=c.w[i]
        if word not in GROUP:
            value=label(c.chunk(i))
            if not usable(value):return stop('incomplete')
            ev[role]=value;resolved[role]=value
            chart.surface[c.site,value]=c.chunk(i,role=='patient')
            continue
        typ=GROUP[word]
        if role=='actor' and word=='they' and 'actor' in args:
            pair=coordinated(chart.clauses.get(c.site-1),args['actor'])
            if pair:
                marker='mention7:'+str(c.site)+'/'+str(i)
                ev[role]=marker;resolved[role]=args[role]
                source=literal('designation',subject=marker,name=args[role])
                evidence.append(Assertion(c.site-1,source))
                conditions.append(source)
                audit['links'].append(dict(role=role,token=i,site=c.site,prior=c.site-1,
                    heads=pair,method='explicit coordinated subject'))
                continue
        other=label(c.chunk(k)) if k is not None and c.w[k] not in GROUP else ''
        candidates=list(history.values())
        compatible=[h for h in candidates if h.group==typ and h.name!=other]
        record=dict(role=role,site=c.site,token=i,eligible=len(compatible))
        audit['links'].append(record)
        if not compatible:return stop('no antecedent')
        if typ in block or len(compatible)>1:return stop('ambiguous')
        h=compatible[0]
        if h.name in resolved.values():return stop('participant mismatch')
        x=features(h,role,c.w[j],other,c.site,typ,len(candidates))
        raw=float(scores([x])[0])
        key=[h.role,role,typ,min(3,c.site-h.site)]
        x=[round(float(t),5) for t in x]
        tags,adjust,votes=bank.correction(domain,scope,key,x) if bank else ([],0,set())
        record.update(key=key,prior=h.site,head=h.i,features=x,logit=round(raw,4),adjustment=round(adjust,4),tags=tags)
        if len(votes)>1:return stop('review conflict')
        if votes=={0}:return stop('reviewed rejection')
        if raw+adjust<0:return stop('uncertain')
        marker='mention7:'+str(c.site)+'/'+str(i)
        ev[role]=marker;resolved[role]=h.name
        category=args.get(role)
        if category and h.name!=category and getattr(chart,'types',{}).get(category)=={h.name}:
            conditions.append(literal('type',subject=h.name,category=category))
            constraints[role]=h.name
        chart.surface[h.site,h.name]=h.raw
        evidence.append(Assertion(h.site,literal('designation',subject=marker,name=h.name)))
        conditions.append(literal('designation',subject=marker,name=X if role==answer else constraints.get(role,h.name)))
    for p in c.children[j]:
        prep=c.w[p]
        if prep not in ('at','in','on','to','near','with','from','during'):continue
        i=c.child(p,'pobj')
        if i is None or c.child(i,'conj','prep','relcl') is not None:continue
        value=label(c.chunk(i))
        if not usable(value):continue
        field='time' if date(c.w[i]) else {'with':'partner','from':'origin'}.get(prep,'place')
        if field=='place' and field in args and prep not in w:return stop('participant mismatch')
        if field in ev:return stop('ambiguous attachment')
        ev[field]=value
        if field=='time' and c.w[i].isdigit():ev['year']=c.w[i]
        chart.surface[c.site,value]=c.chunk(i)
    if answer not in ev or not set(args)<=set(ev):return stop('missing role')
    if any(resolved.get(k,ev[k])!=t for k,t in constraints.items()):return stop('participant mismatch')
    if kind:conditions.append(literal('type',subject=X,category=kind))
    terms=ev.copy()
    if not terms[answer].startswith('mention7:'):terms[answer]=X
    rule=answer_rule('participant-recovery',[literal('event',**terms),*conditions])
    evidence.append(Assertion(c.site,literal('event',**ev)))
    # Only attributed source occurrences enter the transient projection. No learned score is a premise.
    n=len(chart.facts)
    try:
        chart.facts.extend(evidence)
        result=query(chart,w,('recovery',None,[rule],None),v)
    finally:del chart.facts[n:]
    if result and len(result)==3:
        if len(result[1])<2:return stop('missing dependency')
        audit['outcome']='resolved'
        result[2]['hypothesis']='participant interpretation'
        return result
    return stop('unresolved category' if kind else 'failed projection')
