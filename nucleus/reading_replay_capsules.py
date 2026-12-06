"""Source-local native replay data, separate from cumulative reader Worlds.

The caller validates lexical and parser-read dependencies before admission.
This module preserves exact native identities and checks the records a source
adds or changes. Attention registrations are rebuilt against the current view;
old preferred results, proofs, models and suspended searches are never copied.
"""
from copy import deepcopy
from dataclasses import fields, is_dataclass
from fractions import Fraction
import logging

from .model import Atom, Form, Ref, Var, Number
from .world import Entity, Gap, Occurrence, Trace, World


# A newly added semantic World field must receive an explicit capture policy.
# Unknown changed fields cause ordinary decoding, never partial state copying.
_MAPS = ('traces', 'claims', 'entities', 'compositions', 'active_roots',
         'active_decisions', 'reading_definition_owners', 'reading_unit_scopes',
         'reading_scoped_checks', 'holes', 'bound_refs')
_APPEND_MAPS = ('history', 'invalidations')
_LISTS = ('assertions', 'events', 'gaps')
_TAIL = ('step', 'phase', 'phase_step', 'elapsed_seconds', 'delay_seconds',
         'focus', 'meaning_focus', 'discourse_participants', 'discourse_focus',
         'discourse_input', 'discourse_step', 'speaker', 'addressee', 'input_id',
         'interpretation_refs', 'generic_antecedents', 'active_open_context',
         'active_episode_start', 'active_reference_horizon',
         'reading_reply_context', 'reading_reply_unavailable')
_DISPOSABLE = frozenset(('active_attention', '_active_relational_cache',
    '_derived_binding_cache', '_derived_binding_types', '_derived_frontier_index',
    '_reading_replay_observer', 'decoding_observer', 'decoding_records',
    '_decode_selected'))
_TRACE_MARKERS = ('designation:', 'concept_reference:', 'meaning_reference:',
                  'concept_constituent:', 'possession:', 'provisional:')
_MISSING = object()


class _Uncapturable(ValueError):
    pass


def _check(condition, reason):
    if not condition:raise _Uncapturable(reason)


def _data(value):
    """Reject live runtimes/caches accidentally nested in a native record."""
    if value is None or isinstance(value, (str, bool, int, float, Fraction)):
        return True
    if isinstance(value, World):return False
    if isinstance(value, dict):return all(_data(k) and _data(v) for k,v in value.items())
    if isinstance(value, (tuple, list, set, frozenset)):
        return all(_data(v) for v in value)
    if isinstance(value, (Atom, Form, Ref, Var, Number, Entity, Occurrence, Trace)):
        return all(_data(getattr(value, field.name)) for field in fields(value))
    # An unfinished ordinary reference domain can survive a failed unit.
    from .grounding import Domain
    if isinstance(value, Domain):
        return all(_data(getattr(value, field.name)) for field in fields(value))
    return False


def _references(value):
    if isinstance(value, Ref):yield value
    elif isinstance(value, dict):
        for key,item in value.items():
            yield from _references(key);yield from _references(item)
    elif isinstance(value, (tuple, list, set, frozenset)):
        for item in value:yield from _references(item)
    elif is_dataclass(value):
        for field in fields(value):yield from _references(getattr(value, field.name))


def _delta(before, after):
    added={key:value for key,value in after.items()
           if key not in before or before[key]!=value}
    removed=tuple(key for key in before if key not in after)
    expected={key:before[key] for key in (*added, *removed) if key in before}
    absent=tuple(key for key in added if key not in before)
    return {'set':added, 'remove':removed, 'expected':expected, 'absent':absent}


def _owned_trace(after, source, trace):
    return trace in after.traces and after.traces[trace].input_id==source


