"""Explicit correction intent routed through existing source revision.

Target discovery uses native roles. A diagnostic source span is used only to
propose a text edit; the entire resulting native tree must preserve every
untargeted constituent before that edit reaches the journal.
"""
from copy import deepcopy
import re

from .model import Atom,Form,Ref,atom,encode,decode
from .world import Gap
from .language import Grounder,unresolved
<<<<<<< HEAD
from .reasoning import free_vars,semantic_key
=======
from .reasoning import free_vars
>>>>>>> 527c35ab (Simplify repo)
from .reading import split_units
from .situations import descriptive_addresses


def correction_turn(text):
    """An explicit discourse correction, never the determiner 'No water'."""
    return isinstance(text,str) and re.match(r'^\s*no\s*,',text,re.I) is not None


def _body(text):
    if not isinstance(text,str):raise Gap('invalid_correction_text')
    body=re.sub(r'^\s*no\s*,\s*','',text,count=1,flags=re.I).strip()
    if not body or len(body)>4096 or len(split_units(body))!=1 or body.endswith('?'):
        raise Gap('correction_requires_one_statement')
    return body


def _canonical(world,node):
    node=world.normalize(node)
    if isinstance(node,Atom):
        roles=dict(node.roles)
        if node.predicate=='qualified' and set(roles)=={'content','occurrence'} and roles['occurrence'] is False:
            return _canonical(world,roles['content'])
        return atom(node.predicate,**{k:_canonical(world,v) for k,v in node.roles})
    if isinstance(node,Form):
        return Form(node.op,tuple(_canonical(world,v) for v in node.args),node.var,_canonical(world,node.domain))
    return node


def _atomic(world,node,*,partial=False):
    value=_canonical(world,node)
    if isinstance(value,Form) and value.op=='not':value=value.args[0]
    if not isinstance(value,Atom) or (not partial and unresolved(value)) or free_vars(value):return None
    predicates={'state','isa','in','owner'}
    if partial:predicates.update(('unresolved_action','unresolved_property'))
    if value.predicate not in world.seed['frames'] and value.predicate not in predicates:return None
<<<<<<< HEAD
    subject=dict(value.roles).get('subject')
    if not isinstance(subject,Ref):
        from .grounding import conceptual_operand
        if not isinstance(subject,Atom) or not conceptual_operand(world,subject):return None
    return value


def _same_meaning(world,left,right):
    """Source-local binder names may differ; free references must not."""
    left,right=_canonical(world,left),_canonical(world,right)
    return left==right or semantic_key(left)==semantic_key(right)


def _selected_bound_source(world,node,*,replacement=None):
    """An exact selection owns a closed bound source or unchanged past scope.

    This authorizes replacement of that whole source, never an implicit edit
    beneath its antecedent, modality, attribution or inherited reply context.
    Unknown words can remain inside the owned native form.
    """
    value=_canonical(world,node)
    if not isinstance(value,Form) or free_vars(value):return False
    if value.op in {'if','forall','exists'}:return True
    changed=_canonical(world,replacement)
    return (value.op=='past' and isinstance(changed,Form) and changed.op=='past'
            and not free_vars(changed))


=======
    if not isinstance(dict(value.roles).get('subject'),Ref):return None
    return value


>>>>>>> 527c35ab (Simplify repo)
def _decode(world,text,input_id,step,*,speaker=None,addressee=None,diagnostics=False,reply_context=None):
    """Decode in an isolated source position; no observations are committed."""
    trial=world.fork();trial.input_id=input_id;trial.step=step
    trial.holes.clear();trial.interpretation_refs.clear();trial.decoding_observer=None
    # Match Engine._process's explicit source envelope. Current-world actors
    # belong to its last turn and cannot resolve this turn's I/you references.
    for field,name in (('speaker',speaker),('addressee',addressee)):
        setattr(trial,field,trial.introduce(name,'person',named=True,attributed=True,text=text) if name else None)
    trial.__dict__.pop('reading_reply_context',None)
    if reply_context is not None:
        from .clarification import apply_reading_reply_context
        apply_reading_reply_context(trial,reply_context)
    observer=None
    if diagnostics:
        from .decoding_trace import DecodeTrace
        observer=DecodeTrace(trial,text,input_id,2048,'text')
        trial.decoding_observer=observer;trial._decode_selected=set()
    node,occurrence=Grounder(trial).decode(text)
    return node,occurrence,observer


