"""A bounded question compiler. Every answer is obtained from a single view."""
from language import tokenize,DET
from dataclasses import dataclass
from engine import REF_AXES
from signals import encode
from frames import role_goal

@dataclass
class Reply:
    a:str
    trace:list
    status:str
    details:dict|None=None
    def __str__(self):return self.a+'\n'+'\n'.join('  '+x for x in self.trace)

def label(v,k):
    if k not in v.entities:return str(k)
    r=v.entities[k]
    return r['label']+(' ['+k+']' if len(v.resolve(r['label'],r['scope']))>1 else '')

def display(v,axis,value):
    return label(v,value) if axis in REF_AXES else value

def describe(v,n):
    r=v.rows[n]
    if r['kind']!='event':return f"#{n} {r['kind']}"
    d=v.decisions.get(n)
    sign='' if r['positive'] else 'negative '
    body=r['raw'] or (r['op']+' '+', '.join(f'{k}={x}' for k,x in r['roles'].items()))
    tag=d.phase if d else 'outside view'
    return f"#{n} · h{r['at']} · {r['source']} · {sign}{tag} · {body}"

def inspect(v,s,a):
    x=v.ask(s,a)
    evidence=list(x.evidence or x.last)+list(x.reports)
    trace=[f"Valid hour {v.at}, recorded through #{v.asof}"+(f", according to {v.source}" if v.source else '')]
    trace.extend(describe(v,n) for n in sorted({n for w in evidence for n in w.decision.deps}))
    def values(seq):
        return ', '.join(sorted({('' if w.sign else 'not ')+display(v,a,w.value) for w in seq}))
    if x.status=='unknown':
        pending=v.pending_value(s,a)
        if pending:
            ranking=pending.ranking
            order=sorted(range(len(ranking.candidates)),key=lambda i:-ranking.scores[i])
            names=[label(v,ranking.candidates[i].key[0]) for i in order]
            trace.append(describe(v,pending.id))
            for i,value in zip(order,names):
                trace.append(f'{value} · relative rank {ranking.scores[i]:.3f} · linked records {ranking.links[i].sources}')
            trace.append('The candidates are different entities. Ranking alone cannot establish identity.')
            return Reply('Which '+a+' do you mean, '+' or '.join(names)+'?',trace,'clarify')
    if x.value is not None:
        text=display(v,a,x.value)+' · '+x.status
        if x.reports:text+=' · separate reports of '+values(x.reports)
    elif x.status=='stale':
        w=x.last[0]
        text=f"Unknown now. Last {'observation' if w.e['verified'] else 'report'} at h{w.e['at']} was {values(x.last)}."
    elif x.status=='unknown':text='Unknown'
    else:text=x.status.capitalize()+' · '+values(x.evidence or x.reports)
    if x.last and x.last[0].end<=v.at:
        age=v.at-x.last[0].e['at']
        trace.append(f"Previous evidence expired at h{x.last[0].end}. No movement follows from expiry.")
        y,n,p=v.estimate(s,a,age)
        pairs=v.comparisons(s,a,age)
        if pairs:trace.append('Episode evidence '+', '.join(str(ids) for _,ids in pairs))
        if p:trace.append(f"{y} unchanged and {n} changed endpoint comparisons at {age} h. Smoothed same-value estimate {p}. This is not a current observation.")
    if x.reports:
        trace.append('Reported origins: '+', '.join(sorted({str(w.e['origin']) for w in x.reports}))+
                     '. Reports alone cannot authorize a transition.')
    if x.reports and x.last and x.last[0].end<=v.at:
        trace.append(f"Last accepted value: {values(x.last)} at h{x.last[0].e['at']}.")
    if x.status=='corroborated':text+=' · unverified'
    if v.source:text=f'According to {v.source} only · '+text
    return Reply(text,trace,x.status)

