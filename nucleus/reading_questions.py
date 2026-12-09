"""Owned reading needs and ordinary replies over the existing source journal.

Questions are disposable views of native obligations. Replies are additional
source documents, never synonyms, observed effects or authenticated type facts.
"""
from .model import Atom, Form, Ref, Var, encode, decode
from .world import Gap
from .grounding import digest
from .prose_memory import query_view, read_prose, _refinement_work
from .comprehension import assess_meaning, meaningful_native_query, _role_binding_use, _assertion_sources, _Evidence
from .concepts import open_description_parts, guarded_action_view
from .reasoning import _references, free_vars, substitute
from .situations import native_at


def _goal_answer(engine, scope, goal, reader, work):
    if goal is None: return None, None
    goal = decode(goal)
    if not isinstance(goal,(str,Atom,Form)):raise Gap('invalid_reading_goal')
    answer=engine._reading_snapshot_answer(goal,scope,reader,work,text=isinstance(goal,str))
    return decode(answer.get('query')), answer


def _receipt_view(receipt):
    """Inspect the just-read prefix without consuming another source budget."""
    reader=receipt['reader'];work=dict(receipt['work'])
    resumed=reader.inspect()['work']
    for key in ('refinement_checks','refinement_revisions'):work[key]+=resumed[key]
    work['learning_work']=work.get('learning_work',0)+resumed.get('acquisition_work',0)
    work['learning_exhausted']=work.get('learning_exhausted',False) or resumed.get('acquisition_exhausted',False)
    work.update(_refinement_work(reader._active_cache['world']))
    work['exhausted']|=bool(work['pending_units']);work['completed']&=not work['pending_units']
    return reader,work


def _surface_relevance(world, goal, catalog):
    """Rank source needs when a request has not yet acquired a native tree.

    Lexical activation only schedules an inquiry. It neither asserts the
    question's content nor resolves a participant. Reuse the same graded
    lexical retrieval as ordinary decoding, including unfamiliar spellings.
    """
    if not isinstance(goal,str):return {}
    from .language import Grounder
    from .lexical_reconciliation import rank_labels
    closed={'a','an','the','this','that','these','those','what','which','who','whom',
            'whose','where','when','why','how','is','are','was','were','be','been',
            'being','do','does','did','can','could','may','might','must','shall',
            'should','will','would','to','of','in','on','at','for','with','from',
            'by','as','and','or','but','it','its','he','she','they','them','their',
            'i','you','your','we','our','there','some','any','all','each'}
    def terms(text):
        return {token.casefold() for token in Grounder(world).tokens(text)
                if len(token)>2 and token.casefold() not in closed and any(c.isalpha() for c in token)}
    wanted=terms(goal)
    if not wanted:return {}
    vocab={source:terms(row.get('text','')) for source,row in catalog.items()}
    labels=set().union(*vocab.values()) if vocab else set()
    frequency={label:sum(label in words for words in vocab.values()) for label in labels}
    matches={term:rank_labels(term,labels,plurals=world.seed.get('plurals')) for term in wanted}
    result={}
    for source,words in vocab.items():
        score=sum(max((row['score']/frequency[row['target']] for row in rows
                       if row['target'] in words),default=0.) for rows in matches.values())
        if score:result[source]=round(score/len(wanted),6)
    return result


def _need_parts(value,*,root=None,address=()):
    view=guarded_action_view(value,instances=True)
    parts=view['action'] if view is not None else open_description_parts(value)
    if parts is not None or root is None:return parts
    # The source owns these variables, not the isolated open predicate. Keep
    # the quantifier in the question receipt; do not admit arbitrary free
    # variables merely to make an unknown predicate askable.
    from .clarification import reading_source_binders
    try:
        binders=reading_source_binders(root,address)
        if native_at(root,address)!=value:return None
    except (KeyError,IndexError,TypeError):return None
    variables=free_vars(value)
    if not variables or not variables<={node.var for _,node in binders}:return None
    return open_description_parts(value,variables=True)


