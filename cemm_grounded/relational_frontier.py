"""Source-owned relational completion and episode-local inflection hypotheses.

A native relation's incomplete supplement must not make the lexical prefix
win as a different predicate. Number morphology supplies a provisional
concept handle only with separately owned grammatical evidence; never a
persistent alias, subtype, cardinality, or exact semantic equivalence.
"""
from dataclasses import replace
from .model import Atom, Form, Ref, atom, encode
from .grounding import atoms, constraints, resolve
from .language import Grounder, PRONOUN, ARTICLE, BE, HAVE, AUX, FUNCTION_WORDS, unresolved
from .reasoning import free_vars, WorkLimit
from .meaning_graph import Choice, mention_refs
from .concept_frontier import positive
from .source_review import describe, full
from .world import Gap

ERRORS=(Gap,WorkLimit,ValueError,TypeError,KeyError)
DEICTIC=PRONOUN|{'my','your','his','its','our','their','this','these','those','here','there','then'}


def supplement_relation(world,text,group,*,limit=8):
    """Recover a native relational matrix with an open separate utterance.

    Only a trailing action-led parenthetical, not a generic parenthesis or
    adjective, qualifies. Both the independent strict matrix and the full
    partial native composition must agree. No projection through modality,
    attribution, disjunction, negation, or reference guess.
    """
    info={'status':'not_applicable','checks':0}
    if world.chronological or limit<2 or len(group)>limit or any(full(c) for c in group) or any(c.occurrence or not c.lexical or c.scope_open or c.bindings for c in group):return group,info
    ts=Grounder(world).tokens(text);low=[str(t).casefold() for t in ts]
    if not 5<=len(ts)<=96 or low.count('(')!=1 or low.count(')')!=1 or low[-1]!=')' or text.rstrip().endswith(('?','!')):return group,info
    i=low.index('(');base=ts[:i];aside=low[i+1:-1]
    if len(base)<3 or not aside or set(low[:i])&DEICTIC:return group,info
    # A separate action-led utterance may have unresolved addressee/objects;
    # unlike a nominal restriction it has no syntactic matrix argument slot.
    # Restrict to imperative-like native action forms, not past/inflected forms.
    frame=world.seed['frames'].get(world.forms.get(aside[0],''),{})
    if not frame or frame.get('stative') or not frame.get('forms') or aside[0]!=frame['forms'][0]:return group,info
    blocked=set(world.seed['modal_forms'])|{'not','no','never','if','unless','or','but','although','though','except','only','perhaps','maybe','possibly','according','fiction','fictional','story','dream','pretend','hypothetical','imagine','suppose','question','?','!',';','"','“','”'}
    if set(low)&blocked:return group,info
    info['checks']+=1
    try:
        matrix=describe(world,text,base)
        spec=world.seed['frames'].get(matrix.predicate,{}) if isinstance(matrix,Atom) else {}
        if not spec.get('stative') or not spec.get('concept_roles') or spec.get('effects'):return group,info
        roles=dict(matrix.roles);owner=roles.get('subject')
        if not isinstance(owner,Ref) or owner.sort!='kind':return group,info
        if any(not isinstance(v,Ref) or v.sort!='kind' for v in roles.values()):return group,info
        base_spans={(t.start,t.end) for t in base}
        # Only displaced incomplete prefix categories owned by this subject;
        # a distinct relation or a complete competitor must remain open.
        for c in group:
            if not c.deferred or not isinstance(c.node,Atom) or c.node.predicate!='isa' or dict(c.node.roles).get('subject')!=owner or not set(c.selected)<=base_spans:return group,info
        trial=world.fork();trial.diagnostics=False;trial.continuous_partial=True
        info['checks']+=1
        node,occ=Grounder(trial).decode_words(ts,text);node=resolve(trial,node,occurrence=occ)
        if occ or free_vars(node) or not constraints(trial,node) or trial.entities!=world.entities or trial.events!=world.events or trial.history!=world.history or trial.claims!=world.claims:return group,info
        roots=list(positive(node));holes=[n for n in roots if isinstance(n,Atom) and n.predicate=='unresolved_fragment' and dict(n.roles).get('reason')=='parenthetical_content']
        if len(holes)!=1 or [n for n in roots if n not in holes]!=[matrix]:return group,info
        if any(a.predicate=='qualified' and dict(a.roles).get('occurrence') for a in atoms(node)):return group,info
        deferred=((ts[i].start,ts[-1].end),)
        info.update(status='native_relation_with_open_supplement',meaning=encode(matrix),deferred=deferred,displaced=[encode(c.node) for c in group])
        return (Choice(node,False,3.+len(ts)*.55,True,text,tuple((t.start,t.end) for t in ts),deferred,False,'native_relational_supplement',anchors=(owner,)),),info
    except ERRORS as exc:info['failure']=str(exc);return group,info


