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


def nominal_members(words):
    """Split only explicit, balanced nominal list boundaries.

    Parenthetical members keep their internal punctuation. The caller still
    constructs each complete nominal; this does not license finite clauses.
    """
    low=[w.lower() for w in words];level=0;joins=[];operators=set()
    for i,word in enumerate(low):
        if word=='(':level+=1
        elif word==')':
            level-=1
            if level<0:return None
        if level==0 and word in {',','and','or'}:
            joins.append(i)
            if word!=',':operators.add(word)
    if level or len(operators)!=1 or not joins or len(joins)>8:return None
    op=next(iter(operators));chunks=[];start=0
    for i in joins+[len(words)]:
        if i==start:
            if i<len(words) and low[i]==op and i>0 and low[i-1]==',':start=i+1;continue
            return None
        chunks.append(words[start:i]);start=i+1
    return (op,chunks) if len(chunks)>=2 else None


def nominal_quantity(g,words):
    """A declared nominal count/quantity prefix, independent of its bearer."""
    low=[w.lower() for w in words]
    start=1 if low and low[0] in {'a','an','the'} else 0
    if start>=len(low)-1:return None
    amount=g.number(low[start])
    spec={'count':amount} if amount is not None else g.w.seed.get('nominal_quantifiers',{}).get(low[start])
    return (start+1,spec) if spec is not None else None


def explicit_quantity(g,words):
    """Read stated amounts without grounding an unknown unit or conversion."""
    def one(tokens):
        if len(tokens)!=2:return None
        amount=g.number(tokens[0].lower());unit=tokens[1].lower()
        if amount is None and re.fullmatch(r'\d+\.\d+',tokens[0]):amount=str(tokens[0])
        from .language import FUNCTION_WORDS,PRONOUN
        if (amount is None or not re.fullmatch(r'[^\W\d_]+(?:-[^\W\d_]+)*',unit)
                or unit in FUNCTION_WORDS|PRONOUN|set(g.w.seed['modal_forms'])):return None
        return Number(amount,g.w.seed.get('quantity_surfaces',{}).get(unit,unit))
    if len(words)==2:
        value=one(words)
        return (value,None) if value is not None else None
    if len(words)==6 and words[2]=='(' and words[-1]==')':
        value,alternate=one(words[:2]),one(words[3:5])
        return (value,alternate) if value is not None and alternate is not None else None
    return None


def marked_operands(g,words,text,*,query=False):
    """Retain bounded marked operands of an ungrounded predicate.

    Their surface markers are dependency evidence, not known semantic roles.
    Attachment alternatives stay within a native unresolved fragment; an
    unknown nested noun cannot erase the independently stated controller.
    """
    if query or g.w.chronological:return None
    low=[w.lower() for w in words]
    if len(words)>64 or any(w in {'if','unless','because','while','when','and','or','not',';',':','"','“','”'} for w in low):return None
    positions=[i for i,w in enumerate(low) if w in g.open_markers()]
    if not 2<=len(positions)<=4 or positions[-1]>=len(words)-1:return None
    roles={};parts=[]
    def nominal(tokens):
        label=' '.join(w.lower() for w in tokens if w.lower() not in {'a','an','the'})
        return g.np(tokens,text,concept=True,as_kind=not g.w.candidates(label),allow_new=False,
                    allow_label=g.nominal_boundary(tokens,open_label=True))
    if positions[0]:
        try:roles['object']=nominal(words[:positions[0]])
        except Gap:return None
    for start,end in zip(positions,positions[1:]+[len(words)]):
        chunk=words[start+1:end]
        if not chunk:return None
        # An infinitive introduces another operation, not a nominal slot.
        if low[start]=='to' and (chunk[0].lower() in g.w.forms or
                chunk[0].lower() not in {'a','an','the'} and len(chunk)>1 and g.nominal_boundary(chunk[1:],open_label=True)):
            return None
        before=g.w.fork()
        try:value=nominal(chunk)
        except Gap:
            g.w.__dict__.update(before.__dict__)
            value=open_attachment(None,chunk,'marked_operand_unresolved')
        parts.append(atom('marked_argument',marker=low[start],value=value))
    # A marker such as OF may delimit a new action role or belong inside
    # the preceding nominal. Retain both readings with their exact operands;
    # recursively nested nominal ownership never becomes an asserted relation.
    flat=Form('and',tuple(parts));branches=[flat]
    joins=[i for i in range(1,len(positions)) if low[positions[i]]=='of']
    cache={}
    def nested_part(i,j):
        if j==i+1:return parts[i]
        if (i,j) in cache:return cache[i,j]
        # Reuse the established nominal decoder on the full marked span.
        # If it cannot ground the relation, keep the head and complement as
        # an unresolved native restriction, not a manufactured part-of fact.
        start=positions[i];end=positions[j] if j<len(positions) else len(words)
        trial=g.w.fork();gg=type(g)(trial)
        try:
            chunk=words[start+1:end]
            value=gg.np(chunk,text,concept=True,as_kind=True,allow_new=False)
            from .grounding import constraints
            from .language import unresolved
            if (not isinstance(value,Atom) or not trial.same_identity_registry(g.w)
                    or trial.claims!=g.w.claims or unresolved(value) or not constraints(trial,value)):
                raise Gap('nested_nominal_relation_open')
        except Gap:
            value=dict(parts[j-1].roles)['value']
            for k in range(j-2,i-1,-1):
                owner=dict(parts[k].roles)['value']
                if isinstance(owner,Atom) and owner.predicate=='unresolved_fragment':
                    value=open_attachment(None,words[positions[k]+1:end],'nested_nominal_relation_open',
                        content=atom('marked_argument',marker='of',value=value),operand=owner)
                else:
                    value=atom('restricted',subject=owner,content=open_attachment(owner,words[positions[k+1]:end],
                        'nested_nominal_relation_open',content=atom('marked_argument',marker='of',value=value)))
        cache[i,j]=atom('marked_argument',marker=low[start],value=value)
        return cache[i,j]
    # At most four marked operands are admitted above; enumerate every
    # bounded fold/independent-role combination, including mixed readings.
    for mask in range(1,1<<len(joins)):
        merged={j for bit,j in enumerate(joins) if mask&(1<<bit)}
        cuts=[0,*[i for i in range(1,len(positions)) if i not in merged],len(positions)]
        nested=[nested_part(i,j) for i,j in zip(cuts,cuts[1:])]
        branch=nested[0] if len(nested)==1 else Form('and',tuple(nested))
        if branch not in branches:branches.append(branch)
    roles['attachment']=open_attachment(None,words[positions[0]:],'marked_argument_attachment',
        content=flat if len(branches)==1 else Form('or',tuple(branches)))
    return roles