def _goal_progress(world, native_goal, answer, sources):
    """A supported echo does not close an independently ungrounded need.

    Use the same native target obligations and bound-role tier as diagnostics.
    Evidence used to assert the target cannot also ground its own operands.
    These are acquisition stopping criteria, never proof/admission gates.
    """
    if native_goal is None or answer is None:return None
    dependencies={row['input'] for row in answer.get('trace',{}).values()}
    excluded=_assertion_sources(answer)
    metric=assess_meaning(world,native_goal,exclude_sources=excluded)
    native={**answer,'status':answer.get('native_status',answer.get('status'))}
    owned=bool(excluded.intersection(sources))
    known=bool(owned and native['status']=='supported' and not native.get('dependency_conflicts')
               and meaningful_native_query(world,native_goal))
    roles=bool(owned and _role_binding_use(native,native_goal))
    variables=free_vars(native_goal)
    bound=[]
    if variables and (known or roles):
        for binding in native.get('bindings',()):
            assigned={var:decode(binding[var.name]) for var in variables if var.name in binding}
            value=substitute(native_goal,assigned)
            if not free_vars(value):
                bound.append({'binding':binding,'grounding':assess_meaning(world,value,
                              exclude_sources=_assertion_sources(answer,binding))})
    from .goal_dependencies import goal_dependencies
    dependencies_view=answer.get('goal_dependencies')
    if dependencies_view is None:
        dependencies_view=goal_dependencies(world,native_goal,answer)
    qualified=bool(known and not variables and metric['qualified_grounding'] or
                   (known or roles) and any(row['grounding']['qualified_grounding'] for row in bound))
    computation=answer.get('computation',{})
    intrinsic=bool(computation.get('mode')=='pure_value_goal' and computation.get('status')=='computed'
                   and native['status'] in {'supported','denied'}
                   and (answer.get('premise_derivation_valid') or answer.get('proof_verified'))
                   and not answer.get('dependency_conflicts'))
    return {'native_status':native['status'],'source_dependencies':sorted(dependencies),
            'grounding_excluded_sources':sorted(excluded),
            'grounding':metric,'binding_grounding':bound,'useful':known or roles,
            'goal_dependencies':dependencies_view,
            'needs_resolution':bool(dependencies_view['pending']),
            # A pure value goal can finish without teaching a source fact.
            # Keep that result separate from source-owned partial-use credit.
            'intrinsic_goal_result':intrinsic,
            'inquiry_complete':bool((qualified or intrinsic) and not dependencies_view['pending']),
            'qualified':qualified}


def questions(engine, source_scope, goal=None, *, limit=8, unit_budget=128):
    reader, work = query_view(engine, source_scope, unit_budget=unit_budget)
    native_goal, answer = _goal_answer(engine, source_scope, goal, reader, work)
    return _questions_from_view(engine,source_scope,goal,reader,work,native_goal,answer,limit=limit)