def ask(m,q,at,asof=None,*,source=None,scope='local',branch=None,choices=None,audit=False):
    w=tokenize(q)
    since=None
    exact=False
    if len(w)>4 and w[-1]=='hours' and w[-2].isdigit() and w[-4:-2] in (['the','last'],['the','past']):
        since=at-int(w[-2])
        w=w[:-4]
        if w[-1:] in (['in'],['over'],['during']):w=w[:-1]
    elif len(w)>3 and w[-2:]==['hours','ago'] and w[-3].isdigit():
        at-=int(w[-3])
        w=w[:-3]
        exact=True
    if w and w[-1]=='yesterday':at-=24;w=w[:-1];exact=True
    if len(w)>=2 and w[-2]=='at' and w[-1].lstrip('h').isdigit():
        at=int(w[-1].lstrip('h'));w=w[:-2];exact=True
    if len(w)>=3 and w[:2]==['according','to']:
        name=w[2].strip(',')
        authors={r['source'] for r in m._active(m.clock if asof is None else asof) if r['source'].casefold()==name}
        if len(authors)!=1:return Reply('Source unresolved',[],'unknown')
        requested=authors.pop()
        if source is not None and source!=requested:return Reply('Which source do you mean?',[],'clarify')
        source=requested
        w=w[3:]
    v=m.view(at,asof,source=source,branch=branch)
    reply=_resolve(v,q,w,scope,choices,since,exact)
    if reply.status!='unknown' or choices is not None:return reply
    if reply.a.startswith('Which '):return Reply(reply.a,reply.trace,'clarify')
    if not any(d.observation for d in v.decisions.values()):return reply
    question=' '.join(w) if exact or since is not None or tokenize(q)[:2]==['according','to'] else q
    return v.generate(question,scope,audit=audit,since=since,exact=exact) or reply

