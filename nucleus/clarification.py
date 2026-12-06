"""Questions over open native dependencies, not guesses about arbitrary words.

The queue is a projection of retained evidence. Replies use the existing journal,
typed lessons and source observations; this module stores no parallel truth.
"""
from .model import Atom, Form, Ref, Var, atom, decode, encode
from .grounding import atoms, digest, deferred_gap_keys, gap_key


def reading_source_binders(root,address):
    """Return only binders that actually own this source occurrence.

    A variable in an isolated predicate is not an owned participant. The
    immutable source path supplies its binder; a domain is outside that
    binder's body and cannot borrow it.
    """
    node=root;binders=[];path=()
    for key in address:
        if isinstance(node,Atom) and isinstance(key,str):
            node=dict(node.roles)[key]
        elif isinstance(node,Form) and type(key) is int:
            if node.var is not None:
                if node.op not in {'forall','exists'}:raise KeyError(key)
                binders.append((path,node))
            node=node.args[key]
        elif isinstance(node,Form) and key=='domain':node=node.domain
        else:raise KeyError(key)
        path=(*path,key)
    return tuple(binders)


def _reading_reply_topic(kind,value,*,variables=()):
    if kind=='reading_category':
        return ('subject',value) if isinstance(value,Ref) and value.sort=='kind' else None
    if kind not in {'reading_property','reading_relationship'}:return None
    from .concepts import guarded_action_view, open_description_parts
    view=guarded_action_view(value,instances=True)
    parts=view['action'] if view is not None else open_description_parts(value,variables=bool(variables))
    if parts is None:return None
    roles=parts[1];role='subject' if 'subject' in roles else 'patient'
    owner=roles.get(role)
    from .reasoning import free_vars
    if free_vars(value)-set(variables):return None
    if (isinstance(owner,Ref) and owner.sort in {'kind','entity','agent'}
            or isinstance(owner,Var) and owner in variables
            or isinstance(owner,(Atom,Form)) and not free_vars(owner)):
        return role,owner
    return None


def _reading_reply_scopes(root,address):
    """Keep the exact unary force/binders around a selected reply topic.

    Positive conjunction permits an independently usable child. Alternative
    and conditional branches require a richer reply contract; no branch is
    silently selected or projected by this adapter.
    """
    scopes=[];node=root
    for key in address:
        if isinstance(node,Form) and type(key) is int:
            if node.op=='and' and node.var is None:pass
            elif key==0 and len(node.args)==1 and node.op in {
                    'forall','exists','not','past','possible','capable','permitted','obligatory','necessary',
                    'possibility','capability','permission','obligation','necessity'}:
                scopes.append(node)
            else:return None
            node=node.args[key]
        elif isinstance(node,Atom) and key=='content':
            fields=dict(node.roles)
            if node.predicate=='qualified' and 'content' in fields and fields.get('occurrence') is False:
                scopes.append(node)
            elif node.predicate=='unresolved_fragment' and fields.get('reason')=='descriptive_context_open':pass
            elif node.predicate=='modal_unspecified':scopes.append(node)
            else:return None
            node=fields[key]
        else:return None
    return tuple(scopes)


def _reading_topic_source(context):
    topic=context.get('topic') or {};owner=topic.get('source_owner')
    if owner is None:return None,()
    from .situations import native_at
    if (not isinstance(owner,dict) or set(owner)!={'source','root','address'}
            or owner['source']!=context['source']
            or owner['address']!=[*context['address'],topic.get('role')]):raise ValueError('reply_context')
    root=decode(owner['root'])
    if native_at(root,context['address'])!=decode(context['value']):raise ValueError('reply_context')
    binders=reading_source_binders(root,context['address'])
    if _reading_reply_scopes(root,context['address']) is None:raise ValueError('reply_context')
    return root,binders


def _reading_topic_current(world,context):
    """Validate an owned operand, without requiring its predicate to close."""
    owner=context['topic'].get('source_owner')
    if owner is None:return None
    from .situations import native_at,active_occurrence_dependencies
    from .reasoning import semantic_key
    record=getattr(world,'active_roots',{}).get(owner['source'])
    if not record or record.get('trace') not in world.traces:return None
    try:
        original,binders=_reading_topic_source(context)
        current=record['root']
        current_binders=reading_source_binders(current,context['address'])
        old_scopes=_reading_reply_scopes(original,context['address'])
        new_scopes=_reading_reply_scopes(current,context['address'])
        if new_scopes is None or len(old_scopes)!=len(new_scopes) or len(binders)!=len(current_binders):return None
        for left,right in zip(old_scopes,new_scopes):
            if isinstance(left,Form):
                if (not isinstance(right,Form) or left.op!=right.op
                        or bool(left.var)!=bool(right.var)
                        or semantic_key(left.domain)!=semantic_key(right.domain)):return None
            elif not isinstance(right,Atom) or left.predicate!=right.predicate or {
                    k:v for k,v in left.roles if k!='content'}!={k:v for k,v in right.roles if k!='content'}:return None
        wanted=decode(context['topic']['value']);found=native_at(current,owner['address'])
        if isinstance(wanted,Var):
            matches=[current_binders[index][1].var for index,(_,binder) in enumerate(binders) if binder.var==wanted]
            if len(matches)!=1 or found!=matches[0] or found.sort!=wanted.sort:return None
        elif wanted!=found:return None
        checked=active_occurrence_dependencies(world,owner['source'],record,tuple(owner['address']),
                                              (record['trace'],),world.step)
        return checked[0] if checked is not None else None
    except (KeyError,IndexError,TypeError,ValueError):return None


def reading_reply_operand(world):
    """Use the selected topic with its current source occurrence dependencies."""
    from .world import Gap
    context=getattr(world,'reading_reply_context',None)
    if not context or 'topic' not in context:return None
    owner=decode(context['topic']['value'])
    if getattr(world,'reading_reply_unavailable',None)==owner:raise Gap('reading_reply_owner_unavailable')
    if context['topic'].get('source_owner') is not None:
        dependencies=_reading_topic_current(world,context)
        if dependencies is None:raise Gap('reading_reply_owner_unavailable')
        # This references the independently usable operand, not certification
        # of the source's unresolved predicate or an observed new witness.
        for trace in dependencies:
            marker='concept_constituent:'+trace
            if marker not in world.interpretation_refs:world.interpretation_refs.append(marker)
    return owner


