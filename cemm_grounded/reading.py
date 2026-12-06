"""Delimited source units and anchored recursive attachments.
No independent semantic evaluator: children use composition and the native
predicate decoder. Unsupported attachments retain an explicit meaning gap.
"""
from copy import deepcopy
import re
from .model import Atom, Form, Ref, Var, Number, atom, encode
from .world import Gap
from .situations import qualified
from .grounding import atoms
from .decoding_trace import traced

RELATIVE={'who','whom','which','that'}
RELATIVE_PREPOSITIONS={'through','with','to','from','in','on','at','by','for','of'}

@traced('nominal_composition','words')
def semantic_operand(g,words,text,*,query=False,as_kind=False,allow_new=True,relation=None):
    """Recursive descriptions and examples retain their native operand scope.

    Examples describe a domain; they do not assert every example as an actual
    participant. Free choice and spatial restrictions are explicit wrappers.
    """
    if not words:return None
    low=[w.lower() for w in words]
    def nominal(tokens, *, open_handle=False):
        generic=as_kind
        if not generic and not g.w.chronological:
            try:
                label=g.kind(tokens)
                named=any(e.label==' '.join(w.lower() for w in tokens) and e.display for e in g.w.entities.values())
                generic=not named and (label in g.w.seed['kinds'] or Ref(label,'kind') in g.w.kind_edges())
            except Gap:pass
        if open_handle and not g.w.chronological and g.nominal_boundary(tokens,open_label=True):
            # A delimited noun may be an ungrounded conceptual handle. The
            # native relation supplies a requirement, never a taxonomy fact.
            return g.np(tokens,text,query=query,concept=True,as_kind=True,
                        allow_new=False,allow_label=True)
        return g.np(tokens,text,query=query,concept=True,as_kind=generic,
                    allow_new=allow_new,relation=relation)
    def examples(tokens):
        chunks=[];start=0;joins=set();level=0
        for i,token in enumerate(tokens):
            word=token.lower()
            if token=='(':level+=1
            elif token==')':level-=1
            if level:continue
            # A nested example list belongs to this final example, not to
            # the surrounding colon/list scope.
            if [w.lower() for w in tokens[i:i+2]]==['such','as']:break
            if word not in {',','and','or'}:continue
            if word!=',':joins.add(word)
            if i>start:chunks.append(tokens[start:i])
            start=i+1
        if start<len(tokens):chunks.append(tokens[start:])
        if not chunks or len(chunks)>8:raise Gap('example_budget')
        if len(joins)>1:raise Gap('example_list_scope_ambiguous')
        nodes=[atom('illustration',subject=nominal(chunk)) for chunk in chunks]
        return nodes[0] if len(nodes)==1 else Form('or' if 'or' in joins else 'and',tuple(nodes))
    if ':' in words:
        if words.count(':')!=1:raise Gap('example_boundary_ambiguous')
        i=words.index(':')
        if i==0 or i==len(words)-1:raise Gap('example_operand_missing')
        return atom('illustrated',subject=nominal(words[:i]),examples=examples(words[i+1:]))
    markers=[i for i in range(1,len(words)-1) if low[i:i+2]==['such','as']]
    if markers:
        i=markers[0];base=words[:i-1] if words[i-1]==',' else words[:i]
        if not base or i+2==len(words):raise Gap('example_operand_missing')
        return atom('illustrated',subject=nominal(base),examples=examples(words[i+2:]))
    if low[0]=='any':
        if len(words)==1:raise Gap('free_choice_domain_missing')
        return atom('unrestricted',subject=nominal(words[1:]))
    descriptive=not g.w.chronological and (as_kind or not allow_new or getattr(g.w,'descriptive_scope',False))
    if descriptive:
        # Restriction belongs to the nominal operand, not to the enclosing
        # clause or to every instance of the head kind. The native relation
        # carries the original controller and the scoped predicate.
        relative=[i for i,w in enumerate(low) if i>0 and w in RELATIVE]
        if relative:
            i=relative[0]
            if i==len(words)-1:raise Gap('relative_operand_missing')
            before=g.w.fork()
            try:
                owner=nominal(words[:i])
                from .composition import compose, scoped_child
                def parse(tokens,anchor):
                    return compose(g,tokens,text,query,depth=1,anchor=anchor) or (g.anchored(anchor,tokens,text,query) if anchor is not None else g.clause(tokens,text,query))
                body,occ=scoped_child(g,lambda tokens,anchor:relative_child(g,anchor,tokens,text,parse),words[i+1:],owner,'nominal_restrictor',no_witness=True)
                if occ:body=Form('past',(body,))
                return atom('restricted',subject=owner,content=body)
            except Gap:
                g.w.__dict__.update(before.__dict__);raise
        # Reduced passive describes a participant in a native frame, not
        # a completed event. Explicit role ownership is validated natively.
        passives=[i for i in range(1,len(words)-2) if low[i] in g.w.seed.get('passive_forms',()) and low[i+1]=='by']
        if passives:
            if len(passives)!=1:raise Gap('nominal_passive_attachment_ambiguous')
            i=passives[0];owner=nominal(words[:i],open_handle=True)
            frame=g.w.forms[low[i]];spec=g.w.seed['frames'][frame]
            if set(spec['roles'])!={'subject','object'}:raise Gap('nominal_passive_roles_unresolved')
            agent=nominal(words[i+2:],open_handle=True)
            body=atom(frame,subject=agent,object=owner)
            g.w.check_frame(body)
            return atom('participant_description',subject=owner,content=body,role=Ref('object','role'))
        # A reduced relative owns the complete preceding nominal, including
        # its alternatives. The predicate is described, never performed.
        candidates=[]
        for i in range(1,len(words)):
            verb=g.w.seed.get('gerunds',{}).get(low[i])
            if verb is None:continue
            trial=g.w.fork();gg=type(g)(trial)
            try:
                owner=gg.np(words[:i],text,query=query,concept=True,as_kind=True,allow_new=False)
                before=set(trial.entities);previous=trial.__dict__.get('descriptive_scope');had='descriptive_scope' in trial.__dict__
                trial.descriptive_scope=True
                try:content,occ=gg.anchored(owner,[verb]+words[i+1:],text,query)
                finally:
                    if had:trial.descriptive_scope=previous
                    else:trial.__dict__.pop('descriptive_scope',None)
                if occ or set(trial.entities)!=before:raise Gap('nominal_relative_scope_unresolved')
                candidates.append((atom('restricted',subject=owner,content=content),trial))
            except Gap:pass
        if candidates:
            from .reasoning import semantic_key
            if len({semantic_key(n) for n,_ in candidates})!=1:raise Gap('nominal_relative_attachment_ambiguous')
            node,trial=candidates[0];g.w.__dict__.update(trial.__dict__)
            return node
        # Entity-valued alternatives retain their choice operator. They do
        # not assert that every member occurs or belongs to the whole.
        operators={w for w in low if w in {'and','or'}}
        if operators:
            if len(operators)!=1:raise Gap('nominal_coordination_scope_ambiguous')
            op=next(iter(operators));joins=[i for i,w in enumerate(low) if w in {op,','}]
            if len(joins)>8:raise Gap('nominal_coordination_budget')
            chunks=[];start=0
            for i in joins+[len(words)]:
                if i==start:
                    if i<len(words) and low[i]==op and i>0 and low[i-1]==',':start=i+1;continue
                    raise Gap('nominal_coordination_operand_missing')
                chunks.append(words[start:i]);start=i+1
            # A finite clause cannot be swallowed into a nominal member.
            finite=set(g.w.forms)|{'is','are','was','were','has','have'}|set(g.w.seed['modal_forms'])
            if any(any(w.lower() in finite and w.lower() not in g.w.seed['kinds'] for w in chunk) for chunk in chunks):raise Gap('nominal_coordination_contains_clause')
            return atom('alternatives' if op=='or' else 'collection',content=Form(op,tuple(atom('member',subject=nominal(chunk)) for chunk in chunks)))
    # These are descriptive restrictions, not updates to a scene's location.
    if not g.w.chronological and (as_kind or not allow_new):
        markers=g.w.seed.get('nominal_participant_markers',{})
        cuts=[i for i in range(1,len(words)-1) if low[i] in {'in','on','at'}|set(markers)]
        if len(cuts)>1:raise Gap('nominal_location_attachment_ambiguous')
        if cuts:
            i=cuts[0]
            marker=low[i];owner=nominal(words[:i],open_handle=True);other=nominal(words[i+1:],open_handle=True)
            if marker in markers:
                rule=markers[marker];body=atom(rule['frame'],**{rule['bearer']:owner,rule['complement']:other})
                g.w.check_frame(body)
                return atom('participant_description',subject=owner,content=body,role=Ref(rule['bearer'],'role'))
            return atom('located',subject=owner,location=other,relation=Ref(marker,'spatial'))
    # Seeded nominal relations give familiar modifiers their native operand
    # structure. These descriptors stay inside the enclosing meaning scope.
    if descriptive:
        bare=words[1:] if low[0] in {'a','an','the'} else words
        lows=[w.lower() for w in bare]
        # The category of the head licenses a relation; the words alone do
        # not choose material, ownership or context for an arbitrary compound.
        binary=[]
        for spec in g.w.seed.get('nominal_binary_relations',()):
            splits=[]
            if spec['surface']=='compound':
                splits=[(bare[i:],bare[:i]) for i in range(1,len(bare))]
            elif spec['surface']=='possessive':
                splits=[(bare[i+2:],bare[:i]) for i in range(1,len(bare)-2)
                        if lows[i] in {"'",'’'} and lows[i+1]=='s']
            for head_words,complement_words in splits:
                try:head=Ref(g.kind(head_words),'kind')
                except Gap:continue
                if g.w.compatibility(head,spec['head_kind']) is not True:continue
                head=nominal(head_words);complement=nominal(complement_words)
                if g.w.compatibility(complement,spec['complement_kind']) is False:
                    raise Gap('nominal_relation_complement_incompatible')
                binary.append(atom(spec['relation'],**{spec['head_role']:head,spec['complement_role']:complement}))
        if binary:
            from .reasoning import semantic_key
            if len({semantic_key(n) for n in binary})!=1:raise Gap('nominal_relation_ambiguous')
            return binary[0]
        genitives=[i for i in range(1,len(bare)-2) if lows[i]=="'" and lows[i+1]=='s']
        if len(genitives)==1:
            i=genitives[0];head=Ref(g.kind(bare[i+2:]),'kind')
            from .relational import head_relations,bind
            owner=nominal(bare[:i]);relations=head_relations(g.w,head)
            if len(relations)==1:return bind(g.w,head,owner,relation=relations[0])
            if len(relations)>1:raise Gap('ambiguous_genitive_relation')
            return atom('possessed',subject=nominal(bare[i+2:]),owner=owner)
        if len(bare)>1:
            resource=g.w.seed.get('nominal_resource_modifiers',{}).get(lows[0])
            if resource:
                bearer=nominal(bare[1:]);value=Ref(resource['resource'],'kind')
                if g.w.compatibility(bearer,resource['domain']) is True:
                    condition=atom(resource['frame'],subject=bearer,object=value)
                    g.w.check_frame(condition)
                    return atom('restricted',subject=bearer,content=condition)
            phases=g.w.seed.get('phase_descriptors',{})
            if 'prefix' in phases.get(lows[0],()):
                return atom('physical_form',subject=nominal(bare[1:]),form=Ref(g.w.seed['dimensions']['phase'].get('aliases',{}).get(lows[0],lows[0]),g.w.seed['dimensions']['phase']['sort']))
            if 'suffix' in phases.get(lows[-1],()):
                return atom('physical_form',subject=nominal(bare[:-1]),form=Ref(g.w.seed['dimensions']['phase'].get('aliases',{}).get(lows[-1],lows[-1]),g.w.seed['dimensions']['phase']['sort']))
            properties=g.w.seed.get('nominal_properties',{})
            if lows[0] in properties:
                return atom('property_restriction',subject=nominal(bare[1:]),property=Ref(properties[lows[0]],'kind'))
            materials=g.w.seed.get('material_modifiers',{})
            if lows[0] in materials:
                return atom('associated_material',subject=nominal(bare[1:]),material=nominal([materials[lows[0]]]))
            # A lexical state adjective restricts its own nominal bearer. It
            # is not a state observation and may not escape the owning role.
            # Keep other established nominal interpretations ahead of this one.
            if lows[0] in g.w.seed['properties'] and lows[0] not in g.w.seed['kinds']:
                bearer=nominal(bare[1:])
                condition=g.pred(bearer,['is',bare[0]],text,query,True)
                from .grounding import condition_bearer
                if condition_bearer(condition)!=bearer:raise Gap('nominal_state_bearer')
                return atom('state_restriction',subject=bearer,condition=condition)
        if len(bare)>2:
            spec=g.w.seed.get('nominal_relations',{}).get(g.singular(lows[0]))
            if spec and lows[1]==spec['marker']:
                return atom(spec['relation'],**{spec['role']:nominal(bare[2:])})
            container=g.w.seed.get('container_nouns',{}).get(lows[0],g.singular(lows[0]))
            if lows[1]=='of' and 'container' in g.w.ancestors(container):
                return atom('filled',subject=nominal(container.split()),content=nominal(bare[2:]))
    return None