def _questions_from_view(engine,source_scope,goal,reader,work,native_goal,answer,*,limit):
    world = reader._active_cache['world']
    goal_refs = _references(native_goal) if native_goal is not None else set()
    related_goal_refs=set(goal_refs);source_relevance={}
    if goal_refs:
        graph=world.kind_edges()
        for value in goal_refs:
            if value.sort in {'kind','entity','agent'}:
                try:related_goal_refs.update(world.type_paths(value,graph=graph))
                except Gap:pass
    catalog = {row['source']: row for row in getattr(reader, '_reading_sources', ())}
    lexical_relevance=_surface_relevance(world,goal,catalog) if not goal_refs else {}
    collection = engine.support_scopes.get(source_scope,{})
    conversational = collection.get('mode') == 'conversational_reading'
    documents = {row['id']:row for row in collection.get('documents',())} if conversational else {}
    unread=set(getattr(reader,'_reading_pending_sources',()))
    progress=_goal_progress(world,native_goal,answer,catalog)
    qualified=bool(progress and progress['qualified'])
    pending_goals=(progress or {}).get('goal_dependencies',{}).get('pending',())
    if progress and progress['inquiry_complete']:return []
    goal_addresses={}
    for row in pending_goals:
        goal_addresses.setdefault(row['source'],[]).append(tuple(row['address']))
    goal_sources=set(goal_addresses)
    items, seen = [], set();evidence=_Evidence(world);answered_categories=None

    def category_already_answered(value):
        # A current owned preferred classification can answer this inquiry
        # without becoming independent type evidence or prior grounding. Use
        # the same bounded projections as answering once per inquiry batch.
        nonlocal answered_categories
        if answered_categories is None:
            from .situations import active_role_rows,preferred_taxonomy_rows
            answered_categories=set()
            try:
                rows=list(active_role_rows(world,world.step,ownership=True))
                graph=world.kind_edges()
                for node,_,_,_ in preferred_taxonomy_rows(world,rows,graph,world.step):
                    fields=dict(node.roles);parent=fields['kind']
                    if evidence.operand(parent,(),{})[0]:answered_categories.add(fields['subject'])
            except Gap:
                # Incomplete exploration cannot certify that a need is gone.
                answered_categories.clear()
        return value in answered_categories

    def search_topics(source,kind,value):
        if kind=='reading_category' and isinstance(value,Ref):return [value.name]
        info=_need_parts(value)
        if info is not None:return [info[0]]
        if kind!='reading_structure' or not isinstance(value,(Atom,Form)):return []
        # A retained structure may still own a useful unknown operand. Search
        # that operand before a bounded fragment; never send the raw document
        # or manufacture a lexical meaning to make the need schedulable.
        refs=sorted(_references(value),key=lambda ref:(ref.sort,ref.name))
        topics=[ref.name for ref in refs if ref.sort=='kind' and
                not evidence.operand(ref,(source,),{})[0]]
        if not topics and isinstance(value,Atom):
            surface=dict(value.roles).get('surface')
            if value.predicate.startswith('unresolved_') and isinstance(surface,str):topics=[surface]
        return list(dict.fromkeys(t for t in topics if 0<len(t)<=128))

    def add(source, address, kind, question, value, metric, **fields):
        selected=goal_addresses.get(source,())
        address=tuple(address)
        related=any(address[:len(path)]==path or path[:len(address)]==address for path in selected)
        if qualified:
            # Keep inquiry local to the affected occurrence, including its
            # unresolved child operands; a sibling in the same raw sentence
            # is not made relevant merely by sharing its source identifier.
            if not related:return
        key = (source, tuple(address), kind, digest(encode(value)))
        if key in seen: return
        seen.add(key)
        record = catalog.get(source, {})
        turn = documents.get(record.get('document'),{})
        item={'id': digest(['reading_need', source_scope, *key]),
                      'revision': engine.seq, 'mode': 'reading_collection',
                      'source_scope': source_scope, 'kind': kind,
                      'question': question, 'source': source,
                      'document': record.get('document'), 'unit': record.get('unit'),
                      'text': record.get('text', ''), 'address': list(address),
                      'value': encode(value), 'goal': encode(goal),
                      'search_topics':search_topics(source,kind,value),
                      'grounding': {key: metric.get(key) for key in ('grounded', 'total', 'fraction', 'central_subject', 'central_predicate', 'coverage_known')},
                      'pending_refinement': not work['completed'],
                      'goal_progress': progress,
                      'response': {'evidence': 'An ordinary additional description of the participant, relationship, condition or consequence.'},
                      **({'source_mode':'conversational_reading',
                          'speaker':turn.get('speaker'),'addressee':turn.get('addressee')} if conversational else {}),
                      **({'goal_relevance':source_relevance[source]} if source in source_relevance else {}),
                      **({'goal_relevance':'lexical_candidate','goal_relevance_score':lexical_relevance[source]}
                         if source in lexical_relevance and source not in source_relevance else {}),
                      **({'goal_dependency':True} if related else {}),
                      **fields}
        if conversational and kind in {'reading_property','reading_relationship','reading_structure'}:
            from .clarification import reading_reply_context
            context=reading_reply_context(world,item)
            topic=context.get('topic') if context else None
            if topic:
                owner=decode(topic['value']);entity=world.entities.get(owner)
                item['topic']=topic
                if isinstance(owner,Ref):
                    label=(entity.display or entity.label) if entity else owner.name
                    if kind=='reading_property':
                        item['question']=question.replace('for this participant?',f'for {label}?',1)
                    else:
                        item['question']=f'Regarding {label}, '+question[0].lower()+question[1:]
        items.append(item)

    # A known relationship with opposing sources needs evidence correction,
    # not another category lesson. Preserve the exact disputed substitution
    # and both source owners; an unrelated clean binding may already satisfy
    # the partial goal above without erasing this dispute from its answer.
    disputed=[row for row in (answer or {}).get('binding_results',()) if row['status']=='conflict']
    if not disputed and (answer or {}).get('native_status')=='conflict':
        disputed=[{'query':encode(native_goal),'trace':answer.get('trace',{})}]
    for dispute in disputed:
        owners=sorted(_assertion_sources(dispute).intersection(catalog))
        if not owners:continue
        value=decode(dispute['query'])
        add(owners[0],(),'reading_conflict',
            'The retained sources disagree about this relationship. Which source should be corrected or withdrawn?',
            value,assess_meaning(world,value,exclude_sources=owners),
            conflicting_sources=[catalog[source] for source in owners],binding=dispute.get('binding'),central=True)
    if items:return items[:limit]

    def defined_subject(source,root,row,value):
        # Prior-grounding diagnostics still exclude the source itself. A
        # usable positive definition nevertheless answers its own category
        # question: asking for the same parent again creates a teaching loop.
        # This closes an acquisition need, never adds grounding credit.
        if row['role']!='subject' or any(not (item.get('operator')=='and' or
                item.get('qualification') is False and set(item)<={'qualification','address'})
                for item in row['scope']):return False
        try:node=native_at(root,row['address'][:-1])
        except (KeyError,IndexError,TypeError):return False
        if not isinstance(node,Atom) or node.predicate!='isa':return False
        fields=dict(node.roles);parent=fields.get('kind')
        if (fields.get('subject')!=value or not isinstance(parent,Ref) or parent.sort!='kind'
                or not evidence.operand(parent,(source,),{})[0]):return False
        answer=world.ask(node)
        return (answer['status']=='supported' and answer.get('premise_derivation_valid')
                and not answer.get('dependency_conflicts') and source in _assertion_sources(answer))

    relation_needs={}
    if isinstance(native_goal,Atom) and (answer or {}).get('native_status')=='unknown':
        fields=dict(native_goal.roles);owner=fields.get('subject')
        spec=world.seed['frames'].get(native_goal.predicate,{})
        descriptive=bool(spec.get('stative') or native_goal.predicate in world.seed.get('relations',{}))
        if descriptive and isinstance(owner,Ref) and len(fields)==2 and sum(isinstance(v,Var) for v in fields.values())==1:
            attention=world.active_attention
            for (source,path),target in attention.targets.items():
                if source not in catalog or source in unread or target['kind']!='native_relation' or target.get('scope') is not None:continue
                fragment=target['fragment'];parts=dict(fragment.roles)
                if (parts.get('reason')!='recursive_nominal_attachment_open' or parts.get('subject')!=owner
                        or target.get('context_guard')!=fragment or not attention._source_current(world,source,path)):continue
                if not any(isinstance(c,Atom) and dict(c.roles).get('subject')==owner
                           and len(c.roles)==2 for c in target.get('candidates',())):continue
                surface=parts.get('surface')
                if isinstance(surface,str) and surface.strip():relation_needs.setdefault(source,[]).append((path,fragment,surface,owner))

    # Contract-level prerequisites may be absent even when the preferred
    # classification is already answerable, or the grounding metric knows a
    # different type. They are owned by the deferred relation, not a generic
    # category request. Current goal-matching candidate needs likewise rank
    # ahead of unrelated open operands without asserting those candidates.
    prerequisites={}
    for need in pending_goals:
        if need['reason'] in {'relational_type_prerequisite','guarded_relational_type_prerequisite'}:
            prerequisites.setdefault(need['source'],[]).append(need)
    candidate_needs={(need['source'],tuple(need['address'])) for need in pending_goals
                     if need['reason']=='goal_relation_candidate'}

    for source, record in world.active_roots.items():
        if source not in catalog or source in unread: continue
        if qualified and source not in goal_sources:continue
        root = record['root']
        if goal_refs and not (_references(root) & goal_refs):
            # A class-level condition can explain a goal about one current
            # member. Missing relevance is otherwise an open dependency,
            # not evidence that this source cannot clarify the goal.
            source_relevance[source]='native_type' if _references(root)&related_goal_refs else 'unresolved'
        metric = assess_meaning(world, root, exclude_sources=(source,))
        produced = False
        # An unresolved native attachment can retain a useful operand even
        # when each individual word is grounded. A role-selection question
        # about its exact owner should be able to ask how that attachment
        # relates to the requested role. This is an inquiry, not an alias or
        # a promotion of a speculative relation into the source facts.
        for path,fragment,surface,owner in relation_needs.get(source,()):
            add(source,path,'reading_structure',
                f'What does the attachment "{surface}" describe about {owner.name}? An ordinary sentence can clarify its relationship to your question.',
                fragment,metric,central=True,goal_relation_need=True)
            produced=True
        for need in pending_goals:
            if need['source']!=source or need['reason']!='guarded_relation_confirmation':continue
            fragment=decode(need['value']);candidate=dict(decode(need['candidate']).roles)['content']
            if isinstance(candidate,Atom) and candidate.predicate=='isa':
                fields=dict(candidate.roles);subject=fields.get('subject');kind=fields.get('kind')
                if isinstance(subject,Ref) and isinstance(kind,Ref):
                    question=f'Does this description mean that {subject.name} is a kind of {kind.name}? An ordinary sentence can clarify the interpretation.'
                else:question='Does this description mean the proposed relationship? An ordinary sentence can clarify it.'
            else:question='Does this description mean the proposed relationship? An ordinary sentence can clarify it.'
            add(source,need['address'],'reading_structure',question,fragment,metric,central=True,goal_relation_need=True,
                guarded_candidate=need['candidate'])
            produced=True
        for need in pending_goals:
            if need['source']!=source or need['reason']!='descriptive_context_confirmation':continue
            fragment=decode(need['value']);guard=dict(decode(need['candidate']).roles)['context']
            surface=dict(guard.roles).get('surface','this context')
            add(source,need['address'],'reading_structure',
                f'What does "{surface}" mean for this relationship? Is the description limited to that context? Please clarify in an ordinary sentence.',
                fragment,metric,central=True,goal_relation_need=True)
            produced=True
        for need in pending_goals:
            if need['source']!=source or need['reason']!='attachment_controller_confirmation':continue
            fragment=decode(need['value']);fields=dict(fragment.roles);candidate=decode(need['candidate'])
            controller=dict(candidate.roles).get('subject') if isinstance(candidate,Atom) else None
            others=[dict(part.roles).get('subject') for role in ('content','alternative')
                    if isinstance(part:=fields.get(role),Atom) and part!=candidate]
            surface=fields.get('surface','this description')
            if isinstance(controller,Ref) and others and all(isinstance(other,Ref) for other in others):
                question=f'Does "{surface}" describe {controller.name} or '+ ' or '.join(other.name for other in others)+'? Please describe the intended participant in an ordinary sentence.'
            else:question=f'Which participant does "{surface}" describe? An ordinary sentence can clarify the relationship.'
            add(source,need['address'],'reading_structure',question,fragment,metric,central=True,goal_relation_need=True)
            produced=True
        for need in prerequisites.get(source,()):
            value=decode(need['value']);address=need['address'];expected=need['expected']
            add(source,address,'reading_category',
                (f'What kind of thing is {value.name} here? An independent description is needed to use this relationship.' if expected=='entity' else
                 f'Is {value.name} a kind of {expected}? An independent description can clarify this relationship.'),
                value,metric,central=True,role=address[-1],
                goal_prerequisite=need['reason']=='relational_type_prerequisite',
                guarded_prerequisite=need['reason']=='guarded_relational_type_prerequisite',
                expected_kind=expected,relation_address=need['relation_address'])
            produced=True
        for row in metric['obligations']:
            if row['grounded']: continue
            value = decode(row['value']); address = row['address']
            bound={}
            if isinstance(value,Var):
                domain=decode(row.get('bound_domain'))
                binder=next((item for item in reversed(row['scope'])
                             if item.get('bound_variable')==encode(value)),None)
                if isinstance(domain,Ref) and domain.sort=='kind' and binder is not None:
                    domain_address=binder['domain_address']
                    try:owned_domain=native_at(root,domain_address)
                    except (KeyError,IndexError,TypeError):owned_domain=None
                    if owned_domain==domain:
                        bound={'bound_variable':encode(value),'bound_occurrence_address':address}
                        value,address=domain,domain_address
            if isinstance(value, Ref) and value.sort == 'kind':
                if not bound and defined_subject(source,root,row,value):continue
                if category_already_answered(value):continue
                # An ungrounded fixed operand may be a wrongly assigned
                # participant, not a missing kind definition. Ask without
                # committing to that role; the same owned reply can teach an
                # exact phrase or describe the participant.
                open_role=any(need['source']==source and need['address']==list(address)
                    and need['reason']=='fixed_goal_operand_unresolved' for need in pending_goals)
                question=(f'What does {value.name} mean here? Is it a participant, or part of the action?' if open_role else
                    f'What kind of thing is {value.name} in this description? An independent description can clarify this participant.')
                add(source, address, 'reading_category',question,
                    value, metric, role=row['role'], central=row['central_role'] == 'subject',
                    retained_scope=row['scope'],**bound)
                produced = True
            elif row['component'] == 'predicate':
                try: node = native_at(root, address)
                except (KeyError, IndexError, TypeError): continue
                info=_need_parts(node,root=root,address=address)
                if info is None: continue
                surface,roles=info
                property_need=node.predicate=='unresolved_property'
                question=(f'What property does {surface} describe for this participant? An independent description can clarify it.' if property_need else
                          f'What happens when {surface} is used with these participants? Describe a condition, relationship or consequence.')
                add(source, address, 'reading_property' if property_need else 'reading_relationship',question,
                    node, metric, roles=encode(roles),
                    central=True, retained_scope=row['scope'],
                    **({'goal_relation_need':True} if (source,tuple(address)) in candidate_needs else {}))
                produced = True
            elif isinstance(value,(Atom,Form)) and row['status'] in {'unresolved_structure','unresolved_attachment','unresolved_context','unresolved_operand','unknown_operand'}:
                fields=dict(value.roles) if isinstance(value,Atom) else {}
                surface=fields.get('surface')
                if not isinstance(surface,str) or not surface.strip():continue
                owner=fields.get('subject');entity=world.entities.get(owner)
                label=(entity.display or entity.label) if entity is not None else (owner.name if isinstance(owner,Ref) else None)
                question=(f'What does "{surface}" describe about {label}? Please explain the relationship or condition in an ordinary sentence.'
                          if label else f'What relationship or condition does "{surface}" express here? Please describe the participants and how they relate in a complete sentence.')
                add(source,address,'reading_structure',question,value,metric,
                    central=True,retained_scope=row['scope'],structure_reason=fields.get('reason'))
                produced=True
    # Reference failure is an identity question, not a vocabulary lesson.
    # These gaps have no selected native owner. Keep the inquiry source-local
    # and require a complete description, never bind an elliptical reply to
    # whichever candidate currently happens to be focused.
    reference_reasons={'ambiguous_possession','missing_possession','possessor_unresolved',
        'plural_possessor_unresolved','concept_reference_ambiguous','descriptive_reference_unresolved',
        'ambiguous_reference','unresolved_fragment:reference_alternatives_open'}
    reference_sources=set()
    for gap in world.gaps:
        source=gap['input'];reason=gap['reason'];detail=gap['detail']
        if reason not in reference_reasons or source not in catalog or source in unread:continue
        if qualified and source not in goal_sources:continue
        if source in reference_sources:continue
        if reason in {'ambiguous_possession','missing_possession'}:
            noun=detail.get('kind','item');owner=detail.get('owner_label','the stated owner')
            question=f'Which {noun} does {owner} mean? Please specify the owner and the intended item in a complete sentence.'
            if detail.get('category_denials') or detail.get('denied') or detail.get('disputed'):
                question=f'I have conflicting or negative ownership information. Which {noun} does {owner} mean? Please correct or clarify the ownership.'
        else:
            question='Which participant does this reference mean? Please state the intended participant and relationship in a complete sentence.'
        candidates=detail.get('candidates',())
        refs=[decode(v) for v in candidates if isinstance(v,dict) and v.get('type')=='Ref']
        labels=[]
        for ref in refs:
            entity=world.entities.get(ref)
            labels.append((entity.display or entity.label) if entity is not None else ref.name)
        labels=list(dict.fromkeys(labels))
        if len(labels)>1:question+=' Candidates: '+', '.join(labels)+'.'
        add(source,(),'reading_structure',question,gap['text'],{},central=True,
            reference_need=True,reference_reason=reason,reference_candidates=labels)
        reference_sources.add(source)
    accepted_declarations={source for row in getattr(world,'reading_definitions',{}).values()
                           for source in (row['source'],*row.get('equivalent_sources',()))}
    for source, record in catalog.items():
        if source in world.active_roots or source in unread or source in accepted_declarations or source in reference_sources: continue
        if qualified and source not in goal_sources:continue
        # A failed constructor still owns its source. Ask for a complete
        # description without inventing a topic for an elliptical answer.
        gaps=[gap for gap in world.gaps if gap['input']==source]
        if not gaps:continue
        add(source,(),'reading_structure',
            'Please restate the participants and their relationship in this passage in a complete sentence.',
            record.get('text',''),{},central=False,
            structure_reason=gaps[0]['reason'])
    priority = {'reading_category': 0, 'reading_relationship': 1, 'reading_property': 1, 'reading_structure': 2}
    items.sort(key=lambda row: (row.get('goal_relevance')=='unresolved',-row.get('goal_relevance_score',0),not row.get('goal_prerequisite',False),not row.get('goal_relation_need',False),not row.get('reference_need',False),not row.get('goal_dependency',False),not row.get('central',False), priority[row['kind']], row['document'] or '', row['unit'] or 0, repr(row['address'])))
    # Distinguish a failed goal constructor from unknown source meaning.
    # A rephrased request must never enter the source/evidence journal. Keep
    # source-owned needs independently available; the query has no source
    # address or retrieval topic to invent. This mirrors the live query
    # clarification contract, using the selected reading view instead.
    if native_goal is None and isinstance(goal,str) and answer and answer.get('query_gap'):
        gap=answer['query_gap']
        related=sum(row.get('goal_relevance_score',0)>0 for row in items)
        items.insert(min(related,1),{'id':digest(['reading_question',source_scope,goal,gap]),
            'revision':engine.seq,'mode':'reading_collection','source_scope':source_scope,
            'kind':'reading_question','goal':goal,'source':None,'document':None,
            'address':[],'search_topics':[],'query_gap':gap,
            'question':'Please rephrase your question; I have not resolved what you are asking.',
            'response':{'question':'an ordinary rephrased question'}})
    return items[:limit]