@traced('nominal_composition','words')
def semantic_operand(g,words,text,*,query=False,as_kind=False,allow_new=True,relation=None,allow_label=False):
    """Recursive descriptions and examples retain their native operand scope.

    Examples describe a domain; they do not assert every example as an actual
    participant. Free choice and spatial restrictions are explicit wrappers.
    """
    if not words:return None
    low=[w.lower() for w in words]
    explicit_list=(not query and not g.w.chronological and getattr(g.w,'continuous_partial',False)
                   and nominal_members(words) is not None)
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
                    allow_new=allow_new,relation=relation,allow_label=allow_label)
    def member_nominal(tokens):
        before=g.w.fork()
        try:
            if explicit_list and not as_kind and allow_new:
                # Actual named/definite members keep their existing source
                # references. An indefinite or possessive member can remain
                # a native description; the list creates no new witnesses.
                conceptual=tokens[0].lower() in {'a','an','some','my','your','his','her','its','our','their'}
                return g.np(tokens,text,query=False,concept=True,as_kind=conceptual,
                            allow_new=False,relation=relation,allow_label=allow_label)
            return nominal(tokens)
        except Gap as exc:
            g.w.__dict__.update(before.__dict__)
            from .grounding import blocking_gap
            if (query or g.w.chronological or not getattr(g.w,'continuous_partial',False)
                    or blocking_gap(exc) or not (as_kind or not allow_new or explicit_list)
                    or not str(exc).startswith(('unresolved_nominal:','nominal_scope_unresolved:','missing_reference:'))
                    or not (g.nominal_boundary(tokens,open_label=True)
                            or g.nominal_boundary(['a',*tokens],open_label=True))):
                raise
            # The list supplies a member boundary, not the meaning of an
            # unfamiliar compound. Preserve its local dependency without
            # discarding the other members or assigning a new kind alias.
            from .nominals import pending
            label=g.kind(tokens,allow_label=True)
            value=pending(g.w,label,tokens,bounded=True)
            if value is None:raise
            return value
    def examples(tokens,*,enumerated=False):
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
        if len(joins)>1 and not enumerated:raise Gap('example_list_scope_ambiguous')
        nodes=[]
        for chunk in chunks:
            before=g.w.fork()
            try:
                # An unreviewed -ing head may be an activity or a noun. An
                # example cue owns the member boundary, not that lexical
                # decision. Retain the member until either reading is known.
                head=chunk[0].lower() if chunk else ''
                if (enumerated and head.endswith('ing') and head not in g.w.seed.get('gerunds',{})
                        and head not in g.w.seed['kinds']):raise Gap('example_activity_or_nominal_open')
                nodes.append(atom('illustration',subject=nominal(chunk)))
            except Gap as exc:
                g.w.__dict__.update(before.__dict__)
                from .grounding import blocking_gap
                if not enumerated or blocking_gap(exc):raise
                nodes.append(open_attachment(None,chunk,'example_member_unresolved:'+str(exc)))
        # The explicit example cue makes each listed member an offered
        # illustration. OR here enumerates choices, not competing assertions.
        return nodes[0] if len(nodes)==1 else Form('and' if enumerated else 'or' if 'or' in joins else 'and',tuple(nodes))
    for phrase,kind in g.w.seed.get('example_nominal_prefixes',{}).items():
        prefix=phrase.split()
        if low[:len(prefix)]==prefix and len(words)>len(prefix):
            return atom('illustrated',subject=Ref(kind,'kind'),examples=examples(words[len(prefix):],enumerated=True))
    if (not g.w.chronological and (as_kind or not allow_new) and len(words)>=4
            and nominal_members(words) is None):
        # A postnominal stated quantity modifies this exact participant.
        # The adjective is an open property label, not an inferred physical
        # dimension (e.g. no lexical conversion from an adjective to a noun).
        value_word=low[-1]
        from .language import FUNCTION_WORDS,BE,HAVE,AUX,PRONOUN
        reserved=FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN|set(g.w.forms)|set(g.w.seed['modal_forms'])
        if value_word.isalpha() and value_word not in reserved:
            for i in range(1,len(words)-2):
                measurement=explicit_quantity(g,words[i:-1])
                if measurement is None:continue
                owner=nominal(words[:i],open_handle=True);value,alternate=measurement
                body=atom('unresolved_property',subject=owner,surface=value_word,value=value,
                          **({'alternate_value':alternate} if alternate is not None else {}))
                return atom('restricted',subject=owner,content=body)
    if ':' in words:
        if words.count(':')!=1:raise Gap('example_boundary_ambiguous')
        i=words.index(':')
        if i==0 or i==len(words)-1:raise Gap('example_operand_missing')
        return atom('illustrated',subject=nominal(words[:i]),examples=examples(words[i+1:]))
    # A comma-relative following a descriptive example phrase belongs to
    # that complete operand. Its internal list must not be redispatched as
    # outer predicate coordination or as unrelated examples. Restrict the
    # described domain; do not assert the relative about every head-kind
    # instance or each example independently.
    example_relative=[i for i in range(2,len(words)-2)
                      if words[i]==',' and low[i+1] in RELATIVE
                      and ('like' in low[:i] or any(low[j:j+2]==['such','as'] for j in range(i-1)))]
    if example_relative and not g.w.chronological and (as_kind or not allow_new):
        if len(example_relative)!=1:raise Gap('example_relative_boundary_ambiguous')
        i=example_relative[0];before=g.w.fork()
        try:
            owner=nominal(words[:i])
            if not isinstance(owner,Atom) or owner.predicate!='illustrated':raise Gap('example_relative_owner_unresolved')
            from .composition import compose,scoped_child
            def parse(tokens,anchor):
                return compose(g,tokens,text,query,depth=1,anchor=anchor) or g.anchored(anchor,tokens,text,query)
            body,occ=scoped_child(g,lambda tokens,anchor:relative_child(g,anchor,tokens,text,parse),
                                  words[i+2:],owner,'example_relative',no_witness=True)
            if occ:body=Form('past',(body,))
            return atom('restricted',subject=owner,content=body)
        except Gap:
            g.w.__dict__.update(before.__dict__);raise
    markers=[i for i in range(1,len(words)-1) if low[i:i+2]==['such','as']]
    # In a concept-valued nominal, LIKE can introduce an illustrative
    # domain just as SUCH AS does. Existing individual references do not
    # become class examples through this construction.
    like_markers=[i for i in range(1,len(words)-1) if low[i]=='like']
    if not markers and len(like_markers)==1 and not g.w.chronological and (as_kind or not allow_new):
        i=like_markers[0];base=words[:i-1] if words[i-1]==',' else words[:i]
        owner=nominal(base)
        if isinstance(owner,Ref) and owner.sort=='kind':
            return atom('illustrated',subject=owner,examples=examples(words[i+1:],enumerated=True))
    if markers:
        i=markers[0];base=words[:i-1] if words[i-1]==',' else words[:i]
        if not base or i+2==len(words):raise Gap('example_operand_missing')
        return atom('illustrated',subject=nominal(base),examples=examples(words[i+2:]))
    if low[0]=='any':
        if len(words)==1:raise Gap('free_choice_domain_missing')
        return atom('unrestricted',subject=nominal(words[1:]))
    descriptive=not g.w.chronological and (as_kind or not allow_new or getattr(g.w,'descriptive_scope',False) or explicit_list)
    if descriptive:
        members=nominal_members(words)
        first_relative=next((i for i,w in enumerate(low) if i>0 and w in RELATIVE),len(words))
        first_join=next((i for i,w in enumerate(low) if w in {'and','or'}),len(words))
        # A later member's restrictor belongs to that member. A conjunction
        # inside that restrictor must not silently become another outer member.
        if members is not None and first_join<first_relative:
            if first_relative<len(words) and any(w in {',','and','or'} for w in low[first_relative+1:]):
                raise Gap('nominal_relative_attachment_ambiguous',{'resolution_status':'ambiguous'})
            op,chunks=members
            return atom('alternatives' if op=='or' else 'collection',content=Form(op,tuple(atom('member',subject=member_nominal(chunk)) for chunk in chunks)))
        # Restriction belongs to the nominal operand, not to the enclosing
        # clause or to every instance of the head kind. The native relation
        # carries the original controller and the scoped predicate.
        relative=[i for i,w in enumerate(low) if i>0 and w in RELATIVE]
        if relative:
            i=relative[0]
            if i==len(words)-1:raise Gap('relative_operand_missing')
            before=g.w.fork()
            parallel=None
            if members is not None and ',' in low:
                # Commas can delimit the relative's object list or parallel
                # outer nominals. Construct both readings before choosing;
                # punctuation alone does not decide their attachment.
                trial=g.w.fork();gg=type(g)(trial);op,chunks=members
                try:
                    values=[gg.np(chunk,text,query=query,concept=True,as_kind=True,allow_new=False) for chunk in chunks]
                    parallel=atom('alternatives' if op=='or' else 'collection',content=Form(op,tuple(atom('member',subject=v) for v in values)))
                except Gap:pass
            try:
                owner=nominal(words[:i])
                from .composition import compose, scoped_child
                def parse(tokens,anchor):
                    return compose(g,tokens,text,query,depth=1,anchor=anchor) or (g.anchored(anchor,tokens,text,query) if anchor is not None else g.clause(tokens,text,query))
                body,occ=scoped_child(g,lambda tokens,anchor:relative_child(g,anchor,tokens,text,parse),words[i+1:],owner,'nominal_restrictor',no_witness=True)
                if occ:body=Form('past',(body,))
                node=atom('restricted',subject=owner,content=body)
                if parallel is not None and parallel!=node:
                    raise Gap('nominal_relative_attachment_ambiguous',{'resolution_status':'ambiguous',
                        'alternatives':[{'meaning':encode(node)},{'meaning':encode(parallel)}]})
                return node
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
            if members is None:raise Gap('nominal_coordination_operand_missing')
            op,chunks=members
            # Recursive nominal construction validates each complete member,
            # including activities and relatives containing native predicates.
            return atom('alternatives' if op=='or' else 'collection',content=Form(op,tuple(atom('member',subject=member_nominal(chunk)) for chunk in chunks)))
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
            if g.w.compatibility(other,'spatial participant') is False:
                # A preposition also has nonspatial senses. A known time or
                # property dimension cannot become a place just because the
                # adapter recognizes ON/IN/AT. Keep this local dependency.
                return atom('restricted',subject=owner,content=open_attachment(
                    owner,words[i:],'nominal_preposition_sense_unresolved',
                    content=atom('marked_argument',marker=str(marker),value=other)))
            return atom('located',subject=owner,location=other,relation=Ref(marker,'spatial'))
    if descriptive:
        quantity=nominal_quantity(g,words)
        if quantity is not None:
            start,spec=quantity
            # These terms describe one operand of the enclosing proposition.
            # They assert no collective, cardinality or place in the world.
            before=g.w.fork()
            try:bearer=nominal(words[start:])
            except Gap as exc:
                g.w.__dict__.update(before.__dict__)
                from .grounding import blocking_gap
                if (g.w.chronological or blocking_gap(exc) or not
                        g.nominal_boundary(['a',*words[start:]],open_label=True)):raise
                from .nominals import pending
                bearer=pending(g.w,g.kind(words[start:],allow_label=True),words[start:],bounded=True)
                if bearer is None:raise
            if 'count' in spec:
                if spec['count']<=0:raise Gap('nonpositive_nominal_count_scope')
                return atom('measured_group',group=bearer,count=Number(spec['count']))
            return atom('described_group',kind=bearer,quantity=Ref(spec['quantity'],'quantity'),
                        distinction=Ref(spec.get('distinction','unspecified'),'distinction'))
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
        # A delimited nominal can retain an unread relation without turning
        # its entire surface into a category. Known relation constructors
        # above take precedence. In particular, OF alone does not establish
        # material, part, portion, ownership, or a synonym for the complement.
        opened=nominal_attachment(g,words,text,query=query) if relation is None else None
        if opened is not None:return opened
    return None


