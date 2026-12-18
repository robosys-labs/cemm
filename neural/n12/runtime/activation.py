"""Question-local use of independent descriptions and provisional Session examples."""
from collections import defaultdict
from dataclasses import dataclass
from alignment import key,marked,BE,NEG,MODAL,PREP,AUX,JOIN
from observations import surface,restricted,bounds
from nucleus.validation import unify

@dataclass(frozen=True)
class Basis:
    ports:tuple
    ids:tuple
    guard:str
    strength:float

def heads(text):
    return tuple(key(t) for t in text.split())

def classify(s,source,entity,goal,*,prior=True):
    """Keep each supported reading and its scope. Analogy never enters the observation index."""
    if not goal:return
    edges=s.index[source]
    if denied_type(s,source,entity,goal):return
    known=[(p,ids) for r,x,p,ids in edges if r[0]=='kind' and x.key==entity and not restricted(p)]
    for p,ids in known:
        if heads(p.label)[-len(goal):]==goal:
            yield Basis((p,),ids,'same participant under the full nominal description',4)
        elif len(goal)>1 and heads(p.label)==goal[-1:]:
            for adj,other in known:
                if adj.site!=p.site or adj.r>=p.l:continue
                w=s.charts[s.owner[p.site]]
                if [t.form for t in w[adj.r+1:p.l]]!=['and']:continue
                if heads(adj.label)[:-1][-len(goal)+1:]==goal[:-1]:
                    yield Basis((adj,p),ids,'possible shared modifier within a coordinated description',2)
    if not prior or len(goal)!=1:return
    table=s.learned(source)
    for r,x,y,ids in edges:
        if r[0]=='event' and entity in (x.key,y.key):
            op,slot=r[1],int(y.key==entity)
        elif r[0]=='kind' and x.key==entity and not restricted(y) and len(y.label.split())>1:
            op,slot=y.label.split()[-2],2
        else:continue
        for e in table.get((op,slot),()):
            if not s.spend():return
            if entity in (e.participant.key,e.other.key) or set(e.sites)&set(ids):continue
            if key(e.head)!=goal[0]:continue
            yield Basis((x,y,e.participant,e.other,e.description),ids+e.sites,
                        'conditional analogy from '+op+' with the original role and modifiers',1)

def denied_type(s,source,entity,goal):
    return any(r[0]=='kind' and x.key==entity and heads(y.label) in (goal,goal[-1:])
               for r,x,y,ids in s.blocked[source])

def plan(q):
    if (not set(q)&(NEG|MODAL) and len(q)>=5 and any(t in ('what','which') for t in q[2:-1])):
        j=next(k for k,t in enumerate(q) if k>=2 and t in ('what','which'))
        if 1<=len(q)-j-1<=4 and not set(q[j+1:])&(AUX|PREP|{'and','or'}) and 'born' not in q:
            return 'description',tuple(map(key,q[j+1:])),None,tuple(q[:j])
    if len(q)>=7 and not set(q)&(NEG|MODAL) and q[0] in ('which','who','what') and q.count('or')==1:
        if not set(q)&{'older','younger','first','earlier','later','more','less','newer','last','born','died'}:
            return 'choice',tuple(q),None,None
    if 'how' in q and q[q.index('how'):q.index('how')+2]==['how','many'] and not set(q)&(NEG|MODAL):
        j=q.index('how')
        if j>=2 and q[j-1] in BE and j+5<len(q) and q[j+4] in ('of','from','to'):
            return 'measure',tuple(q[j+2:]),None,' '.join(q[:j-1])
    if len(q)<4 or set(q)&(MODAL|NEG|{'and','or','if'}):return
    prefix=q[:2] in (['in','what'],['in','which'])
    if prefix and q[2]=='year' and q[3] in BE and q[-1] in ('born','died') and len(q)>5:
        goal=[key(w) for w in q[4:-1] if w!='the']
        if goal and len(goal)<=3:return 'year',tuple(goal),('date','birth' if q[-1]=='born' else 'death'),None
    if q[-2:]==['born','in'] and q[0] in ('which','what') and q[2] in BE and len(q)>5:
        return 'place',(key(q[1]),),('place','birth'),' '.join(q[3:-2])
    if q[-4:-2]==['born','in'] and q[-2] in ('what','which') and len(q)>5 and q[-5] in BE:
        return 'place',(key(q[-1]),),('place','birth'),' '.join(q[:-5])
    if q[0] not in ('which','what') or q[1] in AUX|PREP:return
    if 'did' in q[2:5] and q.index('did')+2<len(q):
        j=q.index('did')
        if not set(q[1:j])&(AUX|PREP):
            return 'item',tuple(map(key,q[1:j])),('event',key(q[-1])),' '.join(q[j+1:-1])
    v=next((j for j in range(2,min(5,len(q)-1)) if marked(q[j])),None)
    if v and not set(q[1:v])&(BE|AUX|PREP) and q[v] not in ('born','died'):
        obj=q[v+1:]
        if obj[:1]==['the']:obj=obj[1:]
        if obj:return 'actor',tuple(map(key,q[1:v])),('event',key(q[v])),' '.join(obj)

