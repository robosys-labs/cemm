"""Finite, journaled v5 registration over an unchanged pinned native seed.

The manifest below is a frozen compatibility contract, not a copy of whatever
seed a later implementation happens to ship. New native names are atomic;
optional metadata and lexical entries never overwrite existing semantics.
"""
from copy import deepcopy

from .world import Gap

VERSION = 1

# Frozen from the v4-to-v5 native/English contract review. Future incompatible
# changes require another version; replay never consults load_seed().
_MANIFEST = {'frames': {'take': {'roles': {'subject': 'physical', 'object': 'physical'},
                     'concept_roles': ['object'],
                     'effects': [],
                     'distributive_roles': ['object'],
                     'forms': ['take', 'takes', 'took', 'taking'],
                     'pattern': ['object']},
            'buy': {'roles': {'subject': 'agent', 'object': 'physical'},
                    'concept_roles': ['object'],
                    'effects': [],
                    'distributive_roles': ['object'],
                    'forms': ['buy', 'buys', 'bought', 'buying'],
                    'pattern': ['object']}},
 'relations': {'narrative_group': {'roles': {'identity': 'sort:group', 'kind': 'sort:kind'},
                                   'returns_from': 'kind',
                                   'concept_operand': True,
                                   'grounding_required': True},
               'group_member': {'roles': {'group': 'entity', 'subject': 'entity'},
                                'returns_from': 'subject',
                                'grounding_required': True},
               'portion_of': {'roles': {'content': 'entity', 'unit': 'sort:portion_unit'},
                              'returns_from': 'content',
                              'concept_operand': True,
                              'grounding_required': True},
               'output_role': {'roles': {'owner': 'entity', 'stage': 'sort:output_stage'},
                               'returns': 'entity',
                               'referential_slot': True,
                               'grounding_required': True},
               'included_example': {'roles': {'owner': 'entity',
                                              'example': 'entity',
                                              'frequency': 'sort:frequency'},
                                    'returns': 'entity',
                                    'role_values': {'frequency': ['common', 'unspecified']},
                                    'lexical_roles': ['example']}},
 'dimensions': {'radius': {'kinds': ['length'],
                           'dimensions': {'unit': 'm', 'nonnegative': True},
                           'property_units': 'm'},
                'diameter': {'kinds': ['length'],
                             'dimensions': {'unit': 'm', 'nonnegative': True},
                             'property_units': 'm'},
                'width': {'kinds': ['length'],
                          'dimensions': {'unit': 'm', 'nonnegative': True},
                          'property_units': 'm'},
                'depth': {'kinds': ['length'],
                          'dimensions': {'unit': 'm', 'nonnegative': True},
                          'property_units': 'm'},
                'thickness': {'kinds': ['length'],
                              'dimensions': {'unit': 'm', 'nonnegative': True},
                              'property_units': 'm'}},
 'dimension_basis': {'kinds': ['ordered property'], 'property_units': 'm'},
 'optional': [{'name': 'live_roles',
               'requires': [{'path': ['frames', 'live', 'roles'],
                             'value': {'subject': 'physical', 'place': 'place'}},
                            {'path': ['frames', 'live', 'effects'], 'value': []}],
               'writes': [{'path': ['frames', 'live', 'adjuncts', 'companion'],
                           'mode': 'set',
                           'value': {'kind': 'physical', 'markers': ['with']}},
                          {'path': ['frames', 'live', 'concept_roles'],
                           'mode': 'append',
                           'value': ['companion', 'place']},
                          {'path': ['frames', 'live', 'kind_roles'],
                           'mode': 'append',
                           'value': ['place']}]},
              {'name': 'phase_attribute',
               'requires': [{'path': ['relations', 'physical_form', 'roles'],
                             'value': {'subject': 'physical', 'form': 'sort:phase'}},
                            {'path': ['relations', 'physical_form', 'returns_from'], 'value': 'subject'},
                            {'path': ['relations', 'physical_form', 'grounding_required'],
                             'value': True},
                            {'path': ['relations', 'physical_form', 'enum_roles'],
                             'value': {'form': 'phase'}}],
               'writes': [{'path': ['relations', 'physical_form', 'state_attribute'],
                           'mode': 'set',
                           'value': {'bearer': 'subject', 'value': 'form', 'dimension': 'phase'}}]},
              {'name': 'illustrated_reference',
               'requires': [{'path': ['relations', 'illustrated', 'roles'],
                             'value': {'subject': 'entity', 'examples': 'meaning'}},
                            {'path': ['relations', 'illustrated', 'returns_from'], 'value': 'subject'}],
               'writes': [{'path': ['relations', 'illustrated', 'reference_projection'],
                           'mode': 'set',
                           'value': 'subject'}]}],
 'tables': {'portion_units': {'piece': 'piece',
                              'portion': 'portion',
                              'slice': 'slice',
                              'chunk': 'chunk',
                              'loaf': 'loaf'},
            'example_frequency_forms': {'typically': 'common',
                                        'commonly': 'common',
                                        'usually': 'common'},
            'example_inclusion_forms': {'include': 'present', 'includes': 'present', 'included': 'past'},
            'epistemic_degree_forms': {'most': ['likely', 'probably']},
            'measured_adjectives': {'long': 'length',
                                    'tall': 'height',
                                    'high': 'height',
                                    'wide': 'width',
                                    'deep': 'depth',
                                    'thick': 'thickness'},
            'properties': {'solid': ['phase', {'type': 'Ref', 'name': 'solid', 'sort': 'phase'}],
                           'liquid': ['phase', {'type': 'Ref', 'name': 'liquid', 'sort': 'phase'}],
                           'gaseous': ['phase', {'type': 'Ref', 'name': 'gas', 'sort': 'phase'}],
                           'gas': ['phase', {'type': 'Ref', 'name': 'gas', 'sort': 'phase'}],
                           'plasma': ['phase', {'type': 'Ref', 'name': 'plasma', 'sort': 'phase'}]},
            'quantity_surfaces': {'mi': 'mi', 'mile': 'mi', 'miles': 'mi'},
            'recurring_times': {'morning': {'name': 'morning', 'sort': 'day_period'},
                                'afternoon': {'name': 'afternoon', 'sort': 'day_period'},
                                'evening': {'name': 'evening', 'sort': 'day_period'},
                                'night': {'name': 'night', 'sort': 'day_period'}},
            'relational_descriptors': {'output': {'predicate': 'output_role',
                                                  'pattern': [['of'], 'owner'],
                                                  'defaults': {'stage': {'name': 'unspecified',
                                                                         'sort': 'output_stage'}},
                                                  'qualifiers': {'end': {'stage': {'name': 'final',
                                                                                   'sort': 'output_stage'}},
                                                                 'final': {'stage': {'name': 'final',
                                                                                     'sort': 'output_stage'}}}},
                                       'product': {'predicate': 'output_role',
                                                   'pattern': [['of'], 'owner'],
                                                   'defaults': {'stage': {'name': 'unspecified',
                                                                          'sort': 'output_stage'}},
                                                   'qualifiers': {'end': {'stage': {'name': 'final',
                                                                                    'sort': 'output_stage'}},
                                                                  'final': {'stage': {'name': 'final',
                                                                                      'sort': 'output_stage'}}}},
                                       'result': {'predicate': 'output_role',
                                                  'pattern': [['of'], 'owner'],
                                                  'defaults': {'stage': {'name': 'unspecified',
                                                                         'sort': 'output_stage'}},
                                                  'qualifiers': {'end': {'stage': {'name': 'final',
                                                                                   'sort': 'output_stage'}},
                                                                 'final': {'stage': {'name': 'final',
                                                                                     'sort': 'output_stage'}}}}},
            'title_pronoun_cues': {'mrs': ['she', 'her'], 'ms': ['she', 'her'], 'mr': ['he', 'him']}},
 'lists': {'classification_possibility_forms': ['can', 'could', 'may', 'might'],
           'example_category_heads': ['examples', 'types', 'kinds', 'classes', 'categories'],
           'non_head_modifiers': ['hypothetical']},
 'completed_forms': {'took': 'take', 'bought': 'buy'},
 'existing_kind_senses': {'solid': ['substance'], 'liquid': ['substance'], 'gas': ['substance'],
                          'result': ['entity']}}

