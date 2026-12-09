"""Disposable native read footprints for source replay.

Unknown collection reads depend on the complete original collection. Selected
native readers use explicitly complete input profiles, including absence and
competitors. These receipts validate reuse; they are never semantic evidence.
Lexical compatibility and exact source positions belong to the caller.
"""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import fields, is_dataclass
from functools import wraps
from hashlib import sha256
import json
import weakref

from .model import Atom, Form, Ref, encode


_ATTR = '_reading_replay_observer'
_MAPS = frozenset({'entities','traces','claims','history','invalidations','compositions',
    'active_roots','active_decisions','prose_sources','confirmations','modal_senses',
    'source_assumptions','reading_definition_owners','reading_unit_scopes',
    'reading_scoped_checks'})
_LISTS = frozenset({'assertions','events','gaps'})
_CONTEXT = ('chronological','focus','discourse_participants','discourse_focus',
    'discourse_input','discourse_step','speaker','addressee','active_episode_start',
    'active_open_context','meaning_focus','generic_antecedents','bound_refs',
    'reading_reply_context','reading_reply_unavailable','reading_document_prefix',
    'conversational_reading','elapsed_seconds','delay_seconds','conditional_participants',
    'conditional_domains','_conditional_participant_scope','semantic_antecedents',
    'native_operand_owner','native_operand_candidates','descriptive_scope',
    'instructional_scope','functional_scope','inquiry_scope','generic_condition_scope',
    'generic_addressee','discourse_mode','active_reference_horizon','language_adapter')
_DERIVED_WRITERS = frozenset({'register','register_references','register_actions',
    'register_nominals','index_source','_interpretation_candidates'})
_KEYED_READERS = frozenset({'concept_index','concept_sources','clause_choice',
    'interpretation_choice','refined','rebound','reference_keys','targets','results',
    'pending','reference_status','interpretation_assumptions'})
_LEXICAL = frozenset({'seed','forms','learned_forms','learned_frames','learned_kinds',
    'learned_modifiers','property_lessons','reading_definitions','reading_reviewed_properties',
    'reading_reviewed_knowledge','reading_action_declarations','reading_context_lexicons',
    'reading_lexical_owners','reading_global_lexical_basis'})
_ADMIN = frozenset({'source','step','phase','phase_step','input_id','self_ref',
    'interpretation_refs','holes','decoding_observer','decoding_records','diagnostics',
    })
_MISSING = ('reading-replay-absent',)


def _data(world):
    return object.__getattribute__(world,'__dict__')


_FIELDS = {}


def _fields(cls):
    # Keys are dataclass classes, which are module-level and live as long as
    # the process, so this cache is bounded by the number of declared types.
    cached = _FIELDS.get(cls)
    if cached is None:
        cached = _FIELDS[cls] = fields(cls)
    return cached


def _stable(value):
    # Exact built-in scalars are the most common leaf. A str/int subclass may
    # carry state (for example SourceToken's source span), so it must continue
    # through the ordinary object walk below.
    if value is None or type(value) in (str, int, float, bool):return value
    if is_dataclass(value):
        return [type(value).__name__,[(f.name,_stable(getattr(value,f.name))) for f in _fields(type(value))]]
    if isinstance(value,dict):
        return [[_stable(k),_stable(v)] for k,v in dict.items(value)]
    if isinstance(value,(list,tuple)):
        return [_stable(v) for v in (list.__iter__(value) if isinstance(value,list) else value)]
    if isinstance(value,(set,frozenset)):
        return sorted((_stable(v) for v in value),key=repr)
    if hasattr(value,'__dict__'):
        return [type(value).__name__,_stable({k:v for k,v in vars(value).items() if k!=_ATTR})]
    return str(value)


