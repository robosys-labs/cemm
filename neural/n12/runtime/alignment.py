"""Recover a directed missing argument, with a shared alignment for active and passive use.

No world mutations. A direct proof is appropriate only if the other ports align.
Time and quantity domains can contain several permissible intervals.
"""
from itertools import groupby
from dataclasses import dataclass
from prose import scan,stem,tag,question_type,irregular
from warrants import Proof
import numpy as np

BE={'was','were','is','are','been','be'}
AUX=BE|{'did','does','do','has','had','have'}
MODAL=set('if unless may might maybe could would should will supposedly allegedly planned intended wants wanted tried denied claims said reported says'.split())
NEG={'not','never','neither','nor'}
PREP=set('in on at by near into from for under over along with before after during through because while when as until around beside to outside inside since'.split())
DET={'a','an','the'}
JOIN={'but','yet','and','whereas','although','then'}
PRON={'it','he','she','him','her','they','them','we','you','that','there'}
TIME=set('monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december morning evening night afternoon noon midnight summer winter autumn spring yesterday today tomorrow dawn dusk fall'.split())
DATES={'year','date','month','century','day','decade','time'}
COUNTS={'number','amount','age','population','percent','percentage','quantity','distance'}
IRREG=dict(woke='wake',woken='wake',broke='break',broken='break',fell='fall',met='meet',paid='pay',sent='send',led='lead',held='hold',lost='lose',read='read',built='build',chose='choose',chosen='choose',seen='see',rode='ride',wore='wear',worn='wear')
def key(s):
    return stem(IRREG.get(s,s))
def marked(x):return tag(x)==19 or x in irregular or x in IRREG
def numbered(x):return tag(x) in (15,18)
def year(x):
    return len(x)>=3 and x[:3].isdigit() and (len(x) in (3,4) or x.endswith('s') or '-' in x)
def date(x):
    return x in TIME or year(x) or tag(x)==16 or (':' in x and x[0].isdigit()) or x in ('am','pm','bc','ad','bce','ce','yr','yrs')
def denied(seq):return any(x in NEG or x.endswith("n't") for x in seq)
def plain(seq):
    return tuple(key(x) for x in seq if x not in DET and x not in AUX and x not in NEG)
def qwords(question):
    return [x.casefold().replace('’',"'") for _,_,x in scan(question)]
def temporal(q):
    for j,w in enumerate(q):
        if w=='when':
            if any(x in q[j+1:] for x in ('who','what','which','how','where')):return ''
            return 'when'
        if w in ('what','which'):
            return next((x for x in q[j+1:j+4] if x in DATES),'')
    return ''

def named_actor(row):
    """The sole explicit initial proper name, protected from rivalry or embedding."""
    if not row or any(w.form in JOIN|PRON|MODAL|NEG or w.form.endswith("n't") for w in row):return ()
    n=0
    for w in row:
        if not w.raw.istitle() or w.form in DET|AUX|PREP or date(w.form):break
        n+=1
    if not 0<n<=4 or n==len(row):return ()
    if any(w.raw.istitle() and not date(w.form) for w in row[n:]):return ()
    return row[:n]