def nominal_attachment(g,words,text,*,query=False):
    """Retain bounded nominal roles at an unresolved preposition dependency.

    This constructs the existing native restriction/marked-argument terms.
    A compound head stays an unresolved nominal, and possible attachment
    nesting stays open. Nothing is promoted to an identity or a class edge.
    """
    if g.w.chronological or len(words)>64:return None
    low=[w.lower() for w in words]
    if not low or any(w in {',',';',':','and','or','but','if','unless','because',
            'while','when','not','never','which','who','that','"','“','”'} for w in low):return None
    cuts=[i for i in range(1,len(words)-1) if low[i] in {'of','for'}]
    if not cuts or len(cuts)>4:return None
    # The relation marker supplies a nominal boundary. Reject a possible
    # finite predicate in the prefix rather than hiding it as a noun.
    from .language import ARTICLE,BE,HAVE,AUX,PRONOUN,FUNCTION_WORDS
    from .grounding import blocking_gap
    from .nominals import pending
    prefix=words[:cuts[0]]
    bare=prefix[1:] if low[0] in ARTICLE else prefix
    forbidden=BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS|set(g.w.seed['modal_forms'])
    if not 1<=len(bare)<=4 or any(w.lower() in forbidden or
            w.lower() in g.w.forms and w.lower() not in g.w.seed['kinds'] or
            not w.replace('-','').isalpha() for w in bare):return None
    from .relational import head_relations
    if len(bare)==1 and head_relations(g.w,Ref(bare[0].lower(),'kind')):return None
    trial=g.w.fork();gg=type(g)(trial)

    def operand(tokens):
        before=trial.fork()
        try:
            return gg.np(tokens,text,query=query,concept=True,as_kind=True,allow_new=False)
        except Gap as exc:
            trial.__dict__.update(before.__dict__)
            if blocking_gap(exc):raise
            # A marker-owned compound has a revisable head candidate only.
            # Preserve unparsed possessives/activities as local fragments;
            # their final word cannot be guessed to be an entity category.
            bare=tokens[1:] if tokens and tokens[0].lower() in ARTICLE else tokens
            if any(w.lower() in forbidden|{'my','your','his','her','its','our','their'} or
                    w.lower() in trial.forms and w.lower() not in trial.seed['kinds']
                    for w in bare):raise
            label=gg.kind(tokens,allow_label=True)
            value=pending(trial,label,tokens,bounded=True)
            if value is None:raise
            return value

    try:owner=operand(prefix)
    except Gap:return None
    parts=[]
    for i,end in zip(cuts,cuts[1:]+[len(words)]):
        tail=words[i+1:end]
        if not tail:return None
        try:value=operand(tail)
        except Gap as exc:
            if blocking_gap(exc):return None
            value=open_attachment(None,tail,'nominal_complement_unresolved:'+str(exc))
        parts.append(atom('marked_argument',marker=str(low[i]),value=value))
    content=parts[0] if len(parts)==1 else Form('and',tuple(parts))
    fragment=open_attachment(owner,words[cuts[0]:],
        'nominal_relation_unresolved' if len(parts)==1 else 'nominal_relation_attachment_open',
        content=content)
    g.w.__dict__.update(trial.__dict__)
    return atom('restricted',subject=owner,content=fragment)


