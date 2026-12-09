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
        if generic:
            label=' '.join(w.lower() for w in tokens).removeprefix('the ')
            if g.w.candidates(label):generic=False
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
    # A measured material is a scoped nominal restriction. The same exact
    # quantity and native state contract serves both this operand and direct
    # state reports; a mass inside a description is never a world state write.
    measure=words[1:] if low[0] in {'a','an','the'} else words
    measure_low=[w.lower() for w in measure]
    if ('of' in measure_low and measure_low.index('of')>0 and
            (re.match(r'[+\-−]?[0-9.]',measure_low[0]) or measure_low[0] in g.w.seed['numbers'] or measure_low[0] in g.w.seed.get('quantity_scales',{}))):
        i=measure_low.index('of')
        if i+1<len(measure):
            from .quantities import quantity_unit
            from .transitions import state_value
            owner=nominal(measure[i+1:])
            amount=g.quantity_operand(measure[:i],owner,'measured_quantity',query=query)
            unit=quantity_unit(amount)
            dimensions=[name for name,spec in g.w.seed.get('dimensions',{}).items() if spec.get('unit')==unit]
            reason='quantity_dimension_unresolved'
            if len(dimensions)==1 and isinstance(amount,Number):
                try:
                    value=state_value(g.w.seed,dimensions[0],amount)
                    return atom('state_restriction',subject=owner,condition=atom('state',subject=owner,dimension=dimensions[0],value=value))
                except Gap as exc:
                    if not getattr(g.w,'active_reading',False) or query:raise
                    reason='measured_quantity_incompatible:'+str(exc)
            return atom('restricted',subject=owner,content=open_attachment(owner,measure[:i],reason,value=amount))
    if ':' in words:
        if words.count(':')!=1:raise Gap('example_boundary_ambiguous')
        i=words.index(':')
        if i==0 or i==len(words)-1:raise Gap('example_operand_missing')
        return atom('illustrated',subject=nominal(words[:i]),examples=examples(words[i+1:]))
    markers=[i for i in range(1,len(words)-1) if low[i:i+2]==['such','as']]
    if markers:
        if getattr(g.w,'active_reading',False) and not query and not g.w.chronological:
            typed=typed_example_operand(g,words)
            if typed is not None:return typed
        i=markers[0];base=words[:i-1] if words[i-1]==',' else words[:i]
        if not base or i+2==len(words):raise Gap('example_operand_missing')
        return atom('illustrated',subject=nominal(base),examples=examples(words[i+2:]))
    # A nominal LIKE supplement describes an explicit base with illustrative
    # operands. It does not classify those operands or assert that they are
    # actual parts of the matrix. Parse it before its internal coordination
    # can flatten the base into the first example's lexical name.
    if getattr(g.w,'active_reading',False) and not g.w.chronological:
        from .lexical_reconciliation import rank_labels,record_selection
        like=[];known_non_markers=set(g.w.forms)|set(g.w.seed['kinds'])|set(g.w.seed['properties'])
        for i in range(1,len(words)-1):
            if low[i]!='like' and low[i] in known_non_markers:continue
            choices=rank_labels(low[i],['like'])
            if choices:like.append((i,choices[0]))
        if len(like)==1:
            i,choice=like[0]
            if ',' not in low[:i] and not set(low[:i])&RELATIVE:
                before=g.w.fork()
                try:
                    result=atom('illustrated',subject=nominal(words[:i],open_handle=True),
                                examples=examples(words[i+1:]))
                    record_selection(g.w,{**choice,'category':'nominal_example_marker'})
                    return result
                except Gap as failure:
                    from .grounding import blocking_gap
                    g.w.__dict__.update(before.__dict__)
                    if blocking_gap(failure):raise
    if low[0]=='any':
        if len(words)==1:raise Gap('free_choice_domain_missing')
        return atom('unrestricted',subject=nominal(words[1:]))
    from .clause_attachments import reduced_passive_operand,supplemented_nominal
    supplemented=supplemented_nominal(g,words,text,query=query)
    if supplemented is not None:return supplemented
    passive_operand=reduced_passive_operand(g,words,text,query=query)
    if passive_operand is not None:return passive_operand
    descriptive=not g.w.chronological and (as_kind or not allow_new or getattr(g.w,'descriptive_scope',False))
    if descriptive:
        if getattr(g.w,'active_reading',False) and not query:
            # A possessive determiner without a resolved owner is still an
            # open reference obligation. It is not part of a new bare kind
            # label (for example, a member in an INCLUDING list).
            if (as_kind and len(words)>1 and low[0] in {'my','your','his','her','its','our','their'}
                    and not set(low)&{'and','or',','}
                    and g.nominal_boundary(words,open_label=True)):
                return owned_nominal_hole(g,words)
            owned=owned_nominal_scope_operand(g,words,text)
            if owned is not None:return owned
        contexts=[i for i,w in enumerate(low) if i>0 and w=='where']
        if contexts and getattr(g.w,'active_reading',False) and not query:
            if len(contexts)!=1:raise Gap('nominal_context_attachment_ambiguous')
            i=contexts[0]
            if i==len(words)-1:raise Gap('relative_operand_missing')
            owner=nominal(words[:i],open_handle=True)
            from .composition import compose,scoped_child
            def parse_context(tokens,anchor):
                before=g.w.fork()
                try:return compose(g,tokens,text,query,depth=1,anchor=anchor) or g.clause(tokens,text,query)
                except Gap as exc:
                    g.w.__dict__.update(before.__dict__)
                    from .grounding import blocking_gap
                    from .language import BE,HAVE,AUX,PRONOUN
                    if blocking_gap(exc):raise
                    ls=[v.lower() for v in tokens]
                    finite=BE|HAVE|AUX|set(g.w.forms)|set(g.w.seed['modal_forms'])
                    cuts=[j for j in range(1,len(tokens)-1) if ls[j] in finite]
                    if (len(cuts)!=1 or not 1<=cuts[0]<=8 or ls[0] in PRONOUN
                            or set(ls[:cuts[0]])&{'and','or','not','no','every','each','all','some','any'}):raise
                    # The contextual restrictor already owns this finite
                    # clause. Keep its entire unknown nominal controller,
                    # without choosing a head, category or scene witness.
                    bound=owned_event_operand(g,tokens[:cuts[0]],text)
                    return g.anchored(bound,tokens[cuts[0]:],text)
            body,occ=scoped_child(g,parse_context,words[i+1:],None,'nominal_restrictor_context',no_witness=True)
            if occ:body=Form('past',(body,))
            # WHERE supplies a restriction boundary, not an independently
            # established spatial, temporal or causal relation to the head.
            relation=open_attachment(owner,words[i:],'nominal_relative_context_open',marker='where',content=body)
            return atom('restricted',subject=owner,content=relation)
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
            except Gap as exc:
                g.w.__dict__.update(before.__dict__)
                if getattr(g.w,'active_reading',False) and not query:
                    # Retain a decoded nominal even if its relative cannot
                    # yet be bound. Its scope remains inside this operand.
                    try:owner=nominal(words[:i])
                    except Gap as failure:
                        owner=retain_owned_operand(g,words[:i],text,'entity',failure)
                    return atom('restricted',subject=owner,content=open_attachment(owner,words[i+1:],'nominal_relative_open:'+str(exc)))
                raise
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
            verb=g.participle_base(low[i])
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
        if getattr(g.w,'active_reading',False):
            # A reduced participant description may have unresolved actor or
            # location roles. Keep its native head and exact modifier scope;
            # missing roles do not erase a later property of that participant.
            cuts=[i for i in range(1,len(words)) if low[i] in g.w.seed['completed_forms']
                  and 'object' in g.w.seed['frames'].get(g.w.forms.get(low[i]),{}).get('roles',{})]
            if len(cuts)==1:
                i=cuts[0]
                try:owner=nominal(words[:i])
                except Gap:owner=None
                if owner is not None:
                    body=open_attachment(owner,words[i:],'nominal_participant_roles_open',
                                         relation=Ref(g.w.forms[low[i]],'frame'),role=Ref('object','role'))
                    return atom('restricted',subject=owner,content=body)
            bare=words[1:] if low[0] in {'a','an','the'} else words
            ls=[w.lower() for w in bare]
            if (len(ls)==2 and len(ls[1])>3 and ls[1].endswith('ed') and ls[1] not in g.w.forms
                    and ls[1] not in g.w.seed['properties'] and ls[1] not in g.w.seed['kinds']
                    and Ref(ls[1],'kind') not in g.w.kind_edges() and g.nominal_head(ls[0]) in g.w.seed['kinds']
                    and not g.w.candidates(' '.join(ls)) and not g.w.candidates(g.nominal_head(ls[0]))):
                owner=nominal(bare[:1],open_handle=True)
                return atom('restricted',subject=owner,content=open_attachment(owner,bare[1:],'nominal_participant_roles_open'))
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
        genitives=[(i,i+2 if lows[i+1]=='s' else i+1) for i in range(1,len(bare)-1)
                   if lows[i]=="'" and (lows[i+1]=='s' and i+2<len(bare) or lows[i-1].endswith('s'))]
        if len(genitives)==1:
            i,after=genitives[0];head=Ref(g.kind(bare[after:]),'kind')
            from .relational import head_relations,bind
            owner=nominal(bare[:i]);relations=head_relations(g.w,head)
            if len(relations)==1:return bind(g.w,head,owner,relation=relations[0])
            if len(relations)>1:raise Gap('ambiguous_genitive_relation')
            return atom('possessed',subject=nominal(bare[after:]),owner=owner)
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
    from .decoding_trace import QUOTATION_PAIRS,TITLE_ABBREVIATIONS
    depth=0;start=0;out=[];quotes=[];terminal=False
    duplicates=[m.start() for m in re.finditer(r'\(\(\s*/',text)]
    repair=duplicates[0] if len(duplicates)==1 and text.count('(')==text.count(')')+1 else -1
    for i,c in enumerate(text):
        previous=text[i-1] if i else ''
        following=text[i+1] if i+1<len(text) else ''
        # An apostrophe within a word (or following a possessive noun) is
        # not an opening quote. Keep the whole enclosing source, including
        # punctuation inside it. Never split an unclosed quote into facts.
        apostrophe=c in {"'",'’'} and previous.isalnum() and following.isalnum()
        if quotes:
            if c==quotes[-1] and not apostrophe:
                quotes.pop()
                if not quotes and depth==0 and terminal and following.isspace():
                    unit=text[start:i+1].strip();start=i+1
                    if unit:out.append(unit)
            elif c in QUOTATION_PAIRS and not apostrophe:
                quotes.append(QUOTATION_PAIRS[c]);terminal=False
            elif not c.isspace():terminal=c in '.!?'
            continue
        if c in {'"','“','‘'} or c=="'" and not previous.isalnum() and following.isalnum():
            quotes.append(QUOTATION_PAIRS[c]);terminal=False;continue
        if c=='(' and i!=repair:depth+=1
        elif c==')':depth-=1
        abbreviation=False
        if c=='.' and following.isspace():
            word=re.search(r'([^\W\d_]+)$',text[:i])
            next_word=re.match(r'\s+([^\W\d_]+)',text[i+1:])
            abbreviation=bool(word and next_word and (
                word.group().casefold() in TITLE_ABBREVIATIONS or
                len(word.group())==1 and word.group().isupper() and next_word.group(1)[:1].isupper()))
        if depth==0 and (c=='\n' or c in '.!?' and following.isspace() and not abbreviation):
            unit=text[start:i+1].strip();start=i+1
            if unit:out.append(unit)
    if text[start:].strip():out.append(text[start:].strip())
    return out


def owned_source_units(words):
    """Reuse prose boundaries while keeping the exact supplied source tokens.

    A discontinuous quoted operand remains one token stream; its explicit
    attribution owns the omitted spans, which are never retokenized as content.
    """
    from .decoding_trace import SourceToken
    if not words or not all(isinstance(w,SourceToken) and w.source==words[0].source for w in words):return (words,)
    source=words[0].source
    if any(a.end<b.start and source[a.end:b.start].strip() for a,b in zip(words,words[1:])):return (words,)
    origin=words[0].start;raw=source[origin:words[-1].end];cursor=0;parts=[]
    for unit in split_units(raw):
        start=raw.index(unit,cursor);end=start+len(unit);cursor=end
        tokens=[w for w in words if origin+start<=w.start and w.end<=origin+end]
        while tokens and tokens[-1] in {'.','?','!'}:tokens=tokens[:-1]
        if tokens:parts.append(tokens)
    return tuple(parts) or (words,)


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


def established_question_name(world,label):
    """Positive participant/name evidence can override a grammatical marker."""
    return (label in getattr(world,'chat_participants',{}) or bool(world.designations(label))
            or any(entity.label==label and not entity.provisional and world.reference_visible(ref)
                   for ref,entity in world.entities.items()))


def source_question_boundary(g,words,text):
    """Keep source interrogatives nonasserting before declarative recovery.

    A rhetorical or unanswered source question supplies neither a new
    individual named after its WH marker nor an assertion of its inner
    predicate. Its exact span remains an owned open speech act. Explicit
    enrolled participants and positive designations can still use the same
    spelling as a name.
    """
    from .language import QUESTION_WORDS,BE,HAVE,AUX,PRONOUN,FUNCTION_WORDS
    if len(words)<2:return None
    low=[str(word).lower() for word in words]
    if low[0] not in QUESTION_WORDS:return None
    w=g.w
    if established_question_name(w,low[0]):return None
    finite=BE|HAVE|AUX|set(w.seed['modal_forms'])
    boundary=next((i for i in range(1,min(len(words),7)) if low[i] in finite),None)
    if boundary is None:return None
    # WH + a short nominal selector can precede inversion ("which tool
    # could ..."). A finite or pronominal clause inside that selector is a
    # different construction and retains its ordinary unresolved handling.
    prefix=low[1:boundary]
    if (prefix and (low[0] not in {'what','which','whose','how'}
                    or any(not word.replace('-','').isalpha() or word in PRONOUN|FUNCTION_WORDS
                           or word in w.forms and word not in w.seed['kinds'] for word in prefix))):
        return None
    content=open_attachment(None,words,'source_question_open',marker=Ref(low[0],'question_word'))
    # Reuse the native nonasserting operator used for explicitly punctuated
    # source questions. The rhetorical intent and inner query remain open.
    return Form('question',(content,))


def owned_nominal_hole(g,words,expected='entity'):
    """Retain an already delimited nominal in an entity-valued slot.

    An open proposition cannot be a collection member merely because both
    use Atom. The expected type and candidate head remain obligations; the
    complete original span stays attached, including unknown modifiers.
    """
    from .language import ARTICLE,FUNCTION_WORDS,BE,HAVE,AUX,PRONOUN
    low=[str(word).lower() for word in words]
    bare=low[1:] if low and low[0] in ARTICLE else low
    if not bare:raise Gap('owned_nominal_empty')
    markers=g.open_markers()|{'of','during','in','on','at','for','with','from','to'}
    boundary=next((i for i,word in enumerate(bare) if i and word in markers),len(bare))
    candidates=[word for word in bare[:boundary] if word.replace('-','').isalpha()
                and word not in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN]
    if not candidates:raise Gap('owned_nominal_head_open')
    fields=dict(open_attachment(None,words,'owned_nominal').roles);fields.pop('reason')
    return atom('unresolved_nominal',**fields,identity=Ref(' '.join(bare),'kind'),
                head=Ref(g.nominal_head(candidates[-1]),'kind'),expected=Ref(expected,'kind'),conceptual=True)


def numeric_identifier_operand(g,words,text):
    """Compose a known nominal head and an owned numeric identifier value.

    The number is exact numeric data, not an entity, witness, cardinal or part
    of the head's kind spelling. The relationship between that head and value
    remains an explicit open restriction; no naming or identifier fact is
    admitted by this descriptive constructor.
    """
    from .language import ARTICLE
    from .quantities import exact_number
    if (not getattr(g.w,'active_reading',False) or g.w.chronological
            or not words or len(words)>16):return None
    low=[w.lower() for w in words]
    body=words[1:] if low[0] in ARTICLE else words
    if len(body)<2:return None
    try:value=exact_number(body[-1])
    except ValueError:return None
    if value is None:return None
    try:head=g.kind(body[:-1])
    except Gap:return None
    reference=Ref(head,'kind')
    if not (head in g.w.seed['kinds'] or head in g.w.learned_kinds
            or reference in g.w.kind_edges()):return None
    value=int(value) if value.denominator==1 else value
    content=open_attachment(reference,body,'nominal_identifier_open',
                            role=Ref('identifier','kind'),value=Number(value))
    return atom('restricted',subject=reference,content=content)