def directed(view,ws,question,scope,frontier=None):
    """Match an interrogative to a predicate occurrence, restoring argument order."""
    from frontier import resolve_mention, quoted, address
    q=qwords(question)
    negative_query=q[:3] in (['who','did','not'],['who','does','not'])
    if negative_query:q=q[:1]+q[3:]
    if len(q)<3 or q[0] not in ('who','whom','what','which','where','when'):return [],False
    initials={raw.casefold() for _,_,raw in scan(question)
              if raw.isalpha() and raw.isupper() and 2<=len(raw)<=6}
    # Restrict slot commitments to local transitive frames.
    if any(x in MODAL|NEG for x in q) or q[1] in ('name','color','colour','kind','sort'):return [],False
    root={key(w.form) for w in ws}
    time=temporal(q)
    adj='time' if time else 'location' if q[0]=='where' else ''
    unbound_agent=False
    if q[1] in ('did','do','does'):
        # Subject precedes the missing object, followed by the operator.
        before=next((i for i in range(3,len(q)) if q[i] in PREP|JOIN),len(q))
        pivot=before-1
        if adj:
            # Recover the subject boundary from aligned occurrences. A direct
            # object can follow the operator, before any adjunct or preposition.
            # Prefer an observed action with a matching prefix. Preserve its
            # boundary even if the other argument fails to identify the actor.
            alternatives=set()
            verbs=set()
            for _,grp in groupby(ws,key=lambda w:w.clause):
                s=[w.form for w in grp]
                for j in range(3,before):
                    if tag(q[j])<13 or not plain(q[2:j]):continue
                    for i in range(1,len(s)):
                        if key(s[i])!=key(q[j]):continue
                        if marked(s[i]):verbs.add(j)
                        if plain(s[:i])==plain(q[2:j]):alternatives.add(j)
            if alternatives & verbs:pivot=min(alternatives & verbs)
            elif len(verbs)==1:pivot=next(iter(verbs))
            elif alternatives:pivot=max(alternatives)
            else:pivot=next((j-1 for j in range(4,before) if q[j] in DET),pivot)
        if pivot<3:return [],False
        bound=q[2:pivot]
        role=adj or 'item'
        tail=q[pivot+1:]
    elif q[1] in BE and q[-1]=='by' and len(q)>=5:
        pivot=len(q)-2
        bound=q[2:pivot]
        tail=[]
        role='actor'
    elif q[1] in BE and len(q)>3 and 'by' in q[3:]:
        pivot=q.index('by',3)-1
        bound=q[pivot+2:]
        tail=[]
        role=adj or 'item'
    elif q[0]=='who' and q[1] in BE and marked(q[2]) and not q[2].endswith('ing'):
        # Passive patient requested without an agent constraint.
        pivot=2
        bound=[]
        tail=q[3:]
        role='item'
        unbound_agent=True
    elif q[1] in BE and adj and len(q)>3:
        pivot=len(q)-1
        bound=q[2:pivot]
        tail=[]
        role=adj
    elif q[1] not in AUX and not adj:
        pivot=1
        if q[0] in ('which','what') and len(q)>3 and tag(q[1]) not in (19,20) and q[1] not in irregular:
            # A descriptive noun constrains the expected actor, not a second operator.
            pivot=next((i for i,x in enumerate(q[2:5],2) if tag(x)==19 or x in irregular),1)
        if q[pivot] in PREP or q[pivot] in AUX:return [],False
        bound=q[pivot+1:]
        tail=[]
        role='actor'
    else:return [],False
    op=key(q[pivot])
    if (op not in root and 0<len(plain(bound))<=4 and (
            (role=='actor' and q[0]=='who' and marked(q[pivot])) or
            (adj and q[1] in ('did','do','does') and plain(tail)))):
        # A different attested operation on this same patient cannot license
        # the missing agent. This also covers a passive with an intervening goal.
        for _,grp in groupby(ws,key=lambda w:w.clause):
            s=[w.form for w in grp]
            for i,x in enumerate(s):
                if i==0 or not marked(x):continue
                stop=next((k for k in range(i+1,len(s)) if s[k] in PREP|JOIN),len(s))
                patient=s[:i-1] if s[i-1] in BE else s[i+1:stop]
                if role=='actor' and plain(patient)==plain(bound):return [],True
                if adj and plain(s[:i])==plain(bound) and plain(patient)==plain(tail):return [],True
    if op not in root or len(op)<2 or (not plain(bound) and not unbound_agent) or any(x in PRON for x in bound):return [],False
    if tag(q[pivot])<13 or numbered(q[pivot]) or date(q[pivot]):return [],False
    if role=='actor' and q[0]=='what' and pivot==1 and q[1] not in irregular and tag(q[1]) not in (19,23):return [],False
    wanted=plain(bound)
    if len(wanted)>6:return [],False
    def ordered(rest):
        # A qualifier is a conjunction on this occurrence. Count repeated
        # terms, and keep argument order even for unknown verbs.
        available=iter(plain(rest))
        return all(x in available for x in plain(tail))
    def resolve(parts):
        return view.resolve(' '.join(x for x in parts if x not in DET),scope)
    target=resolve(bound) if bound else ()
    if len(target)>1:return [],True
    def same(parts):
        if not parts:return False
        if plain(parts)==wanted:return True
        return bool(target) and resolve(parts)==target
    # A complex or unparsed clause supplies no proof of an incompatible role.
    # Hard exclusions require an overt local participant in a simple request.
    specific=len(wanted)<=4 and not set(bound)&(PREP|JOIN) and set(wanted)<=root
    hits=[]
    blocked=False
    row=[]
    prior=[]
    for _,grp in groupby(ws,key=lambda w:w.clause):
        previous,row=row,list(grp)
        if previous:prior.append(previous)
        # Resolve a missing actor to its actual source endpoint. An intervening
        # withdrawal, clause, quotation or second name breaks this witness.
        ref=()
        if (row[0].form in ('he','she') and previous and previous[0].site+1==row[0].site
            and (not previous[0].i or ws[previous[0].i-1].site!=previous[0].site)
            and not set('"“”').intersection(view.rows[previous[0].site]['raw'])):
            ref=named_actor(previous)
            if ref and len(resolve([t.form for t in ref]))>1:ref=()
        s=[w.form for w in row]
        for k,token in enumerate(s):
            if k==0 or key(token)!=op:continue
            # Do not conclude that an embedded infinitive or reported plan happened.
            start=max([i+1 for i in range(k) if s[i] in ('but','whereas','yet') or ',' in row[i+1].gap]+[0])
            while start<k and (s[start] in DET|JOIN or tag(s[start])==21):start+=1
            end=next((i for i in range(k+1,len(s)) if s[i] in JOIN|{'because','if','unless'}),len(s))
            by=next((i for i in range(k+1,end) if s[i]=='by'),None)
            passive=k>0 and s[k-1] in BE
            if unbound_agent:
                aux=k-1
                while aux>start and s[aux] in NEG:aux-=1
                blocked=True
                if aux<=start or s[aux] not in BE:continue
                passive=True
            cutoff=k-int(passive)
            while cutoff>start and (s[cutoff-1] in AUX|NEG or tag(s[cutoff-1])==21 or s[cutoff-1].endswith("n't")):cutoff-=1
            def phrase(j):
                if j<end and s[j] in DET:j+=1
                stop=next((i for i in range(j,end) if s[i] in PREP|JOIN or (i>j and any(c in row[i].gap for c in ',:;'))),end)
                return j,stop
            subj=(start,cutoff)
            actor,item=(phrase(by+1) if by is not None else (0,0),subj) if passive else (subj,phrase(k+1))
            def seq(port):
                if port==(0,1) and ref:return [t.form for t in ref]
                return s[slice(*port)]
            scoped=(MODAL.intersection(s[:k]) or s[k-1]=='to' or 'if' in s[k:]
                    or quoted(view,row[k:k+1]))
            neg=denied(s[start:end])
            port=actor if role=='actor' else item
            other=item if role=='actor' else actor
            proposed=row[slice(*port)]
            if unbound_agent:
                if not proposed or not ordered(s[k+1:end]):continue
                if scoped:
                    if frontier:frontier.retain(proposed,'scoped',role,operator=op)
                    continue
                if frontier:
                    frontier.signed(op,row[slice(*actor)],proposed,row[k+1:end],proposed,
                                    role,neg,negative_query,agent_open=True)
                if frontier and s[slice(*port)]==['i']:
                    from frontier import confirmed_mention, speaker_options
                    _,name,receipts=confirmed_mention(view,proposed[0],list(speaker_options(view,ws)))
                    if name:
                        frontier.signed(op,row[slice(*actor)],name,row[k+1:end],name,
                                        role,neg,negative_query,agent_open=True)
                        if neg==negative_query:
                            sites=tuple(dict.fromkeys([name[0].site,proposed[0].site]))
                            frontier.confirmed[proposed[0].site]=receipts
                            hits.append(Proof(name[0].i,name[-1].i,role,sites,
                                              'composition',token,('speaker clarification',)))
                        continue
                if neg!=negative_query:continue
                if any(x in PRON|{'i','me','us'} for x in s[slice(*port)]):
                    if frontier:
                        who='speaker' if s[slice(*port)]==['i'] else 'participant'
                        frontier.retain(proposed,'unresolved',role,operator=op,assumption=who)
                    continue
            if scoped:
                if all(x in plain(s) for x in wanted):
                    blocked=True
                    if frontier is not None:
                        frontier.retain(proposed or row[k:k+1],'scoped',role,operator=op)
                continue
            options=()
            if (frontier is not None and actor==(0,1) and not passive and
                (row[0].raw.istitle() or s[0] in ('he','she')) and
                (s[0] in ('he','she') or role=='actor' or len(wanted)>1)):
                options,bound_ref,receipts=resolve_mention(view,prior,row[0],frontier.familiarity)
                if len(prior)>3 and s[0] in ('he','she') and not bound_ref:
                    frontier.incomplete=True
                    ref=()
                if bound_ref:
                    ref=bound_ref
                    frontier.confirmed[row[0].site]=receipts
                elif options and (not ref or len({address(o) for o in options})>1):
                    matching=[o for o in options if same([x.form for x in o])]
                    if ((role=='actor' and same(seq(item))) or (role=='item' and matching)):
                        frontier.signed(op,row[slice(*actor)],row[slice(*item)],
                                        row[max(k+1,item[1],actor[1]):end],proposed,role,neg,negative_query)
                        if not neg:frontier.refer(row[0],options,proposed,role)
                        blocked=True
                        continue
            topic=None
            if (not ref and adj and not passive and subj==(0,1) and not neg and
                    frontier is not None and s[0] in ('he','she')
                    and all(len(o)==1 and o[0].form in ('my','our') for o in options)
                    and hasattr(view,'reading_graph')):
                from observations import scoped as uncertain
                if not uncertain(row):
                    topic=view.reading_graph.owned_topic(prior,row[0],bound)
                    if topic:ref=topic[0]
            if not ref and seq(subj) in (['he'],['she']):
                blocked|=specific and (not adj or bool(tail))
                continue
            if frontier is not None and not adj and same(seq(other)) and not ref:
                frontier.signed(op,row[slice(*actor)],row[slice(*item)],row[max(k+1,item[1],actor[1]):end],
                                proposed,role,neg,negative_query)
            if not adj and neg!=negative_query:
                if all(x in plain(s) for x in wanted):blocked=True
                continue
            unambiguous=specific and marked(token) and 0<cutoff-start<=4 and not set(s[start:cutoff])&(PREP|JOIN|PRON)
            if adj:
                active_query=q[1] in ('did','do','does')
                fixed=actor if active_query else subj
                context=seq(item)+s[k+1:end] if passive and active_query else s[k+1:end]
                if not same(seq(fixed)):
                    actor_span=row[slice(*fixed)]
                    abbr=''.join(p.form[0] for p in actor_span)
                    if (frontier is not None and adj=='time' and abbr in initials
                        and [x for x in bound if x not in DET]==[abbr] and ordered(context)
                        and all(p.raw.istitle() for p in actor_span)):
                        for word in row[k+1:end]:
                            if year(word.form):
                                frontier.refer(row[k],[actor_span],[word],role)
                                frontier.references[-1].update(surface=abbr.upper(),method='initials',
                                                                query=question)
                                blocked=True
                    if same(seq(item)) or (unambiguous and (not tail or ordered(context)) and (not passive or seq(actor))):
                        blocked=True
                    continue
                if tail and not ordered(context):
                    blocked=True
                    continue
                if adj=='time':
                    pts=[i for i in range(start,end) if date(s[i])]
                    if not pts:continue
                    a=pts[0]
                    b=a+1
                    if a>0 and numbered(s[a-1]) and not year(s[a-1]) and s[a] in TIME:a-=1
                    while b<end and (date(s[b]) or numbered(s[b])):b+=1
                    if time=='year' and any(year(x) for x in s[a:b]):
                        a=next(i for i in range(a,b) if year(s[i]))
                        b=a+1
                else:
                    prep=next((j for j in range(k+1,end) if s[j] in {'in','at','to','into','near','from','inside','outside'}),None)
                    if prep is None:
                        if plain(tail) and not any(x in PRON for x in s):blocked=True
                        continue
                    a,b=phrase(prep+1)
                    if any(date(x) for x in s[a:b]) or not 0<b-a<=5:continue
                    if not row[a].raw[0].isupper() and s[prep]=='at' and s[prep+1]=='the':continue
                if frontier is not None:
                    frontier.signed(op,row[slice(*fixed)],row[a:b],row[k+1:end],
                                    row[a:b],role,neg,negative_query)
                if neg!=negative_query:
                    blocked=True
                    continue
            else:
                port,other=(actor,item) if role=='actor' else (item,actor)
                if not unbound_agent and not same(seq(other)):
                    # A target in the requested port is a directional mismatch.
                    if same(seq(port)) and seq(other):blocked=True
                    if unambiguous and seq(other) and len(seq(other))<=4 and (role=='item' or
                            (q[0]=='who' and len(wanted)<=4 and not set(bound)&PREP)):
                        blocked=True
                    continue
                if tail and not ordered(s[k+1:end]):
                    blocked=True
                    continue
                a,b=port
                if ref and port==(0,1):
                    hits.append(Proof(ref[0].i,ref[-1].i,role,(ref[0].site,row[0].site),
                                      'composition',token,(' '.join(bound),'antecedent')))
                    continue
            if not (0<=a<b<=len(s) and b-a<=8):continue
            if role=='actor' and q[0]=='who' and a and s[a-1] in ('a','an') and not row[a].raw.istitle():
                if frontier is not None:frontier.retain(row[a:b],'unresolved',role,assumption='participant identity')
                blocked=True
                continue
            if any(x in MODAL|NEG|AUX|PRON|JOIN for x in s[a:b]):continue
            if any(':' in w.gap or ';' in w.gap for w in row[a+1:b]):continue
            if role in ('actor','item') and any(x in PREP for x in s[a:b]):continue
            if role=='actor' and q[0]=='who' and (s[a] in TIME or numbered(s[a])):continue
            if role=='actor' and pivot>1 and not row[a].raw[0].isupper() and not any(x in s[a:b] for x in q[1:pivot]):continue
            bridge=bool(ref and subj==(0,1))
            if topic:
                _,path,participant=topic
                if adj=='location':a=prep
                sites=(row[a].site,*path)
                guard='conditional continuity of a speaker-relative topic'
                frontier.retain(row[a:b],'unresolved',role,sites,assumption=guard)
                view.reading_graph.uses.add(participant.ref)
                view.reading_graph.joins.append(dict(roles=['topic',role],sites=sites,
                                               refs=[participant.ref.id],guard=guard))
                hits.append(Proof(row[a].i,row[b-1].i,role,sites,'topic continuity',guard,
                                  (op,' '.join(bound))))
                continue
            sites=(row[a].site,ref[0].site) if bridge else (row[a].site,)
            hits.append(Proof(row[a].i,row[b-1].i,role,sites,'composition' if bridge else 'directed role',token,
                              (' '.join(bound),'passive' if passive else 'active')))
    return hits,blocked