def quotation_spans(text):
    """Balanced, non-nested speech islands. Word-internal apostrophes are
    not delimiters. Unbalanced quotations are never silently closed."""
    spans=[];opening=None;closing=None
    pairs={'"':'"','“':'”',"'":"'",'‘':'’'}
    for i,c in enumerate(text):
        left=text[i-1] if i else '';right=text[i+1] if i+1<len(text) else ''
        if c in {"'",'’'} and left.isalnum() and right.isalnum():continue
        if opening is not None:
            if c==closing:spans.append((opening,i));opening=closing=None
        elif c in pairs and not left.isalnum() and right and not right.isspace():
            opening=i;closing=pairs[c]
    return spans,opening


def split_units(text):
    # Scope is a source boundary, not an assertion. Do not feed the middle
    # of a quotation to the ordinary matrix reader as an independent fact.
    depth=0;start=0;out=[]
    spans,unclosed=quotation_spans(text);ends={b:a for a,b in spans}
    # A cursor over intervals avoids allocating a set of every character.
    islands=spans+([(unclosed,len(text))] if unclosed is not None else [])
    cursor=0;previous_end=-1
    duplicates=[m.start() for m in re.finditer(r'\(\(\s*/',text)]
    repair=duplicates[0] if len(duplicates)==1 and text.count('(')==text.count(')')+1 else -1
    for i,c in enumerate(text):
        while cursor<len(islands) and i>islands[cursor][1]:cursor+=1
        if cursor<len(islands) and islands[cursor][0]<=i<=islands[cursor][1]:
            # A final punctuation mark inside a quote closes the unit only
            # if no following attribution is visible. Comma-delimited
            # interrupted speech retains the intervening matrix.
            if i not in ends:continue
            matrix=text[max(start,previous_end+1):ends[i]];previous_end=i
            if i==0 or text[i-1] not in '.!?' or depth:continue
            following=text[i+1:]
            if following and not following[0].isspace():continue
            attributed=bool(re.search(r'\b(?:said|says|say|asked|asks|replied|replies)\b',matrix,re.I))
            if not attributed and re.match(r'\s*(?:[,;:]\s*)?(?:said|says|say|asked|asks|replied|replies)\b',following,re.I):continue
            if not attributed and re.match(r'\s+(?:[\w-]+\s+){1,4}(?:said|says|say|asked|asks|replied|replies)\b',following,re.I):continue
            unit=text[start:i+1].strip();start=i+1
            if unit:out.append(unit)
            continue
        if c=='(' and i!=repair:depth+=1
        elif c==')':depth-=1
        if c=='.' and re.search(r'(?i)\b(?:mr|mrs|ms|dr|prof|sr|jr|st)\.$',text[max(start,i-8):i+1]) and re.match(r'\s+[A-Z]',text[i+1:]):continue
        if c=='.' and re.search(r'(?<!\w)[A-Z]\.$',text[max(start,i-2):i+1]) and re.match(r'\s+[A-Z]',text[i+1:]):
            prefix=text[start:i-1].rstrip()
            # Initials inside a capitalized name are not independent source
            # statements. Require a local name continuation, not merely an
            # upper-case next sentence after an ordinary final-letter noun.
            if (not prefix or re.search(r'\b[A-Z][^\W\d_]*\.?$',prefix)
                    or re.match(r'\s+[A-Z]\.\s+[A-Z]',text[i+1:])):continue
        if depth==0 and (c=='\n' or c in '.!?' and i+1<len(text) and text[i+1].isspace()):
            unit=text[start:i+1].strip();start=i+1
            if unit:out.append(unit)
    if text[start:].strip():out.append(text[start:].strip())
    return out


def speech_layout(world,words,text,*,attachments=False):
    """Source-addressed layout for a single explicitly attributed speech
    island, including a matrix between two quote spans. Reorder only the
    adapter's token view; retain original tokens and offsets. No inferred
    participants or rewriting of the source."""
    spans,unclosed=quotation_spans(text)
    if unclosed is not None or len(spans) not in {1,2}:return None
    bounds=[]
    for a,b in spans:
        left=[i for i,w in enumerate(words) if getattr(w,'start',-1)==a]
        right=[i for i,w in enumerate(words) if getattr(w,'start',-1)==b]
        if len(left)!=1 or len(right)!=1 or right[0]<=left[0]+1:return None
        bounds.append((left[0],right[0]))
    first,last=bounds[0][0],bounds[-1][1]
    islands=[list(words[a+1:b]) for a,b in bounds]
    if len(bounds)==1 and first>0 and last==len(words)-1:
        matrix=list(words[:first]);content=list(words[first+1:last])
    elif first==0 and (len(bounds)==2 and last==len(words)-1 or len(bounds)==1 and last<len(words)-1):
        matrix=list(words[bounds[0][1]+1:bounds[1][0] if len(bounds)==2 else len(words)])
        content=list(words[1:bounds[0][1]])
        if not attachments and content[-1:] == [',']:content.pop()
        if len(bounds)==2:content+=list(words[bounds[1][0]+1:last])
    else:return None
    while matrix and matrix[0] in {',',':',';'}:matrix.pop(0)
    while matrix and matrix[-1] in {',',':',';'}:matrix.pop()
    forms=set(world.seed.get('clause_frames',{}).get('say',{}).get('forms',()))
    verbs=[i for i,w in enumerate(matrix) if w.lower() in forms]
    if len(verbs)!=1:return None
    i=verbs[0];verb=matrix[i]
    if i==0:
        # Inverted attribution: "...", said Alice [to Bob].
        cut=next((j for j,w in enumerate(matrix[1:],1) if w.lower()=='to'),len(matrix))
        actor=matrix[1:cut];address=matrix[cut:]
    else:actor=matrix[:i];address=matrix[i+1:]
    if not actor or address and (address[0].lower()!='to' or len(address)<2):return None
    extra=[]
    if attachments:
        # A numeral-delimited matrix adjunct after an explicit name is not
        # part of that name. Preserve it as an unread matrix attachment;
        # neither its temporal meaning nor its relation to the speech is
        # supplied by this boundary. Unnamed/ambiguous actor spans stay open.
        from .language import Grounder,modified_name_parts,FUNCTION_WORDS
        g=Grounder(world)
        for j in range(1,len(actor)-1):
            if g.number(actor[j].lower()) is None:continue
            name=actor[:j];tail=actor[j:]
            parts=modified_name_parts(world,name)
            proper=parts[1] if parts is not None else name
            if not proper or not any(w[:1].isupper() for w in proper):continue
            if any(w not in {'.','-'} and (not w[:1].isupper() or not w.replace('-','').isalpha()) for w in proper):continue
            if not 2<=len(tail)<=6 or any(w.lower() in FUNCTION_WORDS or
                    w.lower() in world.forms or not w.replace('-','').isalpha()
                    for w in tail[1:]):continue
            actor=name;extra.append(tail);break
    # Preserve the original quote delimiters and source-owned content. The
    # explicit-address comma is only an adapter separator, not new evidence.
    result=actor,verb,address[1:] if address else [],content,words[first],words[last]
    return (*result,extra,islands) if attachments else result