def owned_relation_candidates(world,subject,marker,operand,*,bearer=None):
    """Compatible native structures for one already owned open attachment.

    This constructor supplies hypotheses, never marker equivalences or facts.
    The caller must keep each result under the exact source attachment guard.
    A known head may retrieve an existing binary nominal contract while an
    incomplete child remains an explicit role obligation in that contract.
    """
    from .grounding import constraints
    from .relational import contract,result_evidence,kind_evidence,head_relations,bind
    from .reasoning import semantic_key
    def fits(value,expected):
        spec=contract(world,value)
        return (result_evidence(world,spec,dict(value.roles),expected,world.step)[0]
                if spec else kind_evidence(world,value,expected,world.step)[0])
    candidates=[]
    if marker=='of':
        if isinstance(subject,Ref):
            for relation in head_relations(world,subject):
                try:candidates.append(bind(world,subject,operand,relation=relation))
                except Gap:pass
        for spec in world.seed.get('nominal_binary_relations',()):
            if (spec.get('surface')=='compound' and fits(subject,spec['head_kind']) is True
                    and fits(operand,spec['complement_kind']) is not False):
                candidates.append(atom(spec['relation'],**{
                    spec['head_role']:subject,spec['complement_role']:operand}))
    elif marker in {'in','on','at'}:
        candidates.append(atom('located',subject=subject,location=operand,relation=Ref(marker,'spatial')))
    else:
        # The marker and both operands are already owned. Use the same
        # native spatial constructor as a complete locative clause; unknown
        # markers still receive no invented relation or equivalence.
        from .spatial_frontier import spatial_surfaces,spatial_operand_relation,retain_spatial_binding
        spec=spatial_surfaces(world).get(marker)
        if spec is not None:
            candidate=spatial_operand_relation(world,subject,operand,spec)
            if candidate is not None:
                candidates.append(candidate)
                retain_spatial_binding(world,marker)
    kept={}
    for candidate in candidates:
        if bearer is not None:
            # The head licenses the contract; the copular matrix owns the
            # actual participant. Keep that distinction on every replay.
            role=world.seed['relations'].get(candidate.predicate,{}).get('returns_from')
            fields=dict(candidate.roles)
            if not role or fields.get(role)!=subject:continue
            candidate=atom(candidate.predicate,**{**fields,role:bearer})
        if constraints(world,candidate):kept[semantic_key(candidate)]=candidate
    return tuple(kept.values())


def owned_attachment_candidates(world,fragment):
    fields=dict(fragment.roles)
    head=fields.get('head');owner=fields.get('subject')
    return owned_relation_candidates(world,head if head is not None else owner,
        fields.get('marker'),fields.get('operand'),bearer=owner if head is not None else None)


def recursive_owned_operand(g, words, text, expected='entity', *, limit=24):
    """Refine a bounded nominal role without flattening its native head.

    Used only at an already owned descriptive operand or explicit matrix
    subject boundary after ordinary decoding fails.  The same native nominal
    decoder composes smaller spans.  A known head contract binds its child;
    other markers retain a local relationship obligation, not an invented
    assertion.  Candidate locations stay inside that obligation because the
    source has not established their controller.  No witness is created.
    """
    from .language import ARTICLE, BE, HAVE, AUX, PRONOUN
    from .grounding import blocking_gap, constraints, conceptual_operand
    from .relational import bind, head_relations
    from .decoding_trace import unowned_quotation
    from .reasoning import free_vars
    w=g.w
    if (not getattr(w,'active_reading',False) or w.chronological or not 3<=len(words)<=64
            or unowned_quotation(words)):
        raise Gap('recursive_owned_nominal_unavailable')
    # These are nominal separators already exposed by the adapter.  A
    # connector before an explicit determiner may be retained as unknown,
    # never assigned a native spatial or material sense by spelling alone.
    markers=(g.open_markers()|set(w.seed.get('nominal_participant_markers',{}))|
             {s for s in (*w.seed.get('spatial_relation_surfaces',{}),*w.seed.get('topology_surfaces',{})) if ' ' not in s}|{'of','in','on','at'})
    markers-={'to','into','toward','towards','away-from','via'}
    forbidden=BE|HAVE|AUX|PRONOUN|{'if','unless','when','while','because','before','after','not','never','but',';',':','?', '!', '(',')','[',']','"','which','who','that','or','every','each','all','no','some','any'}|set(w.seed['modal_forms'])
    original=w.fork();trial=original.fork();gg=type(g)(trial)
    low=[v.lower() for v in words]
    if set(low)&forbidden:raise Gap('recursive_owned_nominal_scope')
    # Do not accommodate a new individual or discard an already known one.
    # All child construction stays in the existing descriptive native context.
    work=[0]
    def decode_span(tokens,depth):
        work[0]+=1
        if depth>6 or work[0]>limit:raise Gap('recursive_owned_nominal_budget',{'resolution_status':'exhausted'})
        if not tokens:raise Gap('recursive_owned_nominal_empty')
        ls=[v.lower() for v in tokens];a=1 if ls[0] in ARTICLE else 0
        snapshot=trial.fork()
        label=' '.join(ls[a:])
        if trial.candidates(label):raise Gap('recursive_owned_nominal_individual_scope',{'resolution_status':'ambiguous'})
        # Keep a count in the existing measured-group contract, not in an
        # opaque concept label.  No count observation or witness is produced.
        count=gg.number(ls[a]) if len(ls)>a+1 else None
        if count is not None:
            if count<=0 or getattr(count,'denominator',1)!=1:raise Gap('recursive_nominal_count_open')
            group=decode_span(tokens[a+1:],depth+1)
            return atom('measured_group',group=group,count=Number(count))
        # A lexical compound with an unknown modifier is not an owned
        # property expression merely because its last word names a scalar.
        # Preserve its existing nominal obligation unless the proposed
        # possessor has independent category/identity evidence.
        if len(ls[a:])>=2 and not set(ls[a:])&(markers|{'and'}):
            from .nominals import shape,pending
            from .concepts import attestation
            try:kind=gg.kind(tokens,allow_label=True)
            except Gap:kind=None
            sh=shape(trial.seed,kind) if kind else None
            if (sh and not sh['licensed'] and 'property dimension' in trial.ancestors(sh['head'])):
                modifier=' '.join(sh['modifiers']);ref=Ref(modifier,'kind')
                if modifier not in trial.seed['kinds'] and ref not in trial.kind_edges() and not attestation(trial,ref):
                    value=pending(trial,kind,tokens)
                    if value is not None:return value
        # If the parent had to recover a nested attachment, keep its exact
        # ownership unresolved instead of treating a local nominal decode as
        # evidence that the larger attachment was uniquely determined.
        if any(v in markers for v in ls[a+1:-1]):
            try:return compose_span(tokens,depth)
            except Gap as exc:
                trial.__dict__.update(snapshot.__dict__)
                if blocking_gap(exc):raise
        try:
            value=gg.np(tokens,text,concept=True,as_kind=not trial.candidates(label),allow_new=False)
            if free_vars(value) or not conceptual_operand(trial,value) or not constraints(trial,value):raise Gap('recursive_owned_nominal_not_concept')
            return value
        except Gap as exc:
            trial.__dict__.update(snapshot.__dict__)
            if blocking_gap(exc):raise
        # A single explicit noun boundary is already supported by the native
        # label constructor.  A compound may remain the existing pending term.
        if (len(ls[a:])<=4 and all(v.replace('-','').isalpha() for v in ls[a:])
                and not set(ls[a:])&(markers|forbidden|ARTICLE|{'and'}|set(trial.forms))):
            if a and gg.owned_nominal_boundary(tokens):return gg.retain_owned_subject(tokens)
            # Unknown simple nouns remain native kind handles; an unknown
            # compound is not invented as a closed lexical sense here.
            if len(ls[a:])==1:return Ref(ls[a],'kind')
        return compose_span(tokens,depth)
    def compose_span(tokens,depth):
        work[0]+=1
        if depth>6 or work[0]>limit:raise Gap('recursive_owned_nominal_budget',{'resolution_status':'exhausted'})
        ls=[v.lower() for v in tokens];a=1 if ls[0] in ARTICLE else 0
        cuts=[i for i in range(a+1,len(ls)-1) if ls[i] in markers]
        # Unknown connector is a gap only, not a new grammar rule. Require
        # an independently delimited left noun and right determiner phrase.
        if not cuts:
            possible=[j-1 for j in range(a+2,min(len(ls)-1,a+10))
                      if ls[j] in ARTICLE and ls[j-1].isalpha() and ls[j-1] not in forbidden|ARTICLE|{'and'}]
            if len(possible)==1:cuts=possible
        if not cuts:raise Gap('recursive_owned_nominal_boundary')
        i=cuts[0];marker=ls[i]
        # Never turn a recognized finite action into a nominal attachment.
        if marker in trial.forms and marker not in markers:raise Gap('recursive_owned_nominal_finite')
        if any(v in trial.forms and v not in trial.seed['kinds'] for v in ls[a:i]):raise Gap('recursive_owned_nominal_finite')
        head=decode_span(tokens[:i],depth+1)
        child=decode_span(tokens[i+1:],depth+1)
        if marker=='of' and isinstance(head,Ref):
            choices=head_relations(trial,head)
            if len(choices)==1:
                try:
                    result=bind(trial,head,child,relation=choices[0])
                    if constraints(trial,result):return result
                except Gap:pass
        # The relationship's source-owned operands are connected even if the
        # sense or attachment is open.  Preserve the native head, not a flat
        # compound whose classification could erase the child later.
        fields={'operand':child,'marker':marker}
        candidates=owned_relation_candidates(trial,head,marker,child)
        if len(candidates)==1:fields['candidate']=candidates[0]
        elif candidates:fields['candidates']=Form('or',candidates)
        return atom('restricted',subject=head,content=open_attachment(head,tokens[i:],
                    'recursive_nominal_attachment_open',**fields))
    value=compose_span(words,0)
    if (free_vars(value) or not conceptual_operand(trial,value) or not constraints(trial,value)
            or trial.compatibility(value,expected) is False or trial.entities!=original.entities
            or trial.claims!=original.claims or trial.history!=original.history or trial.events!=original.events):
        raise Gap('recursive_owned_nominal_incompatible')
    w.__dict__.update(trial.__dict__)
    return value


def retain_owned_operand(g, words, text, expected, failure, *, limit=32):
    """Keep a native marked role's incomplete nominal without flattening it.

    Called only after the existing operand decoder fails in an already owned
    conceptual frame argument. A recognized head and its explicit native
    marker provide a boundary, not proof of the attachment's relation. Child
    spans are decoded by the same native nominal algebra on isolated worlds.
    Their contents stay inside the open operand; they are not independent
    facts or resolved attachment owners. Unknown words remain exact spans.
    """
    from .language import ARTICLE, BE, HAVE, AUX, PRONOUN
    from .grounding import blocking_gap, constraints
    from .decoding_trace import unowned_quotation
    from .relational import contract, kind_evidence
    from .reasoning import free_vars
    if (blocking_gap(failure) or not 3<=len(words)<=64
            or not all(hasattr(w,'start') and hasattr(w,'end') for w in words) or unowned_quotation(words)):
        raise failure
    low=[str(w).casefold() for w in words]
    # The head must be independently licensed and immediately followed by
    # a native argument address. No inferred head from unknown modifiers.
    markers=g.open_markers()|set(g.w.seed.get('nominal_participant_markers',{}))
    start=1 if low[0] in ARTICLE else 0
    cuts=[i for i in range(start+1,min(len(words)-1,start+5)) if low[i] in markers]
    if not cuts:raise failure
    cut=cuts[0]
    active=getattr(g.w,'active_reading',False)
    if active:
        try:return recursive_owned_operand(g,words,text,expected,limit=limit)
        except Gap as exc:
            if blocking_gap(exc):raise
    try:head=Ref(g.kind(words[:cut]),'kind')
    except Gap:raise failure
    def open_label(tokens,ref):
        bare=tokens[1:] if tokens and tokens[0].lower() in ARTICLE else tokens
        return (active and isinstance(ref,Ref) and ref.sort=='kind' and len(bare)==1
                and re.fullmatch(r'[^\W\d_]+(?:-[^\W\d_]+)*',bare[0])
                and bare[0].lower() not in ARTICLE|BE|HAVE|AUX|PRONOUN|markers|RELATIVE|{'not','no','and','or','some','any','every','all'}
                and bare[0].lower() not in g.w.forms and bare[0].lower() not in g.w.seed['modal_forms'])
    state=kind_evidence(g.w,head,'entity',g.w.step)[0]
    if (state is not True and not (state is None and open_label(words[:cut],head))
            or g.w.compatibility(head,expected) is False):raise failure
    # Traverse existing source boundaries and reuse the native decoder. The
    # outer frame and head remain useful even when none of the child spans
    # can be decoded. Never assemble independent spans into a guessed claim.
    tail=words[cut:];children=[];checks=0;exhausted=False
    structural=markers|RELATIVE|{',','and','or'}
    starts=[j for j in range(cut+1,len(words)) if j==cut+1 or low[j] in ARTICLE
            or low[j-1] in structural]
    for a in starts:
        # Do not let a local nominal trial decide an enclosing relative or
        # finite predicate attachment. The parent hole still owns that text.
        stop=next((j for j in range(a+1,len(words)) if low[j] in RELATIVE|{',',';'}),len(words))
        for b in range(min(stop,a+8),a,-1):
            if checks>=limit:exhausted=True;break
            if low[b-1] in structural|ARTICLE|BE|HAVE|AUX|PRONOUN:continue
            checks+=1
            trial=g.w.fork();trial.operand_activation=False;gg=type(g)(trial)
            try:
                value=gg.np(words[a:b],text,concept=True,as_kind=True,allow_new=False)
                if (free_vars(value) or not constraints(trial,value) or trial.entities!=g.w.entities
                        or trial.claims!=g.w.claims or trial.events!=g.w.events or trial.history!=g.w.history):continue
                if not (contract(trial,value) or isinstance(value,Ref) and (kind_evidence(trial,value,'entity',trial.step)[0] is True
                        or open_label(words[a:b],value) and (b==len(words) or low[b] in structural))):continue
                # Store only meaning candidates, not a proposition that the
                # outer head has this role. Preserve exact source spans.
                children.append(open_attachment(head,words[a:b],'owned_operand_candidate',operand=value))
                break
            except (Gap,ValueError,TypeError,KeyError):continue
        if exhausted:break
    detail={'reason':'native_role_operand_open:'+str(failure)}
    # A single scoped hole owns the whole unresolved attachment including all
    # child candidates. It is not a conjunction of asserted relations.
    hole=open_attachment(head,tail,detail['reason'],
                         **({'candidates':children[0] if len(children)==1 else Form('and',tuple(children))} if children else {}),
                         **({'exploration':'incomplete'} if exhausted else {}))
    return atom('restricted',subject=head,content=hole)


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
            if (core is None and getattr(g.w,'active_reading',False) and len(groups)==1
                    and marker=='with' and isinstance(owner,Ref) and owner.sort=='kind'
                    and g.owned_nominal_boundary([words[0],*part])):
                # An explicit category label in an owned positive nominal
                # role is usable before its intrinsic composition is known.
                # Retain the complete label, never its guessed head. The
                # WITH complement is a separate, still-open restriction.
                from .nominals import shape
                label=' '.join(w.lower() for w in part)
                spec=shape(g.w.seed,label)
                blocked=set(g.w.seed.get('non_head_modifiers',()))|{'not','never','maybe','possibly','probably','really','very','only'}
                if not any(w.lower() in blocked or w.lower().startswith(('non-','pseudo-')) for w in part) and not (spec and spec['blocked']):
                    core=(Ref(label,'kind'),True)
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




def coordinated_possession(g, owner, words, text):
    """Preserve the native possession/count roles of independently marked parts.

    An indefinite part introduces a binder, not a witness or an exact count.
    A numeric part binds its own count and operand; never count the guessed
    head of a compound. Failed child operands stay local to their own role.
    """
    from .grounding import constraints,blocking_gap,conceptual_operand
    from .reasoning import free_vars
    if not getattr(g.w,'active_reading',False) or g.w.chronological or not (
            isinstance(owner,Var) or conceptual_operand(g.w,owner)):return None
    if any(getattr(g.w,k,False) for k in ('functional_scope','instructional_scope','inquiry_scope','conditional_participants')):return None
    low=[w.lower() for w in words]
    if not words or 'and' not in low or any(w in {'or','not','no','if','unless','without','but',';','"'} for w in low):return None
    cuts=[i for i,w in enumerate(low) if w in {'and',','}]
    if len(cuts)>12:return None
    spans=[];start=0
    for end in cuts+[len(words)]:
        if end>start:spans.append(words[start:end])
        elif end==len(words) or not (low[end]=='and' and end and low[end-1]==','):return None
        start=end+1
    if not 2<=len(spans)<=8:return None
    shared=spans[0][0] if spans[0][0].lower() in {'a','an'} else None
    parts=[]
    for span in spans:
        if shared is not None and span[0].lower() not in {'a','an','the'} and g.number(span[0].lower()) is None:
            span=[shared,*span]
        if len(span)<2:return None
        marker=span[0].lower();amount=None if marker in {'a','an'} else g.number(marker)
        if marker not in {'a','an'} and (amount is None or amount<0 or getattr(amount,'denominator',1)!=1):return None
        parts.append((span,amount))
    nodes=[];retained=0;open_parts=False
    for i,(span,amount) in enumerate(parts):
        trial=g.w.fork();gg=type(g)(trial)
        try:
            operand=gg.np(span if amount is None else span[1:],text,concept=True,as_kind=True,allow_new=False,allow_label=True)
            if free_vars(operand) or trial.entities!=g.w.entities or trial.claims!=g.w.claims:raise Gap('possession_scope_unresolved')
            if amount is None:
                part=Var('@possessed_part:'+str(i),'entity')
                node=Form('exists',(atom('has',subject=owner,object=part),),part,operand)
            elif isinstance(operand,Ref) and operand.sort=='kind':
                node=atom('count',subject=owner,object=operand,count=Number(amount))
            else:
                node=open_attachment(owner,span,'nominal_relation_open:count_domain',operand=operand,value=Number(amount))
            if not constraints(trial,node):raise Gap('possession_roles_unresolved')
            retained+=1
        except Gap as exc:
            if blocking_gap(exc):raise
            open_parts=True
            node=open_attachment(owner,span,'nominal_relation_open:'+str(exc),**({'value':Number(amount)} if amount is not None else {}))
        nodes.append(node)
    if not retained:return None
    # Opaque child labels are still hypotheses. Preserve the precise role
    # and binder but do not admit a newly guessed domain or witness.
    if open_parts:
        nodes.append(open_attachment(owner,words,'nominal_relation_open:part_domain_composition'))
        return open_attachment(owner,words,'native_nominal_preference',content=Form('and',tuple(nodes)))
    return Form('and',tuple(nodes))