def _unit_spans(text):
    rows=[];start=0
    for number,unit in enumerate(split_units(text),1):
        offset=text.index(unit,start);start=offset+len(unit)
        rows.append((number,unit,offset,start))
    return rows


def _replace_at(node,address,replacement):
    if not address:return replacement
    head,*tail=address
    if isinstance(node,Atom):
        return atom(node.predicate,**{k:_replace_at(v,tail,replacement) if k==head else v for k,v in node.roles})
    if isinstance(node,Form) and type(head) is int:
        return Form(node.op,tuple(_replace_at(v,tail,replacement) if i==head else v for i,v in enumerate(node.args)),node.var,node.domain)
    raise Gap('correction_address_changed')


def _editable_root(source):
    """Locate a reply's editable body without projecting its scope as truth.

    The raw reply supplies the body; its unchanged, validated question envelope
    supplies this exact outer context during normal source reconstruction.
    Other scopes still require their existing owned edit path.
    """
<<<<<<< HEAD
    root=source['root'];scope=source.get('reply_to',{}).get('context_owner') or source.get('reply_context_owner')
=======
    root=source['root'];scope=source.get('reply_to',{}).get('context_owner')
>>>>>>> 527c35ab (Simplify repo)
    if scope is not None and isinstance(root,Atom) and root.predicate=='unresolved_fragment':
        fields=dict(root.roles)
        if (fields.get('reason')=='descriptive_context_open'
                and fields.get('context_source')==scope['source']
                and fields.get('context')==decode(scope['context'])
                and isinstance(fields.get('content'),(Atom,Form))):
            return fields['content'],('content',)
    return root,()


def _roots(world):
    """Index source roots once; target search never reparses every record."""
    children={child for group in world.compositions.values() for child in group}
    grouped={}
    for trace,value in world.claims.items():
        # Participant envelope introductions are independent attribution
        # evidence, not additional meanings asserted by the turn's text.
        if trace not in children and world.traces[trace].rule!='introduce_entity':
            grouped.setdefault(world.traces[trace].input_id,[]).append(value)
    out={key:rows[0] for key,rows in grouped.items() if len(rows)==1}
    fragments={}
    for gap in world.gaps:
        meaning=gap.get('detail',{}).get('meaning')
        if meaning is None:continue
        node=decode(meaning)
        if isinstance(node,(Atom,Form)):
            fragments.setdefault(gap['input'],set()).add(node)
    # An unadmitted partial can still be revised. A unique retained native
    # root supplies only edit ownership; the source-position preview below
    # must reproduce it before any journal mutation is permitted.
    for source,nodes in fragments.items():
        if source not in out and len(nodes)==1:out[source]=(next(iter(nodes)),False)
    out.update({key:(row['root'],bool(row.get('occurrence')))
                for key,row in getattr(world,'active_roots',{}).items()})
    return out


def _preview_edit(world,source,body,replacement,address,*,explicit_whole=False):
    """Edit only a parser-owned clause and verify the whole source meaning."""
    envelope={field:source.get(field) for field in ('speaker','addressee')}
    envelope['reply_context']=source.get('reply_to')
    old,occurrence,observer=_decode(world,source['text'],source['input'],source['step'],diagnostics=bool(address),**envelope)
    expected_root,owner_address=_editable_root(source)
    if address[:len(owner_address)]!=owner_address:raise Gap('correction_address_changed')
    address=address[len(owner_address):]
<<<<<<< HEAD
    if not _same_meaning(world,old,expected_root):raise Gap('correction_source_context_changed')
=======
    if _canonical(world,old)!=_canonical(world,expected_root):raise Gap('correction_source_context_changed')
>>>>>>> 527c35ab (Simplify repo)
    expected=_replace_at(old,address,replacement)
    if not address:
        text=body
    else:
        target=source['part'];spans=set()
        if observer.dropped:raise Gap('correction_span_budget')
        for event in observer.events:
            if event['stage']!='clause' or event.get('outcome')!='success' or event.get('span_origin')!='exact':continue
            value=observer.values.get(event['id'])
<<<<<<< HEAD
            if _same_meaning(world,value,target) and event.get('span'):
=======
            if _canonical(world,value)==_canonical(world,target) and event.get('span'):