def _number_evidence(token_rows,label,unit):
    """Bounded grammatical plurality evidence from a distinct clause.

    Explicit present/past plural agreement or a reciprocal argument following
    one predicate token supplies number, not the truth of that predicate.
    A clause with other participants before the reciprocal does not qualify.
    """
    words=label.split();width=len(words);out=[]
    for index,ts,low in token_rows:
        if index==unit:continue
        if len(ts)>96:continue
        for j in range(len(ts)-width):
            if low[j:j+width]!=words or any(str(t)!=str(t).casefold() for t in ts[j:j+width] if t is not ts[0]):continue
            # Own a complete clause-initial nominal, optionally definite.
            start=j-1 if j and low[j-1]=='the' else j
            if start and low[start-1] not in {',',';'}:continue
            tail=low[j+width:]
            if not tail:continue
            form=None
            if tail[0] in {'are','were'}:form='plural_agreement'
            elif len(tail)>=4 and tail[0].isalpha() and tail[0] not in BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS and tail[1] in {'on','onto','with','to','against','from','beside','near','through','around','at','over','under'} and tail[2:4] in (['one','another'],['each','other']) and (len(tail)==4 or tail[4] in {',',';'}):form='reciprocal_subject'
            if form:out.append({'unit':index,'span':(ts[j].start,ts[j+width-1].end),'cue':form})
    return out


def refine_identities(world,groups,rows,*,limit=128):
    """Project provisional singular *kind* handles, not concrete witnesses.

    Source must own the exact unregistered plural phrase in a positive direct
    concept-role relation. An independent grammatical cue supports productive
    regular inflection, but not full lemma certainty. Preserve the original
    relation and keep the projection open; don't globally rename anything.
    """
    info={'checks':0,'exhausted':False,'hypotheses':[]}
    if world.chronological or len(rows)>32:return groups,info
    out=list(groups);receipts=info['hypotheses'];g=Grounder(world);token_rows=[]
    for row in rows:
        ts=g.tokens(row['text']);token_rows.append((row['index'],ts,[str(t).casefold() for t in ts]))
    registered=set(world.seed['kinds'])|set(world.learned_kinds)|{r.name for r in world.kind_edges()}
    for i,group in enumerate(groups):
        if not group or len(group)>8 or any(not full(c) or c.bindings for c in group) or len({c.node for c in group})!=1:continue
        c=group[0];n=c.node
        spec=world.seed['frames'].get(n.predicate,{}) if isinstance(n,Atom) else {}
        if not spec.get('stative') or not spec.get('concept_roles') or spec.get('effects'):continue
        ts=g.tokens(c.source);low=[str(t).casefold() for t in ts];selected=set(c.selected)
        if selected!={(t.start,t.end) for t in ts}:continue
        additions=[];deferred=[]
        for role,value in n.roles:
            if role not in spec['concept_roles'] or not isinstance(value,Ref) or value.sort!='kind' or value.name in registered:continue
            words=value.name.split();head=words[-1];stem=g.singular(head)
            # Known/exact names, plural-only words with recognized stems,
            # irregular and ambiguous orthographic endings stay untouched.
            if len(words)<2 or head in registered or stem in registered or head in world.forms or stem in world.forms or stem==head or head!=stem+'s' or len(stem)<4 or head.endswith(('ss','us','is','ies','ses','xes','zes','ches','shes','ics')):continue
            if any(not w.isalpha() or w in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN or w in world.seed['non_head_modifiers'] for w in words):continue
            matches=[j for j in range(len(ts)-len(words)+1) if low[j:j+len(words)]==words]
            if len(matches)!=1:continue
            j=matches[0];span=(ts[j].start,ts[j+len(words)-1].end)
            if j and low[j-1] in ARTICLE or any(str(t)!=str(t).casefold() for t in ts[j:j+len(words)]):continue
            if info['checks']>=limit:return groups,{'checks':info['checks'],'exhausted':True,'hypotheses':[]}
            info['checks']+=1;evidence=_number_evidence(token_rows,value.name,i)
            if not evidence:continue
            identity=Ref(' '.join(words[:-1]+[stem]),'kind');q=atom(n.predicate,**{**dict(n.roles),role:identity})
            if not constraints(world,q):continue
            additions.append(q);deferred.append(span)
            receipts.append({'unit':i,'role':role,'original':encode(value),'hypothesis':encode(identity),'meaning':encode(q),'source_span':span,'evidence':evidence,'status':'provisional_inflection','closed':False})
        if additions:
            out[i]=tuple(replace(c,node=Form('and',(c.node,*additions)),deferred=tuple(dict.fromkeys((*c.deferred,*deferred))),anchors=mention_refs(c)) for c in group)
    return out,info


