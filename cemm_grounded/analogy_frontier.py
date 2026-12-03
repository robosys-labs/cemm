"""Induce *local* signed analogies from explicit semantic correspondences.

Evidence is an owned definition, not proximity of words/events. One sign
licenses only a matching-sign hypothesis; two consistent opposite examples
identify a signed map. No universal idiom or causal rule is installed.
"""
from dataclasses import replace
from .model import Atom, Form, Ref, atom, encode
from .language import Grounder, ARTICLE, PRONOUN, unresolved
from .directional_frontier import _operand, compose_direction
from .native_directions import direction
from .native_spatial import AxisMap, project_change
from .relational import property_dimension, report, bind
from .grounding import constraints, resolve
from .meaning_graph import Choice
from .world import Gap
from .reasoning import WorkLimit

LOCAL=Ref('@episode','convention')
GENERIC=Ref('ordered property','kind')
ERRORS=(Gap,WorkLimit,ValueError,TypeError,KeyError)

def correspondence(context,domain,dimension,mode,d,change):
    return atom('directional_correspondence',context=context,domain=domain,dimension=dimension,
                mode=Ref(mode,'axis_mode'),direction=d,change=Ref(change,'change'))

def contextual(context,node):
    return atom('contextual_meaning',context=context,content=node)

def _context(world,ts):
    words=[str(t).casefold() for t in ts]
    if ',' not in words:return LOCAL,0
    # Explicit local setting, not an inferred frame from an arbitrary clause.
    if words.count(',')!=1 or words[0] not in {'in','on'}:return None,0
    i=words.index(',');part=ts[1:i]
    if not 2<=len(part)<=5 or words[1]!='the' or set(words[1:i])&PRONOUN:return None,0
    try:
        label=Grounder(world).kind(part,allow_label=True)
        return Ref(words[0]+':'+label,'convention'),i+1
    except ERRORS:return None,0

def _direction(world,words):
    if words[:2]==['to','the']:words=words[2:]
    if len(words)!=1:return None
    name=world.seed['direction_surfaces'].get(words[0]);return Ref(name,'direction') if name else None

def _definition(world,text,ts,ctx,start):
    g=Grounder(world);words=[str(t).casefold() for t in ts[start:]]
    neg=False
    if words.count('means')==1:i=words.index('means');end=i+1
    elif words.count('mean')==1:
        i=words.index('mean')
        if i<3 or words[i-2:i]!=['does','not']:return None
        end=i+1;i-=2;neg=True
    else:return None
    left=words[:i];right=words[end:];a=ts[start:start+i];b=ts[start+end:]
    if not left or not right:return None
    # No partial/scoped definitions: exact owned source only.
    if set(words)&({'if','unless','when','while','because','and','or','but','may','might','could','should','must','never','not','before','after','that','which','who',';',':',',','"','“','”','(',')'}-({'not'} if neg else set())):return None
    if neg and words.count('not')!=1:return None
    progress=world.seed.get('directional_progressives',{})
    motions=set(world.seed['frames']['go']['forms'])|set(world.seed['frames']['motion']['forms'])|{'move','moves'}
    # Generic directional correspondence: the nominal change is an operator,
    # not an event involving an invented subject.
    d=_direction(world,left[1:]) if progress.get(left[0]) in motions else None
    if d and right[-1:] in (['increase'],['decrease']) and (len(right)==1 or len(right)==2 and right[0] in ARTICLE):
        n=correspondence(ctx,GENERIC,GENERIC,'scalar',d,right[-1])
    else:
        # Reuse native role and property-change composition on both sides.
        hits=[]
        for j in range(1,len(left)-1):
            if left[j] not in motions:continue
            d=_direction(world,left[j+1:])
            if d is None:continue
            for subject,bindings,open_ in _operand(world,a[:j],text,{}):
                if not bindings and not open_ and isinstance(subject,Ref) and subject.sort=='kind' and world.compatibility(subject,'entity') is True:
                    hits.append((subject,d))
        if len(set(hits))!=1:return None
        subject,d=hits[0];trial=world.fork();gg=Grounder(trial)
        try:
            node,occ=gg.decode_words(b,text);node=resolve(trial,node,occurrence=occ)
            if occ or unresolved(node) or not isinstance(node,Atom) or node.predicate!='property_change' or trial.entities!=world.entities or trial.claims!=world.claims:return None
            r=dict(node.roles);prop=r['property'];dim=property_dimension(world,prop);change=r['direction'].name
            if not dim or change not in {'increase','decrease'} or report(world,node)[0] is not True:return None
            if prop==subject==dim:mode='scalar'
            elif isinstance(prop,Atom) and prop.predicate=='property_of' and dict(prop.roles).get('subject')==subject:mode='bearer'
            else:return None
            n=correspondence(ctx,subject,dim,mode,d,change)
        except ERRORS:return None
    if report(world,n)[0] is not True:return None
    return Form('not',(n,)) if neg else n