def split_units(text):
    # Sentence punctuation inside balanced parenthetical material is not a
    # boundary. Unbalanced input remains an auditable gap, never truncated.
    depth=0;start=0;out=[]
    duplicates=[m.start() for m in re.finditer(r'\(\(\s*/',text)]
    repair=duplicates[0] if len(duplicates)==1 and text.count('(')==text.count(')')+1 else -1
    for i,c in enumerate(text):
        if c=='(' and i!=repair:depth+=1
        elif c==')':depth-=1
        if depth==0 and (c=='\n' or c in '.!?' and i+1<len(text) and text[i+1].isspace()):
            unit=text[start:i+1].strip();start=i+1
            if unit:out.append(unit)
    if text[start:].strip():out.append(text[start:].strip())
    return out

def groups(words):
    plain=[];found=[];stack=[]
    for word in words:
        if word=='(':
            if len(stack)>=8:raise Gap('parenthesis_depth')
            stack.append([])
        elif word==')':
            if not stack:raise Gap('unbalanced_parenthesis')
            inner=stack.pop()
            if stack:stack[-1].extend(['(']+inner+[')'])
            else:
                if len(found)>=8:raise Gap('parenthesis_group_budget')
                found.append((len(plain),inner))
        elif stack:stack[-1].append(word)
        else:plain.append(word)
    if stack:raise Gap('unbalanced_parenthesis')
    return plain,found

