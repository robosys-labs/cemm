"""Source-local native composition with independent contextual category evidence.

No target probes, new lexical bindings, or permanent facts. Projection of a
positive matrix is not resolution of its modifiers or attached relative.
Only a source-owned, unambiguous category spine is eligible. Unknown nominal
modifiers never license arbitrary head inheritance.
"""
from dataclasses import replace
from .model import Atom, Form, Ref, atom, encode, decode
from .grounding import constraints
from .language import Grounder, ARTICLE, BE, HAVE, AUX, PRONOUN, FUNCTION_WORDS, unresolved
from .meaning_graph import Choice
from .nominals import shape
from .concept_frontier import positive
from .reading import open_attachment
from .reasoning import semantic_key, WorkLimit, free_vars
from .world import Gap

ERRORS=(Gap,WorkLimit,ValueError,TypeError,KeyError)


def comparative_selector(seed,word):
    """Regular superlative morphology over existing comparative contracts."""
    stems=[]
    if word.endswith('iest'):stems.append(word[:-4]+'ier')
    if word.endswith('est'):stems.append(word[:-3]+'er')
    if word.endswith('st'):stems.append(word[:-2]+'r')
    candidates={tuple(seed.get('comparatives',{})[stem]) for stem in stems if stem in seed.get('comparatives',{})}
    return next(iter(candidates)) if len(candidates)==1 else None


def category_context(world,groups,limit,*,native_unification=False):
    """Unanimous positive *owned* category labels license morphological reuse.

    Use labels, not truth of the category edge. An incomplete explanatory or
    relative clause must not erase the already owned nominal identity. Do not
    consult nested negation, attributed propositions, or unbound references.
    """
    if len(groups)>limit:return {}
    seen={}
    for i,group in enumerate(groups):
        if not group or any(c.occurrence or c.scope_open or not c.lexical or c.bindings for c in group):continue
        maps=[]
        for c in group:
            rs=set()
            from .situations import descriptive_components
            for n in descriptive_components(c.node,links=native_unification):
                if isinstance(n,Atom) and n.predicate=='isa':
                    r=dict(n.roles)
                    if set(r)=={'subject','kind'} and all(isinstance(v,Ref) and v.sort=='kind' for v in r.values()):rs.update(r.values())
            maps.append(rs)
        for ref in set.intersection(*maps):seen.setdefault(ref.name,[]).append(i)
    return seen