def compose_nominal_description(world,text,group,*,limit=8):
    """Scope a shared nominal head, coordinated properties, and a reduced
    stative description using native predicates. Unknown modifier senses retain
    a competing open interpretation; no independent fact is certified.

    Only a missing descriptive group is eligible. All consumed boundaries are
    source-owned and the reduced predicate must be a seeded stative alias.
    """
    from .reading import open_attachment, explicit_category
    from .relational import description_report
    from .language import unresolved
    info={'status':'not_applicable','checks':0}
    if group or world.chronological or limit<2 or text.rstrip().endswith(('?','!')):return group,info
    g=Grounder(world);ts=g.tokens(text);low=[str(t).casefold() for t in ts]
    if not 4<=len(ts)<=64:return group,info
    forbidden=set(world.seed['modal_forms'])|set(world.seed['non_head_modifiers'])|DEICTIC|{'not','never','no','if','unless','because','while','when','before','after','but','although','though','according','possibly','maybe','perhaps','only','some','any','all','every','each','fiction','fictional','story','dream','pretend','hypothetical','imagine','suppose','question','?','!',';',',','(',')','"','“','”'}
    if set(low)&forbidden or any(w.startswith(('non-','pseudo-')) for w in low):return group,info
    cuts=[i for i,w in enumerate(low) if w in BE]
    if len(cuts)!=1 or low[cuts[0]] not in {'is','are'} or not 1<=cuts[0]<len(ts)-2:return group,info
    cut=cuts[0];copula=low[cut];prefix=low[:cut]
    # Only generic declarative subjects: explicit indefinite or plural head
    # with present plural agreement. Never coerce a situated person/name.
    if not (prefix[0] in {'a','an'} and copula=='is' or prefix[0] not in ARTICLE and copula=='are' and g.singular(prefix[-1])!=prefix[-1] and g.singular(prefix[-1]) in world.seed['kinds']):return group,info
    owner=explicit_category(g,ts[:cut] if copula=='is' else [*ts[:cut-1],g.nominal_head(low[cut-1])]);
    if owner is None or world.candidates(owner.name):return group,info
    start=cut+1
    if low[start] in {'a','an'}:start+=1
    elif copula=='is':return group,info
    # A lexical copular alias with a native, single concept-valued role can
    # also occur as a reduced relative on its preceding nominal controller.
    aliases=[]
    for phrase,surface in world.seed['predicate_phrases'].items():
        parts=phrase.split();frame=world.forms.get(surface);spec=world.seed['frames'].get(frame,{})
        if len(parts)!=2 or parts[0]!=copula or not spec.get('stative') or not spec.get('describe_nested') or spec.get('effects'):continue
        pattern=spec.get('pattern',())
        if not pattern:continue
        for j in range(start+1,len(ts)-2):
            if low[j]==parts[1] and pattern[0]==[low[j+1]]:aliases.append((j,surface))
    if len(aliases)>1:return group,info
    stop=aliases[0][0] if aliases else len(ts)
    if stop<=start+1:return group,info
    category=g.nominal_head(low[stop-1]);kind=Ref(category,'kind')
    if category not in world.seed['kinds'] or world.compatibility(kind,'entity') is not True or world.compatibility(owner,category) is False:return group,info
    if copula=='are' and category==low[stop-1]:return group,info
    # The coordinated terms must have a single native property dimension.
    # Hyphenated combinations of known values identify the dimension, but
    # not a value: keep the original surface under the choice operator.
    props=world.seed['properties']
    def prop(surface):
        if surface in props:return props[surface][0],False
        bits=surface.split('-');dims={props[b][0] for b in bits if b in props}
        if len(bits)==2 and all(b in props for b in bits) and len(dims)==1:return next(iter(dims)),True
        return None
    if prop(low[start]) is None:return group,info
    pos=start;parts=[];joins=[];open_spans=[]
    while pos<stop-1 and prop(low[pos]):
        dim,unknown=prop(low[pos]);parts.append((pos,dim,unknown));pos+=1
        if pos<stop-1 and low[pos] in {'and','or'}:
            if pos+1>=stop-1 or prop(low[pos+1]) is None:return group,info
            joins.append(low[pos]);pos+=1
        else:break
    if len(parts)<2 or len(parts)>5 or len(joins)!=len(parts)-1 or len(set(joins))!=1 or len({d for _,d,_ in parts})!=1:return group,info
    # Unfamiliar hyphenated modifiers may alter classification. Do not infer
    # their senses or silently strip them: the whole candidate is provisional.
    rest=ts[pos:stop-1]
    if len(rest)>2 or any('-' not in str(t) or not all(p.isalpha() for p in str(t).split('-')) for t in rest):return group,info
    trial=world.fork();trial.diagnostics=False;gg=Grounder(trial);info['checks']+=1
    try:
        terms=[]
        for i,dim,unknown in parts:
            if unknown:
                terms.append(atom('unresolved_property',subject=owner,surface=low[i]));open_spans.append((ts[i].start,ts[i].end))
            else:terms.append(gg.pred(owner,[copula,ts[i]],text,scoped=True))
        roots=[atom('isa',subject=owner,kind=kind),Form(joins[0],tuple(terms))]
        for t in rest:
            roots.append(open_attachment(owner,[t],'nominal_modifier_meaning_open',operand=kind));open_spans.append((t.start,t.end))
        grounding_spans=[]
        if aliases:
            j,surface=aliases[0];relation=gg.pred(owner,[surface,*ts[j+1:]],text,scoped=True)
            spec=world.seed['frames'].get(relation.predicate,{}) if isinstance(relation,Atom) else {}
            if not spec.get('describe_nested') or unresolved(relation):return group,info
            grounded,_,_=description_report(trial,relation)
            if grounded is False:return group,info
            if grounded is None:grounding_spans.append((ts[j].start,ts[-1].end))
            roots.append(relation)
        node=Form('and',tuple(roots))
        if free_vars(node) or not constraints(trial,node) or trial.entities!=world.entities or trial.events!=world.events or trial.history!=world.history or trial.claims!=world.claims:return group,info
        selected=tuple((t.start,t.end) for t in ts);score=3.+len(ts)*.55
        main=Choice(node,False,score,True,text,selected,tuple((*open_spans,*grounding_spans)),False,'native_hierarchical_nominal',anchors=(owner,))
        out=[main]
        if open_spans:
            # Unknown modifiers do not authenticate the preferred matrix.
            # Preserve an explicit unresolved competitor with unknown weight.
            hole=open_attachment(owner,ts[start:],'nominal_scope_open')
            out.append(Choice(hole,False,score-2.,False,text,selected,((ts[start].start,ts[-1].end),),True,'open_nominal_scope',anchors=(owner,)))
        info.update(status='hierarchical_nominal',meaning=encode(node),open_spans=open_spans,grounding_spans=grounding_spans,alternatives=len(out))
        return tuple(out),info
    except ERRORS as exc:
        return group,{**info,'failure':str(exc)}


