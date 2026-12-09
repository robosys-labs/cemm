"""Ordinary reading retains the native frontier, including incomplete meaning.

Raw journal documents are authoritative. Immutable prefix checkpoints avoid
redecoding unchanged sources in an open Engine; restart rebuilds from text.
Native source episodes retain their own identities. Discourse and observation
windows belong to each document, and no preferred result enters the live world.
"""
from copy import deepcopy
from hashlib import sha256
import json
from .model import Atom, Form, Ref, Var, Number, encode, decode
from .world import Gap
from .continuous_meaning import ContinuousMeaning
from .external_learning import _ready, document_units, _source_world, export_knowledge, _checked_process, _row
from .situations import active_constituents, descriptive_addresses
from .language import unresolved
from .reasoning import free_vars
from .grounding import digest


def _conversation_prefix(source_scope):
    return 'reading:chat:'+sha256(source_scope.encode()).hexdigest()+':'


_LEGACY_REPLY_FIELDS={'id','kind','value','source','address','question'}


def _legacy_reply(document):
    context=document.get('reply_to')
    return (isinstance(context,dict) and set(context)==_LEGACY_REPLY_FIELDS
            and context.get('kind')=='reading_category')


def _reply_source_basis(document):
    """A metadata upgrade keeps the original raw turn's exact source identity."""
    raw={key:value for key,value in document.items() if key!='reply_context_basis'}
    raw['reply_to']={key:value for key,value in document['reply_to'].items() if key!='context_owner'}
    if not _legacy_reply(raw):raise Gap('invalid_chat_reply_migration')
    return digest(raw)


def _upgrade_reply_document(document,context):
    upgraded=deepcopy(document)
    upgraded['reply_to']={**document['reply_to'],'context_owner':deepcopy(context.get('context_owner'))}
    upgraded['reply_context_basis']=_reply_source_basis(upgraded)
    return upgraded


def _document_prefix(document,source_scope=None):
    if 'speaker' in document:
        if source_scope is None:raise Gap('conversation_scope_required')
        basis=document.get('reply_context_basis')
        if basis is not None and basis!=_reply_source_basis(document):raise Gap('invalid_chat_reply_migration')
        return _conversation_prefix(source_scope)+(basis or digest(document))+':'
    if 'reply_to' in document:return 'reading:'+digest(document)+':'
    return 'reading:'+sha256((document['id']+'\0'+document['text']).encode()).hexdigest()+':'


def _document_units(documents):
    """Reuse the bounded raw source contract without changing portable evidence.

    Attributed turn envelopes belong to this reading collection; exported
    document evidence retains its existing document/hash/unit schema.
    """
    if not isinstance(documents,list):raise Gap('document_budget')
    for doc in documents:
        if not isinstance(doc,dict) or set(doc) not in ({'id','text'},{'id','text','reply_to'},{'id','text','speaker','addressee'},
                                                       {'id','text','speaker','addressee','reply_to'},
                                                       {'id','text','speaker','addressee','reply_to','reply_context_basis'}):
            raise Gap('invalid_document')
        if 'reply_to' in doc:
            from .clarification import validate_reading_reply_context
            try:validate_reading_reply_context(doc['reply_to'])
            except ValueError:raise Gap('invalid_chat_reply_context') from None
        if 'reply_context_basis' in doc:
            if ('context_owner' not in doc['reply_to'] or not isinstance(doc['reply_context_basis'],str)
                    or doc['reply_context_basis']!=_reply_source_basis(doc)):
                raise Gap('invalid_chat_reply_migration')
        for field in ('speaker','addressee'):
            value=doc.get(field)
            if value is not None and (not isinstance(value,str) or not value.strip() or len(value)>256
                    or any(ord(c)<32 or ord(c)==127 for c in value)):
                raise Gap('invalid_transcript_participant')
    return document_units([{key:doc[key] for key in ('id','text')} for doc in documents])


def _document_reader(memory,document,unit_budget,source_scope=None):
    """One native reader, with an explicit document or conversational boundary."""
    conversation='speaker' in document
    reader=ContinuousMeaning(memory,active_understanding=True,
        active_unit_budget=max(1,unit_budget),active_refinement_budget=256,
        continue_discourse=conversation,
        source_envelope={field:document[field] for field in ('speaker','addressee')} if conversation else None,
        reply_context=document.get('reply_to'))
    prefix=_document_prefix(document,source_scope)
    reader._active_source_prefix=prefix
    reader._reading_replay_document=deepcopy(document)
    reader.base.reading_document_prefix=_conversation_prefix(source_scope) if conversation else prefix
    reader.base.conversational_reading=conversation
    return reader


class _SourceRecord(dict):
    """Deeply immutable completed source data, safe to share in native forks.

    The source journal remains ordinary JSON. Only the reconstructed in-memory
    source records are frozen; decisions, queues and world maps remain isolated
    mutable state. This avoids repeatedly copying every prior encoded gap while
    constructing one new sentence, without sharing a mutable evidence record.
    """
    def __deepcopy__(self,memo):
        memo[id(self)]=self
        return self

    def _readonly(self,*args,**kwargs):raise TypeError('immutable_prose_source')
    __setitem__=__delitem__=clear=pop=popitem=setdefault=update=__ior__=_readonly


class _SourceSequence(list):
    """Keep the existing JSON/list shape while preventing evidence mutation."""
    def __deepcopy__(self,memo):
        memo[id(self)]=self
        return self

    def _readonly(self,*args,**kwargs):raise TypeError('immutable_prose_source')
    __setitem__=__delitem__=append=extend=insert=pop=remove=clear=reverse=sort=__iadd__=__imul__=_readonly


def _source_record(value):
    if isinstance(value,(_SourceRecord,_SourceSequence)):return value
    if isinstance(value,dict):return _SourceRecord({key:_source_record(v) for key,v in value.items()})
    if isinstance(value,list):return _SourceSequence(_source_record(v) for v in value)
    if isinstance(value,tuple):return tuple(_source_record(v) for v in value)
    return value


def _generic(node):
    """Keep symbolic roles/scopes, never a source-local actual participant."""
    if isinstance(node, Ref):return node.sort not in {'entity','agent','event','situation'}
    if isinstance(node, Var):return True
    if isinstance(node, Atom):return all(_generic(v) for _,v in node.roles)
    if isinstance(node, Form):return all(_generic(v) for v in node.args) and _generic(node.domain)
    return node is None or isinstance(node,(str,bool,Number))


def _portable(node,world):
    # This gate applies only to independent assertion copies. Partial native
    # roots below do not need this certification to remain cognitively usable.
    if not _generic(node) or free_vars(node) or unresolved(node):return False
    if isinstance(node,Form):
        return node.op in {'not','if','capable','generic','and','contrast'} and all(_portable(n,world) for n in node.args)
    if not isinstance(node,Atom):return False
    if node.predicate in {'say','report','think','believe','notice','inquiry','definition','goal','occurred','described_part','qualified'}:return False
    if node.predicate not in {'isa','has','state','in','count','count_bound'} and node.predicate not in world.seed['frames'] and node.predicate not in world.seed.get('relations',{}):return False
    return all(not isinstance(v,(Atom,Form)) or _portable(v,world) for _,v in node.roles)


def _trace_closure(memory,source,trace):
    for key in source.explain_trace((trace,)):
        previous=memory.traces.get(key)
        if previous is not None and previous!=source.traces[key]:raise Gap('prose_trace_collision')
        memory.traces[key]=source.traces[key]


