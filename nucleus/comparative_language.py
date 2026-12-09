"""Bind lexical direction, reference, and magnitude to native measurements."""
from .collection_language import item_ref, participant, named_collections
from .measurements import measured, constraint, owned_order
from .model import Atom, Form, Number, Ref, Var, atom, encode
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
    if len(low)<5 or low[0]!='what' or low[1] not in {'is','was','are','were'}:
        return None
    start=3 if low[2]=='the' else 2
    cuts=[i for i in range(start+1,len(low)-1) if low[i]=='of']
    if not cuts:return None
    operations={'+','-','−','*','×','/','÷','^'}|{
        surface for surface,row in getattr(g.w,'native_words',{}).items()
        if row.get('piece',{}).get('type')=='computation'}
    if any(word in operations for word in low[cuts[0]+1:]):return None
    # The native property inventory supplies the dimension, independently
    # of the bearer or the source measurement. Spelling remains graded.
    cut=cuts[0];dimension=measurement_dimension(g,' '.join(low[start:cut]))
    if dimension is None:return None
    trial=g.w.fork();gg=type(g)(trial)
    owner=gg.np(words[cut+1:],text,query=True,concept=True,allow_new=False)
    result=atom('state',subject=owner,dimension=dimension,value=Var('answer','number'))
    if low[1] in {'was','were'}:result=Form('past',(result,))
    g.w.__dict__.update(trial.__dict__)
    return result


def measurement_dimension(g, surface):
    """A registered dimensional contract, with revisable lexical access."""
    from .lexical_reconciliation import rank_labels,record_selection,MIN_MARGIN
    table={**g.w.seed.get('property_units',{}),
           **{k:v['unit'] for k,v in g.w.seed.get('dimensions',{}).items() if 'unit' in v}}
    candidates=rank_labels(surface,table,plurals=g.w.seed.get('plurals'))
    if not candidates:return None
    if len(candidates)>1 and candidates[0]['score']-candidates[1]['score']<MIN_MARGIN:
        raise Gap('measurement_dimension_ambiguous',{'candidates':candidates})
    selected={**candidates[0],'category':'measurement_dimension','candidates':candidates}
    record_selection(g.w,selected)
    return selected['target']


def measured_predicate(g, subject, words, text, *, query=False):
    """Bind an explicit measured complement to its own dimensional slot.

    ``2 m in width`` and ``2 m wide`` share the same state contract. A
    parenthetical number remains a source annotation; rounded alternative
    unit displays do not establish two conflicting exact measurements.
    """
    from .transitions import state_value
    from .quantities import parse_quantity
    from .reading import groups,open_attachment
    if not words:return None
    base,annotations=groups(words)
    low=[str(w).lower() for w in base]
    if not low:return None
    dimensions=g.w.seed.get('measured_adjectives',{})
    if len(low)>3 and low[-2]=='in':
        dimension_surface=low[-1];amount=base[:-2];adjective=False
    elif len(low)>2:
        dimension_surface=low[-1];amount=base[:-1];adjective=True
    else:return None
    value=parse_quantity(amount,g.w.seed.get('quantity_surfaces',{}),g.w.seed.get('numbers'))
    if value is None:return None
    if adjective:
        from .lexical_reconciliation import rank_labels,MIN_MARGIN,record_selection
        candidates=rank_labels(dimension_surface,dimensions,plurals=g.w.seed.get('plurals'))
        if not candidates:return None
        if len(candidates)>1 and candidates[0]['score']-candidates[1]['score']<MIN_MARGIN:
            raise Gap('measurement_adjective_ambiguous',{'candidates':candidates})
        record_selection(g.w,{**candidates[0],'category':'measurement_adjective','candidates':candidates})
        dimension=dimensions[candidates[0]['target']]
    else:dimension=measurement_dimension(g,dimension_surface)
    if dimension is None:return None
    original=value
    value=state_value(g.w.seed,dimension,value)
    if not query:
        import json
        # Constructor metadata belongs to the existing source trace, not a
        # second value store. Preserve source units for faithful answers;
        # matching and arithmetic retain the canonical exact quantity.
        receipt={'subject':encode(subject),'dimension':dimension,
                 'original':encode(original),'canonical':encode(value),
                 'surface':' '.join(map(str,amount))}
        marker='measurement_units:'+json.dumps(receipt,sort_keys=True,separators=(',',':'))
        if marker not in g.w.interpretation_refs:g.w.interpretation_refs.append(marker)
    node=atom('state',subject=subject,dimension=dimension,value=value)
    if annotations:
        if query:raise Gap('measurement_annotation_query_unresolved')
        node=Form('and',(node,*(open_attachment(subject,chunk,'measurement_annotation',
            property=Ref(dimension,'kind')) for _,chunk in annotations)))
    return node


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
