"""English operands for counted collections in an ordered episode."""
from urllib.parse import unquote

from .model import Atom, Form, Number, Ref, Var, atom
from .world import Gap


def named_collections(world):
    """Item names supplied by observations and by still-unmeasured relations."""
    from .collections import observation
    from .measurements import operands
    names = {(ref, unquote(slot[6:])) for ref, slot in world.history if slot.startswith('count/')}
    for _, claim, _ in world.assertions:
        stock = observation(claim)
        if stock is not None:
            names.add((stock[0], unquote(stock[1][6:])))
        if not isinstance(claim, Atom) or claim.predicate != 'measure_constraint':
            continue
        parts = operands(world, claim)
        if parts is not None:
            for term in (parts[0], parts[2]):
                if isinstance(term, Atom) and term.predicate == 'cardinality_of':
                    roles = dict(term.roles)
                    names.add((roles['subject'], roles['item'].name))
    return names


def item_ref(g, owner, words):
    named = named_collections(g.w)
    known = {name for ref, name in named if ref == owner}
    if not words or words == ['the', 'rest']:
        if len(known) != 1:
            raise Gap('counted_collection_unresolved', {'candidates': sorted(known)})
        return Ref(next(iter(known)), 'kind')
    operators = g.w.seed.get('semantic_operators', {})
    if any(w in {'and','or','if','when','then','but','not','each','every','per'}
           or set(operators.get(w, ())) & {'greater','less','reference','increase'} for w in words):
        raise Gap('counted_item_scope_unresolved')
    if len(words) == 1 and words[0] in g.w.seed.get('quantity_surfaces', {}):
        raise Gap('quantity_bearer_dimension_unresolved')
    name = g.kind(words)
    if name not in known:
        # A transfer uses the same item kind at both ends, including "1 apple"
        # at one end and "2 apples" at the other.
        known.update(label for _, label in named)
    from .lexical_reconciliation import rank_labels, record_selection, MIN_MARGIN
    candidates=rank_labels(name,known,plurals=g.w.seed.get('plurals'))
    if candidates and (len(candidates)==1 or candidates[0]['score']-candidates[1]['score']>=MIN_MARGIN):
        selected={**candidates[0],'category':'counted_item','candidates':candidates}
        record_selection(g.w,selected)
        name=selected['target']
    return Ref(name, 'kind')


def participant(g, words, text, *, query=False):
    if (len(words) == 1 and (words[0][:1].isupper() or words[0].lower() in
            {'he','she','him','her','i','you','it','they'}) or
            len(words) == 2 and words[0].lower() == 'the' and words[1].isalpha()):
        return g.np(words, text, query=query, subject=True)
    raise Gap('collection_participant_unresolved')


def compare_counts(g, words, text, aux):
    low = [w.lower() for w in words]
    tail = low[aux+1:]
    operators = g.w.seed.get('semantic_operators', {})
    direction = operators.get(low[2], ())
    markers = [i for i,w in enumerate(tail) if 'reference' in operators.get(w, ())]
    if ('greater' in direction or 'less' in direction) and len(markers) == 1:
        cut = markers[0]
        if cut < 2 or tail[cut-1] != 'have' or not tail[cut+1:]:
            return None
        lhs = participant(g, words[aux+1:aux+cut], text, query=True)
        rhs = participant(g, words[aux+cut+2:], text, query=True)
        item = item_ref(g, lhs, low[3:aux])
        if 'less' in direction:
            lhs, rhs = rhs, lhs
        operation = 'sub'
    elif 'and' in tail and tail[-2:] == ['have','together']:
        cut = tail.index('and')
        lhs = participant(g, words[aux+1:aux+1+cut], text, query=True)
        rhs = participant(g, words[aux+2+cut:-2], text, query=True)
        item = item_ref(g, lhs, low[2:aux])
        operation = 'add'
    else:
        return None
    if lhs == rhs:
        raise Gap('collection_comparison_requires_distinct_owners')
    return atom('collection_calculation', left=lhs, right=rhs, item=item,
                operation=Ref(operation, 'operation'), count=Var('count', 'number'))


def count_question(g, words, text):
    low = [w.lower() for w in words]
    if low[:2] != ['how','many']:
        return None
    aux = next((i for i in range(2, len(low)) if low[i] in {'do','does','did'}), None)
    if aux is None:
        return None
    compared = compare_counts(g, words, text, aux)
    if compared is not None:
        return compared
    tail = low[aux+1:]
    if len(tail) == 3 and tail[0] == 'each' and tail[2] in {'get','receive'}:
        group = g.singular(tail[1])
        candidates = [(r['source'], r['group'], r['item']) for e in g.w.events
                      if e.meaning.predicate in {'count_share', 'count_share_all'} for r in [dict(e.meaning.roles)]
                      if g.singular(r['group'].name) == group and
                      r['item'] == item_ref(g, r['source'], low[2:aux])]
        if len(candidates) != 1:
            raise Gap('share_reference_unresolved', {'candidates': len(candidates)})
        source, group_kind, item = candidates.pop()
        return atom('equal_portion', source=source, group=group_kind, item=item,
                    count=Var('count','number'))
    end = len(low)
    while end > aux and low[end-1] in {'now','left'}:
        end -= 1
    if end > aux+2 and low[end-1] == 'have':
        owner = g.np(words[aux+1:end-1], text, query=True)
        return atom('count', subject=owner, object=item_ref(g, owner, low[2:aux]),
                    count=Var('count','number'))
    return None