def typed_example_operand(g, words):
    """Compose an explicitly typed illustration list as a native operand.

    Only a named type domain licenses taxonomic interpretation. A normal
    illustrated collection, alternative, hypothetical label or bare example
    does not. No surrounding action or location is inferred from this list.
    """
    low=[w.lower() for w in words]
    marks=[i for i in range(1,len(low)-2) if low[i:i+2]==['such','as']]
    if len(marks)!=1:return None
    i=marks[0];base=words[:i];bl=low[:i]
    if bl[-1] in {'types','kinds','sorts'}:category=explicit_category(g,base[:-1])
    elif bl[:2] in (['types','of'],['kinds','of'],['sorts','of']):category=explicit_category(g,base[2:])
    else:return None
    if category is None:return None
    chunks=[];start=i+2
    for j in [k for k in range(start,len(low)) if low[k] in {',','and'}]+[len(low)]:
        if j>start:chunks.append(words[start:j])
        elif j==len(low) or low[j]!='and' or low[j-1]!=',':return None
        start=j+1
    if not 1<=len(chunks)<=8:return None
    members=[]
    for chunk in chunks:
        if not chunk or any(w[:1].isupper() for w in chunk):return None
        member=explicit_category(g,chunk)
        if member is None or member==category or g.w.candidates(member.name):return None
        members.append(member)
    if len(set(members))!=len(members):return None
    examples=tuple(atom('illustration',subject=m) for m in members)
    return atom('illustrated',subject=atom('subtypes_of',subject=category),
                examples=examples[0] if len(examples)==1 else Form('and',examples))


def typed_example_projection(g, operand):
    """The type domain and its explicitly named members converge on ISA.

    Consume the native operand, not the original words. The caller retains
    the operand and source scope; ordinary examples do not imply subtype.
    """
    from .relational import classify
    from .grounding import constraints
    if not isinstance(operand,Atom) or operand.predicate!='illustrated':return ()
    roles=dict(operand.roles);domain=roles.get('subject');examples=roles.get('examples')
    if not isinstance(domain,Atom) or domain.predicate!='subtypes_of':return ()
    category=dict(domain.roles).get('subject')
    if not isinstance(category,Ref) or category.sort!='kind':return ()
    children=examples.args if isinstance(examples,Form) and examples.op=='and' else (examples,)
    if not all(isinstance(n,Atom) and n.predicate=='illustration' for n in children):return ()
    members=[dict(n.roles).get('subject') for n in children]
    if not all(isinstance(m,Ref) and m.sort=='kind' for m in members):return ()
    edges=tuple(classify(g.w,m,category) for m in members)
    return edges if all(constraints(g.w,n) for n in edges) else ()


def activate_owned_example_operand(g, owner, words, text):
    """Retain a locally complete nominal under an open locative predicate.

    Use a bounded positive copular/locative envelope. Do not descend through
    negation, modalities, attribution, conditionals, alternative or uncertain
    scope. This is a revisable reading, never a recovered whole action.
    """
    if g.w.chronological or not getattr(g.w,'active_reading',False) or any(
            getattr(g.w,k,False) for k in ('functional_scope','instructional_scope','inquiry_scope','conditional_participants')):return None
    try:plain,annotations=groups(words)
    except Gap:return None
    from .language import BE,HAVE,AUX,PRONOUN
    low=[w.lower() for w in plain]
    blocked={'not','never','no','or','if','unless','because','while','when','before','after','but','although','though',';','?','"','to','allegedly','supposedly','hypothetical','imaginary','possible','perhaps','maybe','reportedly'}|set(g.w.seed['modal_forms'])
    if not low or low[0] not in BE or any(w in blocked for w in low):return None
    # Local nominal position begins after an explicit spatial marker. End it
    # at a coordinated finite predicate, not at an arbitrary comma in a list.
    candidates=[]
    for start in range(2,len(low)-4):
        if low[start-1] not in {'in','on','among','within'}:continue
        # The outer frame must be a known entity-valued relation, not an
        # unrecognized predicate, attribution, attitude, or modal operator.
        frame=g.w.seed['frames'].get(g.w.forms.get(low[start-2]),{})
        if not frame or 'entity' not in frame.get('roles',{}).values() or 'meaning' in frame.get('roles',{}).values():continue
        if any(w in BE|HAVE|AUX or w in g.w.forms for w in low[1:start-2]):continue
        cuts=[i for i in range(start+1,len(low)-1) if low[i]=='and' and low[i+1] in BE|HAVE|AUX]
        end=cuts[0] if cuts else len(low)
        if plain[end-1:end]==[',']:end-=1
        operand=typed_example_operand(g,plain[start:end])
        if operand is None:continue
        edges=typed_example_projection(g,operand)
        if edges:candidates.append((start,end,operand,edges))
    if len(candidates)!=1:return None
    start,end,operand,edges=candidates[0]
    # Keep the entire surrounding unresolved clause with its original roles.
    # The local native operand is independently available only in this
    # preferred descriptive reading; no source claim is admitted.
    fragment=open_attachment(owner,plain[start:end],'typed_example_operand_open',operand=operand)
    content=Form('and',(*edges,fragment))
    return open_attachment(owner,plain[start:end],'native_nominal_preference',content=content)


def selected_subtype(g, domain, member, words):
    """A supplemental ranked member of a named subtype domain is a type.

    Keep the original plural spelling and ranking open. Regular inflection
    proposes a conceptual spelling in the preferred native view only.
    """
    low=[w.lower() for w in words]
    if low[:4] not in (['the','most','common','being'],['the','least','common','being']):return None
    if isinstance(domain,Atom) and domain.predicate=='described_group':domain=dict(domain.roles).get('kind')
    if not isinstance(domain,Atom) or domain.predicate!='subtypes_of':return None
    category=dict(domain.roles).get('subject')
    if not all(isinstance(v,Ref) and v.sort=='kind' for v in (category,member)):return None
    if any(w[:1].isupper() for w in words[4:]):return None
    blocked=set(g.w.seed.get('non_head_modifiers',()))|{'hypothetical','imaginary','supposed','imagined','fictional','alleged'}
    if any(w in blocked or w.startswith(('non-','pseudo-')) for w in low[4:]):return None
    def singular(ref):
        parts=ref.name.split();head=g.singular(parts[-1]);return Ref(' '.join((*parts[:-1],head)),'kind')
    a,b=singular(member),singular(category)
    if a==b:return None
    from .relational import classify
    from .grounding import constraints
    node=classify(g.w,a,b)
    if not constraints(g.w,node):return None
    return open_attachment(member,words,'native_nominal_preference',content=node,obligation='ranked_type_membership',operand=domain)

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
def modal_content_question(world,query):
    """Select a fixed native role while retaining its source modal envelope.

    The ordinary question decoder supplies the frame and explicit roles.
    The existing situation graph supplies fixed roles inside one exact modal
    context. Bound witnesses are never answer values, and every joined role
    retains the complete source envelope through the normal native reasoner.
    """
    if not getattr(world,'active_reading',False) or world.chronological:return None
    from .model import Atom,Form,Var,atom
    if isinstance(query,Atom) and query.predicate=='modal_unspecified':
        fields=dict(query.roles);frame=fields.get('content')
        context=atom(query.predicate,**{**fields,'content':Var('@modal_content','meaning')})
    else:return None
    if (not isinstance(frame,Atom) or frame.predicate not in world.seed['frames']
            or not any(isinstance(value,Var) and value.name=='answer' for _,value in frame.roles)):
        return None
    identifier=Var('@modal_situation','any');mode=Var('@modal_mode','text')
    rows=[atom('situation_frame',id=identifier,frame=Ref(frame.predicate,'action'),mode=mode)]
    rows.extend(atom('situation_role',id=identifier,role=role,value=value)
                for role,value in frame.roles
                if not isinstance(value,Var) or value.name!='@missing:'+role)
    return Form('and',tuple(atom('described_part',content=row,context=context) for row in rows))


def candidate_classification(g,words,text,*,selector_only=False):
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
    if not words:return None
    if (selector_only and getattr(g.w,'active_reading',False) and words[0].lower()=='the'):
        from .contextual_composition import comparative_selector,compose_context
        if len(words)>4 and comparative_selector(g.w.seed,words[1].lower()) is not None:
            candidates,detail=compose_context(g.w,text,(),(),{},native_unification=True)
            if len(candidates)==1 and detail.get('status')=='contextual_ranked_type':
                candidate=candidates[0];owner=candidate.anchors[0]
                if not g.w.candidates(owner.name):
                    root=open_attachment(owner,words,'native_nominal_preference',content=candidate.node,
                                         obligation='ranked_type_selection')
                    g.w.focus=owner;g.w.remember_discourse(root,focus=owner)
                    return root,False
    # Both orientations of the explicit type relation share the native
    # classifier. The category can precede its member in a copular nominal
    # selector. Keep the rank/attachment unresolved; do not infer a head,
    # exemplar, superlative truth, actual individual or new lexical sense.
    if getattr(g.w,'active_reading',False) and words[0].lower() in {'the','a','an'}:
        try:plain,annotations=groups(words)
        except Gap:return None
        low=[w.lower() for w in plain]
        selectors=[i for i in range(1,min(5,len(low)-1)) if low[i] in {'type','kind','sort'} and low[i+1]=='of']
        cuts=[i for i,w in enumerate(low) if w=='is']
        if len(selectors)==len(cuts)==1:
            i,cut=selectors[0],cuts[0];rank=low[1:i]
            # Only category selection, not privative, modal or negative
            # modifiers. Other ranking semantics remain an open obligation.
            if i+2<cut<len(low)-1 and rank in ([],['most','common'],['least','common']):
                domain=plain[i+2:cut];member=plain[cut+1:]
                markers=[j for j,w in enumerate(domain) if w.lower() in {'in','for'}]
                restriction=domain[markers[0]:] if len(markers)==1 else []
                if restriction:domain=domain[:markers[0]]
                def handle(tokens):
                    if not tokens:return None
                    bare=tokens[1:] if tokens[0].lower() in ARTICLE else tokens
                    lows=[w.lower() for w in bare]
                    blocked=set(g.w.seed.get('non_head_modifiers',()))|set(g.w.seed.get('modal_forms',()))|{'never','maybe','possibly','perhaps','hypothetical','supposed','imagined','only'}
                    if (not bare or len(bare)>7 or any(w in blocked or w.startswith(('non-','pseudo-')) for w in lows)
                            or not g.owned_nominal_boundary(['a',*bare]) or any(w.lower() in g.w.forms for w in bare)
                            or lows[-1] in g.w.seed['properties'] or lows[-1] in g.w.seed['nominal_modifiers']):return None
                    try:label=g.kind(tokens,allow_label=True)
                    except Gap as exc:
                        if str(exc)!='nominal_budget':return None
                        label=' '.join(lows)  # explicit bounded label, not a head inference
                    if g.w.candidates(label):return None
                    return Ref(label,'kind')
                if (len(markers)<=1 and not any(w in {'not','never','if','unless','because','while','when','before','after','but','although','though','or',';','?','"'} for w in low)
                        and (not restriction or handle(restriction[1:]) is not None)
                        and all(j>cut and inner and len(inner)==1 and inner[0].isupper() for j,inner in annotations)):
                    category,owner=handle(domain),handle(member)
                    # A bare proper name is not evidence of a generic type.
                    marked=member[0].lower() in {'a','an','the'}
                    if category is not None and owner is not None and category!=owner and (marked or not any(w[:1].isupper() for w in member)):
                        node=classify(g.w,owner,category)
                        from .grounding import constraints
                        if constraints(g.w,node):
                            gaps=[open_attachment(owner,plain[:cut],'category_selector_open',operand=category)]
                            for boundary,inner in annotations:
                                # The label may annotate a constituent of the
                                # owned nominal, not the whole category. Keep
                                # exact text identity; do not infer synonymy,
                                # type or an instance from an initialism.
                                designation=nominal_initialism(g, owner, member,
                                    boundary-cut-1, inner)
                                gaps.append(designation if designation is not None else
                                    open_attachment(owner,inner,'nominal_annotation_open',operand=owner))
                            content=Form('and',(node,*gaps))
                            root=open_attachment(owner,words,'native_nominal_preference',content=content)
                            g.w.focus=owner;g.w.remember_discourse(root,focus=owner)
                            return root,False
    if selector_only:return None
    if words[0].lower() not in {'a','an'}:return None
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


def nominal_initialism(g, owner, tokens, boundary, inner):
    """An exact label attached at a constituent boundary of an owned kind.

    This is naming evidence only. The full nominal must match its retained
    owner; a matched initialism can denote its immediately preceding prefix
    without requiring the unknown prefix to be a registered taxonomy node.
    Reuse supplement's existing designation contract and initialism check.
    """
    if (not isinstance(owner,Ref) or owner.sort!='kind' or len(inner)!=1
            or not 2<=len(inner[0])<=12 or not inner[0].isalpha()
            or not inner[0].isupper() or not 0<boundary<=len(tokens)):
        return None
    from .language import ARTICLE,FUNCTION_WORDS,BE,HAVE,AUX,PRONOUN
    start=int(tokens[0].lower() in ARTICLE)
    bare=[v.lower() for v in tokens[start:]]
    width=boundary-start
    if not 2<=width<=7 or ' '.join(bare)!=owner.name:return None
    if any(not v.isalpha() or v in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN
           or v in g.w.seed.get('non_head_modifiers',()) for v in bare):return None
    prefix=bare[:width]
    # No suffix search: multiple possible expansions must not be selected
    # by recency or by matching the desired query. The entire preceding
    # constituent must have the exact initials.
    if ''.join(v[0] for v in prefix)!=inner[0].lower():return None
    referent=Ref(' '.join(prefix),'kind')
    result,_=supplement(g.w,referent,inner,lambda *_: (_ for _ in ()).throw(Gap('initialism_scope')))
    return result if isinstance(result,Atom) and result.predicate=='designation' else None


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
                if parts and low[-len(parts):]==parts:matches.append((len(parts),2,owner))
        for role,r in a.roles:
            if not isinstance(r,Ref) or r.sort not in {'entity','kind'}:continue
            labels={r.name.casefold()} if r.sort=='kind' else {world.entities[r].label} if r in world.entities else set()
            for label in labels:
                parts=label.split()
                if parts and low[-len(parts):]==parts:
                    # A copular description denotes its subject here. The
                    # supplement does not describe every member of that class.
                    owner=dict(a.roles).get('subject') if a.predicate=='isa' and role=='kind' else r
                    if isinstance(owner,Ref):matches.append((len(parts),2 if a.predicate=='isa' and role=='kind' else 1,owner))
    if not matches:return None
    # An exact copular complement denotes its matrix subject. Incidental
    # copies of that class in open modifier roles are not rival controllers.
    best=max((n,priority) for n,priority,_ in matches)
    refs={r for n,priority,r in matches if (n,priority)==best}
    return next(iter(refs)) if len(refs)==1 else None

def naming_marker(low):
    """Explicit naming constructions; an adverb qualifies the designation."""
    markers=[(['also','known','as'],{}),(['known','as'],{}),(['also','called'],{}),
             (['called'],{}),(['often','called'],{'frequency':'often'}),
             (['commonly','called'],{'frequency':'commonly'}),(['sometimes','called'],{'frequency':'sometimes'}),
             (['colloquially','called'],{'usage':'colloquial'})]
    return next(((len(parts),meta) for parts,meta in markers if low[:len(parts)]==parts),None)


def designation_cuts(words, seed):
    """Find explicit naming predicates outside their quoted text operands."""
    low=[w.lower() for w in words];cuts=[];level=0;quote=None
    pairs={'"':'"','“':'”',"'":"'",'‘':'’'}
    for i,word in enumerate(words):
        if quote is not None:
            if word==quote:quote=None
            continue
        if word in pairs:quote=pairs[word];continue
        if word=='(':level+=1
        elif word==')':level-=1
        if not i or level or i+2>=len(words) or low[i] not in {'is','are','was','were','be'}:continue
        start=i+2 if low[i+1]=='not' else i+1
        marker=naming_marker(low[start:])
        if marker is None:continue
        predicate=i
        if low[i]=='be':
            predicate=i-2 if i>1 and low[i-1]=='not' else i-1
            if predicate<1 or low[predicate] not in seed.get('modal_forms',{}):continue
        cuts.append((i,start,marker,predicate))
    return cuts