def time_attachments(view,ws,question,frontier):
    """Date proposals tied to an addressed nominal or relative predicate."""
    from frontier import quoted
    q=qwords(question)
    if len(q)<5 or q[0]!='when' or q[1] not in AUX or set(q)&(NEG|MODAL):return []
    target=plain(q[2:-1])
    if len(target)<2:return []
    op=key(q[-1])
    out=[]
    for _,group in groupby(ws,key=lambda p:p.clause):
        row=list(group)
        s=[w.form for w in row]
        if denied(s) or set(s)&(MODAL|{'or'}) or quoted(view,row):continue
        for i in range(len(row)-len(target)):
            if tuple(map(key,s[i:i+len(target)]))!=target:continue
            end=i+len(target)
            relative=(s[end] in ('which','that','who') and end+2<len(s)
                      and s[end+1] in BE and key(s[end+2])==op)
            dated=s[end] in ('in','during','from','on','at')
            if not (relative or dated):continue
            start=end+3 if relative else end+1
            for j in range(start,min(start+12,len(s))):
                if s[j] in JOIN or (j>start and (marked(s[j]) or s[j] in BE)):break
                if not year(s[j]) or quoted(view,[row[j]]):continue
                if dated and not all(date(x) or numbered(x) for x in s[start:j+1]):continue
                a=j
                while a>start and (date(s[a-1]) or numbered(s[a-1])):a-=1
                frontier.retain(row[a:j+1],'unresolved','time',operator=op,assumption='temporal attachment',
                                anchor=(row[i].start,row[end-1].end))
                if relative:
                    out.append(Proof(row[a].i,row[j].i,'time',(row[j].site,),
                                     'relative date','relative attachment',target))
                break
    return out

