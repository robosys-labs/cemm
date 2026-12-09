"""Category examples use native classification with their original force.

Explicit example syntax licenses labels and distributes over the offered
examples. An alternative list of possible examples is not an assertion that
particular objects exist, nor that a named individual has every property.
"""
from .model import Atom, Form, Ref, atom


def _category(g, words, text, *, plural=False):
    from .language import ARTICLE, FUNCTION_WORDS, BE, HAVE, AUX, PRONOUN
    from .world import Gap
    low=[str(word).lower() for word in words]
    bare=words[1:] if low and low[0] in ARTICLE else words
    lows=[str(word).lower() for word in bare]
    if (not bare or len(bare)>4 or any(word in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN|{'not'}
                                      or word in g.w.seed['modal_forms'] for word in lows)
            or not all(word.replace('-','').isalpha() for word in lows)):
        raise Gap('example_category_boundary_open')
    # Explicit category enumeration, rather than capitalization or a frame's
    # expected role, supplies this kind-valued nominal address.
    if g.w.candidates(' '.join(lows)):raise Gap('example_instance_scope_open')
    label=g.kind(words,allow_label=True)
    if plural and g.singular(lows[-1])!=lows[-1]:
        parts=label.split();parts[-1]=g.singular(parts[-1]);label=' '.join(parts)
    return Ref(label,'kind')


def _members(g, words, text, category, *, possible=False, frequency='unspecified', inclusion=False):
    from .reading import open_attachment
    from .world import Gap
    from .relational import classify
    pieces=[];start=0;level=0
    for index,word in enumerate(words):
        if word=='(':level+=1
        elif word==')':level-=1
        if level==0 and str(word).lower() in {',','and','or'}:
            if index>start:pieces.append(words[start:index])
            start=index+1
    if start<len(words):pieces.append(words[start:])
    if not 1<=len(pieces)<=16:raise Gap('example_list_budget')
    nodes=[]
    for piece in pieces:
        trial=g.w.fork();gg=type(g)(trial)
        try:
            member=_category(gg,piece,text)
            from .language import ARTICLE
            from .lexical_reconciliation import rank_labels
            bare=piece[1:] if piece and piece[0].lower() in ARTICLE else piece
            literal=' '.join([*(str(word).lower() for word in bare[:-1]),gg.singular(str(bare[-1]).lower())])
            selected=rank_labels(' '.join(str(word).lower() for word in bare),(member.name,),
                                 plurals=trial.seed.get('plurals',{}))
            # An offered example can introduce a new class name. Keep its
            # literal lexical identity alongside a plausible known spelling;
            # e.g. PLANES may be a new PLANE or a slip for PLANETS. Neither
            # alternative becomes a permanent alias or an asserted type.
            alternatives=((Ref(literal,'kind'),member) if selected and selected[0]['approximate']
                          and literal!=member.name else (member,))
            # Under an explicit possibility the relation is a possible class
            # membership, not an unconditional taxonomy edge.
            meanings=[]
            for candidate in alternatives:
                if possible:node=Form('possible',(atom('isa',subject=candidate,kind=category),))
                elif inclusion:node=atom('included_example',owner=category,example=candidate,
                                         frequency=Ref(frequency,'frequency'))
                else:node=classify(trial,candidate,category,example_frequency=Ref(frequency,'frequency'))
                meanings.append(node)
            node=(meanings[0] if len(meanings)==1 else open_attachment(category,piece,
                'interpretation_alternatives',content=Form('or',tuple(meanings)),
                obligation='offered_name_or_spelling_guess'))
        except Gap as exc:
            node=open_attachment(category,piece,'example_member_open:'+str(exc))
            if possible:node=Form('possible',(node,))
        else:g.w.__dict__.update(trial.__dict__)
        nodes.append(node)
    return nodes[0] if len(nodes)==1 else Form('and',tuple(nodes))