def conjunction(*parts):
    # A single composite root retains the original tree and one source identity.
    if len(parts)==1:return parts[0]
    if not parts:raise Gap('empty_conjunction')
    return qualified(Form('and',tuple(qualified(n,o) for n,o in parts))),False

def partial(owner,words,reason):
    roles={'surface':' '.join(words),'reason':reason}
    if isinstance(owner,(Ref,Atom,Var)):roles['subject']=owner
    return atom('unresolved_fragment',**roles),False


def modal_attachment_cut(g, words, *, start=2):
    """Find one marked nominal suffix. Its relation and scope are still open."""
    markers = RELATIVE_PREPOSITIONS | {'without'}
    cuts = []
    for i in range(start, len(words) - 1):
        if words[i].lower() not in markers:
            continue
        noun = words[i + 1:]
        if noun[0].lower() == 'no':
            noun = noun[1:]
        if g.nominal_boundary(noun, open_label=True):
            cuts.append(i)
    return cuts[0] if len(cuts) == 1 else None


@traced('modal_attachment', 'words')
def open_modal_attachment(g, words, node):
    """The prefix is a candidate under an unresolved qualification of the modal."""
    from .decoding_trace import SourceToken
    roles = {'content': node, 'surface': ' '.join(words), 'reason': 'modal_attachment_scope'}
    if all(isinstance(word, SourceToken) and word.source == words[0].source for word in words):
        start, end = words[0].start, words[-1].end
        roles.update(surface=words[0].source[start:end], start=Number(start), end=Number(end))
    return atom('unresolved_fragment', **roles)


def attachment_owner(world,node,prefix):
    """Match the actual preceding nominal against resolved semantic operands.
    Do not resolve a parenthesis by global recency or create a new entity.
    """
    low=[x.casefold() for x in prefix]
    matches=[]
    for a in atoms(node):
        if a.predicate=='designation':
            roles=dict(a.roles);label=roles.get('label');owner=roles.get('subject')
            if isinstance(label,str) and isinstance(owner,Ref):
                parts=label.casefold().split()
                if parts and low[-len(parts):]==parts:matches.append((len(parts),owner))
        for role,r in a.roles:
            if not isinstance(r,Ref) or r.sort not in {'entity','kind'}:continue
            labels={r.name.casefold()} if r.sort=='kind' else {world.entities[r].label} if r in world.entities else set()
            for label in labels:
                parts=label.split()
                if parts and low[-len(parts):]==parts:
                    # A copular description denotes its subject here. The
                    # supplement does not describe every member of that class.
                    owner=dict(a.roles).get('subject') if a.predicate=='isa' and role=='kind' else r
                    if isinstance(owner,Ref):matches.append((len(parts),owner))
    if not matches:return None
    longest=max(n for n,_ in matches);refs={r for n,r in matches if n==longest}
    return next(iter(refs)) if len(refs)==1 else None

def naming_marker(low):
    """Explicit naming constructions; an adverb qualifies the designation."""
    markers=[(['also','known','as'],{}),(['known','as'],{}),(['also','called'],{}),
             (['called'],{}),(['often','called'],{'frequency':'often'}),
             (['commonly','called'],{'frequency':'commonly'}),
             (['colloquially','called'],{'usage':'colloquial'})]
    return next(((len(parts),meta) for parts,meta in markers if low[:len(parts)]==parts),None)

