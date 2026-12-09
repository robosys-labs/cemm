"""Graded, revisable lexical access to existing native meanings.

Surface forms are evidence about a meaning, not its identity. These helpers
rank whole lexical candidates, preserve source terms, and expose interpreted
views through the existing projection/answer machinery. Nothing here installs
an alias, creates an entity, or asserts a guessed category.
"""
from functools import lru_cache
import json
import re
import unicodedata

from .model import Atom, Form, Ref, atom, encode


MIN_SCORE = .82
MIN_MARGIN = .035


def _text(value):
    return ' '.join(unicodedata.normalize('NFKC', str(value)).casefold().split())


@lru_cache(maxsize=8192)
def _phonetic(value):
    # A lightweight pronunciation cue. It only boosts a close edit candidate;
    # a shared consonant skeleton alone never establishes lexical identity.
    value = value.replace('ph', 'f').replace('ck', 'k').replace('qu', 'k')
    value = re.sub(r'c(?=[eiy])', 's', value).replace('c', 'k')
    value = re.sub(r'z(?=\b)', 's', value)
    value = re.sub(r'[aeiouy]+', '', value)
    return re.sub(r'(.)\1+', r'\1', value)


@lru_cache(maxsize=16384)
def _distance(left, right):
    """Damerau edit distance, bounded by the small candidate word length."""
    if left == right:
        return 0
    if not left or not right:
        return max(len(left), len(right))
    previous = list(range(len(right) + 1))
    before = None
    for i, char in enumerate(left, 1):
        current = [i]
        for j, other in enumerate(right, 1):
            cost = 0 if char == other else 1
            value = min(previous[j] + 1, current[j - 1] + 1,
                        previous[j - 1] + cost)
            if (before is not None and i > 1 and j > 1
                    and char == right[j - 2] and left[i - 2] == other):
                value = min(value, before[j - 2] + 1)
            current.append(value)
        before, previous = previous, current
    return previous[-1]


def _adjacent_transposition(left, right):
    """A single keyboard-order slip is stronger than an arbitrary edit.

    Normalized edit distance otherwise rejects many four/five-letter swaps
    at the shared retrieval threshold. This cue is lexical evidence only;
    role selection and competing known whole forms still decide identity.
    """
    if len(left)!=len(right) or len(left)<4:return False
    different=[index for index,(a,b) in enumerate(zip(left,right)) if a!=b]
    if len(different)!=2 or different[1]!=different[0]+1:return False
    first,second=different
    return (left[first]==right[second] and left[second]==right[first]
            and left[first].isalpha() and left[second].isalpha())


def _variants(surface, plurals=None, verbs=False):
    variants = {surface: (1., 'surface')}
    words = surface.split()
    if not words:
        return variants
    head = words[-1]

    def add(value, score, basis):
        if len(value) < 2:
            return
        label = ' '.join((*words[:-1], value))
        if score > variants.get(label, (0., ''))[0]:
            variants[label] = (score, basis)

    if plurals and head in plurals:
        add(plurals[head], .995, 'registered_inflection')
    if head.endswith('ies') and len(head) > 4:
        add(head[:-3] + 'y', .985, 'regular_inflection')
    if head.endswith(('ses', 'xes', 'zes', 'ches', 'shes')):
        add(head[:-2], .985, 'regular_inflection')
    if head.endswith('s') and len(head) > 3 and not head.endswith(('ss', 'us', 'is')):
        add(head[:-1], .985, 'regular_inflection')
    if len(head)>3 and head.endswith('z') and head[-2] in 'aeioubdglmnrv':
        add(head[:-1], .94, 'phonetic_inflection')
    if verbs and head.endswith('ed') and len(head) > 4:
        add(head[:-2], .97, 'regular_inflection')
        add(head[:-1], .97, 'regular_inflection')
        if len(head) > 5 and head[-3] == head[-4]:
            add(head[:-3], .97, 'regular_inflection')
    if verbs and head.endswith('ing') and len(head) > 5:
        add(head[:-3], .97, 'regular_inflection')
        add(head[:-3] + 'e', .97, 'regular_inflection')
        if len(head) > 6 and head[-4] == head[-5]:
            add(head[:-4], .97, 'regular_inflection')
    return variants