def designation_labels(words):
    """Quoted material is a text label, never a decoded proposition.

    Keep ordinary unquoted label restrictions. A closed quoted segment can
    contain clause words or punctuation; only an outside OR separates labels.
    The immutable source retains the original delimiters and their positions.
    """
    if not words or len(words)>48:raise Gap('designation_label_unresolved')
    pairs={'"':'"','“':'”',"'":"'",'‘':'’'};closers=set(pairs.values())
    labels=[];current=[];quote=None;quoted=False
    for word in words:
        if quote is not None:
            if word==quote:quote=None
            elif word in pairs or word in closers:raise Gap('designation_quote_unresolved')
            else:current.append(str(word))
            continue
        if word in pairs:quote=pairs[word];quoted=True;continue
        if word in closers:raise Gap('designation_quote_unresolved')
        if word.lower()=='or':
            if not current:raise Gap('designation_label_unresolved')
            labels.append(' '.join(current));current=[];continue
        if not current and word.lower() in {'a','an','the'}:continue
        if word.lower() in {'and','not'} or not re.fullmatch(r'[^\W\d_]+(?:-[^\W\d_]+)*',word):
            raise Gap('designation_label_unresolved')
        current.append(str(word))
    if quote is not None:raise Gap('designation_quote_unresolved')
    if not current:raise Gap('designation_label_unresolved')
    labels.append(' '.join(current))
    return tuple(labels),quoted


def owned_designation_quotation(words, seed):
    """A naming predicate owns only its well-delimited quoted label."""
    from .decoding_trace import unowned_quotation
    cuts=designation_cuts(words,seed)
    if len(cuts)!=1:return False
    _,start,marker,_=cuts[0];boundary=start+marker[0]
    if unowned_quotation(words[:boundary]):return False
    try:_,quoted=designation_labels(words[boundary:])
    except Gap:return False
    return quoted


def naming_predicate(owner, words):
    """Construct the existing designation relation at a bound predicate."""
    marker=naming_marker([w.lower() for w in words])
    if marker is None:return None
    labels,_=designation_labels(words[marker[0]:])
    nodes=tuple(atom('designation',subject=owner,label=label,**marker[1]) for label in labels)
    return nodes[0] if len(nodes)==1 else Form('or',nodes)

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
    if (getattr(world,'active_reading',False) and not world.chronological
            and isinstance(owner,(Ref,Atom,Var))):
        from .language import BE,HAVE,AUX,Grounder
        from .grounding import constraints
        from .reasoning import free_vars
        # A delimited finite predicate inherits the exact adjacent owner.
        # A novel scalar predicate can expose native quantity operands while
        # its lexical sense remains open. Noun labels are not made into verbs.
        finite=low[0] in BE|HAVE|AUX|set(world.forms)|set(world.seed['modal_forms'])
        scalar=(len(words)>2 and low[0].isalpha() and low[0].endswith(('s','ed'))
                and low[0] not in world.seed['kinds'] and Grounder(world).quantity_argument_start(words[1:]))
        if finite or scalar:
            before=world.fork()
            try:
                node,occ=decode(words,owner)
                if (occ or world.entities!=before.entities or world.claims!=before.claims
                        or world.events!=before.events or world.history!=before.history
                        or free_vars(node)-({owner} if isinstance(owner,Var) else set())
                        or not constraints(world,node)):
                    raise Gap('parenthetical_predicate_scope')
                return node,False
            except Gap as exc:
                world.__dict__.update(before.__dict__)
                return partial(owner,words,'parenthetical:'+str(exc))
    return partial(owner,words,'parenthetical_content')

def restrictor(g,prefix,tail,text):
    """A subject-restrictive generic denotes a bound subpopulation, not the
    entire kind. Reuse the native safe Horn fragment for its consequences."""
    low=[w.lower() for w in prefix]
    active=getattr(g.w,'active_reading',False)
    if g.w.chronological or not low or low[0] not in {'a','an'} and not active:return None
    kind=g.kind(prefix)
    if low[0] not in {'a','an'}:
        # A bare independently known generic can own a restriction. A
        # definite/named individual is not silently converted to a domain.
        if (low[0] in {'the','this','that','these','those'}
                or kind not in g.w.seed['kinds'] and Ref(kind,'kind') not in g.w.kind_edges()
                or any(e.display and e.label==' '.join(low) for e in g.w.entities.values())):return None
    v=Var('@restricted','entity');results=[]
    finite={'is','are','has','have'}|set(g.w.forms)|set(g.w.seed['modal_forms'])
    for i in range(1,len(tail)-1):
        if tail[i].lower() not in finite:continue
        if any(x.lower() in g.w.seed['completed_forms'] and not g.w.seed['frames'][g.w.forms[x.lower()]].get('stative') for x in (tail[0],tail[i]) if x.lower() in g.w.forms):continue
        trial=g.w.fork();gg=type(g)(trial)
        try:
            if active:
                from .composition import compose,scoped_child
                def decode(tokens,owner):
                    return compose(gg,tokens,text,depth=1,anchor=owner) or (
                        gg.anchored(owner,tokens,text) if owner is not None else gg.clause(tokens,text))
                condition,occ=scoped_child(gg,
                    lambda tokens,owner:relative_child(gg,owner,tokens,text,decode),
                    tail[:i],v,'relative_restrictor',no_witness=True)
                if occ:condition=Form('past',(condition,))
            else:condition=gg.pred(v,tail[:i],text,scoped=True)
            body=gg.pred(v,tail[i:],text,scoped=True)
            if not active and any(a.predicate.startswith('unresolved_') for n in (condition,body) for a in atoms(n)):continue
            from .grounding import resolve
            domain=Form('and',(atom('isa',subject=v,kind=Ref(kind,'kind')),condition))
            n=resolve(trial,Form('forall',(body,),v,domain))
            if set(trial.entities)!=set(g.w.entities):continue
            results.append((n,trial))
        except Gap:continue
    from .reasoning import semantic_key
    if len({semantic_key(n) for n,_ in results})!=1:return None
    n,trial=results[0];trial.holes.clear()
    if active:return accept_bound_description(g,trial,n)
    g.w.__dict__.update(trial.__dict__);return n,False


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
    low=[w.lower() for w in words];cuts=designation_cuts(words,g.w.seed)
    if not cuts:return None
    if len(cuts)!=1:raise Gap('designation_attachment_ambiguous')
    i,start,marker,predicate=cuts[0];prefix=words[:predicate];p=[w.lower() for w in prefix]
    if any(w in {',','and','or','because','while','if','unless','when','so'} for w in p):return None
    negative=start==i+2;names=words[start+marker[0]:]
    if not names:raise Gap('naming_operand_missing')
    alternatives,_=designation_labels(names)
    if (getattr(g.w,'active_reading',False) and not g.w.chronological
            and (predicate!=i or any(w in RELATIVE|{'where'} for w in p))):
        # Naming a restricted description does not rename its whole head.
        # Reuse the native nominal and predicate paths, including their force
        # wrappers. No new category, witness or head equivalence is admitted.
        from .grounding import constraints
        from .reasoning import free_vars
        before=g.w.fork();trial=before.fork();gg=type(g)(trial)
        try:
            owner=gg.np(prefix,text,concept=True,as_kind=True,allow_new=False,allow_label=True)
            node,occ=gg.anchored(owner,words[predicate:],text)
            if (occ or free_vars(node) or not constraints(trial,node) or trial.entities!=before.entities
                    or trial.claims!=before.claims or trial.events!=before.events or trial.history!=before.history):
                raise Gap('descriptive_name_scope_unresolved')
            g.w.__dict__.update(trial.__dict__);return node,False
        except Gap:
            g.w.__dict__.update(before.__dict__);raise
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



def attach_native_relative(g, node, role, tail, text, decode, preposition=None, *, bound=frozenset()):
    """Refine the existing role instead of reinterpreting the whole matrix.

    The native role is already bound by its frame. Keep that value and
    attach a relative at an exact native address. Candidate controllers
    come from the existing operand contracts, not a new surface grammar.
    All body computation is scoped and speculative; no relative is asserted
    independently. A failed body leaves the corresponding native hole.
    """
    from .grounding import constraints, conceptual_operand
    from .reasoning import free_vars
    from .relational import contract, report
    from .language import unresolved
    roles=dict(node.roles);base=roles[role]
    def owned(value):return value in bound if isinstance(value,Var) else conceptual_operand(g.w,value)
    if not owned(base) or preposition is not None:
        raise Gap('relative_role_scope_unresolved')
    # Follow only entity-returning native addresses. Never descend into an
    # arbitrary proposition, binder, or unresolved candidate's own content.
    def addresses(value,path=(),depth=0):
        if depth>4:return
        if (isinstance(value,Ref) and value.sort=='kind' or isinstance(value,Var) and value in bound
                or isinstance(value,Atom) and (contract(g.w,value) or value.predicate=='unresolved_nominal')):
            yield path,value
        spec=contract(g.w,value) or {}
        if isinstance(value,Atom):
            slots=tuple(dict.fromkeys(x for x in (spec.get('returns_from'),spec.get('complement'),
                *(k for k,v in spec.get('roles',{}).items() if v in {'entity','physical','place','object','container'})) if x))
            for key in slots:
                child=dict(value.roles).get(key)
                if owned(child):yield from addresses(child,(*path,key),depth+1)
    def replace(value,path,replacement):
        if not path:return replacement
        fields=dict(value.roles);fields[path[0]]=replace(fields[path[0]],path[1:],replacement)
        return atom(value.predicate,**fields)
    before=g.w.fork();options=[]
    for path,owner in list(addresses(base))[:8]:
        trial=before.fork();gg=type(g)(trial)
        # Relative evaluation must not introduce new actual witnesses or
        # mutate the matrix's discourse focus. Reuse the native scoped parser.
        from .composition import compose
        def child(tokens,anchor):
            return compose(gg,tokens,text,depth=1,anchor=anchor) or (gg.anchored(anchor,tokens,text) if anchor is not None else gg.clause(tokens,text))
        try:
            body,occ=relative_child(gg,owner,tail,text,child,preposition)
            if occ:body=Form('past',(body,))
            if (trial.entities!=before.entities or trial.claims!=before.claims or trial.history!=before.history
                    or trial.events!=before.events or free_vars(body)-bound or not constraints(trial,body)):
                raise Gap('relative_local_scope_unresolved')
        except Gap as exc:
            # A blocked search is still an open obligation, not a resolved
            # guess. Retain its source and never throw away the matrix.
            body=open_attachment(owner,tail,'relative_role_open:'+str(exc))
        restricted=atom('restricted',subject=owner,content=body)
        candidate=atom(node.predicate,**{**roles,role:replace(base,path,restricted)})
        if free_vars(candidate)-bound or not constraints(before,candidate):continue
        # Prefer a decoded action with independently compatible roles. A
        # restriction on the whole operand is the default only in a tie.
        missing=0
        from .transitions import role_types
        for part in atoms(body):
            spec=before.seed['frames'].get(part.predicate)
            if spec:
                r=dict(part.roles)
                missing+=sum(before.compatibility(r[k],v) is None for k,v in role_types(spec).items() if k in r)
            elif contract(before,part):missing+=len(report(before,part)[2])
        # Depth is merely a deterministic tie-break; not confidence.
        options.append((not unresolved(body),-missing,-len(path),path,candidate))
    if not options:
        # The known matrix and entire uncertain attachment still belong to
        # the same role; preserve them as an explicitly unresolved operand.
        restricted=atom('restricted',subject=base,content=open_attachment(base,tail,'relative_role_open'))
        candidate=atom(node.predicate,**{**roles,role:restricted})
        return (candidate if constraints(before,candidate) and not free_vars(candidate)-bound else
                open_attachment(roles.get('subject'),tail,'relative_role_open',content=node,operand=base)),False
    options.sort(key=lambda x:(-x[0],-x[1],-x[2],repr(x[3])))
    chosen=options[0];g.w.__dict__.update(before.__dict__)
    g.w.active_decisions.setdefault(g.w.input_id,[]).append({
        'kind':'native_relative_attachment','source':g.w.input_id,'role':role,
        'surface':encode(open_attachment(base,tail,'relative_role_source')),
        'selected':encode(chosen[4]),'selected_address':[role,*chosen[3]],
        'alternatives':[{'address':[role,*x[3]],'meaning':encode(x[4]),'score':list(x[:3])} for x in options],
        'status':'preferred_hypothesis'})
    return chosen[4],False


def refine_relative_matrix(g,node,tail,text,decode,*,bound=frozenset(),prefix=None):
    """Construction can traverse force wrappers; admission cannot.

    A relative belongs to the typed nominal role inside the existing
    matrix, even when the matrix is negated or modal. Reconstruct that
    same wrapper, and preserve competing native attachment trees.
    """
    from .grounding import conceptual_operand
    from .language import unresolved
    if isinstance(node,Form) and isinstance(node.var,Var) and len(node.args)==1 and node.op in {'exists','forall'}:
        # Keep the original binder and domain. A relative on a bound role
        # refines that role, never creates a named witness or a class fact.
        result=refine_relative_matrix(g,node.args[0],tail,text,decode,bound=bound|{node.var},prefix=prefix)
        return Form(node.op,(result,),node.var,node.domain) if result is not None else None
    if isinstance(node,Form) and node.var is None and len(node.args)==1 and node.op in {
            'not','capable','possible','permitted','obligatory','necessary','future','past','ongoing','perfect','generic'}:
        result=refine_relative_matrix(g,node.args[0],tail,text,decode,bound=bound,prefix=prefix)
        return Form(node.op,(result,)) if result is not None else None
    if not isinstance(node,Atom):return None
    roles=dict(node.roles)
    if node.predicate=='unresolved_fragment' and roles.get('reason')=='native_nominal_preference':
        content=roles.get('content')
        child=refine_relative_matrix(g,content,tail,text,decode,bound=bound,prefix=prefix)
        if child is None:
            # A preferred generic identity is not a clause boundary. Reuse
            # the exact copular controller inside that same preference;
            # do not flatten a failed OF-complement or choose its child.
            from .situations import descriptive_addresses
            from .reasoning import free_vars
            from .grounding import constraints
            parts=[part for _,part in descriptive_addresses(content)]
            owners={dict(part.roles).get('subject') for part in parts
                    if isinstance(part,Atom) and part.predicate=='isa'
                    and isinstance(dict(part.roles).get('kind'),Ref)}
            ambiguous=any(part.predicate=='unresolved_fragment' and dict(part.roles).get('reason')=='classified_nominal_attachment'
                          for part in atoms(content))
            if not ambiguous and len(owners)==1 and isinstance(owner:=next(iter(owners)),Ref):
                before=g.w.fork();trial=before.fork();gg=type(g)(trial)
                from .composition import compose
                def local(tokens,anchor):
                    return compose(gg,tokens,text,depth=1,anchor=anchor) or gg.anchored(anchor,tokens,text)
                try:
                    relative,occ=relative_child(gg,owner,tail,text,local)
                    if occ:relative=Form('past',(relative,))
                    if (trial.entities!=before.entities or trial.claims!=before.claims or trial.events!=before.events
                            or trial.history!=before.history or free_vars(relative)-bound or not constraints(trial,relative)):
                        raise Gap('relative_preference_scope')
                    # Keep any constructor-owned reference markers and
                    # dependencies consumed by the retained child. Its
                    # speculative parse must not steal matrix focus.
                    trial.focus=before.focus
                    g.w.__dict__.update(trial.__dict__)
                except Gap as exc:relative=open_attachment(owner,tail,'relative:'+str(exc))
                child=conjunction((content,False),(relative,False))[0]
        return atom(node.predicate,**{**roles,'content':child}) if child is not None else None
    if (node.predicate=='qualified' and roles.get('occurrence') is False
            or node.predicate=='modal_unspecified' and 'content' in roles
            or node.predicate=='unresolved_fragment' and roles.get('reason')=='event_voice_open' and 'content' in roles):
        child=refine_relative_matrix(g,roles['content'],tail,text,decode,bound=bound,prefix=prefix)
        return atom(node.predicate,**{**roles,'content':child}) if child is not None else None
    if node.predicate=='unresolved_action':
        marked=roles.get('attachment')
        if isinstance(marked,Atom) and marked.predicate=='marked_argument':
            value=dict(marked.roles).get('value')
            if conceptual_operand(g.w,value):
                child=attach_native_relative(g,marked,'value',tail,text,decode,bound=bound)[0]
                return atom(node.predicate,**{**roles,'attachment':child})
    if node.predicate=='unresolved_fragment' and roles.get('reason')=='spatial_attachment_ambiguous':
        options=[];before=g.w.fork()
        for key in ('content','alternative'):
            matrix=roles.get(key)
            if not isinstance(matrix,(Atom,Form)):continue
            trial=before.fork();gg=type(g)(trial)
            candidate=refine_relative_matrix(gg,matrix,tail,text,decode,bound=bound,prefix=prefix)
            if candidate is None:
                candidate=open_attachment(roles.get('subject'),tail,'relative_attachment_open',content=matrix)
            # Include failed or open alternatives in the receipt. The source
            # never becomes a simplified unqualified proposition.
            decisions=trial.active_decisions.get(trial.input_id,[])[len(before.active_decisions.get(before.input_id,[])):]
            scores=[tuple(row['score']) for d in decisions if d.get('kind')=='native_relative_attachment'
                    for row in d.get('alternatives',[]) if row['address']==d.get('selected_address')]
            score=(bool(not unresolved(candidate)),*(scores[0] if scores else (False,-100,-100)))
            options.append((score,key,candidate,decisions))
        if not options:return None
        options.sort(key=lambda x:(x[0],x[1]=='content'),reverse=True)
        winner=options[0]
        g.w.active_decisions.setdefault(g.w.input_id,[]).append({
            'kind':'relative_matrix_alternatives','source':g.w.input_id,'prefix':encode(node),
            'selected':encode(winner[2]),'selected_branch':winner[1],
            'alternatives':[{'branch':k,'meaning':encode(n),'score':list(score),'decisions':d}
                            for score,k,n,d in options], 'status':'preferred_hypothesis'})
        return winner[2]
    spec=g.w.seed['frames'].get(node.predicate,{})
    pattern=spec.get('pattern',())
    role=pattern[-1] if pattern and isinstance(pattern[-1],str) else None
    if prefix:
        # Optional native roles can follow the mandatory object. The
        # constructor has already bound them; the actual marked source
        # boundary, not declaration order, controls its following relative.
        low=[w.lower() for w in prefix]
        marked=[(i,key) for key,slot in spec.get('adjuncts',{}).items() if key in roles
                for i,w in enumerate(low) if w in slot.get('markers',())]
        if marked:role=max(marked)[1]
    if (role in roles and role!='subject' and spec.get('roles',{}).get(role) not in {'meaning','reference'}
            and (roles.get('subject') in bound if isinstance(roles.get('subject'),Var) else conceptual_operand(g.w,roles.get('subject')))
            and (roles[role] in bound if isinstance(roles[role],Var) else conceptual_operand(g.w,roles[role]))):
        return attach_native_relative(g,node,role,tail,text,decode,bound=bound)[0]
    return None