_MISSING = object()
_BAD_PARENT = object()


def _get(seed, path):
    value = seed
    for key in path:
        if not isinstance(value, dict):return _BAD_PARENT
        if key not in value:return _MISSING
        value = value[key]
    return value


def _put(seed, path, value):
    target = seed
    for key in path[:-1]:
        target = target.setdefault(key, {})
        if not isinstance(target, dict):
            raise Gap('foundation_profile_parent_collision', {'path': list(path)})
    target[path[-1]] = deepcopy(value)


def _owners(seed):
    owners = {}
    for operation, spec in seed.get('frames', {}).items():
        for surface in spec.get('forms', ()):
            owners.setdefault(surface.casefold(), set()).add(operation)
    for surface, operation in seed.get('predicate_phrases', {}).items():
        owners.setdefault(surface.casefold(), set()).add(operation)
    return owners


def _same_family(seed, surface, names):
    from .lexical_reconciliation import rank_labels
    # Productive inflections of an owned word are protected too. A nearby
    # spelling hypothesis is not itself an irreversible lexical reservation.
    return any(not row['approximate'] for row in rank_labels(
        surface, names, plurals=seed.get('plurals'), verbs=True))


def _occupied(seed, surface, protected=(), *, owner=None):
    names = set(protected)
    for table in ('properties', 'nominal_modifiers', 'relational_descriptors',
                  'predicate_expressions', 'predicate_phrases'):
        names.update(seed.get(table, {}))
    names.update(name for name, owners in _owners(seed).items() if owners - {owner})
    for name, definition in seed.get('kinds', {}).items():
        if _MANIFEST['existing_kind_senses'].get(name) != definition:names.add(name)
    return _same_family(seed, surface, names)