>>>>>>> 527c35ab (Simplify repo)
                spans.add(tuple(event['span']))
        if len(spans)!=1:raise Gap('correction_clause_span_ambiguous')
        start,end=next(iter(spans))
        text=source['text'][:start]+body.rstrip('.!?')+source['text'][end:]
    if len(text)>4096 or len(split_units(text))!=1:raise Gap('correction_requires_one_statement')
    current,actual_occurrence,_=_decode(world,text,source['input'],source['step'],**envelope)
    if (owner_address and isinstance(current,Atom) and current.predicate=='unresolved_fragment'
            and dict(current.roles).get('reason')=='descriptive_context_open'):
        # A new opener would replace the inherited question context during
        # admission. This path edits its body, not the enclosing situation.
        raise Gap('correction_changes_owned_context')
<<<<<<< HEAD
    if (actual_occurrence!=occurrence and not explicit_whole) or not _same_meaning(world,current,expected):
=======
    if (actual_occurrence!=occurrence and not explicit_whole) or _canonical(world,current)!=_canonical(world,expected):
>>>>>>> 527c35ab (Simplify repo)
        raise Gap('correction_changes_unowned_meaning')
    return text


def correct(engine,text,*,step=None,source_scope=None,document_id=None,unit_index=None,
            max_units=None,unit_budget=128,speaker=None,addressee=None):
    """Correct one explicitly selected or uniquely role-matched assertion.

    Ambiguity/unsupported scope returns a non-writing clarification receipt.
    Chronological episode revision requires an explicit step. An active source
    collection and a live episode are never searched or revised together.
    """
    from .external_learning import _ready
    _ready(engine);body=_body(text)
    if any(value is not None and (not isinstance(value,str) or not value.strip() or len(value)>256
                                 or any(ord(c)<32 or ord(c)==127 for c in value)) for value in (speaker,addressee)):
        raise Gap('invalid_correction_participant')
    if max_units is not None and (type(max_units) is not int or not 0<=max_units<=engine.MAX_UNITS):raise Gap('invalid_replay_budget')
    if type(unit_budget) is not int or not 1<=unit_budget<=engine.MAX_PROSE_UNITS:raise Gap('invalid_prose_unit_budget')
    if step is not None and (type(step) is not int or not 1<=step<=len(engine.records)):raise Gap('unknown_input')
    if unit_index is not None and (type(unit_index) is not int or unit_index<1):raise Gap('unknown_prose_unit')
    if source_scope is None and (document_id is not None or unit_index is not None):raise Gap('correction_scope_required')
    if source_scope is not None and step is not None:raise Gap('correction_target_mode_mismatch')
    if unit_index is not None and document_id is None:raise Gap('correction_document_required')
    if source_scope is not None and (not isinstance(source_scope,str) or not 0<len(source_scope)<=128):raise Gap('invalid_source_scope')
    if source_scope is not None and engine.chronological:raise Gap('active_understanding_descriptive_only')
    def receipt(reason,candidates=()):
        return {'status':'clarification_required','applied':False,'reason':reason,'revision':engine.seq,
                'correction':text,'replacement':body,'source_scope':source_scope,
                'candidates':[{k:encode(v) for k,v in row.items() if k in {'step','document','unit','input','text','address','part'}} for row in candidates]}
    if engine.chronological and step is None:return receipt('correction_requires_explicit_historical_step')
    sources=[];collection=None;cache=None;documents=None
    if source_scope is None:
        world=engine.w;roots=_roots(world)
        for i,record in enumerate(engine.records,1):
            if not record['active'] or step is not None and i!=step:continue
            # Explicit source selection can revise attributed material; an
            # unaddressed correction cannot assume somebody else's voice.
            if step is None and record.get('speaker')!=speaker:continue
            node,occurrence=roots.get(record['id'],(None,False))
            if node is not None:sources.append({'step':i,'input':record['id'],'text':record['text'],'root':node,'occurrence':occurrence,
                                                'speaker':record.get('speaker'),'addressee':record.get('addressee')})
    else:
        from .prose_memory import _scope,_read_collection,_document_prefix
        if engine.chronological:raise Gap('active_understanding_descriptive_only')
        if source_scope not in engine.support_scopes:raise Gap('unknown_source_scope')
        prior=_scope(engine,source_scope);documents=deepcopy(prior.get('documents',[]))
        if document_id is not None and not any(d['id']==document_id for d in documents):raise Gap('unknown_prose_document')
        collection,cache=_read_collection(engine,documents,source_scope,unit_budget)
        if not collection['work']['reconstruction_complete']:
            # An unread turn may supply a competing edit target. Preserve the
            # raw sources and resumable cursor until target discovery covers
            # the collection; partial comprehension remains independently usable.
            engine._prose_cache[source_scope]=cache
            return {**receipt('correction_source_reconstruction_pending'),
                    'reading_work':deepcopy(collection['work'])}
        view=collection['reader'].inspect();world=view['native_world']
        if view['work']['exhausted'] or collection['work']['pending_refinements']:return receipt('correction_source_refinement_pending')
        # Reconstruction may have enriched a legacy reply's exact ownership.
        # Candidate selection and source preview must use that same envelope.
        documents=cache.get('raw_documents',documents)
        source_documents={doc['id']:doc for doc in documents}
        for report in collection['documents']:
            if document_id is not None and report['id']!=document_id:continue
            document=source_documents[report['id']]
            if not (document_id is not None and unit_index is not None) and document.get('speaker')!=speaker:continue
            source_prefix=_document_prefix(document,source_scope)
            for index,row in enumerate(report['units'],1):
                if unit_index is not None and index!=unit_index:continue
                root=decode(row.get('root'))
                if root is None:continue
                source_id=source_prefix+str(index-1)
                record=world.active_roots.get(source_id)
                if not record:continue
                sources.append({'step':world.traces[record['trace']].step,'input':source_id,'document':report['id'],'unit':index,
                                'text':row['text'],'root':root,'occurrence':bool(record.get('occurrence')),
                                'speaker':document.get('speaker'),'addressee':document.get('addressee'),
<<<<<<< HEAD
                                **({'reply_to':document['reply_to']} if index==1 and 'reply_to' in document else {}),
                                # Later units retain an exact inherited scope,
                                # but never borrow the first reply's topic.
                                **({'reply_context_owner':document['reply_to']['context_owner']}
                                   if index>1 and document.get('reply_to',{}).get('context_owner') else {})})