def _resolve(v,q,w,scope,choices,since,exact):
    def ref(words):
        name=' '.join(t for t in words if t not in DET)
        refs=v.resolve(name,scope)
        if len(refs)!=1:
            raise LookupError('Which '+name+'? '+', '.join(refs) if refs else 'Unresolved name: '+name)
        return refs[0]
    goal,_=role_goal(v,w,scope)
    occurrence=goal and goal[0] in ('give','lend','move','place')
    def inverse():
        op,slot,args=goal
        bindings={k:ref(z) for k,z in args.items()}
        return op,slot,dict(bindings,scope=scope,since=since,exact=exact)
    if choices is not None:
        if len(choices)<2 or len(set(map(encode,choices)))!=len(choices):
            return Reply('Which distinct alternatives should I compare?',[],'clarify')
        # The same role compiler runs regardless of whether options are visible.
        # Never let a popular distractor override a directional reading.
        if occurrence:
            try:
                op,slot,filters=inverse()
                matches,r=v.select_role(q,choices,op,slot,**filters)
                if r.status=='clarify':
                    return Reply('Which occurrence do you mean?',[describe(v,n) for n in r.sites],'clarify')
                if r.value:
                    trace=[describe(v,n) for n in r.sites]
                    if len(matches)!=1 or len(r.value)!=1:
                        return Reply('Which occurrence or alternative do you mean?',trace,'clarify')
                    prefix={'supported':'','claimed':'Reported only · ','assumed':'In this scenario · ',
                            'attributed':'Source account · '}[r.status]
                    return Reply(prefix+choices[matches[0]],trace,r.status)
            except LookupError as err:
                if str(err).startswith('Which '):return Reply(str(err),[],'clarify')
            if not any(d.event['mode']=='reading' for d in v.decisions.values()):
                return Reply('Which occurrence should I use?',[],'clarify')
        if w[:1] in (['did'],['has']):
            return _resolve(v,q,w,scope,None,since,exact)
        # Supplied alternatives cannot create an unlicensed relation. The old
        # option-only benchmark remains available separately through View.choices.
        trial=None
        if any(d.observation for d in v.decisions.values()):
            submitted=' '.join(w) if since is not None or exact or tokenize(q)[:2]==['according','to'] else q
            trial=v.generate(submitted,scope,since=since,exact=exact)
            validation=(trial.details or {}).get('validation',{}) if trial else {}
            if validation.get('mode') in ('constrained','withheld'):
                if trial.status!='guess':return trial
                def canon(x):return tuple(t for t in tokenize(x) if t not in DET)
                matches=[x for x in choices if canon(x)==canon(trial.a)]
                if len(matches)==1:return Reply(matches[0],trial.trace,'guess',trial.details)
                return Reply('Which alternative fits the supported argument?',trial.trace,'clarify',trial.details)
        ranked=v.choices(q,choices,scope=scope,since=since,exact=exact)
        evidence=['Relative choice scores '+str(list(zip(choices,map(lambda z:round(z,4),ranked.scores))))]
        info=dict(competition=[dict(text=x,score=ranked.scores[i],sites=ranked.links[i].sources)
                              for i,x in enumerate(choices)],agreement=ranked.agreement)
        proposal=ranked.offer
        if trial and trial.details:
            # A domain filter is not a role proof. Assess each option against
            # the live proposal pool without converting it to a source fact.
            info['reading']=trial.details
            if validation.get('mode')=='filtered':
                def canonical(x):return tuple(t for t in tokenize(x) if t not in DET)
                matched=[i for i,x in enumerate(choices) if canonical(x)==canonical(trial.a)]
                if len(matched)==1 and trial.status=='guess':
                    return Reply(choices[matched[0]],trial.trace,'guess',info)
                if ranked.winner is not None:
                    key=ranked.winner.key
                    candidate=canonical(choices[key])
                    allowed=any(canonical(c['text'])==candidate for c in trial.details['candidates'])
                    if not allowed:proposal=None
            elif (validation.get('mode')=='open' and ranked.winner is not None and
                  ranked.links[ranked.winner.key].sources and ranked.margin[ranked.winner.key]>0):
                proposal=ranked.winner
        if proposal is None:
            return Reply('Which evidence distinguishes the alternatives?',evidence,'clarify',info)
        i=proposal.key
        evidence.append('Linked units '+str(ranked.links[i].sources))
        return Reply('My best guess is '+choices[i]+'.',evidence,'guess',info)
    try:
        if w[:5]==['what','do','we','know','about']:
            k=ref(w[5:])
            facts={a:inspect(v,k,a).a for a in v.state(k)}
            possessions=v.find('owner',k)
            if possessions:facts['owns']=', '.join(label(v,x) for x in possessions)
            return Reply(' · '.join(f'{a}: {z}' for a,z in facts.items()) or 'Unknown',
                         [f'Valid h{v.at}, as of #{v.asof}'],'summary')
        if w[:2]==['who','reported'] and w[-1]=='location':
            z=w[2:-1]
            if z:z[-1]=z[-1].removesuffix("'s")
            k=ref(z)
            x=v.ask(k,'location')
            return Reply(', '.join(sorted({j.e['source'] for j in x.reports})) or 'No active reports',
                         [describe(v,j.n) for j in x.reports],'list')
        if w[:1] in (['did'],['has']) and any(x in w for x in ('move','travel','moved','travelled','traveled')):
            i=next(i for i,x in enumerate(w) if x in ('move','travel','moved','travelled','traveled'))
            k=ref(w[1:i])
            if w[i+1:] and (w[i+1]!='to' or not w[i+2:]):
                return Reply('Which destination or time interval do you mean?',[],'clarify')
            dest=' '.join(w[i+2:]).title() or None
            return transition(v,k,'location',q,since,exact,dest)
        if w[:1]==['did'] and w[-2:]==['change','owners']:
            return transition(v,ref(w[1:-2]),'owner',q,since,exact,None)
        if w[:1]==['did'] and w[-2:] in (['change','height'],['change','complexion']):
            return transition(v,ref(w[1:-2]),w[-1],q,since,exact,None)
        if w[:1]==['does'] and 'own' in w:
            i=w.index('own')
            k,s=ref(w[1:i]),ref(w[i+1:])
            ans=v.ask(s,'owner')
            signed=v.truth(s,'owner',k)
            text=('Disputed' if ans.status=='disputed' else 'Yes' if ans.value==k else
                  'No' if ans.value is not None or signed[1] else 'Unknown')
            return Reply(text+' · '+ans.status,inspect(v,s,'owner').trace,ans.status)
        if w[:1]==['where'] and w[1:2] in (['is'],['was']):return inspect(v,ref(w[2:]),'location')
        if w[:2] in (['who','owns'],['who','owned'],['who','has'],['who','had']):
            return inspect(v,ref(w[2:]),'owner')
        if w[:2]==['who','holds']:return inspect(v,ref(w[2:]),'custodian')
        if w[:2]==['what','is'] and len(w)>=4:
            if w[-2].endswith("'s"):return inspect(v,ref(w[2:-2]+[w[-2][:-2]]),w[-1])
            if 'of' in w:
                i=w.index('of')
                return inspect(v,ref(w[i+1:]),' '.join(t for t in w[2:i] if t not in DET))
        if w[:2]==['how','tall'] and w[2:3]==['is']:return inspect(v,ref(w[3:]),'height')
        if w[:2] in (['what','does'],['what','did']) and w[-1]=='own':
            k=ref(w[2:-1])
            items=v.find('owner',k)
            return Reply(', '.join(label(v,s) for s in items) or 'No supported holdings',
                         [f'{label(v,s)} · '+inspect(v,s,'owner').a+' · '+str(v.ask(s,'owner').proof) for s in items],
                         'list' if items else 'unknown')
        if occurrence:
            op,slot,filters=inverse()
            return role_reply(v,q,op,slot,**filters)
        if w[:2]==['why','does'] and 'own' in w:
            i=w.index('own')
            subject=ref(w[i+1:])
            who=ref(w[2:i])
            return explain_write(v,subject,'owner',who)
        if w==['what','is','unresolved']:
            ds=v.match(phase='held')
            return Reply(f'{len(ds)} held proposals',[describe(v,d.id)+' · '+', '.join(d.reasons) for d in ds],'list')
    except LookupError as err:return Reply(str(err),[],'unknown')
    return Reply('Unrecognized question. Use ask, match, causes or join for structured queries.',[],'unknown')