def compose_recursive_operand(world,text,group,*,limit=8):
    """Recover a missing positive, descriptive matrix with a recursive operand.

    Native frames own the matrix; nominal operators own their children. A
    spatial nominal's genitive sense is a hypothesis, not a type lesson.
    Explicitly unsupported locatives/operations stay inside their restrictor.
    This bounded fallback cannot admit a fact or execute an event.
    """
    from .reading import explicit_category,open_attachment,RELATIVE
    from .relational import description_report
    from .native_directions import relative
    from .native_spatial import topology
    from .operand_frontier import _positive_native
    info={'checks':0,'status':'not_applicable'}
    if group or world.chronological or limit<2 or text.rstrip().endswith(('?','!')):return group,info
    trial=world.fork();trial.diagnostics=False;g=Grounder(trial);ts=g.tokens(text);low=[str(t).casefold() for t in ts]
    blocked=set(world.seed['modal_forms'])|{'not','never','no','if','unless','because','although','though','but','or','every','each','all','some','only','perhaps','maybe','possibly','according','said','says','believe','believes','imagine','pretend','fictional','story','"','“','”',';',':',',','(',')','[',']'}|DEICTIC
    if not 7<=len(ts)<=64 or set(low)&blocked:return group,info
    if any(w=="'" and (i==0 or low[i+1:i+2]!=['s']) for i,w in enumerate(low)):return group,info
    # Match a declared stative frame with a delimited entity-valued operand.
    anchors=[]
    for i in range(1,len(ts)-2):
        f=world.forms.get(low[i]);spec=world.seed['frames'].get(f,{})
        pat=spec.get('pattern',())
        if not spec.get('describe_nested') or not spec.get('stative') or spec.get('effects') or len(pat)!=2 or not isinstance(pat[0],list) or low[i+1] not in pat[0] or pat[1]!='content':continue
        owner=explicit_category(g,ts[:i])
        if owner and low[0] in ARTICLE:anchors.append((i,owner,f))
    if len(anchors)!=1:return group,info
    i,owner,frame=anchors[0];tail=ts[i+2:];words=[str(t).casefold() for t in tail]
    if len(words)<4 or words[1]!='of':return group,info
    head=Ref(g.nominal_head(words[0]),'kind')
    if world.compatibility(head,'spatial participant') is not True:return group,info
    # In this profile the head has native spatial grounding. Its exact
    # genitive relation is ambiguous: composition versus part of a whole.
    # Do not flatten the complement list into peers of that head.
    info['checks']+=1
    markers={**{tuple(k.split()):('order',v) for k,v in world.seed['spatial_relation_surfaces'].items()},**{tuple(k.split()):('topology',v) for k,v in world.seed['topology_surfaces'].items()}}
    marker_keys=sorted(markers,key=len,reverse=True);steps=0;open_spans=[]
    def words_of(parts):return [str(t).casefold() for t in parts]
    def at_marker(ws,j):return next((k for k in marker_keys if tuple(ws[j:j+len(k)])==k),None)
    def hole(subject,parts,reason,**roles):
        open_spans.append((parts[0].start,parts[-1].end))
        return open_attachment(subject,parts,reason,**roles)
    def restrict(subject,*conditions):
        return atom('restricted',subject=subject,content=conditions[0] if len(conditions)==1 else Form('and',conditions))
    def nominal(parts,depth=0):
        nonlocal steps
        steps+=1
        if steps>64 or depth>6 or not parts:raise WorkLimit('recursive_operand_budget')
        ws=words_of(parts)
        # Unknown multi-place relation stays an open restriction rather than
        # a fabricated binary order or a new kind named "X between Y".
        cuts=[j for j in range(1,len(parts)-1) if ws[j]=='between']
        if cuts:
            if len(cuts)!=1:raise Gap('recursive_between_scope')
            j=cuts[0];base=nominal(parts[:j],depth+1);other=nominal(parts[j+1:],depth+1)
            return restrict(base,hole(base,parts[j:],'nominal_relation_open',reference=other))
        # Coordinate within the already owned operand; never split a clause.
        joins=[j for j,w in enumerate(ws) if w=='and']
        if joins:
            if len(joins)>4 or any(w in RELATIVE or w in world.forms and w not in world.seed['kinds'] for w in ws):raise Gap('recursive_coordination_scope')
            members=[];start=0
            for end in joins+[len(parts)]:
                members.append(atom('member',subject=nominal(parts[start:end],depth+1)));start=end+1
            return atom('collection',content=Form('and',tuple(members)))
        # The existing native nominal decoder handles possessives, material
        # forms, modifiers and exact unknown conceptual identities.
        return g.np(parts,text,as_kind=True,concept=True,allow_new=False)
    try:
        # A single explicit relative belongs to the nominal construction;
        # retain an alternative attachment rather than certify that choice.
        rels=[j for j,w in enumerate(words) if j>1 and w in RELATIVE]
        if len(rels)>1:raise Gap('recursive_relative_scope')
        stop=rels[0] if rels else len(tail);description=tail[2:stop];ws=words_of(description)
        positions=[(j,at_marker(ws,j)) for j in range(1,len(ws)-1) if at_marker(ws,j)]
        if len(positions)>1:raise Gap('recursive_spatial_scope')
        cut=positions[0][0] if positions else len(description)
        materials=nominal(description[:cut]);conditions=[]
        if positions:
            j,key=positions[0];target=nominal(description[j+len(key):]);kind,value=markers[key]
            spatial=relative(trial,head,target,Ref(value,'direction')) if kind=='order' else topology(trial,head,target,value)
            if spatial is None:raise Gap('recursive_spatial_roles')
            conditions.append(spatial)
        if rels:
            clause=tail[stop+1:];cl=words_of(clause)
            if len(clause)<2:raise Gap('recursive_relative_body')
            try:
                body=_positive_native(trial,head,clause,text)
                if unresolved(body):raise Gap('recursive_operation_open')
                conditions.append(body)
            except ERRORS:
                # Reuse the existing action frame's direct object boundary,
                # but not its unlicensed actor type or effect. Keep the source
                # locative as an argument of the open description, not a fact.
                spec=world.seed['frames'].get(world.forms.get(cl[0]),{})
                if spec.get('pattern')!=['object']:raise Gap('recursive_operation_roles')
                loc=[j for j,w in enumerate(cl) if j>1 and w in {'in','on','at'}]
                if len(loc)>1:raise Gap('recursive_operation_location')
                end=loc[0] if loc else len(clause);obj=nominal(clause[1:end]);roles={'object':obj}
                if loc:roles['location']=nominal(clause[end+1:]);roles['location_marker']=cl[end]
                conditions.append(hole(head,clause,'operation_sense_open',**roles))
        # Both material and whole-part readings remain provisional. An
        # ambiguous relative/location could instead belong to the complement.
        spans=tuple((t.start,t.end) for t in ts);deferred=((tail[0].start,tail[-1].end),)
        roots=[];score=3.+len(ts)*.55
        for relation,role in [('composed_of','content'),('part_of','object')]:
            body=atom(relation,subject=head,**{role:materials})
            operand=restrict(head,body,*conditions)
            n=atom(frame,subject=owner,content=operand)
            if not constraints(trial,n) or free_vars(n) or description_report(trial,n)[0] is False:continue
            roots.append(Choice(n,False,score,True,text,spans,deferred,False,'recursive_native_operand',anchors=(owner,)))
        if not roots or len(roots)+1>limit:return group,info
        # All unresolved attachment alternatives are represented by this
        # explicit remainder; they cannot license a strict common assertion.
        roots.append(Choice(open_attachment(owner,tail,'recursive_attachment_open'),False,score-2.,False,text,spans,deferred,True,'open_recursive_attachment',anchors=(owner,)))
        if any(getattr(trial,k)!=getattr(world,k) for k in ('entities','events','history','claims')):return group,info
        info.update(status='recursive_operand_hypotheses',meaning=[encode(c.node) for c in roots],open_spans=open_spans,steps=steps)
        return tuple(roots),info
    except ERRORS as exc:return group,{**info,'failure':str(exc)}


