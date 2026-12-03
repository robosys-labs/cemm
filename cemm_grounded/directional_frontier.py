"""Bounded directional surface evidence for the existing native graph.

This is an adapter, not a metaphor dictionary. It owns the whole recognized
matrix and retains a missing target dimension or reference frame explicitly.
Other scopes remain with the ordinary recursive composer.
"""
from .model import Ref,Atom,Form,atom,encode
from .language import Grounder,ARTICLE,PRONOUN,BE
from .reading import explicit_category
from .relational import bind,report,property_dimension
from .native_directions import direction,ordered_projection,relative
from .grounding import constraints
from .meaning_graph import Choice
from .world import Gap
from .reasoning import WorkLimit


def _operand(world,tokens,text,refs):
    g=Grounder(world);words=[str(t).casefold() for t in tokens]
    if not words:return []
    if words in (['you'],['i']):
        ref=world.addressee if words[0]=='you' else world.speaker
        return [(ref or Ref('@discourse:'+words[0],'entity'),(),ref is None)]
    if len(words)==1 and words[0] in PRONOUN:
        return [(r,((words[0],r),),False) for r in refs.get(words[0],())]
    label=' '.join(words[1:] if words[0] in ARTICLE else words)
    # A named or definitely described participant may already be grounded.
    if words[0] not in {'a','an'}:
        existing=[r for r,e in world.entities.items() if not e.provisional and e.label==label]
        if existing:return [(r,(),False) for r in existing]
    # Native property-of nominal composition, not a lexical list of metaphors.
    if words.count('of')==1:
        i=words.index('of')
        try:
            dim=Ref(g.kind(tokens[:i]),'kind')
            if world.compatibility(dim,'property dimension') is not True:return []
            return [(bind(world,dim,r,relation='property_of'),bs,op) for r,bs,op in _operand(world,tokens[i+1:],text,refs)]
        except (Gap,WorkLimit,ValueError,TypeError,KeyError):return []
    try:
        ref=Ref(g.kind(tokens), 'kind')
        if ref.name in world.seed['kinds'] or ref in world.kind_edges():return [(ref,(),False)]
    except Gap:pass
    try:
        ref=explicit_category(g,tokens)
        if ref and (words[0] in ARTICLE or len(words)==1 or str(tokens[0])[:1].isupper()):return [(ref,(),False)]
    except Gap:pass
    return []