def supplement(world,owner,words,decode):
    """A delimited label is evidence of a local annotation, not identity or
    synonymy. A full unsupported supplement remains a typed unresolved node.
    """
    if owner is None:return partial(None,words,'parenthetical_attachment')
    if not words:return partial(owner,words,'empty_parenthesis')
    from .composition import date_term
    # Explicit date annotations do not imply a birth or death event.
    if any(x in {'–','—'} for x in words):
        i=next(i for i,x in enumerate(words) if x in {'–','—'})
        a,b=date_term(words[:i]),date_term(words[i+1:])
        if a is not None and b is not None:return atom('annotation',subject=owner,kind='date_range',start=a,end=b),False
    low=[w.lower() for w in words]
    if words[0]=='/' and '/' in words[1:]:
        end=words.index('/',1);parts=[(atom('annotation',subject=owner,kind='pronunciation',value=' '.join(words[:end+1])),False)]
        # Nonlinguistic phonetic spelling is supplementary metadata. A
        # semicolon may introduce an independently explicit naming clause.
        tail=words[end+1:]
        if ';' in tail:
            i=tail.index(';');extra=tail[i+1:];tail=tail[:i]
            if [w.lower() for w in extra[:2]]==['also','called']:
                chunks=[];start=2
                for j in [k for k in range(2,len(extra)) if extra[k].lower() in {',','or'}]+[len(extra)]:
                    if j>start:chunks.append(extra[start:j])
                    start=j+1
                for chunk in chunks:
                    parts.append(supplement(world,owner,['also','known','as']+chunk,decode))
            else:parts.append(partial(owner,extra,'pronunciation_supplement'))
        if tail:
            spelling=[w for w in tail if w!=',']
            if len(spelling)==1:parts.append((atom('annotation',subject=owner,kind='pronunciation_spelling',value=' '.join(tail)),False))
            else:parts.append(partial(owner,tail,'pronunciation_spelling_unresolved'))
        return conjunction(*parts)
    # Naming is a separate relation from classification or synonymy. Only
    # explicit naming markers, matched initials and scientific binomials
    # license subsequent local reference through a designation.
    quoted_alias=len(words)==4 and low[0]=='or' and words[1]==words[-1] and words[1] in {"'",'"'}
    marker=naming_marker(low);explicit=marker is not None or quoted_alias
    name=words[2:3] if quoted_alias else words[marker[0]:] if marker else words
    if marker and any(w.lower() in {',','or'} for w in name):
        chunks=[];start=0
        for i in [i for i,w in enumerate(name) if w.lower() in {',','or'}]+[len(name)]:
            if i>start:chunks.append(name[start:i])
            start=i+1
        if not chunks:return partial(owner,words,'naming_operand_missing')
        parts=[supplement(world,owner,words[:marker[0]]+chunk,decode) for chunk in chunks]
        return parts[0] if len(parts)==1 else conjunction(*parts)
    if name and name[0].lower() in {'a','an','the'}:name=name[1:]
    label=bool(name) and all(re.fullmatch(r'[^\W\d_]+(?:-[^\W\d_]+)*',x) for x in name)
    original=owner.name if owner.sort=='kind' else world.entities[owner].label
    initials=''.join(x[0] for x in original.split() if x not in {'of','the','and'})
    scientific=(owner.sort=='kind' and len(name)==2 and re.fullmatch(r'[A-Z][a-z]+',name[0]) and re.fullmatch(r'[a-z]+',name[1]))
    acronym=len(name)==1 and len(name[0])>1 and name[0].isupper() and name[0].lower()==initials.lower()
    if label and (explicit or scientific or acronym):
        return atom('designation',subject=owner,label=' '.join(name),**(marker[1] if marker else {})),False
    if label and owner.sort=='kind' and len(name)==1 and name[0].lower() in world.seed['kinds']:
        return atom('annotation',subject=owner,kind='gloss',value=name[0]),False
    # Ordered qualitative regions share a scale without being Boolean
    # complements: not-hot need not be cold. No numeric threshold is invented.
    if len(low)==6 and low[0]=='how' and low[2]=='or' and low[4] in {'something','someone'} and low[5]=='is':
        scales=[dimension for dimension,ordered in world.seed.get('qualitative_scales',{}).items()
                if low[1] in ordered and low[3] in ordered and low[1]!=low[3]]
        if len(scales)==1:
            return atom('scale_description',subject=owner,dimension=scales[0],endpoint1=low[1],endpoint2=low[3]),False
        a,b=(world.seed['properties'].get(low[i]) for i in (1,3))
        if a and b and a[0]==b[0] and a[1]!=b[1]:
            return atom('scale_description',subject=owner,dimension=a[0],endpoint1=low[1],endpoint2=low[3]),False
    # Explicit relative supplement reuses the resolved antecedent. No promotion
    # of modal/negative statements into observed state occurs in the decoder.
    if low[0] in RELATIVE:
        try:return decode(words[1:],owner)
        except Gap as e:return partial(owner,words,'parenthetical:'+str(e))
    return partial(owner,words,'parenthetical_content')