def respond(engine, target, reply, *, unit_budget=128, speaker=None, addressee=None):
    if (not isinstance(target, dict) or target.get('mode') != 'reading_collection'
            or target.get('revision') != engine.seq):
        raise Gap('stale_or_unknown_clarification')
    scope = target.get('source_scope')
    reader,work=query_view(engine,scope,unit_budget=unit_budget)
    native,answer=_goal_answer(engine,scope,target.get('goal'),reader,work)
    current=_questions_from_view(engine,scope,target.get('goal'),reader,work,native,answer,limit=engine.MAX_PROSE_UNITS)
    matches = [q for q in current if q['id'] == target.get('id')]
    if len(matches) != 1 or digest(matches[0]) != digest(target):
        raise Gap('stale_or_unknown_clarification')
    if target['kind']=='reading_question':
        if (not isinstance(reply,dict) or set(reply)!={'question'} or not isinstance(reply['question'],str)
                or not reply['question'].strip()):raise Gap('question_rephrase_required')
        if speaker is not None or addressee is not None:raise Gap('question_rephrase_participant_envelope_unsupported')
        revised=reply['question'].strip()
        native,answer=_goal_answer(engine,scope,revised,reader,work)
        following=_questions_from_view(engine,scope,revised,reader,work,native,answer,limit=1)
        return {'accepted':True,'revision':engine.seq,'source_scope':scope,
                'original_goal':target['goal'],'rephrased_goal':revised,
                'answer':answer,'next':following[0] if following else None,
                'reading_work':work,'pending':not work['completed'],
                'committed':False,'certifies_truth':False,'authorizes_action':False}
    if isinstance(reply, str): text = reply.strip()
    elif isinstance(reply, dict) and set(reply) == {'evidence'} and isinstance(reply['evidence'], str):
        text = reply['evidence'].strip()
    else: raise Gap('ordinary_reading_evidence_required')
    if not text: raise Gap('ordinary_reading_evidence_required')
    document_id = 'clarification:' + target['id'] + ':' + str(engine.seq + 1)
    conversational=engine.support_scopes[scope].get('mode')=='conversational_reading'
    # questions() has validated this target against the same cached native
    # view. The exact owner belongs to the clarification in either input
    # mode; an unrelated prose document still has no continuation context.
    from .clarification import reading_reply_context
    current_world=engine._prose_cache[scope]['query_reader']._active_cache['world']
    reply_to=reading_reply_context(current_world,target,source_owned=not conversational);correction={}
    if conversational:
        # The old source owns the need, not the authorship of its answer.
        # Keep a reply as a new ordinary turn with explicitly supplied people;
        # it may refine the original meaning but cannot authenticate itself.
        from .prose_memory import read_chat
        receipt=read_chat(engine,[{'id':document_id,'text':text,'speaker':speaker,'addressee':addressee}],
                          source_scope=scope,unit_budget=unit_budget,_reply_to=reply_to)
        if receipt.get('applied') is False:
            # A correction request can remain ambiguous or lack a source
            # owned by this speaker. Nothing was read or appended in that
            # case, so preserve its real clarification receipt and target.
            return {**receipt,'accepted':False,'next':target,
                    'source_mode':'conversational_reading','speaker':speaker,'addressee':addressee,
                    'committed':False,'certifies_truth':False,'authorizes_action':False}
        if receipt.get('applied') is True:
            # The corrected source is the evidence; the generated append ID
            # was never installed. Do not return a nonexistent teaching turn.
            document_id=receipt['correction']['document'];reply_to=None
            correction={key:receipt[key] for key in ('status','applied','correction')}
    else:
        if speaker is not None or addressee is not None:raise Gap('reading_reply_participant_requires_chat')
        receipt = read_prose(engine, [{'id': document_id, 'text': text}], source_scope=scope,
                             unit_budget=unit_budget,_reply_to=reply_to)
    reader,work=_receipt_view(receipt)
    native,answer=_goal_answer(engine,scope,target.get('goal'),reader,work)
    following=_questions_from_view(engine,scope,target.get('goal'),reader,work,native,answer,limit=1)
    return {'accepted': True, 'revision': engine.seq, 'source_scope': scope,**correction,
            'evidence_document': document_id, 'reading_work': work,
            'pending': not work['completed'], 'answer': answer,
            'next': following[0] if following else None,
            **({'reply_to':reply_to} if reply_to else {}),
            **({'source_mode':'conversational_reading','evidence_turn':document_id,
                'speaker':speaker,'addressee':addressee} if conversational else {}),
            'committed': False, 'certifies_truth': False, 'authorizes_action': False}