def _reading_wrapped(root,address,node):
    scopes=_reading_reply_scopes(root,address)
    if scopes is None:raise ValueError('reply_context')
    # An explicit past predicate may repeat the selected source's innermost
    # past marker. It names that same retained time scope, not a second past.
    if (scopes and isinstance(scopes[-1],Form) and scopes[-1].op=='past'
            and isinstance(node,Form) and node.op=='past' and len(node.args)==1
            and node.var is None and node.domain is None):node=node.args[0]
    for scope in reversed(scopes):
        node=(Form(scope.op,(node,),scope.var,scope.domain) if isinstance(scope,Form) else
              atom(scope.predicate,**{**dict(scope.roles),'content':node}))
    return node


def reading_reply_scoped(world,node):
    """Return a supplied relation in the source-owned topic's original scope."""
    context=getattr(world,'reading_reply_context',None)
    if not context or not context.get('topic',{}).get('source_owner'):return node
    root,_=_reading_topic_source(context)
    return _reading_wrapped(root,context['address'],node)


def reading_reply_requires_scope(world):
    context=getattr(world,'reading_reply_context',None)
    if not context or not context.get('topic',{}).get('source_owner'):return False
    root,_=_reading_topic_source(context)
    return bool(_reading_reply_scopes(root,context['address']))


def validate_reading_reply_context(context):
    """Validate durable question ownership, without certifying its meaning."""
    required={'id','kind','value','source','address','question'}
    if (not isinstance(context,dict) or not required<=set(context)
            or not set(context)<=required|{'topic','context_owner'}
            or not all(isinstance(context.get(key),str) and 0<len(context[key])<=4096
                       for key in ('id','source','question'))
            or not isinstance(context.get('address'),list)
            or any(not isinstance(part,str) and type(part) is not int for part in context['address'])):
        raise ValueError('reply_context')
    try:
        value=decode(context['value']);root,binders=_reading_topic_source(context)
        selected=_reading_reply_topic(context['kind'],value,variables={node.var for _,node in binders})
        if selected is None:raise ValueError('reply_context')
        topic=context.get('topic')
        if context['kind']!='reading_category' and topic is None:raise ValueError('reply_context')
        if topic is not None:
            if (not isinstance(topic,dict) or not {'role','value'}<=set(topic)
                    or not set(topic)<={'role','value','introduction','source_owner'}
                    or (topic['role'],decode(topic['value']))!=selected):raise ValueError('reply_context')
            introduction=topic.get('introduction')
            if not isinstance(selected[1],Ref):
                if root is None or introduction is not None:raise ValueError('reply_context')
            elif selected[1].sort!='kind':
                if (not isinstance(introduction,dict) or set(introduction)!={'source','trace'}
                        or not all(isinstance(v,str) and 0<len(v)<=4096 for v in introduction.values())):
                    raise ValueError('reply_context')
            elif introduction is not None:raise ValueError('reply_context')
        owner=context.get('context_owner')
        if owner is not None:
            if (not isinstance(owner,dict) or set(owner)!={'source','root','context'}
                    or not isinstance(owner['source'],str) or not 0<len(owner['source'])<=4096):
                raise ValueError('reply_context')
            root=decode(owner['root']);fields=dict(root.roles) if isinstance(root,Atom) else {}
            if (not isinstance(root,Atom) or root.predicate!='unresolved_fragment'
                    or fields.get('reason')!='descriptive_context_open'
                    or fields.get('context_source')!=owner['source']
                    or fields.get('context')!=decode(owner['context'])):raise ValueError('reply_context')
    except (TypeError,KeyError,IndexError,AttributeError):raise ValueError('reply_context') from None
    return context


def reading_reply_context(world,target):
    """Capture the selected native topic and its exact source context owner."""
    record=getattr(world,'active_roots',{}).get(target['source'],{})
    root=record.get('root')
    try:binders=reading_source_binders(root,target['address'])
    except (KeyError,IndexError,TypeError):binders=()
    selected=_reading_reply_topic(target.get('kind'),decode(target.get('value')),variables={node.var for _,node in binders})
    if selected is None:return None
    required=('id','kind','value','source','address','question')
    context={key:target[key] for key in required};role,owner=selected
    if target['kind']!='reading_category':
        topic={'role':role,'value':encode(owner)}
        scopes=_reading_reply_scopes(root,target['address'])
        temporal_owner=scopes is not None and any(
            isinstance(scope,Form) and scope.op=='past' or
            isinstance(scope,Atom) and scope.predicate=='qualified'
                and set(dict(scope.roles))!={'content','occurrence'} for scope in scopes)
        if not isinstance(owner,Ref) or temporal_owner:
            from .situations import native_at
            try:
                if native_at(root,target['address'])!=decode(target['value']):return None
                if _reading_reply_scopes(root,target['address']) is None:return None
            except (KeyError,IndexError,TypeError):return None
            topic['source_owner']={'source':target['source'],'root':encode(root),'address':[*target['address'],role]}
        if isinstance(owner,Ref) and owner.sort!='kind':
            entity=world.entities.get(owner)
            trace=world.traces.get(entity.introduction) if entity is not None else None
            if trace is None:return None
            topic['introduction']={'source':trace.input_id,'trace':entity.introduction}
        context['topic']=topic
    root=record.get('root');fields=dict(root.roles) if isinstance(root,Atom) else {}
    if isinstance(root,Atom) and root.predicate=='unresolved_fragment' and fields.get('reason')=='descriptive_context_open':
        from .situations import context_owner_root
        anchor=fields.get('context_source',target['source'])
        origin=world.active_roots.get(anchor)
        requirement=record.get('context_requirement',{})
        if origin is None and requirement.get('source')!=anchor:return None
        original=context_owner_root(origin) if origin is not None else requirement['root']
        context['context_owner']={'source':anchor,'root':encode(original),
                                  'context':encode(dict(original.roles)['context'])}
    return validate_reading_reply_context(context)