def restrictor(g,prefix,tail,text):
    """A subject-restrictive generic denotes a bound subpopulation, not the
    entire kind. Reuse the native safe Horn fragment for its consequences."""
    low=[w.lower() for w in prefix]
    if g.w.chronological or not low or low[0] not in {'a','an'}:return None
    kind=g.kind(prefix);v=Var('@restricted','entity');results=[]
    finite={'is','are','has','have'}|set(g.w.forms)
    for i in range(1,len(tail)-1):
        if tail[i].lower() not in finite:continue
        if any(x.lower() in g.w.seed['completed_forms'] and not g.w.seed['frames'][g.w.forms[x.lower()]].get('stative') for x in (tail[0],tail[i]) if x.lower() in g.w.forms):continue
        trial=g.w.fork();gg=type(g)(trial)
        try:
            condition=gg.pred(v,tail[:i],text,scoped=True)
            body=gg.pred(v,tail[i:],text,scoped=True)
            if any(a.predicate.startswith('unresolved_') for n in (condition,body) for a in atoms(n)):continue
            from .grounding import resolve
            domain=Form('and',(atom('isa',subject=v,kind=Ref(kind,'kind')),condition))
            n=resolve(trial,Form('forall',(body,),v,domain))
            if set(trial.entities)!=set(g.w.entities):continue
            results.append((n,trial))
        except Gap:continue
    from .reasoning import semantic_key
    if len({semantic_key(n) for n,_ in results})!=1:return None
    n,trial=results[0];trial.holes.clear();g.w.__dict__.update(trial.__dict__);return n,False


def repaired_relative(g,owner,tail,text,decode,preposition):
    """A malformed subjectless passive can retain one typed instrument gap.

    This is an explicitly annotated surface repair. A unique licensed role
    inside the described function is required; competing attachments stay open.
    """
    low=[w.lower() for w in tail]
    used=next((i for i in range(1,len(low)-1) if low[i]=='used' and low[i-1] in {'be','is','are','was','were'} and low[i+1] in {'to','for'}),None)
    allowed={'be','is','are','was','were','not'}|set(g.w.seed['modal_forms'])
    if used is None or any(w not in allowed for w in low[:used]):raise Gap('relative_preposition_subject_missing')
    before=g.w.fork()
    try:
        node,occ=decode(tail,owner)
        from .language import unresolved
        if occ or unresolved(node):raise Gap('relative_repair_content_unresolved')
        functions=[a for a in atoms(node) if a.predicate=='function' and dict(a.roles).get('subject')==owner]
        if len(functions)!=1:raise Gap('relative_repair_function_unresolved')
        candidates=[]
        for a in atoms(dict(functions[0].roles)['content']):
            roles=dict(a.roles)
            for role,spec in g.w.seed['frames'].get(a.predicate,{}).get('adjuncts',{}).items():
                if preposition in spec['markers'] and role not in roles and g.w.compatibility(owner,spec['kind']) is not False:
                    candidates.append((a,role))
        if len(candidates)!=1:raise Gap('relative_repair_attachment_ambiguous')
        target,role=candidates[0]
        def replace(value):
            if value is target:return atom(value.predicate,**dict(value.roles),**{role:owner})
            if isinstance(value,Atom):return atom(value.predicate,**{k:replace(v) for k,v in value.roles})
            if isinstance(value,Form):return Form(value.op,tuple(replace(v) for v in value.args),value.var,replace(value.domain))
            return value
        node=replace(node)
        from .grounding import constraints
        if not constraints(g.w,node):raise Gap('relative_repair_role_mismatch')
        annotation=atom('annotation',subject=owner,kind='surface_repair',
                        value='fronted_relative_attachment',original_preposition=preposition,
                        recovered_role=role,target_relation=target.predicate,
                        assumption='stranded preposition belongs to the unique licensed function participant')
        g.w.interpretation_refs.append('surface_repair:fronted_relative_attachment:'+preposition+':'+target.predicate+':'+role)
        return conjunction((node,False),(annotation,False))
    except Gap:
        g.w.__dict__.update(before.__dict__);raise


@traced('relative_binding','tail')
def relative_child(g,owner,tail,text,decode,preposition=None):
    # A relative pronoun can occupy the subject or the missing final argument.
    # Reuse normal frame binding with an internal typed anchor, not a new noun.
    low=[x.lower() for x in tail]
    finite=set(g.w.forms)|{'is','are','was','were','has','have'}|set(g.w.seed['modal_forms'])
    if preposition is not None:
        # A fronted preposition belongs to the relative gap, not the matrix
        # noun. Reinsert a typed internal anchor in the ordinary frame slot.
        # Subjectless passive relatives need an explicit repair decision.
        if not low:raise Gap('relative_preposition_subject_missing')
        if low[0] in finite:return repaired_relative(g,owner,tail,text,decode,preposition)
        stops={'because','if','unless','before','after','while','when','so','but','although'}
        boundary=next((i for i,w in enumerate(low) if w in stops),len(tail))
        if boundary and tail[boundary-1]==',':boundary-=1
        before=g.w.fork();key='\0bound:'+str(len(g.w.bound_refs));g.w.bound_refs[key]=owner
        try:
            result=decode(tail[:boundary]+[preposition,key]+tail[boundary:],None)
            g.w.bound_refs.pop(key,None);return result
        except Gap:
            g.w.__dict__.update(before.__dict__);raise
    if low and low[0] not in finite:
        for i in range(1,len(tail)):
            frame=g.w.forms.get(low[i]);spec=g.w.seed['frames'].get(frame,{})
            if spec.get('pattern',[])[-1:]!=['object']:continue
            if not (tail[0][0].isupper() or low[0] in {'a','an','the','he','she','it'} or g.singular(low[0]) in g.w.seed['kinds']):continue
            before=g.w.fork();key='\0bound:'+str(len(g.w.bound_refs));g.w.bound_refs[key]=owner
            try:
                result=decode(tail+[key],None)
                g.w.bound_refs.pop(key,None);return result
            except Gap:g.w.__dict__.update(before.__dict__)
    return decode(tail,owner)