def appositional_nominal_matrix(g,words,text):
    """Retain a category-first apposition as a local identity hypothesis.

    A known complete noun after a possible category noun supplies an owned
    alternative to the compound identity. Unknown category/modifier status
    is the exact guard; no head equivalence or taxonomy is asserted.
    """
    from .language import BE,HAVE,AUX,PRONOUN,FUNCTION_WORDS
    from .grounding import constraints
    from .relational import classify
    from .reasoning import free_vars
    w=g.w;low=[v.lower() for v in words]
    if (not getattr(w,'active_reading',False) or w.chronological or len(words)<6
            or low[0]!='the' or low[3] not in {'is','are'} or any(x in low for x in ('(',')','"'))):return None
    category,head=low[1:3]
    blocked=(FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN|set(w.seed['properties'])|set(w.seed['nominal_modifiers'])|
             set(w.seed['non_head_modifiers'])|set(w.seed['modal_forms'])|set(w.forms)|{'hypothetical','supposed','imagined'})
    if (category in blocked or head not in w.seed.get('mass_nouns',()) or not category.replace('-','').isalpha()
            or category.startswith(('non-','pseudo-')) or any(v in {'not','never','if','unless','or'}|set(w.seed['modal_forms']) for v in low)):
        return None
    label=' '.join(low[1:3])
    if label in w.seed['kinds'] or Ref(label,'kind') in w.kind_edges() or w.candidates(label) or w.candidates(head):return None
    before=w.fork();literal_world=before.fork();lg=type(g)(literal_world)
    try:
        literal,occ=lg.clause(words,text)
        if occ or literal_world.entities!=before.entities or not constraints(literal_world,literal):return None
    except Gap:return None
    owner=Ref(head,'kind');trial=before.fork();tg=type(g)(trial)
    try:body,occ=tg.anchored(owner,words[3:],text)
    except Gap as exc:body,occ=open_attachment(owner,words[3:],'predicate_open:'+str(exc)),False
    if occ or trial.entities!=before.entities or trial.claims!=before.claims or trial.events!=before.events:return None
    candidate=Form('and',(classify(before,owner,Ref(category,'kind')),body))
    if free_vars(candidate) or not constraints(before,candidate):return None
    attachment=open_attachment(owner,words[:3],'nominal_apposition_open',candidate=candidate,
                               identity=Ref(label,'kind'),category=Ref(category,'kind'))
    w.__dict__.update(literal_world.__dict__)
    return conjunction((literal,False),(attachment,False))


def delimited_native_continuation(g,words,text,anchor,decode):
    """Retain a native matrix across one explicitly delimited dependency.

    A leading unknown marked context or a reduced native predicate owns its
    own scope. Neither guesses a lexical marker nor promotes a causal/event
    controller. All child work uses the ordinary anchored constructor.
    """
    from .language import ARTICLE,BE,HAVE,AUX,PRONOUN,FUNCTION_WORDS
    from .composition import controlled_subject,scope_root
    from .grounding import constraints
    from .reasoning import free_vars
    if not getattr(g.w,'active_reading',False) or g.w.chronological or ',' not in words or not 6<=len(words)<=80:return None
    low=[w.lower() for w in words]
    before=g.w.fork()
    i=words.index(',')
    excluded=ARTICLE|BE|HAVE|AUX|PRONOUN|{'not','never','if','unless','when','while','because','before','after','since','as','although','though','but'}|set(g.w.forms)|set(g.w.seed['modal_forms'])
    if (anchor is None and 2<i<8 and low[0] not in excluded and low[1] in ARTICLE
            and low[0] not in {'in','on','at'} and i+1<len(words)):
        try:
            trial=before.fork();gg=type(g)(trial)
            context=gg.np(words[1:i],text,as_kind=True,concept=True,allow_new=False,allow_label=True)
            # The fronted context owns the entire remaining clause,
            # including later supplements. Never hoist a known child out.
            matrix,occ=decode(words[i+1:],None);owner=controlled_subject(matrix)
            if occ or trial.entities!=before.entities or g.w.entities!=before.entities or not constraints(g.w,matrix):raise Gap('marked_context_scope')
            attachment=open_attachment(owner,words[:i],'marked_context_relation_open',marker=low[0],operand=context)
            return open_attachment(owner,words,'native_event_attachment_open',content=matrix,attachment=attachment),False
        except Gap:g.w.__dict__.update(before.__dict__)
    # The native participle relation supplies the action identity. It does
    # not decide whether the prior participant or its situation controls it.
    for i in [j for j,w in enumerate(low[:-1]) if w==',']:
        base=g.participle_base(low[i+1])
        if base is None or i+2>=len(words):continue
        try:
            matrix,occ=decode(words[:i],anchor);owner=controlled_subject(matrix)
            if occ or owner is None or scope_root(matrix):raise Gap('supplement_matrix_scope')
            trial=g.w.fork();gg=type(g)(trial)
            try:body,done=gg.anchored(owner,[base,*words[i+2:]],text)
            except Gap as exc:
                body,done=open_attachment(owner,words[i+1:],'supplement_predicate_open:'+str(exc),relation=Ref(g.w.forms[base],'frame')),False
            if done or trial.entities!=g.w.entities or trial.claims!=g.w.claims or free_vars(body) or not constraints(trial,body):raise Gap('supplement_body_scope')
            fields={'candidate':body}
            if isinstance(body,Atom) and body.predicate=='cause' and 'effect' in dict(body.roles):
                fields['alternative']=Form('because',(qualified(dict(body.roles)['effect'],False),qualified(matrix,False)))
            gap=open_attachment(owner,words[i+1:],'supplement_controller_open',**fields)
            result=conjunction((matrix,False),(gap,False))
            if not constraints(g.w,result[0]):raise Gap('supplement_native_incompatible')
            return result
        except Gap:g.w.__dict__.update(before.__dict__)
    return None


def coordinated_classifier_operand(g,words):
    """Retain an explicitly owned, undecoded coordinated category operand.

    A single article and comma list delimit this nominal without deciding
    its modifiers, intrinsic head or conjunction semantics. Independent
    clauses and separately determined category lists keep their own path.
    """
    from .language import ARTICLE,BE,HAVE,AUX,PRONOUN,FUNCTION_WORDS
    low=[w.lower() for w in words]
    if (not getattr(g.w,'active_reading',False) or g.w.chronological
            or not 6<=len(words)<=32 or low[0] not in {'a','an'}
            or ',' not in low or low.count('and')!=1):return None
    forbidden=(ARTICLE|BE|HAVE|AUX|PRONOUN|(FUNCTION_WORDS-{'and'})|
               set(g.w.seed['modal_forms'])|{'not','never','or'})
    if set(low[1:])&forbidden:return None
    if any(w not in {',','and'} and (not re.fullmatch(r'[^\W\d_]+(?:-[^\W\d_]+)*',w)
            or w in g.w.forms and w not in g.w.seed['properties'] and w not in g.w.seed['kinds'])
            for w in low[1:]):return None
    chunks=[];start=1
    for end in [i for i in range(1,len(low)) if low[i] in {',','and'}]+[len(low)]:
        if end>start:chunks.append(low[start:end])
        elif not (end<len(low) and low[end]=='and' and low[end-1]==','):return None
        start=end+1
    if (not 2<=len(chunks)<=8 or len(chunks[-1])<2
            or any(chunk[-1] in g.w.seed['kinds'] for chunk in chunks[:-1])):return None
    raw=dict(open_attachment(None,words,'owned_coordinated_category').roles);raw.pop('reason',None)
    label=' '.join(low[1:]).replace(' ,',',')
    return atom('unresolved_nominal',**raw,identity=Ref(label,'kind'),
                head=Ref(g.nominal_head(low[-1]),'kind'),expected=Ref('entity','kind'),conceptual=True)


def coordinated_nominal_matrix(g,words,text,decode):
    """Keep a coordinated nominal inside its explicit copular role.

    The existing collection and head contracts construct the operand. A
    trailing reduced description can have more than one controller; retain
    those exact alternatives locally instead of reading its last material
    as an independent matrix subject.
    """
    from .language import BE,HAVE,AUX
    from .grounding import constraints,blocking_gap
    from .situations import descriptive_addresses
    from .reasoning import free_vars
    if not getattr(g.w,'active_reading',False) or g.w.chronological or not 8<=len(words)<=64:return None
    low=[w.lower() for w in words]
    if any(w in {'or','never','if','unless','while','when','because','before','after','but',';','"','(',')'} for w in low):return None
    cuts=[i for i,w in enumerate(low) if w in BE|HAVE|AUX]
    if len(cuts)!=1:return None
    cut=cuts[0]
    operand=cut+2 if low[cut+1:cut+2]==['not'] else cut+1
    if low[cut] in BE and coordinated_classifier_operand(g,words[operand:]) is not None:
        # The copula owns the complete category before the root conjunction
        # splitter runs. Reuse normal subject binding, nominal application
        # and any enclosing denial/modal scope.
        trial=g.w.fork();gg=type(g)(trial)
        try:
            node,occ=gg.clause(words,text)
            if (not occ and trial.entities==g.w.entities and trial.claims==g.w.claims
                    and constraints(trial,node)):
                g.w.__dict__.update(trial.__dict__);return node,False
        except Gap as exc:
            if blocking_gap(exc):raise
    if any(w in {'not'}|set(g.w.seed['modal_forms']) for w in low):return None
    if low[cut] not in {'is','are'} or low[cut+1:cut+2] not in (['a'],['an']):return None
    markers=[i for i in range(cut+3,len(words)-2) if low[i]=='of']
    if len(markers)!=1 or 'and' not in low[markers[0]+1:]:return None
    marker=markers[0]
    # The main clause owns a finite predicate and nominal complement before
    # the conjunction. Do not allow a second finite clause into the list.
    if any(w in g.w.forms and w not in g.w.seed['kinds'] for w in low[marker+1:] if not w.endswith('ing')):return None
    endings=[i for i in range(marker+2,len(words)-1) if low[i].endswith('ing')
             and low[i+1] in g.open_markers()|{'through','in','on','at','from','to','with'}]
    if len(endings)>1:return None
    end=endings[0] if endings else len(words)
    tokens=words[marker+1:end];ls=low[marker+1:end]
    if 'and' not in ls:return None
    chunks=[];start=0
    for i in [i for i,w in enumerate(ls) if w in {',','and'}]+[len(tokens)]:
        if i>start:chunks.append(tokens[start:i])
        elif not (i<len(tokens) and ls[i]=='and' and i and ls[i-1]==','):return None
        start=i+1
    if not 2<=len(chunks)<=8:return None
    before=g.w.fork()
    try:
        matrix,occ=decode(words[:marker],None)
        classifications=[a for _,a in descriptive_addresses(matrix) if isinstance(a,Atom) and a.predicate=='isa']
        if occ or len(classifications)!=1:raise Gap('nominal_matrix_owner_open')
        fields=dict(classifications[0].roles);owner=fields['subject'];head=fields['kind']
        if not isinstance(owner,Ref) or owner.sort!='kind' or not isinstance(head,Ref):raise Gap('nominal_matrix_owner_scope')
        gg=type(g)(g.w)
        members=[gg.np(chunk,text,as_kind=True,concept=True,allow_new=False,allow_label=True) for chunk in chunks]
        operand=atom('collection',content=Form('and',tuple(atom('member',subject=v) for v in members)))
        rebound=owned_relation_candidates(g.w,head,'of',operand,bearer=owner)
        extra={'operand':operand,'marker':'of','head':head}
        if len(rebound)==1:extra['candidate']=rebound[0]
        elif rebound:extra['candidates']=Form('or',tuple(rebound))
        relation=open_attachment(owner,words[marker:end],'recursive_nominal_attachment_open',**extra)
        parts=[(matrix,False),(relation,False)]
        if endings:
            possibilities=[]
            for controller in dict.fromkeys((owner,members[-1])):
                trial=g.w.fork();tg=type(g)(trial)
                try:
                    body,done=tg.anchored(controller,words[end:],text)
                    if done or free_vars(body) or trial.entities!=g.w.entities or not constraints(trial,body):raise Gap('reduced_relative_scope')
                    g.w.interpretation_refs.extend(ref for ref in trial.interpretation_refs if ref not in g.w.interpretation_refs)
                except Gap as exc:body=open_attachment(controller,words[end:],'reduced_relative_predicate_open:'+str(exc))
                possibilities.append(body)
            tail={'content':possibilities[0],'operand':operand}
            if len(possibilities)>1:tail['alternative']=possibilities[1]
            parts.append((open_attachment(owner,words[end:],'reduced_relative_controller_open',**tail),False))
        result=conjunction(*parts)
        if (g.w.entities!=before.entities or g.w.claims!=before.claims or g.w.events!=before.events
                or g.w.history!=before.history or free_vars(result[0]) or not constraints(g.w,result[0])):
            raise Gap('nominal_matrix_scope')
        return result
    except Gap as exc:
        g.w.__dict__.update(before.__dict__)
        if blocking_gap(exc):raise
        return None


def comparative_category_example(g,base,annotations,node,occurrence,anchor):
    """An explicit example cue belongs to the delimited comparison, not the matrix noun.

    Similarity alone supplies no category edge. Only a positive, simple kind
    classification and a locally owned `like X (for example)` can use the
    existing example_of contract. Retain the original comparison and matrix.
    """
    from .language import ARTICLE,BE,HAVE,AUX,PRONOUN,FUNCTION_WORDS
    from .grounding import constraints
    from .situations import descriptive_components
    from .relational import classify
    w=g.w
    if (anchor is not None or occurrence or w.chronological
            or not getattr(w,'active_reading',False) or len(annotations)!=1):return None
    cut,inner=annotations[0];low=[t.lower() for t in base]
    if ([t.lower() for t in inner]!=['for','example'] or not 4<=cut<len(base)
            or low[cut]!=',' or low.count(',')!=2 or len(base)>48):return None
    start=low.index(',')
    if low[start+1:start+2]!=['like'] or low[cut+1:cut+2]!=['is'] or cut-start<3:return None
    blocked=(set(w.seed['modal_forms'])|set(w.seed['non_head_modifiers'])|
             {'not','never','no','if','unless','or','according','perhaps','maybe','possibly',
              'fiction','fictional','story','dream','pretend','hypothetical','suppose','imagine','only','except','although'})
    if set(low)&blocked or any(t.startswith(('non-','pseudo-')) for t in low):return None
    parts=list(descriptive_components(node))
    if len(parts)!=2:return None
    matrix,aside=parts
    if not isinstance(matrix,Atom) or matrix.predicate!='isa' or not isinstance(aside,Atom):return None
    roles=dict(matrix.roles);subject=roles.get('subject');kind=roles.get('kind')
    if not all(isinstance(v,Ref) and v.sort=='kind' for v in (subject,kind)):return None
    extra=dict(aside.roles)
    if (extra.get('subject')!=subject or not (aside.predicate=='analogy' or
            aside.predicate=='unresolved_fragment' and str(extra.get('reason','')).startswith('analogy_comparison:'))):return None
    phrase=base[start+2:cut];labels=[t.lower() for t in phrase]
    bare=labels[1:] if labels[0] in {'a','an'} else labels
    if (not bare or len(bare)>4 or labels[0]=='the' or any(
            not t.isalpha() or t in ARTICLE|BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS|set(w.forms)
            or t in w.seed['properties'] for t in bare)):
        return None
    # No invented person, definite referent, unmarked plural or compound
    # reduction. The explicit example cue licenses a single opaque kind name.
    if any(str(t)!=str(t).lower() for t in phrase):return None
    if labels[0] not in {'a','an'} and len(bare)!=1:return None
    try:label=g.kind(phrase,allow_label=True)
    except Gap:return None
    if label!=' '.join(bare) or w.candidates(label):return None
    member=Ref(label,'kind')
    if aside.predicate=='analogy' and extra.get('comparison')!=member:return None
    if aside.predicate=='unresolved_fragment' and extra.get('surface')!=' '.join(phrase):return None
    if member in {subject,kind}:return None
    example=classify(w,member,kind,example_frequency=Ref('unspecified','frequency'))
    return example if constraints(w,example) else None


