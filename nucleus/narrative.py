"""Source-owned counted groups and bounded plural discourse reference.

A counted group is one addressable description. Its cardinality does not
manufacture individual witnesses; only an explicit list introduces names.
The group inventory is reconstructed from positive native source meanings,
with temporal scope and exact source dependencies retained.
"""
from .model import Atom, Form, Number, Ref, Var, atom, encode
from .world import Gap


def install_seed(seed):
    contracts = {
        'narrative_group': {
            'roles': {'identity': 'sort:group', 'kind': 'sort:kind'},
            'returns_from': 'kind', 'concept_operand': True, 'grounding_required': True,
        },
        'group_member': {
            'roles': {'group': 'entity', 'subject': 'entity'},
            'returns_from': 'subject', 'grounding_required': True,
        },
    }
    for name, spec in contracts.items():
        if name in seed['relations']:
            raise ValueError('narrative_contract_collision:' + name)
        seed['relations'][name] = spec
    return seed


def _positive_counts(node, past=False):
    if isinstance(node, Atom) and node.predicate == 'qualified':
        fields = dict(node.roles)
        if fields.get('occurrence') is False:
            yield from _positive_counts(fields.get('content'), past)
    elif isinstance(node, Form) and node.op in {'and', 'past'}:
        for child in node.args:
            yield from _positive_counts(child, past or node.op == 'past')
    elif isinstance(node, Atom) and node.predicate == 'count':
        fields = dict(node.roles)
        group = fields.get('subject')
        if isinstance(group, Atom) and group.predicate == 'narrative_group':
            yield group, fields, past


def groups(world, *, query=False):
    """Visible groups in the actual positive narrative, never quoted guesses."""
    horizon = getattr(world, 'active_reference_horizon', world.step + (1 if query else 0))
    boundary = -1 if query else getattr(world, 'active_episode_start', -1)
    found = {}
    for source, record in getattr(world, 'active_roots', {}).items():
        trace_id = record.get('trace')
        trace = world.traces.get(trace_id)
        if trace is None or not boundary < trace.step < horizon:
            continue
        for group, fields, past in _positive_counts(record.get('root')):
            found.setdefault(group, {'group': group, 'kind': fields['object'],
                'count': fields['count'], 'past': past, 'trace': trace_id,
                'source': source, 'step': trace.step})
    return tuple(found.values())


def _select(g, words, *, pronoun=False, query=False):
    from .lexical_reconciliation import rank_labels, record_selection, MIN_MARGIN
    rows = list(groups(g.w, query=query))
    if pronoun:
        nonempty=[row for row in rows if isinstance(row.get('count'),Number) and row['count'].value>0]
        if rows and not nonempty:raise Gap('empty_narrative_group_antecedent')
        rows=nonempty
    if not rows:
        return None
    if pronoun:
        selected = rows
        scores = {}
    else:
        label = ' '.join(str(w).casefold() for w in words)
        scores = {}
        for row in rows:
            kind = row['kind']
            if not isinstance(kind, Ref) or kind.sort != 'kind':
                continue
            matches = rank_labels(label, [kind.name], plurals=g.w.seed.get('plurals'))
            # A shorter plural description can resume the whole explicitly
            # counted nominal. This is a reference interpretation, never a
            # claim that an opaque compound has the proposed head category.
            if not matches and len(kind.name.split()) > len(label.split()):
                suffix = ' '.join(kind.name.split()[-len(label.split()):])
                matches = rank_labels(label, [suffix], plurals=g.w.seed.get('plurals'))
                if matches:
                    matches = [{**matches[0], 'target': kind.name,
                        'score': round(matches[0]['score'] * .9, 6),
                        'basis': 'owned_group_description', 'approximate': True}]
            if matches:
                scores[row['group']] = matches[0]
        if not scores:
            return None
        best = max(row['score'] for row in scores.values())
        selected = [row for row in rows if row['group'] in scores and
                    best - scores[row['group']]['score'] <= MIN_MARGIN]
    if len(selected) != 1:
        raise Gap('narrative_group_reference_ambiguous', {
            'resolution_status': 'ambiguous',
            'candidates': [encode(row['group']) for row in selected],
            'sources': [row['source'] for row in selected]})
    result = selected[0]
    g.w.interpretation_refs.append('meaning_reference:' + result['trace'])
    if result['group'] in scores:
        record_selection(g.w, {**scores[result['group']], 'category': 'group_reference',
            'group': encode(result['group']), 'dependencies': [result['trace']]})
    return result


