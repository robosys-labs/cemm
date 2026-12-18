"""Conditional reductions over signed Session edges. No persistence or world writes."""
from collections import defaultdict
from itertools import product
from alignment import qwords,key,marked,BE,NEG,MODAL
from observations import examples,surface,bounds,restricted,nominal_examples
from nucleus.validation import binding,unify
from nucleus.atoms import Ref
from engine import symbol
from questions import Reply
from signals import encode
from session import Session,Path

def clean(xs):
    return tuple(x for x in xs if x not in ('the','a','an','both'))

def locate(p,q):
    names=clean(p.label.split())
    if not names:return
    for k in range(len(q)-len(names)+1):
        if tuple(q[k:k+len(names)])==names:return k,k+len(names)
    if len(names)>2:
        # A short form can omit interior names. Never change the stored identity.
        matches=[]
        for k in range(len(q)-1):
            j=k
            for token in names:
                if j<len(q) and q[j]==token:j+=1
            if j>=k+2:matches.append((k,j))
        if matches:return max(matches,key=lambda z:z[1]-z[0])

def observations(s,source):
    return s.index[source]+s.blocked[source]

def requested(q):
    if q[:3]==['what','else','might'] and q[-1:] == ['be'] and len(q)>4:return 'analogy'
    if set(q)&(MODAL|NEG) or not q:return
    if len(q)>4 and q[-2]=='by' and q[-1] in ('who','whom') and marked(q[-3]):return 'linked participant'
    if len(q)>5 and q[0]=='who' and marked(q[1]) and 'by' in q and q.index('by')>=4 and marked(q[q.index('by')-1]):return 'event join'
    if q[:4] in (['what','kind','of','thing'],['what','type','of','thing']) and q[4:5] in (['is'],['was']):return 'role'
    if ('born' in q or 'died' in q) and ('year' in q or q[0]=='when') and 'of' in q:return 'bridge'
    if 'profession' in q and q.count('of')==2:return 'bridge'
    if not {'and','or'}&set(q):return
    if 'profession' in q and ('common' in q or 'both' in q or 'share' in q):return 'common'
    if 'both' in q and q[0]=='who' and marked(q[1]):return 'joint actor'
    if 'same' in q and 'by' in q and 'and' in q and q[0] in BE:return 'same actor'
    if q[0] in BE and 'and' in q:return 'conjunction'
    if set(q)&{'earlier','first','older','younger','later','earliest','latest','oldest','youngest','apart','before','after','last','newer'}:
        return 'order'

def describe(s,p):
    ws=s.charts[s.owner[p.site]]
    return dict(text=surface(s,p),site=p.site,start=ws[p.l].start,end=ws[p.r].end,
                identity=('reading',p.key.id) if isinstance(p.key,Ref) else p.key,document=s.owner[p.site])

def render(s,q,op,results):
    # One result carries only its own teaching path. Ties remain open.
    candidates=[]
    for text,ports,ids,guard,score in results:
        ids=tuple(dict.fromkeys(ids))
        s.split(Path(ports[0],ids,(op,),guard))
        claims=tuple(s.view.decisions[i].observation for i in ids)
        inputs=[describe(s,p) for p in ports]
        graph=s.view.reading_graph
        filler=next((ref for p,x in zip(ports,inputs)
                     if x['text']==text and (ref:=graph.filler(p.site,x['start'],x['end']))),None)
        if filler is None and op=='participant description' and isinstance(ports[0].key,Ref):
            filler=ports[0].key
            graph.bindings+=1
        anchors=tuple((x['site'],x['start'],x['end']) for x in inputs)
        frame,term=binding(s.view,claims,symbol('value'),symbol(op),anchors,encode(q),
                           (symbol(op),len(ids)),filler or s.view.a.value(encode(text)))
        candidates.append(dict(text=text,inputs=inputs,assumption=guard,support=list(ids),
                      support_text=[s.view.rows[n]['raw'] for n in ids],score=score,
                      rule=op,role='value',request=frame.id,expr=term.id))
    candidates.sort(key=lambda x:-x['score'])
    total=1+sum(x['score'] for x in candidates)
    for c in candidates:c['weight']=c['score']/total
    tied=len({c['text'] for c in candidates if c['score']==candidates[0]['score']})>1
    answer=bool(candidates) and not tied and not s.incomplete and not getattr(s,'overlap',False)
    details=dict(operation=op,route='composition',rule=op,candidates=candidates,learned=op in ('role analogy','nominal analogy'),
                 validation=dict(mode='constrained' if answer else 'withheld'),incomplete=s.incomplete,
                 unknown_weight=1/total,answer_state='hypothetical' if answer else 'unresolved',
                 disputes=s.issues,session=s.describe())
    return Reply(candidates[0]['text'] if answer else 'Which description applies?',[],
                 'guess' if answer else 'clarify',details)