def _hash(value):
    return sha256(json.dumps(_stable(value),ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def _terms(node):
    if isinstance(node,Ref):yield node
    elif isinstance(node,Atom):
        yield node
        for _,value in node.roles:yield from _terms(value)
    elif isinstance(node,Form):
        for value in node.args:yield from _terms(value)
        yield from _terms(node.domain)


def _labels(words,seed):
    words=[str(w).casefold() for w in words]
    labels=set()
    for start in range(len(words)):
        for end in range(start+1,min(len(words),start+8)+1):
            part=words[start:end];labels.add(' '.join(part))
            head=part[-1];heads={head,seed.get('plurals',{}).get(head,head)}
            if head.endswith('s'):heads.add(head[:-1])
            if head.endswith(('ses','xes','zes','ches','shes')):heads.add(head[:-2])
            labels.update(' '.join((*part[:-1],h)) for h in heads if h)
    return tuple(sorted(labels))


def _taxonomy(data):
    """Complete native inputs to type/nominal closure, excluding state truth."""
    seed=data.get('seed',{});traces=data.get('traces',{});claims=data.get('claims',{})
    signed=[];roles=[];compound=[];retained=[];retention_owners=[]
    classifications={'isa'}|{p for p,s in seed.get('relations',{}).items() if s.get('classification')}
    for step,node,trace in data.get('assertions',()):
        terms=tuple(_terms(node))
        if any(isinstance(t,Atom) and t.predicate in classifications for t in terms):
            signed.append((step,node,trace,traces.get(trace)))
        if isinstance(node,Atom) and node.predicate in seed.get('frames',{}):
            from .transitions import role_types
            requirements=role_types(seed['frames'][node.predicate])
            used=[(role,value,requirements[role]) for role,value in node.roles
                  if role in requirements and requirements[role] not in {'entity','meaning','reference'}
                  and not requirements[role].startswith(('sort:','quantity:'))]
            if used:roles.append((step,used,trace,traces.get(trace)))
    for trace,(node,_) in claims.items():
        refs=tuple(sorted({t for t in _terms(node) if isinstance(t,Ref) and t.sort=='kind' and ' ' in t.name},key=repr))
        if refs:compound.append((trace,refs,traces.get(trace)))
    for gap in data.get('gaps',()):
        detail=gap.get('detail',{});meaning=detail.get('meaning');trace=detail.get('retained_trace')
        if not trace or not meaning:continue
        # The existing closure's round allowance also uses the number of
        # retained sources. Preserve every owner/validity input even when its
        # content contributes no classification or nominal edge.
        retention_owners.append((gap.get('step'),gap.get('input'),gap.get('text'),
                                 trace,traces.get(trace),_hash(meaning)))
        from .model import decode
        node=decode(meaning)
        if any(isinstance(t,Atom) and t.predicate in {'isa','unresolved_nominal'} for t in _terms(node)):
            retained.append((gap,traces.get(trace)))
    lexical={k:seed.get(k) for k in ('kinds','disjoint','nominal_modifiers','non_head_modifiers','epistemic_adverbs')}
    entities=[(ref,entity.kind,entity.provisional,entity.introduction,entity.role_types,
               traces.get(entity.introduction)) for ref,entity in data.get('entities',{}).items()]
    classifications={name:spec.get('classification') for name,spec in seed.get('relations',{}).items()
                     if spec.get('classification')}
    return lexical,classifications,signed,roles,compound,retained,retention_owners,entities


def _visible(data,ref,entity):
    prefix=data.get('reading_document_prefix')
    trace=data.get('traces',{}).get(entity.introduction)
    return prefix is None or trace is not None and trace.input_id.startswith(prefix)


def _attention_inputs(data,sources,names):
    attention=data.get('active_attention')
    if attention is None:return None
    state=vars(attention);roots=data.get('active_roots',{});traces=data.get('traces',{})
    sources=set(sources);trace_keys=set()
    def links(value):
        if isinstance(value,str):
            if value in roots:sources.add(value)
            if value in traces:trace_keys.add(value);sources.add(traces[value].input_id)
        elif isinstance(value,dict):
            for key,item in value.items():links(key);links(item)
        elif isinstance(value,(tuple,list,set,frozenset)):
            for item in value:links(item)
    def owned(key):return key in sources if isinstance(key,str) else bool(isinstance(key,tuple) and key and key[0] in sources)
    # Current reference guards may inherit another owner's choice. Walk every
    # stored native source/trace link in the selected records and receipts.
    while True:
        previous=(len(sources),len(trace_keys))
        for source in tuple(sources):
            links(roots.get(source,{}));links(data.get('active_decisions',{}).get(source,()))
        for value in state.values():
            if isinstance(value,dict):
                for key,item in value.items():
                    if owned(key):links(item)
        for key in tuple(trace_keys):
            trace=traces.get(key)
            if trace is not None:links(trace.dependencies)
        if previous==(len(sources),len(trace_keys)):break
    maps=[]
    # These native readers address only the chosen source's keys. Complete
    # per-source maps preserve absent addresses and competing choices; the
    # concept index additionally preserves the entire requested-name set.
    for field in ('targets','pending','results','concept_sources','reference_keys',
                  'reference_status','interpretation_assumptions','action_reference_sources',
                  'action_reference_status','action_owned'):
        value=state.get(field,{})
        maps.append((field,[(key,item) for key,item in value.items() if owned(key)]))
    maps.append(('concept_index',[(name,state.get('concept_index',{}).get(name,())) for name in sorted(names)]))
    return maps,[(source,roots.get(source),data.get('active_decisions',{}).get(source,())) for source in sorted(sources)],[(key,traces.get(key)) for key in sorted(trace_keys)]


def _nominal(data,names):
    """All prior candidates for these labels, plus the complete local episode.

    Ordinary document boundaries exclude older descriptive-head/pronoun
    salience. Exact older names remain guarded with their full owned roots.
    """
    names=set(names);traces=data.get('traces',{});roots=data.get('active_roots',{})
    # Retrieval now reads nearby lexical forms, including a previously absent
    # spelling competitor. Recompute that bounded neighborhood while checking
    # a replay guard; an exact-name footprint would incorrectly reuse a guess
    # after later vocabulary or source evidence changed its candidate set.
    from .lexical_reconciliation import rank_labels
    vocabulary={term.name.casefold() for record in roots.values()
                for term in _terms(record.get('root'))
                if isinstance(term,Ref) and term.sort=='kind'}
    vocabulary.update(term.name.casefold() for _,node,_ in data.get('assertions',())
                      for term in _terms(node) if isinstance(term,Ref) and term.sort=='kind')
    for name in tuple(names):
        names.update(row['target'] for row in rank_labels(name,vocabulary,
                     plurals=data.get('seed',{}).get('plurals'),limit=32))
    boundary=data.get('active_episode_start',-1);selected=set();claims=[]
    def matches(node):
        return any(isinstance(t,Ref) and t.sort=='kind' and t.name.casefold() in names for t in _terms(node))
    for source,record in roots.items():
        trace=traces.get(record.get('trace'))
        if matches(record.get('root')) or trace is not None and trace.step>boundary:selected.add(source)
    for trace,(node,occurrence) in data.get('claims',{}).items():
        terms=tuple(_terms(node));designation=any(isinstance(t,Atom) and t.predicate=='designation'
            and str(dict(t.roles).get('label','')).casefold() in names for t in terms)
        if matches(node) or designation:
            claims.append((trace,node,occurrence,traces.get(trace)))
            if trace in traces:selected.add(traces[trace].input_id)
    entities=[(ref,entity,traces.get(entity.introduction)) for ref,entity in data.get('entities',{}).items()
              if _visible(data,ref,entity)]
    visible={ref for ref,_,_ in entities}
    # Possessive resolution and state-bearing local descriptors inspect these
    # native records; foreign episode participants remain invisible.
    related=[row for row in data.get('assertions',())
             if any(isinstance(t,Ref) and t in visible for t in _terms(row[1]))]
    history=[(key,rows) for key,rows in data.get('history',{}).items() if key[0] in visible]
    named=sorted({entity.label for entity in data.get('entities',{}).values() if entity.display})
    # Complete keyed candidate state, including inherited reference/choice
    # owners, avoids treating unrelated observation windows as parser inputs.
    attention=_attention_inputs(data,selected,names)
    dependency_traces=[];waiting=[key for key,tr in traces.items() if tr.input_id in selected];seen=set()
    while waiting:
        key=waiting.pop()
        if key in seen:continue
        seen.add(key);trace=traces.get(key);dependency_traces.append((key,trace))
        if trace is None:continue
        waiting.extend(trace.dependencies)
        for marker in trace.interpretation:
            for prefix in ('designation:','concept_reference:','meaning_reference:','concept_constituent:'):
                if marker.startswith(prefix):waiting.append(marker[len(prefix):])
    return (_taxonomy(data),[(key,data.get(key,_MISSING)) for key in _CONTEXT],
            [(source,roots.get(source),data.get('active_decisions',{}).get(source,()),
              [(key,tr) for key,tr in traces.items() if tr.input_id==source]) for source in sorted(selected)],
            claims,entities,related,history,named,dependency_traces,attention)


def _select(data,selector):
    kind=selector[0]
    if kind=='whole_native':return {key:value for key,value in data.items()
                                    if key not in _LEXICAL|_ADMIN|{_ATTR}}
    if kind=='field':return data.get(selector[1],_MISSING)
    if kind=='key':
        value=data.get(selector[1],{})
        return (selector[2] in value,value.get(selector[2],_MISSING))
    if kind=='length':return len(data.get(selector[1],()))
    if kind=='taxonomy':return _taxonomy(data)
    if kind=='nominal':return _nominal(data,selector[1])
    if kind=='context':return [(key,data.get(key,_MISSING)) for key in _CONTEXT]
    raise ValueError('unknown_reading_replay_guard')


class _Observer:
    def __init__(self,world,document,baseline=None):
        # This is a native-data snapshot, never a World or proof continuation.
        self.baseline=({k:v for k,v in _data(baseline).items() if k!=_ATTR} if baseline is not None else
                       deepcopy({k:v for k,v in _data(world).items() if k!=_ATTR}))
        self.reads={};self.depth=0;self.administrative=0;self.active=True;self.worlds=[]
        if 'speaker' in document:
            for field in (*_MAPS,*_LISTS,'active_attention',*_CONTEXT):self.record(('field',field))

    def __deepcopy__(self,memo):return self

    def record(self,selector,*,force=False):
        if not self.active or self.depth and not force:return
        if selector not in self.reads:self.reads[selector]=_hash(_select(self.baseline,selector))

    def track(self,world):
        self.worlds.append(weakref.ref(world))


def _observer(world):return _data(world).get(_ATTR)


@contextmanager
def pause_dependencies(world):
    observer=_observer(world)
    if observer is None:yield;return
    observer.depth+=1;observer.administrative+=1
    try:yield
    finally:observer.depth-=1;observer.administrative-=1


@contextmanager
def _reader(world,selector):
    observer=_observer(world)
    if observer is None:yield;return
    observer.record(selector)
    observer.depth+=1
    try:yield
    finally:observer.depth-=1


def nominal_reader(function):
    """Guard all candidate/absence reads of one native NP constructor."""
    @wraps(function)
    def call(owner,words,*args,**kwargs):
        world=owner.w
        observer=_observer(world)
        if observer is None:return function(owner,words,*args,**kwargs)
        if len(words)>8:
            # The efficient candidate index is bounded; a longer constructor
            # retains a complete input guard instead of truncating its name.
            observer.record(('whole_native',),force=not observer.administrative)
            with pause_dependencies(world):return function(owner,words,*args,**kwargs)
        labels=_labels(words,observer.baseline.get('seed',{}))
        with _reader(world,('nominal',labels)):result=function(owner,words,*args,**kwargs)
        if isinstance(result,(Atom,Form)):
            # Embedded clauses/descriptors can invoke further native readers.
            # Until each has a complete keyed contract, preserve all inputs.
            observer.record(('whole_native',),force=not observer.administrative)
        return result
    return call


def concept_reader(function):
    """Exact concept attestation, including a previously absent occurrence."""
    @wraps(function)
    def call(world,ref,*args,**kwargs):
        if _observer(world) is None:return function(world,ref,*args,**kwargs)
        name=ref.name if isinstance(ref,Ref) else ref
        with _reader(world,('nominal',(name.casefold(),))):return function(world,ref,*args,**kwargs)
    return call


class _ReadMap(dict):
    def __init__(self,value,observer,field):
        dict.__init__(self,value);self.observer=observer;self.field=field
    def _read(self,key=None,whole=False):
        force=self.field=='invalidations'
        if self.field=='history' and isinstance(key,tuple) and key:
            entity=self.observer.baseline.get('entities',{}).get(key[0])
            force=entity is None or not _visible(self.observer.baseline,key[0],entity)
        self.observer.record(('field',self.field) if whole else ('key',self.field,key),
                             force=force and not self.observer.administrative)
    def __getitem__(self,key):
        if key in self.observer.baseline.get(self.field,{}) or not dict.__contains__(self,key):self._read(key)
        return dict.__getitem__(self,key)
    def get(self,key,default=None):
        if key in self.observer.baseline.get(self.field,{}) or not dict.__contains__(self,key):self._read(key)
        return dict.get(self,key,default)
    def __contains__(self,key):
        if key in self.observer.baseline.get(self.field,{}) or not dict.__contains__(self,key):self._read(key)
        return dict.__contains__(self,key)
    def __iter__(self):self._read(whole=True);return dict.__iter__(self)
    def keys(self):self._read(whole=True);return dict.keys(self)
    def values(self):self._read(whole=True);return dict.values(self)
    def items(self):self._read(whole=True);return dict.items(self)
    def __len__(self):self.observer.record(('length',self.field));return dict.__len__(self)
    def copy(self):self._read(whole=True);return dict.copy(self)
    def __reversed__(self):self._read(whole=True);return dict.__reversed__(self)
    def __or__(self,other):self._read(whole=True);return dict.__or__(self,other)
    def __ror__(self,other):self._read(whole=True);return dict.__ror__(self,other)
    def setdefault(self,key,default=None):
        if key in self.observer.baseline.get(self.field,{}):self._read(key)
        return dict.setdefault(self,key,default)
    def __eq__(self,other):
        if not isinstance(other,_ReadMap) or other.observer is not self.observer or other.field!=self.field:self._read(whole=True)
        return dict.__eq__(self,other)
    def __ne__(self,other):return not self==other
    def clear(self):self._read(whole=True);return dict.clear(self)
    def pop(self,key,*default):self._read(key);return dict.pop(self,key,*default)
    def popitem(self):self._read(whole=True);return dict.popitem(self)
    def __deepcopy__(self,memo):
        result=_ReadMap({},self.observer,self.field);memo[id(self)]=result
        for key,value in dict.items(self):dict.__setitem__(result,deepcopy(key,memo),deepcopy(value,memo))
        return result


class _ReadList(list):
    def __init__(self,value,observer,field):
        list.__init__(self,value);self.observer=observer;self.field=field
    def _read(self):self.observer.record(('field',self.field),force=self.field=='events' and not self.observer.administrative)
    def __iter__(self):self._read();return list.__iter__(self)
    def __getitem__(self,key):self._read();return list.__getitem__(self,key)
    def __len__(self):
        self.observer.record(('length',self.field),force=self.field=='events' and not self.observer.administrative)
        return list.__len__(self)
    def __contains__(self,value):self._read();return list.__contains__(self,value)
    def __reversed__(self):self._read();return list.__reversed__(self)
    def copy(self):self._read();return list.copy(self)
    def count(self,value):self._read();return list.count(self,value)
    def index(self,*args):self._read();return list.index(self,*args)
    def __eq__(self,other):
        if not isinstance(other,_ReadList) or other.observer is not self.observer or other.field!=self.field:self.observer.record(('field',self.field))
        return list.__eq__(self,other)
    def __ne__(self,other):return not self==other
    def clear(self):self.observer.record(('field',self.field));return list.clear(self)
    def pop(self,*args):self.observer.record(('field',self.field));return list.pop(self,*args)
    def remove(self,value):self._read();return list.remove(self,value)
    def __add__(self,other):self._read();return list.__add__(self,other)
    def __mul__(self,count):self._read();return list.__mul__(self,count)
    def __rmul__(self,count):self._read();return list.__rmul__(self,count)
    def __deepcopy__(self,memo):
        result=_ReadList([],self.observer,self.field);memo[id(self)]=result
        list.extend(result,(deepcopy(value,memo) for value in list.__iter__(self)))
        return result


class _AttentionView:
    def __init__(self,value,world):object.__setattr__(self,'value',value);object.__setattr__(self,'world',world)
    def __getattr__(self,name):
        value=getattr(self.value,name)
        if name in _DERIVED_WRITERS and callable(value):
            def write(*args,**kwargs):
                with pause_dependencies(self.world):return value(*args,**kwargs)
            return write
        observer=_observer(self.world)
        if observer is not None:observer.record(('field','active_attention'),
            force=name not in _KEYED_READERS and not observer.administrative)
        return value
    def __setattr__(self,name,value):setattr(self.value,name,value)


_OBSERVED_CLASS=None


def _observed_class():
    global _OBSERVED_CLASS
    if _OBSERVED_CLASS is not None:return _OBSERVED_CLASS
    from .world import World
    class _ReadWorld(World):
        def __getattribute__(self,name):
            try:value=super().__getattribute__(name)
            except AttributeError:
                observer=object.__getattribute__(self,'__dict__').get(_ATTR)
                if observer is not None and not name.startswith('__') and name not in _LEXICAL|_ADMIN:
                    observer.record(('field',name),force=name not in _CONTEXT and not observer.administrative)
                raise
            if name.startswith('__') or name==_ATTR:return value
            observer=object.__getattribute__(self,'__dict__').get(_ATTR)
            if observer is None or not observer.active:return value
            if name in _MAPS and isinstance(value,dict) and not isinstance(value,_ReadMap):
                value=_ReadMap(value,observer,name);object.__getattribute__(self,'__dict__')[name]=value
            elif name in _LISTS and isinstance(value,list) and not isinstance(value,_ReadList):
                value=_ReadList(value,observer,name);object.__getattribute__(self,'__dict__')[name]=value
            elif name=='active_attention':return _AttentionView(value,self)
            elif name in _CONTEXT:observer.record(('field',name))
            elif (name not in _LEXICAL|_ADMIN and name in observer.baseline
                  and name not in _MAPS|_LISTS and not callable(value)):
                observer.record(('field',name),force=not observer.administrative)
            return value
        def fork(self):
            with pause_dependencies(self):result=super().fork()
            observer=_observer(self)
            if observer is not None:observer.track(result)
            return result
        def trace(self,*args,**kwargs):
            with pause_dependencies(self):return super().trace(*args,**kwargs)
        def kind_edges(self,*args,**kwargs):
            with _reader(self,('taxonomy',)):return super().kind_edges(*args,**kwargs)
        def compatibility(self,ref,expected):
            with _reader(self,('taxonomy',)):
                observer=_observer(self)
                if observer is not None and ref in observer.baseline.get('entities',{}):
                    # Record outside the current semantic scope, not as a
                    # swallowed nested raw-container read.
                    observer.depth-=1
                    try:observer.record(('key','entities',ref))
                    finally:observer.depth+=1
                return super().compatibility(ref,expected)
        def candidates(self,label=None,*args,**kwargs):
            names=tuple([str(label).casefold()]) if label is not None else ()
            with _reader(self,('nominal',names)):return super().candidates(label,*args,**kwargs)
        def reference_visible(self,ref):
            with _reader(self,('nominal',())):return super().reference_visible(ref)
        def introduce(self,label,*args,**kwargs):
            with _reader(self,('nominal',(label.casefold(),))):return super().introduce(label,*args,**kwargs)
        def designations(self,label):
            with _reader(self,('nominal',(label.casefold(),))):return super().designations(label)
    _OBSERVED_CLASS=_ReadWorld
    return _ReadWorld


def capture_dependencies(world,document,*,baseline=None):
    if _observer(world) is not None:raise ValueError('nested_reading_replay_capture')
    observer=_Observer(world,document,baseline)
    _data(world)[_ATTR]=observer;world.__class__=_observed_class();observer.track(world)
    return observer


def finish_dependencies(world,observer):
    observer.active=False
    from .world import World
    for reference in (*observer.worlds,weakref.ref(world)):
        current=reference()
        if current is None or _data(current).get(_ATTR) is not observer:continue
        data=_data(current);data.pop(_ATTR,None)
        for key,value in tuple(data.items()):
            if isinstance(value,_ReadMap):data[key]={k:v for k,v in dict.items(value)}
            elif isinstance(value,_ReadList):data[key]=list(list.__iter__(value))
        current.__class__=World
    return {'version':1,'reads':[{'selector':key,'signature':value} for key,value in observer.reads.items()]}


def dependencies_current(world,guard):
    if not isinstance(guard,dict) or guard.get('version')!=1:return False
    data=_data(world)
    try:return all(_hash(_select(data,tuple(row['selector'])))==row['signature'] for row in guard['reads'])
    except (KeyError,TypeError,ValueError,AttributeError):return False