def _native_identity(seed):
    if not isinstance(seed, dict) or not isinstance(seed.get('frames'), dict):
        raise Gap('invalid_foundation_profile_seed')
    for name, expected in _MANIFEST['frames'].items():
        existing = _get(seed, ('frames', name))
        if existing is _MISSING:continue
        if (not isinstance(existing, dict) or not isinstance(existing.get('forms'), list)
                or {key:value for key,value in existing.items() if key!='forms'} !=
                   {key:value for key,value in expected.items() if key!='forms'}):
            raise Gap('foundation_profile_native_collision', {'frame': name})
    for name, expected in _MANIFEST['relations'].items():
        existing = _get(seed, ('relations', name))
        if existing is not _MISSING and existing != expected:
            raise Gap('foundation_profile_native_collision', {'relation': name})


def _entries():
    entries = {}
    def add(path, mode, value):
        entries[tuple(path)] = {'path': list(path), 'mode': mode, 'value': value}
    for name, spec in _MANIFEST['frames'].items():add(('frames', name), 'frame', spec)
    for name, spec in _MANIFEST['relations'].items():add(('relations', name), 'set', spec)
    for name, bundle in _MANIFEST['dimensions'].items():
        for table, value in bundle.items():add((table, name), 'set', value)
    for group in _MANIFEST['optional']:
        for write in group['writes']:entries[tuple(write['path'])] = write
    for table, values in _MANIFEST['tables'].items():
        for name, value in values.items():add((table, name), 'set', value)
    for table, values in _MANIFEST['lists'].items():add((table,), 'append', values)
    add(('completed_forms',), 'append', list(_MANIFEST['completed_forms']))
    return entries


def _validate_write(write, entries):
    if (not isinstance(write, dict) or set(write) != {'path', 'mode', 'value'}
            or not isinstance(write['path'], list)
            or not all(isinstance(key, str) for key in write['path'])):
        raise Gap('invalid_foundation_profile_patch')
    expected = entries.get(tuple(write['path']))
    if expected is None or write['mode'] != expected['mode']:
        raise Gap('invalid_foundation_profile_patch')
    value, canonical = write['value'], expected['value']
    if write['mode'] == 'frame':
        if (not isinstance(value, dict) or set(value) != set(canonical)
                or {key:item for key,item in value.items() if key!='forms'} !=
                   {key:item for key,item in canonical.items() if key!='forms'}):
            raise Gap('invalid_foundation_profile_patch')
        value, canonical = value['forms'], canonical['forms']
    if write['mode'] in {'append', 'frame'}:
        if (not isinstance(value, list) or any(item not in canonical for item in value)
                or len(value) != len(set(value))):
            raise Gap('invalid_foundation_profile_patch')
    elif value != canonical:raise Gap('invalid_foundation_profile_patch')


def _write(seed, write):
    path = tuple(write['path']);value = write['value'];existing = _get(seed, path)
    if write['mode'] == 'frame':
        name = path[1];owners = _owners(seed)
        if any(owners.get(surface.casefold(), set()) - {name} for surface in value['forms']):
            raise Gap('foundation_profile_lexical_collision', {'frame': name})
        if existing is _MISSING:_put(seed, path, value)
        else:
            for surface in value['forms']:
                if surface not in existing['forms']:existing['forms'].append(surface)
        return
    if write['mode'] == 'append':
        if existing is _MISSING:
            _put(seed, path, []);existing = _get(seed, path)
        if not isinstance(existing, list):
            raise Gap('foundation_profile_field_collision', {'path': list(path)})
        existing.extend(item for item in value if item not in existing)
        return
    if existing is _MISSING:_put(seed, path, value)
    elif existing != value:
        raise Gap('foundation_profile_field_collision', {'path': list(path)})