def descriptive_designation(g,words,text):
    """An explicit name binds the owner of a functional description.
    A restricted instrument description never renames the entire instrument kind.
    """
    low=[w.lower() for w in words];cuts=[];level=0
    for i in range(len(words)-2):
        if low[i]=='(':level+=1
        elif low[i]==')':level-=1
        if not i or level:continue
        if low[i] not in {'is','are','was','were'}:continue
        start=i+2 if low[i+1]=='not' else i+1
        marker=naming_marker(low[start:])
        if marker:cuts.append((i,start,marker))
    if not cuts:return None
    if len(cuts)!=1:raise Gap('designation_attachment_ambiguous')
    i,start,marker=cuts[0];prefix=words[:i];p=[w.lower() for w in prefix]
    if any(w in {',','and','or','because','while','if','unless','when','so'} for w in p):return None
    negative=start==i+2;names=words[start+marker[0]:]
    if not names:raise Gap('naming_operand_missing')
    alternatives=[];begin=0
    for j in [k for k,w in enumerate(names) if w.lower()=='or']+[len(names)]:
        chunk=names[begin:j];begin=j+1
        if chunk and chunk[0].lower() in {'a','an','the'}:chunk=chunk[1:]
        if not chunk or not all(re.fullmatch(r'[^\W\d_]+(?:-[^\W\d_]+)*',w) for w in chunk) or any(w.lower() in {'and','not'} for w in chunk):
            raise Gap('designation_label_unresolved')
        alternatives.append(' '.join(chunk))
    markers = g.w.seed.get('nominal_reference_markers', {})
    marker_kind = markers.get(p[0])
    head = p[1:] if marker_kind else p
    descriptor = ' '.join(head)
    from .discourse_reference import candidates, grounded_kind, partial_antecedents
    choices = {}
    pointed = marker_kind == 'pointing' and bool(head) and all(w.isalpha() for w in head)
    implicit = marker_kind in {None, 'definite'} and bool(head) and grounded_kind(g.w,descriptor,g.w.step)
    if pointed or implicit:
        choices = candidates(g.w, g.w.step-1, descriptor, g.w.step)
    if pointed or choices or implicit and any(partial_antecedents(g.w, g.w.step-1, descriptor, g.w.step)):
        if len(choices) == 1:
            ref, origins = next(iter(choices.items()))
            g.w.interpretation_refs.extend('meaning_reference:'+tr for tr in origins)
            if marker_kind is None:
                g.w.interpretation_refs.append('contextual_nominal:'+descriptor)
            nodes = [atom('designation',subject=ref,label=name,**marker[1]) for name in alternatives]
        elif not negative and len(alternatives) == 1:
            return atom('pointed_name',descriptor=Ref(descriptor,'kind'),label=alternatives[0],**marker[1]),False
        else:
            raise Gap('demonstrative_reference_unresolved', {'descriptor':descriptor})
        node = nodes[0] if len(nodes)==1 else Form('or',tuple(nodes))
        return (Form('not',(node,)) if negative else node),False
    if p in (['this'],['that']):
        from .situations import designation_candidates
        if len(alternatives)!=1:raise Gap('demonstrative_reference_unresolved')
        rows=designation_candidates(g.w,alternatives[0])
        if len(rows)!=1:
            raise Gap('demonstrative_reference_unresolved',{'label':alternatives[0],
                       'candidates':[{'subject':encode(ref),'trace':tr} for ref,tr in rows]})
        ref,tr=rows[0];g.w.interpretation_refs.append('meaning_reference:'+tr)
        node=atom('designation',subject=ref,label=alternatives[0],**marker[1])
        return (Form('not',(node,)) if negative else node),False
    uses=[j for j in range(1,len(prefix)-1) if p[j]=='used' and p[j+1] in {'to','for'}]
    if any(w in RELATIVE for w in p) and not uses:return None
    if len(uses)>1:raise Gap('descriptive_name_function_ambiguous')
    head=prefix[:uses[0]] if uses else prefix
    if len(head)>2 and [w.lower() for w in head[-2:]] in (['which','is'],['that','is'],['which','are'],['that','are']):head=head[:-2]
    if any(w.lower() in {'or','and','not'} for w in head):raise Gap('descriptive_name_owner_ambiguous')
    trial=g.w.fork();gg=type(g)(trial)
    label=' '.join(w.lower() for w in head);label=label[4:] if label.startswith('the ') else label
    candidates={r for r,_,_ in trial.candidates(label)}
    if len(candidates)>1:raise Gap('descriptive_name_reference_ambiguous')
    owner=next(iter(candidates)) if candidates else None
    if owner is None:
        try:
            reference=gg.np(head,text,allow_new=False)
            if isinstance(reference,Ref) and reference.sort=='entity':owner=reference
        except Gap as exc:
            if str(exc).startswith(('ambiguous_','designation_instance_scope')):raise
    parts=[]
    if owner is None:
        if trial.chronological:raise Gap('descriptive_name_reference_missing')
        category=Ref(gg.kind(head),'kind')
        if trial.compatibility(category,'entity') is not True:raise Gap('descriptive_name_category_unresolved')
        if uses:
            if negative or len(alternatives)!=1:raise Gap('descriptive_name_owner_unresolved')
            # An indefinite lower-case label in an expository definition names
            # a category; an unexplained proper name could name an individual.
            if names[0].lower() not in {'a','an'}:raise Gap('descriptive_name_kind_ambiguous')
            owner=Ref(gg.kind(alternatives[0].split(),allow_label=True),'kind')
            parts.append((atom('isa',subject=owner,kind=category),False))
        else:
            if head[0].lower()=='the' and names[0].lower() not in {'a','an'}:
                raise Gap('descriptive_name_reference_missing')
            owner=category
    if uses:
        content=gg.pred(owner,['is']+prefix[uses[0]:],text,scoped=True)
        parts.append((content,False))
    naming=[atom('designation',subject=owner,label=name,**marker[1]) for name in alternatives]
    node=naming[0] if len(naming)==1 else Form('or',tuple(naming))
    if negative:node=Form('not',(node,))
    parts.append((node,False));trial.focus=owner;g.w.__dict__.update(trial.__dict__)
    return conjunction(*parts)