def capture_unit(before, after, source):
    """Capture one decoded unit before observation/refinement, or decline it.

    Both arguments are temporary native snapshots. The returned capsule holds
    only native terms, owned records and exact foreign-record preconditions.
    Capture follows rootless observation-trace creation and scope bookkeeping.
    A declined capture leaves the ordinary source replay path authoritative.
    """
    try:
        _check(isinstance(source,str) and after.input_id==source, 'source_identity')
        _check(after.step==before.step+1 and after.source==before.source,
               'source_step')
        _check(not any(trace.input_id==source for trace in before.traces.values()),
               'source_already_present')
        handled=set(_MAPS)|set(_APPEND_MAPS)|set(_LISTS)|set(_TAIL)|_DISPOSABLE
        for key in before.__dict__.keys()|after.__dict__.keys():
            if key not in handled:
                _check(before.__dict__.get(key,_MISSING)==after.__dict__.get(key,_MISSING),
                       'unhandled_field:'+key)
        maps={}
        for field in _MAPS:
            left=before.__dict__.get(field,{});right=after.__dict__.get(field,{})
            _check(isinstance(left,dict) and isinstance(right,dict), 'map:'+field)
            change=_delta(left,right)
            if change['set'] or change['remove']:maps[field]=change
        traces=maps.get('traces',{}).get('set',{})
        _check(not maps.get('traces',{}).get('expected') and
               not maps.get('traces',{}).get('remove'), 'changed_prior_trace')
        _check(all(trace.input_id==source for trace in traces.values()),
               'foreign_new_trace')
        for field in ('claims','compositions'):
            change=maps.get(field,{})
            _check(not change.get('expected') and not change.get('remove'),
                   'changed_prior_'+field)
            _check(all(key in traces for key in change.get('set',{})),
                   'foreign_'+field)
        for field in ('active_roots','active_decisions','reading_definition_owners',
                      'reading_unit_scopes','reading_scoped_checks'):
            change=maps.get(field,{})
            _check(set(change.get('set',{}))<= {source} and
                   set(change.get('remove',()))<= {source}, 'foreign_'+field)
        for ref,entity in maps.get('entities',{}).get('set',{}).items():
            if ref not in before.entities:
                _check(entity.ref==ref and entity.introduction in traces,
                       'foreign_introduction')
        appended={}
        for field in _LISTS:
            left=getattr(before,field);right=getattr(after,field)
            _check(right[:len(left)]==left, 'changed_prior_'+field)
            rows=right[len(left):]
            if field=='gaps':
                _check(all(row.get('input')==source for row in rows), 'foreign_gap')
            else:
                _check(all(_owned_trace(after,source,row.trace if field=='events' else row[-1])
                           for row in rows), 'foreign_'+field)
            if rows:appended[field]=rows
        append_maps={}
        for field in _APPEND_MAPS:
            left=getattr(before,field);right=getattr(after,field);changes={}
            _check(set(left)<=set(right), 'removed_'+field)
            for key,rows in right.items():
                prior=left.get(key,[])
                _check(rows[:len(prior)]==prior, 'changed_prior_'+field)
                suffix=rows[len(prior):]
                _check(all(_owned_trace(after,source,row[-1]) for row in suffix),
                       'foreign_'+field)
                if suffix:changes[key]={'expected':prior, 'append':suffix,
                                        'present':key in left}
            if changes:append_maps[field]=changes
        # Keep idempotent constructor writes too: an explicit subject can
        # assign the same focus as before, then follow a different predecessor
        # during replay. Unchanged fields also include genuinely inherited
        # context, so conservatively guard them before restoring this tail.
        tail={field:(field in after.__dict__,after.__dict__.get(field)) for field in _TAIL}
        inherited={field:(field in before.__dict__,before.__dict__.get(field))
                   for field in _TAIL if before.__dict__.get(field,_MISSING)==
                                          after.__dict__.get(field,_MISSING)}
        capsule={'source':source, 'world_source':before.source,
                 'start_step':before.step, 'end_step':after.step,
                 'maps':maps, 'append':appended, 'append_maps':append_maps,
                 'tail':tail, 'inherited_tail':inherited,
                 'scope_state':{field:deepcopy(getattr(before,field))
                                for field in ('holes','bound_refs')},
                 'required_traces':{}, 'required_entities':{},
                 'required_roots':{}, 'required_events':[]}
        # Record complete native provenance of external traces; preserve it
        # as a precondition, never add a missing old premise during admission.
        needed=[]
        for trace in traces.values():
            needed.extend(trace.dependencies)
            needed.extend(marker[len(prefix):] for marker in trace.interpretation
                          for prefix in _TRACE_MARKERS if marker.startswith(prefix)
                          and marker[len(prefix):] in after.traces)
        for ref in set(_references((maps,appended,append_maps,tail))):
            if ref in before.entities:
                entity=before.entities[ref]
                capsule['required_entities'][ref]=entity;needed.append(entity.introduction)
                needed.extend(trace for rows in entity.role_types.values() for trace in rows)
            if ref.sort in {'event','situation'}:
                for event in before.events:
                    if event.id==ref:
                        capsule['required_events'].append(event);needed.append(event.trace)
        seen=set()
        while needed:
            key=needed.pop()
            if key in seen:continue
            seen.add(key);trace=after.traces.get(key)
            _check(trace is not None,'missing_trace_dependency')
            needed.extend(trace.dependencies)
            needed.extend(marker[len(prefix):] for marker in trace.interpretation
                          for prefix in _TRACE_MARKERS if marker.startswith(prefix)
                          and marker[len(prefix):] in after.traces)
            if key in traces:continue
            _check(before.traces.get(key)==trace,'changed_external_trace')
            capsule['required_traces'][key]=trace
            if trace.input_id in before.active_roots:
                capsule['required_roots'][trace.input_id]=before.active_roots[trace.input_id]
                needed.append(before.active_roots[trace.input_id]['trace'])
        declaration=getattr(after,'reading_definition_owners',{}).get(source)
        capsule['declaration']=declaration is not None
        root=getattr(after,'active_roots',{}).get(source)
        if root is None:
            observations=[(key,trace) for key,trace in traces.items()
                          if trace.rule=='active_unresolved_source']
            _check(bool(observations),'missing_observation_trace')
            key,trace=observations[-1]
            capsule['observation']={'root':None,'occurrence':False,
                                    'source':trace.text,'trace':key}
        else:capsule['observation']=root
        _check(_data(capsule),'non_native_capture')
        return deepcopy(capsule)
    except _Uncapturable as error:
        logging.getLogger(__name__).debug('Replay capture declined for %s: %s',source,error)
        return None