def role_counts(rows):
    """One vote per independent participant and description. Return the bases, not only a score."""
    by_head=defaultdict(dict)
    for e in rows:
        identity=e.participant.key
        if identity[0]=='occurrence':identity=(e.other.key,e.description.label)
        by_head[e.head].setdefault(identity,e)
    return {k:list(v.values()) for k,v in by_head.items()}

def transfer(s,source,name):
    target=s.identity(name)
    if target is None:return
    direct=[(surface(s,y),[x,y],ids,'literal nominal description',1)
            for r,x,y,ids in s.index[source] if r[0]=='kind' and x.key==target]
    yield from direct
    denied={y.label for r,x,y,_ in s.blocked[source] if r[0]=='kind' and x.key==target}
    teaching=list(examples(s,source))
    for r,x,y,ids in s.index[source]:
        if r[0]!='event' or target not in (x.key,y.key):continue
        slot=int(y.key==target)
        counts=role_counts(e for e in teaching if (e.operation,e.slot)==(r[1],slot)
                           and target not in (e.participant.key,e.other.key) and not set(e.sites)&set(ids))
        for head,records in counts.items():
            if head in denied:continue
            sites=list(ids)
            ports=[x,y]
            for e in records:
                sites.extend(e.sites)
                ports.extend((e.participant,e.other,e.description))
            s.rules.append(dict(operation=r[1],slot=slot,head=head,source=source,state='unresolved',
                                support=tuple(dict.fromkeys(sites[len(ids):]))))
            item=head,ports,sites,'similar role and nominal head, including unresolved modifiers',len(records)
            if direct:s.alternatives.append(item)
            else:yield item

def analogy(s,source,name):
    target=s.identity(name)
    contexts=list(nominal_examples(s,source))
    excluded={p.label.split()[-1] for r,x,p,_ in observations(s,source)
              if r[0]=='kind' and x.key==target}
    old=set()
    for current in contexts:
        if current.participant.key!=target or current.operation in old:continue
        old.add(current.operation)
        groups=role_counts(e for e in contexts if e.operation==current.operation
                           and e.participant.key!=target and not set(e.sites)&set(current.sites))
        for head,records in groups.items():
            if head in excluded:continue
            sites=list(current.sites)
            ports=[current.participant,current.description]
            for e in records:
                sites.extend(e.sites)
                ports.extend((e.participant,e.description))
            yield head,ports,sites,'similar usage of “'+current.operation+'” in independent descriptions',len(records)

def time_op(q):
    if set(q)&{'born','birth','older','younger','oldest','youngest'}:return 'birth'
    if set(q)&{'died','death'}:return 'death'
    return next((key(t) for t in q if marked(t)),None)

def reduce_dates(s,source,q,spellings):
    op=time_op(q)
    if not op:return
    rel=('date',op)
    edges=s.index[source]
    options=defaultdict(list)
    for r,x,y,ids in edges:
        if r!=rel:
            if (r[0]!='kind' or not set(q)&{'older','younger','newer'} or restricted(y) or
                    not bounds(y.label.split()[0]) or key(y.label.split()[-1]) not in q):continue
            from composition import Port
            y=Port(('calendar',y.label.split()[0]),y.label.split()[0],y.l,y.l,y.site)
            r=('date','description')
        pos=locate(x,q)
        if not pos:continue
        if any(k==r and a.key==x.key and bounds(b.label)[0]<=bounds(y.label)[1]
               and bounds(y.label)[0]<=bounds(b.label)[1] for k,a,b,_ in s.blocked[source]):continue
        options[x.key].append((pos,x,y,ids,r))
    if len(options)!=2:return
    for left,right in product(*options.values()):
        if not s.spend():return
        (i,a,t,ids,r),(j,b,u,more,v)=sorted([left,right],key=lambda x:x[0])
        if r!=v:continue
        if i[1]>j[0] or not set(q[i[1]:j[0]])&{'and','or'}:continue
        la,ha=bounds(t.label)
        lb,hb=bounds(u.label)
        extra=[]
        dependency=ids+more
        guard='matching names and '+('nominal years' if r[1]=='description' else 'event dates')
        def name(p,pos):
            full=clean(p.label.split())
            given=q[pos[0]:pos[1]]
            selection=' '.join(spellings[pos[0]:pos[1]])
            if full==given:return surface(s,p)
            # Prefer an attested interior expansion with matching boundaries.
            if len(given)>=2 and (given[0],given[-1])==(full[0],full[-1]):
                s.names.setdefault(surface(s,p),set()).add(selection)
                return surface(s,p)
            return selection
        if 'died' in q and set(q)&{'older','younger','oldest','youngest'}:
            def duration(person,start):
                ends=[(y,ss) for k,x,y,ss in edges if k==('date','death') and x.key==person.key]
                if len(ends)!=1:return
                end,sites=ends[0]
                from datetime import date
                l,h=bounds(start.label)
                m,n=bounds(end.label)
                if h>m:return
                return (date(*m)-date(*h)).days,(date(*n)-date(*l)).days,end,sites
            first,second=duration(a,t),duration(b,u)
            if not first or not second:continue
            if first[0]<=second[1] and second[0]<=first[1]:
                s.overlap=True
                continue
            larger=bool(set(q)&{'older','oldest'})
            value=name(a,i) if (first[0]>second[1])==larger else name(b,j)
            extra=[first[2],second[2]]
            dependency+=first[3]+second[3]
            guard='matching names and comparable lifespan intervals'
        elif 'apart' in q and 'years' in q:
            value=str(abs(la[0]-lb[0]))
        else:
            if not (ha<lb or hb<la):
                s.overlap=True
                continue
            later=bool(set(q)&{'younger','youngest','later','last','after','latest','newer'})
            winner=i if (ha<lb)!=later else j
            if q[0] in BE and 'or' not in q[i[1]:j[0]]:value='yes' if winner==i else 'no'
            else:value=name(a,i) if winner==i else name(b,j)
        yield value,[a,t,b,u]+extra,dependency,guard,1

