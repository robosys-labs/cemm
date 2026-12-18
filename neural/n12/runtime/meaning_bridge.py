"""Ground simple discourse in CEMM's event contracts and native meaning substrate.

The source journal is immutable. A separate simulated timeline uses ordinal
record positions. The interpreter cannot admit a proposition to the source.
"""
from engine import Machine,BUILTINS,fill
from frames import _frame,_LEX,_MASK,_PRONOUN
from alignment import qwords,DET,NEG,MODAL
from reading import live
from role_feedback import evidence
from scoring import norm

def clean(w):
    return ' '.join(t for t in w if t not in DET)
def frame(w,lex=_LEX):
    if 'driver' in w and 'of' in w and w[1:2] in (['was'],['is']) and w.index('of')==w.index('driver')+1:
        item=clean(w[w.index('of')+1:])
        if item:return 'observe',dict(subject=item,axis='driver',value=w[0])
    if 'drove' in w and 'to' in w:
        k=w.index('drove');j=w.index('to')
        a,b,c=clean(w[:k]),clean(w[k+1:j]),clean(w[j+1:])
        if a and b and c:return 'drive',dict(actor=a,item=b,to=c)
    match=_frame(w,lex)
    if not match:return
    op,slots=match
    roles={k:clean(w[i:j]) for k,(i,j) in slots.items()}
    if not all(roles.values()):return
    if op=='owner':return 'observe',dict(subject=roles['subject'],axis='owner',value=roles['value'])
    if op not in BUILTINS or set(roles)!=set(BUILTINS[op]['required']):return
    return op,roles

def request(w):
    if not w:return
    w=[t for t in w if t not in ('now','currently','finally')]
    if not w or set(w)&(NEG|{'before','after','previously','earlier','first','originally','or','and'}):return
    if w[0]=='why':
        if w[1:2] in (['could'],['can'],['did']):
            event=frame(w[2:])
            if event and event[0] in ('give','lend') and w[1]!='did':return ('guard',event,None,None)
        if len(w)>4 and w[1] in ('was','is') and 'able' in w and 'to' in w:
            j=w.index('able')
            if w[j+1:j+2]==['to']:
                event=frame(w[2:j]+w[j+2:])
                if event and event[0] in ('give','lend'):return ('guard',event,None,None)
        if len(w)>4 and w[1] in ('does','did') and 'own' in w:
            i=w.index('own');return 'explain',clean(w[i+1:]),'owner',clean(w[2:i])
        if len(w)>4 and w[1] in ('is','was') and 'in' in w:
            i=w.index('in');return 'explain',clean(w[2:i]),'location',clean(w[i+1:])
    if w[:2] in (['who','owns'],['who','owned']):return 'read',clean(w[2:]),'owner',None
    if w[:2]==['where','is']:return 'read',clean(w[2:]),'location',None
    if w[:2]==['who','has'] and w[-2:]==['on','loan']:return 'read',clean(w[2:-2]),'custodian',None
    if w[:3]==['who','is','holding']:return 'read',clean(w[3:]),'custodian',None

def semantic_step(d,view,site):
    """Instantiate an occurrence, pre-state and effect rules from the existing contract."""
    from semantic_math.events import EventDefinition,EventDescription,Statement,Packet,Placement,process
    from semantic_math.programs import Ref
    from semantic_math.truth import Literal,Rule,Validity,atom
    from semantic_math.values import q
    def cell(s,a,z):
        return Literal(atom('op:state',**{'role:subject':Ref('entity:'+s),'role:dimension':Ref('dimension:'+a),
                                         'role:value':Ref('value:'+z)}))
    op=d.event['op']
    if op=='observe':return dict(primitive='observation',supported=d.phase=='applied')
    spec=BUILTINS[op]
    t=q(site,'s')
    kind=Ref('kind:'+op)
    event=EventDescription('description:'+str(site),'occurrence:'+str(site),kind,
               {'role:'+k:Ref('entity:'+z) for k,z in d.roles.items()},t,Ref('aspect:completed'))
    premises=[];states=[]
    if spec['guard']:
        s,a,value=fill(spec['guard'],d.roles)
        premises.append(cell(s,a,value))
        for z in d.inputs:
            if z.sign and z.value==value and [s,a,value] in z.decision.writes:
                states.append(Statement('state:'+str(z.n),cell(s,a,value),Validity(t)))
    definition='definition:'+op
    outputs=[cell(*row) for row in fill(spec['writes'],d.roles)]
    rules=tuple(Rule('rule:'+op+str(i),(event.literal,*premises),effect,1,definition) for i,effect in enumerate(outputs))
    packet=Packet('packet:'+str(site),'source:reading','interpretation:'+str(site),
        Placement('context:reading','attributed','receipt:'+str(site)),t,(event,),tuple(states))
    result=process(packet,[EventDefinition(definition,kind,1,rules,'complete')],at=t,known_at=t,generation=1)
    return dict(primitive=op,preconditions=len(premises),proofs=len(result.view.proofs),
                supported=d.phase=='applied' and all(result.view.status(out.atom)=='supported' for out in outputs),
                coverage=list(result.coverage),frontiers=[z.kind for z in result.frontiers])