def predicate_gloss(g,base,annotations,node,occurrence,text,depth,anchor):
    """A local lexical gloss must preserve the complete scoped meaning.

    Successful equivalence is source interpretation metadata, not a new
    assertion or a globally learned synonym. Unknown glosses stay open.
    """
    from .composition import compose
    from .reasoning import semantic_key
    predicates={a.predicate for a in atoms(node)};records=[]
    phrases={tuple(k.split()):v for k,v in g.w.seed.get('predicate_phrases',{}).items()}
    for word,spec in g.w.seed.get('qualitative_verbs',{}).items():
        for particle in spec.get('particles',()):phrases[(word,particle)]=word
    for end,inner in annotations:
        gloss=tuple(w.lower() for w in inner)
        if not gloss or gloss[0] in RELATIVE or naming_marker(gloss):return False
        if len(gloss)!=1 and gloss not in phrases:return False
        if any(not re.fullmatch(r'[^\W\d_]+(?:-[^\W\d_]+)*',w) for w in inner):return False
        candidates=[]
        # Only a lexical predicate ending at this parenthesis can own its
        # gloss. Never cross an argument, e.g. measure [pressure (which ...)].
        suffixes=[(end-1,base[end-1].lower())] if end else []
        for phrase,meaning in phrases.items():
            if end>=len(phrase) and tuple(w.lower() for w in base[end-len(phrase):end])==phrase:
                suffixes.append((end-len(phrase),meaning))
        for start,word in suffixes:
            predicate='property_change' if word in g.w.seed.get('qualitative_verbs',{}) else g.w.forms.get(word)
            if predicate not in predicates:continue
            if start and base[start-1].lower() in {'a','an','the'}:continue
            candidates.append(start)
        if not candidates:return False
        equivalents=[]
        for start in candidates:
            trial=g.w.fork();gg=type(g)(trial)
            tokens=base[:start]+inner+base[end:]
            try:
                replacement,done=compose(gg,tokens,text,depth=depth+1,anchor=anchor) or (gg.anchored(anchor,tokens,text) if anchor is not None else gg.clause(tokens,text))
                if done==occurrence and semantic_key(replacement)==semantic_key(node) and set(trial.entities)==set(g.w.entities):
                    equivalents.append(start)
            except Gap:pass
        if len(equivalents)!=1:raise Gap('predicate_gloss_equivalence_unresolved')
        start=equivalents[0]
        records.append('predicate_gloss:'+' '.join(base[start:end])+':'+' '.join(inner)+':semantic_equivalence')
    g.w.interpretation_refs.extend(records)
    return True


def nominal_gloss(g,node,prefix,inner,text):
    """A local gloss is safe only if both spans bind the exact same native
    structured operand already present in the decoded tree. No alias lesson.
    """
    from .relational import contract
    from .reasoning import semantic_key
    if not inner or any(not w.isalpha() for w in inner):return False
    trial=g.w.fork();gg=type(g)(trial)
    try:value=gg.np(inner,text,concept=True,as_kind=True,allow_new=False)
    except Gap:return False
    if not contract(trial,value) or semantic_key(value) not in {semantic_key(a) for a in atoms(node)}:return False
    for width in range(1,min(6,len(prefix))+1):
        trial=g.w.fork();gg=type(g)(trial)
        try:other=gg.np(prefix[-width:],text,concept=True,as_kind=True,allow_new=False)
        except Gap:continue
        if semantic_key(other)==semantic_key(value):
            g.w.interpretation_refs.append('nominal_gloss:'+' '.join(prefix[-width:])+':'+' '.join(inner)+':semantic_equivalence')
            return True
    return False