def group_operand(g, words, *, expected='entity', query=False, as_kind=False):
    if not getattr(g.w, 'active_reading', False) or not words:
        return None
    low = [str(w).casefold() for w in words]
    pronoun = low in (['they'], ['them'])
    definite = low[0] in {'the', 'these', 'those'} and len(low) > 1
    if not pronoun and not definite:
        return None
    if not pronoun and (as_kind or g.singular(low[-1]) == low[-1]):
        return None
    selected = _select(g, words[1:] if definite else words, pronoun=pronoun, query=query)
    if selected is None:
        return None
    group = selected['group']
    if g.w.compatibility(group, expected) is False:
        raise Gap('narrative_group_role_mismatch')
    return group


def counted_operand(g,words,*,expected='entity'):
    """An explicit cardinal modifies a whole noun through the native contract."""
    if not getattr(g.w,'active_reading',False) or len(words)<2 or len(words)>9:return None
    value=g.number(str(words[0]).casefold())
    if value is None or value<=0 or value!=int(value):return None
    from .language import FUNCTION_WORDS,BE,HAVE,AUX,PRONOUN
    noun=words[1:];low=[str(w).casefold() for w in noun]
    reserved=FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN|set(g.w.seed['modal_forms'])
    if any(word in reserved or not all(p.isalpha() for p in word.split('-')) for word in low):return None
    label=g.nominal_label(low)
    result=atom('measured_group',group=Ref(label,'kind'),count=Number(value))
    if g.w.compatibility(result,expected) is False:raise Gap('counted_nominal_role_mismatch')
    return result


def titled_operand(g, words, text, **options):
    """A title delimits a name inside an explicit descriptive modifier.

    The name's identity is reused; the modifier remains an open lexical
    interpretation in the ordinary trace journal. No adjective or title is
    installed as a permanent alias, taxonomy fact or personal attribute.
    """
    if not getattr(g.w, 'active_reading', False) or options.get('as_kind'):
        return None
    from .decoding_trace import TITLE_ABBREVIATIONS
    low=[str(w).casefold() for w in words]
    cuts=[i for i,w in enumerate(low) if w in TITLE_ABBREVIATIONS]
    if len(cuts)!=1 or not 0<cuts[0]<=2 or cuts[0]+1>=len(words):
        return None
    cut=cuts[0];prefix=low[:cut];name=words[cut:]
    blocked=set(g.w.seed.get('non_head_modifiers',()))|{'not','no','every','some','all','if','the','a','an'}
    if (any(not word.isalpha() or word in blocked for word in prefix)
            or not all(str(w)[:1].isupper() and all(p.isalpha() for p in str(w).split('-')) for w in name)):
        return None
    value=g.np(name,text,**options)
    from .lexical_reconciliation import record_selection
    record_selection(g.w,{'source':' '.join(low),'target':' '.join(low[cut:]),
        'score':.9,'basis':'title_delimited_name','approximate':True,
        'category':'name_modifier','unresolved_modifiers':prefix,
        'selected':encode(value)})
    return value


