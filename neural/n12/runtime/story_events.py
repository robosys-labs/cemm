"""Grounded requests. A shared event list feeds both state replay and explanation."""
from event_slots import propose,verbs
from alignment import qwords,DET,PRON,NEG,MODAL,denied
from role_feedback import evidence
from neuro_infer import content

def clean(w):return ' '.join(t for t in w if t not in DET)
def question(w):
    if len(w)<4:return
    if w[:2]==['where','did'] and verbs.get(w[-1])=='move' and len(w)<=6:
        return 'read',clean(w[2:-1]),'location',None
    if w[0]!='why':return
    if w[1] in ("couldn't","can't","didn't") or w[1:3] in (['could','not'],['did','not']):
        buy=next((i for i,t in enumerate(w) if t in ('buy','purchase','pay','afford')),None)
        if buy is not None and 2<buy<=5:
            return 'prerequisite',clean([x for x in w[2:buy] if x!='not']),None,None
    if w[1]=='did' and not denied(w):
        j=next((i for i in range(3,len(w)) if verbs.get(w[i]) in ('move','arrive')),None)
        if j and j<=5:
            return 'purpose',clean(w[2:j]),None,clean([x for x in w[j+1:] if x not in ('to','into','there')])

def translate(ev,aliases=None):
    translated={};mentions={}
    # Repeated names within a short story can ground a pronoun only with one prior participant.
    for e in ev:
        raw=e['raw'].strip();site=e['id']
        hint=next(iter(mentions.items())) if len(mentions)==1 else None
        z=propose(site,raw,hint,aliases)
        if z:
            translated[site]=z
            role=dict(z.arguments)
            actor=role.get('actor',role.get('value') if role.get('axis')=='owner' else role.get('subject'))
            if actor:mentions.setdefault(actor,z.dependencies)
            if z.operation in ('give','lend'):mentions.setdefault(role['to'],z.dependencies)
        else:
            import re
            w=qwords(raw)
            if w and w[0] not in PRON|DET|{'then','later','finally','next','when','after','as','before','on','in','at','but','it'} and raw[:1].isupper():
                mentions.setdefault(w[0],(site,))
            if set(w)&{'and','or'}:
                for name in re.findall(r'\b[A-Z][a-z]+\b',raw):mentions.setdefault(name.lower(),(site,))
    return translated

def supports(translated,sites):
    return sorted({i for k in sites for i in (translated[k].dependencies if k in translated else (k,))})
def proposal_trace(translated,sites):
    return [z.record() for k,z in translated.items() if k in sites]