@traced('attachment','words')
def structures(g,words,text,depth,anchor,decode):
    from .composition import subject,scope_root
    low=[w.lower() for w in words]
    if anchor is None:
        named=descriptive_designation(g,words,text)
        if named is not None:return named
    if '(' in words or ')' in words:
        # A duplicated opening delimiter before an explicit pronunciation
        # marker is a recoverable editorial defect, not a new grammar rule.
        # Retain the raw source and the repair annotation for audit.
        repaired=False
        if words.count('(')==words.count(')')+1:
            candidates=[i for i in range(len(words)-2) if words[i:i+3]==['(','(','/']]
            if len(candidates)==1:
                i=candidates[0];words=words[:i]+words[i+1:];repaired=True
        base,annotations=groups(words)
        if len(annotations)==1:
            i,inner=annotations[0]
            if not base:return decode(inner[:-1] if inner and inner[-1] in {'.','!','?'} else inner,anchor)
            if i==len(base) and base[-1].lower() in set(g.w.seed['modal_forms'])|{'to','not'}:
                # Parentheses delimit a predicate operand under a scope owner.
                return g.anchored(anchor,words,text) if anchor is not None else g.clause(words,text)
        n,o=decode(base,anchor)
        if predicate_gloss(g,base,annotations,n,o,text,depth,anchor):return n,o
        # Do not hoist a parenthetical assertion out of a modal, disjunction or
        # negated matrix. Retain the surface as a gap instead.
        if scope_root(n):raise Gap('parenthetical_scope_unresolved')
        parts=[(n,o)]
        for i,inner in annotations:
            if nominal_gloss(g,n,base[:i],inner,text):continue
            owner=attachment_owner(g.w,n,base[:i])
            trial=g.w.fork()
            try:
                if inner and inner[0].lower() in RELATIVE and (not isinstance(n,Atom) or g.w.chronological and o):
                    part=partial(owner,inner,'parenthetical_scope_or_order')
                else:part=supplement(g.w,owner,inner,decode)
                if repaired and owner is not None:parts.append((atom('annotation',subject=owner,kind='delimiter_repair',value='duplicated opening parenthesis'),False))
            except Gap as exc:
                g.w.__dict__.update(trial.__dict__);part=partial(owner,inner,str(exc))
            if isinstance(part[0],Atom) and part[0].predicate=='unresolved_fragment':g.w.__dict__.update(trial.__dict__)
            parts.append(part)
        return conjunction(*parts)
    if anchor is None and not g.w.chronological and low[0] in {'a','an'} and 'or' in low:
        # Singular expository alternative noun labels share a description.
        # Do not infer synonymy (a dog or cat need not denote the same kind).
        i=low.index('or');cuts=[j for j in range(i+2,len(words)-1) if low[j]=='is' and low[j+1] in {'a','an'}]
        if len(cuts)==1 and i>1 and low[i+1] not in {'a','an','the'}:
            j=cuts[0];trial=g.w.fork();gg=type(g)(trial)
            try:
                names=[Ref(gg.kind(words[:i]),'kind'),Ref(gg.kind(words[i+1:j]),'kind')]
                if names[0]==names[1]:raise Gap('duplicate_alternative')
                def branch(owner):
                    from .composition import compose
                    return compose(gg,words[j:],text,depth=depth+1,anchor=owner) or gg.anchored(owner,words[j:],text)
                a,b=map(branch,names)
                # A missing attached description does not erase the explicitly
                # shared classification. Its partial node remains in the tree.
                if any(o for _,o in (a,b)) or set(trial.entities)!=set(g.w.entities):raise Gap('alternative_description_unresolved')
                # Both branches are descriptions at kind level, not evidence
                # that either kind is instantiated in the current world.
                trial.focus=names[0];g.w.__dict__.update(trial.__dict__)
                return conjunction(a,b)
            except Gap:pass
    for i in range(1,len(words)-3):
        if words[i]!=',' or naming_marker(low[i+1:]) is None:continue
        finite={'is','are','was','were','has','have','had'}|set(g.w.forms)|set(g.w.seed['modal_forms'])
        endings=[j for j in range(i+2,len(words)-1) if words[j]==',' and low[j+1] in finite]
        if not endings:continue
        j=endings[0];n,o=decode(words[:i]+words[j+1:],anchor)
        owner=attachment_owner(g.w,n,words[:i])
        if scope_root(n):raise Gap('naming_scope_unresolved')
        return conjunction((n,o),supplement(g.w,owner,words[i+1:j],decode))
    for i,word in enumerate(low):
        if word not in RELATIVE:continue
        if word=='that' and i and low[i-1]=='so':continue
        if i==0 and len(low)>2 and g.w.seed.get('nominal_reference_markers',{}).get(word)=='pointing':
            continue
        if i==0 or i==len(words)-1:raise Gap('relative_operand_missing')
        preposition=low[i-1] if low[i-1] in RELATIVE_PREPOSITIONS else None
        start=i-1 if preposition else i
        # Comma-delimited nonrestrictive subject relative. The matrix supplies
        # identity; a class restrictor is not converted to a fact about its kind.
        if start and words[start-1]==',' and ',' in words[i+1:]:
            j=words.index(',',i+1)
            main=words[:start-1]+words[j+1:]
            n,o=decode(main,anchor);owner=subject(n)
            if scope_root(n) or not isinstance(owner,Ref) or not (owner.sort=='entity' or owner.sort=='kind' and not g.w.chronological) or attachment_owner(g.w,n,words[:start-1])!=owner:raise Gap('relative_subject_scope_unresolved')
            tail=words[i+1:j]
        else:
            # A generic subject restrictor can become a native scoped rule.
            if preposition is None and anchor is None and low[0] in {'a','an'}:
                try:restricted=restrictor(g,words[:i],words[i+1:],text)
                except Gap:restricted=None
                if restricted is not None:return restricted
            # Copular complement relative describes the subject, not every
            # member of the complement class. Object-relative support is
            # limited to explicit final object arguments of positive frames.
            prefix=words[:start-1] if start and words[start-1]==',' else words[:start]
            n,o=decode(prefix,anchor);owner=None
            if isinstance(n,Atom) and not scope_root(n):
                r=dict(n.roles)
                if n.predicate=='isa':owner=r.get('subject')
                elif n.predicate=='has':
                    owner=r.get('object')
                    if isinstance(owner,Ref) and owner.sort=='kind':
                        # The relative describes the associated member, not the
                        # kind globally. Use a bound description in the same algebra.
                        v=Var('@associated','entity');trial=g.w.fork();gg=type(g)(trial,accommodate_named=True)
                        try:
                            cond=gg.pred(v,words[i+1:],text,scoped=True)
                            from .grounding import resolve
                            cond=resolve(trial,cond)
                            if any(not trial.entities[x].display or trial.entities[x].kind!='entity' for x in set(trial.entities)-set(g.w.entities)):raise Gap('associated_witness_unresolved')
                            body=Form('and',(atom('has',subject=r['subject'],object=v),cond))
                            extra=(Form('exists',(body,),v,owner),False)
                            trial.focus=r['subject'];trial.holes.clear();g.w.__dict__.update(trial.__dict__)
                        except Gap as exc:extra=partial(owner,words[i+1:],'associated_relative:'+str(exc))
                        return conjunction((n,o),extra)
                elif n.predicate in g.w.seed['frames'] and g.w.seed['frames'][n.predicate]['pattern'][-1:]==['object']:
                    owner=r.get('object')
                    if isinstance(r.get('subject'),Ref) and r['subject'].sort=='kind':raise Gap('generic_object_restrictor_unresolved')
                    if 'and' in low[i+1:] or 'or' in low[i+1:]:raise Gap('relative_coordination_attachment_unresolved')
            if owner is None and isinstance(n,Form) and n.op=='and' and not o:
                from .composition import subject
                # A positive intersective classification has a single owner.
                # Do not pull a controller out of a negative or modal claim.
                candidate=subject(n)
                if isinstance(candidate,Ref) and any(a.predicate=='isa' and dict(a.roles).get('subject')==candidate for a in atoms(n)):
                    owner=candidate
            if not isinstance(owner,Ref):raise Gap('relative_restrictor_unresolved')
            tail=words[i+1:]
        before=g.w.fork()
        try:extra=relative_child(g,owner,tail,text,decode,preposition)
        except Gap as e:
            g.w.__dict__.update(before.__dict__);extra=partial(owner,tail,'relative:'+str(e))
        # A relative which describes an occurrence and an event in the matrix
        # need not establish their order. Ordered effects would be unsafe.
        if g.w.chronological and extra[1] and o:raise Gap('relative_event_order_unresolved')
        g.w.focus=subject(n) or owner
        return conjunction((n,o),extra)
    return None
