"""Owned clause boundaries shared by native nominal and question adapters.

The constructions here retain the source's participant and predicate slots.
An unfamiliar participle supplies a revisable grammatical boundary, not a
new action implementation or a type assertion about its controller.
"""
from .model import Atom, Form, Ref, atom
from .world import Gap


def retain_detached_relative(g, matrix, occurrence, tail):
    """Keep an independent matrix when a comma relative lacks a controller.

    No relative predicate is decoded or asserted here. Its complete suffix
    remains a source-owned gap, while the matrix keeps every modal, negative
    and historical operator that its ordinary constructor supplied.
    """
    if (occurrence or g.w.chronological or not getattr(g.w,'active_reading',False)
            or not tail):
        return None
    from .grounding import constraints
    from .reasoning import free_vars
    from .transitions import role_shape
    from .reading import conjunction,open_attachment

    def independent(node):
        if isinstance(node,Form):
            return (node.var is None and len(node.args)==1 and node.op in {
                'possible','capable','permitted','obligatory','necessary','not',
                'past','future','ongoing','perfect','generic'} and independent(node.args[0]))
        if not isinstance(node,Atom):return False
        fields=dict(node.roles)
        if (node.predicate=='qualified' and set(fields)=={'content','occurrence'}
                and fields['occurrence'] is False or node.predicate=='modal_unspecified'):
            return independent(fields.get('content'))
        spec=g.w.seed['frames'].get(node.predicate)
        return bool(spec and role_shape(spec,fields) or node.predicate in {'isa','has','state'})

    if not independent(matrix) or free_vars(matrix) or not constraints(g.w,matrix):
        return None
    return conjunction((matrix,False),(open_attachment(None,tail,'relative_controller_open',
                        relation='relative_attachment'),False))


def explicit_past_clause(g, words):
    """Recognize a clause's finite past envelope, not a participial modifier."""
    from .language import BE, HAVE, AUX
    low = [str(word).lower() for word in words]
    finite = BE | HAVE | AUX | set(g.w.forms) | set(g.w.seed['modal_forms'])
    for index in range(1, len(low)):
        if low[index] not in finite:
            continue
        # A relative or an explicit present copula owns its own following
        # participles. In particular ARE USED does not turn AS into history.
        if any(word in {'who', 'which', 'that'} for word in low[:index]):
            return False
        return (low[index] in {'was', 'were', 'had', 'did'} or
                low[index] in g.w.seed.get('completed_forms', ()))
    return False


def supplemented_nominal(g, words, text, *, query=False):
    """Keep a comma-delimited spatial supplement with its nominal owner.

    The marker and complete suffix are retained with unresolved attachment
    semantics. The explicitly delimited noun stays usable without claiming
    a spatial relation or treating the suffix as part of its lexical head.
    """
    w = g.w
    if query or w.chronological or not getattr(w, 'active_reading', False):
        return None
    low = [str(word).lower() for word in words]
    if low.count(',') != 1:
        return None
    cut = low.index(',')
    markers = {'underneath', 'under', 'above', 'below', 'near', 'beside',
               'behind', 'beyond', 'inside', 'outside'}
    if cut < 1 or cut + 2 >= len(words) or low[cut + 1] not in markers:
        return None
    from .language import BE, HAVE, AUX
    if set(low[:cut]) & (BE | HAVE | AUX | {'who', 'which', 'that', 'and', 'or'}):
        return None
    from .reading import open_attachment
    from .grounding import blocking_gap, constraints
    trial = w.fork()
    gg = type(g)(trial)
    try:
        owner = gg.np(words[:cut], text, concept=True, as_kind=True,
                      allow_new=False, allow_label=True)
        supplement = open_attachment(owner, words[cut + 1:],
                                     'nominal_spatial_supplement_open',
                                     marker=low[cut + 1])
        node = atom('restricted', subject=owner, content=supplement)
        if (trial.entities != w.entities or trial.claims != w.claims
                or not constraints(trial, node)):
            return None
        w.__dict__.update(trial.__dict__)
        return node
    except Gap as failure:
        if blocking_gap(failure):
            raise
        return None


def reduced_passive_operand(g, words, text, *, query=False):
    """Keep ``noun + participle + BY phrase`` inside its nominal role.

    Unknown passives used to be cut at BY by the enclosing action parser.
    That made the participle part of the noun and the agent part of the
    matrix action. Use the same passive shape and predicate constructors as
    a finite clause, preserving open lexical meaning and any later relative.
    """
    w = g.w
    if query or w.chronological or not getattr(w, 'active_reading', False):
        return None
    from .language import BE, HAVE, AUX, PRONOUN, FUNCTION_WORDS
    from .reading import (passive_marked_head, recover_event_predicate,
                          open_attachment)
    from .grounding import blocking_gap, constraints
    from .reasoning import free_vars, semantic_key
    low = [str(word).lower() for word in words]
    if not 4 <= len(words) <= 80:
        return None
    # These delimiters may enclose another nominal; they cannot be scanned
    # as a flat participial boundary of this particular operand.
    if set(low) & {';', '"', '“', '”'}:
        return None
    candidates = []
    for i in range(1, len(words) - 2):
        if low[i + 1] != 'by':
            continue
        # A finite matrix or already-owned relative before this participle
        # belongs to the ordinary recursive decoder.
        if set(low[:i]) & (BE | HAVE | AUX | PRONOUN |
                          {'who', 'which', 'that', 'where', ',', 'and', 'or'}):
            continue
        if passive_marked_head(g, ['is', *words[i:]]) != 1:
            continue
        bare = low[1:i] if low[0] in {'a', 'an', 'the'} else low[:i]
        bounded = (1 <= len(bare) <= 5 and all(
            part.isalpha() for word in bare for part in word.split('-'))
            and not set(bare) & (FUNCTION_WORDS | BE | HAVE | AUX | PRONOUN
                                | set(w.seed['modal_forms'])))
        if not (bounded or g.nominal_boundary(words[:i], open_label=True)
                or g.owned_nominal_boundary(words[:i])):
            continue
        trial = w.fork()
        gg = type(g)(trial)
        try:
            owner = gg.np(words[:i], text, concept=True, as_kind=True,
                          allow_new=False, allow_label=True)
            # A comma-delimited relative is a separate source-owned
            # restriction. Its antecedent is still open; do not silently
            # attach its facts to either the matrix actor or the BY operand.
            stop = next((j for j in range(i + 2, len(words) - 1)
                         if low[j] == ',' and low[j + 1] in
                         {'where', 'which', 'who', 'when'}), len(words))
            passive = ['is', *words[i:stop]]
            try:
                body = gg.pred(owner, passive, text, scoped=True)
            except Gap as failure:
                if blocking_gap(failure):
                    raise
                body = recover_event_predicate(gg, owner, passive, text, failure)
            if stop < len(words):
                extra = open_attachment(owner, words[stop + 1:],
                                        'nominal_relative_antecedent_open',
                                        marker=low[stop + 1])
                body = Form('and', (body, extra))
            node = atom('restricted', subject=owner, content=body)
            if (trial.entities != w.entities or trial.claims != w.claims
                    or trial.events != w.events or trial.history != w.history
                    or free_vars(node) or not constraints(trial, node)):
                continue
            candidates.append((node, trial))
        except Gap as failure:
            if blocking_gap(failure):
                raise
    if not candidates:
        return None
    if len({semantic_key(node) for node, _ in candidates}) != 1:
        raise Gap('nominal_passive_attachment_ambiguous')
    node, trial = candidates[0]
    w.__dict__.update(trial.__dict__)
    return node