def compose_direction(world,text,group,references=None,*,limit=8):
    info={'status':'not_applicable','checks':0,'exhausted':False,'candidates':[]}
    if world.chronological or limit<1 or text.rstrip().endswith(('?','!')):return group,info
    tokens=Grounder(world).tokens(text);words=[str(t).casefold() for t in tokens];refs=references or {}
    if not 3<=len(words)<=40:return group,info
    # Do not take a matrix out of a larger utterance. Explicit local will,
    # ongoing and negation are supported; other constructors stay untouched.
    if set(words)&{'if','unless','because','when','while','until','before','after','and','or','but','that','which','who','every','each','all','some','no','never','may','might','could','must','should',',',';',':','"','“','”','(',')'}:return group,info
    surfs=world.seed.get('direction_surfaces',{});relations=world.seed.get('spatial_relation_surfaces',{})
    if not set(words)&(set(surfs)|{w.split()[0] for w in relations}):return group,info
    # Certainty is speaker stance, never truth. Preserve the unmodeled span.
    end=len(words);certainty=None
    for surface in world.seed.get('directional_certainty_surfaces',()):
        tail=surface.split()
        if words[-len(tail):]==tail:
            end-=len(tail);certainty=surface;break
    motion=set(world.seed['frames']['motion']['forms'])
    go=set(world.seed['frames']['go']['forms'])
    motion|={'move','moves','moved'};progressive=world.seed.get('directional_progressives',{})
    spans=lambda ts:tuple(dict.fromkeys((t.start,t.end) for t in ts))
    candidates=[];matched=False
    for i in range(1,end-1):
        head=words[i];j=i+1;wrappers=[];neg=False;mode='motion'
        if head in {'will','shall'}:
            wrappers.append('future')
            if words[j]=='not':neg=True;j+=1
            if j>=end:continue
            head=words[j];j+=1
        elif head in {'do','does','did'}:
            if words[j]!='not' or j+2>=end:continue
            neg=True;j+=1;head=words[j];j+=1
            if words[i]=='did':wrappers.append('past')
        elif head in BE:
            if j<end and words[j]=='not':neg=True;j+=1
            if j>=end:continue
            if words[j] in progressive:
                wrappers.append('ongoing');head=progressive[words[j]];j+=1
                if words[i] in {'was','were'}:wrappers.insert(0,'past')
            else:
                mode='relative'
                if words[i] in {'was','were'}:wrappers.append('past')
        if j>=end:continue
        if mode=='relative':
            for phrase,name in relations.items():
                parts=phrase.split()
                if words[j:j+len(parts)]!=parts or j+len(parts)>=end:continue
                subjects=_operand(world,tokens[:i],text,refs);objects=_operand(world,tokens[j+len(parts):end],text,refs)
                if not subjects or not objects:continue
                matched=True;dref=Ref(name,'direction');geom=direction(world,dref)
                for s,sb,so in subjects:
                    for o,ob,oo in objects:
                        n=relative(world,s,o,dref)
                        if n is not None:
                            open_=so or oo or report(world,n)[0] is not True
                            candidates.append((n,tuple(wrappers),neg,sb+ob,open_,'spatial_relation',geom))
                        elif geom and geom.frame=='observer' and s!=o:
                            n=atom('unresolved_fragment',surface=text,reason='observer_frame_unbound',subject=s,reference=o,direction=dref)
                            candidates.append((n,tuple(wrappers),neg,sb+ob,True,'observer_frame_open',geom))
            continue
        if head not in motion|go or words[j] not in surfs:continue
        if not wrappers and head in world.seed.get('completed_forms',()):wrappers.append('past')
        subjects=_operand(world,tokens[:i],text,refs)
        if not subjects:continue
        matched=True;dref=Ref(surfs[words[j]],'direction');geom=direction(world,dref)
        if not geom:continue
        tail=tokens[j+1:end];low=words[j+1:end]
        # Explicit ordered dimension versus explicit physical route. Do not
        # use a following nominal as proof that the direction is a place.
        for s,bs,open_ in subjects:
            spatial=world.compatibility(s,'spatial participant')
            known=ordered_projection(world,s,dref)
            if not tail and known is not None:
                candidates.append((known,tuple(wrappers),neg,bs,open_,'ordered_projection',geom));continue
            if low[:1]==['in'] and len(tail)>1:
                for dim,db,do in _operand(world,tail[1:],text,refs):
                    try:prop=bind(world,dim,s,relation='property_of');n=ordered_projection(world,prop,dref)
                    except (Gap,WorkLimit,ValueError,TypeError,KeyError):continue
                    if n is not None:candidates.append((n,tuple(wrappers),neg,bs+db,open_ or do,'ordered_projection',geom))
                # The unresolved restriction is still owned if no property
                # is licensed; never strip it into a bare event.
                continue
            if tail:
                for route,rb,ro in _operand(world,tail,text,refs):
                    if spatial is not False and world.compatibility(route,'spatial route') is True:
                        n=atom('motion',subject=s,direction=dref,route=route)
                        candidates.append((n,tuple(wrappers),neg,bs+rb,open_ or ro or spatial is not True or geom.frame=='observer','spatial_route',geom))
                continue
            if spatial is not False:
                n=atom('motion',subject=s,direction=dref)
                candidates.append((n,tuple(wrappers),neg,bs,open_ or spatial is not True or geom.frame=='observer','spatial_motion',geom))
            # Go/move are not guaranteed physical movement. Retain the open
            # scalar/analogical reading without supplying the missing domain,
            # orientation, valence, endpoint, or a guessed conversational act.
            if head in go|{'move','moves','moved'} or spatial is not True:
                n=atom('unresolved_fragment',surface=text,reason='directional_projection_domain_open',subject=s,direction=dref)
                # "going" may be a prospective construction; keep both
                # aspectual readings instead of treating a threat as motion.
                alternatives=[tuple(wrappers)]
                if wrappers==['ongoing'] and head in go:alternatives.append(('future',))
                for ws in alternatives:candidates.append((n,ws,neg,bs,True,'abstract_projection_open',geom))
    if not matched:return group,info
    # A recognized directional matrix may not fall back to a fictitious place
    # when its role or restriction fails. Keep a source-owned unresolved root.
    if not candidates and group and all(isinstance(c.node,Atom) and c.node.predicate=='ordered_comparison' and constraints(world,c.node) for c in group):return group,info
    if not candidates:
        n=atom('unresolved_fragment',surface=text,reason='directional_composition_open')
        candidates=[(n,(),False,(),True,'directional_composition_open',None)]
    out=[]
    for n,ws,negative,bs,open_,sense,geom in candidates:
        info['checks']+=1
        if info['checks']>limit:
            info.update(status='budget_exhausted',exhausted=True);return (),info
        if negative:n=Form('not',(n,))
        for w in reversed(ws):n=Form(w,(n,))
        if not constraints(world,n):continue
        selected=spans(tokens[:end]);deferred=spans(tokens[end:])
        if open_:deferred=spans(tokens)
        c=Choice(n,False,2.,lexical=True,source=text,selected=selected,deferred=deferred,scope_open=open_,sense=sense,bindings=bs)
        if c not in out:
            out.append(c);info['candidates'].append({'meaning':encode(n),'sense':sense,'frame':geom.frame if geom else None,'axis':geom.axis if geom else None,'sign':geom.sign if geom else None,'open':open_})
    info.update(status='directional_candidates' if out else 'directional_incompatible',certainty_surface=certainty)
    return tuple(out),info