def conjunction(s,source,q):
    pairs=defaultdict(list)
    for negative,edges in enumerate((s.index[source],s.blocked[source])):
        for r,x,y,ids in edges:
            if r[0]!='kind' or restricted(y):continue
            pos=locate(x,q)
            if pos:pairs[x.key].append((pos,x,y,ids,negative))
    if len(pairs)!=2:return
    for left,right in product(*pairs.values()):
        if not s.spend():return
        (i,a,t,ids,n),(j,b,u,more,m)=sorted([left,right],key=lambda x:x[0])
        if i[0]!=1 or q[i[1]:j[0]]!=('and',):continue
        goal=tuple(map(key,q[j[1]:]))
        if not goal:continue
        def fits(p,negative):
            attrs=tuple(map(key,p.label.split()))
            return attrs==goal if negative else attrs[-len(goal):]==goal
        if fits(t,n) and fits(u,m):
            yield 'no' if n or m else 'yes',[a,t,b,u],ids+more,'same named subjects and intended descriptions',1
        elif not n and not m and len(goal)>1:
            from activation import classify
            for z in classify(s,source,a.key,goal,prior=False):
                for w in classify(s,source,b.key,goal,prior=False):
                    if not s.spend():return
                    if t not in z.ports or u not in w.ports:continue
                    yield 'yes',[a,*z.ports,b,*w.ports],z.ids+w.ids,z.guard+' and '+w.guard,1

def common(s,source,q,request):
    edges=s.index[source]
    if request=='common':
        records=[(x,y,ids) for r,x,y,ids in edges if r[0]=='kind' and not restricted(y)]
        for (x,p,ids),(y,t,more) in product(records,repeat=2):
            if not s.spend():return
            i,j=locate(x,q),locate(y,q)
            if not i or not j or x.key==y.key or q[i[1]:j[0]]!=('and',):continue
            head=p.label.split()[-1]
            if head==t.label.split()[-1]:
                yield head,[x,p,y,t],ids+more,'same professional head under the original descriptions',1
        return
    verb=q[1] if request=='joint actor' else q[q.index('by')-1]
    rel=('event',key(verb))
    for env,ids in unify(edges,[(rel,0,1),(rel,0,2)]):
        if not s.spend():return
        actor,x,y=env[0],env[1],env[2]
        i,j=locate(x,q),locate(y,q)
        if not i or not j or x.key==y.key or q[i[1]:j[0]]!=('and',):continue
        if request=='same actor' and q[j[1]:]!=(verb,'by','same','person'):continue
        if request=='joint actor' and (i[0]!=2 or j[1]!=len(q)):continue
        yield ('yes' if request=='same actor' else surface(s,actor)),[actor,x,y],ids,'same agent in both events',1