def _optional_ready(seed, group):
    if any(_get(seed, item['path']) != item['value'] for item in group['requires']):return False
    for item in group['writes']:
        existing = _get(seed, item['path'])
        if existing is _MISSING:continue
        if item['mode']=='append':
            if not isinstance(existing, list):return False
        elif existing != item['value']:return False
    return True


def _dimension_ready(seed, name):
    basis = _MANIFEST['dimension_basis']
    if any(_get(seed, (table, 'length')) != value for table,value in basis.items()):return False
    return all(_get(seed, (table, name)) is _MISSING or
               _get(seed, (table, name)) == value
               for table,value in _MANIFEST['dimensions'][name].items())


def _adapter_ready(seed, table, name, value):
    if table == 'measured_adjectives':
        return _get(seed, ('property_units', value)) == 'm'
    if table == 'properties':
        phase = _get(seed, ('dimensions', 'phase'))
        return (isinstance(phase, dict) and phase.get('type')=='enum'
                and phase.get('sort')=='phase' and value[1]['name'] in phase.get('values', ()))
    return True


def _adapter_conflict(seed, table, name, value):
    existing=seed.get(table,{})
    return (not isinstance(existing,dict) or any(binding!=value and
        _same_family(seed,name,(surface,)) for surface,binding in existing.items()))


def upgrade_patch(seed, *, protected=()):
    """Plan only missing v5 registrations against the effective, taught seed.

    Native identity collisions are explicit failures before any journal write.
    Existing lexical meanings and optional/custom contracts are preserved by
    omission; their skipped paths remain visible in the registration receipt.
    """
    _native_identity(seed)
    if not all(isinstance(name, str) for name in protected):raise Gap('invalid_foundation_profile_protection')
    protected = tuple(name.casefold() for name in protected)
    trial = deepcopy(seed);writes = [];skipped = [];entries = _entries()
    def skip(path, reason):
        row = {'path': list(path), 'reason': reason}
        if row not in skipped:skipped.append(row)
    def add(write):
        _validate_write(write, entries);_write(trial, write);writes.append(deepcopy(write))
    for name, spec in _MANIFEST['frames'].items():
        existing = _get(trial, ('frames', name))
        current_forms = [] if existing is _MISSING else existing['forms']
        missing = [surface for surface in spec['forms'] if surface not in current_forms]
        # One occupied member protects the complete proposed inflection family;
        # otherwise TAKE->give could be captured by newly installed TAKES->take.
        occupied = bool(missing) and any(_occupied(seed, surface, protected, owner=name) for surface in spec['forms'])
        if missing and occupied:skip(('frames', name), 'lexical_owner');missing = []
        if existing is _MISSING or missing:
            value = deepcopy(spec);value['forms'] = missing
            add({'path':['frames',name], 'mode':'frame', 'value':value})
    for name, spec in _MANIFEST['relations'].items():
        if _get(trial, ('relations', name)) is _MISSING:
            add(entries[('relations',name)])
    for name, bundle in _MANIFEST['dimensions'].items():
        paths = [(table,name) for table in bundle]
        if not any(_get(trial,path) is _MISSING for path in paths):continue
        if _same_family(seed, name, protected) or not _dimension_ready(trial, name):
            skip(('kinds',name), 'dimension_contract');continue
        for path in paths:
            if _get(trial,path) is _MISSING:add(entries[path])
    for group in _MANIFEST['optional']:
        if not _optional_ready(trial, group):
            skip(group['writes'][0]['path'], 'optional_contract');continue
        for item in group['writes']:
            existing = _get(trial,item['path'])
            if item['mode']=='append':
                value = [part for part in item['value'] if existing is _MISSING or part not in existing]
                if value:add({**item,'value':value})
            elif existing is _MISSING:add(item)
    for table, values in _MANIFEST['tables'].items():
        for name, value in values.items():
            path = (table,name);existing = _get(trial,path)
            if existing is not _MISSING:
                if existing != value:skip(path, 'existing_binding')
                continue
            if _adapter_conflict(seed,table,name,value):skip(path, 'existing_binding');continue
            if _occupied(seed,name,protected):skip(path, 'lexical_owner');continue
            if not _adapter_ready(trial,table,name,value):skip(path, 'native_prerequisite');continue
            add(entries[path])
    for table, values in _MANIFEST['lists'].items():
        existing = _get(trial,(table,))
        if existing is not _MISSING and not isinstance(existing,list):
            skip((table,), 'existing_binding');continue
        missing=[]
        for value in values:
            if existing is not _MISSING and value in existing:continue
            if _occupied(seed,value,protected):skip((table,), 'lexical_owner');continue
            missing.append(value)
        if missing:add({'path':[table],'mode':'append','value':missing})
    owners = _owners(trial);completed = []
    for surface, owner in _MANIFEST['completed_forms'].items():
        if surface in trial.get('completed_forms', ()):continue
        if owners.get(surface) == {owner}:completed.append(surface)
    if completed:add({'path':['completed_forms'],'mode':'append','value':completed})
    if not writes:return None
    patch = {'version':VERSION, 'writes':writes}
    if skipped:patch['skipped'] = skipped
    return patch