@dataclass
class Domain:
    mask:object
    label:str
    reason:str
    anchors:tuple=()

def domain(ws,question,l,r,contact):
    """Reject demonstrably incompatible fillers without treating all unknowns as false."""
    q=qwords(question)
    s=[w.form for w in ws]
    t=temporal(q)
    m=len(l)
    clauses=np.array([w.clause for w in ws])
    n=len(ws)
    def count(x):
        z=np.r_[0,np.cumsum(x)]
        return z[r+1]-z[l]
    def flags(f):return np.array([f(x) for x in s],bool)
    anchors={key(x) for x in q if tag(x)>=13}
    aligned=flags(lambda x:key(x) in anchors)
    relevant=np.bincount(clauses,weights=aligned)[clauses[l]]>count(aligned)
    numeric=flags(lambda x:numbered(x) or x in {'half','quarter','third','few','several','many','most','dozen','hundreds','thousands','millions','billions','both','none'})
    times=flags(date)&np.array([x!='may' or ws[i].raw.istitle() for i,x in enumerate(s)])
    quant=(q[:2] in (['how','many'],['how','much'],['how','old']) or
           bool(q) and q[0] in ('which','what') and bool(set(q[1:3])&COUNTS))
    stamp=tuple(sorted(anchors))
    if t:
        plausible=times|flags(lambda x:x in ('later','early','late','mid','last','next','first','second','third','fourth','the','of','and','between','to','from','around','about','before','after','in','at','on','roughly','almost','past','beginning','start','middle','end','around','about','until','circa','since','ago','approximately','mid','from'))
        mask=(count(times)>0)&(count(~(plausible|numeric))==0)
        if t=='year' and any(map(year,s)):mask=(r==l)&flags(year)[l]
        # Relative and event-based answers have no mandatory calendar unit.
        if t in ('time','period'):return Domain(np.ones(m,bool),'','open time description',stamp)
        if t=='century':mask|=flags(lambda x:x[0].isdigit() and x.endswith(('st','nd','rd','th')))[l] & (l==r)
        if t=='when' and not (mask&relevant).any():return Domain(np.ones(m,bool),'','open time description',stamp)
        if mask.any() or t in ('date','year','month','century','decade'):
            return Domain(mask,'time','temporal argument required',stamp)
    if quant and numeric.any() and q[:2]!=['how','much']:
        # Units may follow a quantity. A standalone year is not a count of people.
        mask=(count(numeric)>0)&(numeric[l]|numeric[np.minimum(l+1,n-1)])&(r-l<=6)
        if q[:2]==['how','many'] and len(q)>2:
            unit=key(q[2])
            exact=flags(lambda x:key(x)==unit)
            local=exact[np.minimum(r+1,n-1)]&numeric[r]
            if (mask&local&relevant).any() and tag(q[2])>=13:mask&=local
        return Domain(mask,'quantity','quantity and requested unit',stamp)
    if q and q[0] in ('who','whom','whose'):
        # Block a bare date, a pure number or a place-only adjunct. Require an
        # argument outside the question where the text provides one.
        mask=(count(~(times|numeric))>0)&~flags(lambda x:x in PREP|AUX)[l]
        mask&=~(flags(lambda x:x in ('at','into','during','in','near'))[np.maximum(0,l-1)] & ~np.array([w.raw.istitle() for w in ws])[l])
        novel=count(~(aligned|flags(lambda x:x in DET|AUX)))>0
        if (mask&novel).any():mask&=novel
        return Domain(mask,'participant','exclude pure dates, counts and place adjuncts',stamp)
    if q and q[0]=='where':
        return Domain(count(~(times|numeric))>0,'location','exclude bare dates and quantities',stamp)
    return Domain(np.ones(m,bool),'','open role',stamp)