def _retain(memory,world,rows):
    """Keep the same isolated native episode, with immutable source roots.

    The document reader already owns this disposable snapshot. Retaining its
    source participants and occurrences does not admit them into the Engine's
    live World. Exact source IDs distinguish independent document episodes.
    """
    receipts=[];by_input={}
    for step,node,trace in world.assertions:
        if trace in memory.claims:continue
        uid=world.traces[trace].input_id
        if uid in rows:by_input.setdefault(uid,{}).setdefault(node,[]).append((step,trace))
    for uid,record in world.active_roots.items():
        source=rows.get(uid)
        if source is None:continue
        trace=record['trace']
        for address,part,deps,preferred,scope in active_constituents(world,uid,record):
            if preferred or scope is not None or deps!=(trace,) or not _portable(part,world):continue
            for step,receipt in by_input.get(uid,{}).get(part,())[:1]:
                if world.claims.get(receipt)!=(part,False) or world.traces[receipt].phase!=0:continue
                receipts.append({'source':source,'address':list(address),'meaning':encode(part),
                    'trace':receipt,'root_trace':trace,'kind':'conceptual_assertion'})
    # A complete document snapshot includes original claims, introduction
    # evidence, state reports, event identities and their native audit trail.
    # Taking that one owned view avoids a second partial copy of its semantics.
    for key,trace in memory.traces.items():
        if key in world.traces and world.traces[key]!=trace:raise Gap('prose_trace_collision')
    sources=dict(memory.prose_sources)
    memory.__dict__.clear();memory.__dict__.update(world.__dict__)
    memory.__dict__.pop('reading_document_prefix',None)
    memory.prose_sources.update(sources)
    memory.prose_sources.update({uid:_source_record(source) for uid,source in rows.items()})
    memory.active_roots={uid:_source_record(record) for uid,record in memory.active_roots.items()}
    memory.gaps=[_source_record(g) if g.get('input') in memory.prose_sources else g for g in memory.gaps]
    return receipts


def _audit_source_episodes(memory):
    """Situated reading records must belong to an actual retained source."""
    def owned(trace):
        record=memory.traces.get(trace)
        return record is not None and record.input_id in memory.prose_sources
    def enrolled(entity):
        scope=getattr(memory,'chat_scope',None)
        if not scope or entity.ref not in getattr(memory,'chat_participants',{}).values():return False
        trace=memory.traces.get(entity.introduction)
        return (trace is not None and trace.input_id==_conversation_prefix(scope)+'envelope'
                and trace.rule=='introduce_entity'
                and 'runtime_participant:'+sha256(scope.encode()).hexdigest() in trace.interpretation)
    if (any(not owned(entity.introduction) and not enrolled(entity) for entity in memory.entities.values())
            or any(not owned(event.trace) for event in memory.events)
            or any(not owned(trace) for rows in memory.history.values() for _,_,trace in rows)):
        raise Gap('prose_episode_source_ownership')


def _source_reports(memory):
    """Current preferred decisions, separately from immutable source roots."""
    reports=[];attention=memory.active_attention
    for uid,record in memory.active_roots.items():
        if uid not in memory.prose_sources:continue
        root=record['root'];refined,deps=attention.refined(uid,(),root)
        reports.append({'source_id':uid,'source':memory.prose_sources[uid],
                        'root':encode(root),'refined_root':encode(refined),
                        'dependencies':list(deps),'open':unresolved(root),'current_open':unresolved(refined),
                        'portable_addresses':encode(record.get('portable_addresses',((),))),
                        **({'context_owner':encode(record['context_owner'])} if 'context_owner' in record else {}),
                        'decisions':encode(attention.decision_view(uid,memory.active_decisions.get(uid,[]),memory))})
    return reports


def _reading_sources(documents,source_scope=None):
    """Raw unit inventory, including units with no portable native root."""
    sources=[]
    for document in documents:
        prefix=_document_prefix(document,source_scope)
        envelope={field:document[field] for field in ('speaker','addressee','reply_to') if field in document}
        sources.extend(_source_record({'source':prefix+str(i),'text':unit,
                                       'document':document['id'],'unit':i+1,**envelope})
                       for i,(unit,_) in enumerate(_document_units([document])))
    return tuple(sources)


def _refinement_work(memory):
    """Expose bounded exploration even after the pending queue drains."""
    attention=memory.active_attention
    pending=len(attention.pending)
    recursive=any(result.get('recursive_exhausted') and key not in attention.pending
                  and attention._source_current(memory,*key)
                  for key,result in attention.results.items())
    bounded=sum(source in memory.active_roots for source,_,_ in attention.incomplete_owned_paths)
    exhausted=bool(pending or recursive or bounded)
    return {'pending_refinements':pending,'recursive_exhausted':recursive,
            'bounded_owned_paths':bounded,'exhausted':exhausted,'completed':not exhausted}


def _discover_definitions(units,sources,prior,budget):
    """Recognize bounded new raw sources, separately from native replay work.

    Recognition depends only on the exact raw unit/version. An unrelated
    earlier edit does not erase that observation. Contextual authority still
    requires the separately checked native owner; this cache supplies none.
    """
    from .external_learning import _reading_definition
    identities=tuple(row['source'] for row in sources)
    known=set(prior.get('sources',())) if prior else set()
    previous={row['source']:row for row in prior.get('rows',())} if prior else {}
    rows=[];checked=[];scanned=0
    for index,source in enumerate(identities):
        if source in known:
            checked.append(source)
            if source in previous:rows.append({**previous[source],'index':index})
            continue
        if scanned>=budget:continue
        scanned+=1;checked.append(source)
        text,external=units[index]
        declaration=_reading_definition(text)
        if declaration:
            kind,pair,positive=declaration
            rows.append({'index':index,'source':source,'text':text,
                         'external_source':external,'pair':pair,'positive':positive,
                         **({'definition_kind':kind} if kind!='action' else {})})
    return {'sources':tuple(checked),'rows':rows},scanned


def _compile_spatial_aliases(world, rows, owners, blocked):
    """Bind explicit, previously unknown connector labels to existing spatial contracts.

    The ordinary property-shaped declaration is lexically ambiguous until its
    target is resolved. Reuse the same owned definition record, local lexicon
    and replay lifecycle, not a new relation or a global synonym table.
    Only a unique direct binding is licensed; alternatives, unresolved denials,
    or collisions with another lexical family stay open. No new geometry.
    """
    from .external_learning import _definition_record
    from .spatial_frontier import spatial_surfaces
    base=spatial_surfaces(world)
    groups={}
    for row in rows:groups.setdefault(row['pair'][0],[]).append(row)
    accepted=[];owned={}
    for surface,members in sorted(groups.items()):
        # Keep existing senses, including reviewed properties/actions/kinds,
        # distinct. This first bounded path introduces only an unknown label.
        if (surface in base or surface in world.forms or surface in world.seed['properties']
                or surface in world.seed['kinds'] or surface in world.seed.get('nominal_modifiers',{})
                or surface in world.seed.get('nominal_participant_markers',{})
                or surface in world.seed.get('direction_surfaces',{})
                or surface in world.seed.get('spatial_locative_surfaces',())
                or surface in world.learned_forms or surface in world.learned_kinds):
            reason='spatial_definition_existing_sense'
        elif any(row['pair'][1] not in base for row in members):
            reason='spatial_definition_target_open'
        else:
            denied={base[row['pair'][1]] for row in members if not row['positive']}
            choices={base[row['pair'][1]] for row in members if row['positive']}-denied
            reason=None if len(choices)==1 else ('conflicting_source_definitions' if choices else 'denied_source_definition')
        if reason:
            blocked.extend({'source':row['source'],'text':row['text'],'reason':reason} for row in members)
            continue
        mode,value=next(iter(choices))
        matching=[row for row in members if row['positive'] and base[row['pair'][1]]==(mode,value)]
        selected=matching[0];portable={k:selected[k] for k in ('text','external_source')}
        key=_definition_record(portable,kind='property')['id']
        table='spatial_relation_surfaces' if mode=='order' else 'topology_surfaces'
        world.seed[table][surface]=value
        # Reuse the existing surface-to-definition provenance map. This does
        # not add the surface to the action form table.
        world.learned_forms[surface]=key
        owned[key]={**owners[key],'definition_kind':'spatial_relation','binding':{'family':mode,'value':value},
                    'equivalent_sources':[row['source'] for row in matching],'depends_on':None}
        accepted.append(portable)
    return accepted,owned