def apply_reading_reply_context(world,context):
    """Use question ownership for a reply, retaining missing dependencies."""
    from copy import deepcopy
    validate_reading_reply_context(context)
    _,binders=_reading_topic_source(context)
    _,owner=_reading_reply_topic(context['kind'],decode(context['value']),variables={node.var for _,node in binders})
    world.reading_reply_context=deepcopy(context)
    world.__dict__.pop('reading_reply_unavailable',None)
    available=True
    if context.get('topic',{}).get('source_owner') is not None:
        available=_reading_topic_current(world,context) is not None
    if isinstance(owner,Ref) and owner.sort!='kind':
        introduction=context['topic']['introduction'];entity=world.entities.get(owner)
        trace=world.traces.get(entity.introduction) if entity is not None else None
        available=bool(available and entity is not None and entity.introduction==introduction['trace']
                       and trace is not None and trace.input_id==introduction['source'])
    if available and isinstance(owner,Ref):
        world.focus=world.meaning_focus=owner
    elif available:
        # A bound or structured operand is available to the owned reply
        # adapter, never installed as an unrelated discourse witness.
        world.focus=world.meaning_focus=None
    else:
        # Do not rebind an orphaned answer to a different recent participant.
        # Explicit independent clauses remain decodable in the same reply.
        world.focus=world.meaning_focus=world.discourse_focus=None
        world.discourse_participants=();world.discourse_input='';world.discourse_step=-1
        world.reading_reply_unavailable=owner
    scope=context.get('context_owner')
    if scope is None and 'context_owner' not in context:
        # Older journals stored only the six question fields. Recover an
        # available native owner; never substitute the most recent context.
        recovered=reading_reply_context(world,context)
        scope=recovered.get('context_owner') if recovered is not None else None
    if scope is not None:
        from .situations import context_owner_root
        root=decode(scope['root']);origin=getattr(world,'active_roots',{}).get(scope['source'])
        valid=origin is not None and context_owner_root(origin)==root and origin.get('trace') in world.traces
        world.active_open_context={'context':decode(scope['context']),'source':scope['source'],
                                   'trace':origin['trace'] if valid else None,'owner_root':root}
    else:
        # The selected unscoped question is independent of a later opener.
        world.__dict__.pop('active_open_context',None)


def questions(engine, goal=None):
    world=engine.w;items={};irrelevant=set();answer=None
    if goal is not None:
        answer=engine.ask(goal)
        if answer.get('complete') and answer['status']!='conflict':return []
<<<<<<< HEAD:nucleus/clarification.py
        irrelevant=deferred_gap_keys(answer)
=======
        irrelevant={g['input'] for g in answer.get('coverage',{}).get('irrelevant',[])}
        pending = answer.get('measurement', {})
        if pending.get('reason') == 'measurement_missing':
            return [{'id':digest(['measurement',goal,pending]),'revision':engine.seq,'kind':'evidence',
                     'goal':goal,'question':pending['question'],'targets':[],
                     'evidence':[{'input':world.traces[t].input_id,'step':world.traces[t].step,
                                  'text':world.traces[t].text,'reason':'measurement_missing'} for t in pending['evidence']],
                     'response':{'evidence':'an observed amount'}}]
