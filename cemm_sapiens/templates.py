"""Unified open-slot native templates for statements and questions.

One native tree algebra describes both passage propositions and question
requests. Trees are plain tuples/strings (chart-compatible). Holes are
first-class leaves ``'?h:<name>'`` that lower to kernel variables (``h0``
canonicalises to ``'?answer'``); they never become witness entities.
"""
from .nucleus import Epistemic, QueryPlan

FRAME = 't:frame'
ROLE = 't:role'
DESC = 't:desc'
FLUENT = 't:fluent'
TRANS = 't:trans'
EDGE = 't:edge'
CONTENT = 't:content'
COMPUTE = 't:compute'
WINDOW = 't:window'
ORDINAL = 't:ordinal'

_CAUSE_KINDS = frozenset(('physical', 'enable', 'prevent', 'motivate', 'purpose', 'evidence', 'result'))
_ACTUAL_PHASES = frozenset(('actual', 'completed', 'ongoing', 'result', 'habitual'))


def hole(name='h0'):
    return f'?h:{name}'


def is_hole(value):
    return isinstance(value, str) and value.startswith('?h:')


def hole_var(name):
    return '?answer' if name == 'h0' else f'?h:{name}'


def var_name(value):
    if is_hole(value):
        return value[3:]
    return None


def _s(value):
    return '' if value is None else str(value)


def _opt_int(value):
    if value is None or value == '':
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def frame(pred, roles=None, phase='', sign=1, scope='', tense='', time=None,
          shades=(), attributes=(), quantities=()):
    role_nodes = tuple((ROLE, str(p), _s(v)) for p, v in dict(roles or {}).items())
    desc_nodes = []
    for port, val in shades:
        desc_nodes.append((DESC, 'shade', str(port), _s(val)))
    for port, val in attributes:
        desc_nodes.append((DESC, 'attribute', str(port), _s(val)))
    for port, amount, unit in quantities:
        desc_nodes.append((DESC, 'quantity', str(port), (_s(amount), _s(unit))))
    return (FRAME, _s(pred), str(scope or ''), str(phase or ''), str(int(sign)), str(tense or ''), _s(time),
            role_nodes, tuple(desc_nodes))


def fluent(rel, subj, val, scope='', sign=1, bounded=False, start=None, end=None):
    return (FLUENT, str(rel), _s(subj), _s(val), str(scope or ''), str(int(sign)),
            '1' if bounded else '0', _s(start), _s(end))


def trans(rel, bearer, from_val, to_val, after_start=None, scope='', sign=1):
    return (TRANS, str(rel), _s(bearer), _s(from_val), _s(to_val), str(scope or ''), str(int(sign)), _s(after_start))


def edge(kind, cause, effect, direction=1):
    return (EDGE, str(kind), cause, effect, str(int(direction)))


def content(parent, child, mode='content', factuality='unresolved'):
    return (CONTENT, parent, child, str(mode), str(factuality))


def compute(op, lhs, rhs, out):
    return (COMPUTE, str(op), lhs, rhs, out)


def window(rel, subj, val, start, stop, scope=''):
    return (WINDOW, str(rel), subj, val, start, stop, str(scope or ''))


def ordinal(subject, index, scope, role, event=None):
    return (ORDINAL, _s(subject), str(int(index)), str(scope), str(role), _s(event))


QUERY = 't:query'


def query(tree, holes=('h0',), mode='bind'):
    return (QUERY, str(mode), ','.join(holes), tree)


def tuplify(value):
    if isinstance(value, list):
        return tuple(tuplify(x) for x in value)
    return value


def validate_tree(tree):
    if not isinstance(tree, tuple) or not tree or not isinstance(tree[0], str):
        raise ValueError('template node must be a tagged tuple')
    tag = tree[0]
    if tag == FRAME:
        if len(tree) != 9:
            raise ValueError('frame node arity')
        for node in tree[7] + tree[8]:
            validate_tree(node)
    elif tag == ROLE:
        if len(tree) != 3:
            raise ValueError('role node arity')
    elif tag == DESC:
        if len(tree) != 4:
            raise ValueError('desc node arity')
    elif tag == FLUENT:
        if len(tree) != 9:
            raise ValueError('fluent node arity')
    elif tag == TRANS:
        if len(tree) != 8:
            raise ValueError('transition node arity')
    elif tag == EDGE:
        if len(tree) != 5:
            raise ValueError('edge node arity')
        validate_tree(tree[2]); validate_tree(tree[3])
    elif tag == CONTENT:
        if len(tree) != 5:
            raise ValueError('content node arity')
        validate_tree(tree[1]); validate_tree(tree[2])
    elif tag == COMPUTE:
        if len(tree) != 5:
            raise ValueError('compute node arity')
    elif tag == WINDOW:
        if len(tree) != 7:
            raise ValueError('window node arity')
    elif tag == ORDINAL:
        if len(tree) != 6:
            raise ValueError('ordinal node arity')
    elif tag == QUERY:
        if len(tree) != 4:
            raise ValueError('query node arity')
        validate_tree(tree[3])
    else:
        raise ValueError(f'unknown template tag {tag!r}')
    return tree


def _pred_of(tree):
    return tree[1] if tree and tree[0] == FRAME else None


# ---------------------------------------------------------------- materialize

def _evidence(source_uid, evidence=()):
    if evidence:
        return tuple(evidence)
    from .nucleus import Evidence
    return (Evidence(source=str(source_uid or 'unified'), channel='report', reliability=1.0, detail=()),)


def has_pronoun_leaf(tree, language):
    """True when a template leaf is a pronoun surface (reference must be resolved
    by discourse/shared context, never by creating a pronoun-named entity)."""
    if language is None:
        return False
    found = []
    def walk(x):
        if isinstance(x, tuple):
            for y in x:
                walk(y)
        elif isinstance(x, str) and x and not x.startswith('?'):
            try:
                w = language.lexicon.word(x.casefold())
            except Exception:
                return
            if w.has('person_ref', 'subject_ref', 'object_ref', 'pron_person', 'pron_object'):
                found.append(x)
    walk(tree)
    return bool(found)


def resolve_entity(view, leaf, span_table=None, create=False):
    if is_hole(leaf) or leaf is None:
        return None
    if isinstance(leaf, str) and leaf.startswith('@span:') and span_table:
        leaf = span_table.get(leaf, leaf)
    if isinstance(leaf, (int, float)) and not isinstance(leaf, bool):
        return leaf
    text = str(leaf)
    if text in view.k.entities:
        return text
    try:
        ids = tuple(view.resolve(text, False) or ())
    except Exception:
        ids = ()
    if ids:
        return ids[0]
    # Session-surface fallback: a unique kernel entity displaying exactly this
    # surface is the familiar word's native identity.
    _matches = [eid for eid in view.k.entities
                if str(view.display(eid)).casefold() == text.casefold()]
    if len(_matches) == 1:
        return _matches[0]
    # Head-first suffix backoff for modified nominals: the nominal head is the
    # final token, so try the shortest suffix first and extend leftward only
    # while it fails to resolve uniquely. The full phrase stays available to
    # callers as descriptor evidence (never flattened silently into a bare
    # head without the original template).
    _toks = text.casefold().split()
    for _n in range(1, len(_toks)):
        _suffix = ' '.join(_toks[-_n:])
        try:
            _sid = tuple(view.resolve(_suffix, False) or ())
        except Exception:
            _sid = ()
        if len(_sid) == 1:
            return _sid[0]
    if create:
        # Guarded pronouns: never fabricate an entity named by a pronoun surface.
        try:
            _w = view.language.lexicon.word(text) if getattr(view, 'language', None) else None
        except Exception:
            _w = None
        if _w is not None and _w.has('person_ref', 'subject_ref', 'object_ref', 'pron_person', 'pron_object'):
            try:
                _loose = tuple(view.resolve(text, True) or ())
            except Exception:
                _loose = ()
            if _loose:
                return _loose[0]
            return None
        eid = view.k.new_entity(text)
        try:
            view.labels[eid] = text
        except Exception:
            pass
        try:
            view.register(text, eid)
        except Exception:
            pass
        return eid
    return text