def explicit_state_owner(world,parts):
    """Opaque source nominal, not an acquired subtype or invented witness."""
    low=[str(t).casefold() for t in parts]
    if not 2<=len(low)<=5 or low[0] not in ARTICLE:return None
    forbidden=ARTICLE|BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS|DEICTIC|set(world.seed['modal_forms'])|set(world.seed['non_head_modifiers'])|{'not','never','only','perhaps','maybe','possibly','according','said','says','former','alleged'}
    if any(w in forbidden or not all(p.isalpha() for p in w.split('-')) or w in world.forms and w not in world.seed['kinds'] and w not in world.seed['properties'] for w in low[1:]):return None
    try:return Ref(Grounder(world).kind(parts,allow_label=True),'kind')
    except ERRORS:return None


def opaque_state(world,text,group):
    """Use native copular state composition on an exact explicit nominal.

    Keep unfamiliar nominal identity and ungrounded adjective dependencies
    open. Only known native properties may be read; no head classification,
    dropped modal/temporal operator, or pronoun binding is inferred.
    """
    info={'checks':0,'status':'not_applicable'}
    if group or world.chronological or text.rstrip().endswith(('?','!')):return group,info
    g=Grounder(world);ts=g.tokens(text);low=[str(t).casefold() for t in ts]
    cuts=[i for i,w in enumerate(low) if w in {'is','are'}]
    if len(cuts)!=1 or not 2<=cuts[0]<=5:return group,info
    cut=cuts[0];owner=explicit_state_owner(world,ts[:cut]);rest=low[cut+1:]
    if owner is None or not rest or len(rest)>7 or len(rest)%2==0 or any(w!='and' for w in rest[1::2]):return group,info
    known=world.seed['properties'];reserved=ARTICLE|BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS|DEICTIC|set(world.seed['modal_forms'])|set(world.seed['non_head_modifiers'])|{'not','never','only','perhaps','maybe','possibly','according','said','says'}
    if not any(w in known for w in rest[::2]) or any(not w.isalpha() or w in reserved or w not in known and (w in world.forms or w in world.seed['kinds']) for w in rest[::2]):return group,info
    # This fallback is for an ungrounded nominal only. A failed known subject
    # could signal a real incompatibility, not permission to bypass it.
    if owner.name in world.seed['kinds'] or world.candidates(owner.name):return group,info
    info['checks']=1
    try:
        node=g.pred(owner,ts[cut:],text,scoped=True)
        roots=list(positive(node));states=[n for n in roots if isinstance(n,Atom) and n.predicate=='state' and dict(n.roles).get('subject')==owner or isinstance(n,Form) and n.op=='not' and isinstance(n.args[0],Atom) and n.args[0].predicate=='state' and dict(n.args[0].roles).get('subject')==owner]
        if not states or any(n not in states and (not isinstance(n,Atom) or n.predicate!='unresolved_property' or dict(n.roles).get('subject')!=owner) for n in roots):return group,info
        if not constraints(world,node) or free_vars(node):return group,info
        owned=tuple((t.start,t.end) for t in ts);deferred=((ts[0].start,ts[cut-1].end),)+tuple((ts[i].start,ts[i].end) for i in range(cut+1,len(ts),2) if low[i] not in known)
        info.update(status='opaque_native_state',owner=encode(owner),meaning=encode(node),deferred=deferred)
        return (Choice(node,False,3.+len(ts)*.55,True,text,owned,deferred,False,'opaque_native_state',anchors=(owner,)),),info
    except ERRORS as exc:return group,{**info,'failure':str(exc)}