>>>>>>> 4135b49b (Ground comparative language in native measured relationships):cemm_grounded/clarification.py
    def add(kind,key,question,evidence,**fields):
        ident=digest(['clarification',kind,key])
        item=items.setdefault(ident,{'id':ident,'revision':engine.seq,'kind':kind,'question':question,
                                    'evidence':[],'targets':[],**fields})
        if evidence not in item['evidence']:item['evidence'].append(evidence)
        return item
    targets=engine.learning_targets();action_profiles={};behavior_profiles={};behavior_rules=None
    for target in targets:
        gap=target['gap'];detail=gap['detail'];reason=gap['reason']
        if gap_key(gap) in irrelevant:continue
        evidence={k:gap[k] for k in ('input','step','text','reason')}
        if reason == 'competing_source_definitions' and detail.get('sources'):
            surface = detail['surface']
            item = add('definition_review', surface, f'Which meaning of {surface} applies to this episode?',
                       evidence, surface=surface, sources=detail['sources'],
                       response={'source':'one of the positive definition sources'})
            item['targets'].append(target['id'])
            continue
        if detail.get('open_interactions'):
            interactions = [r for r in detail['open_interactions'] if r['preferred']]
            if len(interactions) == 1:
                surface = interactions[0]['surface']
                item = add('action', ('open_interaction', surface), target['question'], evidence, surface=surface,
                           response={'definition':f'{surface} means <known action form>'})
            else:
                item = add('construction', gap['input'], target['question'], evidence, step=gap['step'],
                           response={'rephrase':'one sentence with an explicit subject and action'})
            item.setdefault('open_interactions', []).extend(detail['open_interactions'])
            item['targets'].append(target['id'])
            continue
        if detail.get('partial_frame') and (target['kind'] == 'composition' or reason.startswith('unknown_action:')):
            phrase = ' and '.join(f'“{piece}”' for piece in detail['partial_frame']['unintegrated'])
            item = add('evidence', gap['input'], f'In “{gap["text"]}”, what do you mean by {phrase}?',
                       evidence, step=gap['step'], response={'rephrase':'a clarification of this sentence'})
            item['targets'].append(target['id'])
            continue
        if reason in {'unknown_reference_descriptor','demonstrative_reference_unresolved'} and detail.get('descriptor') and 'candidates' in detail:
            word = detail['descriptor']
            choices = [{'label':row['label'], 'meaning':row['meaning'],
                        'reply':{'referent':row['referent']}, 'antecedent':row['antecedent']} for row in detail['candidates']]
            question = (f'What does “{word}” mean in this sentence?' if reason == 'unknown_reference_descriptor'
                        else f'Which {word} do you mean?')
            item = add('pointed_reference',gap['input'],question,evidence,source=gap['input'],
                       descriptor=word,choices=choices,response={'meaning':'a known description for this use', **({'referent':'one listed referent'} if choices else {})})
            item['targets'].append(target['id'])
            continue
        if reason=='native_unbound':
            for row in detail['unknowns']:
                surface=row['surface']
                item=add('native_word',surface,f'What native meaning does {surface} have?',evidence,surface=surface,
                         response={'piece':'reviewed native kind, property, action or operator binding'})
                if target['id'] not in item['targets']:item['targets'].append(target['id'])
            continue
        if reason=='request_addressee_missing':
            item=add('context',gap['input'],'Who is being asked to do this?',evidence,
                     response={'addressee':'person name'},step=gap['step'])
            item['targets'].append(target['id']);continue
        if reason in {'missing_possession','ambiguous_possession'}:
            owner=decode(detail.get('owner'));entity=world.entities.get(owner)
            record=engine.records[gap['step']-1]
            name=(entity.display or entity.label) if entity else detail.get('owner_label') or 'the stated owner'
            noun=detail.get('kind','item')
            question=f'Which {noun} does {name} refer to? Please make the owner and item explicit in this sentence.'
            item=add('context',gap['input'],question,evidence,owner=detail.get('owner'),item_kind=noun,
                     response={'rephrase':'one sentence establishing the owner/item context and preserving the intended claim'},step=gap['step'])
            item['targets'].append(target['id']);continue
        if reason=='result_boundary_unresolved':
            surface=detail['surface'];patient=detail['patient_surface']
            item=add('property',('boundary',gap['input'],surface),
                     f'Is {surface} a result property of {patient}, or part of its name? If it is a property, what known property does it mean?',evidence,
                     surface=surface,candidate_meaning=detail['candidate_meaning'],
                     response={'property':'explicit known property, if intended','rephrase':'otherwise, state the intended entity and action'},
                     scope='unconfirmed result boundary',step=gap['step'])
            item['targets'].append(target['id']);continue
        if reason.startswith('unknown_property:'):
            surface=reason.split(':',1)[1]
            item=add('property',surface,f'What property does {surface} describe here?',evidence,surface=surface,
                     response={'property':'an already grounded property word','rephrase':'or one corrected source sentence'},
                     scope='episode lexical property',step=gap['step'])
            item['targets'].append(target['id']);continue
        if reason=='unknown_effect_outcome':
            footprint=[(decode(row['subject']),row['dimension']) for row in detail['footprint']]
            affected={(ref,slot) for ref,slot in world.history if (ref,slot) in footprint or (ref,'*') in footprint}
            boundary=(gap['step'],detail['phase'])
            open_addresses=[(ref,slot) for ref,slot in affected if not world.values(ref,slot) and any((step,world.traces[tr].phase)<=boundary for step,_,tr in world.history[ref,slot])]
            if goal is None and not open_addresses:continue
            labels={ref:(ent.display or ent.label) for ref,ent in world.entities.items()}
            wording=', '.join("the "+labels.get(ref,ref.name)+"'s "+slot+' state' for ref,slot in sorted(open_addresses,key=str))
            question='What was observed after this action'+(' about '+wording if wording else '')+'?'
            record=engine.records[gap['step']-1]
            item=add('evidence',target['id'],question,evidence,response={'evidence':'an explicit observation after the action'},
                     context={k:record[k] for k in ('speaker','addressee')},footprint=detail['footprint'])
            item['targets'].append(target['id']);continue
        if target['kind']=='relational_operand':
            from .relational import description_report
            _,_,missing=description_report(world,decode(detail.get('meaning')))
            produced=False
            for dependency in missing:
                operand=decode(dependency.get('operand'));expected=dependency.get('expected','entity')
                if dependency.get('status')!='unknown' or not isinstance(operand,Ref) or operand.sort!='kind':continue
                if expected not in world.seed['kinds']:continue
                label=operand.name
                hint='' if expected=='entity' else f' This use requires a {expected}.'
                item=add('category',encode(operand),f'What kind of thing is {label}?'+hint,evidence,
                         subject=encode(operand),requirements=[],response={'kind':'grounded category name'})
                produced=True
                requirement={'role':dependency['role'],'expected':expected}
                if requirement not in item['requirements']:item['requirements'].append(requirement)
                if target['id'] not in item['targets']:item['targets'].append(target['id'])
            if produced:continue
            item=add('evidence',target['id'],'Which category or relationship in this description should be corrected?',evidence,
                     response={'rephrase':'one complete replacement sentence'},step=gap['step'])
            item['targets'].append(target['id']);continue
        if target['kind'] in {'lexical_action','action_schema','definition'}:
            surface=detail.get('dependency') if target['kind']=='definition' else reason.split(':',1)[-1]
            # A lexical answer is actionable only when the parser retained its
            # argument structure, or a reviewed definition explicitly names it.
            if target['kind']!='definition' and not any(a.predicate=='unresolved_action' for a in atoms(decode(detail.get('meaning')))):
                kind='construction';question='Please rephrase this clause; its action and arguments are not resolved.'
                fields={'response':{'rephrase':'one complete replacement sentence'},'step':gap['step']}
                key=gap['input']
            else:
                kind='action';question=target['question'];key=surface
                fields={'surface':surface,'proposal':target.get('proposal'),
                        'response':{'definition':f'{surface} means <known action form>'},'scope':'episode lexical meaning'}
                interpretations=detail.get('result_interpretations',[])
                if interpretations:
                    fields['choices']=[{'label':row['relation'],'meaning':row['meaning'],
                        'reply':{'definition':f'{surface} means {row["definition"]}'}} for row in interpretations]
                    question=f'What does {surface} mean here: '+' or '.join(row['relation'] for row in interpretations)+', or something else?'
                domain=detail.get('contract_domain')
                if domain is not None:
                    fields['contract_domain']=domain
                    options=domain['options']
                    if not interpretations and 0<len(options)<=4:
                        fields['choices']=[{'label':row['frame'],'reply':{'definition':f'{surface} means {row["definition"]}'}} for row in options]
                        question=f'What does {surface} mean here? If these uses share one sense, '+ ' or '.join(row['frame'] for row in options)+' fits the known roles. Another meaning is possible.'
                # Reuse consequences learned from other descriptions of the
                # same exact participant roles. Do not ask for an entire
                # dictionary definition if useful partial meaning exists.
                if target['kind'] in {'lexical_action','action_schema'}:
                    uses={a for a in atoms(decode(detail.get('meaning'))) if a.predicate=='unresolved_action' and dict(a.roles).get('surface')==surface}
                    if len(uses)==1:
                        roles={k:v for k,v in next(iter(uses)).roles if k!='surface'}
                        # Avoid scanning/auditing for every ordinary lexical gap.
                        from .concepts import action_rule_parts, retained_sources
                        if surface not in action_profiles:
                            has_rules=any((parts:=action_rule_parts(raw)) is not None and dict(parts[0].roles).get('surface')==surface for _,raw in retained_sources(world,world.step))
                            action_profiles[surface]=engine.action_models(surface) if has_rules or world.chronological else []
                        matches=[p for p in action_profiles[surface] if decode(p['roles'])==roles or
                                 p.get('mode')=='observational_hypothesis' and any(decode(s['participants'])=={r:v for r,v in roles.items() if r!='duration'} and bool(p.get('temporal'))==('duration' in roles) for s in p['observations'])]
                        if len(matches)==1:
                            profile=matches[0];key=(surface,digest(encode(roles)))
                            fields['action_model']=profile
                            fields['response']={'evidence':'an additional description of the action, its prerequisites or effects','definition':fields['response']['definition']}
                            fields.pop('choices',None);fields['scope']='role-bound partial action meaning'
                            question=(f'The descriptions of {surface} give conflicting effects. Which conditions distinguish them?' if profile['status']=='disputed' else
                                      f'The described effects of {surface} are retained. What other states or resources change, or what must be true beforehand?')
                            if profile.get('mode')=='observational_hypothesis':
                                question=profile['question'];fields['scope']='observed association, not established causation'

                        if world.chronological and detail.get('retained_trace') and all(isinstance(v,Ref) and v.sort=='entity' for v in roles.values()):
                            from .concepts import action_rules,behavior_comparisons
                            if behavior_rules is None:behavior_rules=list(action_rules(world))
                            if behavior_rules:
                                if surface not in behavior_profiles:behavior_profiles[surface]=behavior_comparisons(world,surface,rules=behavior_rules)
                                comparisons=[p for p in behavior_profiles[surface] if p['input']==gap['input']]
                                if len(comparisons)==1:
                                    comparison=comparisons[0];fields['behavior_comparison']=comparison
                                    fields['scope']='described effects under a shared-sense assumption, not a verified occurrence'
                                    fields['response']['evidence']='a description of the missing condition'
                                    fields['response']['observation']='an explicit observation about the original participant'
                                    record=engine.records[gap['step']-1]
                                    fields['context']={k:record[k] for k in ('speaker','addressee')}
                                    fields.pop('choices',None);fields['proposal']=None;key=(surface,gap['input'])
                                    if comparison['status'] in {'disputed_sources','discrepancy'}:
                                        question=f'The reported outcome of {surface} conflicts with the documented expectations. Does it mean the same action here, and what condition explains the difference?'
                                    elif comparison['status']=='needs_observation':
                                        missing=', '.join(c['role']+' '+c['dimension'] for c in comparison['checks'] if c['status']=='needs_observation')
                                        question=f'The documentation suggests an effect of {surface}. What was observed before and after regarding {missing}?'
                                    else:question=f'The reported outcome of {surface} matches the documented effect. What prerequisites or other effects does the action have?'

        elif target['kind']=='identity':
            kind='reference';key=target['id'];question=target['question']
            fields={'response':{'bindings':'one listed binding map'},'alternatives':detail['alternatives']}
            if detail.get('source_roots'):fields['source_roots']=detail['source_roots']
            if detail.get('converged_root'):fields['converged_root']=detail['converged_root']
        elif target['kind']=='nominal_head':
            kind='nominal';key=detail['compound'];question=target['question']
            fields={'proposal':target.get('proposal'),'response':{'confirm':'yes or no'} if target.get('proposal') else {'rephrase':'one complete replacement sentence'},'step':gap['step']}
        else:
            kind='construction';key=gap['input'];question='Please rephrase this clause; its structure is not supported yet.'
            if target['kind'] in {'role_conflict','state_constraint','state_input'}:
                kind='evidence';question=target['question']
            fields={'response':{'rephrase':'one complete replacement sentence'},'step':gap['step']}
            if reason=='tense_scope_ambiguous':
                surface=detail['surface'];question=f'Have you already completed the action ({surface}), or are you describing a usual action?'
                fields['alternatives']=detail['alternatives']
                fields['response']={'rephrase':'one sentence with explicit time, such as I did ... for a completed action'}
            if reason.startswith('missing_reference:'):
                label=reason.split(':',1)[1]
                question=f'Which {label} do you mean? Please identify it in the statement.'
            elif reason.startswith(('unresolved_nominal:','nominal_scope_unresolved:')):
                label=reason.split(':',1)[1]
                question=f'I could not place “{label}” in this meaning. Could you describe that part more explicitly?'
            elif reason=='wh_meaning_unresolved':
                question='What exactly would you like to find out? Could you restate the question?'
            if reason=='instrumental_attachment_ambiguous':
                question='Which participant performs the method described after “using”?'
                fields['response']={'rephrase':'one sentence explicitly attaching the method to its controller'}
                fields['alternatives']=detail.get('alternatives',[])
            if reason.startswith('unresolved_fragment:') and detail.get('surface'):
                key=(gap['input'],detail['surface'])
                question='What does “'+detail['surface']+'” mean within this statement?'
                fields['surface']=detail['surface']
        item=add(kind,key,question,evidence,**fields)
        if target['id'] not in item['targets']:item['targets'].append(target['id'])
    # Labels in an asserted taxonomy are evidence for the stated relation, but
    # a chain of unfamiliar labels is not a grounded conceptual prerequisite.
    # Inspect positive classification edges only; never guess noun roles from
    # token spelling, or promote classifications from a nonasserting scope.
    paths={}
    def ancestry(ref):
        if ref not in paths:paths[ref]=world.type_paths(ref)
        return paths[ref]
    def anchored(ref):return ref.name in world.seed['kinds'] or any(r.name in world.seed['kinds'] for r in ancestry(ref))
    for step,node,trace in world.assertions:
        if not isinstance(node,Atom):continue
        pair=('subject','kind') if node.predicate=='isa' else world.seed.get('relations',{}).get(node.predicate,{}).get('classification')
        if not pair:continue
        parent=dict(node.roles).get(pair[1])
        if not isinstance(parent,Ref) or parent.sort!='kind' or anchored(parent):continue
        unknown={parent,*ancestry(parent)}
        # Choose terminal ancestors; an unanchored cycle yields one stable
        # representative, not an infinite loop or a false claim of grounding.
        terminal={ref for ref in unknown if all(ref in ancestry(other) for other in ancestry(ref))}
        chosen={min({ref,*ancestry(ref)},key=lambda r:r.name) for ref in terminal}
        source=world.traces[trace]
        evidence={'input':source.input_id,'step':step,'text':source.text,'reason':'ungrounded_category'}
        for ref in sorted(chosen,key=lambda r:r.name):
            item=add('category',encode(ref),f'What kind of thing is {ref.name}? Its stated category chain has no grounded parent yet.',evidence,
                     subject=encode(ref),requirements=[],response={'kind':'grounded category name'})
            if trace not in item['targets']:item['targets'].append(trace)
    # An ambiguous modal may be fully parsed. Retain its scope as an open choice
    # even when no lexical gap exists, including inside a retained partial tree.
    source_nodes=[(node,world.traces[tr].input_id,world.traces[tr].step,world.traces[tr].text)
                  for tr,(node,_) in world.claims.items() if world.traces[tr].rule=='source_meaning']
    source_nodes.extend((decode(g['detail'].get('meaning')),g['input'],g['step'],g['text']) for g in world.gaps)
    # Structural understanding is not taxonomic knowledge. Ask about unknown
    # kind identities that appear in native roles, including open fragments.
    # Do not promote a role requirement into an asserted classification.
    from .model import Form
    def categories(value):
        if isinstance(value,Ref):
            if value.sort=='kind':yield value
            elif value in world.entities and world.entities[value].kind!='entity':yield Ref(world.entities[value].kind,'kind')
        elif isinstance(value,Atom):
            if value.predicate=='pointed_name':return
            for _,v in value.roles:yield from categories(v)
        elif isinstance(value,Form):
            yield from categories(value.domain)
            for child in value.args:yield from categories(child)
    for node,input_id,step,text in source_nodes:
        evidence={'input':input_id,'step':step,'text':text,'reason':'unanchored_native_operand'}
        for ref in sorted(set(categories(node)),key=lambda r:r.name):
            if anchored(ref):continue
            from .nominals import shape
            spec=shape(world.seed,ref.name)
            if spec:continue # nominal modifier questions own this dependency
            # Unknown chains are handled by their terminal taxonomy question.
            if ancestry(ref):continue
            item=add('category',encode(ref),f'What kind of thing is {ref.name}?',evidence,
                     subject=encode(ref),requirements=[],response={'kind':'grounded category name'})
            if input_id not in item['targets']:item['targets'].append(input_id)
            from .transitions import role_types
            for a in atoms(node):
                frame=world.seed['frames'].get(a.predicate)
                if not frame:continue
                for role,expected in role_types(frame).items():
                    value=dict(a.roles).get(role)
                    if value==ref and expected in world.seed['kinds']:
                        requirement={'role':role,'expected':expected}
                        if requirement not in item['requirements']:item['requirements'].append(requirement)
    fallback={'can':['capable','permitted','possible'],'could':['capable','permitted','possible'],
              'may':['permitted','possible'],'must':['obligatory','necessary']}
    resolved=set()
    from .grounding import modal_context_possible
    if modal_context_possible(world):
        _,provenance=world.projected()
        for row in provenance.values():
            if row['rule']!='contextual_modal_resolution':continue
            tr=row['dependencies'][0];n=world.claims[tr][0]
            resolved.add((world.traces[tr].input_id,n))
    for node,input_id,step,text in source_nodes:
        for ambiguous in atoms(node):