def rank_labels(surface, labels, *, plurals=None, limit=None, verbs=False):
    """Rank lexical forms using morphology, edit distance and pronunciation.

    Scores are deterministic retrieval weights, not calibrated probabilities.
    The caller supplies the candidate vocabulary and its semantic role.
    """
    surface = _text(surface)
    if not surface or len(surface) > 80:
        return []
    variants = _variants(surface, plurals, verbs)
    ranked = []
    for target in sorted({_text(value) for value in labels}):
        if not target or len(target) > 80:
            continue
        target_variants = _variants(target, plurals, verbs)
        score, basis, approximate = 0., None, False
        shared = variants.keys() & target_variants.keys()
        if shared:
            # Productive morphology is symmetric. A stored inflected form
            # owns the same lexical family as an uninflected query, without
            # changing its native identity or installing an alias.
            for variant in shared:
                weight, inflection = variants[variant]
                target_weight, target_inflection = target_variants[variant]
                candidate = weight * target_weight
                if candidate > score:
                    score = candidate
                    basis = (inflection if variant != surface else target_inflection)
                    approximate=(inflection=='phonetic_inflection' or target_inflection=='phonetic_inflection')
        else:
            # The spelling error may occur alongside inflection on either
            # side: xervtae must reach an owned xervates just as an owned
            # xervate does. Compare both families, retain the stored target.
            for variant, (weight, _) in variants.items():
                for target_variant, (target_weight, _) in target_variants.items():
                    if (len(variant.split()) != len(target_variant.split())
                            or abs(len(variant) - len(target_variant)) > 2
                            or min(len(variant), len(target_variant)) < 3):
                        continue
                    distance = _distance(variant, target_variant)
                    if distance > (1 if max(len(variant), len(target_variant)) < 7 else 2):
                        continue
                    candidate = 1 - distance / max(len(variant), len(target_variant))
                    phonetic = _phonetic(variant) == _phonetic(target_variant)
                    if phonetic:
                        candidate += .08
                    transposition=_adjacent_transposition(variant,target_variant)
                    if transposition:candidate=max(candidate,.9)
                    candidate *= weight * target_weight
                    if candidate > score:
                        score, basis, approximate = candidate, ('adjacent_transposition' if transposition else 'phonetic_spelling' if phonetic else 'spelling'), True
        if score >= MIN_SCORE:
            ranked.append({'source': surface, 'target': target,
                           'score': round(min(score, 1.), 6), 'basis': basis,
                           'approximate': approximate})
    ranked.sort(key=lambda row: (-row['score'], row['target']))
    return ranked if limit is None else ranked[:limit]


def _references(value):
    if isinstance(value, Ref):
        yield value
    elif isinstance(value, Atom):
        for _, child in value.roles:
            yield from _references(child)
    elif isinstance(value, Form):
        for child in value.args:
            yield from _references(child)
        yield from _references(value.domain)


def kind_inventory(world, at=None):
    """Declared categories and owned lexical encounters in this snapshot."""
    at = world.step if at is None else at
    strong = set(world.seed['kinds']) | set(world.learned_kinds)
    weak = set()
    def declarations(node):
        # Lexical identity is available even inside a past, modal, quoted or
        # unresolved interpretation. This does not project the proposition's
        # truth; it prevents an explicitly supplied noun from being silently
        # renamed to a nearby pre-existing category.
        if isinstance(node,Atom):
            spec=world.seed.get('relations',{}).get(node.predicate,{})
            classification=(('subject','kind') if node.predicate=='isa' else spec.get('classification'))
            roles=tuple(spec.get('lexical_roles',()))+((classification[0],) if classification else ())
            fields=dict(node.roles)
            for role in roles:
                value=fields.get(role)
                if isinstance(value,Ref) and value.sort=='kind':strong.add(value.name)
            for _,child in node.roles:declarations(child)
        elif isinstance(node,Form):
            for child in node.args:declarations(child)
            declarations(node.domain)
    for step, node, _ in world.assertions:
        if step > at:
            continue
        weak.update(ref.name for ref in _references(node) if ref.sort == 'kind')
        declarations(node)
    for record in getattr(world, 'active_roots', {}).values():
        trace = world.traces.get(record.get('trace'))
        if trace is None or trace.step > at:
            continue
        weak.update(ref.name for ref in _references(record.get('root')) if ref.sort == 'kind')
        declarations(record.get('root'))
    # An open individual keeps its explicit whole noun even when that noun
    # cannot yet supply a grounded instance type. It is a lexical encounter,
    # not a declared taxonomy edge or a guess about a compound's head.
    for ref, entity in world.entities.items():
        trace = world.traces.get(entity.introduction)
        if (entity.declared_kind is not None and trace is not None
                and trace.step <= at and world.reference_visible(ref)):
            weak.add(entity.declared_kind)
    return strong, weak - strong


