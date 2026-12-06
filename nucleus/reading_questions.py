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


<<<<<<< HEAD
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
=======
def _need_parts(value):
    view=guarded_action_view(value,instances=True)
    return view['action'] if view is not None else open_description_parts(value)
>>>>>>> 527c35ab (Simplify repo)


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
    return {'native_status':native['status'],'source_dependencies':sorted(dependencies),
            'grounding_excluded_sources':sorted(excluded),
            'grounding':metric,'binding_grounding':bound,'useful':known or roles,
            'qualified':bool(known and not variables and metric['qualified_grounding'] or
                             (known or roles) and any(row['grounding']['qualified_grounding'] for row in bound))}


def questions(engine, source_scope, goal=None, *, limit=8, unit_budget=128):
    reader, work = query_view(engine, source_scope, unit_budget=unit_budget)
    native_goal, answer = _goal_answer(engine, source_scope, goal, reader, work)
    return _questions_from_view(engine,source_scope,goal,reader,work,native_goal,answer,limit=limit)


def _questions_from_view(engine,source_scope,goal,reader,work,native_goal,answer,*,limit):
    world = reader._active_cache['world']
    goal_refs = _references(native_goal) if native_goal is not None else set()
<<<<<<< HEAD
    related_goal_refs=set(goal_refs);source_relevance={}
    if goal_refs:
        graph=world.kind_edges()
        for value in goal_refs:
            if value.sort in {'kind','entity','agent'}:
                try:related_goal_refs.update(world.type_paths(value,graph=graph))
                except Gap:pass
=======
>>>>>>> 527c35ab (Simplify repo)
    catalog = {row['source']: row for row in getattr(reader, '_reading_sources', ())}
    collection = engine.support_scopes.get(source_scope,{})
    conversational = collection.get('mode') == 'conversational_reading'
    documents = {row['id']:row for row in collection.get('documents',())} if conversational else {}
    unread=set(getattr(reader,'_reading_pending_sources',()))
    progress=_goal_progress(world,native_goal,answer,catalog)
    if progress and progress['qualified']:return []
<<<<<<< HEAD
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
=======
    items, seen = [], set();evidence=_Evidence(world)
>>>>>>> 527c35ab (Simplify repo)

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
<<<<<<< HEAD
                      **({'goal_relevance':source_relevance[source]} if source in source_relevance else {}),
=======
>>>>>>> 527c35ab (Simplify repo)
                      **fields}
        if conversational and kind in {'reading_property','reading_relationship'}:
            from .clarification import reading_reply_context
            context=reading_reply_context(world,item)
            topic=context.get('topic') if context else None
            if topic:
                owner=decode(topic['value']);entity=world.entities.get(owner)
<<<<<<< HEAD
                item['topic']=topic
                if isinstance(owner,Ref):
                    label=(entity.display or entity.label) if entity else owner.name
                    if kind=='reading_property':
                        item['question']=question.replace('for this participant?',f'for {label}?',1)
                    else:
                        item['question']=f'Regarding {label}, '+question[0].lower()+question[1:]
=======
                label=(entity.display or entity.label) if entity else owner.name
                item['topic']=topic
                if kind=='reading_property':
                    item['question']=question.replace('for this participant?',f'for {label}?',1)
                else:
                    item['question']=f'Regarding {label}, '+question[0].lower()+question[1:]
>>>>>>> 527c35ab (Simplify repo)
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

    for source, record in world.active_roots.items():
        if source not in catalog or source in unread: continue
        root = record['root']
<<<<<<< HEAD
        if goal_refs and not (_references(root) & goal_refs):
            # A class-level condition can explain a goal about one current
            # member. Missing relevance is otherwise an open dependency,
            # not evidence that this source cannot clarify the goal.
            source_relevance[source]='native_type' if _references(root)&related_goal_refs else 'unresolved'
=======
        if goal_refs and not (_references(root) & goal_refs): continue
>>>>>>> 527c35ab (Simplify repo)
        metric = assess_meaning(world, root, exclude_sources=(source,))
        produced = False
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
<<<<<<< HEAD
                if category_already_answered(value):continue