def _op_surface(view, leaf, span_table=None):
    if is_hole(leaf):
        return leaf
    if isinstance(leaf, str) and leaf.startswith('@span:') and span_table:
        leaf = span_table.get(leaf, leaf)
    text = str(leaf)
    if text.startswith('op:'):
        return text[3:]
    try:
        return str(view.language.lemma(text)) if getattr(view, 'language', None) else text
    except Exception:
        return text


def materialize(view, tree, evidence=(), source_uid='u0', span_table=None, _counter=None, confidence=1.0):
    """Materialize a native template tree into the view kernel.

    Returns a dict describing created refs. Holes become ``missing_roles``
    (frames) or omitted fluent sides; known siblings always materialize.
    One frame identity per source clause occurrence (``frame:<uid>.<n>``).
    """
    validate_tree(tree)
    if tree[0] == QUERY:
        return materialize(view, tree[3], evidence, source_uid, span_table, _counter,
                           confidence=confidence)
    if _counter is None:
        _counter = getattr(view, '_unified_counter', None)
        if _counter is None:
            _counter = [0]
            try:
                view._unified_counter = _counter
            except Exception:
                pass
    counter = _counter
    ev = _evidence(source_uid, evidence)
    k = view.k
    tag = tree[0]

    def next_fid():
        counter[0] += 1
        return f'frame:{source_uid}.{counter[0]}'

    if tag == FRAME:
        pred_leaf, scope, phase, sign, tense = tree[1], tree[2], tree[3], int(tree[4]), tree[5]
        time_ref = tree[6] or None
        if is_hole(pred_leaf):
            return {'missing': [('operator', pred_leaf)], 'frame': None}
        pred = _op_surface(view, pred_leaf, span_table)
        if scope:
            pred = f'{scope}::{pred}'
        roles = {}
        missing = []
        for _t, port, val in tree[7]:
            if is_hole(val):
                missing.append(port)
                continue
            _eid = resolve_entity(view, val, span_table, create=True)
            if _eid is None:
                missing.append(port)
                continue
            roles[port] = _eid
        quantities = []
        shades = []
        attributes = []
        for _t, kind, port, val in tree[8]:
            if kind == 'quantity':
                amount, unit = val
                quantities.append((port, str(amount), str(unit) if unit else None))
            elif kind == 'shade':
                shades.append((port, str(val)))
            elif kind == 'attribute':
                attributes.append((port, str(val)))
        if time_ref is not None and not is_hole(time_ref):
            roles.setdefault('time', resolve_entity(view, time_ref, span_table, create=True))
        elif is_hole(time_ref):
            missing.append('time')
        if not roles:
            row = k.add_partial((pred,), source=str(source_uid), tokens=())
            return {'partial': row.identity, 'missing_roles': tuple(missing), 'frame': None}
        modality = Epistemic.PREDICTED if (phase in ('intended', 'hypothetical', 'prevented')
                                           or tense == 'future') else Epistemic.REPORTED
        fr = k.add_frame(pred, roles, phase=(phase or 'actual'), modality=modality,
                         polarity=int(sign), evidence=ev, identity=next_fid(), confidence=float(confidence),
                         missing_roles=tuple(missing), tense=tense,
                         quantities=tuple(quantities), shades=tuple(shades),
                         attributes=tuple(attributes))
        return {'frame': fr.identity, 'missing_roles': tuple(missing), 'roles': dict(roles)}

    if tag == FLUENT:
        _t, rel, subj, val, scope, sign, bounded, start, end = tree
        srel = f'{scope}::{rel}' if scope else rel
        if is_hole(subj) or is_hole(val):
            return {'missing': [('fluent', rel)], 'frame': None}
        s_id = resolve_entity(view, subj, span_table, create=True)
        v_id = resolve_entity(view, val, span_table, create=True)
        st = k.add_state(srel, s_id, v_id, time=_opt_int(start),
                         end=_opt_int(end),
                         epistemic=Epistemic.REPORTED, confidence=float(confidence), evidence=ev, polarity=int(sign))
        return {'state': st, 'frame': None}

    if tag == TRANS:
        _t, rel, bearer, from_val, to_val, scope, sign, after_start = tree
        srel = f'{scope}::{rel}' if scope else rel
        b_id = resolve_entity(view, bearer, span_table, create=True) if not is_hole(bearer) else None
        after = _opt_int(after_start)
        if after is None:
            after = max(1, int(getattr(k, 'now', 1) or 1))
        created = []
        if b_id is not None and not is_hole(from_val):
            f_id = resolve_entity(view, from_val, span_table, create=True)
            created.append(k.add_state(srel, b_id, f_id, time=max(0, after - 1), end=after - 1,
                                       epistemic=Epistemic.REPORTED, confidence=float(confidence), evidence=ev, polarity=int(sign)))
        if b_id is not None and not is_hole(to_val):
            t_id = resolve_entity(view, to_val, span_table, create=True)
            created.append(k.add_state(srel, b_id, t_id, time=after, end=None,
                                       epistemic=Epistemic.REPORTED, confidence=float(confidence), evidence=ev, polarity=int(sign)))
            try:
                k._clock=max(getattr(k,'_clock',0),after)
            except Exception:
                pass
            roles = {'actor': b_id, 'result': t_id}
            if srel.split('::')[-1] in ('color', 'attribute', 'kind'):
                roles[srel.split('::')[-1]] = t_id
            fr = k.add_frame('become', roles, phase='actual', modality=Epistemic.REPORTED,
                             polarity=int(sign), evidence=ev, identity=next_fid(), confidence=float(confidence))
            return {'states': tuple(created), 'frame': fr.identity}
        return {'states': tuple(created), 'frame': None}

    if tag == EDGE:
        _t, kind, cause_t, effect_t, direction = tree
        direction = int(direction)
        c = materialize(view, cause_t, ev, source_uid, span_table, counter, confidence=confidence)
        e = materialize(view, effect_t, ev, source_uid, span_table, counter, confidence=confidence)
        out = {'cause': c, 'effect': e, 'frame': e.get('frame')}
        if c.get('frame') and e.get('frame'):
            if kind not in _CAUSE_KINDS:
                # Unknown/hole kind stays an explicit unresolved obligation;
                # never fabricate a purpose link from it.
                out['link'] = None
                out['missing'] = [('kind', kind)]
                return out
            try:
                link = k.add_cause(c['frame'], e['frame'],
                                   kind=kind,
                                   direction=int(direction), evidence=ev)
                out['link'] = link.identity
            except Exception:
                out['link'] = None
        return out

    if tag == CONTENT:
        _t, parent_t, child_t, mode, factuality = tree
        p = materialize(view, parent_t, ev, source_uid, span_table, counter, confidence=confidence)
        c = materialize(view, child_t, ev, source_uid, span_table, counter, confidence=confidence)
        out = {'parent': p, 'child': c, 'frame': p.get('frame')}
        if p.get('frame') and c.get('frame'):
            try:
                link = k.add_content(p['frame'], c['frame'], mode=mode,
                                     factuality=factuality if factuality in ('actual', 'scoped', 'nonactual', 'unresolved') else 'unresolved',
                                     evidence=ev)
                out['link'] = link.identity
            except Exception:
                out['link'] = None
        return out

    if tag == WINDOW:
        _t, rel, subj, val, start, stop, scope = tree
        start_i, stop_i = _opt_int(start), _opt_int(stop)
        if is_hole(subj) or is_hole(val) or start_i is None or stop_i is None:
            return {'missing': [('window', rel)], 'frame': None}
        srel = f'{scope}::{rel}' if scope else rel
        st = k.add_state(srel, resolve_entity(view, subj, span_table, create=True),
                         resolve_entity(view, val, span_table, create=True),
                         time=start_i, end=stop_i - 1, epistemic=Epistemic.REPORTED,
                         confidence=float(confidence), evidence=ev, polarity=1)
        return {'state': st, 'frame': None}

    if tag == ORDINAL:
        _t, subject, index, scope, role, event_ref = tree
        if is_hole(subject):
            return {'missing': [('ordinal', scope)], 'frame': None}
        row = k.add_ordinal(resolve_entity(view, subject, span_table, create=True),
                            int(index), str(scope), str(role),
                            event=str(event_ref or ''), evidence=ev)
        return {'ordinal': row.identity, 'frame': None}

    if tag == COMPUTE:
        return {'missing': [('compute', tree[1])], 'frame': None}

    raise ValueError(f'cannot materialize {tag!r}')