def simulate(events,skip=None):
    branch=Machine(policies={'location':None})
    refs={};back={}
    for site,(op,roles,raw) in events.items():
        if site==skip:continue
        for k,label in roles.items():
            if k!='axis' and label not in refs:refs[label]=branch.entity(label,label)
        n=branch.propose(op,roles,at=site)
        back[n]=site
    return branch.view(max(events)),back

def solve(m,w,at,asof,source,scope,aliases=None):
    from story_events import question,translate,supports,proposal_trace,prove
    req=question(w) or request(w)
    if not req:return
    mode,target,axis,value=req
    v=m.view(at,asof,source=source)
    docs=live(v,scope)
    if len(docs)!=1:return
    ev=next(iter(docs.values()))
    from frames import role_goal
    _,lex=role_goal(v,w,scope)
    translated=translate(ev,aliases)
    events={};names={};blocked=[]
    for e in ev:
        raw=e['raw'].strip().rstrip('.!?')
        words=qwords(raw)
        if not words or len(words)>22:continue
        proposal=translated.get(e['id'])
        if proposal:
            f=proposal.operation,dict(proposal.arguments)
            native=frame(words,lex) if not proposal.goal and not set(words)&_PRONOUN else None
            if native and native!=f and f[0] in ('give','lend') and native[0] in ('give','lend'):
                blocked.append((e['id'],words))
                continue
        elif set(words)&(_MASK|NEG|MODAL|_PRONOUN|{'and','but','because','earlier','later','before','after','yesterday'}) or any(c in raw for c in '“”";'):
            if set(words)&(set(lex)|{'drive','drove','driver'}):blocked.append((e['id'],words))
            continue
        else:f=frame(words,lex)
        if not f:continue
        op,args=f
        if any(len(t.split())>5 for t in args.values()):continue
        events[e['id']]=(op,args,raw)
        import re
        for label in args.values():
            occurrence=re.search(r'(?<!\w)'+re.escape(label)+r'(?!\w)',raw,re.I)
            if occurrence:names[label]=occurrence[0]
    if mode in ('purpose','prerequisite'):
        return prove(v,ev,translated,events,req,w,simulate,semantic_step)
    if not events:return
    def hold(reason,ids=()):
        return None,sorted(ids),dict(mode='transition',state=reason,live=False)
    if mode=='guard':
        matches=[i for i,(op,args,_) in events.items() if (op,args)==target]
        if len(matches)!=1:return hold('missing or competing action') if matches or any(op==target[0] for op,_,_ in events.values()) else None
        focus=target[1]['item'];last=matches[0]
    else:
        focus=target;last=None
        if not any(focus in args.values() for _,args,_ in events.values()):return
    if any(set(focus.split())<=set(words) for i,words in blocked):return hold('scoped or opposing event')
    timeline,back=simulate(events)
    if mode=='guard':
        d=next(d for n,d in timeline.decisions.items() if back[n]==last)
        if d.phase!='applied' or not d.inputs:return hold('prerequisite unresolved',[last])
        writer=back[d.inputs[0].n]
        answer=events[writer][2]
    else:
        result=timeline.ask(target,axis)
        if result.value is None or value and result.value!=value:return hold('state unresolved') if mode=='explain' else None
        positive=[a for a in result.evidence if a.sign and a.value==result.value]
        if len(positive)!=1:return hold('competing writes')
        d=positive[0].decision;last=back[d.id];writer=last
        if mode=='explain' and d.event['op']=='observe':return hold('observation without mechanism')
        if any(j>last and focus in args.values() and op=='give' for j,(op,args,_) in events.items()):
            return hold('later action unresolved')
        answer=events[writer][2] if mode=='explain' else names.get(result.value,result.value)
    deps=supports(translated,[back[n] for n in d.deps])
    if not evidence(v,deps):return hold('inactive records')
    steps=[]
    for n in sorted(d.deps):
        event=timeline.decisions[n];site=back[n]
        receipt=semantic_step(event,timeline,site)
        if not receipt['supported']:return hold('unproved effect',deps)
        steps.append(dict(site=site,roles=event.roles,writes=event.writes,
            requires=[back[x.n] for x in event.inputs],native=receipt))
    necessary=[]
    for i in deps:
        surviving={k:z for k,z in events.items() if k!=i and not (k in translated and i in translated[k].dependencies)}
        alt,mapping=simulate(surviving) if surviving else (None,{})
        if alt is None:
            necessary.append(i)
            continue
        survives=any(mapping[n]==last and c.phase=='applied' and c.writes==d.writes for n,c in alt.decisions.items())
        if not survives:necessary.append(i)
    if mode=='guard' and writer not in necessary:return hold('redundant witness',deps)
    return answer,deps,dict(mode='transition',state='explained',live=True,steps=steps,
          translation=proposal_trace(translated,deps),
          necessary_for_observed_write=necessary,explaining_record=writer,clock='narrative order')