=======
>>>>>>> 527c35ab (Simplify repo)
                add(source, address, 'reading_category',
                    f'What kind of thing is {value.name} in this description? An independent description can clarify this participant.',
                    value, metric, role=row['role'], central=row['central_role'] == 'subject',
                    retained_scope=row['scope'],**bound)
                produced = True
            elif row['component'] == 'predicate':
                try: node = native_at(root, address)
                except (KeyError, IndexError, TypeError): continue
<<<<<<< HEAD
                info=_need_parts(node,root=root,address=address)
=======
                info=_need_parts(node)
>>>>>>> 527c35ab (Simplify repo)
                if info is None: continue
                surface,roles=info
                property_need=node.predicate=='unresolved_property'
                question=(f'What property does {surface} describe for this participant? An independent description can clarify it.' if property_need else
                          f'What happens when {surface} is used with these participants? Describe a condition, relationship or consequence.')
                add(source, address, 'reading_property' if property_need else 'reading_relationship',question,
                    node, metric, roles=encode(roles),
                    central=True, retained_scope=row['scope'])
                produced = True
<<<<<<< HEAD
            elif isinstance(value,(Atom,Form)) and row['status'] in {'unresolved_structure','unresolved_attachment','unresolved_context','unresolved_operand','unknown_operand'}:
=======
            elif isinstance(value,(Atom,Form)) and row['status'] in {'unresolved_structure','unresolved_attachment','unresolved_context'}:
>>>>>>> 527c35ab (Simplify repo)
                add(source,address,'reading_structure',
                    'Which participants and relationships belong together in this unresolved description? An additional sentence can clarify them.',
                    value,metric,central=False,retained_scope=row['scope'])
                produced=True
        if not produced and not metric['coverage_known']:
            add(source, (), 'reading_structure',
                'Which participants and relationships belong together in this unresolved description? An additional sentence can clarify them.',
                root, metric, central=False)
<<<<<<< HEAD
    accepted_declarations={source for row in getattr(world,'reading_definitions',{}).values()
                           for source in (row['source'],*row.get('equivalent_sources',()))}
    for source, record in catalog.items():
        if source in world.active_roots or source in unread or source in accepted_declarations: continue
=======
    for source, record in catalog.items():
        if source in world.active_roots or source in unread: continue
>>>>>>> 527c35ab (Simplify repo)
        # A missing tree cannot supply semantic relevance to a goal. Preserve
        # an explicit definition's known RHS as an inquiry link, not an
        # installed alias or an invented grounding measurement.
        from .external_learning import _action_definition
        from .grounding import atoms
        from .acquisition import regular_forms
        definition=_action_definition(record.get('text',''))
        relevant=False
        if definition and native_goal is not None:
            surface,known,_=definition
            predicate=world.forms.get(known,known)
            forms={form for form,_ in regular_forms(surface)}
            relevant=any(a.predicate==predicate or dict(a.roles).get('surface') in forms
                         for a in atoms(native_goal))
<<<<<<< HEAD
        add(source, (), 'reading_structure',
            'This source has no retained native relationship. Can you describe its participants and their relationship in an additional sentence?',
            record.get('text',''), {}, central=False,
            **({'definition_surface':definition[0],'search_topics':[definition[0]]} if definition else {}),
            **({'goal_relevance':'unresolved'} if goal_refs and not relevant else {}))
    priority = {'reading_category': 0, 'reading_relationship': 1, 'reading_property': 1, 'reading_structure': 2}
    items.sort(key=lambda row: (row.get('goal_relevance')=='unresolved',not row.get('central',False), priority[row['kind']], row['document'] or '', row['unit'] or 0, repr(row['address'])))
=======
        if goal_refs and not relevant: continue
        add(source, (), 'reading_structure',
            'This source has no retained native relationship. Can you describe its participants and their relationship in an additional sentence?',
            record.get('text',''), {}, central=False,
            **({'definition_surface':definition[0],'search_topics':[definition[0]]} if definition else {}))
    priority = {'reading_category': 0, 'reading_relationship': 1, 'reading_property': 1, 'reading_structure': 2}
    items.sort(key=lambda row: (not row.get('central',False), priority[row['kind']], row['document'] or '', row['unit'] or 0, repr(row['address'])))
