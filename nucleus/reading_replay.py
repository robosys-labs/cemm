"""Validated source reuse in an isolated ordinary-reading collection.

Source capsules contain native deltas, not cumulative Worlds. The ordered
decoder and a temporarily supplemented query view use the same admission
checks. A query supplement never becomes an earlier document's decode base.
"""
from copy import deepcopy
from types import SimpleNamespace

from .model import Atom, Ref
from .world import Gap


def lexical_snapshot(view):
    """The compiled lexical contract only; no source episode or query cache."""
    world=view['world']
    fields=('forms','learned_forms','learned_frames','learned_kinds',
            'learned_modifiers','property_lessons','reading_action_declarations',
            'reading_reviewed_properties','reading_reviewed_knowledge')
    native=SimpleNamespace(seed=world.seed,active_reading=False,
                           **{key:deepcopy(getattr(world,key,{})) for key in fields})
    return {'world':native,'owned':deepcopy(view['owned']),
            'interpretation_basis':view['interpretation_basis']}


def capture_document(document, reader, lexical, context_basis, report, receipts, rows):
    units=reader._active_cache.get('replay_units',())
    if not units or any(unit is None for unit in units):return None
    return {'document':deepcopy(document),'units':tuple(units),
            'lexical':lexical_snapshot(lexical['global_view']),
            'context_basis':context_basis,'report':deepcopy(report),
            'receipts':deepcopy(receipts),'sources':dict(rows),
            'start_step':units[0]['start_step'],'end_step':units[-1]['end_step']}


def lexical_current(capsule, document, lexical, context_basis):
    if capsule is None or capsule['document']!=document:return False
    # Recognition of an explicit declaration is a pure raw-text operation.
    # Its actual context/attribution is covered by the native read guard.
    if all(unit['declaration'] for unit in capsule['units']):return True
    if capsule['context_basis']!=context_basis:return False
    # A turn may consume a context lexicon declared by another document.
    # Its own document basis cannot stand in for the actual native scope check.
    overlays=lexical['world'].reading_context_lexicons
    for unit in capsule['units']:
        if unit['declaration']:continue
        source=unit['source']
        scope=unit['maps'].get('reading_unit_scopes',{}).get('set',{}).get(source)
        if scope is None:continue
        overlay=overlays.get(scope);expected=overlay['basis'] if overlay else None
        check=unit['maps'].get('reading_scoped_checks',{}).get('set',{}).get(source,{})
        if not (check.get('basis')==expected or expected is None and check.get('rejected')):return False
    from .prose_memory import _changed_lexical_documents
    traces={key:trace for unit in capsule['units']
            for key,trace in unit['maps'].get('traces',{}).get('set',{}).items()}
    sources=[{'source':source,'document':document['id']} for source in capsule['sources']]
    return not _changed_lexical_documents(capsule['lexical'],lexical['global_view'],
        [document],SimpleNamespace(traces=traces),sources)


def prepare_document(memory, document, source_scope):
    """The same document/turn boundary used by ContinuousMeaning."""
    from .prose_memory import _conversation_prefix, _document_prefix
    conversation='speaker' in document
    memory.reading_document_prefix=(_conversation_prefix(source_scope) if conversation
                                    else _document_prefix(document,source_scope))
    memory.conversational_reading=conversation
    memory.diagnostics=False;memory.active_reading=True
    memory.continuous_partial=True;memory.operand_activation=True
    memory.__dict__.pop('reading_reply_context',None)
    memory.__dict__.pop('reading_reply_unavailable',None)
    if not conversation:
        memory.__dict__.pop('active_open_context',None)
        memory.active_episode_start=memory.step
        memory.focus=None;memory.discourse_focus=None;memory.discourse_participants=()
        memory.discourse_input='';memory.discourse_step=-1
        memory.__dict__.pop('meaning_focus',None)
        memory.__dict__.pop('generic_antecedents',None)
    elif not hasattr(memory,'active_episode_start'):
        memory.active_episode_start=memory.step