def _compile_reading_definitions(engine,bundle,rows,source_owners,source_scope,prior=None,context=None):
    """Reuse the existing compiler on one coherent set of owned declarations."""
    from .external_learning import _action_definition,_reading_definition,_definition_record
    groups={};denied=set();blocked=[];declarations={}
    property_rows=[row for row in rows if row.get('definition_kind')=='property']
    for row in rows:
        if row.get('definition_kind')=='property':continue
        surface,known,obj=row['pair']
        declarations.setdefault(surface,[]).append({'source':row['source'],'text':row['text'],
            'known':known,'definition_object':obj,'positive':row['positive']})
        if row['positive']:groups.setdefault(surface,{}).setdefault((known,obj),[]).append(row)
        else:denied.add((surface,known,obj))
    declarations=_source_record({surface:tuple(records) for surface,records in declarations.items()})
    definitions=list(bundle['action_definitions']);owners={}
    external={_action_definition(row['text'])[0] for row in definitions}
    property_denials={(row['pair'][0],row['pair'][1]) for row in property_rows if not row['positive']}
    property_surfaces={row['pair'][0] for row in property_rows
                       if row['positive'] and row['pair'][:2] not in property_denials}
    mixed={surface for surface,alternatives in groups.items() if surface in property_surfaces
           and any((surface,*pair) not in denied for pair in alternatives)}
    for surface,alternatives in groups.items():
        available={pair:members for pair,members in alternatives.items() if (surface,*pair) not in denied}
        if len(available)!=1 or surface in external or surface in mixed:
            blocked.extend({'source':row['source'],'text':row['text'],
                'reason':'conflicting_source_definitions' if len(available)>1 or surface in external or surface in mixed else 'denied_source_definition'}
                for members in alternatives.values() for row in members)
            continue
        members=next(iter(available.values()));row=members[0]
        if len(definitions)>=64:
            blocked.append({'source':row['source'],'text':row['text'],'reason':'definition_budget'});continue
        portable={key:row[key] for key in ('text','external_source')}
        declaration=_definition_record(portable)
        owner=source_owners[row['source']].get('context')
        definitions.append(portable);owners[declaration['id']]={**declaration,'source':row['source'],'source_scope':source_scope,
            'equivalent_sources':[member['source'] for member in members],
            'owner':{'source':row['source'],'context':({'source':owner['source'],'root':encode(owner['root'])} if owner else None),'decoded':True}}
    # Route direct, unambiguous relation definitions out of the property
    # compiler. Include every competing declaration for the same surface.
    # The original property-shaped recognition/ownership remains unchanged.
    spatial_targets=set(engine.base_seed.get('spatial_relation_surfaces',{}))|set(engine.base_seed.get('topology_surfaces',{}))
    spatial_labels={row['pair'][0] for row in property_rows if row['pair'][1] in spatial_targets}
    spatial_rows=[];property_definitions=[]
    for row in property_rows:
        if row['pair'][0] in mixed:
            blocked.append({'source':row['source'],'text':row['text'],'reason':'conflicting_source_definitions'});continue
        portable={key:row[key] for key in ('text','external_source')}
        if row['pair'][0] in spatial_labels:spatial_rows.append(row)
        else:property_definitions.append(portable)
        if not row['positive']:continue
        declaration=_definition_record(portable,kind='property')
        owner=source_owners[row['source']].get('context')
        owners[declaration['id']]={**declaration,'source':row['source'],'source_scope':source_scope,
            'equivalent_sources':[row['source']],
            'owner':{'source':row['source'],'context':({'source':owner['source'],'root':encode(owner['root'])} if owner else None),'decoded':True}}
    reviewed=engine._reading_property_knowledge()
    reviewed_knowledge=engine._reading_lexical_knowledge()
    basis=digest([engine.base_digest,definitions,property_definitions,spatial_rows,declarations,reviewed,reviewed_knowledge,source_scope,context])
    if prior and prior['basis']==basis:
        return {**prior,'blocked':[*blocked,*prior.get('spatial_blocked',())]}
    lexicon,accepted,omitted=_source_world(engine,definitions,strict=False,
        property_definitions=property_definitions,reviewed_properties=reviewed,reviewed_knowledge=reviewed_knowledge,
        action_declarations=declarations)
    active={_definition_record(row,kind=_reading_definition(row['text'])[0])['id'] for row in accepted}
    owned={key:row for key,row in owners.items() if key in active}
    for row in owned.values():
        if row.get('definition_kind')=='property':
            lesson=lexicon.property_lessons[row['surface']]
            dependency=lesson.get('depends_on')
            if lesson.get('reviewed_prior'):row['reviewed_prior']=deepcopy(lesson['reviewed_prior'])
            binding=lexicon.seed['properties'][row['surface']]
            row['equivalent_sources']=[member['source'] for member in property_rows if member['positive']
                and member['pair'][0]==row['surface'] and lexicon.seed['properties'].get(member['pair'][1])==binding]
        else:
            dependency=lexicon.learned_forms.get(row['known'])
            previous=getattr(lexicon,'reading_reviewed_action_overrides',{}).get(row['surface'])
            if previous:row['reviewed_prior']=deepcopy(previous)
            target=lexicon.seed.get('predicate_phrases',{}).get(row['surface'],row['surface'])
            expression=lexicon.seed.get('predicate_expressions',{}).get(target)
            if expression is not None:
                # A composition may depend on several separately taught
                # meanings. The entire RHS is not itself a lexical key.
                row['expression']=deepcopy(expression)
                row['schema_dependencies']=sorted(set(expression.get('dependencies',()))-{row['id']})
        row['depends_on']=dependency if dependency!=row['id'] else None
    spatial_blocked=[]
    spatial_accepted,spatial_owned=_compile_spatial_aliases(lexicon,spatial_rows,owners,spatial_blocked)
    blocked.extend(spatial_blocked)
    accepted.extend(spatial_accepted);owned.update(spatial_owned)
    lexicon.reading_definitions=owned
    lexicon.reading_action_declarations=declarations
    return {'basis':basis,'interpretation_basis':digest([accepted,declarations,
                getattr(lexicon,'property_lessons',{}),getattr(lexicon,'reading_reviewed_properties',{}),
                getattr(lexicon,'reading_reviewed_knowledge',{}),
                lexicon.seed.get('predicate_expressions',{})]),'world':lexicon,
            'accepted':accepted,'owned':owned,'omitted':omitted,'blocked':blocked,'spatial_blocked':spatial_blocked}


def _local_definition_dependencies(record,markers):
    """Preserve every prerequisite's exact lexical application context."""
    result={**record}
    if result.get('depends_on'):
        result['depends_on']=markers.get(result['depends_on'],result['depends_on'])
    if 'schema_dependencies' in result:
        result['schema_dependencies']=[markers.get(key,key) for key in result['schema_dependencies']]
    if 'expression' in result:
        result['expression']={**result['expression'],
            'dependencies':[markers.get(key,key) for key in result['expression'].get('dependencies',())]}
    return result


def _definition_view(engine,bundle,discovery,prior=None,source_scope=None,source_owners=None):
    """Compile collection and exact-context lexicons without global admission.

    Context identity is the original native owner, not its surface label.
    A compiled overlay is immutable and used only during one owned decode.
    """
    owners=source_owners or {};global_rows=[];scoped={};blocked=[]
    for row in discovery['rows']:
        owner=owners.get(row['source']);context=owner.get('context') if owner else None
        if owner is None:
            blocked.append({'source':row['source'],'text':row['text'],'reason':'definition_owner_pending'});continue
        if owner.get('attribution_valid') is False:
            blocked.append({'source':row['source'],'text':row['text'],'reason':'definition_attribution_rejected'});continue
        if context is None:global_rows.append(row);continue
        blocked.append({'source':row['source'],'text':row['text'],'reason':'scoped_'+row.get('definition_kind','action')+'_definition',
                        'boundary':'collection_wide','owner':encode(owner)})
        if context.get('root') is not None:
            scoped.setdefault((context['source'],context['root']),[]).append(row)
    global_view=_compile_reading_definitions(engine,bundle,global_rows,owners,source_scope,
                                            prior.get('global_view') if prior else None)
    contexts={};overlays={};public=[];all_owned=dict(global_view['owned'])
    for scope,rows in scoped.items():
        old=prior.get('contexts',{}).get(scope) if prior else None
        view=_compile_reading_definitions(engine,bundle,[*global_rows,*rows],owners,source_scope,old,scope)
        view={**view,'document':rows[0]['external_source']['document']};contexts[scope]=view
        application={'source':scope[0],'root':encode(scope[1])}
        # The same source definition may depend on a different local lesson
        # in another context. Its use marker must retain that exact path.
        markers={key:'lesson:reading-context:'+digest([scope,key]) for key in view['owned']}
        local={markers[key]:{**_local_definition_dependencies(row,markers),'id':markers[key],'definition_id':key,
                            'application_context':application}
               for key,row in view['owned'].items()}
        all_owned.update(local)
        if view['interpretation_basis']!=global_view['interpretation_basis']:
            native=view['world']
            local_seed=deepcopy(native.seed)
            if 'predicate_expressions' in local_seed:
                local_seed['predicate_expressions']={key:{**spec,
                    'dependencies':[markers.get(dep,dep) for dep in spec.get('dependencies',())]}
                    for key,spec in local_seed['predicate_expressions'].items()}
            overlays[scope]=_SourceRecord({'basis':view['interpretation_basis'],'seed':local_seed,'forms':native.forms,
                'learned_forms':{surface:markers.get(marker,marker) for surface,marker in native.learned_forms.items()},
                'learned_frames':{key:markers.get(value,value) for key,value in native.learned_frames.items()},'learned_kinds':native.learned_kinds,
                'learned_modifiers':native.learned_modifiers,
                'property_lessons':{surface:{**lesson,'id':markers.get(lesson['id'],lesson['id']),
                    'depends_on':markers.get(lesson.get('depends_on'),lesson.get('depends_on'))}
                    for surface,lesson in getattr(native,'property_lessons',{}).items()},
                'reading_action_declarations':native.reading_action_declarations})
        public.append({'owner':application,'accepted':{key:row for key,row in local.items() if row['owner']['context'] is not None},
                       'blocked':deepcopy(view['blocked']),'omitted':deepcopy(view['omitted'])})
    native=global_view['world'].fork()
    native.reading_definitions=all_owned
    native.reading_context_lexicons=_SourceRecord(overlays)
    return {**global_view,'world':native,'global_view':global_view,'all_owned':all_owned,
            'global_interpretation_basis':global_view['interpretation_basis'],
            'interpretation_basis':digest([global_view['interpretation_basis'],
                [(scope,view['interpretation_basis']) for scope,view in contexts.items()]]),
            'contexts':contexts,'contextual':public,'blocked':[*global_view['blocked'],*blocked]}