@traced('attachment','words')
def structures(g,words,text,depth,anchor,decode):
    from .composition import subject,scope_root
    low=[w.lower() for w in words]
    if anchor is None and getattr(g.w,'active_reading',False) and not g.w.chronological:
        finite=[i for i,w in enumerate(low) if w in {'is','are'}]
        if (len(finite)==1 and low[finite[0]+1:finite[0]+2]==['both'] and 'and' in low[finite[0]+2:]
                and not set(low)&{'or','not','never','if','unless',';','"'}):
            before=g.w.fork()
            try:
                node,occ=g.clause(words,text)
                from .grounding import constraints
                if not occ and g.w.entities==before.entities and constraints(g.w,node):return node,False
            except Gap:pass
            g.w.__dict__.update(before.__dict__)
    if anchor is None:
        passive=owned_passive_matrix(g,words,text)
        if passive is not None:return passive
        named=descriptive_designation(g,words,text)
        if named is not None:return named
        apposition=appositional_nominal_matrix(g,words,text)
        if apposition is not None:return apposition
        nominal=coordinated_nominal_matrix(g,words,text,decode)
        if nominal is not None:return nominal
    continuation=delimited_native_continuation(g,words,text,anchor,decode)
    if continuation is not None:return continuation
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
        example=comparative_category_example(g,base,annotations,n,o,anchor)
        if example is not None:return conjunction((n,o),(example,False))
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
        if i==0 and established_question_name(g.w,word):continue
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
            before=g.w.fork()
            try:
                n,o=decode(main,anchor);owner=subject(n)
                if scope_root(n) or not isinstance(owner,Ref) or not (owner.sort=='entity' or owner.sort=='kind' and not g.w.chronological) or attachment_owner(g.w,n,words[:start-1])!=owner:raise Gap('relative_subject_scope_unresolved')
            except Gap as failure:
                from .grounding import blocking_gap
                g.w.__dict__.update(before.__dict__)
                if blocking_gap(failure):raise
                # A later comma may belong to a list inside a terminal
                # relative, rather than close a subject relative. Reuse an
                # independently decoded prefix; never splice the list into
                # the matrix or guess the relative's controller.
                from .clause_attachments import retain_detached_relative
                try:
                    n,o=decode(words[:start-1],anchor)
                    retained=retain_detached_relative(g,n,o,words[start:])
                    if retained is not None:return retained
                except Gap as missing:
                    if blocking_gap(missing):raise
                g.w.__dict__.update(before.__dict__)
                raise failure
            tail=words[i+1:j]
        else:
            # A generic subject restrictor can become a native scoped rule.
            if (preposition is None and anchor is None
                    and (low[0] in {'a','an'} or getattr(g.w,'active_reading',False))):
                try:restricted=restrictor(g,words[:i],words[i+1:],text)
                except Gap:restricted=None
                if restricted is not None:return restricted
            # Copular complement relative describes the subject, not every
            # member of the complement class. Object-relative support is
            # limited to explicit final object arguments of positive frames.
            prefix=words[:start-1] if start and words[start-1]==',' else words[:start]
            n,o=decode(prefix,anchor);owner=None
            if (getattr(g.w,'active_reading',False) and not g.w.chronological and not o
                    and preposition is None and not (start and words[start-1]==',')):
                refined=refine_relative_matrix(g,n,words[i+1:],text,decode,prefix=prefix)
                if refined is not None:return refined,False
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
            if not isinstance(owner,Ref):
                if start and words[start-1]==',':
                    from .clause_attachments import retain_detached_relative
                    retained=retain_detached_relative(g,n,o,words[start:])
                    if retained is not None:return retained
                # An unresolved copular complement does not erase its already
                # established controller. Keep the relative restriction open;
                # do not choose its attachment or assert its body.
                if (getattr(g.w,'active_reading',False) and not g.w.chronological
                        and not o and preposition is None and not scope_root(n)):
                    from .situations import descriptive_addresses
                    candidates={dict(part.roles).get('subject') for _,part in descriptive_addresses(n)
                                if isinstance(part,Atom) and part.predicate in {'isa','unresolved_fragment'}
                                and (part.predicate=='isa' or str(dict(part.roles).get('reason','')).startswith(('predicate_open:','classification_descriptor_unresolved','classified_nominal_attachment','native_nominal_preference')))}
                    if len(candidates)==1 and isinstance(candidate:=next(iter(candidates)),(Ref,Atom,Var)):
                        g.w.focus=candidate
                        return conjunction((n,False),(open_attachment(candidate,words[start:],'relative_controller_open',relation='relative_attachment'),False))
                raise Gap('relative_restrictor_unresolved')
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


def quantified_description(g,words,text,*,query=False):
    """Reuse native anchored composition inside an explicit quantified domain.

    The quantifier supplies a bound participant, never a witness or a kind
    assertion about that participant. Keep local domain/predicate failures
    inside their binder so the rest of the source can remain available.
    """
    from .composition import compose
    from .reasoning import free_vars,negate
    low=[w.lower() for w in words]
    start=2 if low[1:2]==['of'] else 1
    # Keep the existing possession/report path and its actor contract.
    if low[start:start+1] in (['my'],['your']):return None
    cuts=[];depth=0
    for i,w in enumerate(low):
        if w in {'(','['}:depth+=1
        elif w in {')',']'}:depth-=1
        elif depth==0 and i>start and (w in {'is','are'} or low[0]=='most' and w in g.w.forms):cuts.append(i)
    if not cuts or low[0]=='most' and len(cuts)!=1:return None
    cut=cuts[0]
    if any(w in RELATIVE for w in low[start:cut]):return None
    v=Var('@quantified_member','entity');trial=g.w.fork();gg=type(g)(trial)
    try:
        domain=gg.np(words[start:cut],text,query=query,concept=True,as_kind=True,allow_new=False,allow_label=not query)
        if query and isinstance(domain,Ref):
            # Inversion cannot manufacture a noun such as "water below"
            # by leaving a known relation without its reference operand.
            # An independently established whole label remains available.
            surfaces=set(trial.seed.get('spatial_relation_surfaces',{}))|set(trial.seed.get('topology_surfaces',{}))
            suffixes={tuple(surface.split()) for surface in surfaces}|{(surface,) for surface in trial.seed.get('spatial_locative_surfaces',())}
            dangling=any(len(low[start:cut])>len(suffix) and tuple(low[cut-len(suffix):cut])==suffix for suffix in suffixes)
            if dangling and domain.name not in trial.seed['kinds'] and domain not in trial.kind_edges():
                from .concepts import attestation
                if not attestation(trial,domain):raise Gap('quantifier_domain_spatial_operand_missing')
    except Gap as exc:
        if query:raise
        trial=g.w.fork();gg=type(g)(trial)
        domain=open_attachment(v,words[start:cut],'quantifier_domain_open:'+str(exc))
    before=trial.fork()
    try:
        body,occurrence=(None if query else compose(gg,words[cut:],text,anchor=v)) or gg.anchored(v,words[cut:],text,query)
        if occurrence or set(trial.entities)!=set(g.w.entities) or free_vars(body)-{v}:raise Gap('quantifier_witness_unresolved')
    except Gap as exc:
        if query:raise
        trial=before;body=open_attachment(v,words[cut:],'quantifier_predicate_open:'+str(exc))
    if low[0] in {'no','none'}:body=negate(body)
    root=Form('exists' if low[0] in {'some','most'} else 'forall',(body,),v,domain)
    if low[0]=='most':
        # A majority is not an unrestricted universal or a known count.
        # Preserve the domain/body binder under an open quantifier scope.
        root=open_attachment(None,words,'event_quantifier_scope_open',quantifier='most',content=root)
    return accept_bound_description(g,trial,root)


def accept_bound_description(g,trial,root,*,outer_bound=()):
    """Keep an owned binder and its lexical evidence without a live witness."""
    from .grounding import constraints
    from .reasoning import free_vars
    if (free_vars(root)-set(outer_bound) or any(not isinstance(v,Var) for v in outer_bound)
            or not constraints(trial,root)):raise Gap('quantifier_incompatible_roles')
    if not bound_references_unchanged(g.w,trial) or trial.claims!=g.w.claims:raise Gap('quantifier_witness_unresolved')
    # Resolving an existing reference can update its mention timestamp. Keep
    # its identity, but do not let a bound description change discourse order.
    for ref,entity in trial.entities.items():entity.last=g.w.entities[ref].last
    # A bound member does not become a subsequent pronoun antecedent.
    context_fields={'focus','meaning_focus','holes','_decode_open_domains'}
    context_fields|={field for field in trial.__dict__ if field.startswith('discourse_')}
    for field in context_fields:
        if field in g.w.__dict__:trial.__dict__[field]=g.w.__dict__[field]
        else:trial.__dict__.pop(field,None)
    g.w.__dict__.update(trial.__dict__)
    return root,False


def bound_references_unchanged(before,trial):
    from dataclasses import replace
    return (set(trial.entities)==set(before.entities) and all(
        replace(entity,last=before.entities[ref].last)==before.entities[ref]
        for ref,entity in trial.entities.items()))


def existential_description(g,words,text,*,query=False):
    """Bind an explicit existential domain to its native spatial complement.

    Statement and question surfaces reuse the same nominal decoder, relation
    constructor and binder. Distinct viable attachments remain ambiguous.
    """
    from .spatial_frontier import spatial_complement
    from .reasoning import semantic_key,negate
    from .grounding import constraints
    low=[word.lower() for word in words]
    prefix=(['is','there'],['are','there']) if query else (['there','is'],['there','are'])
    if low[:2] not in prefix:return None
    start=2;negative=low[start:start+1]==['no']
    if negative or low[start:start+1]==['some']:start+=1
    surfaces=set(g.w.seed.get('spatial_relation_surfaces',{}))|set(g.w.seed.get('topology_surfaces',{}))
    markers={surface.split()[0] for surface in surfaces}
    locatives=set(g.w.seed.get('spatial_locative_surfaces',()))
    options=[]
    for cut in range(start+1,len(words)):
        if low[cut] not in markers|locatives or low[cut-1] in locatives:continue
        trial=g.w.fork();gg=type(g)(trial);v=Var('@existential','entity')
        try:
            domain=gg.np(words[start:cut],text,query=query,concept=True,as_kind=True,
                         allow_new=False,allow_label=not query)
            body=spatial_complement(gg,v,words[cut:],text,query)
            if body is None:continue
            root=Form('exists',(body,),v,domain)
            if negative:root=negate(root)
            if not constraints(trial,root):continue
            if not bound_references_unchanged(g.w,trial) or trial.claims!=g.w.claims:continue
            options.append((root,trial))
        except Gap:continue
    if not options:return None
    if len({semantic_key(root) for root,_ in options})!=1:raise Gap('existential_attachment_ambiguous')
    root,trial=options[0]
    return accept_bound_description(g,trial,root)


def nominal_cardinality(g, word):
    """Cardinal morphology in an owned noun phrase, not a new entity label.

    The singular cardinal operator and number-led attributive compounds
    narrow a nominal. Retain the number and the unresolved feature rather
    than interpreting the modifier as an arbitrary category or asserting
    that the subject possesses itself. The feature sense stays open.
    """
    if word=='single':return Number(1)
    pieces=word.split('-',1)
    if len(pieces)!=2 or not pieces[1].isalpha() or not pieces[1].endswith('ed'):return None
    try:n=g.number(pieces[0])
    except Gap:return None
    return Number(n) if n is not None and n>=0 and getattr(n,'denominator',1)==1 else None


def activate_nominal_properties(g,owner,words,text,*,limit=16,owned=False):
    """Activate a known nominal head and its property operands independently.

    This is an operand chart, not a sentence grammar or a new inference rule.
    It reuses native classification for each licensed property on a shared
    head. A missing modifier sense is an open dependency and makes the entire
    head projection hypothetical. A disjunction stays scoped. Source spans
    are never replaced with a simplified sentence. The caller owns the matrix
    and any trailing restrictor and is responsible for hypothesis admission.
    """
    from .language import ARTICLE,BE,HAVE,AUX,PRONOUN,FUNCTION_WORDS,unresolved
    from .relational import classify
    from .grounding import constraints
    from .reasoning import free_vars
    low=[w.lower() for w in words];seed=g.w.seed
    if not 2<=len(words)<=16 or limit<1:return ()
    a=1 if low[0] in {'a','an'} else 0
    if a>=len(words)-1:return ()
    forbidden=set(seed['non_head_modifiers'])|set(seed['modal_forms'])|ARTICLE|BE|HAVE|AUX|PRONOUN|(FUNCTION_WORDS-{'and','or'})|{'not','never','no','only','rather','instead','possibly','maybe','perhaps','almost'}
    if set(low[a:])&forbidden or any(w.startswith(('non-','pseudo-')) for w in low[a:]):return ()
    # Identify a genuinely grounded suffix. The existing nominal chart owns
    # this span; do not guess a noun head based only on its position.
    heads=[]
    for i in range(a+1,len(words)):
        if i-a>10:break
        suffix=words[i:]
        if any(w in {',','and','or'} for w in low[i:]):continue
        try:label=g.kind(suffix,allow_label=True)
        except Gap:continue
        head=Ref(label,'kind')
        if label in seed['kinds'] or head in g.w.kind_edges():heads.append((i,head))
    # A bounded, independently named compound need not have a learned
    # intrinsic head. A known category at the start of the compound supplies
    # lexical evidence for its boundary, not a taxonomy edge to that noun.
    # This is only a preferred exact-label interpretation under an owned
    # classifier and independently known modifier.
    if not heads and owned:
        for i in range(a+1,len(words)-1):
            suffix=low[i:];prefix=low[a:i]
            if (len(suffix)<=4 and suffix[0] in seed['kinds']
                    and any(w in seed['nominal_modifiers'] or nominal_cardinality(g,w) is not None for w in prefix)
                    and all(re.fullmatch(r'[^\W\d_]+(?:-[^\W\d_]+)*',w) and w not in seed['nominal_modifiers'] and w not in seed['properties']
                            and (w not in g.w.forms or w in seed['kinds']) for w in suffix)):
                try:label=g.kind(words[i:],allow_label=True)
                except Gap:continue
                heads.append((i,Ref(label,'kind')))
        if len(heads)!=1:return ()
    if not heads:return ()
    # A longer registered category owns its own lexical identity; it is not
    # merely a string of properties attached to a shorter category.
    i,head=heads[0]
    mods=words[a:i];ml=low[a:i]
    for modifier in ml:
        rule=seed.get('nominal_modifiers',{}).get(modifier)
        if isinstance(rule,dict) and all(g.w.compatibility(head,domain) is False for domain in rule['domains']):return ()
    # A directly owned classification operand supplies its own boundary.
    # Elsewhere require a native property as the chart's anchor. In either
    # case the head is independently known; unknown modifiers remain holes.
    if not owned and not any(w in seed['properties'] or nominal_cardinality(g,w) is not None for w in ml):return ()
    if any(w not in {',','and','or'} and (not re.fullmatch(r'[^\W\d_]+(?:-[^\W\d_]+)*',w) and nominal_cardinality(g,w) is None or w in seed['kinds'] or w in g.w.forms and w not in seed['properties']) for w in ml):return ()
    if ml[0] in {',','and','or'} or ml[-1] in {',','and','or'}:return ()
    # Use the existing classifier's typed property contract. In particular,
    # native typed values are not synthesized from their spelling.
    root=classify(g.w,owner,head)
    if not constraints(g.w,root):return ()
    properties=[];holes=[];unknown=False;checks=0
    # Mixed/implicit coordination in a modifier phrase is retained as one
    # open restriction. Do not turn 'gray or blue-gray mid-level' into gray.
    complex_or='or' in ml and (len(ml)!=3 or ml[1]!='or')
    if complex_or:
        holes.append(open_attachment(owner,mods,'nominal_modifier_scope',operand=head));unknown=True
    else:
        values=[]
        for j,w in enumerate(ml):
            if w in {',','and','or'}:continue
            checks+=1
            if checks>limit:raise Gap('nominal_activation_budget')
            cardinal=nominal_cardinality(g,w)
            if cardinal is not None:
                # Quantity is grounded, but the relation of the count to the
                # nominal/feature is not. Preserve the numeric operand locally.
                unknown=True;v=open_attachment(owner,mods[j:j+1],'nominal_cardinality_open',operand=head,value=cardinal)
            elif w not in seed['properties']:
                unknown=True;v=open_attachment(owner,mods[j:j+1],'unresolved_nominal_modifier_role',operand=head)
            else:
                try:
                    # Apply the same native nominal classifier to the
                    # modifier and its shared source-owned head. This checks
                    # applicability to the head, not just the unknown owner.
                    from .situations import descriptive_components
                    desc=g.nominal_classification(owner,[mods[j],*words[i:]],text)
                    parts=list(descriptive_components(desc))
                    props=[p for p in parts if p!=root]
                    rule=seed.get('nominal_modifiers',{}).get(w)
                    if root not in parts or len(props)!=1 or rule!='property':raise Gap('nominal_property_contract')
                    v=props[0]
                    if unresolved(v) or free_vars(v) or not constraints(g.w,v):raise Gap('nominal_property_contract')
                except Gap:
                    unknown=True;v=open_attachment(owner,mods[j:j+1],'unresolved_nominal_modifier_role',operand=head)
            values.append(v)
        if not values:return ()
        if 'or' in ml:properties.append(Form('or',tuple(values)))
        else:properties.extend(values)
    result=Form('and',(root,*properties,*holes))
    return ((result,head,unknown,tuple((getattr(t,'start',None),getattr(t,'end',None)) for t in mods),checks),)


