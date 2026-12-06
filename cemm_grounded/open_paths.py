"""Source-bounded possible movement. A candidate can interrupt persistence without writing a value."""
from .model import Atom, Ref, Var, decode, encode
from .transitions import actual_instance, possible_changes, role_shape


def source_compatibility(world, value, expected, at, graph):
    """Check asserted types and prior role evidence as of this source."""
    from .relational import kind_evidence
    status,_ = kind_evidence(world,value,expected,at,graph=graph)
    if status is not None or value not in world.entities:
        return status
    contextual = {kind_evidence(world,Ref(kind,'kind'),expected,at,graph=graph)[0]
                  for kind, receipts in world.entities[value].role_types.items()
                  if any(world.traces[tr].step <= at for tr in receipts)}
    if False in contextual:
        return False
    return True if True in contextual else None


def place_operand(world, tokens, role, at, graph):
    from .language import ARTICLE, FUNCTION_WORDS
    article = tokens[0].casefold() in ARTICLE
    names = tokens[1:] if article else tokens
    if not 1 <= len(names) <= 5 or any(w.casefold() in FUNCTION_WORDS
            or not w.replace('-','').isalpha() for w in names):
        return None
    label = ' '.join(w.casefold() for w in names)
    matches = [r for r,e in world.entities.items() if label in {e.label.casefold(),e.kind.casefold()}
               and actual_instance(world,r,at)]
    category = Ref(label,'kind')
    if not (matches or article or names[0][0].isupper()
            or source_compatibility(world,category,'entity',at,graph) is True):
        return None
    options = [(v,source_compatibility(world,v,'place',at,graph)) for v in matches or [category]]
    viable = [(v,s) for v,s in options if s is not False]
    if not viable:
        return None
    if len(viable)==1 and viable[0][1] is True:
        return viable[0][0]
    return Var('@path:'+role,'entity')


def possible_path(world, gap):
    from .language import ARTICLE, Grounder
    if not world.chronological:
        return None
    choices = [r for r in gap['detail'].get('open_interactions', ()) if r['preferred']]
    if len(choices) != 1:
        return None
    row = choices[0]
    surface = row['surface']
    source = gap['text']
    trace = world.traces.get(row.get('trace'))
    if (surface in world.forms or not row['marked_arguments'] or source.endswith('?') or not trace
            or trace.rule != 'candidate_frame' or (trace.text,trace.step,trace.input_id)!=(source,gap['step'],gap['input'])
            or source[slice(*row['predicate_span'])].casefold()!=surface
            or source[slice(*row['subject_span'])]!=row['subject_text']
            or source[:row['subject_span'][0]].strip()
            or source[row['subject_span'][1]:row['predicate_span'][0]].strip()):
        return None
    content=decode(row['meaning'])
    if not isinstance(content,Atom) or content.predicate!='unresolved_action' or dict(content.roles).get('surface')!=surface:
        return None
    subject = dict(content.roles).get('subject')
    at=gap['step']-1
    if not actual_instance(world, subject, at):
        return None
    graph=world.kind_edges(at)
    words=row['subject_text'].casefold().split()
    label=' '.join(words[1:] if words and words[0] in ARTICLE else words)
    entity=world.entities[subject]
    if label not in {entity.label.casefold(),entity.kind.casefold()} and Ref(label,'kind') not in world.type_paths(subject,at,graph):
        return None
    reader = Grounder(world)
    tail = [t for t in reader.tokens(source) if t.start >= row['predicate_span'][1]]
    for frame, spec in world.seed['frames'].items():
        if not spec.get('path_roles') or source_compatibility(world,subject,spec['roles']['subject'],at,graph) is False:
            continue
        # All source operands must belong to this reading. An intervening
        # direct object can make movement of the actor an unsound interpretation.
        covered = set()
        roles = {'subject': subject}
        modifiers = []
        for modifier in row.get('modifiers', ()):
            text=source[slice(*modifier['span'])]
            if text!=modifier['text']:
                return None
            matches=[(role,adjunct['adverbials'][text.casefold()])
                     for role,adjunct in spec.get('adjuncts',{}).items()
                     if text.casefold() in adjunct.get('adverbials',{})]
            if len(matches)!=1 or matches[0][0] in roles or matches[0][0] not in modifier['possible_roles']:
                break
            role,value=matches[0]
            roles[role]=decode(value)
            covered.add(tuple(modifier['span']))
            modifiers.append({'role':role,'span':modifier['span'],'value':value})
        if len(modifiers)!=len(row.get('modifiers',())):
            continue
        arguments = []
        for part in row['marked_arguments']:
            start, end = part['span']
            tokens = [t for t in tail if start <= t.start and t.end <= end]
            markers = [t for t in tail if t.end <= start]
            role_names = [r for r in spec['path_roles']
                          if part['marker'] in spec.get('adjuncts', {}).get(r, {}).get('markers', ())]
            if (len(role_names) != 1 or role_names[0] in roles or not markers or not tokens
                    or markers[-1].casefold() != part['marker'] or source[start:end] != part['text']):
                break
            role = role_names[0]
            operand=place_operand(world,tokens,role,at,graph)
            if operand is None:
                break
            # A novel noun only leaves this role open. It never acquires a
            # place type or a local identity from the preposition.
            roles[role] = operand
            arguments.append({'role':role, 'span':part['span'], 'marker':part['marker'],
                              'operand':encode(roles[role])})
            covered.update((t.start,t.end) for t in (markers[-1], *tokens))
        else:
            if (len(covered) == len(tail) and all((t.start,t.end) in covered for t in tail)
                    and role_shape(spec,roles) and (subject,'location') in possible_changes(spec,roles)):
                return {'subject':encode(subject), 'dimension':'location', 'frame':frame,
                        'arguments':arguments, 'modifiers':modifiers, 'trace':row['trace']}
    return None


def checked_address(world, gap):
    """Validate a no-write boundary against its native contract and source receipt."""
    from .world import Gap
    receipt = gap['detail'].get('possible_location_change')
    if possible_path(world,gap) != receipt:
        raise Gap('invalid_open_path_receipt')
    return (decode(receipt['subject']), 'location') if receipt else None


def last_known_locations(world, query, at):
    if not isinstance(query,Atom) or query.predicate != 'in':
        return []
    roles = dict(query.roles)
    subject = roles.get('subject')
    if not isinstance(roles.get('object'),Var) or not actual_instance(world,subject,at):
        return []
    if world.values(subject,'location',at):
        return []
    previous = [r for r in world.history.get((subject,'location'), ()) if r[0] <= at]
    if not previous:
        return []
    latest = max((step,world.traces[tr].phase) for step,_,tr in previous)
    barriers = [(step,tr) for step,tr in world.invalidations.get((subject,'location'), ())
                if latest < (step,world.traces[tr].phase) and step <= at]
    if not barriers or world.traces[barriers[0][1]].rule != 'candidate_frame':
        return []
    boundary,cause = barriers[0]
    return [{'subject':encode(subject), 'value':encode(value), 'step':step, 'uncertain_since':boundary,
             'trace':world.explain_trace([tr,cause])}
            for step,value,tr in previous if (step,world.traces[tr].phase)==latest]