def _compat(a, b):
    if a == b:
        return a
    ah, bh = is_hole(a), is_hole(b)
    if ah and bh:
        # Two distinct holes are distinct open obligations, never unified.
        return None
    if ah or a in ('', None):
        return b
    if bh or b in ('', None):
        return a
    return None


def merge_templates(a, b):
    """Compatible-refinement union of two parses of one clause, or None.

    Roles present in only one parse are kept; conflicting grounded values for
    the same position make the parses incompatible (separate worlds), never
    a merged frame.
    """
    try:
        validate_tree(a); validate_tree(b)
    except Exception:
        return None
    if a == b:
        return a
    if a[0] != b[0]:
        return None
    tag = a[0]
    if tag == FRAME:
        pred = _compat(a[1], b[1])
        scope = _compat(a[2], b[2])
        phase = _compat(a[3], b[3])
        if pred is None or scope is None or phase is None or a[4] != b[4]:
            return None
        tense = _compat(a[5], b[5])
        if tense is None:
            return None
        time_ref = _compat(a[6], b[6])
        if time_ref is None:
            return None
        roles = {}
        for node in a[7] + b[7]:
            _t, port, val = node
            if port in roles:
                merged = _compat(roles[port], val)
                if merged is None:
                    return None
                roles[port] = merged
            else:
                roles[port] = val
        desc_map = {}
        for d in a[8] + b[8]:
            key = (d[1], d[2])
            if key in desc_map and desc_map[key] != d[3]:
                return None
            desc_map[key] = d[3]
        descs = tuple((DESC, kind_, port_, value_) for (kind_, port_), value_ in sorted(desc_map.items()))
        return frame(pred, roles, phase=phase, sign=int(a[4]), scope=scope,
                     tense=tense, time=time_ref or None,
                     shades=tuple((d[2], d[3]) for d in descs if d[1] == 'shade'),
                     attributes=tuple((d[2], d[3]) for d in descs if d[1] == 'attribute'),
                     quantities=tuple((d[2], d[3][0], d[3][1] or None) for d in descs if d[1] == 'quantity'))
    if tag == FLUENT:
        rel = _compat(a[1], b[1]); subj = _compat(a[2], b[2]); val = _compat(a[3], b[3])
        scope = _compat(a[4], b[4])
        if None in (rel, subj, val, scope) or a[5] != b[5]:
            return None
        return fluent(rel, subj, val, scope=scope, sign=int(a[5]),
                      bounded=(a[6] == '1' or b[6] == '1'),
                      start=_compat(a[7], b[7]), end=_compat(a[8], b[8]))
    if tag == TRANS:
        rel = _compat(a[1], b[1]); bearer = _compat(a[2], b[2])
        frm = _compat(a[3], b[3]); to = _compat(a[4], b[4]); scope = _compat(a[5], b[5])
        if None in (rel, bearer, frm, to, scope) or a[6] != b[6]:
            return None
        return trans(rel, bearer, frm, to, after_start=_opt_int(a[7]) if _opt_int(a[7]) is not None else _opt_int(b[7]),
                     scope=scope, sign=int(a[6]))
    return None


def templates_from_claims(view, claims=None):
    """Bridge committed legacy claims to native templates (starter reading).

    Subset claims from one clause (completeness variants) collapse to the
    maximal claim; resultative duplicate predicate claims are dropped;
    contextual/attributed claims are skipped (never unwrapped into facts).
    """
    claims = list(claims if claims is not None else getattr(view, 'claims', ()) or ())
    groups = {}
    for c in claims:
        groups.setdefault(str(c.uid).split('.')[0], []).append(c)
    out = []
    for _rid, group in groups.items():
        # Drop subset duplicates (same op/phase/sign, roles subset of a kept claim).
        kept = []
        for c in sorted(group, key=lambda c: -len(c.roles)):
            roles = dict(c.roles)
            if any(k.op == c.op and k.phase == c.phase and k.sign == c.sign
                   and all(dict(k.roles).get(p) == v for p, v in roles.items())
                   for k in kept):
                continue
            kept.append(c)
        result_ops = set()
        for c in kept:
            r = dict(c.roles)
            if c.op == 'become' and r.get('result') in view.k.entities:
                result_ops.add(str(view.display(r['result'])).casefold())
        for c in kept:
            if getattr(c, 'context', ''):
                continue
            # Bridge leaves are surface displays, not legacy entity ids (the
            # unified kernel owns its own entity identities).
            roles = {p: (str(view.display(v)) if v in view.k.entities else v)
                     for p, v in dict(c.roles).items()}
            sign = int(getattr(c, 'sign', 1) or 1)
            if c.op == 'state' and 'relation' in roles and 'value' in roles and 'actor' in roles:
                rel_name = str(view.display(roles['relation'])).split('::')[-1]
                out.append(fluent(rel_name, roles['actor'], roles['value'], sign=sign))
                out.append(frame('state', dict(roles), sign=sign))
                continue
            if c.op == 'become' and 'result' in roles:
                rel_name = 'color' if 'color' in roles else 'attribute' if 'attribute' in roles else None
                prior = None
                _raw_actor = dict(c.roles).get('actor')
                _raw_result = dict(c.roles).get('result')
                for st in view.k.states:
                    if st.subject != _raw_actor or st.polarity < 1:
                        continue
                    if st.value == _raw_result:
                        continue
                    if rel_name and str(st.relation).split('::')[-1] != rel_name:
                        continue
                    if getattr(c, 'time', None) is not None and st.start > c.time:
                        continue
                    if prior is None or st.start > prior.start:
                        prior = st
                if rel_name is None and prior is not None:
                    rel_name = str(prior.relation).split('::')[-1]
                if rel_name:
                    out.append(trans(rel_name, roles.get('actor', ''),
                                     str(view.display(prior.value)) if prior else hole('missing_from'),
                                     roles['result'], after_start=getattr(c, 'time', None), sign=sign))
                    continue
            if c.op == 'be' and ('color' in roles or 'attribute' in roles):
                rel_name = 'color' if 'color' in roles else 'attribute'
                out.append(fluent(rel_name, roles.get('actor', ''), roles[rel_name], sign=sign))
                out.append(frame('be', dict(roles), sign=sign,
                                 phase=(c.phase if getattr(c, 'phase', 'actual') not in ('actual', '') else '')))
                continue
            if c.op.casefold() in result_ops and len(roles) == 1 and 'actor' in roles:
                continue
            # Preserve every claim role verbatim on the frame (including
            # shade/attribute/descriptor roles): occurrence participation is
            # the coverage signal, descriptor tuples alone would hide values.
            shade_target = roles.get('shade_target')
            shade = roles.get('shade')
            attrs = []
            quantities = []
            _legacy_frame = view.k.frames.get('frame:' + str(c.uid))
            if _legacy_frame is not None and getattr(_legacy_frame, 'quantities', ()):
                quantities.extend((str(qr), str(qamt), qunit)
                                  for qr, qamt, qunit in _legacy_frame.quantities)
            elif roles.get('amount') in getattr(view.k, 'scalars', {}):
                port = 'item' if 'item' in roles else 'actor'
                quantities.append((port, str(view.display(roles['amount'])), None))
            opname = str(c.op)
            scope = ''
            if '::' in opname:
                scope, opname = opname.split('::', 1)
            phase = c.phase if getattr(c, 'phase', 'actual') not in ('actual', '') else ''
            out.append(frame(opname, roles, phase=phase, sign=sign, scope=scope,
                             tense=getattr(c, 'tense', '') or '',
                             shades=[(shade_target, shade)] if shade and shade_target else [],
                             attributes=tuple(attrs), quantities=tuple(quantities)))
    seen = set()
    deduped = []
    for t in out:
        if t in seen:
            continue
        seen.add(t)
        deduped.append(t)
    return tuple(deduped)