def owned_nominal_scope_operand(g, words, text, *, expected='entity', depth=0):
    """Retain shared complements and supplements inside one nominal role.

    An OF complement may own a collection; a trailing interval or INCLUDING
    list does not become another peer object of the matrix predicate. The
    adapter can retain these explicit boundaries before it knows their
    attachment semantics. Each relationship stays an open restriction with
    its original span. In particular INCLUDING supplies no membership fact,
    DURING supplies no event time, and an unknown head supplies no material
    relationship merely because that relationship accepts two operands.
    """
    from .language import ARTICLE,BE,HAVE,AUX,PRONOUN
    from .grounding import blocking_gap,constraints
    from .decoding_trace import unowned_quotation
    from .relational import head_relations,bind
    w=g.w
    if (not getattr(w,'active_reading',False) or w.chronological
            or not 3<=len(words)<=64 or depth>5 or unowned_quotation(words)):
        return None
    low=[str(word).lower() for word in words]
    if set(low)&(BE|HAVE|AUX|PRONOUN|RELATIVE|set(w.seed['modal_forms'])|
                 {'if','unless','when','while','because','before','after','not','never','but',';',':','?','!','(',')'}):
        return None
    # A known finite verb with an explicit following argument cannot be
    # absorbed into a nominal just because the clause also contains OF.
    for i,word in enumerate(low):
        if (word in w.forms and word not in w.seed['kinds']
                and 0<i<len(low)-1 and low[i-1] not in ARTICLE|{',','and','or','of','including'}
                and low[i+1] not in {',','and','or','of','during','including'}):
            return None
    supplements=[i for i in range(1,len(low)-1) if low[i]=='including']
    intervals=[i for i in range(1,len(low)-1) if low[i]=='during']
    joins=[i for i,word in enumerate(low) if word in {',','and','or'}]
    complements=[i for i in range(1,len(low)-1) if low[i]=='of']
    cut=None;reason=None
    if len(supplements)==1:
        cut=supplements[0];reason='nominal_examples_attachment_open'
    elif len(intervals)==1:
        cut=intervals[0];reason='nominal_modifier_attachment_open'
    elif complements and joins and complements[0]<joins[0]:
        cut=complements[0];reason='nominal_complement_attachment_open'
    if cut is None:return None
    before=words[:cut-1] if words[cut-1]==',' else words[:cut]
    after=words[cut+1:]
    if not before or not after:return None
    # These boundaries cannot close a mixed nominal/clausal tail. Keeping
    # the original parser's ambiguity is preferable to naming that clause.
    if low[cut]=='of' and any(str(token).lower() in {',','and','or'} for token in before):
        return None
    trial=w.fork();gg=type(g)(trial)
    def operand(span,required):
        try:return owned_event_operand(gg,span,text,expected=required,depth=depth+1)
        except Gap as exc:
            if blocking_gap(exc):raise
            return owned_nominal_hole(gg,span,required)
    head=operand(before,expected);child=operand(after,'entity')
    # A declared relational head keeps its existing contract and shared
    # complement. All other heads keep an explicitly undecided relation.
    if low[cut]=='of' and isinstance(head,Ref):
        choices=head_relations(trial,head)
        if len(choices)==1:
            try:
                value=bind(trial,head,child,relation=choices[0])
                if constraints(trial,value):
                    w.__dict__.update(trial.__dict__)
                    return value
            except Gap as exc:
                if blocking_gap(exc):raise
    surface=dict(open_attachment(None,words,reason).roles)['surface']
    # The restricted operand already owns HEAD. Refer to that enclosing
    # address instead of duplicating an ever larger nominal in every child;
    # neither the semantic attachment nor a new participant is asserted.
    content=open_attachment(None,words[cut:],reason,marker=low[cut],operand=child,
                            nominal_surface=surface,attachment_scope='open',
                            owner_scope='enclosing_nominal')
    value=atom('restricted',subject=head,content=content)
    if (not constraints(trial,value) or trial.compatibility(value,expected) is False
            or trial.entities!=w.entities or trial.claims!=w.claims
            or trial.history!=w.history or trial.events!=w.events):
        raise Gap('owned_nominal_scope_incompatible')
    w.__dict__.update(trial.__dict__)
    return value


def owned_event_operand(g, words, text, *, expected='entity', depth=0):
    """Resolve a delimited event operand using the existing nominal algebra.

    Preserve nested marker and collection ownership on failure. These are
    candidate operands, not observations or evidence of their expected type.
    No new individual is accommodated. Never flatten a clause into a label.
    """
    from .language import ARTICLE, BE, HAVE, AUX, PRONOUN, FUNCTION_WORDS
    from .grounding import blocking_gap, constraints
    from .reasoning import free_vars
    from .decoding_trace import unowned_quotation
    if not words or len(words)>64 or depth>5 or unowned_quotation(words):
        raise Gap('event_operand_boundary_open')
    low=[w.lower() for w in words];w=g.w
    if low[0] in {'both','either','neither'}:
        # These delimit a coordination scope; they are not part of an
        # unknown member label. The owning predicate must bind that scope.
        raise Gap('event_operand_coordination_scope')
    # The caller delimited a role, not the meaning of a subordinate clause.
    if set(low)&({'if','unless','because','when','while','before','after','not','never','but','although','though',';'}|set(w.seed['modal_forms'])|BE|HAVE|AUX|PRONOUN|RELATIVE):
        raise Gap('event_operand_scope_open')
    scoped=owned_nominal_scope_operand(g,words,text,expected=expected,depth=depth)
    if scoped is not None:return scoped
    # An explicit article after a connective starts a new nominal member.
    # Do this before a reduced participle can consume the whole alternative
    # collection as its actor. Mixed clause/nominal scope remains unresolved.
    ops=set(low)&{'and','or'}
    if len(ops)==1 and any(low[i] in ops and low[i+1] in ARTICLE for i in range(len(low)-1)):
        op=next(iter(ops));chunks=[];start=0
        for end in [i for i,v in enumerate(low) if v in {op,','}]+[len(words)]:
            if end>start:chunks.append(words[start:end])
            elif not (end<len(words) and low[end]==op and end>0 and low[end-1]==','):
                raise Gap('event_collection_boundary_open')
            start=end+1
        if not 2<=len(chunks)<=8:raise Gap('event_collection_boundary_open')
        values=tuple(atom('member',subject=owned_event_operand(g,chunk,text,expected=expected,depth=depth+1)) for chunk in chunks)
        return atom('alternatives' if op=='or' else 'collection',content=Form(op,values))
    trial=w.fork();gg=type(g)(trial)
    try:
        value=gg.np(words,text,concept=True,as_kind=True,allow_new=False,allow_label=True,expected=expected)
        if free_vars(value) or not constraints(trial,value) or trial.compatibility(value,expected) is False or trial.entities!=w.entities or trial.claims!=w.claims:
            raise Gap('event_operand_incompatible')
        if (isinstance(value,Atom) and value.predicate=='restricted' and low[0] in ARTICLE
                and low[-1] not in w.seed['kinds'] and Ref(low[-1],'kind') not in w.kind_edges()
                and low[-1] not in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN|set(w.forms)
                and low[-1].replace('-','').isalpha()
                and any(gg.participle_base(v) is not None for v in low[1:-1])):
            # A reduced participant reading does not establish the head of
            # an unfamiliar compound ("... finding instrument"). Keep the
            # complete owned label alongside that local native alternative.
            fields=dict(open_attachment(None,words,'owned_compound_operand').roles);fields.pop('reason',None)
            pending=atom('unresolved_nominal',**fields,identity=Ref(gg.nominal_label(low[1:]),'kind'),
                         head=Ref(gg.nominal_head(low[-1]),'kind'),expected=Ref(expected,'kind'),conceptual=True)
            value=atom('restricted',subject=pending,content=open_attachment(pending,words,
                       'nominal_compound_or_participant_open',candidate=value))
        w.__dict__.update(trial.__dict__);return value
    except Gap as exc:
        if blocking_gap(exc) or str(exc)=='event_operand_incompatible':raise
        failure=exc
    # A large marked or coordinated span already has explicit smaller
    # operand boundaries. Avoid spending the whole nominal search budget
    # before exploring them.
    markers=g.open_markers()|{'of','in','on','at','by','with','through','into','from','to','for'}
    if len(words)<=12 and not set(low)&{'and','or',','} and sum(v in markers for v in low)<=1:
        trial=w.fork();gg=type(g)(trial)
        try:
            value=recursive_owned_operand(gg,words,text,expected)
            w.__dict__.update(trial.__dict__);return value
        except Gap as exc:
            if blocking_gap(exc):raise
    # Coordinate explicit operands at this role boundary, not across the
    # matrix predicate. A failed child retains its own span and uncertainty.
    ops=set(low)&{'and','or'}
    if len(ops)==1:
        op=next(iter(ops));chunks=[];start=0
        for i in [i for i,v in enumerate(low) if v in {op,','}]+[len(words)]:
            if i>start:chunks.append(words[start:i])
            elif not (i<len(words) and low[i]==op and i>0 and low[i-1]==','):raise failure
            start=i+1
        if 2<=len(chunks)<=8:
            values=[]
            for chunk in chunks:
                try:value=owned_event_operand(g,chunk,text,expected=expected,depth=depth+1)
                except Gap as exc:
                    if blocking_gap(exc):raise
                    value=owned_nominal_hole(g,chunk,expected)
                values.append(atom('member',subject=value))
            return atom('alternatives' if op=='or' else 'collection',content=Form(op,tuple(values)))
    # A marked nominal may include an unresolved process or source/result
    # relationship. Keep the independently owned head and marker, never a
    # guessed relation. A bounded child may itself own another marked role.
    markers=g.open_markers()|{'of','in','on','at','by','with','through','into','from','to','for'}
    start=1 if low[0] in ARTICLE else 0
    cuts=[i for i in range(start+1,len(words)-1) if low[i] in markers]
    if cuts:
        i=cuts[0]
        try:head=owned_event_operand(g,words[:i],text,expected=expected,depth=depth+1)
        except Gap as exc:
            if blocking_gap(exc):raise
            head=None
        if head is not None:
            try:child=owned_event_operand(g,words[i+1:],text,depth=depth+1)
            except Gap as exc:
                if blocking_gap(exc):raise
                child=open_attachment(None,words[i+1:],'event_operand_open:'+str(exc))
            return atom('restricted',subject=head,content=open_attachment(head,words[i:],
                        'event_operand_attachment_open',marker=low[i],operand=child))
    raise failure


def event_marker_inventory(g):
    """The marked-operand inventory shared by event recovery and frontiers."""
    return g.open_markers()|{'by','through','into','from','to','with','for','in','on','at','over'}


def event_frequency_modifier(g,words):
    """Retain an exact multiplicative frequency without asserting occurrences.

    ``repeated_action`` has no exact-count role, so the source-owned open
    modifier carries the existing frequency dimension and a typed Number.
    Only a complete one-token expression qualifies: comparative/multiplicative
    phrases such as ``twice as large`` and ``twice the price`` stay outside.
    """
    if len(words)!=1:return None
    surface=words[0].lower();count=g.w.seed.get('multiplicative_frequencies',{}).get(surface)
    if count is None:return None
    return open_attachment(None,words,'event_frequency_open',
                           property=Ref('frequency','kind'),count=Number(count))


def split_event_frequency(g,words):
    """Separate an event-frequency token before nominal argument decoding.

    A trailing token, or one immediately before an explicit event marker, is
    an event modifier candidate. Exactly one candidate is removed; ambiguous
    repetitions and quotation/scope-bearing spans retain the ordinary failure.
    """
    from .decoding_trace import unowned_quotation
    if not words or unowned_quotation(words):return None
    low=[w.lower() for w in words];markers=event_marker_inventory(g)
    cuts=[i for i,word in enumerate(low)
          if word in g.w.seed.get('multiplicative_frequencies',{})
          and (i+1==len(words) or low[i+1] in markers)]
    if len(cuts)!=1:return None
    i=cuts[0];modifier=event_frequency_modifier(g,words[i:i+1])
    if modifier is None:return None
    return i,modifier


def event_marked_arguments(g, words, text):
    """Retain explicit marked operands without choosing their native roles."""
    from .language import BE,HAVE,AUX,PRONOUN
    low=[w.lower() for w in words]
    if not words:raise Gap('event_argument_missing')
    markers=event_marker_inventory(g)
    # An 'of' phrase belongs to the preceding nominal. Multiple other
    # markers may belong to the same nominal or to the action: retain the
    # first marked span as a single owned attachment, not a flat role guess.
    i=next((j for j in range(len(words)-1) if low[j] in markers and (low[j]!='of' or j==0)),None)
    if i is None:return {'object':owned_event_operand(g,words,text)}
    if any(v in BE|HAVE|AUX|PRONOUN|RELATIVE for v in low[i+1:]):
        raise Gap('event_attachment_scope_open')
    roles={}
    if i:roles['object']=owned_event_operand(g,words[:i],text)
    try:
        value=owned_event_operand(g,words[i+1:],text)
        from .grounding import constraints
        if not constraints(g.w,value):raise Gap('event_marked_operand_incomplete')
    except Gap as exc:
        from .grounding import blocking_gap
        # An exhausted or ambiguous child must not choose an identity.
        # Its exact marked span survives; the action core is independent.
        # Retain the marked operand even if a nested count/descriptor cannot
        # close; it remains an explicit dependency, not a typed value.
        span=words[i+1:];ls=[w.lower() for w in span]
        from .language import ARTICLE,FUNCTION_WORDS
        # The marker owns this entire nominal even when a quantity,
        # coordination or modifier cannot close. Keep a typed pending
        # operand, not an invalid collection of proposition-valued holes.
        # Its head remains a question and its exact source is immutable.
        bounded=(2<=len(span)<=32 and ls[0] in ARTICLE and ls[-1].replace('-','').isalpha()
                 and ls[-1] not in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN|set(g.w.seed['modal_forms'])
                 and not set(ls)&(BE|HAVE|AUX|RELATIVE|{'not','never','if','unless','when','while','because',';', '"'}|set(g.w.seed['modal_forms'])))
        if bounded:
            raw=dict(open_attachment(None,span,'owned_marked_nominal').roles)
            raw.pop('reason',None)
            value=atom('unresolved_nominal',**raw,identity=Ref(' '.join(ls[1:]),'kind'),
                       head=Ref(g.nominal_head(ls[-1]),'kind'),expected=Ref('entity','kind'),conceptual=True)
        else:value=open_attachment(None,span,'event_marked_operand_open:'+str(exc),resolution_status=exc.detail.get('resolution_status','open'))
    roles['attachment']=atom('marked_argument',marker=low[i],value=value)
    return roles


def passive_marked_head(g, words, *, outer=False):
    """Locate an owned passive candidate without assigning its action sense.

    A BY operand can delimit an unfamiliar irregular form. Other markers
    require a known participle or productive participial shape. Known nouns,
    properties and non-completed verb forms keep their existing decoders.
    The caller must retain the original voice/attachment guard.
    """
    from .language import BE,FUNCTION_WORDS
    seed=g.w.seed
    low=[word.lower() for word in words];i=0
    if outer and low and low[0] in seed.get('modal_forms',{}):
        i=2 if low[1:2]==['not'] else 1
    if i>=len(low) or low[i] not in BE:return None
    i+=1
    if outer and low[i:i+1]==['not']:i+=1
    if low[i:i+1]==['also']:i+=1
    if i+2>=len(low):return None
    surface,marker=low[i],low[i+1]
    if not surface.isalpha() or marker not in g.open_markers()|{'by','through','to','with','from','in','on','at'}:return None
    known=surface in seed.get('passive_forms',()) or surface in seed.get('completed_forms',())
    if not known and (surface.endswith('ing') or surface in FUNCTION_WORDS or surface in seed['properties']
            or surface in seed['kinds'] or surface in g.w.forms
            or surface in seed.get('discourse_adverbs',{})
            or surface in seed.get('relative_temporal_adverbs',{})):return None
    return i if known or marker=='by' or surface.endswith(('ed','en')) else None


