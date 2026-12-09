"""Owned portions retain their material without inventing the whole object.

The native descriptor is independent of a language's unit words. A positive
possession of a portion can expose its kind-valued content, not possession of
a particular whole or an existential witness of that whole's category.
"""
from .model import Atom, Form, Ref, atom, encode


def operand(g, words, text, *, query=False):
    from .language import ARTICLE, FUNCTION_WORDS, BE, HAVE, AUX, PRONOUN
    from .lexical_reconciliation import rank_labels, record_selection, MIN_SCORE
    from .world import Gap
    low=[str(word).lower() for word in words]
    if not low or 'of' not in low:return None
    cut=low.index('of')
    if cut<1 or cut+1>=len(low):return None
    prefix=words[:cut];labels=low[:cut]
    if labels[0] in ARTICLE:prefix=prefix[1:];labels=labels[1:]
    if not labels:return None
    units=g.w.seed.get('portion_units',{})
    candidates=rank_labels(labels[-1],units)
    candidates=[row for row in candidates if row['score']>=MIN_SCORE]
    if not candidates:return None
    best=candidates[0]
    if len(candidates)>1 and best['score']-candidates[1]['score']<.06:
        raise Gap('portion_unit_ambiguous',{'resolution_status':'ambiguous'})
    modifiers=labels[:-1]
    reserved=FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN|set(g.w.seed['modal_forms'])
    if (len(modifiers)>4 or any(word in reserved or not word.replace('-','').isalpha()
                              for word in modifiers)):
        return None
    nonintersective=[]
    for word in modifiers:
        choices=rank_labels(word,g.w.seed.get('non_head_modifiers',()))
        if choices:nonintersective.append(choices[0])
        elif word.startswith(('non-','pseudo-')):
            nonintersective.append({'source':word,'target':word,'score':1.,
                                   'basis':'negative_prefix','approximate':False})
    # An OF complement has its own nominal boundary. Do not absorb a finite
    # clause, purpose or later prepositional attachment into the material.
    tail=words[cut+1:]
    attachment=None
    attachment_cut=next((i for i,word in enumerate(tail) if i>0 and word.lower() in {'for','with','in','on','at'}),None)
    if attachment_cut is not None:
        attachment=tail[attachment_cut:];tail=tail[:attachment_cut]
    explicit_single=(len(tail)==1 and tail[0].isalpha()
                     and tail[0].lower() not in reserved)
    if not explicit_single and not g.nominal_boundary(tail,open_label=True):return None
    # A portion can refer to a particular previously introduced whole. Its
    # complement keeps the ordinary graded reference resolver; coercing an
    # existing name to a kind would both lose that whole's identity and
    # fabricate a class-valued content projection. An indefinite complement
    # still names a category and never selects one of its current instances.
    tail_low=[str(word).lower() for word in tail]
    bare=tail_low[1:] if tail_low[0] in ARTICLE else tail_low
    label=' '.join(bare)
    particular=(tail_low[0] not in {'a','an'} and
                bool(g.w.candidates(label) or g.w.designations(label)))
    value=g.np(tail,text,query=query,as_kind=not particular,concept=True,
               allow_new=False,allow_label=True)
    portion=atom('portion_of',content=value,unit=Ref(units[best['target']],'portion_unit'))
    record_selection(g.w,{**best,'category':'portion_unit','role_conditioned':True})
    if nonintersective:
        # A possible FAKE/IMAGINARY/etc. reading changes whether the noun
        # itself is asserted. Keep the entire source and lexical hypothesis
        # under an opaque operand gap, not an intersective restriction from
        # which possession of actual material could be projected.
        from .reading import open_attachment
        for selection in nonintersective:
            record_selection(g.w,{**selection,'category':'portion_modifier','role_conditioned':True})
        return open_attachment(portion,words,'portion_nonintersective_open')
    if modifiers or attachment:
        from .reading import open_attachment
        restrictions=[]
        if modifiers:restrictions.append(open_attachment(portion,prefix[:-1],'portion_modifier_open'))
        if attachment:restrictions.append(open_attachment(portion,attachment,'portion_attachment_open'))
        restriction=restrictions[0] if len(restrictions)==1 else Form('and',tuple(restrictions))
        return atom('restricted',subject=portion,content=restriction)
    return portion


def content(value):
    """Read a portion's native content; arbitrary OF/containment is excluded."""
    if isinstance(value,Atom) and value.predicate=='restricted':
        fields=dict(value.roles);restriction=fields.get('content')
        restrictions=restriction.args if isinstance(restriction,Form) and restriction.op=='and' else (restriction,)
        if not all(isinstance(item,Atom) and item.predicate=='unresolved_fragment'
                   and dict(item.roles).get('reason') in {'portion_modifier_open','portion_attachment_open'}
                   for item in restrictions):
            return None
        value=fields.get('subject')
    if not isinstance(value,Atom) or value.predicate!='portion_of':return None
    fields=dict(value.roles)
    if set(fields)!={'content','unit'}:return None
    unit=fields['unit'];material=fields['content']
    if not isinstance(unit,Ref) or unit.sort!='portion_unit':return None
    # A category operand describes some content. A particular whole is not
    # interchangeable with its portion, and a counted/quantified whole keeps
    # its original scope rather than being weakened here.
    return material if isinstance(material,Ref) and material.sort=='kind' else None


def owned_rows(world, at):
    from .situations import active_constituents, active_occurrence_dependencies
    from .reasoning import free_vars

    def positives(node, path=(), depth=0):
        if depth>16:return
        if isinstance(node,Form):
            if node.op in {'and','contrast'}:
                for index,child in enumerate(node.args):yield from positives(child,(*path,index),depth+1)
            elif node.op=='past' and node.var is None and len(node.args)==1:
                yield from positives(node.args[0],(*path,0),depth+1)
            return
        if not isinstance(node,Atom):return
        fields=dict(node.roles)
        if node.predicate=='qualified' and fields.get('occurrence') is False:
            yield from positives(fields.get('content'),(*path,'content'),depth+1)
        elif node.predicate=='has' and set(fields)=={'subject','object'}:
            material=content(fields['object'])
            if material is not None and not free_vars(fields['subject']):
                yield path,atom('has',subject=fields['subject'],object=material),fields['object']

    for source,record in getattr(world,'active_roots',{}).items():
        for address,part,deps,preferred,scope in active_constituents(world,source,record,at=at):
            for path,node,portion in positives(part,address):
                checked=active_occurrence_dependencies(world,source,record,path,deps,at)
                if checked is None:continue
                dependencies,_=checked
                if scope is not None:node=atom('described_part',content=node,context=scope[1])
                yield node,dependencies,'active_owned_portion_content',{
                    'source':source,'address':path,'trace':record['trace'],
                    'reference_preferred':True,
                    'portion_content':{'operand':encode(portion),
                        'semantics':'some_kind_content_not_whole_instance'}}