@lru_cache(maxsize=64)
def _candidate_inventory(strong, weak, plurals, verbs=False):
    """An owned plural and its declared singular are one lexical candidate.

    This only collapses a productive, unambiguous form of a declared meaning.
    Independently declared similar labels remain distinct candidates.
    """
    opaque = set(weak)
    for label in weak:
        rows = rank_labels(label, strong, plurals=dict(plurals), limit=2, verbs=verbs)
        if (rows and not rows[0]['approximate']
                and (len(rows) == 1 or rows[0]['score'] - rows[1]['score'] >= MIN_MARGIN)):
            opaque.discard(label)
    return frozenset(strong), frozenset(opaque)


def _inventory(world, at=None):
    strong, weak = kind_inventory(world, at)
    return _candidate_inventory(tuple(sorted(strong)), tuple(sorted(weak)),
                                tuple(sorted(world.seed.get('plurals', {}).items())))


def rank_forms(world, surface, *, category='kind', at=None):
    surface = _text(surface)
    if category == 'action':
        from .grounding import atoms
        cutoff = world.step if at is None else at
        roots = [node for step, node, _ in world.assertions if step <= cutoff]
        roots.extend(record.get('root') for record in getattr(world, 'active_roots', {}).values()
                     if record.get('trace') in world.traces and world.traces[record['trace']].step <= cutoff)
        weak = {dict(term.roles)['surface'] for node in roots for term in atoms(node)
                if term.predicate == 'unresolved_action' and isinstance(dict(term.roles).get('surface'), str)}
        strong, weak = _candidate_inventory(tuple(sorted(world.forms)), tuple(sorted(weak - set(world.forms))),
            tuple(sorted(world.seed.get('plurals', {}).items())), True)
    elif category == 'property':
        strong, weak = set(world.seed.get('properties', {})), set()
    elif category == 'kind':
        strong, weak = _inventory(world, at)
    else:
        raise ValueError('unknown_lexical_category')
    rows = rank_labels(surface, strong | weak,
                       plurals=world.seed.get('plurals'), verbs=category == 'action')
    for row in rows:
        row['category'] = category
        if row['target'] in weak:
            # A merely opaque encounter must not defeat newly grounded
            # morphology by winning solely through its original spelling.
            if category != 'action':
                row['score'] = .72 if row['target'] == surface else round(row['score'] * .95, 6)
            row['basis'] = 'owned_encounter:' + row['basis']
    rows.sort(key=lambda row: (-row['score'], row['target']))
    return rows


def record_selection(world, row):
    if row['source'] == row['target']:
        return
    receipt = {key: value for key, value in row.items()
               if key != 'candidates' or row.get('selection') == 'unresolved'}
    marker = 'lexical_reconciliation:' + json.dumps(receipt, sort_keys=True, separators=(',', ':'))
    if marker not in world.interpretation_refs:
        world.interpretation_refs.append(marker)


def interpretations(world_or_markers):
    """Read query/source receipts from the existing interpretation journal.

    Parser alternatives already transfer this journal with their native
    result. A separate mutable list would miss those transfers and leak old
    source guesses into subsequent questions.
    """
    markers = (world_or_markers.interpretation_refs
               if hasattr(world_or_markers, 'interpretation_refs') else world_or_markers)
    result = []
    for marker in markers:
        if not marker.startswith('lexical_reconciliation:'):
            continue
        try:
            row = json.loads(marker.split(':', 1)[1])
        except (ValueError, TypeError):
            continue
        if isinstance(row, dict) and row not in result:
            result.append(row)
    return result