def explain_write(v,subject,axis,value):
    state=v.ask(subject,axis)
    if state.value!=value:
        if state.evidence:return Reply('The ownership premise conflicts with the active records.',[], 'clarify')
        return Reply('Ownership premise unsupported',[],'unknown')
    current={w.n for w in state.evidence if w.sign and w.value==value}
    # Reconstruct the licensed write and require the surviving consequence, not
    # merely an older event capable of having produced the same value.
    causes=[x for x in v.inverse(subject,axis,value) if x['id'] in current and x['op']!='observe']
    trace=[describe(v,n) for n in state.proof]
    if not causes:
        return Reply('I have an observation of ownership, but no established cause.',trace,'unknown')
    if len(causes)!=1:return Reply('Which ownership transition do you mean?',trace,'clarify')
    r=causes[0]
    d=v.decisions[r['id']]
    binding=r['roles']
    reason=d.event['raw'] or (r['op']+' '+', '.join(k+'='+label(v,x) for k,x in binding.items()))
    if 'actor' in binding and 'to' in binding and binding['to']==value:
        reason=label(v,binding['actor'])+' transferred the '+label(v,subject)+' to '+label(v,value)+'.'
    prefix=('In this scenario, ' if v._assumed(d) else 'According to '+v.source+', ' if v.source else '')
    return Reply(prefix+reason,trace,'assumed' if v._assumed(d) else 'attributed' if v.source else 'supported',
                 dict(route='transition',rule='inverse write',support=list(state.proof),effect=r['id']))

