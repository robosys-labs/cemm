"""Bounded source-owned spatial composition over native relation contracts.

Only a complete locative clause, or a classified subject with an explicit
spatial restrictor, supplies an attachment. Coordinate relation phrases reuse
one subject; unsupported attachments and modalities stay with other providers.
"""
from itertools import product
from .model import Ref, Var, Form, atom, encode
from .language import Grounder, ARTICLE, BE, PRONOUN, unresolved
from .reading import explicit_category,semantic_operand
from .directional_frontier import _operand
from .native_directions import relative
from .native_spatial import topology,preferred_change
from .meaning_graph import Choice
from .scope_frontier import both
from .grounding import constraints
from .relational import description_report,property_dimension
from .reasoning import WorkLimit, free_vars
from .world import Gap


def spatial_operand_relation(world,subject,reference,spec):
    """Native spatial construction shared by clause and owned nominal paths."""
    mode,value=spec
    return (relative(world,subject,reference,Ref(value,'direction')) if mode=='order'
            else topology(world,subject,reference,value))


def spatial_surfaces(world):
    return {**{key:('order',value) for key,value in world.seed.get('spatial_relation_surfaces',{}).items()},
            **{key:('topology',value) for key,value in world.seed.get('topology_surfaces',{}).items()}}


def retain_spatial_binding(world,surface):
    """Record a consumed source-local relation alias in the native proof trace."""
    marker=world.learned_forms.get(surface)
    if marker is not None and marker not in world.interpretation_refs:
        world.interpretation_refs.append(marker)


def spatial_complement(g,subject,words,text,query=False):
    """Compose an explicit relation around an already owned participant.

    The clause/binder supplies the participant. Reuse the same seeded relation
    surfaces and native constructors as the full spatial frontier, without
    inventing a witness or requiring a quantified child to stand alone.
    """
    if g.w.chronological or not words:return None
    low=[word.lower() for word in words]
    if low[0] in g.w.seed.get('spatial_locative_surfaces',()):
        words=words[1:];low=low[1:]
    surfaces=spatial_surfaces(g.w)
    matches=[(len(surface.split()),spec,surface) for surface,spec in surfaces.items()
             if low[:len(surface.split())]==surface.split() and len(low)>len(surface.split())]
    if not matches:return None
    width,spec,surface=max(matches,key=lambda row:row[0]);tail=words[width:]
    # Other providers own clause coordination and force. Do not absorb them
    # into a fictitious reference nominal for a locally recognizable relation.
    if any(word.lower() in {'and','or','if','unless','because','while','when',';',':',','} for word in tail):return None
    from .grounding import conceptual_operand
    label=' '.join(word.lower() for word in (tail[1:] if tail[0].lower() in ARTICLE else tail))
    generic=(isinstance(subject,Var) or conceptual_operand(g.w,subject)) and not g.w.candidates(label)
    reference=g.np(tail,text,query=query,concept=True,
        as_kind=generic,allow_new=not query,allow_label=True)
    node=spatial_operand_relation(g.w,subject,reference,spec)
    if node is None:raise Gap('spatial_relation_unresolved')
    retain_spatial_binding(g.w,surface)
    return node