=======
                                **({'reply_to':document['reply_to']} if index==1 and 'reply_to' in document else {})})
>>>>>>> 527c35ab (Simplify repo)
        if unit_index is not None and not sources:raise Gap('unknown_prose_unit')
    explicit=step is not None or document_id is not None and unit_index is not None
    # An exact source selection, or the sole source owned by this speaker,
    # retains its original question context even after conversational focus
    # changes. Never guess between several source contexts, and keep later
    # units' actual native prefix rather than the first unit's question topic.
    reply_context=sources[0].get('reply_to') if len(sources)==1 else None
    try:replacement,replacement_occurrence,_=_decode(world,body,'correction:selection',world.step+1,
            speaker=speaker,addressee=addressee,reply_context=reply_context)
    except Gap as error:return receipt('correction_replacement_unresolved:'+str(error))
    new=_atomic(world,replacement)
<<<<<<< HEAD
    whole_source=(sources[0] if explicit and len(sources)==1 and (
        _atomic(world,_editable_root(sources[0])[0],partial=True) is not None or
        not free_vars(replacement) and _selected_bound_source(world,_editable_root(sources[0])[0],replacement=replacement)) else None)
    # Exact selection of one atomic or bound source supplies correction intent.
=======
    whole_source=(sources[0] if explicit and len(sources)==1 and _atomic(world,_editable_root(sources[0])[0],partial=True) is not None else None)
    # Exact selection of a single atomic source supplies correction intent.