def templates_from_states(view, exclude=()):
    """Derived kernel fluents as fluent templates (owner/custody/location/...).

    ``exclude`` holds (relation, subject_display) pairs already covered by a
    bridged transition, whose legacy open intervals must not be re-imported.
    """
    out = []
    seen = set()
    exclude = set(exclude or ())
    for st in getattr(view.k, 'states', ()) or ():
        if getattr(st, 'polarity', 1) < 1:
            continue
        rel = str(st.relation).split('::')[-1]
        if (rel, str(view.display(st.subject))) in exclude:
            continue
        tree = fluent(rel, str(view.display(st.subject)), str(view.display(st.value)),
                      scope=str(st.relation).split('::')[0] if '::' in str(st.relation) else '',
                      sign=int(st.polarity), bounded=st.end is not None,
                      start=st.start, end=st.end)
        if tree in seen:
            continue
        seen.add(tree)
        out.append(tree)
    return tuple(out)


def _claim_frame_template(view, claim):
    trees = templates_from_claims(view, claims=(claim,))
    for t in trees:
        if t[0] == FRAME:
            return t
    return trees[0] if trees else None


def templates_from_causes(view):
    """Kernel causal links as edge templates between claim-derived frames."""
    out = []
    by_uid = {c.uid: c for c in getattr(view, 'claims', ()) or ()}
    for link in getattr(view.k, 'causes', {}).values():
        cause_claim = by_uid.get(str(link.cause).removeprefix('frame:'))
        effect_claim = by_uid.get(str(link.effect).removeprefix('frame:'))
        if cause_claim is None or effect_claim is None:
            continue
        cause_t = _claim_frame_template(view, cause_claim)
        effect_t = _claim_frame_template(view, effect_claim)
        if cause_t is None or effect_t is None:
            continue
        out.append(edge(str(link.kind), cause_t, effect_t, direction=int(link.direction)))
    seen = set()
    deduped = []
    for t in out:
        if t in seen:
            continue
        seen.add(t)
        deduped.append(t)
    return tuple(deduped)


def template_from_plan(view, plan):
    """Convert a Compiler QueryPlan (causal/state/boundary shapes) to a template."""
    cons = list(plan.constraints or ())
    select_vars = {x for x in (plan.select or ()) if isinstance(x, str)}

    def grounded(tok):
        if isinstance(tok, str) and tok in view.k.entities:
            return str(view.display(tok))
        return tok

    def frame_for(ev_ref):
        pred = None
        scope = ''
        roles = {}
        _want = str(ev_ref).removeprefix('frame:')
        for t in cons:
            if len(t) == 3 and t[0] in ('event', 'frame') and str(t[1]).removeprefix('frame:') == _want and not (isinstance(t[2], str) and t[2].startswith('?')):
                pred = str(t[2]).split('::')[-1]
                scope = str(t[2]).split('::')[0] if '::' in str(t[2]) else ''
            elif len(t) == 4 and t[0] in ('role', 'participant', 'frame_role') and str(t[1]).removeprefix('frame:') == _want:
                roles[str(t[2])] = hole('h0') if t[3] in select_vars else grounded(t[3])
        if pred is None:
            return None
        return frame(pred, roles, scope=scope)

    for t in cons:
        if t and t[0] == 'causal_link' and len(t) == 5 and t[1] in select_vars:
            effect = frame_for(t[2])
            if effect is None:
                continue
            kind = t[3] if not (isinstance(t[3], str) and t[3].startswith('?')) else hole('kind')
            return edge(str(kind), frame(hole('h0'), {}), effect,
                        direction=int(t[4]) if isinstance(t[4], int) else 1)
    for t in cons:
        if t and t[0] == 'boundary_state' and len(t) == 5 and t[3] in select_vars:
            rel = str(t[1]).split('::')[-1]
            scope = str(t[1]).split('::')[0] if '::' in str(t[1]) else ''
            if t[4] == 'initial':
                return trans(rel, grounded(t[2]), hole('h0'), hole('to'), scope=scope)
            return trans(rel, grounded(t[2]), hole('from'), hole('h0'), scope=scope)
    for t in cons:
        if t and t[0] == 'state_window' and len(t) == 6 and (t[2] in select_vars or t[3] in select_vars):
            rel = str(t[1]).split('::')[-1]
            subj = hole('h0') if t[2] in select_vars else grounded(t[2])
            val = hole('h0') if t[3] in select_vars else grounded(t[3])
            return window(rel, subj, val, t[4], t[5])
    for t in cons:
        if t and t[0] == 'state' and len(t) == 4 and str(t[1]).split('::')[-1] == 'purpose_of':
            continue
        if t and t[0] == 'state' and len(t) == 4 and (t[2] in select_vars or t[3] in select_vars):
            rel = str(t[1]).split('::')[-1]
            scope = str(t[1]).split('::')[0] if '::' in str(t[1]) else ''
            subj = hole('h0') if t[2] in select_vars else grounded(t[2])
            val = hole('h0') if t[3] in select_vars else grounded(t[3])
            return fluent(rel, subj, val, scope=scope)
    # Generic single-event frame plan -> frame template.
    ev_terms = [t for t in cons if t and len(t) == 3 and t[0] in ('event', 'frame')
                and not (isinstance(t[2], str) and t[2].startswith('?'))]
    if len(ev_terms) == 1:
        ev_ref = ev_terms[0][1]
        if any(len(t) == 4 and t[0] in ('role', 'participant', 'frame_role')
               and str(t[1]).removeprefix('frame:') == str(ev_ref).removeprefix('frame:')
               and t[3] in select_vars for t in cons):
            return frame_for(ev_ref)
    return None


def _remap_template_slots(tree, mapping):
    if isinstance(tree, tuple):
        return tuple(_remap_template_slots(x, mapping) for x in tree)
    if isinstance(tree, str) and tree.startswith('$') and tree[1:].isdigit():
        idx = int(tree[1:])
        return mapping.get(idx, tree)
    return tree


def _role_slot_indices(tree):
    out = {}
    if tree and tree[0] == FRAME:
        for node in tree[7]:
            _t, port, val = node
            if isinstance(val, str) and val.startswith('$') and val[1:].isdigit():
                out[str(port)] = int(val[1:])
    return out


def induce_question_grammar(template_language, lexicon):
    """Derive goal='Q' productions from taught goal='T' frame productions.

    Subject extraction replaces the actor slot with a curriculum interrogative
    form; object extraction fronts interrogative + auxiliary before the
    remaining slots; polar fronting prefixes an auxiliary. Wh/aux inventories
    come from language data (``lexicon.requests`` / aux-tagged forms), never
    from code word lists. Returns the number of induced productions.
    """
    try:
        wh_forms = sorted({str(f[0]) for f in (lexicon.requests or {}) if len(f) == 1})
    except Exception:
        wh_forms = []
    try:
        aux_forms = sorted(lexicon.forms_with('aux'), key=lambda f: (len(f), f))[:6]
    except Exception:
        aux_forms = []
    if not wh_forms and not aux_forms:
        return 0
    source = 'induced:question-grammar'
    made = 0
    for rule in list(template_language.chart.rules(goal='T')):
        tree = rule.meaning
        if not (isinstance(tree, tuple) and tree and tree[0] == FRAME):
            continue
        rhs = list(rule.rhs)
        slots = _role_slot_indices(tree)
        # Subject-wh: actor slot -> interrogative form at same position.
        if 'actor' in slots:
            ai = slots['actor']
            for wh in wh_forms:
                new_rhs = list(rhs)
                new_rhs[ai] = wh
                new_tree = _remap_template_slots(tree, {ai: hole('h0')})
                template_language.chart.add('Q', tuple(new_rhs), query(new_tree, ('h0',), 'bind'),
                                            float(rule.weight) * 0.9, source)
                made += 1
        # Object-wh: interrogative + auxiliary fronted, item slot removed.
        if 'item' in slots:
            ii = slots['item']
            rest = [s for j, s in enumerate(rhs) if j != ii]
            mapping = {}
            for j in range(len(rhs)):
                if j == ii:
                    mapping[j] = hole('h0')
                elif j < ii:
                    mapping[j] = f'${j + 2}'
                else:
                    mapping[j] = f'${j + 1}'
            for wh in wh_forms:
                for aux in aux_forms:
                    template_language.chart.add('Q', tuple([wh, aux, *rest]),
                                                query(_remap_template_slots(tree, mapping), ('h0',), 'bind'),
                                                float(rule.weight) * 0.9, source)
                    made += 1
        # Polar: auxiliary fronted over the full proposition.
        for aux in aux_forms:
            mapping = {j: f'${j + 1}' for j in range(len(rhs))}
            template_language.chart.add('Q', tuple([aux, *rhs]),
                                        query(_remap_template_slots(tree, mapping), ('h0',), 'polar'),
                                        float(rule.weight) * 0.9, source)
            made += 1
    return made