def compose_spatial(world,text,group,references=None,*,limit=8):
    info={'status':'not_applicable','checks':0,'exhausted':False,'candidates':[]}
    if world.chronological or text.rstrip().endswith(('?','!')):return group,info
    g=Grounder(world);ts=g.tokens(text);words=[str(t).casefold() for t in ts];refs=references or {}
    if not 3<=len(ts)<=64 or set(words)&{'if','unless','because','when','while','until','before','after','but','that','which','who','never','may','might','could','must','should',';',':',',','"','“','”','(',')'}:return group,info
    surfs=spatial_surfaces(world)
    markers=sorted(((tuple(k.split()),v) for k,v in surfs.items()),key=lambda kv:-len(kv[0]))
    def marker(i):
        return next(((len(k),v) for k,v in markers if tuple(words[i:i+len(k)])==k),None)
    def spatial(s,o,spec):
        return spatial_operand_relation(world,s,o,spec)
    def result(candidates):
        out=[]
        for n,bindings,open_,sense in candidates:
            info['checks']+=1
            if info['checks']>limit:raise WorkLimit('spatial_candidate_budget')
            if free_vars(n) or not constraints(world,n):continue
            # Only directly asserted class conjuncts may license sibling roles.
            from .concept_frontier import positive
            from .model import Atom
            classes=[v for v in positive(n) if isinstance(v,Atom) and v.predicate=='isa']
            trial=world
            if classes:
                trial=world.fork();trial.step+=1;trial.input_id='hypothetical:spatial-role-check'
                for v in classes:trial.admit(v,text)
            status,_,_=description_report(trial,n)
            if status is False:continue
            open_=open_ or status is not True or unresolved(n)
            spans=tuple((t.start,t.end) for t in ts)
            c=Choice(n,False,3.+len(ts)*.55,True,text,spans,spans if open_ else (),False,sense,tuple(dict.fromkeys(bindings)))
            if c not in out:
                out.append(c);info['candidates'].append({'meaning':encode(n),'open':open_,'sense':sense})
        if out:info['status']='spatial_composed';return tuple(out),info
        return group,info
    try:
        # A preference establishes an owner-relative ordered tendency, not an
        # actual change, an outcome, or a globally desirable dimension.
        prefs=world.seed.get('ordered_preference_surfaces',())
        for i,w in enumerate(words[1:-2],1):
            if w not in prefs:continue
            comparative=world.seed.get('progressive_comparatives',{}).get(words[i+1],{})
            if comparative.get('direction') not in {'increase','decrease'}:continue
            cs=[]
            for owner,ob,oo in _operand(world,ts[:i],text,refs):
                if owner not in world.entities or world.entities[owner].provisional:continue
                for prop,pb,po in _operand(world,ts[i+2:],text,refs):
                    dim=property_dimension(world,prop)
                    if dim is None or world.compatibility(dim,'ordered property') is not True:continue
                    cs.append((preferred_change(owner,prop,comparative['direction']),ob+pb,oo or po,'native_ordered_preference'))
            if cs:return result(cs)
        # A source-owned relative anchor in an existential possession clause:
        # each X has at its <center/boundary> a Y. Reuse native binder algebra.
        if words[0] in {'each','every'}:
            cuts=[i for i,w in enumerate(words) if w in {'has','have'}]
            if len(cuts)!=1:return group,info
            i=cuts[0];owner=explicit_category(g,ts[1:i])
            if not owner or words[i+1:i+3]!=['at','its'] or i+5>=len(ts) or words[i+4] not in {'a','an'}:return group,info
            anchor=world.seed['topology_surfaces'].get('at the '+words[i+3]+' of')
            if anchor not in {'center','boundary'}:return group,info
            member=explicit_category(g,ts[i+4:]);
            if member is None:return group,info
            x=Var('@spatial:owner','entity');y=Var('@spatial:member','entity');rel=spatial(y,x,('topology',anchor))
            if rel is None:return group,info
            root=Form('forall',(Form('exists',(both((atom('has',subject=x,object=y),rel)),),y,member),),x,owner)
            return result([(root,(),False,'native_spatial_binder')])
        if set(words)&{'each','every','all','some','no'}:return group,info
        candidates=[]
        for i in range(1,len(ts)-1):
            if words[i] not in BE:continue
            subjects=_operand(world,ts[:i],text,refs)
            if not subjects:continue
            j=i+1;neg=False
            if words[j]=='not':neg=True;j+=1
            if j>=len(ts):continue
            classification=None
            # An owned spatial partitive reuses the existing part_of frame
            # and possessive nominal composer. Rank is a restriction relative
            # to this whole and domain, not a global height or a coordinate.
            if words[j] in ARTICLE and j+3<len(ts):
                rank=world.seed.get('spatial_rank_surfaces',{}).get(words[j+1]);head=j+2 if rank else j+1
                if words[head] in world.seed.get('spatial_part_heads',()) and words[head+1:head+2]==['of']:
                    domain=Ref(words[head],'kind');tail=ts[head+2:]
                    objects=_operand(world,tail,text,refs)
                    if not objects and "'" in [str(t) for t in tail]:
                        try:
                            o=semantic_operand(g,tail,text,as_kind=True,allow_new=False)
                            if o is not None and world.compatibility(o,'spatial participant') is True:objects=[(o,(),False)]
                        except (Gap,ValueError,TypeError,KeyError):pass
                    for subject,sb,so in subjects:
                        for obj,ob,oo in objects:
                            if world.compatibility(obj,'spatial participant') is not True or subject==obj:continue
                            roots=[atom('isa',subject=subject,kind=domain),atom('part_of',subject=subject,object=obj)]
                            if rank:roots.append(atom('spatial_extremum',subject=subject,reference=obj,domain=domain,rank=Ref(rank,'spatial_rank')))
                            body=both(roots)
                            if neg:body=Form('not',(body,))
                            if words[i] in {'was','were'}:body=Form('past',(body,))
                            candidates.append((body,sb+ob,so or oo,'native_spatial_composition'))
                    if candidates:continue
            if words[j] in world.seed['spatial_locative_surfaces']:j+=1
            elif not marker(j):
                # Copular nominal restrictor: only an explicitly delimited
                # grounded spatial head, not an arbitrary prefix.
                cuts=[k for k in range(j+1,len(ts)) if marker(k)]
                if not cuts or words[j] not in ARTICLE:continue
                cut=cuts[0];classification=explicit_category(g,ts[j:cut])
                if classification is None or world.compatibility(classification,'spatial participant') is not True:continue
                j=cut
            # Split only when a conjunction introduces a new explicit relation.
            # An unmarked list has different grouping and attachment semantics.
            parts=[];joins=[];k=j
            while k<len(ts):
                found=marker(k)
                if not found:break
                width,spec=found;start=k+width;end=start
                while end<len(ts) and words[end] not in {'and','or'}:end+=1
                objects=_operand(world,ts[start:end],text,refs)
                if not objects:break
                parts.append((spec,objects))
                if end==len(ts):k=end;break
                if not marker(end+1):break
                joins.append(words[end]);k=end+1
            if k!=len(ts) or not parts or len(joins)>3 or len(set(joins))>1:continue
            # Never extract the positive classification from a negated nominal.
            # Preserve its scope as part of the whole conjunction.
            if any(spec==('order',v) for spec,_ in parts for v in ('left','right','forward','backward')):continue
            total=len(subjects)
            for _,os in parts:total*=len(os)
            if total>limit:raise WorkLimit('spatial_candidate_budget')
            for s,sb,so in subjects:
                for operands in product(*(os for _,os in parts)):
                    ns=[];bindings=list(sb);open_=so
                    for (spec,_),(o,ob,oo) in zip(parts,operands):
                        n=spatial(s,o,spec)
                        if n is None:break
                        ns.append(n);bindings.extend(ob);open_|=oo
                    if len(ns)!=len(parts):continue
                    body=ns[0] if len(ns)==1 else Form(joins[0],tuple(ns))
                    if classification is not None:body=both((atom('isa',subject=s,kind=classification),body))
                    alternatives=[Form('not',(body,)) if neg else body]
                    if neg and len(ns)>1 and classification is None:
                        # "not A and B" has distinct local and broad negation
                        # readings; do not choose the grouping from proximity.
                        alternatives.append(Form(joins[0],(Form('not',(ns[0],)),*ns[1:])))
                    elif neg and len(ns)>1:
                        continue  # nested nominal negation not owned here
                    for body in alternatives:
                        if words[i] in {'was','were'}:body=Form('past',(body,))
                        candidates.append((body,bindings,open_,'native_spatial_composition'))
        return result(candidates)
    except WorkLimit:return (),{**info,'status':'budget_exhausted','exhausted':True}
    except (Gap,ValueError,TypeError,KeyError):return group,info