<<<<<<< HEAD:nucleus/clarification.py
<<<<<<< HEAD:nucleus/clarification.py
            if ambiguous.predicate!='modal_unspecified' or (input_id,ambiguous) in resolved:continue
=======
            if ambiguous.predicate!='modal_unspecified':continue
>>>>>>> 65b85a17 (Integrate Milestone 51 and ground open predicates, motion endpoints and qualified definitions):cemm_grounded/clarification.py
=======
            if ambiguous.predicate!='modal_unspecified' or (input_id,ambiguous) in resolved:continue
>>>>>>> 0616a01f (Integrate Milestones 52–55 and preserve the sources of learned meanings):cemm_grounded/clarification.py
            roles=dict(ambiguous.roles);surface=roles['form'];key=roles.get('shared') or digest([input_id,encode(ambiguous)])
            # The negative member owns the shared question and its independent
            # polarity choice. Its positive sibling uses the same sense only.
            if roles.get('shared') and not roles.get('negated'):continue
            choices=world.seed.get('modal_senses',{}).get(surface,fallback.get(surface,[]))
            evidence={'input':input_id,'step':step,'text':text,'reason':'modal_sense_unresolved'}
            if not isinstance(choices,list) or not choices:
                add('construction',input_id,f'Please rephrase {surface}; its modal meaning is not supported yet.',evidence,
                    response={'rephrase':'one complete replacement sentence'},step=step)
                continue
            response={'sense':choices}
            if roles.get('negated'):response['scope']=['outer','inner']
            labels={'capable':'ability','permitted':'permission','possible':'possibility','obligatory':'obligation','necessary':'necessity','future':'future expectation'}
            question=f'What does {surface} mean here: '+', '.join(labels.get(c,c) for c in choices)+'?'
            options=[]
            if roles.get('negated'):
                question=('Which meaning applies to both actions, and how is the second action negated?'
                          if roles.get('shared') else 'Which interpretation fits this sentence?')
                meanings={'capable':('Unable to do the action','Able to refrain from doing the action'),
                          'permitted':('Not allowed to do the action','Allowed not to do the action'),
                          'possible':('The action is impossible','The action may not happen'),
                          'obligatory':('The action is not required','Required not to do the action'),
                          'necessary':('The action is not necessary','It is necessary that the action not happen'),
                          'future':('The claim that the action will happen is denied','The action will not happen')}
                options=[{'label':meanings[sense][index],'reply':{'sense':sense,'scope':scope}}
                         for sense in choices if sense in meanings for index,scope in enumerate(('outer','inner'))]
            fields={}
            # Native constraints can explain an ambiguity without deciding
            # what the speaker intended. Only current, grounded guards are used.
            from .external_learning import native_action_guards,_prerequisite_evidence
            content=roles['content']
            guards=native_action_guards(engine,content)
            if guards:
                fields['native_guards']=guards
                violated=[g['dimension'] for g in guards if g['status']=='violated']
                if violated and roles.get('negated'):
                    question='The current action is obstructed by its '+', '.join(violated)+' condition. Are you describing that obstacle, a permission restriction, or another meaning?'
            resources=_prerequisite_evidence(engine,content,{})
            if resources:
                fields['native_resources']=resources
                if roles.get('negated') and any(r['status']=='resource_obstructed' for r in resources):
                    question='A documented required resource is currently unavailable. Is that the obstacle you mean, a permission restriction, or another meaning?'
            add('modality',key,question,evidence,modal_target=key,meaning=encode(ambiguous),response=response,choices=options,**fields)
    # Check direct incompatible observations, not arbitrary nested mentions.
    # The temporal substrate already removes superseded instance observations.
    # Keep both sources and ask which description or context distinguishes them.
    from .reasoning import semantic_key
    pairs={}
    for step,node,tr in world.assertions:
        negative=isinstance(node,Form) and node.op=='not'
        body=node.args[0] if negative else node
        if not isinstance(body,Atom) or body.predicate not in {'state','isa'}:continue
        sub=dict(body.roles).get('subject')
        if not isinstance(sub,Ref) or sub.sort!='kind' or world.traces[tr].rule!='source_meaning':continue
        pairs.setdefault(semantic_key(body),{}).setdefault(negative,[]).append(tr)
    disputes=[(key,[*sides[False],*sides[True]]) for key,sides in pairs.items() if len(sides)==2]
    for ref,slot in world.history:
        values=world.values(ref,slot)
        if len({v for v,_ in values})>1:disputes.append(((ref,slot),[tr for _,tr in values]))
    for key,traces in disputes:
        sources=sorted({(world.traces[tr].step,world.traces[tr].input_id,world.traces[tr].text) for tr in traces})
        if not sources:continue
        latest=sources[-1][0]
        question='These observations disagree: '+ ' / '.join(text.rstrip('.!?') for _,_,text in sources)+'. Are they about different situations, or which observation should be corrected?' 
        for step,input_id,text in sources:
            evidence={'input':input_id,'step':step,'text':text,'reason':'contradictory_evidence'}
            item=add('evidence',str(key),question,evidence,response={'rephrase':'explicit correction of the latest source statement, or distinguish the situations'},step=latest)
            if input_id not in item['targets']:item['targets'].append(input_id)
    # Specific type requirements precede broad classification questions. Source
    # order breaks ties; no numeric score is represented as semantic confidence.