def learn_role_priors(view, source='unified-participation'):
    """Learn (predicate, role) type expectations from materialized participations.

    Aggregates entity types actually observed in each frame role and teaches
    each new pair once per view (tracked on the view), via the kernel's
    existing `teach_role`/`role_compatibility` mechanism. Returns pairs taught.
    """
    k = view.k
    buckets = {}
    for f in getattr(k, 'frames', {}).values():
        for port, val in dict(f.roles).items():
            ent = k.entities.get(val) if isinstance(val, str) else None
            types = getattr(ent, 'types', {}) or {} if ent is not None else {}
            if not types and ent is not None:
                # Soft surface-type evidence from curriculum word data (priors
                # only; never a construction gate).
                try:
                    _surf = str(view.display(val)).split()
                    _w = view.language.lexicon.word(_surf[-1].casefold()) if _surf and getattr(view, 'language', None) else None
                except Exception:
                    _w = None
                if _w is not None:
                    if _w.proper or _w.has('person', 'animate'):
                        types = {'person': 1.0}
                    elif _w.has('thing', 'noun_like', 'food', 'container', 'place', 'substance'):
                        types = {'thing': 1.0}
            if not types:
                continue
            bucket = buckets.setdefault((str(f.predicate), str(port)), {})
            for kind, mass in types.items():
                bucket[str(kind)] = bucket.get(str(kind), 0.0) + float(mass)
    seen = getattr(view, '_role_prior_pairs', None)
    if seen is None:
        seen = set()
        try:
            view._role_prior_pairs = seen
        except Exception:
            pass
    taught = 0
    for (pred, port), types in sorted(buckets.items()):
        if (pred, port) in seen:
            continue
        seen.add((pred, port))
        total = sum(types.values()) or 1.0
        try:
            k.teach_role(pred, port, {kk: min(1.0, vv / total) for kk, vv in types.items()},
                         source=source)
            taught += 1
        except Exception:
            continue
    return taught


def tree_incompatible(view, tree):
    """True when a grounded slot violates a learned (predicate, role) type prior."""
    if isinstance(tree, tuple) and tree and tree[0] == QUERY:
        tree = tree[3]
    k = view.k
    constraints = getattr(k, 'role_constraints', {}) or {}
    if not constraints:
        return False
    found = []
    def walk(node):
        if not isinstance(node, tuple) or not node:
            return
        if node[0] == FRAME:
            pred = _op_surface(view, node[1]) if not is_hole(node[1]) else ''
            for _t, port, val in node[7]:
                if is_hole(val):
                    continue
                if (pred, str(port)) not in constraints:
                    continue
                eid = resolve_entity(view, val, create=False)
                if isinstance(eid, str) and eid in k.entities:
                    try:
                        if float(k.role_compatibility(pred, str(port), eid)) < 0.34:
                            found.append(True)
                    except Exception:
                        continue
            return
        if node[0] == FLUENT:
            _t, rel, subj, val = node[0], node[1], node[2], node[3]
            for port, leaf in (('subject', subj), ('value', val)):
                if is_hole(leaf) or (str(rel), port) not in constraints:
                    continue
                eid = resolve_entity(view, leaf, create=False)
                if isinstance(eid, str) and eid in k.entities:
                    try:
                        if float(k.role_compatibility(str(rel), port, eid)) < 0.34:
                            found.append(True)
                    except Exception:
                        continue
            return
        for child in node[1:]:
            if isinstance(child, tuple):
                walk(child)
    walk(tree)
    return bool(found)


def generate_clause(view, tree):
    """Generative realization: invert taught template grammar to a surface.

    Temporary span productions for the tree's own surface leaves are added
    (and retracted) so slot positions can realize familiar session words;
    when no grammar covers the tree, returns None (caller falls back).
    """
    language = getattr(view, 'language', None)
    store = getattr(language, 'template_language', None) if language is not None else None
    if store is None:
        return None
    leaves = []
    def walk(x):
        if isinstance(x, tuple):
            for y in x:
                walk(y)
        elif isinstance(x, str) and x and not is_hole(x) and x not in (
                FRAME, ROLE, DESC, FLUENT, TRANS, EDGE, CONTENT, COMPUTE, WINDOW, ORDINAL, QUERY,
                'bind', 'polar', 'actual', 'intended', 'future', 'past', 'present', '1', '-1'):
            if x not in leaves:
                leaves.append(x)
    walk(tree)
    from hashlib import sha256 as _sha
    temporary = '@gen:' + _sha(repr(tree).encode()).hexdigest()[:12]
    try:
        for leaf in leaves:
            toks = store.tokens(leaf)
            if toks and all(any(ch.isalnum() for ch in tok) for tok in toks):
                store.add('E', toks, ' '.join(toks), .04 ** len(toks), temporary)
        surfaces = store.chart.generate(tree, goal='T', limit=1)
    except Exception:
        return None
    finally:
        try:
            store.chart.retract(temporary)
        except Exception:
            pass
    return surfaces[0] if surfaces else None


def realization_kind(view, row, rendered):
    """'extractive' when the answer's native identity comes from the session.

    Meaning-based, not surface-substring based: the bound primary value is a
    native session object (entity/frame already in the kernel from reading),
    realized with its familiar session surface. Anything composed at query
    time (computed scalars, clause reconstructions joining roles, predicate
    names) is 'generative'.
    """
    if row is None or rendered is None or isinstance(rendered, bool):
        return 'generative'
    bindings = dict(getattr(row, 'bindings', ()) or ())
    primary = bindings.get('?answer', getattr(row, 'value', None))
    # Frame/clause answers: bound frame is a session frame.
    if isinstance(primary, str) and primary.startswith('frame:'):
        return 'extractive' if primary in view.k.frames else 'generative'
    # Entity answers: bound native entity from the session kernel.
    if isinstance(primary, str) and primary in view.k.entities:
        return 'extractive'
    if isinstance(primary, tuple):
        return 'extractive' if all(isinstance(x, str) and x in view.k.entities for x in primary) else 'generative'
    return 'generative'


def is_extractive(view, row, rendered):
    return realization_kind(view, row, rendered) == 'extractive'