def compose_context(world,text,group,groups,inventory,*,limit=16,native_unification=False):
    """Compile a positive category spine, using earlier labels for inflection.

    Existing full interpretations and open reference alternatives are not
    replaced. The ranked-type case applies the native subtype contract to
    the domain of a selection, retaining the ranking and relative as holes.
    """
    info={'status':'not_applicable','checks':0,'context_units':[]}
    if world.chronological or inventory.get('exhausted') or limit<1 or text.rstrip().endswith(('?','!')):return group,info
    g=Grounder(world);ts=g.tokens(text);low=[str(t).casefold() for t in ts]
    if not 4<=len(ts)<=64:return group,info
    forbidden=(set(world.seed['modal_forms'])|set(world.seed['non_head_modifiers'])|{'not','never','no','if','unless','while','when','before','after','because','but','although','though','or',';','"','“','”','possibly','perhaps','maybe','according','only','every','each','all','some','any','fiction','story','novel','dream','simulation','imagination','game','theory'})
    if set(low)&forbidden:return group,info
    cuts=[i for i,w in enumerate(low) if w in BE]
    if len(cuts)!=1:return group,info
    i=cuts[0]
    context=category_context(world,groups,limit,native_unification=native_unification)
    registered=set(world.seed['kinds'])|set(context)|{r.name for r in world.kind_edges()}
    owners=set()
    def label(a,b,*,plural=False,opaque=False,nominal_tokens=None):
        words=low[a:b] if nominal_tokens is None else [str(t).casefold() for t in nominal_tokens]
        if words and words[0] in ARTICLE:words=words[1:]
        if not 1<=len(words)<=5:return None
        reserved=ARTICLE|BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS|{'and',',','that','which','who','to','of','in','at','for','by','with','without'}
        if any(w in reserved or not all(p.isalpha() for p in w.split('-')) for w in words):return None
        if plural:
            h=words[-1];stem=g.singular(h)
            if h in registered or stem==h or stem not in registered:return None
            if stem in context:owners.update(context[stem])
            words=words[:-1]+[stem]
        name=' '.join(words)
        # An explicitly bounded opaque identity may contain an action-like
        # noun, but we don't infer its head. A generic plural must own a
        # recognized singular head or previously encountered category.
        if not opaque and name not in registered and words[-1] not in registered:return None
        if words[-1] in world.forms and name not in registered and words[-1] not in registered:return None
        if any(w in world.forms and w not in world.seed['kinds'] for w in words[:-1]) and not opaque:return None
        return Ref(name,'kind')
    def finish(subject,kind,indices,attachments,mode):
        info['checks']+=1
        q=atom('isa',subject=subject,kind=kind)
        if subject==kind or free_vars(q) or not constraints(world,q):return group,info
        # A conflicting known class disqualifies even a provisional matrix.
        if world.compatibility(subject,kind.name) is False:return group,info
        holes=tuple(open_attachment(subject,ts[a:b],reason,operand=kind) for a,b,reason in attachments)
        node=Form('and',(q,*holes)) if holes else q
        deferred=tuple((ts[a].start,ts[b-1].end) for a,b,_ in attachments)
        if not deferred:return group,info
        selected=tuple((ts[j].start,ts[j].end) for j in sorted(indices))
        info.update(status=mode,context_units=sorted(owners),meaning=encode(q),deferred=deferred)
        return (Choice(node,False,3.+len(selected)*.55,True,text,selected,deferred,False,mode,anchors=(subject,)),),info
    # A plural nominal plus a passive/reduced-relative restriction: normalize
    # only the inflection of the already recognized head, not the modifier.
    # The native source scan must independently own the exact matrix span.
    if not group and low[i]=='are' and i>=1 and i+2<len(ts) and low[0] not in ARTICLE and not set(low)&{'(',')'}:
        for j in range(i+2,min(len(ts),i+7)):
            if low[j] not in world.seed['passive_forms'] or low[j+1:j+2] not in (['by'],['from'],['with'],['in'],['of']):continue
            if not low[j+2:] or any(w in ARTICLE|BE|HAVE|AUX|PRONOUN|{'and',','} for w in low[j+2:]):continue
            subject=label(0,i,plural=True);kind=label(i+1,j,plural=True)
            if subject is None or kind is None:continue
            spans={(ts[k].start,ts[k].end) for k in range(j)}
            witnesses=[]
            for c in inventory.get('candidates',()):
                if c['origin']!='native_island' or c['bindings'] or set(map(tuple,c['selected']))!=spans:continue
                n=decode(c['meaning'])
                if isinstance(n,Atom) and n.predicate=='isa':
                    r=dict(n.roles)
                    if r.get('subject') in {subject,Ref(' '.join(low[:i]),'kind')} and r.get('kind') in {kind,Ref(' '.join(low[i+1:j]),'kind')}:witnesses.append(n)
            if not witnesses:continue
            return finish(subject,kind,set(range(j)),[(j,len(ts),'reduced_relative_restriction')],'contextual_plural_matrix')
    # Native type-of selection in either copular orientation. A restriction
    # on the comparison population still selects a member of its type domain;
    # it does not prove a global rank or that the restriction holds elsewhere.
    # An explicit subtype operator owns both labels even when their intrinsic
    # definitions are unknown. Keep every annotation/relative and ranking open.
    if low[i]!='is':return group,info
    def ranked(a,b):
        if low[a:a+1]!=['the'] or b-a<3:return None
        pos=a+1;rank=low[pos]
        if rank in {'most','least'} and pos+1<b and low[pos+1] in world.seed.get('example_qualifiers',{}):pos+=2
        else:
            if comparative_selector(world.seed,rank) is None:return None
            pos+=1
        rel=world.seed.get('nominal_relations',{}).get(low[pos],{}) if pos<b else {}
        explicit_type=rel.get('relation')=='subtypes_of' and low[pos+1:pos+2]==[rel.get('marker')]
        # The comparison population can be an explicit noun domain without
        # a redundant type-of wrapper. Its extremum is still unresolved.
        if not explicit_type and comparative_selector(world.seed,rank) is None:return None
        start=pos+2 if explicit_type else pos
        cuts=[j for j in range(start,b) if low[j] in {'in','for','at','within','on','among','from'}]
        if len(cuts)>1:return None
        stop=cuts[0] if cuts else b
        if stop<=start:return None
        if cuts:
            restriction=low[stop+1:b]
            if not restriction or any(w in BE|HAVE|AUX|PRONOUN|{'and',',','(',')','that','which','who'} for w in restriction):return None
            if any(not all(p.isalpha() for p in w.split('-')) for w in restriction):return None
        domain=label(start,stop,opaque=True)
        return (domain,Ref(' '.join(low[a+1:pos+1]),'kind')) if domain is not None else None
    for ra,rb,sa,sb in [(0,i,i+1,len(ts)),(i+1,len(ts),0,i)]:
        # A trailing nonrestrictive relative belongs to the selected member;
        # a second independent clause cannot become part of its noun label.
        stop=next((j for j in range(sa,sb) if low[j]==','),sb)
        if stop<sb and (low[stop+1:stop+2] not in (['which'],['that'],['who']) or stop+2>=sb):continue
        selection=ranked(ra,rb)
        if selection is None:continue
        domain,wrapper=selection
        nominal=list(ts[sa:stop]);annotation=[]
        member_markers=[j for j in range(sa+2,stop) if low[j] in {'from','in','on','at'}]
        if member_markers:
            if len(member_markers)!=1 or member_markers[0]+1>=stop:continue
            j=member_markers[0]
            if label(j+1,stop,opaque=True) is None:continue
            annotation.append((j,stop,'ranked_member_attachment'))
            nominal=list(ts[sa:j])
        if '(' in low[sa:stop] or ')' in low[sa:stop]:
            # An acronym matching the initials of an explicitly delimited
            # preceding name is a local annotation, not an asserted alias.
            opens=[j for j in range(sa,stop) if low[j]=='('];closes=[j for j in range(sa,stop) if low[j]==')']
            if len(opens)!=1 or len(closes)!=1 or closes[0]!=opens[0]+2:continue
            x,y=opens[0],closes[0];acronym=str(ts[x+1])
            words=[str(t) for t in ts[sa:x] if str(t).casefold() not in ARTICLE]
            if not (2<=len(acronym)<=8 and acronym.isalpha() and acronym.isupper() and ''.join(w[0].upper() for w in words)==acronym):continue
            nominal=list(ts[sa:x])+list(ts[y+1:stop]);annotation=[(x,y+1,'ranked_member_annotation')]
        subject=label(sa,stop,opaque=True,nominal_tokens=nominal)
        if subject is None:continue
        if group:
            expected=atom('isa',subject=wrapper if ra==0 else subject,kind=subject if ra==0 else wrapper)
            # Repair only the exact incomplete wrapper matrix: it has bound
            # the rank operator's label instead of consuming its type domain.
            # A complete or competing interpretation must survive unchanged.
            if any(c.node!=expected or not c.deferred or c.scope_open or c.occurrence or not c.lexical or c.bindings for c in group):continue
            info['displaced']=[{'meaning':encode(c.node),'deferred':c.deferred,'selected':c.selected} for c in group]
        attachments=[(ra,rb,'ranked_type_selection'),*annotation]
        if stop<sb:attachments.append((stop,sb,'ranked_member_relative'))
        indices=set(range(ra,rb))|{i}|set(range(sa,stop))
        for a,b,_ in annotation:indices.difference_update(range(a,b))
        return finish(subject,domain,indices,attachments,'contextual_ranked_type')

    return group,info