def locations(s,source,origin,rel,goal):
    """Walk explicit containment only. A terminal name is a conditional type cue."""
    def walk(start,operation,seen,ports,sites):
        if not s.spend():return
        if len(seen)>=8:
            s.incomplete=True
            return
        for env,more in unify(s.index[source],[(operation,start,0)]):
            if not s.spend():return
            p=env[0]
            if p.key in seen:continue
            path=ports+[p]
            ids=sites+more
            if not denied_type(s,source,p.key,goal):
                if heads(p.label)[-1:]==goal:
                    yield surface(s,p),path,ids,'containment and a matching geographic name',3
                for ev in classify(s,source,p.key,goal,prior=False):
                    yield surface(s,p),path+list(ev.ports),ids+ev.ids,ev.guard,ev.strength
            yield from walk(p.key,('place','in'),seen|{p.key},path,ids)
    yield from walk(origin,rel,{origin},[],())

def apply(s,question,task,allow_analogy=True):
    from derivation import render
    kind,goal,rel,anchor=task
    if kind=='measure':return measure(s,question,goal,anchor)
    if kind=='choice':return choice(s,question,goal)
    if kind=='description':return description(s,question,goal,anchor)
    outputs=[]
    engaged=False
    rejected=[]
    rivals=set()
    for source,edges in s.index.items():
        origin=s.identity(anchor) if anchor else None
        if anchor and origin is None:continue
        if kind=='place':
            engaged|=any(r==rel and x.key==origin for r,x,y,ids in edges+s.blocked[source])
            outputs.extend(locations(s,source,origin,rel,goal))
            continue
        for r,x,y,sites in s.blocked[source]:
            if kind=='item':x,y=y,x
            if r==rel and (kind=='year' or y.key==origin):
                if kind=='year' and not list(classify(s,source,x.key,goal,prior=False)):continue
                engaged=True
                rejected.append(dict(text=surface(s,x),support=list(sites),state='contradicted'))
        for r,x,y,ids in edges:
            if kind=='item':x,y=y,x
            if r!=rel or (kind in ('actor','item') and y.key!=origin):continue
            if not s.spend():break
            if kind in ('actor','item'):
                engaged=True
                for e in s.learned(source).get((r[1],int(kind=='item')),()):
                    if not set(ids)&set(e.sites):rivals.add(e.head)
            if denied_type(s,source,x.key,goal):
                for k,a,b,n in s.blocked[source]:
                    if k[0]=='kind' and x.key==a.key and heads(b.label) in (goal,goal[-1:]):
                        rejected.append(dict(text=surface(s,x),support=list(ids+n),state='contradicted'))
                continue
            bases=list(classify(s,source,x.key,goal,prior=allow_analogy))
            if not bases:
                if kind in ('actor','item'):
                    outputs.append((surface(s,x),[x,y],ids,'participant type unresolved',.25))
                continue
            engaged=True
            value=surface(s,x) if kind in ('actor','item') else str(bounds(y.label)[0][0])
            for basis in bases:
                outputs.append((value,[x,y,*basis.ports],ids+basis.ids,basis.guard,basis.strength))
    if not engaged and not outputs:return
    reply=render(s,question,'typed '+kind,outputs)
    d=reply.details
    d['hypotheses']=rejected
    disputed=any(e['support'][-1] in h['support'] for e in s.issues for h in rejected)
    d['state']='disputed' if disputed else 'contradicted' if rejected and not outputs else 'unresolved'
    top=d['candidates'][:1]
    if top and top[0]['score']<1:
        reply.status='clarify'
        reply.a='Which participant fits the description?'
        d['validation']['mode']='withheld'
        d['answer_state']='unresolved'
    d['learned']=any('analogy' in c['assumption'] for c in top)
    d['acquisition']=dict(goal=goal,mode=kind,alternatives=sorted(rivals),basis=[c['support'] for c in top])
    return reply