def _document_lexical_basis(documents,lexical):
    return [digest([(scope,view['interpretation_basis']) for scope,view in lexical['contexts'].items()
                    if view['document']==document['id']]) for document in documents]


def _changed_lexical_documents(before,after,documents,memory=None,sources=()):
    """Conservatively locate uses of changed native lexical contracts.

    Owned interpretation markers cover completed uses. Raw lexical surfaces
    and the adapter's existing participle relation also cover previously open
    uses, which have no lesson marker yet. This only chooses a replay boundary;
    it neither parses meaning nor changes the source. An uncertain dependency
    invalidates more of the prefix, never licenses an old interpretation.
    """
    if before['interpretation_basis']==after['interpretation_basis']:return set()
    old,new=before['world'],after['world'];surfaces=set()
    for left,right in ((old.forms,new.forms),(old.learned_forms,new.learned_forms),
            (old.learned_kinds,new.learned_kinds),(old.learned_modifiers,new.learned_modifiers),
            (old.seed['kinds'],new.seed['kinds']),
            (old.seed.get('nominal_modifiers',{}),new.seed.get('nominal_modifiers',{})),
            (old.seed.get('predicate_phrases',{}),new.seed.get('predicate_phrases',{})),
            (old.seed.get('predicate_expressions',{}),new.seed.get('predicate_expressions',{})),
            (old.seed.get('spatial_relation_surfaces',{}),new.seed.get('spatial_relation_surfaces',{})),
            (old.seed.get('topology_surfaces',{}),new.seed.get('topology_surfaces',{})),
            (old.seed['properties'],new.seed['properties']),
            (getattr(old,'property_lessons',{}),getattr(new,'property_lessons',{})),
            (old.reading_action_declarations,new.reading_action_declarations)):
        surfaces.update(key for key in left.keys()|right.keys() if left.get(key)!=right.get(key))
    left={**getattr(old,'reading_reviewed_knowledge',{}),**getattr(old,'reading_reviewed_properties',{}),**before['owned']}
    right={**getattr(new,'reading_reviewed_knowledge',{}),**getattr(new,'reading_reviewed_properties',{}),**after['owned']}
    markers={key for key in left.keys()|right.keys() if left.get(key)!=right.get(key)}
    surfaces.update(row['surface'] for key in markers for row in (left.get(key),right.get(key)) if row)
    if not surfaces and not markers:return set()
    from .language import Grounder
    old_grounder,new_grounder=Grounder(old),Grounder(new)
    # Individual words deliberately overmatch compounds and derivations. A
    # missed lexical use is unsafe; an extra replay is only a bounded cost.
    words={word for surface in surfaces for word in surface.casefold().split()}
    affected=set()
    for doc in documents:
        raw=doc['text'].casefold()
        if any(word in raw for word in words):
            affected.add(doc['id']);continue
        for token in new_grounder.tokens(doc['text']):
            if not token.casefold().endswith('ing'):continue
            previous=old_grounder.participle_base(token)
            current=new_grounder.participle_base(token)
            if previous!=current or previous in surfaces or current in surfaces:
                affected.add(doc['id']);break
    if memory is not None and markers:
        by_source={row['source']:row['document'] for row in sources}
        for trace in memory.traces.values():
            if not markers.intersection(trace.interpretation):continue
            document=by_source.get(trace.input_id)
            if document is None:return {doc['id'] for doc in documents}
            affected.add(document)
    return affected


def _install_reading_lexicons(world,lexical,unit_scopes):
    # Prefixes are retained only before the first possibly changed use. Install
    # the complete compiled view together: provenance alone would leave stale
    # forms in that otherwise safe native state. Forks keep prior readers intact.
    if getattr(world,'reading_global_lexical_basis',None)!=lexical['global_interpretation_basis']:
        native=lexical['world']
        world.seed=native.seed
        for field in ('forms','learned_forms','learned_frames','learned_kinds','learned_modifiers','property_lessons'):
            setattr(world,field,deepcopy(getattr(native,field,{})))
        # Taxonomy contracts and their provenance are one lexical view.
        # A newly reviewed kind can be installed into a safe retained prefix;
        # kind_edges must then be able to explain its new seed edge. Changed
        # uses have already been invalidated before this installation.
        world.traces={key:trace for key,trace in world.traces.items()
                      if not (trace.step==0 and trace.rule=='seed_taxonomy')}
        world.traces.update({key:trace for key,trace in native.traces.items()
                             if trace.step==0 and trace.rule=='seed_taxonomy'})
        for field in ('_derived_binding_cache','_derived_binding_types','_derived_frontier_index'):
            world.__dict__.pop(field,None)
        world.reading_global_lexical_basis=lexical['global_interpretation_basis']
    world.reading_definitions=deepcopy(lexical['all_owned'])
    world.reading_reviewed_properties=deepcopy(getattr(lexical['world'],'reading_reviewed_properties',{}))
    world.reading_reviewed_knowledge=deepcopy(getattr(lexical['world'],'reading_reviewed_knowledge',{}))
    world.reading_action_declarations=lexical['world'].reading_action_declarations
    world.reading_context_lexicons=lexical['world'].reading_context_lexicons
    world.reading_lexical_owners=dict(unit_scopes)