def event_join(s,source,q,request):
    edges=s.index[source]
    if request=='event join':
        by=q.index('by')
        agent=s.identity(' '.join(q[by+1:]))
        if not agent:return
        goals=[(('event',key(q[by-1])),agent,0),(('event',key(q[1])),1,0)]
        for env,ids in unify(edges,goals):
            if not s.spend():return
            if len(ids)<2:continue
            yield surface(s,env[1]),[env[0],env[1]],ids,'shared item under the requested restriction',1
    else:
        for rel in {r for r,x,y,ids in edges if r[0]=='event'}:
            goals=[(rel,0,1),(('event',key(q[-3])),2,1)]
            for env,ids in unify(edges,goals):
                if not s.spend():return
                if len(ids)<2:continue
                a,b,c=env[0],env[1],env[2]
                i,j=locate(a,q),locate(b,q)
                if not i or not j or i[0]!=0 or i[1]>=j[0] or j[1]!=len(q)-3:continue
                if ' '.join([key(q[i[1]]),*q[i[1]+1:j[0]]])!=rel[1]:continue
                yield surface(s,c),[a,b,c],ids,'the two reports describe the same item',1

def bridge(s,source,q):
    event=time_op(q)
    k=len(q)-1-q[::-1].index('of')
    if k<1:return
    agent=q[k-1]
    stems={key(agent[:-2])} if agent.endswith(('er','or')) else set()
    edges=s.index[source]
    for op in {r for r,x,y,ids in edges if r[0]=='event' and r[1] in stems}:
        target=('kind','description') if 'profession' in q else ('date',event)
        for env,ids in unify(edges,[(op,0,1),(target,0,2)]):
            if not s.spend():return
            actor,item,date=env[0],env[1],env[2]
            if locate(item,q[k+1:])!=(0,len(clean(item.label.split()))):continue
            if restricted(date):continue
            result=str(bounds(date.label)[0][0]) if 'year' in q else surface(s,date)
            yield result,[item,actor,date],ids,'agent noun and event participant refer to the same person',1

def calculate(view,docs,scope,question,charts):
    raw=qwords(question)
    from activation import plan,apply
    if raw and raw[0] in ('what','which') and not set(raw[1:])&{'who','which','that'}:
        from activation import typed_relation
        result=typed_relation(view,docs,scope,question,charts,raw)
        if result:return result
    task=plan(raw)
    if task:
        result=apply(Session(view,docs,scope,charts),question,task)
        if result:return result
    request=requested(raw)
    if not request:return
    s=Session(view,docs,scope,charts)
    s.alternatives=[]
    s.names={}
    q=clean(raw)
    outputs=[]
    for source in s.index:
        if request=='role':
            label=' '.join(raw[5:])
            outputs.extend(transfer(s,source,label))
        elif request=='analogy':outputs.extend(analogy(s,source,' '.join(raw[3:-1])))
        elif request in ('linked participant','event join'):outputs.extend(event_join(s,source,q,request))
        elif request=='order':
            from prose import scan
            spellings=[w for _,_,w in scan(question) if clean([w.casefold()])]
            outputs.extend(reduce_dates(s,source,q,spellings))
        elif request=='conjunction':outputs.extend(conjunction(s,source,q))
        elif request in ('common','joint actor','same actor'):outputs.extend(common(s,source,q,request))
        else:outputs.extend(bridge(s,source,q))
    if request=='role':
        op='description' if outputs and outputs[0][3]=='literal nominal description' else 'role analogy'
    elif request=='analogy':op='nominal analogy'
    elif request in ('linked participant','event join'):op=request
    elif request=='order':op='calendar year difference' if 'apart' in q else 'event order'
    elif request=='bridge':op='participant description' if 'profession' in q else 'participant date'
    elif request in ('common','joint actor','same actor'):op=request
    else:op='joint description'
    # A missing join is a gap local to this interpretation. Preserve the
    # independent reading unless a named dependency is open or disputed.
    active=[(r,x,y) for source in s.index for r,x,y,_ in observations(s,source)]
    from prose import scan
    words=[w for _,_,w in scan(question)]
    named_slot=any(i>0 and i+1<len(raw) and f=='of' and raw[i-1].endswith(('er','or'))
                   and words[i+1][0].isupper() for i,f in enumerate(raw))
    pending=(request in ('role','analogy') or
             (request=='bridge' and named_slot) or
             (request=='order' and (getattr(s,'overlap',False) or
              (time_op(q) in ('birth','death') and ('or' in q or 'apart' in q)))) or
             (request in ('joint actor','event join','bridge') and
                any(r[0]=='event' and (locate(y,q) or locate(x,q)) for r,x,y in active)))
    if not outputs and not pending:
        return
    result=render(s,question,op,outputs)
    for candidate in result.details['candidates']:
        if candidate['text'] in s.names:
            candidate['name_variants']=sorted(s.names[candidate['text']])
    if request=='conjunction' and outputs:
        result.details['acquisition']=dict(mode='coordination',basis=[list(o[2]) for o in outputs])
    if s.alternatives:
        result.details['alternatives']=render(s,question,'role analogy',s.alternatives).details['candidates']
    return result