def source(g, words, text):
    from .world import Gap
    from .lexical_reconciliation import rank_labels, record_selection
    if not getattr(g.w,'active_reading',False) or g.w.chronological:return None
    low=[str(word).lower() for word in words]
    if len(low)<5:return None
    # A complete explicit example cue is needed. A bare LIKE comparison, a
    # container that includes an item, or an unknown INCLUDING attachment
    # does not establish category membership.
    cues=[]
    for i in range(1,len(low)-2):
        head=rank_labels(low[i],('things','something'))
        comparison=rank_labels(low[i+1],('like',))
        if head and comparison:cues.append((i,2,(head[0],comparison[0])))
    if len(cues)!=1:return None
    cue,size,cue_receipts=cues[0];prefix=low[:cue];frequency='unspecified'
    if any(word in {'not','never','if','unless','because','although'} for word in prefix):return None
    for row in cue_receipts:
        record_selection(g.w,{**row,'category':'exemplification_cue'})
    if len(prefix)>=3 and prefix[-2:] in (['may','be'],['might','be'],['can','be'],['could','be']):
        category=_category(g,words[:cue-2],text)
        return _members(g,words[cue+size:],text,category,possible=True),False
    if not prefix:return None
    forms=g.w.seed.get('example_inclusion_forms',{})
    matches=rank_labels(prefix[-1],forms,verbs=True)
    if not matches:return None
    end=cue-1
    frequencies=g.w.seed.get('example_frequency_forms',{})
    frequency_matches=rank_labels(prefix[end-1],frequencies) if end>0 else []
    if frequency_matches:
        selected=frequency_matches[0]
        frequency=frequencies[selected['target']];end-=1
        record_selection(g.w,{**selected,'category':'example_frequency'})
    if end<1:return None
    subject=words[:end];subject_low=low[:end]
    # Singular extensional noun phrases and named participants do not denote
    # class extensions. They retain content-inclusion examples directly.
    from .language import ARTICLE
    extensional=subject_low[0] in ARTICLE or bool(g.w.candidates(' '.join(subject_low)))
    explicit=False
    selector_start=1 if subject_low[0]=='the' else 0
    if len(subject)>selector_start+2 and subject_low[selector_start+1]=='of':
        selectors=rank_labels(subject_low[selector_start],g.w.seed.get('example_category_heads',()))
        if selectors:
            explicit=True;extensional=False;subject=subject[selector_start+2:]
            record_selection(g.w,{**selectors[0],'category':'example_category_selector'})
    category=(g.np(subject,text,allow_new=True,subject=True) if extensional else
              _category(g,subject,text,plural=True))
    node=_members(g,words[cue+size:],text,category,frequency=frequency,inclusion=extensional)
    if not explicit and not extensional:
        # Bare plurals permit both class enumeration and distributed content
        # inclusion ("computers include processors"). Frequency does not
        # settle that distinction. Retain both source-owned interpretations;
        # choosing a convenient query must not create a taxonomy edge.
        from .reading import open_attachment
        other=_members(g,words[cue+size:],text,category,frequency=frequency,inclusion=True)
        node=open_attachment(category,words,'interpretation_alternatives',
            content=Form('or',(node,other)),obligation='class_or_content_inclusion')
    # Tense belongs to the selected lexical meaning, including a spelling
    # guess. Comparing the original token would silently make INCLDUED current.
    if forms[matches[0]['target']]=='past':node=Form('past',(node,))
    record_selection(g.w,{**matches[0],'category':'exemplification','role_conditioned':True})
    return node,False


def classification_modal(world, subject, content, surface):
    """Kind-to-kind CAN/MAY BE selects possibility, not agent capability."""
    if surface not in world.seed.get('classification_possibility_forms',()):return None
    from .nominals import is_pending
    conceptual=(isinstance(subject,Ref) and subject.sort=='kind'
                or is_pending(subject) and dict(subject.roles).get('conceptual') is True)
    if not conceptual:return None
    if not isinstance(content,Atom) or content.predicate!='isa':return None
    fields=dict(content.roles)
    if fields.get('subject')!=subject or not isinstance(fields.get('kind'),Ref) or fields['kind'].sort!='kind':return None
    return 'possible'