def source_gaps(world, at=None):
    """Current source guesses remain open epistemic dependencies.

    A useful interpretation does not close the source's missing lexical
    meaning. Derive this uncertainty from the existing trace journal, so a
    correction or withdrawal removes it through ordinary reconstruction.
    """
    from .grounding import digest
    at = world.step if at is None else at
    result, seen = [], set()
    roots = getattr(world, 'active_roots', {})
    for key, trace in world.traces.items():
        if trace.step > at:
            continue
        rows = [row for row in interpretations(trace.interpretation) if row.get('approximate')]
        if not rows:
            continue
        claim = world.claims.get(key)
        node = claim[0] if claim else roots.get(trace.input_id, {}).get('root')
        if node is None:
            continue
        for row in rows:
            identity = (trace.input_id, row['source'], row.get('target'), row['basis'])
            if identity in seen:
                continue
            seen.add(identity)
            prefix = {'action': 'unknown_action:', 'property': 'unknown_property:'}.get(
                row.get('category'), 'lexical_interpretation:')
            reason = prefix + row['source']
            result.append({'step': trace.step, 'input': trace.input_id, 'text': trace.text,
                'reason': reason, 'detail': {'meaning': encode(node), 'surface': row['source'],
                    'lexical_interpretation': row, 'source_trace': key,
                    'target': digest(['lexical_interpretation', *identity])}})
    return result


def reference_selections(world, surface, rows):
    """Record lexical access to a finite, already selected entity domain."""
    if not isinstance(surface, str):
        return
    labels = {}
    for ref, _, _ in rows:
        entity = world.entities.get(ref)
        if entity is None:
            continue
        for label in {entity.label, entity.kind, *(kind.name for kind in world.type_paths(ref))}:
            labels.setdefault(label, []).append(encode(ref))
    candidates = rank_labels(surface, labels, plurals=world.seed.get('plurals'))
    if not candidates:
        return
    for candidate in candidates:
        if candidates[0]['score'] - candidate['score'] > MIN_MARGIN:
            break
        record_selection(world, {**candidate, 'candidate_references': labels[candidate['target']]})


def owned_descriptor(world, surface, expected='entity'):
    """Retrieve the complete source-owned operand behind an explicit head.

    Reusing a genitive's head must not discard its owner. This is reference
    construction only: the selected source predicate and its enclosing scope
    still determine whether a subsequent query has support.
    """
    from .concepts import concept_reference_current
    from .situations import active_description_view, occurrence_guards_at
    from .world import Gap
    horizon = getattr(world, 'active_reference_horizon', world.step + 1)
    candidates = {}
    def operands(value, path=()):
        if isinstance(value, Atom):
            fields = dict(value.roles)
            role = world.seed['relations'].get(value.predicate, {}).get('reference_projection')
            ref = fields.get(role)
            if isinstance(ref, Ref) and ref.sort == 'kind':
                yield value, ref, (*path, role)
            for key, child in value.roles:
                yield from operands(child, (*path, key))
        elif isinstance(value, Form):
            for index, child in enumerate(value.args):
                yield from operands(child, (*path, index))
            yield from operands(value.domain, (*path, 'domain'))
    for identifier, record in getattr(world, 'active_roots', {}).items():
        trace = world.traces.get(record.get('trace'))
        if trace is None or trace.step >= horizon or record.get('occurrence'):
            continue
        view = active_description_view(world, identifier, record)
        if view is None:
            continue
        for parent, ref, path in operands(view[0], view[1]):
            lexical = rank_labels(surface, [ref.name], plurals=world.seed.get('plurals'), limit=1)
            if not lexical or world.compatibility(parent, expected) is False:
                continue
            if not all(concept_reference_current(world, decision)
                       for decision in occurrence_guards_at(world, identifier, record, path)):
                continue
            candidates[parent] = (record['trace'], lexical[0])
    if not candidates:
        return None
    best = max(row[1]['score'] for row in candidates.values())
    candidates = {node: row for node, row in candidates.items() if best - row[1]['score'] <= MIN_MARGIN}
    if len(candidates) != 1:
        raise Gap('owned_descriptor_reference_ambiguous', {'resolution_status': 'ambiguous',
            'surface': surface, 'candidates': [encode(node) for node in candidates]})
    node, (trace, lexical) = next(iter(candidates.items()))
    world.interpretation_refs.append('concept_reference:' + trace)
    record_selection(world, lexical)
    return node