class Recall:
    """Read-only question view of a single session. No answer or external labels."""
    def __init__(self,s,ctx,question,*,analogies=True):
        from alignment import qwords
        from prose import tag
        from observations import scoped
        self.session=s
        self.ctx=ctx
        self.query=qwords(question)
        self.terms={key(t) for t in self.query if tag(t)>=15}
        self.goals={key(t) for i,t in enumerate(self.query) if i and
                    self.query[i-1] in ('what','which','whose','how') and tag(t)>=15}
        self.qverbs={key(t) for t in self.query if marked(t)}
        self.analogies=analogies
        self.cache={}
        self.subjects=defaultdict(list)
        self.direct=defaultdict(list)
        self.mentions=defaultdict(list)
        self.edges=defaultdict(list)
        self.valid=set()
        self.index=defaultdict(list)
        self.starts={}
        self.names={}
        self.parent={}
        self.built=0
        self.checked=0
        if not ctx.words:return
        self.source=s.view.rows[ctx.words[0].site]['source']
        edges=s.index[self.source]
        for site,row in ctx.by_site.items():
            if not scoped(row) and not any(w.form in NEG for w in row):
                self.valid.add(site)
        for rel,x,y,sites in edges:
            if not s.spend():break
            if rel[0] not in ('event','place','date','kind','prop'):continue
            if rel[0]=='kind' and restricted(y):continue
            self.index[x.key].append((rel,x,y,sites))
            self.names[x.label]=x.key
            if rel[0] in ('event','place'):self.names[y.label]=y.key
            if x.site not in ctx.by_site:continue
            self.edges[x.site].append((rel,x,y,sites))
            self.direct[x.l,x.r].append((rel,x,y,sites,0))
            self.direct[y.l,y.r].append((rel,x,y,sites,1))
            if rel[0]=='date':
                self.direct[y.r,y.r].append((rel,x,y,sites,1))
            if rel[0] in ('kind','date','prop','place') and x.l-ctx.by_site[x.site][0].i<=1:
                self.subjects[ctx.block[x.site]].append(x)
        for k,group in ctx.blocks.items():
            self.starts[k]=group[0]
            # Topic is a local reference hypothesis, never a claim about a later time.
            for p in self.subjects[k]:
                if p.site==group[0]:
                    self.parent[k]=p
                    break
        self.built=sum(map(len,self.index.values()))

    def at(self,a,b):
        if (a,b) in self.cache:return self.cache[a,b]
        from derivation import describe
        s,w=self.session,self.ctx.words
        site=w[a].site
        if w[b].site!=site or not s.spend():return {}
        self.checked+=1
        label=' '.join(t.form.removesuffix("'s") for t in w[a:b+1])
        entity=self.names.get(label)
        out=[]
        def retain(rel,x,y,ids,role,guard,extra=()):
            if not s.spend():return
            slots=(x,y,*extra)
            terms=set(heads(y.label)) if rel[0]=='kind' else set()
            if rel[0]=='place':terms.update(heads(y.label))
            if rel[0]=='date':terms.update((rel[1],key('born' if rel[1]=='birth' else 'died')))
            if rel[0]=='event':terms.add(rel[1].split()[0])
            if extra:terms.add(key(extra[-1].label.split()[-1]))
            shared=sorted(self.terms&terms)
            out.append(dict(relation=rel,role=role,guard=guard,shared=shared,
                            matched=bool(self.goals&terms),support=list(dict.fromkeys((site,*ids))),
                            inputs=[describe(s,p) for p in slots]))
        for r,x,y,ids,role in self.direct[a,b]:
            retain(r,x,y,ids,role,'retained description')
        if site in self.valid and entity and entity[0]!='occurrence':
            for r,x,y,ids in self.index[entity]:
                if x.site!=site and r[0]=='kind':
                    retain(r,x,y,ids,0,'possible recurring identity')
        if self.analogies and entity and site in self.valid:
            for rel,x,y,ids,role in self.direct[a,b]:
                if rel[0]=='event':
                    op=rel[1]
                elif rel[0]=='kind' and role==0 and len(y.label.split())>1:
                    op=y.label.split()[-2]
                    role=2
                else:continue
                for e in s.learned(self.source).get((op,role),()):
                    if not s.spend():break
                    goal=(key(e.head),)
                    if (goal[0] not in self.terms or entity in (e.participant.key,e.other.key)
                        or set(ids)&set(e.sites) or denied_type(s,self.source,entity,goal)):continue
                    retain(rel,x,y,ids+e.sites,role,'conditional role analogy',
                           (e.participant,e.other,e.description))
        if not out:
            self.cache[a,b]={}
            return {}
        out.sort(key=lambda z:(z['matched'],len(z['shared']),z['guard']!='conditional role analogy'),reverse=True)
        result=dict(out[0],alternatives=out[1:])
        self.cache[a,b]=result
        return result

    def features(self,a,b):
        """Evidence for the existing competition. All competing bindings stay accessible."""
        c=self.ctx
        w=c.words
        site=w[a].site
        k=c.block[site]
        p=self.parent.get(k)
        info=self.at(a,b)
        r=info.get('relation',('',''))
        topic=set(heads(p.label)) if p else set()
        span={key(t.form) for t in w[a:b+1]}
        others=set().union(*(set(heads(m.label)) for j,m in self.parent.items() if k!=j))
        other_terms=set().union(*(c.terms[t] for j,m in self.parent.items() if k!=j for t in [m.site]))
        match=info.get('shared',[])
        return [bool(info),info.get('role',-1),len(match),info.get('matched',False),
                len(info.get('support',[])),info.get('guard')=='conditional role analogy',
                *[r[0]==t for t in ('kind','event','date','place','prop')],
                len(self.edges[site]),len(self.goals&span),len(self.goals&c.terms[site]),
                len(topic),len(span&topic),bool(topic and span==topic),len(others&span),
                len(topic&self.terms),len(others&self.terms),len(other_terms&span),
                len(others&c.terms[site]),len(topic&other_terms),
                len(self.terms&c.terms[site]-topic),len(self.goals&other_terms),
                len(set(match)&self.qverbs),bool(topic and topic<=other_terms),bool(topic and topic<=self.terms)]

    def participant_features(self,a,b):
        from participant_features import ParticipantFeatures
        if not hasattr(self,'participants'):self.participants=ParticipantFeatures(self)
        return self.features(a,b)+self.participants.features(a,b)