def tree_proposal_agreement(view, tree, question):
    """Graded (0..2) agreement of a template with independently parsed question
    proposals: operator equivalence and hole-port suitability. Evidence for
    ranking only; it never certifies an answer."""
    language = getattr(view, 'language', None)
    if language is None or not question:
        return 0
    try:
        proposals = list(language.questions(question) or ())
    except Exception:
        proposals = []
    if not proposals:
        return 0
    lex = language.lexicon
    if isinstance(tree, tuple) and tree and tree[0] == QUERY:
        tree = tree[3]
    hole_ports = []
    pred = ''
    if isinstance(tree, tuple) and tree and tree[0] == FRAME:
        pred = '' if is_hole(tree[1]) else _op_surface(view, tree[1])
        for _t, port, val in tree[7]:
            if is_hole(val):
                hole_ports.append(str(port))
    elif isinstance(tree, tuple) and tree and tree[0] == FLUENT:
        pred = str(tree[1])
        hole_ports.append('value')
    elif isinstance(tree, tuple) and tree and tree[0] == TRANS:
        pred = 'become'
        # Transition endpoints answer colour/attribute/value requests.
        hole_ports.extend(('value', 'attribute'))
    request_ports = getattr(lex, 'data', {}).get('request_ports', {}) or {}
    allowed_ports = set()
    for prop in proposals:
        allowed_ports.update(request_ports.get(str(getattr(prop, 'requested', '') or ''), ()) or ())
    port_ok = (not hole_ports) or any(p in allowed_ports for p in hole_ports)
    op_ok = False
    for prop in proposals:
        op = str(getattr(prop, 'operator', '') or '')
        if not op:
            op_ok = True
            break
        allowed = {op}
        allowed.update(str(x) for x in (lex.groups.get(op, ()) or ()))
        try:
            from .grounding import semantic_operator
            canon = str(semantic_operator(view, op))
            allowed.add(canon)
            allowed.update(str(x) for x in (lex.groups.get(canon, ()) or ()))
        except Exception:
            pass
        if not pred:
            continue
        pred_names = {pred} | {str(c) for c, _m in (view.k.operator_meanings(pred) or ())}
        if pred_names & allowed:
            op_ok = True
            break
    return (1 if op_ok else 0) + (1 if port_ok else 0)


def tree_topology(tree):
    """Native node tags used by a template tree (query envelope unwrapped)."""
    if isinstance(tree, tuple) and tree and tree[0] == QUERY:
        tree = tree[3]
    tags = set()

    def walk(node):
        if isinstance(node, tuple):
            if node and isinstance(node[0], str) and node[0].startswith('t:'):
                tags.add(node[0])
            for child in node:
                walk(child)

    walk(tree)
    return frozenset(tags)


def tree_role_score(view, tree):
    """Graded slot-typing score for a template tree against kernel participations."""
    if isinstance(tree, tuple) and tree and tree[0] == QUERY:
        tree = tree[3]
    k = view.k
    known_ops = {str(e.operator) for e in getattr(k, 'events', ())} | \
        {str(f.predicate) for f in getattr(k, 'frames', {}).values()}
    total = 0.0

    def walk(node):
        nonlocal total
        if not isinstance(node, tuple) or not node:
            return
        tag = node[0]
        if tag == FRAME:
            pred = _op_surface(view, node[1]) if not is_hole(node[1]) else ''
            if pred:
                if pred in known_ops:
                    total += 0.5
                else:
                    # Predicate sense typing: graded posterior mass on known operators.
                    _bonus = 0.25
                    try:
                        for _cand, _mass in (k.operator_meanings(pred) or ()):
                            if str(_cand) in known_ops:
                                _bonus = 0.25 + 0.5 * float(_mass)
                                break
                    except Exception:
                        pass
                    total += _bonus
            for _t, port, val in node[7]:
                if is_hole(val):
                    continue
                eid = resolve_entity(view, val, create=False)
                if isinstance(eid, str) and eid in k.entities:
                    try:
                        total += float(k.role_compatibility(pred, str(port), eid))
                    except Exception:
                        total += 0.5
                else:
                    total += 0.25
            for child in node[7]:
                walk(child)
            return
        if tag == FLUENT:
            _t, rel, subj, val = node[0], node[1], node[2], node[3]
            for port, leaf in (('subject', subj), ('value', val)):
                if is_hole(leaf):
                    continue
                eid = resolve_entity(view, leaf, create=False)
                if isinstance(eid, str) and eid in k.entities:
                    try:
                        total += float(k.role_compatibility(str(rel), port, eid))
                    except Exception:
                        total += 0.5
                else:
                    total += 0.25
            return
        for child in node[1:]:
            if isinstance(child, tuple):
                walk(child)

    walk(tree)
    return total


# ------------------------------------------------------------------- lowering