def admit_document(memory, capsule, source_scope, work):
    """Try a transaction; a failed dependency check leaves memory untouched."""
    from .reading_replay_dependencies import dependencies_current
    from .reading_replay_capsules import validate_unit, admit_unit
    from .prose_memory import _source_record
    trial=memory.fork();prepare_document(trial,capsule['document'],source_scope)
    checked=0
    for unit in capsule['units']:
        work['capsule_units_checked']+=1
        if not dependencies_current(trial,unit['guard']) or not validate_unit(trial,unit):
            work['capsule_documents_rejected']+=1
            return False
        try:
            admit_unit(trial,unit)
            trial.active_attention.notify(trial)
            count,revised=trial.active_attention.drain(trial,max(0,256-checked));checked+=count
        except Gap:
            work['capsule_documents_rejected']+=1
            return False
        work['refinement_checks']+=count;work['refinement_revisions']+=revised
    trial.prose_sources.update({source:_source_record(row) for source,row in capsule['sources'].items()})
    trial.__dict__.pop('reading_document_prefix',None)
    trial.active_roots={key:_source_record(value) for key,value in trial.active_roots.items()}
    trial.gaps=[_source_record(gap) if gap.get('input') in trial.prose_sources else gap
                for gap in trial.gaps]
    memory.__dict__.clear();memory.__dict__.update(trial.__dict__)
    work['capsule_documents_reused']+=1
    work['capsule_units_reused']+=len(capsule['units'])
    return True


def report_view(capsule, memory):
    """Regenerate preferred diagnostics instead of restoring old decisions."""
    from .model import encode
    report=deepcopy(capsule['report'])
    for row,unit in zip(report['units'],capsule['units']):
        source=unit['source'];record=memory.active_roots.get(source)
        row['decisions']=encode(memory.active_attention.decision_view(
            source,memory.active_decisions.get(source,()),memory))
        row.pop('refined_root',None);row.pop('refinement_dependencies',None)
        if record:
            root=record['root'];refined,deps=memory.active_attention.refined(source,(),root)
            if refined!=root:row.update(refined_root=encode(refined),refinement_dependencies=list(deps))
    report['work']={**report['work'],'units_generated':0,'units_reused':len(capsule['units']),
                    'source_reused':True}
    return report


def property_only_hole(capsule, document, lexical, context_basis):
    """A narrow native input footprint for a deferred property re-decode.

    An unchanged simple property source, with no introduced participant or
    scope, cannot add a kind/reference candidate when only property meanings
    change. Its assertion is still withheld. Every later capsule must also
    pass its complete read guard against the view WITHOUT this source, so a
    consumer of the property, its trace or its subject cannot pass by omission.
    Other dirty predecessors remain opaque and block noncontiguous reuse.
    """
    if (capsule is None or capsule['document']!=document or 'speaker' in document
            or capsule['context_basis']!=context_basis):return False
    before=capsule['lexical']['world'];after=lexical['global_view']['world']
    if any(before.seed.get(key)!=after.seed.get(key)
           for key in before.seed.keys()|after.seed.keys() if key!='properties'):return False
    fields=('forms','learned_forms','learned_frames','learned_kinds','learned_modifiers',
            'reading_action_declarations','reading_reviewed_knowledge')
    if any(getattr(before,key,{})!=getattr(after,key,{}) for key in fields):return False
    for unit in capsule['units']:
        record=unit['maps'].get('active_roots',{}).get('set',{}).get(unit['source'])
        if not record or record.get('occurrence') or record.get('context_requirement'):return False
        root=record['root']
        if not isinstance(root,Atom) or root.predicate not in {'state','unresolved_property'}:return False
        roles=dict(root.roles)
        if not isinstance(roles.get('subject'),Ref) or roles['subject'].sort!='kind':return False
        if (unit['maps'].get('entities') or unit['append_maps'] or unit['append'].get('events')
                or unit['declaration']):return False
        # Structured/referring property operands have other input effects.
        if any(isinstance(value,(Atom,)) for value in roles.values()):return False
        if any(decision.get('kind') in {'reference','concept_reference','possessive_reference'}
               for decision in unit['maps'].get('active_decisions',{}).get('set',{}).get(unit['source'],())):return False
        if any(marker.startswith(('discourse:','reference:','concept_reference:',
                                  'concept_constituent:','meaning_reference:','designation:','possession:'))
               for trace in unit['maps'].get('traces',{}).get('set',{}).values()
               for marker in trace.interpretation):return False
    return True