def titled_pronoun(g,words,*,query=False,expected='entity'):
    """Prefer an explicit title cue on the actual matrix antecedent.

    This is a revisable reference interpretation, not a gender assertion.
    Unknown alternatives remain in its receipt, and equally cued actors in
    the same discourse prevent selection. A title elsewhere cannot supply a
    stale antecedent for a new clause or another document.
    """
    if query or not getattr(g.w,'active_reading',False) or len(words)!=1:return None
    pronoun=str(words[0]).casefold()
    if pronoun not in {'she','her','he','him'}:return None
    if getattr(g.w,'conditional_participants',()) or getattr(g.w,'_conditional_reference_scope',False):return None
    refs=set(g.w.discourse_participants)
    focus=g.w.focus
    if (focus in g.w.entities and g.w.entities[focus].last==g.w.step):refs.add(focus)
    candidate=g.w.discourse_focus
    if focus in refs and focus in g.w.entities and g.w.entities[focus].last==g.w.step:candidate=focus
    if candidate not in refs or candidate not in g.w.entities:return None
    from .lexical_reconciliation import rank_labels,MIN_MARGIN,record_selection
    cues=g.w.seed.get('title_pronoun_cues',{})
    def cue(ref,matching=True):
        entity=g.w.entities.get(ref)
        if entity is None or not entity.display or not g.w.reference_visible(ref):return None
        title=entity.display.casefold().split()[0].rstrip('.')
        rows=rank_labels(title,cues)
        if not rows or len(rows)>1 and rows[0]['score']-rows[1]['score']<=MIN_MARGIN:return None
        return rows[0] if not matching or pronoun in cues[rows[0]['target']] else None
    relevant=[ref for ref in refs if cue(ref) is not None and g.w.compatibility(ref,expected) is not False]
    if not relevant and cue(candidate,False) is not None:
        raise Gap('title_pronoun_cue_conflict',{'resolution_status':'ambiguous',
            'pronoun':pronoun,'matrix_candidate':encode(candidate),
            'title_cue':cue(candidate,False),'basis':'defeasible_reference_cues_disagree'})
    if relevant!=[candidate] and set(relevant)!={candidate}:return None
    entity=g.w.entities[candidate];intro=g.w.traces[entity.introduction]
    if intro.step<=getattr(g.w,'active_episode_start',-1):return None
    dependencies=[entity.introduction]
    previous=g.w.active_roots.get(g.w.discourse_input,{})
    if previous.get('trace'):dependencies.append(previous['trace'])
    for trace in dependencies:g.w.interpretation_refs.append('meaning_reference:'+trace)
    alternatives=[encode(ref) for ref,_,_ in g.w.candidates(expected=expected)
                  if g.w.reference_visible(ref)]
    record_selection(g.w,{'source':pronoun,'target':entity.display.casefold(),
        'score':.9,'basis':'explicit_title_and_matrix_antecedent','approximate':True,
        'category':'pronoun_reference','selected':encode(candidate),
        'candidates':alternatives,'candidate_domain':alternatives,'dependencies':dependencies})
    return g.w.mention(candidate)


def _names(words):
    from .reading import designation_labels
    tokens = list(words)
    while tokens and str(tokens[0]) in {'—', '–', '-', ':'}:
        tokens.pop(0)
    chunks=[];current=[];previous=None
    for word in tokens:
        if str(word).casefold() in {',', 'and'}:
            marker=str(word).casefold()
            if current:chunks.append(current);current=[]
            elif not (previous==',' and marker=='and'):
                raise Gap('narrative_names_unresolved')
            previous=marker
        else:current.append(word);previous=None
    if not current:raise Gap('narrative_names_unresolved')
    if current:chunks.append(current)
    names=[]
    for chunk in chunks:
        labels,_=designation_labels(chunk)
        if len(labels)!=1:raise Gap('narrative_names_unresolved')
        names.extend(labels)
    if not names or any(not any(c.isalpha() for c in name) for name in names):
        raise Gap('narrative_names_unresolved')
    return tuple(names)


def counted_existence(g, words, text):
    if not getattr(g.w, 'active_reading', False) or g.w.chronological:
        return None
    low = [str(w).casefold() for w in words]
    start = 4 if low[:4] == ['once', 'upon', 'a', 'time'] else 0
    if len(low) < start + 4 or low[start] != 'there' or low[start + 1] not in {'are', 'were'}:
        return None
    value = g.number(low[start + 2])
    if value is None:
        return None
    if value < 0 or value != int(value):
        raise Gap('narrative_count_requires_whole_nonnegative')
    # A named list is a bounded structural operand, not enumeration of n
    # invented participants. Mismatched lists cannot authenticate names.
    naming = next((i for i in range(start + 3, len(low) - 2)
                   if low[i:i+3] in (['their', 'names', 'were'], ['their', 'names', 'are'])), None)
    end = naming if naming is not None else len(words)
    while end > start + 3 and low[end - 1] in {',', 'and'}:
        end -= 1
    noun = words[start + 3:end]
    reserved = {'not', 'or', 'if', 'unless', 'who', 'which', 'that', 'with', 'in', 'on', 'at', 'to', 'of'}
    if (not noun or len(noun) > 8 or any(str(w).casefold() in reserved or
            not all(part.isalpha() for part in str(w).split('-')) for w in noun)):
        return None
    label = ' '.join(str(w).casefold() for w in noun)
    names = _names(words[naming + 3:]) if naming is not None else ()
    if names and (len(names) != value or len({n.casefold() for n in names}) != len(names)):
        raise Gap('narrative_name_count_mismatch', {'count': value, 'names': list(names)})
    if len(names) > 32:
        raise Gap('narrative_name_budget', {'resolution_status': 'exhausted'})
    from .grounding import digest
    identity = Ref('group:' + digest([g.w.input_id, label, value,
                    getattr(words[start], 'start', 0)])[:32], 'group')
    kind = Ref(label, 'kind')
    group = atom('narrative_group', identity=identity, kind=kind)
    terms = [atom('count', subject=group, object=kind, count=Number(value))]
    for name in names:
        ref = g.w.introduce(name, 'entity', text=text, named=True)
        terms.extend((atom('group_member', group=group, subject=ref),
                      atom('isa', subject=ref, kind=kind)))
    if low[start + 1] == 'were':
        terms = [Form('past', (term,)) for term in terms]
    result = terms[0] if len(terms) == 1 else Form('and', tuple(terms))
    return result, False