class _Lowerer:
    def __init__(self, view, span_table=None, select_holes=('h0',)):
        self.view = view
        self.span_table = span_table or {}
        self.selected = {hole_var(str(h)) for h in (select_holes or ('h0',))}
        self.hard = []
        self.soft = []
        self.non_wh = []
        self.holes = {}
        self.serial = 0

    def fresh(self, prefix='?ev'):
        self.serial += 1
        return prefix if self.serial == 1 and prefix == '?ev' else f'{prefix}{self.serial}'

    def ref(self, leaf, port, ev_var):
        """Return kernel ref for a leaf; register hole info."""
        if is_hole(leaf):
            var = hole_var(var_name(leaf))
            self.holes[var_name(leaf)] = (var, port, ev_var)
            return var
        if isinstance(leaf, str) and leaf.startswith('@span:'):
            leaf = self.span_table.get(leaf, leaf)
        return leaf

    def grounded(self, leaf):
        resolved = resolve_entity(self.view, leaf, self.span_table, create=False)
        return resolved

    def walk(self, tree):
        validate_tree(tree)
        tag = tree[0]
        if tag == FRAME:
            return self._frame(tree)
        if tag == FLUENT:
            return self._fluent(tree)
        if tag == TRANS:
            return self._trans(tree)
        if tag == EDGE:
            return self._edge(tree)
        if tag == CONTENT:
            return self._content(tree)
        if tag == COMPUTE:
            _t, op, lhs, rhs, out = tree
            def cref(x):
                return hole_var(var_name(x)) if is_hole(x) else x
            self.hard.append(('compute', str(op), cref(lhs), cref(rhs), cref(out)))
            if is_hole(out):
                self.holes[var_name(out)] = (hole_var(var_name(out)), 'compute', None)
            return cref(out)
        if tag == WINDOW:
            _t, rel, subj, val, start_s, stop_s, scope = tree
            start, stop = _opt_int(start_s), _opt_int(stop_s)
            srel = f'{scope}::{rel}' if scope else rel
            sref = self.ref(subj, rel, None)
            vref = self.ref(val, rel, None)
            self.hard.append(('state_window', srel, sref, vref, start if start is not None else '?start', stop if stop is not None else '?stop'))
            return vref
        if tag == ORDINAL:
            _t, subject, index, scope, role, event_ref = tree
            sref = self.ref(subject, role, event_ref)
            self.hard.append(('ordinal', sref, int(index), scope, str(role)))
            return sref
        raise ValueError(f'cannot lower {tag!r}')

    def _frame(self, tree):
        _t, pred_leaf, scope, phase, sign_s, tense, time_s, role_nodes, desc_nodes = tree
        sign, time_ref = int(sign_s), (time_s or None)
        ev = self.fresh('?ev')
        ph = phase if (phase and not is_hole(phase)) else f'?ph{self.serial}'
        self.hard.append(('phase', ev, ph))
        self.hard.append(('polarity', ev, int(sign)))
        if is_hole(pred_leaf):
            pvar = hole_var(var_name(pred_leaf))
            self.holes[var_name(pred_leaf)] = (pvar, 'predicate', ev)
            self.hard.append(('frame', ev, pvar))
        else:
            from .frontier import _operator_names
            pred = _op_surface(self.view, pred_leaf, self.span_table)
            if scope:
                pred = f'{scope}::{pred}'
            term = ('soft', 'frame_op', ev, _operator_names(self.view, pred, 12))
            self.soft.append(term); self.non_wh.append(term)
        if time_ref is not None:
            tref = self.ref(time_ref, 'time', ev)
            if is_hole(time_ref) and tref == '?answer':
                self.hard.append(('frame_role', ev, 'time', tref))
            else:
                term = ('soft', 'frame_role', ev, 'time',
                        tref if is_hole(time_ref) else self.grounded(time_ref))
                self.soft.append(term); self.non_wh.append(term)
        for _rt, port, val in role_nodes:
            rref = self.ref(val, port, ev)
            if is_hole(val):
                if rref == '?answer':
                    self.hard.append(('frame_role', ev, port, rref))
                else:
                    # Secondary/unselected holes are referential, not exact
                    # answer slots: keep them soft so a missing role never
                    # empties the plan or erases the primary answer.
                    term = ('soft', 'frame_role', ev, port, rref)
                    self.soft.append(term); self.non_wh.append(term)
            else:
                term = ('soft', 'frame_role', ev, port, self.grounded(val))
                self.soft.append(term); self.non_wh.append(term)
        for _dt, kind, port, val in desc_nodes:
            if kind == 'shade':
                tgt = self.grounded(val)
                term = ('soft', 'frame_role', ev, 'shade', tgt)
                self.soft.append(term); self.non_wh.append(term)
                _bearer = next((rv for _rt, p, rv in role_nodes if p == port and not is_hole(rv)), None)
                if _bearer is not None:
                    tterm = ('soft', 'frame_role', ev, 'shade_target', self.grounded(_bearer))
                    self.soft.append(tterm); self.non_wh.append(tterm)
            elif kind == 'attribute':
                term = ('soft', 'frame_role', ev, f'{port}_attribute', self.grounded(val))
                self.soft.append(term); self.non_wh.append(term)
            elif kind == 'quantity':
                amount, _unit = val
                from .frontier import _scalar_id
                sid = _scalar_id(self.view, str(amount), self.view.language)
                if sid is not None:
                    term = ('soft', 'frame_role', ev, 'amount', sid)
                    self.soft.append(term); self.non_wh.append(term)
                else:
                    try:
                        fnum = float(self.view.language.scalar(str(amount)))
                    except Exception:
                        continue
                    term = ('soft', 'scalar', ev, str(fnum))
                    self.soft.append(term); self.non_wh.append(term)
        return ev

    def _fluent(self, tree):
        _t, rel, subj, val, scope, sign_s, bounded_s, start_s, end_s = tree
        sign, bounded = int(sign_s), bounded_s == '1'
        start, end = _opt_int(start_s), _opt_int(end_s)
        srel = f'{scope}::{rel}' if scope else rel
        sref = self.ref(subj, 'subject', None)
        vref = self.ref(val, 'value', None)
        if not is_hole(subj):
            sref = self.grounded(subj)
        if not is_hole(val):
            vref = self.grounded(val)
        if sign < 0:
            # One signed term only: never a positive state conjoined with its
            # own negation. Negative state witnesses come from the kernel's
            # denied-state channel; interval bounds are not projected onto it.
            self.hard.append(('not', ('state', srel, sref, vref)))
            return vref if is_hole(val) else sref
        if bounded or start is not None or end is not None:
            self.hard.append(('state_window', srel, sref, vref,
                              start if start is not None else '?start', end if end is not None else '?stop'))
            return vref if is_hole(val) else sref
        if is_hole(subj) or is_hole(val):
            self.hard.append(('state', srel, sref, vref))
        else:
            term = ('soft', 'state', srel, sref, vref)
            self.soft.append(term); self.non_wh.append(term)
        return vref if is_hole(val) else sref

    def _trans(self, tree):
        _t, rel, bearer, from_val, to_val, scope, _sign_s, _after = tree
        srel = f'{scope}::{rel}' if scope else rel
        bref = self.ref(bearer, 'subject', None)
        if not is_hole(bearer):
            bref = self.grounded(bearer)
        fref = self.ref(from_val, 'from', None)
        if not is_hole(from_val):
            fref = self.grounded(from_val)
        tref = self.ref(to_val, 'to', None)
        if not is_hole(to_val):
            tref = self.grounded(to_val)
        # An unselected endpoint hole is an open obligation, not a hard
        # requirement: asking the to-value must not demand a known from-value.
        from_live = (not is_hole(from_val)) or fref in self.selected
        to_live = (not is_hole(to_val)) or tref in self.selected
        if from_live:
            self.hard.append(('boundary_state', srel, bref, fref, 'initial'))
        if to_live:
            self.hard.append(('boundary_state', srel, bref, tref, 'final'))
        if not from_live and not to_live:
            self.hard.append(('state', srel, bref, '?transient_value'))
        return tref if to_live else fref if from_live else bref

    def _edge(self, tree):
        _t, kind, cause_t, effect_t, direction = tree
        cref = self.walk(cause_t)
        eref = self.walk(effect_t)
        if is_hole(kind):
            kvar = hole_var(var_name(kind))
            self.holes[var_name(kind)] = (kvar, 'relation', eref)
            kref = kvar
        else:
            kref = str(kind)
        self.hard.append(('causal_link', cref, eref, kref, int(direction)))
        return cref

    def _content(self, tree):
        _t, parent_t, child_t, _mode, _fact = tree
        pref = self.walk(parent_t)
        cref = self.walk(child_t)
        self.hard.append(('content_frame', pref, cref))
        return pref


def lower_query(view, tree, select_holes=('h0',), mode='bind', aggregation=None, span_table=None):
    """Lower a template tree + envelope to (FrontierPlan, holes_map)."""
    from .frontier import FrontierPlan
    lw = _Lowerer(view, span_table, select_holes)
    root_ref = lw.walk(tree)
    # Only hard-bound holes can be selected outputs. Soft-only holes still
    # participate as probes (and appear in row bindings when satisfied), but an
    # unbound select would make native execution reject the whole row.
    hard_vars = {tok for t in lw.hard for tok in t[1:]
                 if isinstance(tok, str) and tok.startswith('?')}
    select_vars = tuple(hole_var(h) for h in select_holes if hole_var(h) in hard_vars)
    if not select_vars and select_holes:
        select_vars = (hole_var(select_holes[0]),)
    if mode == 'polar':
        select_vars = (root_ref,) if isinstance(root_ref, str) and root_ref.startswith('?') else ('?answer',)
    phase_expected = ''
    for t in lw.hard:
        if len(t) == 3 and t[0] == 'phase' and isinstance(t[2], str) and not t[2].startswith('?'):
            phase_expected = t[2]
            break
    wh_port = 'value'
    primary = lw.holes.get(select_holes[0]) if select_holes else None
    if primary:
        wh_port = primary[1]
    plan = QueryPlan(select_vars, tuple(dict.fromkeys(lw.hard)),
                     aggregation=aggregation,
                     answer_shape='entity_set' if len(select_vars) > 1 else 'scalar',
                     soft=tuple(dict.fromkeys(lw.soft)))
    fp = FrontierPlan(plan, 'truth' if mode == 'polar' else 'object', wh_port,
                      tuple(dict.fromkeys(lw.non_wh)), phase_expected, 'unified-template',
                      False, root_ref if isinstance(root_ref, str) else '?ev',
                      mode == 'polar', False, None, None, True)
    return fp, lw.holes