def prevalence_candidate(world,node,tokens,*,selected=None):
    """M83's existing single-frequency-qualifier interpretation contract.

    `selected` is the source-owned token set when available. Other callers
    must supply an exact owned positive native occurrence. No new head or
    lexical equivalence is inferred from arbitrary unknown modifiers.
    """
    if not isinstance(node,Atom) or node.predicate!='isa':return None
    r=dict(node.roles);kind=r.get('kind');subject=r.get('subject')
    if not all(isinstance(v,Ref) and v.sort=='kind' for v in (kind,subject)):return None
    low=[str(t).casefold() for t in tokens]
    spec=shape(world.seed,kind.name)
    if not spec or spec['blocked'] or len(spec['modifiers'])!=1:return None
    qualifier=spec['modifiers'][0]
    if qualifier not in world.seed.get('example_qualifiers',{}):return None
    head=Ref(spec['head'],'kind')
    if world.compatibility(head,'artifact') is not True:return None
    words=kind.name.split();matches=[j for j in range(1,len(low)-len(words)+1) if low[j:j+len(words)]==words and low[j-1] in {'a','an'}]
    if len(matches)!=1:return None
    j=matches[0];span=tokens[j:j+len(words)]
    if selected is not None and any((t.start,t.end) not in selected for t in span):return None
    q=atom('isa',subject=subject,kind=head)
    if not constraints(world,q) or world.compatibility(subject,head.name) is False:return None
    return q,qualifier,(span[0].start,span[-1].end)


def prevalence_surface_open(world,text,tokens):
    """The original M83 exclusions apply equally to a scoped occurrence."""
    low={str(t).casefold() for t in tokens}
    return text.rstrip().endswith(('?','!')) or bool(low&(set(world.seed['modal_forms'])|set(world.seed['non_head_modifiers'])|{'if','unless','when','while','although','though','or','not','never','no','according','possibly','maybe','perhaps'}))


def prevalence_projection(world,text,group,*,limit=16):
    """Reuse the native example-frequency sense in an owned category phrase.

    A prevalence-restricted artifact category still denotes an artifact of
    its head kind. Only the already seeded frequency qualifier is licensed;
    arbitrary unknown modifiers (or nonveridical scope) remain open. This is
    a provisional source interpretation, not a new lexical/taxonomy lesson.
    """
    if world.chronological or not group or len(group)>limit or any(c.occurrence or c.scope_open or not c.lexical for c in group):return group,[]
    ts=Grounder(world).tokens(text)
    if prevalence_surface_open(world,text,ts):return group,[]
    out=[];receipts=[]
    for c in group:
        additions=[];spans=[]
        for n in positive(c.node):
            candidate=prevalence_candidate(world,n,ts,selected=c.selected)
            if candidate is None:continue
            q,qualifier,span=candidate
            additions.append(q);spans.append(span);receipts.append({'meaning':encode(q),'qualifier':qualifier,'status':'provisional_prevalence_restriction','span':span})
        out.append(replace(c,node=Form('and',(c.node,*additions)),deferred=tuple(dict.fromkeys((*c.deferred,*spans)))) if additions else c)
    return tuple(out),receipts