def role_reply(v,q,op,slot,**bindings):
    result=v.inquire(q,op,slot,**bindings)
    trace=[describe(v,n) for n in result.sites]
    if result.status=='clarify':return Reply('Which occurrence do you mean?',trace,'clarify')
    values=', '.join(label(v,x) for x in result.value)
    if not values:return Reply('No supported occurrence',trace,'unknown')
    if result.status=='claimed':values='Reported only · '+values+'. Occurrence not established.'
    if result.status=='assumed':values='Under this assumption · '+values
    if result.status=='attributed':values=f'According to {v.source} · '+values
    if result.ranking.scores:
        trace.append('Relative support within these alternatives '+str(
            [(label(v,x.key),round(y,3)) for x,y in zip(result.ranking.candidates,result.ranking.scores)]))
    return Reply(values,trace,'list' if result.status=='supported' else result.status)

def transition(v,k,axis,q,since,exact,target):
    r=v.change(k,axis,q,since=since,exact=exact,target=target)
    who=label(v,k)
    loc=axis=='location'
    old=display(v,axis,r.prior) if r.prior else ''
    new=display(v,axis,r.value) if r.value else ''
    action='moved' if loc else 'changed '+axis
    trace=[f'Hour {v.at} · journal through #{v.asof} · {r.reason}']+[describe(v,n) for n in r.sites]
    if r.ranking:
        trace.append('Ranking of the two explanations · unchanged {:.3f} · changed {:.3f}. '
                     'These are relative scores. They do not estimate the probability of a destination.'.format(*r.ranking.scores))
        if max(map(abs,r.ranking.margin))<1e-8:
            trace.append('The text alone did not distinguish these explanations. The ordering comes from prior observations.')
        trace.append(f'{r.origins} distinct report origins. Copies count once.' if r.origins!=1 else
                     'Only one report origin survives deduplication.')
        if r.estimate is not None:
            pairs=v.comparisons(k,axis,r.lag)
            if pairs:trace.append('Earlier endpoint pairs '+', '.join(str(ids) for _,ids in pairs))
            trace.append(f'At a {r.lag}-hour lag the smoothed same-endpoint estimate is {r.estimate}. '
                         'Earlier comparisons cannot establish this trip.')
    if r.status in ('event','inferred','assumed','attributed','guess'):
        origin=f' from {old}' if old else ''
        destination=f' to {new}' if new else ''
        body=f'{who} {action}{origin}{destination}.'
        if r.status=='guess':
            text=f'My best guess is that {who} {action}{origin}{destination}. The later reports are unverified.'
        elif r.status=='attributed':text=f'According to {v.source}, '+body
        elif r.status=='assumed':text='In this scenario, '+body
        elif r.status=='inferred':text='Yes, based on the two recorded values. '+body
        else:text='Yes. '+body
    elif r.status=='denied':text=f'There is an explicit denial. Which time interval should I check for {who}?'
    elif r.status=='unknown':text=f'I have no {axis} evidence for {who} in that window.'
    elif r.reason=='instant unspecified':text=f'Do you mean at hour {v.at} exactly, or any time before then?'
    elif r.reason in ('denied occurrence','conflicting occurrence','conflicting endpoint','disputed anchor'):
        text=f'Which account of {who}’s {axis} should I use to check the change?'
    elif target and new and str(target).casefold()!=str(new).casefold():
        text=f'The report mentions {new}. Do you mean a separate trip to {target}?'
    elif old and new and old!=new:
        text=f'Can you confirm that {who} {action} from {old} to {new}?'
    elif r.reason=='reported operation':
        text=f'Can you confirm the reported change in {who}’s {axis}'+(f' to {new}' if new else '')+'?'
    elif old and loc:
        text=f'{who} was last recorded in {old}. Where was {who} seen next?'
    elif old:text=f'The last recorded {axis} was {old}. What was the next value?'
    else:text=f'What was {who}’s earlier {axis}?'
    return Reply(text,trace,r.status)