def compose_analogy(world,text,group,refs,*,limit):
    """Source adapter only; no learnt projection is used to decode evidence."""
    info={'status':'not_applicable','checks':0,'exhausted':False,'candidates':[]}
    if world.chronological or text.rstrip().endswith(('?','!')):return group,info
    ts=Grounder(world).tokens(text)
    if not 3<=len(ts)<=48:return group,info
    ctx,start=_context(world,ts)
    if ctx is None:return group,info
    try:n=_definition(world,text,ts,ctx,start)
    except ERRORS:n=None
    spans=tuple((t.start,t.end) for t in ts)
    if n is not None:
        if limit<1:info['exhausted']=True;return (),info
        info.update(status='correspondence',checks=1,candidates=[{'meaning':encode(n),'sense':'explicit_correspondence'}])
        return (Choice(n,False,2.,True,text,spans,sense='explicit_correspondence'),),info
    if not start:return group,info
    # Use the existing directional adapter inside the explicit context.
    offset=ts[start].start
    cs,detail=compose_direction(world,text[offset:],(),refs,limit=limit)
    if detail['status']=='not_applicable':return group,info
    out=[]
    prefix=tuple((t.start,t.end) for t in ts[:start])
    for c in cs:
        # A supplied local frame may reverse even the seeded up/down map.
        # Defer default scalar readings until the frame is licensed.
        node=c.node;ws=[]
        while isinstance(node,Form) and node.op in {'future','past','ongoing','not'}:
            ws.append(node.op);node=node.args[0]
        if c.sense=='ordered_projection' and isinstance(node,Atom) and node.predicate=='property_change':
            # Direction adapter consumed the full matrix. Recover the unique
            # native direction token without rewriting the source.
            ds={Ref(world.seed['direction_surfaces'][str(t).casefold()],'direction') for t in ts[start:] if str(t).casefold() in world.seed['direction_surfaces']}
            if len(ds)==1:
                node=atom('unresolved_fragment',surface=text,reason='directional_projection_domain_open',subject=dict(node.roles)['property'],direction=next(iter(ds)))
                for w in reversed(ws):node=Form(w,(node,))
                c=replace(c,node=node,sense='abstract_projection_open',scope_open=True,deferred=c.selected)
        out.append(replace(c,node=contextual(ctx,c.node),source=text,selected=prefix+tuple((a+offset,b+offset) for a,b in c.selected),deferred=tuple((a+offset,b+offset) for a,b in c.deferred)))
    return tuple(out),{**detail,'status':'contextual_direction','context':encode(ctx)}

def infer_maps(world,groups,blocked,*,limit):
    """Fit the two possible signed isometries; negative rows rule out a fit.

    Maps are keyed by exact local convention and target type. A contrary
    source invalidates a model instead of averaging contradictory evidence.
    """
    evidence={};checks=0
    for i,g in enumerate(groups):
        if i in blocked or len(g)!=1:continue
        c=g[0]
        if c.sense!='explicit_correspondence' or c.deferred or c.scope_open or c.bindings or c.occurrence or not c.lexical:continue
        negative=isinstance(c.node,Form) and c.node.op=='not';n=c.node.args[0] if negative else c.node
        if not isinstance(n,Atom) or n.predicate!='directional_correspondence' or report(world,n)[0] is not True:continue
        r=dict(n.roles);d=direction(world,r['direction'])
        if d is None:continue
        checks+=1
        if checks>limit:return [],checks-1,True
        key=(r['context'],r['domain'],r['dimension'],r['mode'].name,d.frame,d.axis)
        evidence.setdefault(key,[]).append((i,d.sign,1 if r['change'].name=='increase' else -1,negative))
    models=[]
    for key,rows in evidence.items():
        fits=[p for p in (-1,1) if all((p*x==y)!=neg for _,x,y,neg in rows)]
        positive={x for _,x,_,neg in rows if not neg}
        status='disputed' if not fits else 'signed' if len(positive)==2 and len(fits)==1 else 'partial' if positive and len(fits)==1 else 'open'
        ctx,domain,dim,mode,frame,axis=key
        models.append(dict(context=ctx,domain=domain,dimension=dim,mode=mode,source=(frame,axis),polarity=fits[0] if len(fits)==1 else None,status=status,signs=positive,units=tuple(i for i,_,_,_ in rows)))
    return models,checks,False