<<<<<<< HEAD:nucleus/clarification.py
<<<<<<< HEAD:nucleus/clarification.py
    order={'native_word':0,'category':0,'property':1,'action':1,'reference':2,'context':2,'modality':3,'nominal':4,'evidence':5,'construction':6}
    visible=list(items.values())
=======
    order={'native_word':0,'category':0,'property':1,'action':1,'reference':2,'pointed_reference':2,'context':2,'modality':3,'nominal':4,'evidence':5,'construction':6}
=======
    order={'native_word':0,'category':0,'property':1,'action':1,'definition_review':1,'reference':2,'pointed_reference':2,'context':2,'modality':3,'nominal':4,'evidence':5,'construction':6}
>>>>>>> 0616a01f (Integrate Milestones 52–55 and preserve the sources of learned meanings):cemm_grounded/clarification.py
    visible=[q for q in items.values() if not all(e['input'] in irrelevant for e in q['evidence'])]
>>>>>>> 4fdafa0f (Resolve explicit and implicit reference descriptions against the discourse):cemm_grounded/clarification.py
    if goal is not None and not visible:
        unparsed=bool(answer.get('query_gap') or answer.get('modal_sense_unresolved'))
        return [{'id':digest(['unanswered',goal,unparsed]),'revision':engine.seq,
                 'kind':'question' if unparsed else 'evidence','goal':goal,'evidence':[],'targets':[],
                 'question':'Please rephrase this question; its intended meaning is unresolved.' if unparsed else 'Which conflicting source assertion needs correction: '+goal if answer['status']=='conflict' else 'What source evidence answers: '+goal,
                 'response':{'question':'a rephrased question'} if unparsed else {'evidence':'explicit factual source sentences'}}]
    if goal is not None:
        for question in visible:question['goal']=goal
    # Rank by native query dependencies, not guessed lexical confidence.
    wanted=decode(answer.get('query')) if answer else None
    refs={v for a in atoms(wanted) for _,v in a.roles if isinstance(v,Ref)}
    predicates={a.predicate for a in atoms(wanted)}
    by_id={t['id']:t for t in targets}
    def priority(q):
        direct=set();relations=set()
        for ident in q['targets']:
            target=by_id.get(ident)
            if not target:continue
            detail=target['gap']['detail'];fragment=decode(detail.get('attachment') or detail.get('meaning'))
            direct.update(v for a in atoms(fragment) for _,v in a.roles if isinstance(v,Ref))
            relations.update(a.predicate for a in atoms(fragment))
        if goal is not None:q['native_overlap']=len(refs&direct)
        return (-len(refs&direct),-len(predicates&relations),-len(q['targets']) if goal is not None else 0,
                order[q['kind']],-sum(r['expected']!='entity' for r in q.get('requirements',[])),q['evidence'][0]['step'],q['id'])
    return sorted(visible,key=priority)