def _historical_reply_context(engine,document,source_scope,unit_budget,stack=()):
    """Recover an omitted owner from the exact first journalled question reply.

    This is bounded source reconstruction, not cached truth. The original
    journal snapshot is immutable; only its disposable decoding cursor survives
    between calls. Missing history never licenses an unscoped interpretation.
    """
    from .clarification import reading_reply_context
    context=document['reply_to'];key=(source_scope,document['id'],digest(context))
    if key in stack:return None,0,0,'historical_context_cycle'
    states=getattr(engine,'_reply_context_recovery',{})
    engine._reply_context_recovery=states
    if stack and stack[-1] in states:states[stack[-1]].setdefault('children',set()).add(key)
    state=states.get(key);lookups=0
    if state is None:
        lookups=1
        row=engine.db.execute("""SELECT e.seq,e.payload FROM episode_log AS e
            WHERE e.op='support_scope' AND json_extract(e.payload,'$.scope')=?
            AND EXISTS (SELECT 1 FROM json_each(e.payload,'$.documents') AS d
                WHERE json_extract(d.value,'$.id')=?
                  AND json_extract(d.value,'$.reply_to.id')=?
                  AND json_extract(d.value,'$.reply_to.source')=?)
            ORDER BY e.seq LIMIT 1""",(source_scope,document['id'],context['id'],context['source'])).fetchone()
        state={'cache':None,'history_sequence':row[0] if row else None,'status':'history_unavailable'}
        if row:
            snapshot=json.loads(row[1]);docs=snapshot.get('documents',[])
            original=next((d for d in docs if d.get('id')==document['id']),{})
            original_context=original.get('reply_to',{})
            if all(original_context.get(field)==context[field] for field in _LEGACY_REPLY_FIELDS):
                for index,doc in enumerate(docs):
                    prefix=_document_prefix(doc,source_scope)
                    if context['source'].startswith(prefix):
                        suffix=context['source'][len(prefix):]
                        if suffix.isdecimal() and int(suffix)<len(_document_units([doc])):
                            state.update(documents=deepcopy(docs[:index+1]),status='pending')
                        break
        states[key]=state
    if state['status']!='pending':return None,0,lookups,state['status']
    result,reconstruction=_read_collection(engine,state['documents'],source_scope,unit_budget,
        _cache_override=state['cache'],mode='conversational_reading',_reply_history=(*stack,key))
    state['cache']=reconstruction
    lookups+=result['work']['reply_context_history_lookups']
    world=result['reader'].base
    if context['source'] not in world.active_roots:
        pending=result['work']['reply_context_pending']
        reason=(pending[0]['reason'] if pending else
                'pending' if not result['work']['reconstruction_complete'] else 'historical_owner_unresolved')
        return None,result['work']['units_decoded'],lookups,reason
    recovered=reading_reply_context(world,context)
    if recovered is None:return None,result['work']['units_decoded'],lookups,'historical_owner_unresolved'
    return recovered,result['work']['units_decoded'],lookups,None