def _projection(world,m,subject,dref):
    d=direction(world,dref);dim=m['dimension'];domain=m['domain']
    if not d or (d.frame,d.axis)!=m['source'] or m['status'] not in {'signed','partial'} or d.sign not in m['signs']:return None
    if m['mode']=='scalar':
        actual=property_dimension(world,subject)
        if actual is None or (domain!=GENERIC and actual!=domain):return None
        dim=actual;prop=subject
    else:
        if not isinstance(subject,Ref) or world.compatibility(subject,domain.name) is not True:return None
        try:prop=bind(world,dim,subject,relation='property_of')
        except ERRORS:return None
    return project_change(world,prop,dref,AxisMap(m['source'],('ordered',dim.name),m['polarity']))

def converge_analogies(world,groups,rows,*,limit):
    """Retain native candidates; only a complete explicitly framed mapping
    can close an exclusively scalar reading. Generic/unframed transfer stays
    a hypothesis, even when both polarities have been observed."""
    models,checks,exhausted=infer_maps(world,groups,{r['index'] for r in rows if r['graph_exhausted']},limit=limit)
    result={'models':[{**m,'signs':sorted(m['signs'])} for m in models],'uses':[],'checks':checks,'exhausted':exhausted}
    if exhausted or not models:return groups,result
    revised=list(groups)
    for i,g in enumerate(groups):
        if rows[i]['graph_exhausted']:continue
        new=[];replacements={}
        for c in g:
            if c.sense!='abstract_projection_open':continue
            n=c.node;ctx=LOCAL;wrappers=[]
            if isinstance(n,Atom) and n.predicate=='contextual_meaning':
                r=dict(n.roles);ctx=r['context'];n=r['content']
            while isinstance(n,Form) and n.op in {'future','past','ongoing','not'}:
                wrappers.append(n.op);n=n.args[0]
            if not isinstance(n,Atom) or n.predicate!='unresolved_fragment':continue
            r=dict(n.roles);subject=r.get('subject');d=r.get('direction')
            if subject is None or d is None:continue
            matches=[];disputed=False;applicable=[]
            for m in models:
                if m['context']!=ctx or i in m['units']:continue
                geom=direction(world,d)
                if not geom or (geom.frame,geom.axis)!=m['source']:continue
                # A conflicting matching domain blocks projection even if
                # a broader local model happens to support it.
                applies=(property_dimension(world,subject) is not None and (m['domain']==GENERIC or property_dimension(world,subject)==m['domain'])) if m['mode']=='scalar' else isinstance(subject,Ref) and world.compatibility(subject,m['domain'].name) is True
                if not applies:continue
                if result['checks']>=limit:result.update(exhausted=True,uses=[]);return groups,result
                result['checks']+=1
                applicable.append(m)
                if m['status']=='disputed':disputed=True;continue
                p=_projection(world,m,subject,d)
                if p:matches.append((p,m))
            if disputed or not matches or len({p for p,_ in matches})!=1:continue
            p=matches[0][0];units=sorted({u for _,m in matches for u in m['units']})
            for w in reversed(wrappers):p=Form(w,(p,))
            if ctx!=LOCAL:p=contextual(ctx,p)
            # Do not assert an abstract event in the real world from an
            # unframed convention, or eliminate physical alternatives.
            complete=(ctx!=LOCAL and len(g)==1 and not c.bindings and all(m['status']=='signed' for m in applicable) and len({m['polarity'] for m in applicable})==1 and not rows[i].get('directional_evidence',{}).get('certainty_surface') and property_dimension(world,subject) is not None)
            candidate=replace(c,node=p,scope_open=not complete,deferred=() if complete else c.deferred,sense='acquired_axis_projection')
            result['uses'].append({'unit':i,'meaning':encode(p),'evidence_units':units,'status':'contextual_agreement' if complete else 'hypothesis','committed':False})
            if complete:replacements[c]=candidate
            elif candidate not in new:new.append(candidate)
        if replacements or new:revised[i]=tuple(dict.fromkeys([replacements.get(c,c) for c in g]+new))
    return revised,result