def select_form(world, surface, *, category='kind', record=True, at=None):
    rows = rank_forms(world, surface, category=category, at=at)
    if not rows or rows[0]['score'] < MIN_SCORE:
        return None
    if len(rows) > 1 and rows[0]['score'] - rows[1]['score'] < MIN_MARGIN:
        # Synonymous forms of one complete native meaning are one candidate.
        # Carrier equality alone must never erase a learned composition.
        def identity(target):
            if category == 'property':
                return world.seed['properties'][target]
            if category == 'action':
                return (world.forms.get(target, ('owned_open_action', target)), world.seed.get('predicate_expressions', {}).get(target),
                        target in world.seed.get('completed_forms', ()))
            return target
        equivalent = all(identity(row['target']) == identity(rows[0]['target'])
                         for row in rows[1:] if rows[0]['score'] - row['score'] < MIN_MARGIN)
        if not equivalent:
            if record:
                record_selection(world, {'source': _text(surface), 'target': None,
                    'basis': 'competing_forms', 'approximate': True,
                    'selection': 'unresolved', 'category': category,
                    'candidates': rows})
            return None
    row = {**rows[0], 'category': category, 'candidates': rows}
    if record:
        record_selection(world, row)
    return row


def rewrite_meaning(world, node, *, at=None, inventory=None):
    """Interpret only lexical kind handles; entity IDs and binders stay intact."""
    strong, weak = _inventory(world, at) if inventory is None else inventory
    memo = {}
    decisions = []

    def reference(ref):
        if ref.sort != 'kind' or ref.name in strong:
            return ref
        if ref not in memo:
            rows = rank_labels(ref.name, strong | weak,
                               plurals=world.seed.get('plurals'), limit=32)
            for row in rows:
                if row['target'] in weak:
                    row['score'] = .72 if row['target'] == ref.name else row['score'] * .95
            rows.sort(key=lambda row: (-row['score'], row['target']))
            selected = (rows[0] if rows and rows[0]['score'] >= MIN_SCORE
                        and (len(rows) == 1 or rows[0]['score'] - rows[1]['score'] >= MIN_MARGIN)
                        else None)
            memo[ref] = Ref(selected['target'], ref.sort) if selected else ref
            if selected and memo[ref] != ref:
                decisions.append(selected)
        return memo[ref]

    def walk(value):
        if isinstance(value, Ref):
            return reference(value)
        if isinstance(value, Atom):
            # These fields are descriptions of lexical/source forms. Their
            # literal identity is itself the data under discussion.
            if value.predicate == 'unresolved_nominal':
                from .nominals import pending_compatibility
                if pending_compatibility(value, 'entity') is None:
                    fields = dict(value.roles)
                    decisions.append({'source': fields['surface'], 'target': fields['identity'].name,
                        'basis': 'owned_nominal_identity', 'approximate': True,
                        'category': 'kind', 'head_obligation': encode(fields['head'])})
                    return reference(fields['identity'])
                return value
            if value.predicate in {'definition', 'designation'}:
                return value
            fields = {role: walk(child) for role, child in value.roles}
            if value.predicate == 'unresolved_action' and isinstance(fields.get('surface'), str):
                lexical = select_form(world, fields['surface'], category='action', record=False, at=at)
                if (lexical is not None and lexical['target'] not in world.forms
                        and lexical['target'] != fields['surface']):
                    fields['surface'] = lexical['target']
                    decisions.append({key: item for key, item in lexical.items() if key != 'candidates'})
            return atom(value.predicate, **fields)
        if isinstance(value, Form):
            return Form(value.op, tuple(walk(child) for child in value.args), value.var, walk(value.domain))
        return value

    return walk(node), decisions


def interpreted_rows(world, rows, at=None):
    """Add revisable views of retained forms without replacing their owners."""
    inventory = _inventory(world, at)
    for row in rows:
        yield row
        node, decisions = rewrite_meaning(world, row[0], at=at, inventory=inventory)
        if not decisions or node == row[0]:
            continue
        dependencies = list(row[1])
        for decision in decisions:
            target = Ref(decision['target'], 'kind')
            for step, claim, trace in world.assertions:
                if (step <= (world.step if at is None else at)
                        and isinstance(claim, Atom) and claim.predicate == 'isa'
                        and dict(claim.roles).get('subject') == target and trace not in dependencies):
                    dependencies.append(trace)
            if target.name in world.seed['kinds']:
                dependencies.extend(key for key in world.traces
                                    if key.startswith('seed:isa:' + target.name + ':')
                                    and key not in dependencies)
        ownership = dict(row[3]) if len(row) == 4 else {}
        ownership['lexical_reconciliation'] = decisions
        yield node, tuple(dependencies), 'source_lexical_interpretation', ownership