def count_question(g, words, text):
    low = [str(w).casefold() for w in words]
    if low[:2] != ['how', 'many'] or len(low) < 5 or low[-1] != 'there' or low[-2] not in {'are', 'were'}:
        return None
    selected = _select(g, words[2:-2], query=True)
    if selected is None:
        raise Gap('narrative_count_reference_unresolved')
    node = atom('count', subject=selected['group'], object=selected['kind'],
                count=Var('count', 'number'))
    if low[-2] == 'were':
        node = Form('past', (node,))
    return node, False


def positive_controller(node):
    """Read a shared actor without unbinding a quantified actor or a scope."""
    from .composition import controlled_subject
    from .reasoning import free_vars
    current=node
    for _ in range(16):
        if isinstance(current,Form) and current.op in {'past','exists'}:
            current=current.args[0]
        elif isinstance(current,Atom) and current.predicate=='qualified' and dict(current.roles).get('occurrence') is False:
            current=dict(current.roles).get('content')
        else:break
    if isinstance(current,Form) or isinstance(current,Atom) and current.predicate in {'modal_unspecified','goal','quotation','inquiry'}:return None
    owner=controlled_subject(node,outer=True)
    if owner is None or not free_vars(owner)<=free_vars(node):return None
    return owner


def coordinated_objects(g,words,text):
    """Preserve independently owned AND operands in a distributive role.

    A frame must explicitly declare that its object coordination distributes.
    Failed siblings retain their source span; their failure cannot erase the
    independently understood argument, and OR/negative/modal scope never
    enters this positive construction.
    """
    if not getattr(g.w,'active_reading',False) or g.w.chronological:return None
    low=[str(w).casefold() for w in words]
    if 'and' not in low or any(w in {'or','not','never','if','unless','although'} for w in low):return None
    from .lexical_reconciliation import rank_labels,MIN_MARGIN
    from .reading import conjunction,open_attachment
    surfaces={surface:name for surface,name in g.w.forms.items()
              if g.w.seed['frames'][name].get('distributive_roles')==['object']
              and g.w.seed['frames'][name].get('pattern')==['object']
              and not g.w.seed['frames'][name].get('derived_expression')
              and surface not in g.w.seed.get('predicate_expressions',{})}
    cuts=[]
    for i in range(1,min(len(words)-2,8)):
        rows=rank_labels(low[i],surfaces,verbs=True)
        meanings={surfaces[row['target']] for row in rows
                  if rows[0]['score']-row['score']<=MIN_MARGIN} if rows else set()
        if len(meanings)==1:cuts.append((i,g.w.seed['frames'][next(iter(meanings))]))
    if len(cuts)!=1:return None
    cut,spec=cuts[0]
    if any(w in {'is','are','was','were','can','may','must','should','will','would'} for w in low[:cut]):return None
    joins=[i for i in range(cut+2,len(words)-1) if low[i]=='and']
    if not joins:return None
    starts={'a','an','the','my','your','his','her','its','their','our'}
    predicate_join=next((i for i in joins if low[i+1] not in starts and g.number(low[i+1]) is None
                        and (low[i+1] in g.w.forms or g.graded_action_boundary(low[i+1]))),None)
    end=predicate_join if predicate_join is not None else len(words)
    while end>cut+1 and words[end-1]==',':end-=1
    object_joins=[i for i in joins if i<end]
    if not object_joins:return None
    spans=[];start=cut+1
    for i in object_joins:
        stop=i-1 if words[i-1]==',' else i
        spans.append(words[start:stop]);start=i+1
    spans.append(words[start:end])
    if any(not chunk for chunk in spans):return None
    # Independent determiner/quantity openings delimit the role operands.
    # No inference from an arbitrary internal coordination of a modifier.
    if not all(chunk[0].casefold() in starts or
               g.number(chunk[0].casefold()) is not None for chunk in spans):return None
    trial=g.w.fork();gg=type(g)(trial)
    subject=gg.np(words[:cut],text,subject=True)
    parts=[];understood=False
    for chunk in spans:
        before=trial.fork()
        try:
            node,occ=gg.anchored(subject,[words[cut],*chunk],text)
            from .grounding import atoms
            if not any(part.predicate in trial.seed['frames'] for part in atoms(node)):
                raise Gap('coordinated_argument_open')
            understood=True
            parts.append((node,occ))
        except Gap as exc:
            trial.__dict__.clear();trial.__dict__.update(before.__dict__)
            parts.append((open_attachment(subject,chunk,'coordinated_argument:'+str(exc),
                          relation=Ref(g.w.forms.get(low[cut],low[cut]),'frame'),role=Ref('object','role')),
                          False))
    if not understood:return None
    if predicate_join is not None:
        tail=words[predicate_join+1:];before=trial.fork()
        try:
            from .composition import compose
            part=compose(gg,tail,text,anchor=subject) or gg.anchored(subject,tail,text)
        except Gap as exc:
            trial.__dict__.clear();trial.__dict__.update(before.__dict__)
            part=(open_attachment(subject,tail,'coordinated_predicate:'+str(exc)),False)
        parts.append(part)
    result=conjunction(*parts)
    g.w.__dict__.update(trial.__dict__)
    return result


