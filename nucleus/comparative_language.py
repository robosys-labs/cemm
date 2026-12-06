"""Bind lexical direction, reference, and magnitude to native measurements."""
from .collection_language import item_ref, participant, named_collections
from .measurements import measured, constraint, owned_order
from .model import Number, Ref, Var, atom, encode
from .quantities import canonical
from .world import Gap


def comparison_reference(g, words, text, owner, label, counted, query):
    # The reference can name a bearer or a different measurement of this bearer.
    surface = ' '.join(w.lower() for w in words)
    collection = surface.removeprefix('the ')
    if counted and (owner, collection) in named_collections(g.w):
        stock = measured(owner, Ref(collection,'kind'), counted=True)
        entities = g.w.candidates(collection)
        if entities:
            candidates = [stock, *(measured(ref, label, counted=True) for ref, _, _ in entities)]
            raise Gap('comparison_reference_ambiguous', {'candidates':[encode(c) for c in candidates]})
        return stock
    reference = participant(g, words, text, query=query)
    return measured(reference, label, counted=counted)


def relative_statement(g, words, text, cues, *, query=False):
    references = cues.positions('reference')
    if len(references) != 1:
        return None
    boundary, after = references[0]
    low = [w.lower() for w in words]
    # Bind the matrix participants only for a direct, affirmative clause.
    heads = [i for i in (1,2) if i < boundary and low[i] in {'has','have','had','is','was'}]
    if len(heads) != 1:
        return None
    verb = heads[0]
    if verb == 2 and low[0] != 'the':
        return None
    counted = low[verb] in {'has','have','had'}
    directions = [(i, end, op) for meaning,op in [('greater','gt'),('less','lt')]
                  for i,end in cues.positions(meaning) if verb < i < boundary]
    prop = None
    if not counted:
        if boundary <= verb+1:
            return None
        adj = low[boundary-1]
        spec = g.w.seed.get('comparatives', {}).get(adj)
        if not spec or 'unit' not in g.w.seed['dimensions'].get(spec[0], {}):
            return None
        prop, direction = spec
        op = {'increase':'gt', 'decrease':'lt'}[direction]
        directions = [(boundary-1, boundary, op)]
    if len(directions) != 1:
        return None
    turn, end, op = directions[0]
    amount_words = words[verb+1:turn]
    item_words = low[end:boundary]
    if not counted and item_words:
        return None
    if counted and len(amount_words) > 1:
        return None
    amount = None
    if amount_words:
        if counted:
            n = g.number(amount_words[0].lower())
            if n is None:
                return None
            amount = Number(n)
        else:
            value = g.quantity(amount_words)
            if not isinstance(value, Number):
                return None
            amount = canonical(value)
            if amount.unit != g.w.seed['dimensions'][prop]['unit']:
                raise Gap('comparison_dimension_mismatch')
    if counted and not item_words and amount is None:
        # A number following the reference marker supplies a bound on one stock.
        if after+1 >= len(words) or g.number(low[after]) is None:
            return None
        owner = participant(g, words[:verb], text, query=query)
        left = measured(owner, item_ref(g, owner, low[after+1:]), counted=True)
        return constraint(left, op, Number(g.number(low[after])))
    if counted and not item_words:
        return None
    tail = words[after:]
    if tail and tail[-1].lower() in {'does','did','has','is','was'}:
        tail = tail[:-1]
    owner = participant(g, words[:verb], text, query=query)
    label = item_ref(g, owner, item_words) if counted else Ref(prop, 'kind')
    left = measured(owner, label, counted=counted)
    right = comparison_reference(g, tail, text, owner, label, counted, query)
    if amount is None:
        if counted:
            comparison = owned_order(left, right, op)
            if comparison is not None:
                return comparison
        return constraint(left, op, right)
    operator = 'compute:add' if op == 'gt' else 'compute:sub'
    return constraint(left, 'eq', atom(operator, left=right, right=amount))


def property_question(g, words, text):
    low = [w.lower() for w in words]
    if len(low) < 6 or low[:3] != ['what','is','the'] or low[4] != 'of':
        return None
    if 'unit' not in g.w.seed['dimensions'].get(low[3], {}):
        return None
    return atom('state', subject=participant(g, words[5:], text, query=True),
                dimension=low[3], value=Var('value','number'))


def relative_question(g, words, text):
    from .meaning_cues import retrieve
    low = [w.lower() for w in words]
    if len(low) < 5 or low[0] not in {'do','does','did','is','was'}:
        return None
    end = 3 if low[1] == 'the' else 2
    if low[0] in {'do','does','did'} and low[end] == 'have':
        ordered = words[1:]
    elif low[0] in {'is','was'}:
        ordered = words[1:end] + words[:1] + words[end:]
    else:
        return None
    return relative_statement(g, ordered, text, retrieve(g.w, ordered, record=False), query=True)