def owned_nominal_rows(world, at=None):
    """Expose a retained operand's whole identity through the native view.

    Existing occurrence guards and situation construction own force, scope
    and dependencies. Only the full pending nominal is addressed here; its
    head/modifiers are never promoted to taxonomy or independent witnesses.
    """
    from .grounding import atoms, constraints
    from .reasoning import free_vars
    from .situations import active_constituents, active_situation_rows
    at = world.step if at is None else at
    if not getattr(world, 'active_reading', False):
        return
    inventory = _inventory(world, at)
    for identifier, record in getattr(world, 'active_roots', {}).items():
        for address, part, dependencies, _, scope in active_constituents(world, identifier, record, at=at):
            selected, decisions = rewrite_meaning(world, part, at=at, inventory=inventory)
            if not any(row['basis'] == 'owned_nominal_identity' for row in decisions):
                continue
            if (free_vars(selected) or not constraints(world, selected)
                    or any(term.predicate.startswith('unresolved_') for term in atoms(selected))):
                continue
            ownership = {'source': identifier, 'source_trace': record['trace'],
                         'address': list(address), 'preferred': True,
                         'lexical_reconciliation': decisions}
            if scope is not None:
                selected = atom('described_part', content=selected, context=scope[1])
            yield selected, dependencies, 'owned_nominal_identity', ownership
            if scope is None:
                for node, deps, rule, path, _ in active_situation_rows(
                        world, identifier, record, selected, address, dependencies,
                        at, preferred=True, include_atomic=True):
                    yield node, deps, rule, {**ownership, 'address': list(path)}


def annotate_answer(answer, literal, selected, decisions):
    previous = answer.get('lexical_interpretation', {})
    if not isinstance(previous, dict):
        previous = {'query': previous} if isinstance(previous, list) else {}
    decisions = list(previous.get('query', ())) + [row for row in decisions
                  if row not in previous.get('query', ())]
    source = list(previous.get('source', ()))
    for row in answer.get('projection', {}).values():
        for item in row.get('ownership', {}).get('lexical_reconciliation', ()):
            if item not in source:
                source.append(item)
        observation = row.get('observation', {}).get('receipt', {})
        inherited = observation.get('lexical_interpretation', {})
        if isinstance(inherited, dict):
            for item in (*inherited.get('query', ()), *inherited.get('source', ())):
                if item not in source:
                    source.append(item)
    for trace in answer.get('trace', {}).values():
        for item in interpretations(trace.get('interpretation', ())):
            if item not in source:
                source.append(item)
    if not decisions and not source:
        return answer
    approximate = previous.get('conditional_on_interpretation', False) or any(
        row.get('approximate') for row in (*decisions, *source))
    answer['lexical_interpretation'] = {
        'kind': 'graded_lexical_reconciliation',
        'literal_query': previous.get('literal_query', encode(literal)),
        'selected_query': previous.get('selected_query', encode(selected)),
        'query': decisions, 'source': source,
        'conditional_on_interpretation': approximate}
    if approximate:
        answer.setdefault('derivation_complete', answer.get('native_complete', answer.get('complete', False)))
        answer.setdefault('premise_derivation_valid', answer.get('proof_verified', False))
        answer.update(complete=False, native_complete=False, proof_verified=False, interpretation_dependent=True)
        if isinstance(answer.get('cognition'), dict):
            receipt = dict(answer['cognition'])
            if receipt.get('state') in {'known', 'competent', 'sensed'}:
                receipt['state'] = 'partial'
            receipt.update(search_complete=False, interpretation_dependent=True)
            if 'decisive' in receipt:
                receipt['decisive'] = False
            if 'can_supply_partial_answer' in receipt and answer.get('status') in {'supported', 'conflict'}:
                receipt['can_supply_partial_answer'] = True
            receipt['lexical_interpretation'] = answer['lexical_interpretation']
            answer['cognition'] = receipt
    return answer
