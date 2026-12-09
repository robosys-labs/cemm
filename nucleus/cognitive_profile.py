"""Journalable additive registration for pre-cognition native profiles.

The original seed remains the episode's source of record. A small versioned
patch installs new runtime contracts on reconstruction before private lessons
are reapplied. Existing meanings, effects and lexical bindings are preserved.
"""
from copy import deepcopy

from .seed import load_seed
from .world import Gap


VERSION = 1
OPERATIONS = ('know', 'know_that', 'knowledge', 'learn', 'understand',
              'can_answer', 'sense_state', 'adjust_state')
FIELDS = frozenset(('roles', 'effects', 'concept_roles', 'stative', 'forms', 'pattern',
                    'epistemic_report', 'state_delta', 'host_execution_only'))
LIST_ADDITIONS = frozenset(('forms', 'concept_roles'))


def _profile():
    current = load_seed()
    return current, {name: {key: deepcopy(value) for key, value in current['frames'][name].items()
                            if key in FIELDS} for name in OPERATIONS}


def _owners(seed):
    owners = {}
    for operation, spec in seed.get('frames', {}).items():
        for surface in spec.get('forms', ()):
            owners.setdefault(surface.casefold(), set()).add(operation)
    for surface, operation in seed.get('predicate_phrases', {}).items():
        if isinstance(operation, str):
            owners.setdefault(surface.casefold(), set()).add(operation)
    return owners


def _compatible(name, existing, expected):
    if not isinstance(existing, dict):
        raise Gap('cognitive_profile_contract_collision', {'operation': name})
    if existing.get('effects'):
        raise Gap('cognitive_profile_effect_collision', {'operation': name})
    if 'roles' in existing and existing['roles'] != expected['roles']:
        raise Gap('cognitive_profile_role_collision', {'operation': name})
    for key in ('stative', 'pattern', 'epistemic_report', 'state_delta', 'host_execution_only'):
        if key in existing and key in expected and existing[key] != expected[key]:
            raise Gap('cognitive_profile_field_collision', {'operation': name, 'field': key})


def upgrade_patch(seed):
    """Build a missing-registration patch without replacing the pinned seed.

    Inspect the effective seed after existing lessons have been restored. A
    lexical surface already owned by another operation is never captured by
    a newly installed native frame, including its completed forms.
    """
    if not isinstance(seed, dict) or not isinstance(seed.get('frames'), dict):
        raise Gap('invalid_cognitive_profile_seed')
    current, expected = _profile()
    owners = _owners(seed)
    frames = {}
    for name, spec in expected.items():
        existing = seed['frames'].get(name, {})
        _compatible(name, existing, spec)
        changes = {}
        for key, value in spec.items():
            if key in LIST_ADDITIONS:
                additions = [item for item in value if item not in existing.get(key, ())
                             and (key != 'forms' or not (owners.get(item.casefold(), set()) - {name}))]
                if key not in existing or additions:
                    changes[key] = additions
                if key == 'forms':
                    for surface in additions:
                        owners.setdefault(surface.casefold(), set()).add(name)
            elif key not in existing:
                changes[key] = deepcopy(value)
        if changes:
            frames[name] = changes
    eligible = {surface for name, spec in expected.items() for surface in spec.get('forms', ())
                if owners.get(surface.casefold()) == {name}}
    completed = [surface for surface in current.get('completed_forms', ())
                 if surface in eligible and surface not in seed.get('completed_forms', ())]
    senses = {}
    for name in OPERATIONS:
        available = seed.get('declarative_modal_senses', {}).get(name, {})
        additions = {key: value for key, value in current.get('declarative_modal_senses', {}).get(name, {}).items()
                     if key not in available}
        if additions:
            senses[name] = additions
    patch = {'version': VERSION}
    if frames:
        patch['frames'] = frames
    if completed:
        patch['completed_forms'] = completed
    if senses:
        patch['declarative_modal_senses'] = senses
    return patch if len(patch) > 1 else None