def seek(engine, retrieve, *, source_scope, approved_ids, goal=None, topics=None,
         max_queries=8, max_candidates=64, unit_budget=128):
    """Continue ordinary reading through the existing approved-source adapter.

    Retrieval receives native unknown labels or bounded retained fragments,
    never whole raw source documents.
    Accepted documents enter the same revisable journal as read_prose/respond.
    The candidate budget counts whole new source units; documents are not cut
    or rewritten to fit a budget. Missing evidence remains an open question.
    """
    if (isinstance(source_scope,str)
            and engine.support_scopes.get(source_scope,{}).get('mode')=='conversational_reading'):
        # External excerpts are independent documents, not authored turns
        # inheriting this conversation's pronouns and open source context.
        raise Gap('conversational_search_requires_document_scope')
    from .external_learning import document_units
    if (not callable(retrieve) or not isinstance(approved_ids,(list,tuple,set))
            or len(approved_ids)>64 or any(not isinstance(v,str) or not 0<len(v)<=2048 for v in approved_ids)):
        raise Gap('invalid_approved_sources')
    if (type(max_queries) is not int or not 0<=max_queries<=32
            or type(max_candidates) is not int or not 0<=max_candidates<=256):
        raise Gap('invalid_acquisition_budget')
    if topics is None:topics=[]
    if (not isinstance(topics,(list,tuple)) or len(topics)>32
            or any(not isinstance(t,str) or not 0<len(t)<=128 for t in topics)):
        raise Gap('invalid_learning_topics')
    reader,reading_work=query_view(engine,source_scope,unit_budget=unit_budget)
    snapshot=(reader,reading_work)
    decoded_units=reading_work['units_decoded']
    existing={d['id']:d for d in engine.support_scopes[source_scope]['documents']}
    text_ids={digest(d['text']):d['id'] for d in existing.values()}
    remaining=max_candidates;queried=[];pending=[];runs=[];accepted=[];reused=[]
    rejected=[];deferred={};seen_documents=dict(existing)
    context=digest([encode(goal),sorted(set(approved_ids)),list(topics)])
    stored=engine.support_scopes[source_scope].get('search_agenda',{})
    prior=stored
    if prior.get('context')!=context:prior={}
    attempts={key:dict(value) for key,value in prior.get('attempts',{}).items()}
    clock=prior.get('clock',0)
    # Explicitly retained documents are authoritative over older, unadmitted
    # copies. A later source append may reuse a deferred identifier.
    waiting={doc['id']:dict(doc) for doc in prior.get('deferred_documents',())
             if doc['id'] not in existing}
    seen_documents.update(waiting)

    def current():
        view,work=snapshot
        native,answer=_goal_answer(engine,source_scope,goal,view,work)
        progress=_goal_progress(view._active_cache['world'],native,answer,
                                {row['source'] for row in view._reading_sources})
        needs=_questions_from_view(engine,source_scope,goal,view,work,native,answer,limit=engine.MAX_PROSE_UNITS)
        return answer,progress,needs,work

    def schedule(needs):
        tasks=[]
        for row in needs:
            for topic in row.get('search_topics',()):
                if isinstance(topic,str) and 0<len(topic)<=128:
                    tasks.append((digest([row['id'],topic]),topic))
        tasks.extend((digest(['explicit',topic]),topic) for topic in topics)
        # Least recently attempted unresolved needs get the next allowance.
        # Failures retry after a fair pass, never becoming permanent negatives.
        tasks.sort(key=lambda item:attempts.get(item[0],{}).get('last',0))
        pending=list(dict.fromkeys(topic for _,topic in tasks if topic not in queried))
        return tasks,pending

    def admit(hits,topic):
        nonlocal remaining,snapshot,decoded_units
        additions=[];used=0
        for doc in hits:
            identifier=doc['id']
            if identifier not in approved_ids:
                rejected.append({'id':identifier,'reason':'unapproved_source'});continue
            previous=seen_documents.get(identifier)
            if previous is not None and previous!=doc:raise Gap('approved_source_changed_during_search')
            seen_documents[identifier]=dict(doc)
            if identifier in existing:
                if identifier not in reused:reused.append(identifier)
                waiting.pop(identifier,None);deferred.pop(identifier,None)
                continue
            fingerprint=digest(doc['text'])
            if fingerprint in text_ids:
                rejected.append({'id':identifier,'reason':'duplicate_retained_text','same_text_as':text_ids[fingerprint]})
                waiting.pop(identifier,None);deferred.pop(identifier,None)
                continue
            size=len(document_units([doc]))
            if size>remaining-used:
                cached=True
                try:document_units([*waiting.values(),*([doc] if identifier not in waiting else [])])
                except Gap:cached=False
                if cached:waiting[identifier]=dict(doc)
                deferred[identifier]={'id':identifier,'units':size,'reason':'candidate_budget','cached':cached}
                continue
            additions.append(dict(doc));used+=size;text_ids[fingerprint]=identifier
        if additions:
            # Validate the complete collection before any journal mutation.
            document_units([*existing.values(),*additions])
            receipt=read_prose(engine,additions,source_scope=source_scope,unit_budget=unit_budget)
            snapshot=_receipt_view(receipt)
            decoded_units+=receipt['work']['units_decoded']
            remaining-=used
            existing.update((doc['id'],doc) for doc in additions)
            accepted.extend(doc['id'] for doc in additions)
            for doc in additions:
                waiting.pop(doc['id'],None);deferred.pop(doc['id'],None)
            runs.append({'topic':topic,'documents':[doc['id'] for doc in additions],
                         'source_units':used,'source_units_decoded':receipt['work']['units_decoded'],
                         'reading_work':receipt['work'],'resumed_deferred':topic is None})

    answer,progress,needs,reading_work=current()
    if waiting and not (progress and progress['inquiry_complete']):
        admit(list(waiting.values()),None)
        answer,progress,needs,reading_work=current()
    tasks,pending=schedule(needs)
    while pending and len(queried)<max_queries and remaining and not (progress and progress['inquiry_complete']):
        topic=pending.pop(0);queried.append(topic);revision=engine.seq
        hits=retrieve(topic)
        document_units(hits)
        if engine.seq!=revision:raise Gap('reading_changed_during_search')
        clock+=1
        for key,label in tasks:
            if label==topic:attempts[key]={'last':clock,'outcome':'returned' if hits else 'empty'}
        admit(hits,topic)
        answer,progress,needs,reading_work=current();tasks,pending=schedule(needs)
    qualified=bool(progress and progress['qualified'])
    inquiry_complete=bool(progress and progress['inquiry_complete'])
    current_keys={key for key,_ in tasks}
    agenda={'context':context,'clock':clock,
            'attempts':{key:value for key,value in attempts.items() if key in current_keys},
            'deferred_documents':list(waiting.values())}
    retained=bool(queried or stored and agenda!=stored)
    if retained:
        old_revision=engine.seq
        if agenda!=engine.support_scopes[source_scope].get('search_agenda'):
            engine._append('search_progress',{'scope':source_scope,'agenda':agenda})
        # Only scheduling metadata changed. Keep the exact native view and
        # its pending branch work; returned inquiries must use the new revision.
        cache=engine._prose_cache.get(source_scope,{})
        if cache.get('query_revision')==old_revision:cache['query_revision']=engine.seq
        for need in needs:need['revision']=engine.seq
        if answer is not None:answer['revision']=engine.seq
    budgets=[]
    if pending and not inquiry_complete:
        if len(queried)>=max_queries:budgets.append('query_budget')
        if not remaining:budgets.append('candidate_budget')
    budgets.extend(row['reason'] for row in deferred.values())
    if not reading_work['completed']:budgets.append('reading_refinement_budget')
    return {'revision':engine.seq,'source_scope':source_scope,'queries':queried,
            'accepted_documents':accepted,'reused_documents':reused,
            'rejected_sources':rejected,'deferred_sources':list(deferred.values()),'runs':runs,
            'search_progress_retained':retained,
            'remaining_candidates':remaining,'pending_topics':pending if not inquiry_complete else [],
            'answer':answer,'goal_progress':progress,'goal_qualified':qualified,
            'goal_inquiry_complete':inquiry_complete,
            'open_questions':needs,'reading_work':reading_work,
            'work':{'queries':len(queried),'query_budget':max_queries,
                    'source_units_read':decoded_units,'source_units_accepted':max_candidates-remaining,
                    'candidate_budget':max_candidates,
                    'exhausted':bool(budgets),'exhaustion_reasons':sorted(set(budgets)),
                    'completed':not budgets},
            'committed':False,'certifies_truth':False,'authorizes_action':False}
