"""Resolve a pointed description against source-owned participants and situations."""
from .model import Atom, Form, Ref, atom, decode, encode
from .situations import discourse_antecedents, situated_antecedent_step, situation_evidence, source_evidence


def grounded_kind(world, name, at):
    return name in world.seed['kinds'] or any(
        parent.name in world.seed['kinds'] for parent in world.type_paths(Ref(name, 'kind'), at))


def candidates(world, source_step, description, at):
    """Use the original discourse, even when the description is explained later."""
    source_step = situated_antecedent_step(world, source_step)
    target = Ref(description, 'kind') if description is not None else None
    choices = {}
    graph = world.kind_edges(at)
    for _, node, situation, category, support in discourse_antecedents(world, source_step, at=at):
        referents = []
        if category:
            referents.append((situation, Ref(category, 'kind')))
        if situation is not None and situation.sort == 'event':
            referents.append((situation, Ref('event','kind')))
        for _, ref in node.roles:
            if isinstance(ref, Ref) and ref in world.entities and not world.entities[ref].provisional:
                referents.append((ref, ref))
        for ref, kind in referents:
            if target is None:
                choices.setdefault(ref, support)
                continue
            paths = world.type_paths(kind, at, graph)
            if kind != target and target not in paths:
                continue
            type_evidence = [t for t in paths.get(target, ()) if world.traces[t].step]
            choices.setdefault(ref, tuple(dict.fromkeys((*support, *type_evidence))))
    return choices


def reference_label(world, ref, origin, term):
    if ref in world.entities:
        entity = world.entities[ref]
        return entity.display or entity.label
    trace = world.traces[origin]
    events = world.decoding_records.get(trace.input_id, {}).get('events', ())
    for stage in ('clause', 'predicate', 'binding'):
        for event in events:
            if (event['stage'] == stage and event.get('span_origin') == 'exact'
                    and event.get('value') == encode(term)
                    and any(m['claim'] == origin and not m['path'] for m in event.get('source_membership', ()))):
                start, end = event['span']
                return trace.text[start:end]
    if isinstance(term,Form) and term.op=='generic':
        term = term.args[0]
    if not isinstance(term,Atom):
        return trace.text
    roles = [role.replace('_',' ')+' '+v.name for role,v in term.roles if isinstance(v,Ref)]
    return term.predicate.replace('_',' ')+' ('+', '.join(roles)+')'


def partial_antecedents(world, step, description, at):
    step = situated_antecedent_step(world, step)
    gaps = [g for g in world.gaps if g['step'] == step and g['reason'] != 'unknown_effect_outcome']
    if not gaps:
        return
    open_spans = list(dict.fromkeys(g['detail'].get('surface') or g['text'] for g in gaps))
    fragments = []
    for trace, node, ref, category, _ in discourse_antecedents(world, step, include_partial=True):
        if ref and category:
            fragments.append({'meaning':encode(node), 'referent':encode(ref), 'trace':trace, 'unintegrated':open_spans})
    if not fragments:
        fragments = [g['detail']['partial_frame'] for g in gaps if 'partial_frame' in g['detail']]
    # A pointed unknown name may refer to an open interaction. Its lexical
    # boundary supplies neither a situation category nor a selectable witness.
    if description is None:
        from .acquisition import interaction_priorities
        for gap in gaps:
            if gap['detail'].get('open_interactions'):
                for interaction in interaction_priorities(world, gap, at):
                    yield interaction, interaction.get('corroboration', [])
    for fragment in fragments:
        category = world.seed['situation_categories'].get(fragment['meaning']['predicate'])
        if not category:
            continue
        kind = Ref(category, 'kind')
        target = Ref(description, 'kind') if description else None
        paths = world.type_paths(kind, at)
        if target is None or target == kind or target in paths:
            yield fragment, [t for t in paths.get(target, ()) if world.traces[t].step]


def valid_contract(node):
    roles = dict(node.roles)
    def kind(value):
        return isinstance(value, Ref) and value.sort == 'kind' and bool(value.name)
    if node.predicate == 'pointed_name':
        return (set(roles) <= {'descriptor','label','frequency','usage'} and kind(roles.get('descriptor'))
                and isinstance(roles.get('label'),str) and bool(roles['label'])
                and all(isinstance(roles[k],str) for k in ('frequency','usage') if k in roles))
    if not isinstance(roles.get('source'),str):
        return False
    if set(roles) == {'source','meaning'}:
        return kind(roles['meaning'])
    return (set(roles) == {'source','referent','antecedent'} and isinstance(roles['antecedent'],str)
            and isinstance(roles['referent'],Ref) and roles['referent'].sort in {'situation','event','entity'})