def apply_patch(seed, patch):
    """Validate the finite recorded upgrade, then apply it atomically."""
    if (not isinstance(patch,dict) or patch.get('version')!=VERSION
            or set(patch)-{'version','writes','skipped'} or not isinstance(patch.get('writes'),list)):
        raise Gap('invalid_foundation_profile_patch')
    entries = _entries();seen=set()
    for write in patch['writes']:
        _validate_write(write,entries);path=tuple(write['path'])
        if path in seen:raise Gap('invalid_foundation_profile_patch')
        seen.add(path)
    skipped=patch.get('skipped',[])
    if not isinstance(skipped,list):raise Gap('invalid_foundation_profile_patch')
    for row in skipped:
        if (not isinstance(row,dict) or set(row)!={'path','reason'}
                or not isinstance(row['path'],list) or not all(isinstance(key,str) for key in row['path'])
                or tuple(row['path']) not in entries or row['reason'] not in
                {'lexical_owner','dimension_contract','optional_contract','existing_binding','native_prerequisite'}):
            raise Gap('invalid_foundation_profile_patch')
    trial=deepcopy(seed);_native_identity(trial)
    for group in _MANIFEST['optional']:
        if any(tuple(write['path']) in seen for write in group['writes']) and not _optional_ready(trial,group):
            raise Gap('foundation_profile_optional_collision',{'contract':group['name']})
    for name,bundle in _MANIFEST['dimensions'].items():
        if any((table,name) in seen for table in bundle) and not _dimension_ready(trial,name):
            raise Gap('foundation_profile_dimension_collision',{'dimension':name})
    for write in patch['writes']:_write(trial,write)
    owners=_owners(trial)
    for write in patch['writes']:
        path=tuple(write['path'])
        if path==('completed_forms',) and any(owners.get(surface)!={_MANIFEST['completed_forms'][surface]}
                                             for surface in write['value']):
            raise Gap('foundation_profile_completed_form_collision')
        if len(path)==2 and path[0] in _MANIFEST['tables'] and not _adapter_ready(trial,*path,write['value']):
            raise Gap('foundation_profile_adapter_prerequisite',{'path':list(path)})
    seed.clear();seed.update(trial)


def extend_patch(previous, addition):
    """Keep the exact accumulated additions when a previously occupied form opens."""
    if previous is None:return deepcopy(addition)
    if previous.get('version')!=VERSION or addition.get('version')!=VERSION:
        raise Gap('invalid_foundation_profile_patch')
    result=deepcopy(previous);index={tuple(write['path']):write for write in result['writes']}
    for write in addition['writes']:
        path=tuple(write['path']);existing=index.get(path)
        if existing is None:
            existing=deepcopy(write);result['writes'].append(existing);index[path]=existing
        elif existing['mode']!=write['mode']:raise Gap('invalid_foundation_profile_patch')
        elif write['mode']=='frame':
            forms=existing['value']['forms']
            forms.extend(surface for surface in write['value']['forms'] if surface not in forms)
        elif write['mode']=='append':
            existing['value'].extend(value for value in write['value'] if value not in existing['value'])
        elif existing['value']!=write['value']:raise Gap('invalid_foundation_profile_patch')
    for row in addition.get('skipped',()):
        if row not in result.setdefault('skipped',[]):result['skipped'].append(deepcopy(row))
    return result