def apply_patch(seed, patch):
    """Apply one validated additive registration atomically and idempotently."""
    if (not isinstance(patch, dict) or patch.get('version') != VERSION
            or set(patch) - {'version', 'frames', 'completed_forms', 'declarative_modal_senses'}):
        raise Gap('invalid_cognitive_profile_patch')
    current, expected = _profile()
    trial = deepcopy(seed)
    frames = patch.get('frames', {})
    if not isinstance(frames, dict) or set(frames) - set(OPERATIONS):
        raise Gap('invalid_cognitive_profile_patch')
    owners = _owners(trial)
    for name, changes in frames.items():
        if not isinstance(changes, dict) or set(changes) - FIELDS:
            raise Gap('invalid_cognitive_profile_patch')
        spec = expected[name]
        existing = trial['frames'].setdefault(name, {})
        _compatible(name, existing, spec)
        for key, value in changes.items():
            if key not in spec:
                raise Gap('invalid_cognitive_profile_patch')
            if key in LIST_ADDITIONS:
                if (not isinstance(value, list) or any(item not in spec[key] for item in value)
                        or len(set(value)) != len(value)):
                    raise Gap('invalid_cognitive_profile_patch')
                destination = existing.setdefault(key, [])
                if not isinstance(destination, list):
                    raise Gap('cognitive_profile_field_collision', {'operation': name, 'field': key})
                for item in value:
                    if key == 'forms' and owners.get(item.casefold(), set()) - {name}:
                        raise Gap('cognitive_profile_lexical_collision', {'operation': name, 'surface': item})
                    if item not in destination:
                        destination.append(item)
                    if key == 'forms':
                        owners.setdefault(item.casefold(), set()).add(name)
            else:
                if value != spec[key] or key in existing and existing[key] != value:
                    raise Gap('cognitive_profile_field_collision', {'operation': name, 'field': key})
                existing.setdefault(key, deepcopy(value))
    completed = patch.get('completed_forms', [])
    if (not isinstance(completed, list) or len(set(completed)) != len(completed)
            or any(surface not in current.get('completed_forms', ())
                   or not any(surface in spec.get('forms', ()) for spec in expected.values())
                   or len(owners.get(surface.casefold(), ())) != 1
                   or not owners[surface.casefold()].issubset(OPERATIONS) for surface in completed)):
        raise Gap('invalid_cognitive_profile_patch')
    if completed:
        destination = trial.setdefault('completed_forms', [])
        destination.extend(surface for surface in completed if surface not in destination)
    senses = patch.get('declarative_modal_senses', {})
    if not isinstance(senses, dict) or set(senses) - set(OPERATIONS):
        raise Gap('invalid_cognitive_profile_patch')
    for name, values in senses.items():
        canonical = current.get('declarative_modal_senses', {}).get(name, {})
        if not isinstance(values, dict) or any(canonical.get(key) != value for key, value in values.items()):
            raise Gap('invalid_cognitive_profile_patch')
        existing = trial.setdefault('declarative_modal_senses', {}).setdefault(name, {})
        if any(key in existing and existing[key] != value for key, value in values.items()):
            raise Gap('cognitive_profile_modal_collision', {'operation': name})
        existing.update(values)
    seed.clear()
    seed.update(trial)


def extend_patch(previous, addition):
    """Retain the complete additive registration across implementation upgrades.

    A journal already carrying an earlier profile may need newly implemented
    aspect metadata. Each new journal entry is the full accumulated patch, so
    the original pinned seed and private lexical bindings stay reproducible.
    """
    result = deepcopy(previous) if previous else {'version': VERSION}
    for name, changes in addition.get('frames', {}).items():
        existing = result.setdefault('frames', {}).setdefault(name, {})
        for key, value in changes.items():
            if key in LIST_ADDITIONS:
                destination = existing.setdefault(key, [])
                destination.extend(item for item in value if item not in destination)
            else:
                if key in existing and existing[key] != value:
                    raise Gap('cognitive_profile_field_collision', {'operation': name, 'field': key})
                existing[key] = deepcopy(value)
    if addition.get('completed_forms'):
        destination = result.setdefault('completed_forms', [])
        destination.extend(item for item in addition['completed_forms'] if item not in destination)
    for name, senses in addition.get('declarative_modal_senses', {}).items():
        result.setdefault('declarative_modal_senses', {}).setdefault(name, {}).update(senses)
    return result