def retained(world, at=None, *, label=None):
    """Resolve pending names using subsequent evidence about the original use."""
    at = world.step if at is None else at
    explanations = {}
    pending = []
    for step, node, tr in world.assertions:
        if step > at or not isinstance(node, Atom):
            continue
        if node.predicate == 'pointed_name':
            roles = dict(node.roles)
            if label is None or roles['label'].casefold() == label.casefold():
                pending.append((step, roles, tr))
        elif node.predicate == 'reference_explanation':
            roles = dict(node.roles)
            explanations.setdefault(roles['source'], []).append((roles,tr))
    for step, roles, tr in pending:
        source = world.traces[tr]
        description = roles['descriptor'].name
        deps = [tr]
        replies = explanations.get(source.input_id, [])
        glosses = {r['meaning'] for r,_ in replies if 'meaning' in r}
        if len(glosses) == 1:
            description = next(iter(glosses)).name
            deps.extend(t for r,t in replies if 'meaning' in r)
        known = grounded_kind(world, description, at)
        choices = candidates(world, step-1, description if known else None, at)
        selections = {r['referent'] for r,_ in replies if 'referent' in r and
                      r['referent'] in choices and
                      world.traces[choices[r['referent']][0]].input_id == r['antecedent']}
        match = next(iter(selections)) if len(selections) == 1 else None
        if match is not None:
            deps.extend(t for r,t in replies if r.get('referent') == match)
        elif known and len(choices) == 1 and not selections:
            match = next(iter(choices))
        if match is not None and len(glosses) <= 1:
            args = {k:v for k,v in roles.items() if k != 'descriptor'}
            yield (atom('designation', subject=match, **args), tuple(deps)+choices[match],
                   'resolved_demonstrative'), None
            continue
        reason = 'demonstrative_reference_unresolved' if known else 'unknown_reference_descriptor'
        options = []
        for ref, origins in choices.items():
            origin = origins[0]
            term, _ = source_evidence(world, origin, at)
            options.append({'label':reference_label(world,ref,origin,term),'referent':encode(ref), 'meaning':encode(term),
                            'source':world.traces[origin].text, 'antecedent':world.traces[origin].input_id,
                            'evidence':[*deps, *origins]})
        detail = {'descriptor':description,'candidates':options,'label':roles['label']}
        fragments = [{**fragment, 'evidence':[fragment['trace'], *deps, *type_evidence]}
                     for fragment, type_evidence in partial_antecedents(world, step-1, description if known else None, at)]
        if fragments:
            detail['partial_frames'] = fragments
        detail.update((k, roles[k]) for k in ('frequency','usage') if k in roles)
        yield None, {'step':step,'input':source.input_id,'text':source.text,'reason':reason,'detail':detail}


def naming_readings(world, label, at):
    """Yield source-backed names and open reference choices with their own evidence."""
    readings = []
    denied = set()
    for step, node, tr in world.assertions:
        if step > at:
            continue
        negative = isinstance(node, Form) and node.op == 'not'
        name = node.args[0] if negative else node
        if not isinstance(name, Atom) or name.predicate != 'designation':
            continue
        roles = dict(name.roles)
        if (set(roles) != {'subject', 'label'} or not isinstance(roles['label'], str)
                or roles['label'].casefold() != label.casefold() or not isinstance(roles['subject'], Ref)):
            continue
        if negative:
            denied.add(roles['subject'])
        else:
            readings.append((name, (tr,), 'named', None))
    for resolved, gap in retained(world, at, label=label):
        if resolved:
            name, deps, _ = resolved
            if set(dict(name.roles)) == {'subject', 'label'}:
                readings.append((name, deps, 'named', None))
        else:
            detail = gap['detail']
            if 'usage' in detail or 'frequency' in detail:
                continue
            for choice in detail['candidates']:
                name = atom('designation', subject=decode(choice['referent']), label=detail['label'])
                readings.append((name, choice['evidence'], 'open', None))
            for fragment in detail.get('partial_frames', ()):
                ref = decode(fragment['referent']) if 'referent' in fragment else Ref(fragment['trace'], 'situation')
                name = atom('designation', subject=ref, label=detail['label'])
                readings.append((name, fragment['evidence'], 'partial', fragment))
    for name, deps, status, fragment in readings:
        yield name, deps, 'disputed' if dict(name.roles)['subject'] in denied else status, fragment


def definition_candidates(world, label, at, subject=None):
    """Describe what a name might mean from each relevant use in the journal."""
    from .transitions import frame_projections
    readings = {}
    attested = set()
    for name, deps, status, fragment in naming_readings(world, label, at):
        ref = dict(name.roles)['subject']
        if status == 'disputed' or isinstance(subject, Ref) and ref != subject:
            continue
        source = (decode(fragment['meaning']), (fragment['trace'],)) if fragment else situation_evidence(world, ref, at+1)
        if source is None:
            continue
        content, support = source
        if isinstance(content, Form) and content.op == 'generic':
            content = content.args[0]
        options = [(part, 'frame_projection') for part in frame_projections(world.seed, content)]
        if fragment:
            options.insert(0, (content, 'open_interaction' if 'predicate_span' in fragment else 'partial_frame'))
        elif status == 'open':
            options.insert(0, (content, 'open_reference'))
        else:
            attested.add(content)
        for meaning, basis in options:
            row = readings.setdefault((ref, meaning), {
                'status':'candidate', 'meaning':encode(meaning), 'referent':encode(ref),
                'basis':basis, 'evidence':[]})
            if fragment:
                row['unintegrated'] = fragment['unintegrated']
                if 'subject_text' in fragment:
                    row['subject_text'] = fragment['subject_text']
                if 'lexical_evidence' in fragment:
                    row['lexical_evidence'] = fragment['lexical_evidence']
                if 'predicate_span' in fragment:
                    for key in ('predicate_span','subject_span','marked_arguments','modifiers','boundary_evidence','preferred'):
                        row[key] = fragment[key]
            for trace in (*support, *deps):
                if trace not in row['evidence']:
                    row['evidence'].append(trace)
    return [row for (_, meaning), row in readings.items() if meaning not in attested]