def utterance_chunks(words):
    """Local utterance boundaries within one attributed perspective."""
    out=[];start=0;depth=0
    for w in words:
        if w in {'"','“','”','‘',"'"}:
            i=getattr(w,'start',-1);source=getattr(w,'source','')
            if w!="'" or not (0<i<len(source)-1 and source[i-1].isalnum() and source[i+1].isalnum()):return [words]
    for i,w in enumerate(words):
        if w=='(':depth+=1
        elif w==')':depth-=1
        if depth or w not in {'.','!','?'}:continue
        if w=='.' and i and words[i-1].lower() in {'mr','mrs','ms','dr','prof','sr','jr','st'}:continue
        part=words[start:i+1];start=i+1
        if part:out.append(part)
    if start<len(words):out.append(words[start:])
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

def open_attachment(owner,words,reason,**roles):
    """A source-owned gap, not a new instance or a learned type."""
    node,_=partial(owner,words,reason);fields=dict(node.roles)
    if words and all(hasattr(w,'start') and hasattr(w,'end') and hasattr(w,'source') for w in words):
        source=words[0].source;start=words[0].start;end=words[-1].end
        if all(w.source==source for w in words) and 0<=start<end<=len(source):
            fields.update(surface=source[start:end],start=Number(start),end=Number(end))
    return atom('unresolved_fragment',**fields,**roles)


def licensed_nominal_core(g,words,*,plural=False,explicit_label=False):
    """A recognized nominal head plus explicitly licensed intersective modifiers.

    Neither morphology nor an unknown modifier licenses a subtype. Use the
    shared nominal contracts; do not add a compound kind or assume synonymy.
    """
    from .nominals import shape
    from .relational import kind_evidence
    low=[w.lower() for w in words]
    if not low or len(low)>6 or any(not re.fullmatch(r'[^\W\d_]+(?:-[^\W\d_]+)*',w) for w in low):return None
    head=g.nominal_head(low[-1],singular_marked=not plural)
    if plural and head==low[-1]:return None
    label=' '.join(low[:-1]+[head]);ref=Ref(label,'kind')
    if kind_evidence(g.w,ref,'entity',g.w.step)[0] is True:return ref,False
    spec=shape(g.w.seed,label)
    if spec and spec['licensed'] and not spec['blocked']:
        ref=Ref(spec['head'],'kind')
        if kind_evidence(g.w,ref,'entity',g.w.step)[0] is True:
            return (Ref(label,'kind') if explicit_label else ref),True
    # Explicit source classification can relate a previously unknown category
    # label without certifying its intrinsic meaning. Only domain-independent,
    # positively licensed modifiers may narrow such a head; counts still need
    # a grounded category. Preserve the original description as an open operand.
    if explicit_label and not plural:
        from .language import ARTICLE,FUNCTION_WORDS,BE,HAVE,AUX,PRONOUN
        reserved=ARTICLE|FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN|set(g.w.forms)|set(g.w.seed['modal_forms'])|{'not','never','possibly','maybe','no'}
        rules=g.w.seed.get('nominal_modifiers',{})
        blocked=g.w.seed.get('non_head_modifiers',())
        if (head not in reserved and head not in rules and head not in g.w.seed['properties']
                and head not in blocked and not head.startswith(('non-','pseudo-'))
                and all(isinstance(rules.get(w),str) and w not in blocked for w in low[:-1])):
            return Ref(head,'kind'),len(low)>1
    return None


def classified_attachment(g,owner,words,text):
    """Project the explicit category spine, not the unresolved restrictor.

    A PP is owned by the preceding nominal. Coordinate heads before it
    retain the disjunction; a list inside an OF complement stays opaque.
    Ambiguous whole-clause alternatives and nonveridical scope are refused.
    """
    low=[w.lower() for w in words]
    if len(low)<4 or low[0] not in {'a','an'} or getattr(g.w,'functional_scope',False):return None
    if any(w in {'not','if','unless','because','while','when','before','after','but','although','though',';','(',')'} for w in low):return None
    from .relational import classify,kind_evidence
    from .language import ARTICLE,BE,HAVE,AUX,PRONOUN,FUNCTION_WORDS
    finite=(set(g.w.forms)|BE|HAVE|AUX|set(g.w.seed['modal_forms']))-set(g.w.seed['kinds'])
    for i in range(2,min(12,len(low)-1)):
        marker=low[i]
        if marker not in {'in','on','of','with','from','at','near','for'}:continue
        suffix=low[i+1:];prefix=words[1:i]
        if not suffix or 'or' in suffix:continue
        if any(w in {'and',','} for w in suffix):
            # A bounded list of nominal complement labels after OF. The
            # other/possibly qualifiers stay in the opaque complement.
            if marker!='of':continue
            chunks=[];start=0
            for j,w in enumerate(suffix):
                if w not in {'and',','}:continue
                if j>start:chunks.append(suffix[start:j])
                elif not (j and suffix[j-1]==',' and w=='and'):break
                start=j+1
            else:
                if start<len(suffix):chunks.append(suffix[start:])
                if len(chunks)>=2 and all(c and len(c)<=6 and
                        all(w not in finite|PRONOUN|FUNCTION_WORDS|{'never','maybe','possibly'}
                            and re.fullmatch(r'[^\W\d_]+(?:-[^\W\d_]+)*',w)
                            for w in (c if j==0 else c[1:] if c[0]=='possibly' else c))
                        and c[-1]!='possibly' for j,c in enumerate(chunks)):
                    pass
                else:continue
                # Do not permit a second matrix with its own determiner.
                if any(c[0] in ARTICLE for c in chunks[1:]):continue
                chunks=None
            if chunks is not None:continue
        if marker in {'in','on','at','near','from'}:
            named=any(w[:1].isupper() and w.lower()!='i' for w in words[i+1:])
            place=any(kind_evidence(g.w,Ref(g.nominal_head(w),'kind'),'place',g.w.step)[0] is True for w in suffix)
            # A nested definite part description of a grounded physical
            # bearer can delimit a spatial restrictor without knowing the
            # part name. Do not extend this to bare 'in theory/training'.
            nested=(isinstance(owner,Ref) and owner.sort=='kind' and suffix[:1]==['the']
                    and len(suffix)>=5 and suffix[2:3]==['of'] and suffix[3] in {'a','an'}
                    and kind_evidence(g.w,Ref(g.nominal_head(suffix[-1],singular_marked=True),'kind'),'physical',g.w.step)[0] is True)
            if not (named or place or nested):continue
        if 'and' in low[1:i] or ',' in low[1:i]:continue
        groups=[];start=0
        for j,w in enumerate(prefix):
            if w.lower()=='or':groups.append(prefix[start:j]);start=j+1
        groups.append(prefix[start:])
        if not 1<=len(groups)<=4 or any(not part for part in groups):continue
        cores=[]
        for part in groups:
            if part[0].lower() in {'a','an'}:part=part[1:]
            core=licensed_nominal_core(g,part,explicit_label=True)
            if core is None:break
            cores.append(core)
        if len(cores)!=len(groups) or len({k for k,_ in cores})!=len(cores):continue
        nodes=[classify(g.w,owner,k) for k,_ in cores]
        if not all(isinstance(n,Atom) and n.predicate=='isa' for n in nodes):continue
        n=nodes[0] if len(nodes)==1 else Form('or',tuple(nodes))
        operand=cores[0][0] if len(cores)==1 else atom('alternatives',content=Form('or',tuple(atom('member',subject=k) for k,_ in cores)))
        return conjunction((n,False),(open_attachment(owner,words[1:] if any(narrowed for _,narrowed in cores) else words[i:],'classified_nominal_attachment',operand=operand),False))[0]
    return None


