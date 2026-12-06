"""Resolve a pointed description against source-owned participants and situations."""
from .model import Atom, Form, Ref, atom, encode
from .situations import discourse_antecedents


def grounded_kind(world, name, at):
    return name in world.seed['kinds'] or any(
        parent.name in world.seed['kinds'] for parent in world.type_paths(Ref(name, 'kind'), at))


def candidates(world, source_step, description, at):
    """Use the original discourse, even when the description is explained later."""
    target = Ref(description, 'kind')
    choices = {}
    graph = world.kind_edges(at)
    for source, node, situation, category in discourse_antecedents(world, source_step):
        referents = []
        if category:
            referents.append((situation, Ref(category, 'kind')))
        if situation is not None and situation.sort == 'event':
            referents.append((situation, Ref('event','kind')))
        for _, ref in node.roles:
            if isinstance(ref, Ref) and ref in world.entities and not world.entities[ref].provisional:
                referents.append((ref, ref))
        for ref, kind in referents:
            paths = world.type_paths(kind, at, graph)
            if kind != target and target not in paths:
                continue
            type_evidence = [t for t in paths.get(target, ()) if world.traces[t].step]
            choices.setdefault(ref, (source, *type_evidence))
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


def retained(world, at=None):
    """Resolve pending names using subsequent evidence about the original use."""
    at = world.step if at is None else at
    explanations = {}
    pending = []
    for step, node, tr in world.assertions:
        if step > at or not isinstance(node, Atom):
            continue
        if node.predicate == 'pointed_name':
            pending.append((step, dict(node.roles), tr))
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
        choices = candidates(world, step-1, description, at)
        selections = {r['referent'] for r,_ in replies if 'referent' in r and
                      r['referent'] in choices and
                      world.traces[choices[r['referent']][0]].input_id == r['antecedent']}
        match = next(iter(selections)) if len(selections) == 1 else None
        if match is not None:
            deps.extend(t for r,t in replies if r.get('referent') == match)
        elif len(choices) == 1 and not selections:
            match = next(iter(choices))
        if match is not None and len(glosses) <= 1:
            args = {k:v for k,v in roles.items() if k != 'descriptor'}
            yield (atom('designation', subject=match, **args), tuple(deps)+choices[match],
                   'resolved_demonstrative'), None
            continue
        reason = 'demonstrative_reference_unresolved' if grounded_kind(world,description,at) else 'unknown_reference_descriptor'
        options = []
        for ref, (origin,*_) in choices.items():
            term = world.claims[origin][0]
            options.append({'label':reference_label(world,ref,origin,term),'referent':encode(ref), 'meaning':encode(term),
                            'source':world.traces[origin].text, 'antecedent':world.traces[origin].input_id})
        detail = {'descriptor':description,'candidates':options,'label':roles['label']}
        yield None, {'step':step,'input':source.input_id,'text':source.text,'reason':reason,'detail':detail}