def measure(s,question,goal,anchor):
    """Bind a quantity and its own unit, direction and reference, before ranking."""
    from itertools import groupby
    from observations import port,scoped
    from derivation import render
    from continuity import Context
    from alignment import qwords
    records=[]
    blocked=set()
    for doc,ws in s.charts.items():
        events=[s.view.rows[i] for i in s.owner if s.owner[i]==doc]
        context=Context(events,ws)
        links=context.links(question)
        s.incomplete|=context.incomplete
        for site,group in groupby(ws,key=lambda t:t.site):
            if not s.spend():break
            row=list(group)
            source=s.view.rows[site]['source']
            cop=next((i for i,w in enumerate(row) if w.form in BE),0)
            subject=port(s,row[:cop])
            if not subject:continue
            ids=(site,)
            ports=[subject]
            guard='same owner, measure and marked reference'
            if subject.key!=s.identity(anchor):
                for link in links.get(site,[]):
                    if link['via'].casefold()!=subject.label:continue
                    other=link['support'][1]
                    mention=next((port(s,g[i:i+len(anchor.split())]) for g in [context.by_site[other]]
                                  for i in range(len(g)) if [w.form for w in g[i:i+len(anchor.split())]]==anchor.split()),None)
                    if not mention:continue
                    ports.append(mention)
                    ids=tuple(link['support'])
                    guard+=' under a possible alias in the linked passage'
                    break
                else:continue
            for j,w in enumerate(row):
                if not s.spend():break
                if j<=cop or not w.raw.replace('.','',1).isdigit():continue
                if tuple(t.form for t in row[j+1:j+4])!=goal[:3]:continue
                tail=j+4
                while tail<len(row) and row[tail].raw[0].islower() and tail-j<6:tail+=1
                end=tail+len(goal[3:])
                if tuple(t.form for t in row[tail:end])!=goal[3:] or scoped(row[:end]):continue
                if any(t.form in ('before','after','but','or','than','over','under','between','approximately','about') for t in row[cop:j]):continue
                reference=port(s,row[tail:end],'reference')
                value=port(s,row[j:j+2],'quantity')
                sig=(source,subject.key,value.key,goal)
                if any(t.form in NEG for t in row[:end]):
                    blocked.add(sig)
                    continue
                records.append((sig,(surface(s,value),ports+[value,reference],ids,guard,1)))
    if not records and not blocked:return
    result=render(s,question,'qualified measure',[item for sig,item in records if sig not in blocked])
    result.details['acquisition']=dict(mode='qualified measure',blocked=len(blocked))
    return result