def explicit_category(g, words):
    """An explicitly delimited category label is not a proof of its head.

    Use the existing lexical boundary contracts. Compound identities remain
    opaque until native subtype evidence establishes their composition.
    """
    from .language import ARTICLE, BE, HAVE, AUX, PRONOUN, FUNCTION_WORDS
    from .nominals import shape
    low=[w.lower() for w in words]
    if low and low[0] in ARTICLE:low=low[1:]
    if not 1<=len(low)<=4:return None
    reserved=FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN|set(g.w.seed['modal_forms'])|{'not','never','maybe','possibly','probably','really','very','only'}
    if any(w in reserved or w in g.w.seed.get('non_head_modifiers',()) or w.startswith(('non-','pseudo-')) for w in low):return None
    if any(w in g.w.forms or w in g.w.seed.get('gerunds',{}) for w in low[:-1]):return None
    if low[-1] in g.w.seed.get('properties',{}) or low[-1] in g.w.seed.get('nominal_modifiers',{}):return None
    # A lone action surface is not an established noun sense. A compound
    # with a grounded nominal modifier can denote a distinct opaque category.
    if low[-1] in g.w.forms and low[-1] not in g.w.seed['kinds'] and not (len(low)>1 and low[-2] in g.w.seed['kinds']):return None
    if any(w.endswith('ing') and w not in g.w.seed['kinds'] and w in g.w.seed.get('gerunds',{}) for w in low):return None
    try:label=g.kind(['a',*low],allow_label=True)
    except Gap:return None
    if not all(re.fullmatch(r'[^\W\d_]+(?:-[^\W\d_]+)*',w) for w in low):return None
    spec=shape(g.w.seed,label)
    if spec and spec['blocked']:return None
    # A multiword unknown span is not automatically a noun. Require an
    # independently attested category/head, a licensed modifier contract,
    # or a grounded noun before an action surface in explicit noun position.
    # Otherwise a short unknown clause could masquerade as a compound label.
    if len(low)>1 and label not in g.w.seed['kinds'] and Ref(label,'kind') not in g.w.kind_edges():
        nominal_head=(spec is not None or low[-1] in g.w.seed['kinds'] or Ref(low[-1],'kind') in g.w.kind_edges())
        action_noun=low[-1] in g.w.forms and low[-2] in g.w.seed['kinds']
        if not (nominal_head or action_noun):return None
    return Ref(label,'kind')


def nominal_spines(g,words):
    """Source-span chart: compose category identity, owned dependencies and
    alternative members independently. Cache each interval in a fixed world;
    a dependency cannot erase a closed nominal identity or move its boundary.
    The adapter proposes boundaries; native classification supplies meaning.
    """
    from .language import ARTICLE,BE,HAVE,AUX,PRONOUN
    from .nominals import shape
    from functools import lru_cache
    tokens=tuple(words);low=tuple(w.lower() for w in tokens)
    budget=[128]
    @lru_cache(None)
    def cell(start,end,depth):
        budget[0]-=1
        if budget[0]<0:raise Gap('nominal_candidate_budget')
        if depth>4 or start>=end or end-start>96:return ()
        if low[start] in ARTICLE:return cell(start+1,end,depth+1)
        span=tokens[start:end];core=licensed_nominal_core(g,span,explicit_label=True)
        exact=explicit_category(g,span)
        # Keep the native exact compound and its open intrinsic composition.
        # A licensed head remains a sound projection for unknown bare heads.
        if core is not None:
            ref,narrowed=core
            if exact is not None and exact!=ref and shape(g.w.seed,exact.name):
                return ((exact,((start,end),) if narrowed else (),end),)
            return ((ref,((start,end),) if narrowed else (),end),)
        if exact is not None and end-start>1:
            return ((exact,((start,end),),end),)
        results=[]
        cuts=[i for i in range(start+1,min(start+16,end-1)) if low[i] in {'of','for'} or
              low[i] in g.w.seed.get('gerunds',{}) or
              (low[i] in g.w.seed.get('passive_forms',()) or low[i].isalpha() and low[i].endswith('ed'))
              and (low[i+1] in {'to','for','by','from','with','in','on','at'} or
                   getattr(g.w,'continuous_partial',False) and i+2<end and low[i+1] in {'up','down','out','off','on'} and low[i+2] in {'of','to','for','by','from','with','in','on','at'})]
        for i in cuts:
            tail=low[i:end];finite=BE|HAVE|AUX|set(g.w.seed['modal_forms'])
            if tail[0]=='of' and 'or' in tail:continue
            scope_boundary=ARTICLE|PRONOUN|finite|{'some','any','another','either','then','perhaps','maybe','possibly','rather','instead'}
            if any(w in {'and','or',','} and j+1<len(tail) and
                   (tail[j+1] in scope_boundary or j+2<len(tail) and tail[j+2] in ARTICLE|finite) for j,w in enumerate(tail)):continue
            for value,deps,head_end in cell(start,i,depth+1):
                # A second attachment cannot move the original head boundary.
                if head_end!=i:continue
                results.append((value,(*deps,(i,end)),i))
        if 'or' in low[start:end] and 'and' not in low[start:end]:
            joins=[i for i in range(start,end) if low[i] in {',','or'}]
            if len(joins)<=7 and low[start:end].count('or')==1 and joins and low[joins[-1]]=='or':
                chunks=[];begin=start;valid=True
                for stop in joins+[end]:
                    if stop==begin:
                        if stop<end and low[stop]=='or' and stop>start and low[stop-1]==',':begin=stop+1;continue
                        valid=False;break
                    chunks.append((begin,stop));begin=stop+1
                if valid and 2<=len(chunks)<=5:
                    members=[];dependencies=[]
                    for a,b in chunks:
                        candidates=cell(a,b,depth+1)
                        if len(candidates)!=1 or candidates[0][2]!=b:break
                        value,deps,_=candidates[0]
                        if not isinstance(value,Ref):break
                        members.append(atom('member',subject=value));dependencies.extend(deps)
                    if len(members)==len(chunks) and len(set(members))==len(members):
                        results.append((atom('alternatives',content=Form('or',tuple(members))),tuple(dependencies),end))
        if len(results)>16:raise Gap('nominal_candidate_budget')
        return tuple(dict.fromkeys(results))
    return [(value,tuple(tokens[a:b] for a,b in deps)) for value,deps,_ in cell(0,len(tokens),0)]