def quoted_groups(g,groups,text,decode):
    """Discontinuous quoted spans remain separate owned content operands."""
    from .composition import quoted_sequence
    from .reading import conjunction,open_attachment
    parts=[]
    for index,words in enumerate(groups):
        low=[str(w).casefold() for w in words]
        addressed=low[1:] if low[:1]==['now'] else low
        if (index==0 and len(groups)>1 and addressed[:1] in (['my'],['our'])
                and len(addressed)>=2 and all(w.isalpha() for w in addressed)
                and not any(w in g.w.forms or w in g.w.seed['modal_forms'] or w in {'is','are','was','were','have','has','had'}
                            for w in addressed[1:])):
            parts.append((open_attachment(None,words,'vocative_addressee_open'),False))
            continue
        before=g.w.fork()
        try:node,occ=quoted_sequence(g,words,text,decode)
        except Gap as exc:
            g.w.__dict__.clear();g.w.__dict__.update(before.__dict__)
            node=open_attachment(None,words,'quoted_segment:'+str(exc));occ=False
        if occ:node=Form('past',(node,));occ=False
        parts.append((node,False));g.w.remember_discourse(node)
    return conjunction(*parts)


def decode(g, words, text, query=False):
    if query:return count_question(g, words, text)
    counted=counted_existence(g,words,text)
    if counted is not None:return counted
    low=[str(w).casefold() for w in words]
    if (getattr(g.w,'active_reading',False) and not g.w.chronological
            and low[:1] in (['then'],['afterwards'],['later']) and len(words)>2):
        body=words[2:] if words[1]==',' else words[1:]
        trial=g.w.fork()
        node,occurrence=type(g)(trial).decode_words(body,text)
        from .situations import qualified
        if occurrence:
            from .composition import completed_query
            node=completed_query(trial,node)
        g.w.__dict__.update(trial.__dict__)
        return qualified(node,False,time=Ref(f'{g.w.source}:{g.w.input_id}:after_previous','relative_time')),False
    coordinated=coordinated_objects(g,words,text)
    if coordinated is not None:return coordinated
    return None