def choice(s,question,q):
    """Select only from the named competitors with explicit descriptive evidence."""
    from derivation import render,locate,clean
    q=clean(q)
    divider=q.index('or')
    outputs=[]
    for source,edges in s.index.items():
        names={}
        for r,x,y,ids in edges:
            if r[0]!='kind' or restricted(y):continue
            pos=locate(x,q)
            if pos and (pos[1]==divider or pos[0]==divider+1):names[x.key]=(pos,x,y,ids)
        if len(names)!=2:continue
        a,b=sorted(names.values(),key=lambda t:t[0])
        if a[0][1]!=divider or b[0][0]!=divider+1 or b[0][1]!=len(q):continue
        body=q[:a[0][0]]
        cop=next((i for i,w in enumerate(body) if w in BE),None)
        if cop is None:continue
        target=tuple(key(w) for w in body[cop+1:] if w!='also')
        if not target or len(target)>4:continue
        choices=[]
        for pos,x,y,ids in (a,b):
            if denied_type(s,source,x.key,target):continue
            bases=list(classify(s,source,x.key,target))
            if not bases:choices.append((surface(s,x),[x,y],ids,'unresolved description',.25))
            for ev in bases:choices.append((surface(s,x),[x,*ev.ports],ev.ids,ev.guard,ev.strength))
        if any(c[-1]>=1 for c in choices):outputs.extend(choices)
    if not outputs:return
    a=render(s,question,'named alternatives',outputs)
    a.details['acquisition']=dict(mode='named alternatives')
    a.details['learned']='analogy' in a.details['candidates'][0]['assumption']
    return a

def description(s,question,goal,anchor):
    """Only a guarded reading of a restricted topic, linked through an actual mention."""
    from itertools import groupby
    from derivation import render
    from observations import scoped,port
    from prose import tag
    from alignment import denied
    cues={key(t) for t in anchor if tag(t)>=15}
    if not cues:return
    rows=defaultdict(list)
    for doc,ws in s.charts.items():
        for site,g in groupby(ws,key=lambda t:t.site):
            if not s.spend():break
            part=list(g)
            if scoped(part) or denied(t.form for t in part):continue
            if not cues.intersection(key(t.form) for t in part):continue
            rows[s.view.rows[site]['source']].append(part)
    options=[]
    for source,edges in s.index.items():
        for rel,x,y,ids in edges:
            if rel[0]!='restriction' or restricted(y) or heads(y.label)[-len(goal):]!=goal:continue
            if any(k==rel and a.key==x.key and heads(b.label)[-1:]==goal[-1:]
                   for k,a,b,_ in s.blocked[source]):continue
            target=heads(x.label)
            for part in rows[source]:
                if x.site==part[0].site:continue
                for j in range(len(part)-len(target)+1):
                    if not s.spend():break
                    window=part[j:j+len(target)]
                    if tuple(key(w.form) for w in window)!=target:continue
                    if not cues.intersection({key(w.form) for w in part if w not in window}):continue
                    ref=port(s,window,'mention')
                    options.append((surface(s,x),[x,y,ref],ids+(ref.site,),
                           'possible common reference and compatible reading of the full restriction',1))
    from identities import participants
    joined=list(participants(s,goal,cues))
    if not options and not joined:return
    result=render(s,question,'linked description' if options else 'participant description',options+joined)
    result.details['acquisition']=dict(mode=result.details['operation'],goal=goal)
    return result