def nominal_projection(g, owner, words, text):
    """Compile the owned nominal chart to one native scoped meaning root."""
    from .relational import classify
    from .reasoning import semantic_key
    if (getattr(g.w,'instructional_scope',False) or getattr(g.w,'functional_scope',False)
            or len(words)>96 or not words or words[0].lower() not in {'a','an'}):return None
    low=[w.lower() for w in words]
    if any(w in {'not','never','if','unless','because','while','when','before','after','but','although','though',';','?','"'} for w in low):return None
    results=[]
    for operand,dependencies in nominal_spines(g,words):
        try:node=classify(g.w,owner,operand)
        except Gap:continue
        if dependencies:
            result=conjunction((node,False),*((open_attachment(owner,span,'classified_nominal_attachment',operand=operand),False) for span in dependencies))[0]
        elif isinstance(node,Form):result=node
        else:continue
        results.append((node,result))
    if not results or len({semantic_key(n) for n,_ in results})!=1:return None
    if len({semantic_key(result) for _,result in results})!=1:
        return conjunction((results[0][0],False),(open_attachment(owner,words,'classified_nominal_attachment'),False))[0]
    return results[0][1]


@traced('nominal_candidate_composition','words')
def candidate_classification(g,words,text):
    """Recover only a unique positive expository category skeleton.

    This is a fallback to the normal recursive decoder, not a competing
    source of facts. All semantic alternatives use the existing classifier;
    open complements and annotations stay source-owned. No unknown lexical
    modifier is assumed intersective and no native occurrence is executed.
    """
    if g.w.chronological or getattr(g.w,'instructional_scope',False) or len(words)>96:return None
    from .language import BE,HAVE,AUX,ARTICLE,FUNCTION_WORDS,PRONOUN
    from .relational import classify
    from .reasoning import semantic_key
    if not words or words[0].lower() not in {'a','an'}:return None
    try:plain,annotations=groups(words)
    except Gap:return None
    low=[w.lower() for w in plain]
    if len(low)<5:return None
    # Only an explicit positive generic subject, not a quantified/relative
    # subpopulation, a conditional, report or a negated/modal classification.
    cuts=[i for i in range(2,len(low)-1) if low[i]=='is' and low[i+1] in {'a','an'}]
    if not cuts:return None
    results=[]
    for cut in cuts:
        prefix=plain[:cut];p=[w.lower() for w in prefix]
        naming=None
        if ',' in p:
            if p.count(',')!=2 or p[-1]!=',':continue
            i=p.index(',');name=prefix[i+1:-1]
            if not naming_marker([w.lower() for w in name]):continue
            naming=name;prefix=prefix[:i];p=p[:i]
        owner=explicit_category(g,prefix)
        if owner is None:continue
        if any(i>len(prefix) for i,_ in annotations):continue
        body=plain[cut+1:];b=[w.lower() for w in body]
        if any(w in {'not','never','if','unless','because','while','when','before','after','but','although','though',';','?','"'} for w in b):continue
        projected=nominal_projection(g,owner,body,text)
        if projected is None:continue
        from .situations import grounded_subtrees
        known=grounded_subtrees(projected)
        if len(known)!=1 or known[0][1]:continue
        parts=[(projected,False)]
        for _,inner in annotations:parts.append(supplement(g.w,owner,inner,lambda *_: (_ for _ in ()).throw(Gap('candidate_annotation_scope'))))
        if naming:parts.append(supplement(g.w,owner,naming,lambda *_: (_ for _ in ()).throw(Gap('candidate_annotation_scope'))))
        results.append((known[0][0],conjunction(*parts),owner))
    if not results or len({semantic_key(n) for n,_,_ in results})!=1:return None
    # Equivalent core candidates may disagree about where a restriction
    # attaches. Retain the original source as the open dependency instead of
    # choosing an arbitrary candidate attachment.
    if len({semantic_key(result[0]) for _,result,_ in results})!=1:
        node=results[0][0];owner=results[0][2]
        result=conjunction((node,False),(open_attachment(owner,words,'classified_nominal_attachment'),False))
    else:result=results[0][1]
    g.w.focus=results[0][2];g.w.remember_discourse(result[0],focus=g.w.focus)
    return result


def counted_attachment(g,words,text,anchor):
    """A positive counted group entails its head independently of a restrictor.

    A restrictive complement does not entail an exact count of ALL items of
    the head kind. Preserve the lower bound and keep the original restriction
    attached to the measured group. Never project from a modal, negative,
    disjunctive or conditional root; the enclosing decoder owns those scopes.
    """
    low=[w.lower() for w in words]
    if not g.w.chronological or len(low)<4 or getattr(g.w,'functional_scope',False):return None
    if anchor is None:
        # Only the first unambiguously positive finite predicate can own this.
        finite={'is','are','was','were','am','have','has','had','do','does','did','not'}|set(g.w.forms)|set(g.w.seed['modal_forms'])|set(g.w.seed['intent_forms'])
        i=next((i for i in range(1,len(low)) if low[i] in finite),None)
        if i is None or low[i] not in {'have','has'}:return None
    else:i=0
    if low[i] not in {'have','has'} or i+3>=len(low):return None
    n=g.number(low[i+1])
    if n is None or n<=0:return None
    # Refuse ambiguous root scope. A comma + explicit clause, or a temporal
    # or logical connective, belongs to the regular composition machinery.
    if any(w in {'or','if','unless','although','though','because','when','while','but','before','after','so',';','(',')'} for w in low):return None
    if any(low[j] in {'and',','} and j+1<len(low) and low[j+1] in {'i','you','we','they','he','she','it','has','have','is','are','was','were','not'} for j in range(i+3,len(low))):return None
    # Only a grounded, morphologically plural head can license the projection.
    # A suffix such as 'at most' is a count operator, never an attachment.
    for j in range(i+3,min(i+7,len(low))):
        if low[j-1]==g.nominal_head(low[j-1]):continue
        tail=low[j:];first=tail[0]
        marker=first in {'that','which','who','with','without','in','on','from','for','by'}
        comma=first==',' and len(tail)>2 and tail[1] in {'which','who'}
        # A reduced participial relative has a grounded participial form, a
        # regular -ed form or a particle + explicit complement marker. The
        # unknown predicate itself is NOT learned or treated as an event.
        participle=(first in g.w.seed['completed_forms'] or first.isalpha() and first.endswith('ed') or
            len(tail)>3 and first.isalpha() and tail[1] in {'up','down','out','off','on'} and tail[2] in {'in','on','at','with','by','for','from'})
        if not (marker or comma or participle) or len(tail)<2:continue
        trial=g.w.fork();gg=type(g)(trial)
        try:
            core=licensed_nominal_core(gg,words[i+2:j],plural=True)
            if core is None:
                # The reported group can keep its exact compound identity
                # even when the candidate head is not certified. Later type
                # evidence may connect the count to a broader category.
                from .nominals import shape
                label=gg.kind(words[i+2:j])
                spec=shape(trial.seed,label)
                if not spec or spec['blocked']:continue
                core=Ref(label,'kind'),False
            k,narrowed=core
            prefix=words[:j] if not narrowed else words[:i+2]+words[j-len(k.name.split()):j]
            main,occ=gg.clause(prefix,text) if anchor is None else gg.anchored(anchor,prefix,text)
            if occ or not isinstance(main,Atom) or main.predicate!='count':continue
            r=dict(main.roles);owner=r['subject']
            if r['object']!=k or r['count']!=Number(n):continue
            if not comma or narrowed:main=atom('count_bound',**r,order=Ref('minimum','order'))
            group=atom('measured_group',group=atom('described_group',kind=k,quantity=Ref('plural','quantity'),distinction=Ref('unspecified','distinction')),count=Number(n))
            gap=open_attachment(owner,words[i+2:] if narrowed else words[j:],'counted_nominal_attachment',operand=group)
            g.w.__dict__.update(trial.__dict__)
            return conjunction((main,False),(gap,False))
        except Gap:continue
    return None