def _read_collection(engine,documents,source_scope,unit_budget,*,_cache_override=None,_replay_depth=0,mode=None,_reply_history=(),_enrollment=None):
    mode=mode or engine.support_scopes.get(source_scope,{}).get('mode','ordinary_reading')
    conversation=mode=='conversational_reading'
    enrollment=(_enrollment if _enrollment is not None else
                {key:deepcopy(engine.support_scopes.get(source_scope,{}).get(key))
                 for key in ('participants','self_name')}) if conversation else {}
    cache=(_cache_override if _cache_override is not None else
           engine._prose_cache.get(source_scope) if source_scope is not None else None)
    documents=deepcopy(documents)
    memo={doc['id']:doc for doc in cache.get('raw_documents',())} if cache else {}
    for index,doc in enumerate(documents):
        prior=memo.get(doc['id'])
        if (_legacy_reply(doc) and prior is not None and 'reply_context_basis' in prior
                and _document_prefix(prior,source_scope)==_document_prefix(doc,source_scope)):
            documents[index]=deepcopy(prior)
    units=_document_units(documents)
    if any(('speaker' in doc)!=conversation for doc in documents):raise Gap('source_scope_mode_mismatch')
    if type(unit_budget) is not int or not 1<=unit_budget<=engine.MAX_PROSE_UNITS:raise Gap('invalid_prose_unit_budget')
    bundle=export_knowledge(engine)
    if conversation and not _reply_history and hasattr(engine,'_reply_context_recovery'):
        needed={(source_scope,doc['id'],digest(doc['reply_to'])) for doc in documents if _legacy_reply(doc)}
        waiting=list(needed)
        while waiting:
            key=waiting.pop()
            for child in engine._reply_context_recovery.get(key,{}).get('children',()):
                if child not in needed:needed.add(child);waiting.append(child)
        engine._reply_context_recovery={key:value for key,value in engine._reply_context_recovery.items()
                                       if key[0]!=source_scope or key in needed}
    sources=_reading_sources(documents,source_scope)
    discovery,scanned=_discover_definitions(units,sources,cache.get('definition_discovery') if cache else None,unit_budget)
    owner_sources=set(discovery['sources'])
    owners={key:owner for key,owner in cache.get('definition_owners',{}).items() if key in owner_sources} if cache else {}
    valid_sources={row['source'] for row in sources}
    owners={key:owner for key,owner in owners.items()
            if owner.get('context') is None or owner['context'].get('source') in valid_sources}
    if conversation and cache:
        unchanged=[]
        for old,new in zip(cache.get('raw_documents',()),documents):
            if old!=new:break
            unchanged.append(new)
        unchanged_sources={row['source'] for row in _reading_sources(unchanged,source_scope)}
        # Raw recognition is context-free; a chat declaration's authority is
        # not. A revised predecessor can move a formerly global declaration
        # into a context even when the declaration's own bytes are unchanged.
        owners={key:owner for key,owner in owners.items() if key in unchanged_sources}
    decoded_sources=set(cache.get('decoded_sources',())) & valid_sources if cache else set()
    unit_scopes={key:scope for key,scope in cache.get('definition_scopes',{}).items()
                 if key in valid_sources and (scope is None or scope[0] in valid_sources)} if cache else {}
    lexical=_definition_view(engine,bundle,discovery,cache.get('definition_view') if cache else None,source_scope,owners)
    basis=digest([engine.base_digest,bundle,mode,enrollment])
    document_bases=_document_lexical_basis(documents,lexical)
    compatible=cache is not None and cache['basis']==basis
    from .reading_replay import capture_document, lexical_current, admit_document, report_view, property_only_hole
    capsule_pool={key:value for key,value in cache.get('capsule_pool',{}).items()
                  if any(doc['id']==key for doc in documents)} if compatible else {}
    changed_documents=set()
    if compatible:
        applied=cache.get('applied_definition_view',cache['definition_view'])
        previous_memory=(cache['pending_document']['memory'] if cache.get('pending_document') else
                         cache['checkpoints'][-1] if cache['checkpoints'] else None)
        changed_documents=_changed_lexical_documents(applied['global_view'],lexical['global_view'],
            documents,previous_memory,_reading_sources(cache['raw_documents'],source_scope))
    start=0
    if compatible:
        previous_bases=cache.get('document_bases',())
        for index,(old,new) in enumerate(zip(cache['documents'],documents)):
            if (old!=new or new['id'] in changed_documents or index>=len(previous_bases)
                    or previous_bases[index]!=document_bases[index]):break
            start+=1
    pending=cache.get('pending_document') if compatible else None
    resume=bool(pending and start==len(cache['documents']) and start<len(documents)
                and documents[start]['id'] not in changed_documents
                and pending['document']==documents[start] and pending.get('lexical_basis')==document_bases[start])
    def blank(view):
        from .attention_queue import ActiveAttention
        memory=view['world'].fork()
        # Retain the original approved source address for replayed portable
        # evidence. Its local trace IDs are regenerated, never imported.
        approved={}
        for i,p in enumerate(bundle['evidence'],1):
            row=_row(engine,p,i)
            _checked_process(engine,memory,row)
            approved[row['id']]=_source_record({**p['external_source'],
                'text':p['text'],'evidence_kind':p['kind'],'projected':p['projected']})
        memory.prose_sources={**approved,**{row['source']:_source_record(row['external_source']) for row in view['all_owned'].values()}}
        memory.diagnostics=False;memory.active_reading=True
        memory.conversational_reading=conversation
        if conversation:
            memory.reading_document_prefix=_conversation_prefix(source_scope)
            if enrollment.get('participants'):
                memory.enroll_chat(enrollment['participants'],enrollment.get('self_name'),source_scope)
        memory.active_roots={};memory.active_decisions={};memory.active_attention=ActiveAttention()
        memory.active_attention.initialize_models(memory)
        return memory
    if start:
        memory=cache['checkpoints'][start-1].fork()
        checkpoints=list(cache['checkpoints'][:start]);reports=deepcopy(cache['reports'][:start]);receipts=deepcopy(cache['receipts'][:start])
    else:
        memory=blank(lexical)
        checkpoints=[];reports=[];receipts=[]
    if resume:memory=pending['memory'].fork()
    _install_reading_lexicons(memory,lexical,unit_scopes)
    reused=sum(len(_document_units([d])) for d in documents[:start])+(pending['units'] if resume else 0)
    invalidated=(len(cache['documents'])-start+bool(cache.get('pending_document') and not resume)) if cache else 0
    work={'documents_decoded':0,'documents_reused':start,'units_decoded':0,
          'units_reused':reused,'refinement_checks':0,'refinement_revisions':0,
          'learning_work':0,'learning_exhausted':False,
          'definition_units_scanned':scanned,'definition_discovery_pending':len(units)-len(discovery['sources']),
          'lexical_replay_required':bool(cache and (cache.get('lexical_replay_pending') or cache.get('lexical_basis')!=lexical['interpretation_basis'])),
          'units_replayed':0,'lexical_scope_checks':0,'lexical_scope_rejections':0,'lexical_opener_decodes':0,'lexical_invalidated_units':0,
          'reply_context_units_decoded':0,'reply_context_history_lookups':0,'reply_context_migrations':0,
          'reply_context_pending':[],
          'capsule_units_checked':0,'capsule_documents_rejected':0,
          'capsule_documents_reused':0,'capsule_units_reused':0,
          'replay_required':bool(invalidated),'invalidated_documents':invalidated,
          'cold_rebuild':not bool(start or resume)}
    def refine():
        memory.active_attention.notify(memory)
        checked,revised=memory.active_attention.drain(memory,256)
        work['refinement_checks']+=checked;work['refinement_revisions']+=revised
        from .acquisition import refresh_active_relational_learning
        learned=refresh_active_relational_learning(memory)
        work['learning_work']+=learned['work'];work['learning_exhausted']|=learned['exhausted']
    remaining=unit_budget;continuation=None;partial_report=None;partial_receipts=[]
    for index,doc in enumerate(documents[start:],start):
        tagged=_document_units([doc])
        capsule=capsule_pool.get(doc['id'])
        if (not (resume and index==start)
                and lexical_current(capsule,doc,lexical,document_bases[index])
                and admit_document(memory,capsule,source_scope,work)):
            reused+=len(tagged);work['units_reused']+=len(tagged);work['documents_reused']+=1
            decoded_sources.update(capsule['sources'])
            receipts.append(deepcopy(capsule['receipts']))
            refine();reports.append(report_view(capsule,memory));checkpoints.append(memory.fork())
            continue
        if remaining<=0 and tagged:break
        if conversation and _legacy_reply(doc):
            from .clarification import reading_reply_context
            target=doc['reply_to'];record=memory.active_roots.get(target['source'])
            recovered=reading_reply_context(memory,target) if record is not None else None
            historical=record is None or recovered is None
            if historical:
                recovered,spent,lookups,reason=_historical_reply_context(engine,doc,source_scope,remaining,_reply_history)
                remaining-=spent;work['units_decoded']+=spent
                work['reply_context_units_decoded']+=spent;work['reply_context_history_lookups']+=lookups
                if recovered is None:
                    work['reply_context_pending'].append({'document':doc['id'],'source':target['source'],'reason':reason})
                    break
            if historical or recovered.get('context_owner') is not None:
                doc=_upgrade_reply_document(doc,recovered);documents[index]=doc
                work['reply_context_migrations']+=1
            if remaining<=0 and tagged:break
        prefix=_document_prefix(doc,source_scope)
        if resume and index==start:
            document_reader=deepcopy(pending['reader']);done=pending['units']
            retained=list(pending['receipts'])
            document_reader.active_unit_budget=max(1,remaining)
            _install_reading_lexicons(document_reader.base,lexical,unit_scopes)
            if document_reader._active_cache:
                _install_reading_lexicons(document_reader._active_cache['world'],lexical,unit_scopes)
                if document_reader._active_cache['checkpoints']:
                    _install_reading_lexicons(document_reader._active_cache['checkpoints'][-1],lexical,unit_scopes)
            result=document_reader.inspect()
        else:
            document_reader=_document_reader(memory,doc,remaining,source_scope)
            done=0;retained=[]
            result=document_reader.feed(doc['text'])
        generated=result['work']['units_generated'];world=result['native_world']
        envelope={field:doc[field] for field in ('speaker','addressee','reply_to') if field in doc}
        rows={prefix+str(i):{**tagged[i][1],**envelope} for i in range(done,done+generated)}
        work['units_replayed']+=len(decoded_sources.intersection(rows));decoded_sources.update(rows)
        retained.extend(_retain(memory,world,rows))
        done+=generated;remaining-=generated
        work['documents_decoded']+=1;work['units_decoded']+=generated
        work['refinement_checks']+=result['work']['refinement_checks']
        work['refinement_revisions']+=result['work']['refinement_revisions']
        work['learning_work']+=result['work'].get('acquisition_work',0)
        work['learning_exhausted']|=result['work'].get('acquisition_exhausted',False)
        work['lexical_scope_checks']+=result['work'].get('lexical_scope_checks',0)
        work['lexical_scope_rejections']+=result['work'].get('lexical_scope_rejections',0)
        work['lexical_opener_decodes']+=result['work'].get('lexical_opener_decodes',0)
        refine()
        report={'id':doc['id'],'sha256':sha256(doc['text'].encode()).hexdigest(),**envelope,
                'units':result['units'],'work':result['work'],'retained':retained}
        if done<len(tagged):
            # Continue the same native document, including its discourse and
            # source IDs. The public reading view remains an isolated prefix.
            continuation={'document':deepcopy(doc),'reader':document_reader,
                          'memory':memory.fork(),'units':done,'receipts':retained,'lexical_basis':document_bases[index]}
            partial_report=report;partial_receipts=retained
            break
        capsule=capture_document(doc,document_reader,lexical,document_bases[index],report,retained,
            {prefix+str(i):memory.prose_sources[prefix+str(i)] for i in range(done)})
        if capsule is None:capsule_pool.pop(doc['id'],None)
        else:capsule_pool[doc['id']]=capsule
        receipts.append(retained);reports.append(report);checkpoints.append(memory.fork())
    if start==len(documents):
        refine()
        if checkpoints:checkpoints[-1]=memory.fork()
    owners.update({key:owner for key,owner in getattr(memory,'reading_definition_owners',{}).items() if key in owner_sources})
    sources=_reading_sources(documents,source_scope)
    unit_scopes.update({key:scope for key,scope in getattr(memory,'reading_unit_scopes',{}).items() if key in valid_sources})
    ready_lexical=_definition_view(engine,bundle,discovery,lexical,source_scope,owners)
    global_changed=ready_lexical['global_interpretation_basis']!=lexical['global_interpretation_basis']
    by_source={row['source']:row['document'] for row in sources};scoped_pending=set();unsafe=set()
    def changed_morphology(before,after):
        old=before['world'].reading_action_declarations;new=after['world'].reading_action_declarations
        return {'morphology:participle:'+surface for surface in old.keys()|new.keys() if old.get(surface)!=new.get(surface)}
    changed_surfaces=changed_morphology(lexical['global_view'],ready_lexical['global_view'])
    for source,record in memory.active_roots.items():
        if source in by_source and changed_surfaces.intersection(memory.traces[record['trace']].interpretation):
            unsafe.add(by_source[source])
    checks=getattr(memory,'reading_scoped_checks',{})
    for source,scope in getattr(memory,'reading_unit_scopes',{}).items():
        if scope is None or source not in memory.active_roots:continue
        overlay=ready_lexical['world'].reading_context_lexicons.get(scope)
        expected=overlay['basis'] if overlay else None;check=checks.get(source,{})
        if check.get('basis')==expected or expected is None and check.get('rejected'):continue
        scoped_pending.add(by_source[source])
        trace=memory.traces[memory.active_roots[source]['trace']]
        prior_view=lexical['contexts'].get(scope,lexical['global_view'])
        current_view=ready_lexical['contexts'].get(scope,ready_lexical['global_view'])
        aliases_changed=prior_view['accepted']!=current_view['accepted']
        if (changed_morphology(prior_view,current_view).intersection(trace.interpretation)
                or aliases_changed and (check and not check.get('rejected')
                    or any(marker in lexical['all_owned'] for marker in trace.interpretation))):
            unsafe.add(by_source[source])
    # An owned correction/denial cannot keep answering under a removed alias
    # merely because its dependent replay has exhausted this call's allowance.
    if global_changed:
        unsafe.update(_changed_lexical_documents(lexical['global_view'],ready_lexical['global_view'],
                                                documents,memory,sources))
    reconstructed=reused+work['units_decoded']-work['reply_context_units_decoded']
    completed_count=len(checkpoints)+bool(continuation)
    affected=[i for i,doc in enumerate(documents[:completed_count]) if doc['id'] in unsafe]
    lexical_pending=bool(affected or scoped_pending)
    if affected:
        cutoff=min(affected)
        safe_units=sum(len(_document_units([doc])) for doc in documents[:cutoff])
        work['lexical_invalidated_units']=reconstructed-safe_units
        memory=checkpoints[cutoff-1].fork() if cutoff else blank(ready_lexical)
        checkpoints=checkpoints[:cutoff];reports=reports[:cutoff];receipts=receipts[:cutoff]
        continuation=None;partial_report=None;partial_receipts=[];reconstructed=safe_units
    lexical=ready_lexical
    _install_reading_lexicons(memory,lexical,unit_scopes)
    ready_bases=_document_lexical_basis(documents,ready_lexical)
    document_bases=[None if doc['id'] in scoped_pending else ready_bases[i] for i,doc in enumerate(documents)]
    if continuation:
        pending_index=len(checkpoints)
        continuation['lexical_basis']=(None if continuation['document']['id'] in scoped_pending else ready_bases[pending_index])
    # Ordered checkpoints remain the decoder's only base. Independently
    # validated later sources can supplement the public view across a bounded
    # lexical hole, without becoming backward evidence for its reconstruction.
    ready_sources={row['source'] for row in sources[:reconstructed]}
    supplemental_reports={};supplemental_receipts=[];supplemental_units=0
    if not continuation and len(checkpoints)<len(documents):
        supplemented=memory.fork();admitted=False
        for index,doc in enumerate(documents[len(checkpoints):],len(checkpoints)):
            capsule=capsule_pool.get(doc['id'])
            if (doc['id'] not in scoped_pending
                    and lexical_current(capsule,doc,lexical,document_bases[index])
                    and admit_document(supplemented,capsule,source_scope,work)):
                admitted=True;ready_sources.update(capsule['sources'])
                supplemental_units+=len(capsule['units'])
                supplemental_reports[doc['id']]=report_view(capsule,supplemented)
                supplemental_receipts.extend(deepcopy(capsule['receipts']))
                work['units_reused']+=len(capsule['units']);work['documents_reused']+=1
            elif property_only_hole(capsule,doc,lexical,document_bases[index]):
                if supplemented.step!=capsule['start_step']:break
                supplemented.step=capsule['end_step']
            else:break
        if admitted:
            memory=supplemented
            refine()
    reconstructed=len(ready_sources)
    pending_units=len(units)-reconstructed
    from .audit import verify_transitions
    audit=verify_transitions(memory)
    if not audit['valid']:raise Gap('prose_memory_audit_failed',audit)
    _audit_source_episodes(memory)
    work.update(_refinement_work(memory))
    work.update(pending_units=pending_units,total_units=len(units),
                reconstructed_units=reconstructed,source_reconstruction_complete=pending_units==0,
                lexical_replay_pending=lexical_pending,reconstruction_complete=pending_units==0 and not lexical_pending)
    work['lexical_replay_required']|=lexical_pending
    if work['capsule_documents_reused']:work['cold_rebuild']=False
    work['exhausted']|=bool(pending_units) or lexical_pending;work['completed']&=not pending_units and not lexical_pending
    # Native absence reports need a closed source snapshot, including when
    # the same world is queried without the text-answer wrapper.
    memory.cognitive_snapshot_complete=not pending_units and not lexical_pending
    reader=ContinuousMeaning(memory,active_understanding=True,continue_discourse=conversation)
    if conversation:reader.base.reading_document_prefix=_conversation_prefix(source_scope)
    reader._reading_sources=sources
    reader._reading_pending_sources=frozenset(row['source'] for row in sources if row['source'] not in ready_sources)
    report_rows={row['id']:row for row in reports+([partial_report] if partial_report else [])}
    report_rows.update(supplemental_reports)
    result={'reader':reader,'documents':[report_rows[doc['id']] for doc in documents if doc['id'] in report_rows],
            'retained':[r for group in receipts for r in group]+partial_receipts+supplemental_receipts,'partial_sources':_source_reports(memory),
            'units_read':reconstructed,'words_read':sum(len(row['text'].split()) for row in sources if row['source'] in ready_sources),
            'source_scope':source_scope,'source_mode':mode,'work':work,'audit':audit,'committed':False,'certifies_truth':False,'authorizes_action':False}
    result['definition_view']={'accepted':deepcopy(lexical['owned']),
                               'pending':deepcopy(ready_lexical['owned']) if lexical_pending else {},
                               'omitted':deepcopy(ready_lexical['omitted']),'blocked':deepcopy(ready_lexical['blocked']),
                               'contextual':deepcopy(ready_lexical['contextual'])}
    cache={'basis':basis,'enrollment':deepcopy(enrollment),'documents':deepcopy(documents[:len(checkpoints)]),'raw_documents':deepcopy(documents),'checkpoints':checkpoints,
           'reports':deepcopy(reports),'receipts':deepcopy(receipts),
           'pending_document':continuation,'reconstruction_complete':pending_units==0 and not lexical_pending,
           'lexical_replay_pending':lexical_pending,'lexical_basis':lexical['interpretation_basis'],
           'definition_discovery':discovery,'definition_view':ready_lexical,
           'applied_definition_view':lexical,'definition_owners':owners,
           'definition_scopes':unit_scopes,'document_bases':document_bases[:len(checkpoints)],
           'capsule_pool':capsule_pool,'ready_sources':tuple(row['source'] for row in sources if row['source'] in ready_sources),
           'decoded_sources':tuple(source for source in (row['source'] for row in sources) if source in decoded_sources)}
    # Use only the remaining native allowance for retrospective decoding.
    # Named collections retain the same continuation when the allowance ends.
    if lexical_pending and remaining>0 and _replay_depth<4:
        replay,cache=_read_collection(engine,documents,source_scope,remaining,
                                     _cache_override=cache,_replay_depth=_replay_depth+1,mode=mode,_reply_history=_reply_history,
                                     _enrollment=enrollment)
        later=replay['work']
        for field in ('documents_decoded','units_decoded','refinement_checks','refinement_revisions',
                      'learning_work','definition_units_scanned','lexical_scope_checks','lexical_scope_rejections',
                      'lexical_invalidated_units','lexical_opener_decodes','units_replayed',
                      'reply_context_units_decoded','reply_context_history_lookups','reply_context_migrations'):
            later[field]+=work[field]
        for field in ('capsule_units_checked','capsule_documents_rejected','capsule_documents_reused','capsule_units_reused'):
            later[field]+=work[field]
        later['learning_exhausted']|=work['learning_exhausted']
        later['lexical_replay_required']=True
        return replay,cache
    return result,cache