def dependent_years(s,source,p,description,op,year):
    """An immediate local pronoun may support a guarded date, never a new assertion."""
    from observations import calendar_ports,scoped,port
    from alignment import denied
    edges=s.index[source]
    if any(k==('date',op) and a.key==p.key and bounds(b.label)[0][0]==year
           for k,a,b,ids in s.blocked[source]):return
    for env,ids in unify(edges,[(('date',op),p.key,0)]):
        if bounds(env[0].label)[0][0]==year:yield [env[0]],ids,'matching reported date'
    if s.owner.get(p.site+1)!=s.owner[p.site]:return
    a,b=s.view.rows[p.site],s.view.rows[p.site+1]
    if a['at']>b['at'] or a['raw'].endswith('\n') or a['meta']['start']+len(a['raw'])!=b['meta']['start']:return
    ws=s.charts[s.owner[p.site]]
    previous=[w for w in ws if w.site==p.site]
    row=[w for w in ws if w.site==p.site+1]
    if not row or not previous or previous[0].i!=p.l:return
    if scoped(previous) or denied(w.form for w in previous) or any(w.form in JOIN for w in previous):return
    # A marked reduced predicate keeps the controller in focus. Its object
    # remains a competing referent, never independent support for the date.
    suffix=[w for w in previous if w.i>description.r]
    alternatives=[]
    guard='assuming local pronoun continuity'
    if suffix:
        if len(suffix)<3 or not marked(suffix[0].form) or suffix[1].form not in PREP:return
        rival=port(s,suffix[2:])
        if not rival:return
        alternatives=[rival]
        guard+=', with '+surface(s,rival)+' still a possible referent'
    if row[0].form!='it' or scoped(row) or denied(w.form for w in row):return
    j=1+int(len(row)>1 and row[1].form in BE)
    if j>=len(row) or key(row[j].form)!=op:return
    tail=row[j+1:]
    if tail and tail[0].form in ('in','on'):tail=tail[1:]
    dates=list(calendar_ports(s,tail))
    if len(dates)==1 and dates[0].l==tail[0].i and bounds(dates[0].label)[0][0]==year:
        yield [port(s,row[:1],'reference'),dates[0],*alternatives],(row[0].site,),guard

def typed_relation(view,docs,scope,question,charts,raw):
    """Match a typed subject and its marked argument in their own positions."""
    from session import Session
    from derivation import render
    if not set(raw)&PREP or set(raw)&(MODAL|NEG|{'or','and'}):return
    if not any(w.form in ('who','that','which') for ws in charts.values() for w in ws):return
    s=Session(view,docs,scope,charts)
    out=[]
    engaged=False
    for source,edges in s.index.items():
        for r,x,y,ids in edges:
            if r[0]!='dependent':continue
            if not s.spend():break
            phrase=r[1].split()
            j=next((k for k in range(2,len(raw)) if raw[k:k+len(phrase)]==phrase),None)
            if not j:continue
            kinds=[k for k in classify(s,source,x.key,tuple(map(key,raw[1:j])),prior=False)
                   if x.site in k.ids]
            if not kinds:continue
            target=raw[j+len(phrase):]
            if target[:1]==['the']:target=target[1:]
            if not target:continue
            for k in kinds:
                item=[x,*k.ports,y]
                if ' '.join(target)==y.label:
                    out.append((surface(s,x),item,ids+k.ids,'assuming the original relative attachment',3))
                    continue
                qualified=(len(target)>3 and target[-2]=='in' and marked(target[-3])
                           and target[-1].isdecimal() and len(target[-1])==4)
                goal=tuple(map(key,target[:-3] if qualified else target))
                if not goal or set(target[:-3] if qualified else target)&(PREP|BE):continue
                engaged=True
                for more in classify(s,source,y.key,goal,prior=False):
                    if not s.spend():break
                    # Keep the target's introduction instead of identifying it
                    # by its role description alone.
                    for rel,owner,desc,support in edges:
                        if rel[0]!='kind' or owner.key!=y.key or desc not in more.ports:continue
                        extra=dependent_years(s,source,owner,desc,key(target[-3]),int(target[-1])) if qualified else [([],(),'matching recipient description')]
                        for dates,additional,guard in extra:
                            out.append((surface(s,x),item+[owner,*more.ports,*dates],ids+k.ids+more.ids+additional,
                                        'assuming relative attachment and shared target identity, '+guard,3))
    if not out and not engaged:return
    result=render(s,question,'typed relation',out)
    result.details['acquisition']=dict(mode='typed relation',basis=[list(z[2]) for z in out])
    return result