def validate_unit(memory, capsule):
    """Check structural admission prerequisites after caller dependency checks."""
    if not capsule or memory.step!=capsule['start_step'] or memory.source!=capsule['world_source']:
        return False
    source=capsule['source']
    if any(trace.input_id==source for trace in memory.traces.values()):return False
    for field,(present,value) in capsule['inherited_tail'].items():
        if (field in memory.__dict__)!=present or (present and memory.__dict__[field]!=value):return False
    if any(getattr(memory,field)!=value for field,value in capsule['scope_state'].items()):return False
    for field,expected in (('traces',capsule['required_traces']),
                           ('entities',capsule['required_entities']),
                           ('active_roots',capsule['required_roots'])):
        current=getattr(memory,field,{})
        if any(current.get(key,_MISSING)!=value for key,value in expected.items()):return False
    if any(event not in memory.events for event in capsule['required_events']):return False
    for field,change in capsule['maps'].items():
        current=getattr(memory,field,{})
        if (any(current.get(key,_MISSING)!=value for key,value in change['expected'].items())
                or any(key in current for key in change['absent'])):return False
    for field,changes in capsule['append_maps'].items():
        current=getattr(memory,field,{})
        if any((key in current)!=change['present'] or current.get(key,[])!=change['expected']
               for key,change in changes.items()):return False
    return True


def admit_unit(memory, capsule):
    """Re-admit one validated source and rebuild its native attention indexes."""
    if not validate_unit(memory,capsule):raise Gap('reading_replay_capsule_stale')
    # Copy once so identity-linked native terms inside one source stay shared,
    # while all mutable records remain isolated from previous reader snapshots.
    native=deepcopy(capsule)
    for field,change in native['maps'].items():
        current=dict(getattr(memory,field,{}))
        for key in change['remove']:current.pop(key,None)
        current.update(change['set']);setattr(memory,field,current)
    for field,rows in native['append'].items():
        setattr(memory,field,[*getattr(memory,field),*rows])
    for field,changes in native['append_maps'].items():
        current=dict(getattr(memory,field))
        for key,change in changes.items():current[key]=[*current.get(key,[]),*change['append']]
        setattr(memory,field,current)
    for field,(present,value) in native['tail'].items():
        if present:setattr(memory,field,value)
        else:memory.__dict__.pop(field,None)
    for field in ('_derived_binding_cache','_derived_binding_types','_derived_frontier_index'):
        memory.__dict__.pop(field,None)
    source=native['source'];record=getattr(memory,'active_roots',{}).get(source)
    attention=memory.active_attention
    if record is not None and not record.get('occurrence'):
        root=record['root'];trace=record['trace']
        attention.register_references(memory,source,root,trace)
        attention.register_actions(memory,source,root,trace)
        from .language import unresolved
        if unresolved(root):
            from .situations import descriptive_addresses
            attention.register_nominals(memory,source,root,trace)
            for address,fragment in descriptive_addresses(root):
                if isinstance(fragment,Atom) and fragment.predicate=='unresolved_fragment':
                    attention.register(memory,source,address,fragment,trace)
    if not native['declaration']:
        attention.observe_source(memory,source,record or native['observation'])