def _scope(engine,source_scope,*,existing=False,mode=None):
    if not isinstance(source_scope,str) or not 0<len(source_scope)<=128:raise Gap('invalid_source_scope')
    if existing and source_scope not in engine.support_scopes:raise Gap('unknown_source_scope')
    if source_scope not in engine.support_scopes and len(engine.support_scopes)>=8:raise Gap('source_scope_budget')
    prior=engine.support_scopes.get(source_scope,{})
    if prior and (prior.get('mode') not in {'ordinary_reading','conversational_reading'}
                  or mode is not None and prior.get('mode')!=mode):raise Gap('source_scope_mode_mismatch')
    return prior


def _publish(engine,documents,source_scope,prior,result,cache,correction=None):
    if source_scope is not None:
        documents=cache.get('raw_documents',documents)
        row={'scope':source_scope,'mode':result['source_mode'],'documents':deepcopy(documents),'topics':[]}
        enrollment=cache.get('enrollment',{})
        if enrollment.get('participants'):
            row.update(participants=deepcopy(enrollment['participants']),self_name=enrollment.get('self_name'))
        # Attempts belong to the unchanged source prefix. Appending evidence
        # preserves fair progress; correction/withdrawal invalidates the agenda.
        old=prior.get('documents',[])
        if documents[:len(old)]==old and 'search_agenda' in prior:
            row['search_agenda']=deepcopy(prior['search_agenda'])
        if correction is not None:row['correction']=deepcopy(correction)
        elif documents==prior.get('documents') and prior.get('correction') is not None:
            row['correction']=deepcopy(prior['correction'])
        if row!=prior:engine._append('support_scope',row)
        engine._prose_cache[source_scope]=cache
    return result