>>>>>>> 527c35ab (Simplify repo)
    return items[:limit]


def respond(engine, target, reply, *, unit_budget=128, speaker=None, addressee=None):
    if (not isinstance(target, dict) or target.get('mode') != 'reading_collection'
            or target.get('revision') != engine.seq):
        raise Gap('stale_or_unknown_clarification')
    scope = target.get('source_scope')
    current = questions(engine, scope, target.get('goal'), limit=engine.MAX_PROSE_UNITS, unit_budget=unit_budget)
    matches = [q for q in current if q['id'] == target.get('id')]
    if len(matches) != 1 or digest(matches[0]) != digest(target):
        raise Gap('stale_or_unknown_clarification')
    if isinstance(reply, str): text = reply.strip()
    elif isinstance(reply, dict) and set(reply) == {'evidence'} and isinstance(reply['evidence'], str):
        text = reply['evidence'].strip()
    else: raise Gap('ordinary_reading_evidence_required')
    if not text: raise Gap('ordinary_reading_evidence_required')
    document_id = 'clarification:' + target['id'] + ':' + str(engine.seq + 1)
    conversational=engine.support_scopes[scope].get('mode')=='conversational_reading'
    reply_to=None;correction={}
    if conversational:
        # The old source owns the need, not the authorship of its answer.
        # Keep a reply as a new ordinary turn with explicitly supplied people;
        # it may refine the original meaning but cannot authenticate itself.
        from .clarification import reading_reply_context
        # questions() has just validated this target against the same cached
        # native view. Reuse that snapshot rather than spending another
        # reconstruction allowance or inheriting an unrelated latest topic.
        current_world=engine._prose_cache[scope]['query_reader']._active_cache['world']
        reply_to=reading_reply_context(current_world,target)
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
        receipt = read_prose(engine, [{'id': document_id, 'text': text}], source_scope=scope, unit_budget=unit_budget)
    reader,work=_receipt_view(receipt)
    native,answer=_goal_answer(engine,scope,target.get('goal'),reader,work)
    following=_questions_from_view(engine,scope,target.get('goal'),reader,work,native,answer,limit=1)
    return {'accepted': True, 'revision': engine.seq, 'source_scope': scope,**correction,
            'evidence_document': document_id, 'reading_work': work,
            'pending': not work['completed'], 'answer': answer,
            'next': following[0] if following else None,
            **({'source_mode':'conversational_reading','evidence_turn':document_id,
                'speaker':speaker,'addressee':addressee,
                **({'reply_to':reply_to} if reply_to else {})} if conversational else {}),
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
    if waiting and not (progress and progress['qualified']):
        admit(list(waiting.values()),None)
        answer,progress,needs,reading_work=current()
    tasks,pending=schedule(needs)
    while pending and len(queried)<max_queries and remaining and not (progress and progress['qualified']):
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
    if pending and not qualified:
        if len(queried)>=max_queries:budgets.append('query_budget')
        if not remaining:budgets.append('candidate_budget')
    budgets.extend(row['reason'] for row in deferred.values())
    if not reading_work['completed']:budgets.append('reading_refinement_budget')
    return {'revision':engine.seq,'source_scope':source_scope,'queries':queried,
            'accepted_documents':accepted,'reused_documents':reused,
            'rejected_sources':rejected,'deferred_sources':list(deferred.values()),'runs':runs,
            'search_progress_retained':retained,
            'remaining_candidates':remaining,'pending_topics':pending if not qualified else [],
            'answer':answer,'goal_progress':progress,'goal_qualified':qualified,
            'open_questions':needs,'reading_work':reading_work,
            'work':{'queries':len(queried),'query_budget':max_queries,
                    'source_units_read':decoded_units,'source_units_accepted':max_candidates-remaining,
                    'candidate_budget':max_candidates,
                    'exhausted':bool(budgets),'exhaustion_reasons':sorted(set(budgets)),
                    'completed':not budgets},
            'committed':False,'certifies_truth':False,'authorizes_action':False}