def association_members(g,owner,words,text):
    """Distribute a positive, explicit nominal list, retaining unknown members.

    Lists are not a fallback for arbitrary clauses. Known members reuse the
    existing association algebra; ungrounded members remain source mentions.
    """
    low=[w.lower() for w in words]
    if not g.w.chronological or 'and' not in low or any(w in {'or','not','if','unless','because','while','but',';', '(',')'} for w in low):return None
    if low.count('and')>1 and ',' in low:return None
    parts=[];start=0
    for i,w in enumerate(low):
        if w not in {',','and'}:continue
        if i==start:
            if w=='and' and i>0 and low[i-1]==',':start=i+1;continue
            return None
        parts.append(words[start:i]);start=i+1
    if start>=len(words):return None
    parts.append(words[start:])
    if not 2<=len(parts)<=16:return None
    from .language import ARTICLE,BE,HAVE,AUX,PRONOUN,FUNCTION_WORDS
    from .relational import kind_evidence
    forbidden=(BE|HAVE|AUX|PRONOUN|set(g.w.seed['modal_forms'])|set(g.w.forms))-set(g.w.seed['kinds'])
    trial=g.w.fork();gg=type(g)(trial);results=[]
    for part in parts:
        p=[w.lower() for w in part];base=part[1:] if p[0] in ARTICLE else part
        # No invented analysis of a finite clause, negative list, numeral,
        # or complex unconsumed restrictor. A simple unknown label is enough.
        if not base or len(base)>4 or any(w.lower() in forbidden|FUNCTION_WORDS or not re.fullmatch(r'[^\W\d_]+(?:-[^\W\d_]+)*',w) for w in base):return None
        if p[0]=='the':return None
        if p[0] not in ARTICLE and len(base)>1 and any(w.lower() not in trial.seed['modifiers'] for w in base[:-1]):return None
        try:k=Ref(gg.kind(base),'kind')
        except Gap:k=None
        if k is not None and kind_evidence(trial,k,'entity',trial.step)[0] is True:
            if p[0] in {'a','an'}:value=gg.np(part,text)
            elif gg.nominal_head(p[-1])!=p[-1] or k.name in trial.seed.get('mass_nouns',()):value=k
            else:return None
            results.append((atom('has',subject=owner,object=value),False))
        else:
            results.append((open_attachment(owner,part,'association_member',relation='has'),False))
    # An all-opaque list can still retain explicit attachment. Never admit a
    # guessed category or create an ungrounded witness for any of its members.
    g.w.__dict__.update(trial.__dict__)
    return conjunction(*results)[0]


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
             (['commonly','called'],{'frequency':'commonly'}),(['sometimes','called'],{'frequency':'sometimes'}),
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
        # A numeric parenthesis can belong to a measured nominal operand.
        # Let that same native clause/nominal constructor consume it before
        # treating every parenthesis as a matrix-level supplement. Accept
        # only when each stated alternate amount is retained in its owner.
        quantities=[explicit_quantity(g,inner) for _,inner in annotations]
        if annotations and all(value is not None and value[1] is None for value in quantities):
            trial=g.w.fork();gg=type(g)(trial)
            try:
                candidate,completed=gg.anchored(anchor,words,text) if anchor is not None else gg.clause(words,text)
                retained=[dict(a.roles).get('alternate_value') for a in atoms(candidate) if a.predicate=='unresolved_property']
                from collections import Counter
                required=Counter(value[0] for value in quantities)
                if not (required-Counter(retained)):
                    g.w.__dict__.update(trial.__dict__)
                    return candidate,completed
            except Gap:pass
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
    if any(w in RELATIVE for w in low):
        counted=counted_attachment(g,words,text,anchor)
        if counted is not None:return counted
    for i,word in enumerate(low):
        if word not in RELATIVE:continue
        if word=='that' and i and low[i-1]=='so':continue
        # A demonstrative at an independent clause boundary is not a
        # relative-clause delimiter. Let the nominal resolver retain it.
        if word=='that' and (i==0 or low[i-1] in {'and','or'}) and i+2<len(low):
            finite={'is','are','was','were','has','have','had'}|set(g.w.forms)|set(g.w.seed['modal_forms'])
            if low[i+1] not in finite and any(w in finite for w in low[i+2:]):continue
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
            if owner is None and not o and not scope_root(n):
                # Qualified conjunctive roots have the same owner as their
                # underlying positive tree. Only use a top-level grounded isa.
                from .situations import grounded_subtrees
                from .composition import subject
                # A positive intersective classification has a single owner.
                # Do not pull a controller out of a negative or modal claim.
                candidate=subject(n)
                def direct_isa(part):
                    while isinstance(part,Atom) and part.predicate=='qualified' and set(dict(part.roles))=={'content','occurrence'} and dict(part.roles)['occurrence'] is False:
                        part=dict(part.roles)['content']
                    return isinstance(part,Atom) and part.predicate=='isa' and dict(part.roles).get('subject')==candidate
                if isinstance(candidate,Ref) and any(not completed and direct_isa(part) for part,completed in grounded_subtrees(n)):
                    owner=candidate
            if not isinstance(owner,Ref) and not o:
                from .situations import grounded_subtrees,positive_open_attachments
                for part,completed in grounded_subtrees(n):
                    if isinstance(part,Atom) and part.predicate=='qualified' and dict(part.roles).get('occurrence') is False:
                        part=dict(part.roles)['content']
                    if completed or not isinstance(part,Form) or part.op!='or':continue
                    if not all(isinstance(c,Atom) and c.predicate=='isa' for c in part.args):continue
                    owners={dict(c.roles)['subject'] for c in part.args}
                    if len(owners)!=1:continue
                    candidate=next(iter(owners))
                    if any(dict(a.roles).get('reason')=='classified_nominal_attachment' and dict(a.roles).get('subject')==candidate for a in positive_open_attachments(n)):
                        owner=candidate;break
            if not isinstance(owner,Ref):raise Gap('relative_restrictor_unresolved')
            tail=words[i+1:]
        before=g.w.fork()
        # If the matrix has an open classification operand, the relative can
        # describe that operand rather than the matrix entity itself (e.g. a
        # container of water that flows). Preserve the exact span until its
        # attachment is known. Do not simulate the relative on the wrong owner.
        if not (start and words[start-1]==',' and ',' in words[i+1:]) and any(a.predicate=='unresolved_fragment' and dict(a.roles).get('reason')=='classified_nominal_attachment' for a in atoms(n)):
            extra=(open_attachment(owner,words[start:],
                                   'classified_nominal_attachment',relation='relative_attachment'),False)
            g.w.focus=subject(n) or owner
            return conjunction((n,o),extra)
        try:extra=relative_child(g,owner,tail,text,decode,preposition)
        except Gap as e:
            g.w.__dict__.update(before.__dict__);extra=partial(owner,tail,'relative:'+str(e))
        # A relative which describes an occurrence and an event in the matrix
        # need not establish their order. Ordered effects would be unsafe.
        if g.w.chronological and extra[1] and o:raise Gap('relative_event_order_unresolved')
        g.w.focus=subject(n) or owner
        return conjunction((n,o),extra)
    return None