def read_prose(engine,documents=(),*,source_scope=None,unit_budget=128,_reply_to=None):
    _ready(engine)
    if engine.chronological:raise Gap('active_understanding_descriptive_only')
    documents=list(documents) if isinstance(documents,(list,tuple)) else documents
    document_units(documents);prior={}
    if _reply_to is not None:
        if len(documents)!=1:raise Gap('reading_reply_requires_single_document')
        documents=[{**documents[0],'reply_to':deepcopy(_reply_to)}]
        _document_units(documents)
    if source_scope is not None:
        prior=_scope(engine,source_scope,mode='ordinary_reading')
        merged={d['id']:d for d in prior.get('documents',[])}
        for doc in documents:
            if doc['id'] in merged and doc!=merged[doc['id']]:raise Gap('retained_source_changed')
            merged[doc['id']]=doc
        documents=list(merged.values())
    result,cache=_read_collection(engine,documents,source_scope,unit_budget,mode='ordinary_reading')
    return _publish(engine,documents,source_scope,prior,result,cache)


def read_chat(engine,turns=(),*,source_scope,unit_budget=128,_reply_to=None,participants=None,self_name=None):
    """Read attributed conversational turns through the existing native frontier.

    Turn order and envelopes are durable source evidence. Their meanings remain
    revisable, with no authenticated live-world assertions or executed effects.
    Explicit host participants and self_name enroll a live conversation; plain
    transcripts do not acquire a runtime identity from their participants' names.
    """
    _ready(engine)
    if engine.chronological:raise Gap('active_understanding_descriptive_only')
    prior=_scope(engine,source_scope,mode='conversational_reading')
    enrollment={key:deepcopy(prior.get(key)) for key in ('participants','self_name')}
    if participants is not None or self_name is not None:
        if (not isinstance(participants,dict) or not 1<=len(participants)<=32
                or any(not isinstance(name,str) or not name.strip() or name!=name.strip() or len(name)>256
                       or any(ord(c)<32 or ord(c)==127 for c in name)
                       or not isinstance(kind,str) or kind not in engine.seed['kinds']
                       for name,kind in participants.items())
                or len({name.casefold() for name in participants})!=len(participants)):
            raise Gap('invalid_chat_enrollment')
        if (not isinstance(self_name,str)
                or self_name.casefold() not in {name.casefold() for name in participants}):
            raise Gap('invalid_chat_self_binding')
        proposed={'participants':deepcopy(participants),'self_name':self_name}
        if enrollment.get('participants') and proposed!=enrollment:
            raise Gap('chat_enrollment_changed')
        enrollment=proposed
    if not isinstance(turns,(list,tuple)) or len(turns)>64:raise Gap('invalid_transcript')
    if _reply_to is not None and len(turns)!=1:raise Gap('chat_reply_requires_single_turn')
    documents=[]
    for index,turn in enumerate(turns,1):
        if (not isinstance(turn,dict) or not set(turn)<={'id','text','speaker','addressee'}
                or not isinstance(turn.get('text'),str)):
            raise Gap('invalid_transcript_turn')
        documents.append({'id':turn.get('id',f'turn:{engine.seq+1}:{index}'),'text':turn['text'],
                          'speaker':turn.get('speaker'),'addressee':turn.get('addressee'),
                          **({'reply_to':deepcopy(_reply_to)} if _reply_to is not None else {})})
    _document_units(documents)
    from .corrections import correction_turn
    corrections=[doc for doc in documents if correction_turn(doc['text'])]
    if corrections:
        if len(documents)!=1:raise Gap('chat_correction_requires_single_turn')
        turn=corrections[0]
        return engine.correct(turn['text'],source_scope=source_scope,unit_budget=unit_budget,
                              speaker=turn['speaker'],addressee=turn['addressee'])
    merged={doc['id']:doc for doc in prior.get('documents',[])}
    for doc in documents:
        if doc['id'] in merged and doc!=merged[doc['id']]:raise Gap('retained_source_changed')
        merged[doc['id']]=doc
    documents=list(merged.values());_document_units(documents)
    result,cache=_read_collection(engine,documents,source_scope,unit_budget,mode='conversational_reading',
                                  _enrollment=enrollment)
    return _publish(engine,documents,source_scope,prior,result,cache)


def revise_prose(engine,source_scope,document_id,text=None,*,unit_budget=128,_correction=None):
    _ready(engine)
    if engine.chronological:raise Gap('active_understanding_descriptive_only')
    prior=_scope(engine,source_scope);documents=deepcopy(prior.get('documents',[]))
    index=next((i for i,d in enumerate(documents) if d['id']==document_id),None)
    if index is None:raise Gap('unknown_prose_document')
    if text is None:documents.pop(index)
    elif isinstance(text,str):
        documents[index]['text']=text
        if 'reply_context_basis' in documents[index]:
            documents[index]['reply_context_basis']=_reply_source_basis(documents[index])
    else:raise Gap('invalid_document')
    result,cache=_read_collection(engine,documents,source_scope,unit_budget)
    return _publish(engine,documents,source_scope,prior,result,cache,correction=_correction)


def query_view(engine,source_scope,*,unit_budget=128):
    """Current isolated reading view, without publishing a source or journal op.

    A completed query view can be reused at the same engine revision. Source
    revisions replace the collection cache; any other journal change also
    invalidates this view through its revision key. Pending refinement remains
    resumable and is never represented as a completed cached answer.
    """
    _ready(engine)
    if engine.chronological:raise Gap('active_understanding_descriptive_only')
    if type(unit_budget) is not int or not 1<=unit_budget<=engine.MAX_PROSE_UNITS:raise Gap('invalid_prose_unit_budget')
    prior=_scope(engine,source_scope,existing=True)
    cache=engine._prose_cache.get(source_scope)
    if cache and cache.get('query_revision')==engine.seq and cache.get('reconstruction_complete',True):
        reader=cache['query_reader']
        work={'documents_decoded':0,'documents_reused':len(cache['documents']),
              'units_decoded':0,'units_reused':cache['query_units'],
              'refinement_checks':0,'refinement_revisions':0,
              'learning_work':0,'learning_exhausted':False,
              'definition_units_scanned':0,'definition_discovery_pending':0,'lexical_replay_required':False,
              'lexical_replay_pending':False,'units_replayed':0,'source_reconstruction_complete':True,
              'lexical_scope_checks':0,'lexical_scope_rejections':0,'lexical_opener_decodes':0,'lexical_invalidated_units':0,
              'reply_context_units_decoded':0,'reply_context_history_lookups':0,'reply_context_migrations':0,
              'reply_context_pending':[],
              'capsule_units_checked':0,'capsule_documents_rejected':0,
              'capsule_documents_reused':0,'capsule_units_reused':0,
              'replay_required':False,'invalidated_documents':0,
              'cold_rebuild':False,'view_reused':True,'pending_units':0,
              'total_units':cache['query_units'],'reconstructed_units':cache['query_units'],
              'reconstruction_complete':True}
        current=reader._active_cache['world']
        if current.active_attention.pending:
            resumed=reader.inspect()['work']
            work['refinement_checks']=resumed['refinement_checks']
            work['refinement_revisions']=resumed['refinement_revisions']
            work['learning_work']+=resumed.get('acquisition_work',0)
            work['learning_exhausted']|=resumed.get('acquisition_exhausted',False)
    else:
        result,cache=_read_collection(engine,prior['documents'],source_scope,unit_budget)
        reader=result['reader'];work=dict(result['work']);work['view_reused']=False
        resumed=reader.inspect()['work']
        work['refinement_checks']+=resumed['refinement_checks']
        work['refinement_revisions']+=resumed['refinement_revisions']
        work['learning_work']+=resumed.get('acquisition_work',0)
        work['learning_exhausted']|=resumed.get('acquisition_exhausted',False)
        cache.update(query_revision=engine.seq,query_reader=reader,query_units=result['units_read'])
        engine._prose_cache[source_scope]=cache
    current=reader._active_cache['world']
    work.update(_refinement_work(current))
    work['exhausted']|=bool(work['pending_units']) or work.get('lexical_replay_pending',False)
    work['completed']&=not work['pending_units'] and not work.get('lexical_replay_pending',False)
    if cache.get('reconstruction_complete') and cache['checkpoints']:
        cache['checkpoints'][-1]=current.fork()
    return reader,work