>>>>>>> 527c35ab (Simplify repo)
    # The selected source or replacement may retain unresolved meaning;
    # source revision must not require global semantic certification.
    if new is None and whole_source is None:return receipt('correction_requires_atomic_replacement')
    candidates=[]
    for source in sources:
        if source['occurrence'] and step is None:continue
        editable,owner_address=_editable_root(source)
        if source is whole_source:
            candidates.append({**source,'address':owner_address,'part':editable});continue
        parts=list(descriptive_addresses(editable,owner_address))
        for address,part in parts:
            old=_atomic(world,part)
            if old is None:continue
            same_anchor=old.predicate==new.predicate and dict(old.roles)['subject']==dict(new.roles)['subject']
            # A complete selected atomic source can be replaced explicitly.
            # A compound source still needs one uniquely matching owned child.
            if same_anchor:
                candidates.append({**source,'address':address,'part':part})
    if len(candidates)!=1:return receipt('correction_target_ambiguous' if candidates else 'correction_target_not_found',candidates)
    selected=candidates[0]
    # Selecting a collection unit does not erase its attributed author. A
    # correction envelope must agree before even an unchanged receipt returns.
    if speaker is not None and selected.get('speaker')!=speaker:return receipt('correction_speaker_mismatch',candidates)
    if addressee is not None and selected.get('addressee')!=addressee:return receipt('correction_addressee_mismatch',candidates)
    if (selected['occurrence']==replacement_occurrence
<<<<<<< HEAD
            and _same_meaning(world,selected['part'],replacement)):
=======
            and _canonical(world,selected['part'])==_canonical(world,replacement)):
>>>>>>> 527c35ab (Simplify repo)
        return {**receipt('correction_already_current',candidates),'status':'unchanged'}
    if source_scope is None:
        prefix=engine._reconstruct(selected['step']-1)
    else:
<<<<<<< HEAD
        from .prose_memory import _read_collection,_document_reader,_install_reading_lexicons
        index=next(i for i,d in enumerate(documents) if d['id']==selected['document'])
        if index:prefix=cache['checkpoints'][index-1].fork()
        else:prefix=_read_collection(engine,[],None,unit_budget)[0]['reader'].base.fork()
        _install_reading_lexicons(prefix,cache.get('applied_definition_view',cache['definition_view']),
                                 cache.get('definition_scopes',{}))
=======
        from .prose_memory import _read_collection,_document_reader
        index=next(i for i,d in enumerate(documents) if d['id']==selected['document'])
        if index:prefix=cache['checkpoints'][index-1].fork()
        else:prefix=_read_collection(engine,[],None,unit_budget)[0]['reader'].base.fork()
>>>>>>> 527c35ab (Simplify repo)
        doc=documents[index];span=next(r for r in _unit_spans(doc['text']) if r[0]==selected['unit'])
        reader=_document_reader(prefix,doc,selected['unit'],source_scope)
        prefix=reader.feed(doc['text'][:span[2]])['native_world']
    try:
        replacement_at_source,_,_=_decode(prefix,body,selected['input'],selected['step'],
                                          speaker=selected.get('speaker'),addressee=selected.get('addressee'),
                                          reply_context=selected.get('reply_to'))
<<<<<<< HEAD
        if not _same_meaning(world,replacement_at_source,replacement):
=======
        if _canonical(world,replacement_at_source)!=_canonical(world,replacement):
>>>>>>> 527c35ab (Simplify repo)
            return receipt('correction_replacement_reference_changed',candidates)
        revised_text=_preview_edit(prefix,selected,body,replacement_at_source,selected['address'],explicit_whole=whole_source is not None)
    except Gap as error:return receipt(str(error),candidates)
    provenance={'kind':'explicit_source_correction','turn':text,'replacement':body,'prior_input':selected['input'],
                'prior_text':selected['text'],'address':list(selected['address']),
                'turn_envelope':{'speaker':speaker,'addressee':addressee},
                'source_envelope':{field:selected.get(field) for field in ('speaker','addressee')},
                **({'source_reply_context':deepcopy(selected['reply_to'])} if selected.get('reply_to') else {}),
                'before':encode(selected['part']),'after':encode(replacement_at_source),
                'prior_occurrence':selected['occurrence'],'replacement_occurrence':replacement_occurrence,
                'selection':'explicit_source' if step is not None or unit_index is not None else 'unique_native_subject_predicate'}
    if source_scope is None:
        result=engine._replace_source(selected['step'],revised_text,max_units=max_units,correction=provenance)
    else:
        replacement_document=doc['text'][:span[2]]+revised_text+doc['text'][span[3]:]
        from .prose_memory import revise_prose
        provenance.update(document=selected['document'],unit=selected['unit'])
        result=revise_prose(engine,source_scope,selected['document'],replacement_document,unit_budget=unit_budget,_correction=provenance)
    return {**result,'status':'corrected','applied':True,'revision':engine.seq,'correction':provenance}