def passive_method_shape(g, words, *, outer=False):
    """A finite passive owns its following BY + participial operand."""
    i=passive_marked_head(g,words,outer=outer)
    if i is None or i+3>=len(words) or words[i+1].lower()!='by':return None
    method=words[i+2].lower()
    if not method.isalpha() or not method.endswith('ing'):return None
    return i,i+2


def passive_method_predicate(g, owner, words, text):
    """Retain a native method with a scoped, explicitly hypothetical actor.

    A passive patient does not fill the omitted actor role. Compatible native
    method/USE composition is kept under this exact ownership obligation; it
    cannot create an actor, perform an event or choose an instrument branch.
    """
    shape=passive_method_shape(g,words)
    if shape is None:return None
    from .language import BE,HAVE,AUX,PRONOUN
    from .grounding import blocking_gap,constraints
    from .reasoning import free_vars
    from .decoding_trace import unowned_quotation
    low=[v.lower() for v in words];i,j=shape
    if (not getattr(g.w,'active_reading',False) or g.w.chronological or len(words)>80
            or unowned_quotation(words) or set(low[j:])&
            (BE|HAVE|AUX|PRONOUN|RELATIVE|set(g.w.seed['modal_forms'])|
             {'not','never','if','unless','because','when','while','before','after','but','although','though',';'})):
        return None
    before=g.w.fork();trial=before.fork();gg=type(g)(trial)
    actor=Var('@method_actor','entity');method_words=words[j:]
    instrument_cuts=[k for k in range(1,len(method_words)-1) if method_words[k].lower()=='using']
    if len(instrument_cuts)>1:return None
    method_end=instrument_cuts[0] if instrument_cuts else len(method_words)
    core_words=method_words[:method_end]
    surface=low[i];verb=gg.participle_base(core_words[0].lower())
    tokens=([verb]+core_words[1:]) if verb is not None else core_words
    try:
        try:method=gg.pred(actor,tokens,text,scoped=True)
        except Gap as exc:method=recover_event_predicate(gg,actor,tokens,text,exc)
        instrument=None
        if instrument_cuts:
            instrument=owned_event_operand(gg,method_words[method_end+1:],text)
            using=trial.seed.get('gerunds',{}).get('using')
            if using is None:raise Gap('method_instrument_contract_open')
            key='\0method_instrument:'+str(len(trial.bound_refs));trial.bound_refs[key]=instrument
            try:usage=gg.pred(actor,[using,key],text,scoped=True)
            finally:trial.bound_refs.pop(key,None)
            method=Form('means',(qualified(method),qualified(usage)))
        matrix=atom('unresolved_action',surface=surface,patient=owner)
        native=matrix;domain=Ref('entity','kind')
        frame=trial.forms.get(surface);spec=trial.seed['frames'].get(frame,{})
        # Reuse an already declared completed surface and its ordinary role
        # contract. An unfamiliar participle remains the original open action.
        if (surface in trial.seed.get('completed_forms',()) and
                set(spec.get('roles',{}))=={'subject','object'} and spec.get('pattern')==['object']):
            native=atom(frame,subject=actor,object=owner)
            trial.check_frame(native);domain=Ref(spec['roles']['subject'],'kind')
        candidate=Form('exists',(Form('means',(qualified(native),qualified(method))),),actor,domain)
        fields={'content':matrix,'candidate':candidate,'marker':'by'}
        if instrument is not None:fields['operand']=instrument
        node=open_attachment(owner,words,'passive_method_controller_open',**fields)
        if (free_vars(node)-free_vars(owner) or not constraints(trial,node) or trial.entities!=before.entities
                or trial.claims!=before.claims or trial.history!=before.history or trial.events!=before.events):
            raise Gap('passive_method_scope_unresolved')
        g.w.__dict__.update(trial.__dict__)
        return Form('past',(node,)) if low[0] in {'was','were'} and surface not in trial.seed.get('passive_forms',()) else node
    except Gap as exc:
        g.w.__dict__.update(before.__dict__)
        if blocking_gap(exc):raise
        return None


def owned_passive_matrix(g, words, text):
    """Let bounded native roles own their local conjunctions before clauses.

    This does not relax mixed Boolean clause ambiguity or nominal OF ownership.
    The finite predicate supplies the fallback's actual subject-role boundary.
    """
    if not getattr(g.w,'active_reading',False) or g.w.chronological:return None
    cuts=[i for i in range(1,len(words)-4) if passive_method_shape(g,words[i:],outer=True)]
    if not cuts:return None
    # A modal and its BE complement are the same predicate boundary.
    start=min(cuts)
    if any(i>start+2 for i in cuts):return None
    before=g.w.fork();trial=before.fork();gg=type(g)(trial)
    try:
        try:node,occ=gg.clause(words,text)
        except Gap as exc:
            from .grounding import blocking_gap
            from .language import ARTICLE
            if blocking_gap(exc):raise
            trial=before.fork();gg=type(g)(trial)
            prefix=words[:start];labels=[];begin=0
            for end in [i for i,v in enumerate(prefix) if v.lower() in {'and','or',','}]+[len(prefix)]:
                part=[v.lower() for v in prefix[begin:end]];begin=end+1
                if part:labels.append(' '.join(part[1:] if part[0] in ARTICLE else part))
            if any(trial.candidates(label) for label in labels):raise Gap('passive_subject_identity_open')
            # This recovery belongs to a finite native role, not to every
            # apparent nominal conjunction. In particular an existing OF
            # head must still get the opportunity to own its whole collection.
            owner=owned_event_operand(gg,prefix,text)
            node,occ=gg.anchored(owner,words[start:],text)
        from .grounding import constraints
        if (occ or not any(a.predicate=='unresolved_fragment' and
                dict(a.roles).get('reason')=='passive_method_controller_open' for a in atoms(node))
                or not constraints(trial,node) or trial.entities!=before.entities
                or trial.claims!=before.claims or trial.history!=before.history or trial.events!=before.events):
            raise Gap('passive_matrix_scope_unresolved')
        g.w.__dict__.update(trial.__dict__);return node,False
    except Gap as exc:
        g.w.__dict__.update(before.__dict__)
        from .grounding import blocking_gap
        if blocking_gap(exc):raise
        return None


def recover_event_predicate(g, owner, words, text, failure):
    """Continue native action construction at an already bound predicate.

    Only used after the ordinary decoder fails. Scope and literal role
    conflicts are not recoverable by guessing; unknown attachments stay
    owned by their action. Reuse the normal frame decoder for every known
    action core, and the native unresolved-action representation otherwise.
    """
    from .language import BE, HAVE, AUX, PRONOUN, FUNCTION_WORDS, ARTICLE, alternate_frames
    from .grounding import blocking_gap, constraints
    from .decoding_trace import unowned_quotation
    from .reasoning import free_vars
    w=g.w;low=[v.lower() for v in words]
    if (not getattr(w,'active_reading',False) or w.chronological or not 2<=len(words)<=80
            or blocking_gap(failure) or unowned_quotation(words) or
            str(failure).startswith(('literal_kind_mismatch','incompatible_roles','lexical_role_conflict','lexical_action_domain_unresolved','conflicting_action_adjunct','duplicate_action_adjunct'))):
        raise failure
    # Don't reinterpret a failed negative, modal or attributed envelope as
    # an affirmative action. An already owned modal child uses pred itself.
    if set(low)&({'not','never','if','unless','because','when','while','before','after','but','although','though',';'}|set(w.seed['modal_forms'])):raise failure
    if low[0] in BE and len(low)>3 and low.count('to')==1 and 'enough' in low:
        i=low.index('enough');j=low.index('to')
        if i==2 and j==3 and low[1].isalpha() and j+1<len(low):
            trial=w.fork();gg=type(g)(trial)
            condition=gg.pred(owner,words[:i],text,scoped=True)
            try:body=gg.pred(owner,words[j+1:],text,scoped=True)
            except Gap as exc:body=recover_event_predicate(gg,owner,words[j+1:],text,exc)
            node=open_attachment(owner,words,'event_degree_capability_open',condition=condition,content=Form('capable',(body,)))
            if constraints(trial,node) and trial.entities==w.entities and trial.claims==w.claims:
                w.__dict__.update(trial.__dict__);return node
    if low[0] in BE and len(low)>2:
        # Passive/participial or property attachment: no asserted agent,
        # event occurrence, direction or equivalence to a known frame.
        i=passive_marked_head(g,words)
        if i is not None:
            head=low[i];tail=words[i+1:]
            trial=w.fork();gg=type(g)(trial)
            roles=event_marked_arguments(gg,tail,text)
            body=atom('unresolved_action',surface=head,patient=owner,**roles)
            node=open_attachment(owner,words,'event_voice_open',content=body)
            if constraints(trial,node) and trial.entities==w.entities and trial.claims==w.claims:
                w.__dict__.update(trial.__dict__)
                return Form('past',(node,)) if low[0] in {'was','were'} else node
        if low[1]=='both' and 'and' in low[2:] and 'or' not in low[2:]:
            trial=w.fork();gg=type(g)(trial)
            value=owned_event_operand(gg,words[2:],text)
            if isinstance(value,Atom) and value.predicate=='collection' and trial.entities==w.entities and trial.claims==w.claims:
                w.__dict__.update(trial.__dict__)
                fields={'operand':value}
                # The collection explicitly fills the same nominal role.
                # Its known restricted head can be applied conditionally,
                # with the full unknown restriction remaining the guard.
                if isinstance(owner,Atom) and owner.predicate=='restricted':
                    from .relational import classify
                    head=dict(owner.roles).get('subject')
                    if isinstance(head,Ref) and head.sort=='kind':
                        try:
                            candidate=classify(g.w,value,head)
                            if constraints(g.w,candidate):fields['candidate']=candidate
                        except Gap:pass
                return open_attachment(owner,words,'event_nominal_equivalence_open',**fields)
        # A bounded BE + known participle frontier keeps one open action when a
        # modifier span precedes its marked operand. The seed frame of the same
        # surface is never adopted, and an ordinary adjective has no passive
        # participle identity.
        k=1
        if low[k:k+1]==['also']:k+=1
        participle=low[k] if k<len(low) else None
        if (participle is not None and participle in w.seed.get('passive_forms',())
                and participle not in w.seed['properties']
                and participle not in w.seed['kinds']
                and not participle.endswith('ing') and k+2<len(low)):
            markers=event_marker_inventory(g)
            boundary=next((j for j in range(k+2,len(low)) if low[j] in markers),None)
            if boundary is not None:
                trial=w.fork();gg=type(g)(trial)
                try:
                    arguments=event_marked_arguments(gg,words[boundary:],text)
                    if set(arguments)!={'attachment'}:
                        raise Gap('event_frontier_attachment_open')
                    from .reasoning import free_vars
                    modifier_words=words[k+1:boundary]
                    modifier=(event_frequency_modifier(gg,modifier_words)
                              or open_attachment(owner,modifier_words,'event_modifier_open'))
                    body=atom('unresolved_action',surface=participle,patient=owner,
                              modifier=modifier,attachment=arguments['attachment'])
                    node=open_attachment(owner,words,'event_voice_open',content=body)
                    if (free_vars(node)-free_vars(owner) or not constraints(trial,node)
                            or trial.entities!=w.entities or trial.claims!=w.claims
                            or trial.history!=w.history or trial.events!=w.events):
                        raise Gap('event_frontier_scope_open')
                    w.__dict__.update(trial.__dict__)
                    return Form('past',(node,)) if low[0] in {'was','were'} else node
                except Gap as exc:
                    if blocking_gap(exc):raise
        raise failure
    head=low[0];tail=words[1:];frame=w.forms.get(head)
    if head in HAVE|AUX|PRONOUN|FUNCTION_WORDS or not head.isalpha() or head in w.seed['properties']:raise failure
    if (frame is None and len(tail)==3 and [v.lower() for v in tail[1:]] in (['one','another'],['each','other'])
            and tail[0].isalpha() and tail[0].lower() not in BE|HAVE|AUX|PRONOUN|set(w.seed['modal_forms'])):
        reciprocal=open_attachment(owner,tail[1:],'reciprocal_domain_open',domain=owner)
        return atom('unresolved_action',surface=head,subject=owner,
                    attachment=atom('marked_argument',marker=tail[0].lower(),value=reciprocal))
    # An explicitly repeated time unit is a cadence, not action duration.
    cadence=None
    if len(tail)>2 and low[-2]=='each':
        try:
            from .quantities import canonical
            amount=canonical(g.quantity(['1',words[-1]]))
            if isinstance(amount,Number) and amount.unit=='s':
                cadence=open_attachment(owner,words[-2:],'event_cadence_open',interval=amount);tail=tail[:-2]
        except Gap:pass
    if not tail:raise failure
    trial=w.fork();gg=type(g)(trial)
    if frame is not None:
        if alternate_frames(w.seed,head,frame):raise failure
        # Known frame: try each explicit attachment boundary in the same
        # valency. Distinct possible core meanings remain alternatives.
        markers=gg.open_markers()|{'by','through','into','with','for','in','on','at','from','to'}
        cuts=[j for j in range(len(tail)-1) if tail[j].lower() in markers]
        candidates=[]
        for j in cuts[:8]:
            branch=w.fork();bg=type(g)(branch)
            try:
                base=bg.frame_arguments(owner,frame,tail[:j],text,False,True,surface=head)
                if not constraints(branch,base) or branch.entities!=w.entities or branch.claims!=w.claims:continue
                arguments=event_marked_arguments(bg,tail[j:],text)
                if set(arguments)!={'attachment'}:continue
                node=open_attachment(owner,words,'native_event_attachment_open',content=base,attachment=arguments['attachment'])
                # A bare infinitive with its own explicit nominal argument
                # supplies a purpose boundary even when its verb is unknown.
                # Keep the matrix frame factive and the goal intended. Only
                # use an independently decoded descriptive core with no TO
                # role; otherwise retain the original ambiguous attachment.
                spec=branch.seed['frames'][frame]
                suffix=[v.lower() for v in tail[j:]]
                if (isinstance(owner,Ref) and owner.sort=='kind' and isinstance(base,Atom)
                        and base.predicate==frame and not spec.get('effects')
                        and len(suffix)>=4 and suffix[0]=='to' and suffix[2] in ARTICLE
                        and suffix[1].isalpha() and suffix[1] not in branch.forms
                        and suffix[1] not in BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS|set(branch.seed['kinds'])|set(branch.seed['properties'])
                        and 'to' not in spec.get('marked_roles',{})
                        and not any('to' in v.get('markers',()) for v in spec.get('adjuncts',{}).values())
                        and not any(isinstance(v,list) and 'to' in v for v in spec['pattern'])):
                    goal_branch=branch.fork();goal_decoder=type(g)(goal_branch)
                    try:
                        goal=atom('unresolved_action',surface=suffix[1],subject=owner,
                                  **event_marked_arguments(goal_decoder,tail[j+2:],text))
                        from .composition import purpose_content
                        purpose=purpose_content(base,goal)
                        if (constraints(goal_branch,purpose) and goal_branch.entities==w.entities
                                and goal_branch.claims==w.claims and goal_branch.events==w.events
                                and goal_branch.history==w.history):
                            node,branch=purpose,goal_branch
                    except Gap as exc:
                        if blocking_gap(exc):raise
                candidates.append((node,branch))
            except Gap as exc:
                if blocking_gap(exc):raise
        if cadence is not None and not candidates:
            try:
                base=gg.frame_arguments(owner,frame,tail,text,False,True,surface=head)
                if constraints(trial,base) and trial.entities==w.entities and trial.claims==w.claims:
                    candidates.append((open_attachment(owner,words,'native_event_attachment_open',content=base,attachment=cadence),trial))
            except Gap as exc:
                if blocking_gap(exc):raise
        if len({n for n,_ in candidates})!=1:raise failure
        node,trial=candidates[0]
    else:
        # Unknown finite predicate: retain the same native roles used by
        # existing open-action models. A marked attachment stays unassigned.
        if not cadence and not any(t.lower() in gg.open_markers()|{'and','or',','} for t in tail):raise failure
        roles=event_marked_arguments(gg,tail,text)
        node=atom('unresolved_action',surface=head,subject=owner,**roles)
        if cadence is not None:node=open_attachment(owner,words,'native_event_attachment_open',content=node,attachment=cadence)
    if free_vars(node)-free_vars(owner) or not constraints(trial,node) or trial.entities!=w.entities or trial.claims!=w.claims or trial.events!=w.events or trial.history!=w.history:raise failure
    w.__dict__.update(trial.__dict__)
    # A recovered attachment does not erase the matrix verb's explicit past
    # tense. An unresolved wrapper is not an executable occurrence, so keep
    # its known native core inside the same historical envelope instead of
    # leaving occurrence=True on a fragment that cannot own an event.
    if frame is not None and head in w.seed.get('completed_forms',()):
        return Form('past',(node,))
    return node