def prove(view,ev,translated,events,req,w,simulate,semantic_step):
    mode,actor,_,dest=req
    selected=[z for z in translated.values() if dict(z.arguments).get('actor')==actor]
    def hold(reason):
        return None,[],dict(mode=mode,state=reason,live=False,translation=proposal_trace(translated,translated))
    wants=[z for z in selected if z.operation=='want']
    moves=[z for z in selected if z.operation=='move']
    if mode=='purpose':
        moves=[z for z in moves if z.goal and (not dest or dict(z.arguments)['to']==dest)]
        if len(moves)!=1:
            if any(qwords(e['raw'])[:1] in (['he'],['she'],['they']) and qwords(e['raw']).count('to')>=2 and
                   dest and set(dest.split())<=set(qwords(e['raw'])) for e in ev):
                return hold('unresolved actor')
            if wants and dest and len(ev)<=3 and not moves and not any(z.operation=='move' for z in selected):
                return hold('missing action')
            return
        action=moves[0];answer='to '+action.goal
        used=[action];assumptions=[]
        needs=[z for z in wants if z.site<action.site and set(content(dict(z.arguments)['item']))<=set(content(action.goal))]
        if len(needs)==1:used.insert(0,needs[0])
    else:
        # Conditional on this being the only means of payment. No inference about wealth.
        wallets=[z for z in selected if z.operation=='place' and dict(z.arguments)['item'] in ('wallet','purse','cash','money')
                 and qwords(z.raw)[1:2] in (['left'],['forgot'])]
        intent=[z for z in wants if set(content(dict(z.arguments)['item']))&set(content(' '.join(w)))-{'buy','purchase','pay','afford',actor}]
        if not wallets and not intent and not (moves and len(ev)<=3):return
        if len(wallets)!=1 or len(intent)!=1 or not moves:return hold('missing payment prerequisites')
        wallet=wallets[0];location=dict(wallet.arguments)['to']
        moves=[x for x in moves if x.site>wallet.site and dict(x.arguments)['to']!=location]
        if len(moves)!=1 or not intent[0].site<wallet.site:return hold('ambiguous attempt')
        action=moves[0]
        if not set(w)&{'first','initially'} and any(set(qwords(e['raw']))&{'returned','later','closed','paid','found','card','borrowed','got'} for e in ev if e['id']>wallet.site):
            return hold('competing payment episode')
        used=[intent[0],wallet,action];answer=wallet.raw
        assumptions=['distinct places','same funds','no alternative payment']
    ids=[z.site for z in used];deps=supports(translated,ids)
    if not evidence(view,deps):return hold('inactive evidence')
    timeline,back=simulate(events)
    steps=[]
    for n,d in timeline.decisions.items():
        if back[n] not in ids:continue
        receipt=semantic_step(d,timeline,back[n])
        if not receipt['supported']:return hold('effect unresolved')
        steps.append(dict(site=back[n],writes=d.writes,native=receipt))
    if len(steps)!=len(used):return hold('incomplete proof')
    proof=consequence(mode,actor,steps,action.goal)
    if not proof:return hold('unresolved implication')
    return answer,deps,dict(mode=mode,state='conditional' if assumptions else 'stated purpose',live=True,
         translation=proposal_trace(translated,deps),assumptions=assumptions,steps=steps,rules=proof)

def consequence(mode,actor,steps,goal):
    from semantic_math.truth import atom,Literal,Rule,Evidence,Validity,project
    from semantic_math.programs import Ref
    from semantic_math.values import q
    t=q(0,'s')
    def cell(a,k,b):
        return atom('op:state',**{'role:subject':Ref('entity:'+a),'role:dimension':Ref('axis:'+k),'role:value':Ref('value:'+b)})
    facts=[];premises=[]
    for step in steps:
        for a,k,b in step['writes']:
            premises.append(Literal(cell(a,k,b)))
            facts.append(Evidence('e:'+str(step['site']),premises[-1],'ctx:episode',Validity(t),t,'source:reading','placement:story',mode='attributed'))
    rules=[]
    if mode=='purpose':
        aim=Literal(cell(actor,'intended-outcome',goal))
        facts.append(Evidence('e:infinitive',aim,'ctx:episode',Validity(t),t,'source:reading','placement:story',mode='attributed'))
        premises.append(aim)
        target=Literal(cell(actor,'travel-purpose',goal))
        rules=[Rule('rule:purpose',tuple(premises),target,1,'def:purpose')]
    else:
        cash=Literal(cell(actor,'cash-in-hand','yes'),False)
        target=Literal(cell(actor,'can-pay-with-that-cash','yes'),False)
        rules=[Rule('rule:separated',tuple(premises[1:]),cash,1,'def:separation'),
               Rule('rule:payment',(premises[0],cash),target,1,'def:payment')]
    result=project(facts,rules,'ctx:episode',t,t,1)
    if result.complete and result.status(target.atom)==('supported' if target.positive else 'denied'):
        return [z.rule_ref for z in result.proofs if z.rule_ref]
def select(answer,opts,trace):
    from scoring import norm
    if not answer:return []
    def meaning(s):
        ts=qwords(s)
        if trace.get('mode')=='prerequisite' and ts:
            ts=ts[1:] if ts[0] in ('he','she','they') or len(ts)>1 and ts[1] in ('left','forgot') else ts
        if trace.get('mode')=='purpose' and ts[:1]==['to']:ts=ts[1:]
        return norm(' '.join(ts))
    return [j for j,o in enumerate(opts or ()) if meaning(answer) and meaning(o)==meaning(answer)]