def category_definition(world,text,subject):
    """Decode a literal conceptual reply using the same native grammar.

    A definition is not a customer instance, an occurrence or a lexical guess.
    Only the exact requested subject and an explicit kind-valued parent qualify.
    """
    from .language import Grounder
    from .reading import split_units
    from .world import Gap
    if len(text)>4096 or len(split_units(text))!=1:raise Gap('category_definition_requires_one_unit')
    view=world.fork();view.chronological=False;view.speaker=view.addressee=None
    node,occ=Grounder(view).decode(text)
    roles=dict(node.roles) if isinstance(node,Atom) else {}
    if (occ or not isinstance(node,Atom) or node.predicate!='isa' or set(roles)!={'subject','kind'}
            or roles['subject']!=subject or not isinstance(roles['kind'],Ref) or roles['kind'].sort!='kind'
            or view.entities!=world.entities or view.claims!=world.claims or view.history!=world.history):
        raise Gap('explicit_target_category_definition_required')
    return node

def respond(engine, target, reply, max_units):
    from .world import Gap
    from .model import atom
    if engine.cursor<len(engine.records):raise Gap('replay_pending')
    if not isinstance(target,dict) or target.get('revision')!=engine.seq:raise Gap('stale_or_unknown_clarification')
    matches=[q for q in questions(engine,target.get('goal')) if q['id']==target.get('id')]
    if len(matches)!=1 or digest(matches[0])!=digest(target):raise Gap('stale_or_unknown_clarification')
    kind=target['kind'];reply=reply.strip() if isinstance(reply,str) else reply
    if kind=='question':
        if not isinstance(reply,dict) or not isinstance(reply.get('question'),str):raise Gap('question_rephrase_required')
        goal=reply['question'];queue=questions(engine,goal)
        return {'accepted':True,'answer':engine.ask(goal),'next':queue[0] if queue else None}
    if kind=='native_word':
        if not isinstance(reply,dict) or not isinstance(reply.get('piece'),dict):raise Gap('native_piece_required')
        result={'accepted':True,**engine.bind_word(target['surface'],reply['piece'],max_units=max_units)}
    elif kind=='pointed_reference':
        from .discourse_reference import grounded_kind
        if isinstance(reply,dict) and set(reply)=={'meaning'} and isinstance(reply['meaning'],str):
            word=reply['meaning'].strip().casefold()
            if not grounded_kind(engine.w,word,engine.w.step):
                raise Gap('reference_description_unknown')
            roles={'meaning':Ref(word,'kind')}
            explanation=f'“{target["descriptor"]}” means “{word}” in this sentence.'
        elif isinstance(reply,dict) and set(reply)=={'referent'}:
            matches=[row for row in target['choices'] if row['reply']==reply]
            if len(matches)!=1:raise Gap('unlisted_reference')
            roles={'referent':decode(reply['referent']),'antecedent':matches[0]['antecedent']}
            explanation=f'The intended reference is “{matches[0]["label"]}”.'
        else:raise Gap('reference_explanation_required')
        node=atom('reference_explanation',source=target['source'],**roles)
        result={'accepted':True,**engine.observe(node,text=explanation)}
    elif kind=='context' and 'addressee' in target['response']:
        if not isinstance(reply,dict) or 'addressee' not in reply:raise Gap('explicit_addressee_required')
        if not isinstance(reply['addressee'],str):raise Gap('invalid_addressee')
        result={'accepted':True,**engine.replace(target['step'],engine.records[target['step']-1]['text'],
                  addressee=reply['addressee'],max_units=max_units)}
    elif kind=='evidence' and 'evidence' in target['response']:
        if not isinstance(reply,dict) or not isinstance(reply.get('evidence'),str):raise Gap('explicit_source_evidence_required')
        result={'accepted':True,**engine.read(reply['evidence'],max_units=max_units,**target.get('context',{}))}
    elif kind=='category':
        parent=reply.get('kind') if isinstance(reply,dict) else reply
        if not isinstance(parent,str):raise Gap('category_name_required')
        subject=decode(target['subject']);raw=None
        if isinstance(reply,str) and parent.casefold().strip() not in engine.seed['kinds'] and Ref(parent.casefold().strip(),'kind') not in engine.w.kind_edges():
            # Prefer the existing short category form when known. A full
            # ordinary sentence is parsed and checked, never split by 'is'.
            if len(parent.split())>1:
                node=category_definition(engine.w,parent,subject);raw=parent
                parent=dict(node.roles)['kind'].name
        parent=parent.casefold().strip()
        if parent not in engine.seed['kinds'] and not any(ref.name in engine.seed['kinds'] for ref in engine.w.type_paths(Ref(parent,'kind'))):raise Gap('category_prerequisite_unknown',{'category':parent})
        if parent==subject.name or subject.name in engine.w.ancestors(parent):raise Gap('classification_cycle')
        from .relational import kind_evidence
        for requirement in target['requirements']:
            if kind_evidence(engine.w,Ref(parent,'kind'),requirement['expected'],engine.w.step)[0] is False:
                raise Gap('category_contract_conflict',{'category':parent,'expected':requirement['expected']})
        if raw is not None:
            engine._native_record('category_definition',raw,subject=encode(subject),parent=parent)
        else:
            engine.observe(atom('isa',subject=subject,kind=Ref(parent,'kind')),
                           text=f'Clarification: {subject.name} is a kind of {parent}.')
        result={'accepted':True,'evidence_step':len(engine.records)}
    elif kind=='property' and isinstance(reply,dict) and 'property' in reply:
        result={'accepted':True,**engine.learn_property(target['surface'],reply['property'],max_units=max_units,
                  _evidence={'target':target['id'],'question':target['question'],'reply':reply})}
    elif kind=='modality':
        response=reply if isinstance(reply,dict) else {'sense':reply}
        sense=response.get('sense');scope=response.get('scope')
        if sense not in target['response']['sense']:raise Gap('unlicensed_modal_sense')
        negated=dict(decode(target['meaning']).roles).get('negated',False)
        if negated and scope not in {'outer','inner'}:raise Gap('modal_negation_scope_required')
        if not negated and scope is not None:raise Gap('unexpected_modal_negation_scope')
        data={'target':target['modal_target'],'input':target['evidence'][0]['input'],'meaning':target['meaning'],
              'sense':sense,'scope':scope,'id':f'clarification:{engine.seq+1}:modal',
              'evidence':{'question':target['question'],'reply':response}}
        engine._append('modal_sense',data);engine.w=engine._blank()
        result={'accepted':True,**engine.resume(max_units)}
    elif kind=='reference':
        if not isinstance(reply,dict) or not isinstance(reply.get('bindings'),dict):raise Gap('reference_bindings_required')
        result={'accepted':True,**engine.clarify(target['targets'][0],reply['bindings'],max_units=max_units)}
    elif kind in {'action','nominal'} and isinstance(reply,str) and reply.lower() in {'yes','no'}:
        if target.get('behavior_comparison'):raise Gap('explicit_definition_required')
        legacy=next((t for t in engine.learning_targets() if t['id'] in target['targets'] and t.get('proposal')),None)
        if legacy is None:raise Gap('explicit_definition_required')
        result=engine.resolve_learning(legacy,reply,max_units=max_units)
    elif kind=='action' and 'observation' in target['response'] and isinstance(reply,dict) and 'observation' in reply:
        if not isinstance(reply['observation'],str) or not reply['observation'].strip():raise Gap('explicit_source_observation_required')
        result={'accepted':True,**engine.read(reply['observation'],max_units=max_units,**target['context'])}
    elif kind=='action' and 'evidence' in target['response'] and isinstance(reply,dict) and 'evidence' in reply:
        if not isinstance(reply['evidence'],str) or not reply['evidence'].strip():raise Gap('explicit_source_evidence_required')
        result={'accepted':True,**engine.read(reply['evidence'],max_units=max_units)}
    elif kind=='definition_review':
        from .external_learning import choose_source_definition
        source=reply.get('source') if isinstance(reply,dict) else None
        result={'accepted':True,**choose_source_definition(engine,target['surface'],source,max_units)}
    elif kind=='action':
        import re
        definition=reply.get('definition') if isinstance(reply,dict) else reply
        if not isinstance(definition,str) or not re.match(r'\s*'+re.escape(target['surface'])+r'\s+means\s+',definition,re.I):raise Gap('targeted_action_definition_required')
        result={'accepted':True,**engine.learn_definition(definition,max_units=max_units)}
    else:
        if isinstance(reply,str) and 'rephrase' in target['response']:reply={'rephrase':reply}
        if not isinstance(reply,dict) or not isinstance(reply.get('rephrase'),str):raise Gap('source_rephrase_required')
        result={'accepted':True,**engine.replace(target['step'],reply['rephrase'],max_units=max_units)}
    if not result.get('pending'):
        result['answers']=engine.retained_answers()
        if target.get('goal'):result['answer']=engine.ask(target['goal'])
        queue=questions(engine,target.get('goal'));result['next']=queue[0] if queue else None
    return result