def collection_clause(g, words, text, *, implied_item=None):
    low = [w.lower() for w in words]
    verbs = g.w.seed.get('collection_verbs', {})
    cut = next((i for i in (1, 2) if i < len(low) and low[i] in verbs), None)
    if cut is None:
        return None
    mode = verbs[low[cut]]
    tail = words[cut+1:]
    tokens = low[cut+1:]
    if not tokens or not (any(g.number(w) is not None or w == 'some' for w in tokens) or
                          mode == 'share' and 'rest' in tokens):
        return None
    if cut == 2 and low[0] != 'the':
        return None
    owner = participant(g, words[:cut], text)
    def item(noun):
        if (not noun or noun == ['the','rest']) and implied_item is not None:
            return implied_item
        return item_ref(g, owner, noun)

    roles = {}
    if mode == 'share':
        split = next((i for i, w in enumerate(tokens) if w in {'among','between'}), None)
        if split is None:
            raise Gap('share_recipients_unresolved')
        lot = tokens[:split]
        group = tokens[split+1:]
        equal = 'equally' in lot or 'evenly' in lot or group[-1:] in (['equally'], ['evenly'])
        lot = [w for w in lot if w not in {'equally','evenly'}]
        if group[-1:] in (['equally'], ['evenly']):
            group = group[:-1]
        if len(group) == 3 and group[1] == 'equal':
            equal = True
            group = [group[0], group[2]]
        if not equal:
            raise Gap('equal_shares_unspecified')
        if len(group) != 2 or g.number(group[0]) is None or not group[1].isalpha():
            raise Gap('share_group_size_unresolved')
        roles.update(source=owner, members=Number(g.number(group[0])), group=Ref(g.kind(group[1:]), 'kind'))
        if lot in (['the','rest'], ['the','remainder']):
            roles['item'] = item([])
        elif lot and g.number(lot[0]) is not None and len(lot)>1:
            roles.update(quantity=Number(g.number(lot[0])), item=item_ref(g, owner, lot[1:]))
        elif lot[:1] in (['the'], ['all']):
            roles['item'] = item_ref(g, owner, lot[1:])
        else:
            raise Gap('share_quantity_unresolved')
        return atom('count_share' if 'quantity' in roles else 'count_share_all', **roles)
    if mode == 'give' and tokens[:1] == ['away']:
        tokens, tail = tokens[1:], tail[1:]
    marker = 'from' if mode == 'gain' else 'to' if mode == 'give' else None
    partner = None
    if marker in tokens:
        i = tokens.index(marker)
        partner = participant(g, tail[i+1:], text)
        tokens = tokens[:i]
    elif mode == 'give' and len(tokens) > 1 and g.number(tokens[0]) is None and (g.number(tokens[1]) is not None or tokens[1] == 'some'):
        partner = participant(g, tail[:1], text)
        tokens = tokens[1:]
    if not tokens or (g.number(tokens[0]) is None and tokens[0] != 'some'):
        raise Gap('count_change_amount_unresolved')
    noun = tokens[1:]
    if mode == 'give' and noun[-1:] == ['away']:
        noun = noun[:-1]
    if noun and set(g.w.seed.get('semantic_operators', {}).get(noun[0], ())) & {'greater', 'increase'}:
        noun = noun[1:]
    roles['item'] = item(noun)
    if tokens[0] != 'some':
        roles['quantity'] = Number(g.number(tokens[0]))
    if mode == 'gain':
        roles['destination'] = owner
        if partner is not None:
            roles['source'] = partner
    else:
        roles['source'] = owner
        if partner is not None:
            roles['destination'] = partner
    frame = ('count_transfer' if partner is not None else 'count_gain' if mode == 'gain' else 'count_loss')
    return atom(frame if 'quantity' in roles else frame + '_some', **roles)


def ordered_changes(g, words, text):
    """Bind an omitted actor and item within an explicitly sequenced sentence."""
    from .situations import qualified
    low = [w.lower() for w in words]
    if 'then' not in low[1:] or len(low) < 6 or low[1] not in {'has', 'had'}:
        return None
    clauses, start = [], 0
    for i, w in enumerate(low):
        if w not in {',', 'then'}:
            continue
        if start < i:
            part = words[start:i]
            if part[-1].lower() == 'and':
                part = part[:-1]
            if part:
                clauses.append(part)
        start = i + 1
    clauses.append(words[start:])
    if len(clauses) < 2 or g.number(low[2]) is None:
        return None
    owner = participant(g, words[:1], text)
    opening = g.counts(owner, clauses[0][2:])
    if not isinstance(opening, Atom):
        raise Gap('counted_collection_unresolved')
    item = dict(opening.roles)['object']
    meaning = qualified(opening)
    for clause in clauses[1:]:
        if not clause or clause[0].lower() not in g.w.seed['collection_verbs']:
            raise Gap('ordered_count_action_unresolved')
        event = collection_clause(g, words[:1] + clause, text, implied_item=item)
        if event is None:
            raise Gap('ordered_count_action_unresolved')
        item = dict(event.roles)['item']
        meaning = Form('after', (qualified(event, True), meaning))
    return meaning