def execute_template(view, tree, select_holes=('h0',), mode='bind', aggregation=None,
                     question='', span_table=None, config=None):
    """Execute a unified template against a view kernel (graded + strict attempt)."""
    from .decision import Decision
    from .frontier import (FrontierConfig, _render_value, _coverage_key, _certify_strict,
                           _person_requested, _person_evidenced)
    from .journal import digest
    from .logic import obligations_covered
    if isinstance(tree, tuple) and tree and tree[0] == QUERY:
        mode = str(tree[1])
        select_holes = tuple(tree[2].split(',')) if tree[2] else ('h0',)
        tree = tree[3]
    cfg = config or FrontierConfig()
    fp, holes = lower_query(view, tree, select_holes, mode, aggregation, span_table)
    semantic_hash = getattr(view, 'semantic_hash', '')
    program = (fp.plan.constraints,)
    plan_hash = digest([(fp.plan.constraints, fp.plan.soft)])

    if mode == 'polar':
        rows = [r for r in view.k.solve_partial(fp.plan) if not r.truncated]
        if not rows:
            return Decision('unknown', None, missing=('no native witness',),
                            semantic_hash=semantic_hash, program=program, plan_hash=plan_hash,
                            route='unified-template')
        pos = [r for r in rows if not any(s == 'violated' for _t, s in (r.coverage or ()))]
        clean = [r for r in pos if not any(s == 'unknown' for _t, s in (r.coverage or ()))]
        if clean:
            return Decision('hypothesis', True, alternatives=(False,),
                            missing=('proof incomplete',), semantic_hash=semantic_hash,
                            program=program, plan_hash=plan_hash, route='unified-template',
                            probabilities=((True, float(clean[0].probability or 0.)),),
                            term_coverage=tuple(clean[0].coverage or ()))
        if pos:
            best = min(pos, key=lambda r: _coverage_key(r.coverage or ()))
            return Decision('hypothesis', True, alternatives=(False,),
                            missing=('unresolved polar terms',), semantic_hash=semantic_hash,
                            program=program, plan_hash=plan_hash, route='unified-template',
                            probabilities=((True, float(best.probability or 0.)),),
                            term_coverage=tuple(best.coverage or ()))
        # Every constructed row is refuted on a grounded term: report the
        # negation honestly as contradicted (never as true).
        best = min(rows, key=lambda r: _coverage_key(r.coverage or ()))
        return Decision('contradicted', False, alternatives=(True,),
                        missing=('refuted candidate',), semantic_hash=semantic_hash,
                        program=program, plan_hash=plan_hash, route='unified-template',
                        probabilities=((False, float(best.probability or 0.)),),
                        term_coverage=tuple(best.coverage or ()))

    try:
        raw = view.k.solve_partial(fp.plan)
    except Exception:
        raw = ()
    rows = [r for r in raw if not r.truncated]
    saw_truncated = len(rows) != len(raw)

    def _trunc(missing):
        missing = tuple(missing or ())
        if saw_truncated and 'incomplete exploration' not in missing:
            missing = missing + ('incomplete exploration',)
        return missing

    if not rows:
        return Decision('unknown', None, missing=_trunc(('no native candidate',)),
                        semantic_hash=semantic_hash, program=program, plan_hash=plan_hash,
                        truncated=saw_truncated, route='unified-template')

    def hole_bindings(row):
        bound = dict(row.bindings or ())
        return tuple((h, bound[hole_var(h)]) for h in select_holes
                     if hole_var(h) in bound)

    def render_row(row):
        if len(select_holes) == 1:
            _primary = holes.get(select_holes[0])
            if _primary and _primary[1] == 'predicate':
                _b = dict(row.bindings or ())
                _frame_ref = _b.get(_primary[2])
                _pred_name = _b.get('?answer')
                if isinstance(_frame_ref, str):
                    _disp = str(view.display(_frame_ref))
                    if _disp and _disp != _frame_ref and not _disp.startswith('frame:'):
                        return _disp
                    _fr = view.k.frames.get(_frame_ref)
                    if _fr is not None:
                        _roles = dict(_fr.roles)
                        _gtree = frame(str(_pred_name) if _pred_name else str(_fr.predicate),
                                       {p: str(view.display(v)) for p, v in _roles.items()})
                        _gen = generate_clause(view, _gtree)
                        if _gen:
                            return _gen
                        _parts = []
                        _actor = _roles.get('actor')
                        if _actor:
                            _parts.append(str(view.display(_actor)))
                        if _pred_name:
                            _parts.append(str(_pred_name))
                        for _port in ('item', 'to', 'location', 'origin', 'result', 'value', 'attribute', 'color'):
                            if _roles.get(_port):
                                _parts.append(str(view.display(_roles[_port])))
                        if _parts:
                            return ' '.join(_parts)
                return str(_pred_name) if _pred_name is not None else _render_value(view, row, fp)
            return _render_value(view, row, fp)
        parts = []
        b = dict(row.bindings or ())
        for h in select_holes:
            var = hole_var(h)
            val = b.get(var)
            if val is None:
                continue
            parts.append(str(view.display(val)))
        conj = ''
        try:
            conj = view.language.lexicon.joiner_form('conj', exclude=('alternative', 'contrast', 'consequence'))
        except Exception:
            pass
        joined = (parts[0] + ' ' + conj + ' ' + parts[1]) if len(parts) == 2 and conj else ', '.join(parts)
        return joined

    by_value = {}
    clean_values = {}
    _person_req = _person_requested(view, question)
    for row in rows:
        cov = tuple(row.coverage or ())
        key = _coverage_key(cov)
        _binds = dict(row.bindings or ())
        _raw_ans = _binds.get('?answer', row.value)
        _type_ok = (not _person_req) or _person_evidenced(view, _raw_ans)
        if not _type_ok:
            key = (key[0], key[1], key[2] + 1)
        rendered = render_row(row)
        if not rendered:
            continue
        rec = {'key': key, 'mass': float(row.probability or 0.), 'plan': fp, 'row': row,
               'cov': cov, 'non_wh': fp.non_wh_terms, 'type_ok': _type_ok,
               'ev_id': dict(row.bindings or ()).get(fp.ev_var), 'value': rendered}
        slot = by_value.setdefault(rendered, {})
        dk = tuple(sorted(dict(row.bindings or ()).items(), key=lambda kv: str(kv[0])))
        if dk not in slot or (rec['key'], -rec['mass']) < (slot[dk]['key'], -slot[dk]['mass']):
            slot[dk] = rec
        if cov and all(s == 'satisfied' for _t, s in cov) and fp.non_wh_terms \
                and _type_ok and obligations_covered(cov, fp.non_wh_terms):
            clean_values.setdefault(rendered, {})[dk] = rec

    ranked = []
    for value, slot in by_value.items():
        recs = list(slot.values())
        bt = min(r['key'] for r in recs)
        tr = [r for r in recs if r['key'] == bt]
        mass = max(r['mass'] for r in tr)
        br = max(tr, key=lambda r: r['mass'])
        ranked.append((bt[0], bt[1], bt[2],
                       0 if realization_kind(view, br['row'], value) == 'extractive' else 1,
                       -mass, str(value), {**br, 'value': value}))
    if not ranked:
        return Decision('unknown', None, missing=_trunc(('no native candidate',)),
                        semantic_hash=semantic_hash, program=program, plan_hash=plan_hash,
                        truncated=saw_truncated, route='unified-template')
    ranked.sort(key=lambda x: (x[0], x[1], x[2], x[3], x[4], x[5]))
    best = ranked[0]
    best_rec = best[6]
    if best[0] > 0:
        return Decision('unresolved', None,
                        alternatives=tuple(r[6]['value'] for r in ranked[:4]),
                        missing=_trunc(('contradicted candidate',)), semantic_hash=semantic_hash,
                        program=program, plan_hash=plan_hash, route='unified-template',
                        truncated=saw_truncated, term_coverage=best_rec['cov'])
    if len(clean_values) == 1 and best_rec['value'] in clean_values and not saw_truncated:
        cert = _certify_strict(view, question, best_rec, cfg, clean_values)
        if cert is not None:
            from dataclasses import replace as _dc_replace
            return _dc_replace(cert, probabilities=((cert.value, float(best_rec.get('mass') or 0.)),),
                                probes=tuple(fp.plan.soft),
                                hole_bindings=hole_bindings(best_rec['row']))
    unknown_ports = []
    for term, status in best_rec['cov']:
        if status == 'unknown' and len(term) >= 4:
            unknown_ports.append(str(term[3]) if term[1] in ('frame_role', 'role')
                                 else str(term[1]))
    missing = _trunc(tuple(dict.fromkeys(unknown_ports)) or (
        ('proof incomplete',) if best[2] == 0 else ('unresolved dependency',)))
    if _person_req and not best_rec.get('type_ok', True):
        missing = tuple(missing) + ('person type',)
    return Decision('hypothesis', best_rec['value'],
                    alternatives=tuple(r[6]['value'] for r in ranked[1:5]),
                    missing=missing, semantic_hash=semantic_hash,
                    program=program, plan_hash=plan_hash, route='unified-template',
                    probabilities=((best_rec['value'], float(best_rec.get('mass') or 0.)),),
                    term_coverage=best_rec['cov'], probes=tuple(fp.plan.soft),
                    hole_bindings=hole_bindings(best_rec['row']), truncated=saw_truncated)
