"""Symmetric frontier compilation and graded execution over native meanings.

Questions compile to native multi-operator QueryPlans. Polarity, scope and the
exact answer slot stay hard kernel terms; operator identity and non-answer role
fillers are three-valued soft terms over native events and frames. Compiler
multi-event, state, causal, temporal, content, path, compute, ordinal and
aggregation topologies are retained rather than filtered to flat single-event
plans. Symmetric proposal/construction candidates compete alongside them,
with ambiguous referents expanded into one candidate per retained referent
and descriptors decomposed into shade, attribute and quantity soft terms.
"""
import json
import math
import re
from dataclasses import dataclass, asdict, fields, replace as _dc_replace
from itertools import product as _cartesian
from pathlib import Path

from .nucleus import QueryPlan
from .logic import obligations_covered
from .frames import from_constructions, from_question_proposals, wh_port_candidates

WH_KNOWN_PORTS = ('actor', 'item', 'to', 'location', 'origin', 'time', 'amount', 'value')
_EXTENDED_PORTS = ('instrument', 'purpose', 'manner', 'companion', 'owner',
                   'before', 'after', 'relation', 'attribute', 'color', 'modifier')


@dataclass(frozen=True)
class FrontierConfig:
    max_candidates: int = 12
    max_plans: int = 48
    wh_ports_per_cand: int = 3
    ops_per_plan: int = 12
    lexical_min_similarity: float = 0.15
    lexical_floor_mass: float = 0.25
    fallback_min_score: float = 0.25
    fallback_enabled: bool = False
    prefer_structural_unknown: bool = True
    max_referent_options: int = 4

    def to_dict(self):
        return asdict(self)


def load_frontier_config(path=None):
    if path is None:
        return FrontierConfig()
    data = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    fields_d = data.get('config', data)
    allowed = {f.name for f in fields(FrontierConfig)}
    clean = {k: v for k, v in fields_d.items() if k in allowed}
    return FrontierConfig(**clean)


@dataclass(frozen=True)
class FrontierPlan:
    plan: QueryPlan
    ask_kind: str
    wh_port: str
    non_wh_terms: tuple
    phase_expected: str = ''
    source_id: str = ''
    blocked: bool = False
    ev_var: str = '?ev'
    polar: bool = False
    negate: bool = False
    ordinal_index: int | None = None
    opposite_constraints: tuple | None = None
    primary_wh: bool = True


def _is_var(token):
    return isinstance(token, str) and token.startswith('?')


def _coverage_key(coverage):
    viol = sat = unk = 0
    for _t, status in (coverage or ()):
        if status == 'violated':
            viol += 1
        elif status == 'satisfied':
            sat += 1
        else:
            unk += 1
    return (viol, -sat, unk)


def _question_sign(cand):
    return int(cand.polarity if cand.polarity in (-1, 1) else 1)


def _resolve_one(view, surface):
    if view is None:
        return ()
    try:
        return tuple(view.resolve(surface, False) or ())
    except Exception:
        return ()


def _scalar_id(view, amount_surface, language):
    try:
        value = language.scalar(amount_surface)
    except Exception:
        return None
    if value is None:
        return None
    for eid, number in getattr(view.k, 'scalars', {}).items():
        if number == value:
            return eid
    return None


class _SkipLexical(Exception):
    pass


def _operator_names(view, op_name, limit, extra=()):
    """Operator candidate list from the operator itself and curriculum groups.

    Scoped native operators (``context::op``) keep their exact scope prefix on
    every declared equivalence so scope never relaxes when operator identity
    becomes a soft term.
    """
    lex = getattr(getattr(view, 'language', None), 'lexicon', None)
    text = str(op_name)
    ctx = ''
    root = text
    if '::' in text:
        ctx, root = text.split('::', 1)
    names = [text]
    eqs = set()
    if lex is not None:
        groups = getattr(lex, 'groups', {}) or {}
        eqs.update(str(x) for x in (groups.get(root, ()) or ()))
        eqs.update(str(x) for x in (groups.get(text, ()) or ()))
        lemma_root = str(getattr(lex, 'lemma', {}).get(root, root))
        if lemma_root != root:
            eqs.update(str(x) for x in (groups.get(lemma_root, ()) or ()))
    kernel = getattr(view, 'k', None)
    if kernel is not None:
        for base in (text, root):
            try:
                for cand, _mass in (kernel.operator_meanings(str(base)) or ()):
                    if cand and str(cand) != str(base):
                        eqs.add(str(cand))
            except Exception:
                pass
    # LexicalSpace sense factors (Step 6): graded distributional posteriors
    # from the language's own lexical space, plus kernel-attested operators
    # whose posteriors point back to the queried operator. Soft-only bridges;
    # never hard aliases. (Morphological neighbour expansion was tried and
    # reverted: it pollutes soft lists with unattested stems.)
    ordered_extra = []
    try:
        # Lexical bridging is opt-in via unified views: on the default frontier
        # path its diffuse posteriors measurably demote correct explanations.
        if not getattr(view, '_unified', False):
            raise _SkipLexical
        language = getattr(view, 'language', None)
        _priors = getattr(language, 'lexical_operator_priors', None)
        if _priors is not None:
            for base in (text, root):
                try:
                    _post = _priors([str(base)], limit=12, min_similarity=0.15, floor_mass=0.25) or {}
                except TypeError:
                    _post = _priors([str(base)]) or {}
                for _form, _cands in _post.items():
                    for _cand, _mass in (_cands or ()):
                        if _cand and str(_cand) not in ordered_extra:
                            ordered_extra.append(str(_cand))
            if kernel is not None:
                _ops = tuple(sorted({str(e.operator) for e in getattr(kernel, 'events', ())}
                                    | {str(f.predicate) for f in getattr(kernel, 'frames', {}).values()}))
                _cache = getattr(language, '_lex_bridge_cache', None)
                if _cache is None:
                    _cache = {}
                    try:
                        language._lex_bridge_cache = _cache
                    except Exception:
                        _cache = None
                _key = (root, _ops)
                _hit = _cache.get(_key) if _cache is not None else None
                if _hit is None:
                    _hit = []
                    if _ops:
                        try:
                            _all = _priors(list(_ops), limit=12, min_similarity=0.15, floor_mass=0.25) or {}
                        except TypeError:
                            _all = {}
                        for _kop, _cands in _all.items():
                            if any(str(c) == root for c, _m in (_cands or ())):
                                _hit.append(str(_kop))
                    if _cache is not None:
                        _cache[_key] = tuple(_hit)
                for _kop in _hit:
                    if _kop not in ordered_extra:
                        ordered_extra.append(_kop)
    except Exception:
        ordered_extra = []
    for _cand in ordered_extra:
        if _cand and _cand not in names and '::' not in _cand:
            names.append(f'{ctx}::{_cand}' if ctx else _cand)
    for eq in sorted(eqs):
        if not eq or (ctx and '::' in eq):
            continue
        full = f'{ctx}::{eq}' if ctx else eq
        if full not in names:
            names.append(full)
    cap = max(1, int(limit or 1))
    return ','.join(names[:cap])
    for name in extra:
        eqs.add(str(name))
    for eq in sorted(eqs):
        if not eq or (ctx and '::' in eq):
            continue
        full = f'{ctx}::{eq}' if ctx else eq
        if full not in names:
            names.append(full)
    cap = max(1, int(limit or 1))
    return ','.join(names[:cap])


def _pos_ns(term, explicit_phase):
    """Position -> event-ID ('ev') or frame-ID ('fr') namespace for a kernel term."""
    if not term:
        return {}
    kind = term[0]
    if kind == 'not' and len(term) == 2 and term[1]:
        return _pos_ns(term[1], explicit_phase)
    if kind in ('event', 'role', 'participant'):
        return {1: 'ev'}
    if kind in ('frame', 'frame_role', 'phase', 'polarity'):
        return {1: 'fr'}
    if kind == 'content':
        return {1: 'ev', 2: 'fr'}
    if kind == 'content_frame':
        return {1: 'fr', 2: 'fr'}
    if kind in ('content_predicate', 'content_link'):
        return {1: 'ev', 2: 'fr'}
    if kind in ('stamp', 'path', 'path_qualifier', 'ordinal_event', 'aspect'):
        return {1: 'ev'}
    if kind == 'peer':
        return {1: 'fr' if (len(term) > 1 and term[1] in explicit_phase) else 'ev'}
    if kind == 'causal_link':
        return {1: 'fr', 2: 'fr'}
    if kind == 'cause':
        return {1: 'ev', 2: 'ev'}
    return {}


def _var_ns_map(terms, soft):
    explicit_phase = {t[1] for t in terms if len(t) == 3 and t[0] == 'phase'}
    out = {}
    for t in terms:
        for pos, ns in _pos_ns(t, explicit_phase).items():
            if pos < len(t) and _is_var(t[pos]):
                out.setdefault(t[pos], set()).add(ns)
    for s in soft:
        if len(s) < 3 or s[0] != 'soft':
            continue
        if s[1] in ('op', 'role', 'label_role') and _is_var(s[2]):
            out.setdefault(s[2], set()).add('ev')
        elif s[1] in ('frame_op', 'frame_role', 'frame_label', 'frame_phase') and _is_var(s[2]):
            out.setdefault(s[2], set()).add('fr')
    return out


def _descriptor_terms(language, view, ev_var, sp, port, filler_id=None, role_kind='frame_role'):
    """Separate soft shade, attribute and quantity terms from native roles."""
    out = []
    for shade in sp.shades:
        shade_ids = _resolve_one(view, shade)
        if len(shade_ids) == 1:
            out.append(('soft', role_kind, ev_var, 'shade', shade_ids[0]))
            if filler_id is not None:
                out.append(('soft', role_kind, ev_var, 'shade_target', filler_id))
    for attr in sp.attributes:
        attr_ids = _resolve_one(view, attr)
        if len(attr_ids) == 1:
            out.append(('soft', role_kind, ev_var, port + '_attribute', attr_ids[0]))
    for amount_surface, _unit in sp.quantities:
        amount_id = _scalar_id(view, amount_surface, language)
        if amount_id is not None:
            out.append(('soft', role_kind, ev_var, 'amount', amount_id))
    return tuple(out)


def _candidate_op_soft(language, view, cand, cfg):
    op_names = []
    for lemma, _ in cand.operators[:4]:
        name = str(lemma or '').strip()
        if not name:
            continue
        for full in _operator_names(view, name, cfg.ops_per_plan).split(','):
            if full and full not in op_names:
                op_names.append(full)
    op_names = op_names[:max(1, cfg.ops_per_plan)]
    soft = []
    if op_names:
        soft.append(('soft', 'frame_op', '?ev', ','.join(op_names)))
    if cand.phase:
        soft.append(('soft', 'frame_phase', '?ev', cand.phase))
    return tuple(soft), tuple(op_names)


def _port_branch_options(language, view, sp, port, op_names, passage_text, cfg):
    """One option tuple (branch_soft_terms, blocked) per retained referent/branch.

    Ambiguous surfaces branch one option per retained referent entity and never
    fall back to a bare-head label. Unresolved common nouns degrade to a soft
    label penalty while retaining their decomposed descriptor terms; unseen
    proper referents block the candidate.
    """
    desc_for = lambda fid: _descriptor_terms(
        language, view, '?ev', sp, port, filler_id=fid, role_kind='frame_role')
    if sp.head_lemma in op_names and len(sp.surface.split()) <= 1 and port not in ('actor', 'item'):
        return (((), False),)
    ids = _resolve_one(view, sp.surface)
    if not ids and sp.head_lemma and sp.head_lemma != sp.surface:
        ids2 = _resolve_one(view, sp.head_lemma)
        if len(ids2) == 1:
            ids = ids2
    if len(ids) >= 1:
        keep = ids[:max(1, cfg.max_referent_options)]
        return tuple(
            ((('soft', 'frame_role', '?ev', port, rid),) + desc_for(rid), False)
            for rid in keep)
    blocked = bool(sp.proper and sp.surface.casefold() not in passage_text)
    label = sp.head_lemma if sp.head_lemma else sp.surface
    terms = (('soft', 'frame_label', '?ev', port, label),) + desc_for(None)
    return ((terms, blocked),)


def _non_wh_ports(cand, wh_port):
    for port, spans in cand.roles:
        if port == wh_port:
            continue
        if port not in WH_KNOWN_PORTS and port not in _EXTENDED_PORTS:
            continue
        if not spans:
            continue
        yield port, spans[0]


def _role_terms_for_candidate(language, view, cand, wh_port, passage_text, cfg):
    op_soft, op_names = _candidate_op_soft(language, view, cand, cfg)
    sel_soft = list(op_soft)
    blocked = False
    for port, sp in _non_wh_ports(cand, wh_port):
        options = _port_branch_options(
            language, view, sp, port, op_names, passage_text, cfg)
        terms, is_blocked = options[0]
        sel_soft.extend(terms)
        blocked = blocked or is_blocked
    soft = tuple(dict.fromkeys(sel_soft))
    return soft, soft, blocked


def candidate_plans_for(view, cand, passage_text, cfg):
    """Frontier plans for one FrameCandidate with per-referent branching."""
    language = view.language
    occupied = {p for p, _ in cand.roles}
    wh_ports = wh_port_candidates(language, cand.ask_kind, occupied)
    op_soft, op_names = _candidate_op_soft(language, view, cand, cfg)
    out = []
    max_branches = max(1, int(cfg.max_candidates))
    for wh_index, wh_port in enumerate(wh_ports[:cfg.wh_ports_per_cand]):
        choices = []
        for port, sp in _non_wh_ports(cand, wh_port):
            choices.append(_port_branch_options(
                language, view, sp, port, op_names, passage_text, cfg))
        combos = _cartesian(*choices) if choices else ((),)
        for index, combo in enumerate(combos):
            if index >= max_branches:
                break
            sel_soft = [t for terms, _b in combo for t in terms]
            blocked = any(b for _terms, b in combo)
            soft = tuple(dict.fromkeys((*op_soft, *sel_soft)))
            constraints = (
                ('phase', '?ev', '?ph'),
                ('polarity', '?ev', _question_sign(cand)),
                ('frame_role', '?ev', wh_port, '?answer'),
            )
            plan = QueryPlan(('?answer',), constraints, soft=soft, answer_shape=(
                'entity' if cand.ask_kind in ('object', 'person') else 'scalar'))
            out.append(FrontierPlan(plan, cand.ask_kind, wh_port, soft, cand.phase,
                                    cand.identity, blocked, ev_var='?ev',
                                    primary_wh=(wh_index == 0)))
    return tuple(out)


def compiler_request_plan(view, req, config=None, blocked_unknown=False, blocked_surfaces=()):
    """Convert one native Compiler Request into a frontier FrontierPlan.

    Hard kernel terms: sign/polarity, scope (in operator/relation strings and
    ``not`` constraints), chronology/state/qualified/path/content/causal and
    compute constraints, and the exact answer slot. Soft terms: operator
    identity (``soft op`` in event space, ``soft frame_op`` in frame space, with
    curriculum equivalences) and non-answer role fillers (``soft role``,
    ``soft participant``, ``soft frame_role``). Non-answer scalar-bound amount
    pairs decompose into soft ``scalar`` quantity checks. Variable event/frame
    references are always hard-bound in their own ID namespace so no hard join
    mixes event IDs with ``frame:`` IDs.
    """
    cfg = config or FrontierConfig()
    plan = req.plan
    select = tuple(plan.select)
    select_vars = {x for x in select if _is_var(x)}
    compute_inputs = set()
    compute_outputs = set()
    for t in plan.constraints:
        if t and t[0] == 'compute' and len(t) == 5:
            for x in t[2:4]:
                if _is_var(x):
                    compute_inputs.add(x)
            if _is_var(t[4]):
                compute_outputs.add(t[4])
    required_hard_vars = select_vars | (compute_inputs - compute_outputs)

    def _token_count(var):
        def walk(x):
            if isinstance(x, (tuple, list)):
                return sum(walk(y) for y in x)
            return 1 if x == var else 0
        return sum(walk(t) for t in plan.constraints)

    hard = []
    # Preserve Compiler's own native soft terms (e.g. label_role) alongside
    # the converted operator/role/descriptor soft terms below; they are
    # three-valued evidence in the same partial executor, never hard joins.
    soft = [t for t in plan.soft if t and t[0] == 'soft']
    non_wh = list(soft)
    softened_refs = set()
    consumed = set()
    ns_map = _var_ns_map(plan.constraints, plan.soft)

    for idx, t in enumerate(plan.constraints):
        if idx in consumed or not t:
            continue
        kind = t[0]
        if kind == 'scalar' and len(t) == 3 and _is_var(t[1]) and t[1] not in compute_inputs:
            var = t[1]
            pair_idx = next((
                j for j, u in enumerate(plan.constraints)
                if j != idx and u and len(u) == 4
                and u[0] in ('role', 'participant')
                and u[2] == 'amount' and u[3] == var), None)
            if (pair_idx is not None and _token_count(var) == 2
                    and isinstance(t[2], (int, float)) and not isinstance(t[2], bool)):
                r = plan.constraints[pair_idx]
                ev_ref = r[1]
                term = ('soft', 'scalar', ev_ref, str(t[2]))
                soft.append(term)
                non_wh.append(term)
                consumed.update((idx, pair_idx))
                continue
            hard.append(t)
            continue

        if kind in ('event', 'frame') and len(t) == 3 and not _is_var(t[2]) and t[2] != '*':
            ref, op_name = t[1], str(t[2])
            skind = 'op' if kind == 'event' else 'frame_op'
            term = ('soft', skind, ref, _operator_names(view, op_name, cfg.ops_per_plan))
            soft.append(term)
            non_wh.append(term)
            softened_refs.add(ref)
            continue

        if kind in ('role', 'participant', 'frame_role') and len(t) == 4:
            ev_ref, port, filler = t[1], t[2], t[3]
            # In a polar question every grounded participant is part of the
            # proposition tested (logic.conditional_factors doctrine), so it
            # stays hard; only operator identity remains soft.
            if filler in required_hard_vars or filler == '?answer' or req.polar:
                hard.append(t)
            else:
                skind = 'role' if kind == 'role' else kind
                term = ('soft', skind, ev_ref, port, filler)
                soft.append(term)
                non_wh.append(term)
                softened_refs.add(ev_ref)
            continue

        if kind == 'state' and len(t) == 4:
            rel, sub, val = t[1], t[2], t[3]
            if (not _is_var(sub)) and sub not in required_hard_vars and val not in required_hard_vars:
                term = ('soft', 'state', rel, sub, val)
                soft.append(term)
                non_wh.append(term)
                continue
            hard.append(t)
            continue

        hard.append(t)

    if req.polar and soft:
        # Promote uniquely resolvable label restrictions to hard participants
        # for the proposition being tested; ambiguous/empty labels stay soft
        # (empty proper domains are blocked separately).
        try:
            from .logic import _entity_has_label, _soft_singularizer
            _sing = _soft_singularizer(view.k)
            _kept = []
            for _t in soft:
                if _t[1] == 'label_role' and len(_t) == 5:
                    _ids = [eid for eid in view.k.entities
                            if _entity_has_label(view.k, eid, _t[4], _sing)]
                    if len(_ids) == 1:
                        hard.append(('role', _t[2], _t[3], _ids[0]))
                        continue
                _kept.append(_t)
            soft = _kept
        except Exception:
            pass

    def _hard_vars(terms):
        found = set()
        def visit(x):
            if isinstance(x, (tuple, list)):
                for y in x:
                    visit(y)
            elif _is_var(x):
                found.add(x)
        for t in terms:
            visit(t)
        return found

    hard_bound_vars = _hard_vars(hard) | compute_outputs

    def _add_binder(ref):
        namespaces = ns_map.get(ref, set())
        ns = 'fr' if namespaces == {'fr'} else 'ev'
        if ns == 'ev':
            hard.append(('event', ref, '*'))
        else:
            hard.append(('polarity', ref, -1 if req.negate else 1))
            hard.append(('phase', ref, f'?ph_frontier_{len(hard)}'))
        hard_bound_vars.add(ref)

    for ref in sorted(softened_refs, key=str):
        if _is_var(ref) and ref not in hard_bound_vars:
            _add_binder(ref)

    # Every selected variable not already bound by the hard join or by a compute
    # equation gets a domain binder. Compute outputs are arithmetic values, never
    # event/frame identities, so they must never receive an event binder.
    for var in sorted(select_vars):
        if var not in hard_bound_vars and var not in compute_outputs:
            _add_binder(var)

    hard_tuple = tuple(dict.fromkeys(hard))
    soft_tuple = tuple(dict.fromkeys(soft))
    non_wh_tuple = tuple(dict.fromkeys(non_wh))
    if not hard_tuple:
        return None

    wh_port = ''
    ev_var = ''
    for t in hard_tuple:
        if len(t) == 4 and t[0] in ('role', 'participant', 'frame_role') and t[3] in select_vars:
            wh_port = str(t[2])
            ev_var = str(t[1])
            break
    if not ev_var:
        for t in plan.constraints:
            if len(t) >= 4 and t[0] in ('state', 'historical_state', 'boundary_state', 'qualified') \
                    and '?answer' in t[1:] and t[1] != '?answer':
                wh_port = str(t[1]).split('::')[-1]
                break
    if not ev_var:
        for ref in sorted(softened_refs, key=str):
            if _is_var(ref):
                ev_var = str(ref)
                break
    if not ev_var:
        for var in sorted(select_vars):
            ev_var = str(var)
            break

    phase_expected = next((
        str(t[2]) for t in hard_tuple
        if len(t) == 3 and t[0] == 'phase' and t[1] == ev_var and not _is_var(t[2])), '')

    opp_constraints = None
    if req.polar:
        try:
            opp = req.opposite()
            if opp is not None:
                opp_constraints = tuple(opp.constraints)
        except Exception:
            opp_constraints = None

    qplan = QueryPlan(select, hard_tuple, aggregation=plan.aggregation,
                      answer_shape=plan.answer_shape, soft=soft_tuple)
    blocked = bool(blocked_unknown)
    if blocked_surfaces and not blocked:
        _surfs = {str(x).casefold() for x in blocked_surfaces}
        try:
            from .logic import _entity_has_label, _soft_singularizer
            _sing = _soft_singularizer(view.k)
            def _label_domain(label):
                return any(_entity_has_label(view.k, eid, label, _sing)
                           for eid in view.k.entities)
        except Exception:
            _label_domain = lambda label: True
        for _t in soft_tuple:
            if _t[1] == 'label_role' and str(_t[4]).casefold() in _surfs \
                    and not _label_domain(str(_t[4])):
                blocked = True
                break
        if req.polar and _surfs and any(
                str(_t[4]).casefold() in _surfs for _t in soft_tuple if _t[1] == 'label_role'
                and not _label_domain(str(_t[4]))):
            blocked = True
    return FrontierPlan(
        qplan, 'truth' if req.polar else str(plan.answer_shape or ''),
        wh_port, non_wh_tuple, phase_expected, 'compiler',
        blocked, ev_var or '?ev', bool(req.polar), bool(req.negate),
        req.ordinal, opp_constraints)


def dependent_port_variants(view, fp, cfg=None):
    """Rival plans opening an owned dependent subpath of the answer port.

    A request for ``P`` must also be able to address ``P/<dep>`` (modifier,
    landmark, possessor, ...) while retaining the owner value at ``P`` as a
    hard sibling. Bounded; never flattens the dependent to its head.
    """
    cfg = cfg or FrontierConfig()
    if fp is None or fp.polar or not fp.wh_port or fp.plan.aggregation:
        return ()
    primary = fp.wh_port
    out = []
    seen = set()
    for claim in getattr(view, 'claims', ()) or ():
        roles = dict(getattr(claim, 'roles', ()) or ())
        owner = roles.get(primary)
        if owner is None:
            continue
        for port, _val in roles.items():
            port = str(port)
            if not port.startswith(primary + '/') or port == primary:
                continue
            sig = (port, str(owner))
            if sig in seen:
                continue
            seen.add(sig)
            new_cons = []
            replaced = False
            for t in fp.plan.constraints:
                if (len(t) == 4 and t[0] in ('role', 'participant', 'frame_role')
                        and t[2] == primary and t[3] == '?answer'):
                    new_cons.append((t[0], t[1], primary, owner))
                    new_cons.append((t[0], t[1], port, '?answer'))
                    replaced = True
                else:
                    new_cons.append(t)
            if not replaced:
                continue
            out.append(_dc_replace(
                fp, plan=_dc_replace(fp.plan, constraints=tuple(new_cons)),
                wh_port=port, source_id=(fp.source_id or 'compiler') + ':dep'))
            if len(out) >= 4:
                return tuple(out)
    return tuple(out)


def _compiler_frontier_plans(view, question, cfg):
    try:
        from .questions import Compiler
        comp = Compiler(view)
        reqs = list(comp.compile(question))
        unknown = set(getattr(comp, 'unknown', ()) or ())
    except Exception:
        return ()
    # Unresolvable proper referents have an empty domain by identity: block the
    # whole Compiler family (AGENTS proper-name exception). Common unresolved
    # surfaces degrade softly and do not block.
    blocked_surfaces = set()
    if unknown:
        try:
            qwords = [w for ch in view.language.lexicon.chunks(question) for w in ch]
            for u in unknown:
                if str(u).casefold() in ('what', 'why', 'who', 'when', 'where', 'how'):
                    continue
                toks = str(u).split()
                if toks and all(
                        any(w.form.casefold() == tok and w.proper for w in qwords)
                        for tok in toks):
                    blocked_surfaces.add(str(u).casefold())
        except Exception:
            blocked_surfaces = set()
    out = []
    seen_req = set()
    for req in reqs:
        plan = req.plan
        sig = (tuple(plan.select), tuple(plan.constraints), plan.aggregation,
               plan.answer_shape, tuple(plan.soft), bool(req.polar),
               bool(req.negate), req.ordinal)
        if sig in seen_req:
            continue
        seen_req.add(sig)
        fp = compiler_request_plan(view, req, cfg, blocked_surfaces=blocked_surfaces)
        if fp is not None:
            out.append(fp)
            out.extend(dependent_port_variants(view, fp, cfg))
    return tuple(out)


def compile_frontier(view, question, config=None):
    cfg = config or FrontierConfig()
    language = view.language
    passage_text = ' '.join(
        str(r.data.get('text', '')) for r in view.records if r.kind == 'text').casefold()

    out = []
    seen = set()

    def _sig(fp):
        return (fp.plan.select, fp.plan.constraints, fp.plan.aggregation,
                fp.plan.answer_shape, fp.plan.soft, fp.polar, fp.negate,
                fp.ordinal_index, fp.opposite_constraints)

    def _add(fp):
        sig = _sig(fp)
        if sig in seen or len(out) >= cfg.max_plans:
            return
        seen.add(sig)
        out.append(fp)

    compiler_fps = list(_compiler_frontier_plans(view, question, cfg))

    chunks = language.lexicon.chunks(question)
    words = chunks[0] if chunks else ()
    cands = list(from_question_proposals(language, tuple(language.questions(question)), limit=12))
    if words:
        cands.extend(from_constructions(language, words, question=True, limit=12))

    candidate_fps = []
    for cand in cands[:cfg.max_candidates]:
        candidate_fps.extend(candidate_plans_for(view, cand, passage_text, cfg))

    # Compiler plans first (measured: they do not fill max_plans on dev, so
    # candidates are not starved in practice; interleaving candidates earlier
    # measurably displaced stronger Compiler explanations on dev/prose).
    for fp in compiler_fps:
        _add(fp)
    for fp in candidate_fps:
        _add(fp)
        if len(out) >= cfg.max_plans:
            break
    return tuple(out)


def _render_value(view, row, fp):
    val = row.value
    bindings = dict(row.bindings or ())
    if not fp.plan.aggregation:
        if '?answer' in bindings:
            val = bindings['?answer']
        elif len(fp.plan.select) == 1 and _is_var(fp.plan.select[0]):
            val = bindings.get(fp.plan.select[0], val)

    if fp.plan.answer_shape == 'entity_set' and isinstance(val, tuple):
        members = [str(view.display(m)) for m in val]
        conj = ''
        try:
            conj = view.language.lexicon.joiner_form(
                'conj', exclude=('alternative', 'contrast', 'consequence'))
        except Exception:
            conj = ''
        if len(members) >= 2 and conj:
            if len(members) == 2:
                return f'{members[0]} {conj} {members[1]}'
            return ', '.join(members[:-1]) + f' {conj} ' + members[-1]
        return ' '.join(members)

    if isinstance(val, bool):
        return 'True' if val else 'False'
    if isinstance(val, (int, float)):
        if isinstance(val, float) and val.is_integer():
            return str(int(val))
        return str(val)
    if isinstance(val, str) and val.startswith('frame:'):
        return str(view.display(val))

    owner_var = fp.ev_var
    wh_port = fp.wh_port
    for t in fp.plan.constraints:
        if len(t) == 4 and t[0] in ('role', 'participant', 'frame_role') and t[3] == '?answer':
            owner_var = t[1]
            wh_port = t[2]
            break

    ev_ref = bindings.get(owner_var, bindings.get(fp.ev_var))
    if not isinstance(ev_ref, str) or not (
            ev_ref.removeprefix('frame:') in view.k._event_index
            or ('frame:' + ev_ref.removeprefix('frame:')) in view.k.frames):
        ev_ref = next((
            v for _k, v in sorted(bindings.items(), key=lambda kv: str(kv[0]))
            if isinstance(v, str) and (
                v.removeprefix('frame:') in view.k._event_index
                or ('frame:' + v.removeprefix('frame:')) in view.k.frames)), ev_ref)

    ev_uid = str(ev_ref).removeprefix('frame:') if ev_ref is not None else ''
    event = view.k._event_index.get(ev_uid) if ev_uid else None
    frame = (view.k.frames.get('frame:' + ev_uid) if ev_uid else None) or (
        view.k.frames.get(str(ev_ref)) if isinstance(ev_ref, str) else None)

    if val in view.k.scalars and wh_port == 'amount':
        return str(view.display(view.k.scalars[val]))
    if wh_port == 'amount' and isinstance(val, str):
        try:
            num = view.language.scalar(val)
        except Exception:
            num = None
        if num is not None:
            return str(view.display(num))

    label = str(view.display(val)) if val is not None else ''
    if val in view.k.entities:
        label = _native_nominal_span_label(view, event, ev_uid, val, wh_port, label)
        # If no contiguous source slice carried the quantity, retain the native
        # SemanticFrame quantity data for that port (data, never invented words).
        if wh_port and wh_port != 'amount':
            fr = view.k.frames.get('frame:' + str(ev_uid)) if ev_uid else None
            if fr is not None:
                from .situation import key as _key
                for q_role, amount, unit in (fr.quantities or ()):
                    if q_role == wh_port and amount and not _key(label).startswith(_key(str(amount))):
                        label = f'{amount} {unit} {label}'.strip() if unit else f'{amount} {label}'
                        break
    if event is not None and label:
        try:
            from .dependencies import qualify
            label = str(qualify(view, event, wh_port, label))
        except Exception:
            pass
    return str(label)


def _record_slice_bounds(view, rid):
    for r in view.records:
        if r.key == rid:
            base = int(r.data.get('offset', 0) or 0)
            text = str(r.data.get('text', ''))
            return text, base, len(text)
    return None


def _phrase_span_before(text, phrase, before, max_gap_tokens=10):
    target = str(phrase or '').strip()
    if not target:
        return None
    pat = r'(?<!\w)' + re.escape(target) + r'(?!\w)'
    hits = list(re.finditer(pat, text[:max(0, before)], flags=re.IGNORECASE))
    if not hits:
        return None
    m = hits[-1]
    if len(text[m.end():before].split()) > max_gap_tokens:
        return None
    return (m.start(), m.end())


def _native_nominal_span_label(view, event, ev_uid, val, wh_port, base_label):
    """Realize an entity answer from contiguous source tokens and native fluents.

    Modifier spans come only from native event roles, native fluents active on
    the entity, and native quantity data. The result is a single contiguous
    slice of the source sentence (so language-specific modifier order and
    inflection are preserved), validated to contain no intervening content
    words outside selected spans and curriculum ``drop`` tokens.
    """
    if event is None or not ev_uid:
        return base_label
    rid = str(ev_uid).split('.')[0]
    located = _record_slice_bounds(view, rid)
    if located is None:
        return base_label
    text, base_off, rec_len = located
    lex = getattr(view.language, 'lexicon', None)

    def entity_spans(eid):
        out = []
        for rk, o, l in view.spans.get(eid, ()):
            if rk != rid or not isinstance(o, int) or not isinstance(l, int):
                continue
            s, e = o - base_off, l - base_off
            if 0 <= s < e <= rec_len:
                out.append((s, e))
        return out

    head_spans = entity_spans(val)
    if not head_spans:
        return base_label
    hs, he = head_spans[0]
    roles = dict(event.roles)
    frame = view.k.frames.get('frame:' + str(ev_uid)) or view.k.frames.get(
        'frame:' + str(event.identity))
    mod_spans = []
    quantity_phrase = None

    # Quantity span for the answer port (native SemanticFrame quantity source
    # phrase first, then native amount entity span).
    if wh_port and wh_port != 'amount':
        if frame is not None:
            for q_role, amount, _unit in (frame.quantities or ()):
                if q_role == wh_port and amount:
                    quantity_phrase = str(amount)
                    break
        q_span = None
        if quantity_phrase:
            q_span = _phrase_span_before(text, quantity_phrase, hs)
        if q_span is None:
            amt_ent = roles.get('amount')
            if amt_ent in view.k.entities:
                q_spans = [sp for sp in entity_spans(amt_ent) if sp[1] <= hs]
                if q_spans:
                    q_span = max(q_spans, key=lambda sp: sp[1])
        if q_span is not None and hs - q_span[1] <= 40:
            mod_spans.append(q_span)

    # Native descriptor roles on this occurrence (shade and <port>_attribute)
    # plus active color/attribute fluents for homonym disambiguation, all sliced
    # from contiguous source positions (never joined word strings).
    from .situation import key as _key
    try:
        base_k = _key(str(view.display(val)) or '')
        homonyms = sum(1 for eid in view.k.entities
                       if _key(str(view.display(eid)) or '') == base_k) if base_k else 0
    except Exception:
        homonyms = 0
    mod_ids = set()
    shade = roles.get('shade')
    if shade and roles.get('shade_target') == val:
        mod_ids.add(shade)
    if wh_port:
        attr_role = roles.get(str(wh_port) + '_attribute')
        if attr_role:
            mod_ids.add(attr_role)
    if homonyms > 1:
        tick = getattr(event, 'start', None)
        for st in view.k.states:
            if st.subject != val or st.polarity < 1 or st.value not in view.k.entities:
                continue
            if str(st.relation).split('::')[-1] not in ('color', 'attribute'):
                continue
            if tick is not None and hasattr(st, 'active') and not st.active(tick):
                continue
            mod_ids.add(st.value)
    for mid in mod_ids:
        def _tok_gap(sp):
            if sp[1] <= hs:
                return len(text[sp[1]:hs].split())
            if hs <= sp[0]:
                return len(text[hs:sp[0]].split())
            return 0
        cands = [sp for sp in entity_spans(mid) if _tok_gap(sp) <= 8]
        if cands:
            best_sp = min(cands, key=_tok_gap)
            mod_spans.append(best_sp)

    if not mod_spans:
        return base_label
    chosen = sorted(set(mod_spans) | {(hs, he)})
    wstart = min(s for s, _e in chosen)
    wend = max(e for _s, e in chosen)
    window = text[wstart:wend]
    if not window.strip():
        return base_label
    base_tokens = set(_key(base_label).split())
    if base_tokens and not base_tokens.issubset(set(_key(window).split())):
        return base_label
    # Every non-drop token in the window must lie inside a selected native span.
    edges = getattr(lex, 'edges', {}) if lex is not None else {}
    punct = set()
    for kind in ('separators', 'pauses', 'quotes'):
        punct.update(str(x) for x in (edges.get(kind, ()) or ()))
    for m in re.finditer(r'\S+', window):
        ts, te = wstart + m.start(), wstart + m.end()
        tok = m.group(0)
        if tok in punct or all(ch in punct for ch in tok):
            continue
        if any(s <= ts and te <= e for s, e in chosen):
            continue
        clean = tok.strip(''.join(punct)) if punct else tok
        w = lex.word(clean.casefold()) if lex is not None and clean else None
        if w is not None and w.has('drop', 'number', 'ordinal', 'color', 'attribute'):
            continue
        return base_label
    return window


def _content_lemma(language, word):
    return str(language.lemma(word.form))


def _is_question_content(language, word):
    lex = language.lexicon
    return not (
        word.has('interrogative', 'placeholder') or lex.skip(word)
        or word.has('aux', 'cop', 'modal', 'drop', 'link', 'clause_link',
                    'quantifier', 'relative', 'expletive', 'discourse',
                    'pron_person', 'pron_object', 'person_ref', 'object_ref',
                    'subject_ref', 'singular_ref', 'plural_ref',
                    'unknown_person', 'unknown_object'))


def lexical_alignment_candidates(view, question, config=None):
    """Graded span candidates from raw source text aligned to the question.

    Sentence relevance is the mean, over distinct content question lemmas,
    of the best exact/distributional match inside the record, weighted by
    inverse record frequency within the passage itself. Spans are nominal
    parts and short token windows that do not merely echo question terms,
    are not interrogative-headed, and do not come from records whose claims
    are all denied or scoped. Ranking is lexicographic: expected span type
    (from curriculum-declared request kinds), record relevance, operator
    side, proximity to a matched question term, nominal-part preference,
    then shorter spans. Returns ``(relevance, surface, record_key)`` tuples.
    This is never proof; callers must label it tentative.
    """
    language = getattr(view, 'language', None)
    if language is None:
        return ()
    lex = language.lexicon
    ls = getattr(language, 'lexical_space', None)
    counts = getattr(ls, 'counts', None) or {}
    sim_cache = {}

    def lemma(form):
        try:
            return str(language.lemma(form))
        except Exception:
            return str(form).casefold()

    def sim(a, b):
        if a == b:
            return 1.0
        key = (a, b) if a <= b else (b, a)
        if key in sim_cache:
            return sim_cache[key]
        value = 0.0
        if counts and (a in counts or b in counts):
            try:
                value = max(0.0, float(ls.similarity(a, b)))
            except Exception:
                value = 0.0
        sim_cache[key] = value
        return value

    chunks = lex.chunks(question)
    qwords = chunks[0] if chunks else ()
    qterms = []
    for w in qwords:
        if _is_question_content(language, w):
            lem = lemma(w.form)
            if lem and lem not in qterms:
                qterms.append(lem)
    if not qterms:
        return ()
    qset = set(qterms)

    ask_kinds = set()
    primary_ports = []
    op_lemmas = set()
    q_cands = []
    try:
        q_cands.extend(from_question_proposals(
            language, tuple(language.questions(question)), limit=4))
    except Exception:
        pass
    try:
        if qwords:
            q_cands.extend(from_constructions(language, qwords, question=True, limit=4))
    except Exception:
        pass
    for cand in q_cands:
        if cand.ask_kind:
            ask_kinds.add(str(cand.ask_kind))
        for name, _mass in cand.operators:
            lem = lemma(str(name))
            if lem:
                op_lemmas.add(lem)
        try:
            ports = wh_port_candidates(language, cand.ask_kind,
                                       {p for p, _ in cand.roles})
        except Exception:
            ports = ()
        if ports:
            primary_ports.append(ports[0])
    if not op_lemmas:
        for w in qwords:
            lem = lemma(w.form)
            if lem in getattr(lex, 'actions', ()) or w.known or w.has('verb_like'):
                op_lemmas.add(lem)

    expect = None
    if ask_kinds & {'time', 'number', 'age'}:
        expect = 'numeric'
    elif ask_kinds & {'location'}:
        expect = 'place'
    elif ask_kinds & {'person'}:
        expect = 'person'
    elif ask_kinds & {'color'}:
        expect = 'color'
    side_actor = 'person' in ask_kinds

    by_record = {}
    for c in getattr(view, 'claims', ()):
        by_record.setdefault(str(c.uid).split('.')[0], []).append(c)

    eligible = []
    for r in view.records:
        if r.kind != 'text':
            continue
        cs = by_record.get(r.key, ())
        if cs and all(int(c.sign) < 0 or c.context for c in cs):
            continue
        words = tuple(w for ch in lex.chunks(str(r.data.get('text', ''))) for w in ch)
        if not words:
            continue
        if any(w.has('neg') for w in words) and not any(
                int(c.sign) > 0 and not c.context for c in cs):
            continue
        eligible.append((r, words))
    if not eligible:
        return ()

    record_lemmas = [[lemma(w.form) for w in words] for _r, words in eligible]
    total_records = len(eligible)
    weights = {}
    for q in qterms:
        df = sum(1 for lems in record_lemmas if q in set(lems))
        weights[q] = 1.0 + math.log((total_records + 1) / (df + 1))
    weight_sum = sum(weights.values()) or 1.0

    best_by_key = {}

    def consider(record, words, lems, surface, start, end, is_part, rel,
                 matched_positions, op_positions):
        surface = ' '.join(str(surface).split()).strip()
        if not surface or end <= start or start < 0 or end > len(words):
            return
        span_words = words[start:end]
        span_lems = lems[start:end]
        head = span_words[-1]
        if head.has('interrogative', 'placeholder', 'pron_person', 'pron_object',
                    'person_ref', 'object_ref', 'subject_ref', 'singular_ref',
                    'plural_ref'):
            return
        if lex.skip(head):
            return
        content = [(lem, w) for lem, w in zip(span_lems, span_words)
                   if not lex.skip(w)]
        if not content:
            return
        if all(lem in qset for lem, _w in content):
            return
        if len(content) > 1 and (
                sum(1 for lem, _w in content if lem in qset) / len(content) >= 0.75):
            return
        if matched_positions:
            dist = min(0 if start <= p < end else min(abs(start - p), abs((end - 1) - p))
                       for p in matched_positions)
            prox = 1.0 / (1.0 + dist)
        else:
            prox = 0.0
        side = 0
        if op_positions:
            nearest = min(op_positions, key=lambda p: abs(p - start))
            if side_actor:
                side = 1 if (end - 1) < nearest else 0
            else:
                side = 1 if start > nearest else 0
        # Distributional agreement between the span head and question terms:
        # answers often end in the expected-type noun the question names
        # (its modifier carries the new information), so a head that matches
        # a question term exactly or distributionally is evidence, while a
        # purely echoing span was already excluded above.
        head_lemma = span_lems[-1]
        head_sim = 0.0
        for q in qterms:
            v = sim(head_lemma, q)
            if v > head_sim:
                head_sim = v
        type_match = 0
        if expect == 'numeric':
            type_match = 1 if any(w.has('number', 'time_hint', 'ordinal')
                                  for w in span_words) else 0
            if not type_match:
                try:
                    type_match = 1 if language.scalar(surface) is not None else 0
                except Exception:
                    type_match = 0
        elif expect == 'place':
            type_match = 1 if any(w.has('place') or w.proper for w in span_words) else 0
        elif expect == 'person':
            type_match = 1 if any(w.proper or w.has('person', 'animate')
                                  for w in span_words) else 0
        elif expect == 'color':
            type_match = 1 if any(w.has('color') for w in span_words) else 0
        rank = (type_match, float(rel), side, prox, float(head_sim),
                1 if is_part else 0, -(end - start))
        key = (record.key, surface.casefold())
        cur = best_by_key.get(key)
        if cur is None or rank > cur[0]:
            best_by_key[key] = (rank, float(rel), surface, record.key)

    for (record, words), lems in zip(eligible, record_lemmas):
        matched_positions = set()
        rel = 0.0
        for q in qterms:
            best = 0.0
            for idx, lem in enumerate(lems):
                v = sim(q, lem)
                if v > best:
                    best = v
                if v >= 0.5:
                    matched_positions.add(idx)
            rel += weights[q] * best
        rel /= weight_sum
        op_positions = {
            idx for idx, lem in enumerate(lems)
            if any(sim(op, lem) >= 0.5 for op in op_lemmas)
        } if op_lemmas else set()

        pos_of = {}
        for idx, w in enumerate(words):
            pos_of.setdefault(id(w), idx)
        try:
            parts = lex.parts(words)
        except Exception:
            parts = ()
        for part in parts:
            positions = [pos_of.get(id(m)) for m in part.mods]
            positions.append(pos_of.get(id(part.word)))
            positions = [p for p in positions if p is not None]
            if not positions:
                continue
            start, end = min(positions), max(positions) + 1
            surface = str(language._surface(part) or '')
            extra = [m.form for m in part.mods if m.has('color', 'attribute', 'number')]
            if extra:
                surface = ' '.join((*extra, part.word.form))
            consider(record, words, lems, surface, start, end, True, rel,
                     matched_positions, op_positions)

        # Claim-role fillers from this record's positive claims, located by
        # their rendered label's lemma sequence inside the record text.
        for claim in by_record.get(record.key, ()):
            if int(claim.sign) < 0 or claim.context:
                continue
            for _role, value in claim.roles:
                if not (isinstance(value, str) and value in view.k.entities):
                    continue
                try:
                    surface = str(view.display(value) or '')
                except Exception:
                    continue
                surf_words = tuple(
                    w for ch in lex.chunks(surface) for w in ch)
                if not surf_words:
                    continue
                surf_lems = [lemma(w.form) for w in surf_words]
                width = len(surf_lems)
                start = None
                for i in range(len(lems) - width + 1):
                    if lems[i:i + width] == surf_lems:
                        start = i
                        break
                if start is None:
                    continue
                consider(record, words, lems, surface, start, start + width,
                         True, rel, matched_positions, op_positions)

        bad = ('comma', 'quote', 'interrogative', 'neg')
        for i in range(len(words)):
            if words[i].has(*bad) or lex.skip(words[i]):
                continue
            for length in range(1, 6):
                j = i + length
                if j > len(words):
                    break
                window = words[i:j]
                if any(w.has(*bad) for w in window):
                    break
                last = window[-1]
                if lex.skip(last) or last.has(
                        'drop', 'link', 'clause_link', 'aux', 'cop', 'modal',
                        'quantifier', 'relative', 'expletive', 'discourse'):
                    continue
                surface = ' '.join(w.form for w in window)
                consider(record, words, lems, surface, i, j, False, rel,
                         matched_positions, op_positions)

    ranked = sorted(best_by_key.values(), key=lambda item: item[2].casefold())
    ranked.sort(key=lambda item: item[0], reverse=True)
    return tuple((rel, surface, record_key)
                 for _rank, rel, surface, record_key in ranked[:8])


def _language_types_persons(view):
    """Whether this language declares person/animate forms at all (data-driven)."""
    lex = getattr(getattr(view, 'language', None), 'lexicon', None)
    if lex is None:
        return False
    cached = getattr(lex, '_declares_person_cache', None)
    if cached is None:
        cached = any(('person' in tags or 'animate' in tags)
                     for tags in (getattr(lex, 'forms', {}) or {}).values())
        try:
            lex._declares_person_cache = cached
        except Exception:
            pass
    return cached


def _person_requested(view, question):
    if not _language_types_persons(view) or not question:
        return False
    try:
        props = list(view.language.questions(question) or ())
    except Exception:
        props = []
    return any(str(getattr(p, 'requested', '') or '') == 'person' for p in props)


def _person_evidenced(view, eid):
    """Positive person/animate evidence for a filler (never inferred from the role)."""
    if not isinstance(eid, str):
        return False
    ent = view.k.entities.get(eid)
    types = (getattr(ent, 'types', {}) or {}) if ent is not None else {}
    if 'person' in types or 'animate' in types:
        return True
    for kinds in (getattr(view, 'kind', {}) or {}).get(eid, ()) or ():
        if 'person' in str(kinds) or 'animate' in str(kinds):
            return True
    disp = str(view.display(eid))
    lex = getattr(getattr(view, 'language', None), 'lexicon', None)
    if lex is not None and disp:
        for tok in disp.casefold().split():
            try:
                w = lex.word(tok)
            except Exception:
                continue
            if w.has('person', 'animate', 'person_ref', 'pron_person',
                     'first_person', 'second_person'):
                return True
    return bool(disp and disp[:1].isupper())


def _committed(view, ev_id):
    if not isinstance(ev_id, str):
        return False
    uid = ev_id.removeprefix('frame:')
    claim = next((c for c in view.claims if c.uid == uid), None)
    return claim is not None and not claim.interpretation


def _chronology_key(view, row, order):
    fields = dict(row.bindings or ())
    occurrence = None
    ev_val = fields.get('?event')
    if isinstance(ev_val, str):
        occurrence = view.k._event_index.get(ev_val.removeprefix('frame:'))
    if occurrence is None:
        for val in fields.values():
            if isinstance(val, str):
                occ = view.k._event_index.get(val.removeprefix('frame:'))
                if occ is not None:
                    occurrence = occ
                    break
    tick = fields.get('?tick', fields.get('?stamp'))
    if not isinstance(tick, int):
        tick = occurrence.start if occurrence is not None else max(
            (order.get(e.source, 0) for e in (row.evidence or ())), default=0)
    seq_index = view.sequence.get(occurrence.identity, 0) if occurrence is not None else 0
    return (tick, seq_index)


def _chronological_slice(view, rows, index):
    if index is None or not rows:
        return tuple(rows)
    if len(rows) <= 1:
        return tuple(rows)
    order = {r.source: r.valid for r in view.records}
    seq = sorted(rows, key=lambda row: _chronology_key(view, row, order))
    if index >= len(seq) or index < -len(seq):
        return ()
    return (seq[index],)


def _committed_for_rec(view, rec):
    ev_id = rec.get('ev_id')
    if _committed(view, ev_id):
        return True
    row = rec['row']
    fields = dict(getattr(row, 'bindings', ()) or ())
    for val in fields.values():
        if isinstance(val, str) and (val in view.k.frames or ('frame:' + val) in view.k.frames):
            if _committed(view, val):
                return True
    if not fields and not isinstance(rec['value'], bool):
        return True
    return False


def _promoted_hard_plan(view, fp, row):
    """Specialize satisfied soft terms into a hard QueryPlan for replay.

    Variables are NEVER replaced by concrete IDs inside promoted terms (that
    would break shared join variables such as ``?event``). Row bindings are used
    only to look up an event's concrete operator predicate for hard ``event``/
    ``frame`` terms; role/state/phase/scalar variables stay intact so hard joins
    still correlate all ports on the same occurrence. Soft-only label terms stay
    in ``soft`` and must also replay satisfied.
    """
    bindings = dict(row.bindings or ())
    hard = list(fp.plan.constraints)
    residual_soft = []
    cov_map = {t: s for t, s in (row.coverage or ())}
    serial = 0
    for term in fp.plan.soft:
        if term in cov_map and cov_map[term] != 'satisfied':
            continue
        kind = term[1]
        args = list(term[2:])
        if kind in ('role', 'participant', 'frame_role', 'state') and len(args) == 3:
            hard.append((kind, *args))
        elif kind == 'frame_phase' and len(args) == 2:
            hard.append(('phase', *args))
        elif kind in ('op', 'frame_op') and len(args) == 2:
            ev_ref = args[0]
            ev_id = bindings.get(ev_ref, ev_ref) if isinstance(ev_ref, str) else ev_ref
            pred = None
            if isinstance(ev_id, str):
                uid = ev_id.removeprefix('frame:')
                occ = view.k._event_index.get(uid)
                if occ is not None:
                    pred = occ.operator
                else:
                    fr = view.k.frames.get(ev_id if ev_id.startswith('frame:') else 'frame:' + uid)
                    if fr is not None:
                        pred = fr.predicate
            if pred is not None:
                hard.append(('event' if kind == 'op' else 'frame', ev_ref, pred))
            else:
                residual_soft.append(term)
        elif kind == 'scalar' and len(args) == 2:
            try:
                fnum = float(args[1])
            except (TypeError, ValueError):
                residual_soft.append(term)
                continue
            pv = f'?prom_amount_{serial}'
            serial += 1
            hard.append(('role', args[0], 'amount', pv))
            hard.append(('scalar', pv, fnum))
        else:
            residual_soft.append(term)
    return QueryPlan(fp.plan.select, tuple(dict.fromkeys(hard)),
                     aggregation=fp.plan.aggregation, answer_shape=fp.plan.answer_shape,
                     soft=tuple(dict.fromkeys(residual_soft)))


def _identity_stable(view, fp, row):
    bindings = dict(row.bindings or ())
    holes = {x for x in (fp.plan.select or ()) if _is_var(x)} | {'?answer'}
    for t in fp.plan.constraints:
        if len(t) == 4 and t[0] in ('role', 'participant', 'frame_role') and t[3] in holes:
            ev_ref = bindings.get(t[1], t[1])
            uid = str(ev_ref).removeprefix('frame:')
            domain = (getattr(view.k, 'identity_domains', {}) or {}).get(uid, {}).get(t[2], ())
            if not domain or len(domain) <= 1:
                continue
            sel = bindings.get(t[3], row.value)
            sel_mass = max((p for v, p in domain if v == sel), default=0.)
            rival = max((p for v, p in domain if v != sel), default=0.)
            if not sel_mass > rival:
                return False
    return True


def _committed_strict(view, rec):
    if not rec.get('non_wh'):
        return False
    if not _committed_for_rec(view, rec):
        return False
    ev_id = rec.get('ev_id')
    uid = str(ev_id).removeprefix('frame:') if isinstance(ev_id, str) else None
    uids = set()
    if uid:
        uids.add(uid)
    row = rec['row']
    for e in (getattr(row, 'evidence', ()) or ()):
        d = e.detail
        if isinstance(d, tuple) and len(d) == 5 and isinstance(d[1], int):
            uids.add(f'{d[0]}.{d[1]}')
    matched = [c for c in view.claims if c.uid in uids]
    if not matched:
        return bool(ev_id is not None and _committed(view, ev_id))
    return any(c.sign > 0 and not c.interpretation for c in matched)


def _promoted_replays(view, fp, row, expected_raw):
    """Promoted hard plan must denote *only* the certified value, not a loose superset."""
    hp = _promoted_hard_plan(view, fp, row)
    try:
        if not hp.soft:
            rows = [r for r in view.k.solve(QueryPlan(
                hp.select, hp.constraints, hp.aggregation, hp.answer_shape)) if not r.truncated]
        else:
            prows = [r for r in view.k.solve_partial(hp) if not r.truncated]
            rows = [r for r in prows if all(s == 'satisfied' for _t, s in (r.coverage or ()))]
        values = {r.value for r in rows}
        return bool(values) and values == {expected_raw}
    except Exception:
        return False


def _multi_hole_stable(best_rec, clean_values, best_value):
    """Every selected hole must be uniquely bound among clean records of the value."""
    fp = best_rec.get('plan')
    select = tuple(getattr(getattr(fp, 'plan', None), 'select', ()) or ())
    if len(select) <= 1:
        return True
    bucket = clean_values.get(best_value) or {}
    recs = list(bucket.values()) if isinstance(bucket, dict) else list(bucket)
    for var in select:
        vals = {dict(getattr(r.get('row'), 'bindings', ()) or ()).get(var) for r in recs}
        vals.discard(None)
        if len(vals) > 1:
            return False
    return True


def _certify_strict(view, question, best_rec, cfg, clean_values, _replaying=False):
    """Strict frontier certification on one full-coverage candidate record.

    Requires: non-empty non-wh obligations all satisfied and zero unknown on
    every soft term; unique clean value across the frontier (stability);
    committed positive source (no rival interpretation); leading identity
    domain; soft-promoted-to-hard execution yielding the answer; native proof
    validation with positive source leaves; and subset replay through the
    frontier executor itself.
    """
    best_value = best_rec.get('value')
    if best_value is None or isinstance(best_value, bool):
        return None
    if len(clean_values) != 1 or best_value not in clean_values:
        return None
    if not _multi_hole_stable(best_rec, clean_values, best_value):
        return None
    best_fp = best_rec['plan']
    best_row = best_rec['row']
    if not getattr(best_fp, 'primary_wh', True):
        return None
    bmap = dict(best_row.bindings or ())
    raw_ans = bmap.get('?answer', best_row.value)
    if not (raw_ans in view.k.entities or raw_ans in (getattr(view.k, 'scalars', {}) or {})
            or (isinstance(raw_ans, (int, float)) and not isinstance(raw_ans, bool))):
        return None
    if _person_requested(view, question) and not _person_evidenced(view, raw_ans):
        return None
    best_cov = tuple(best_rec.get('cov') or ())
    if not best_cov or not all(s == 'satisfied' for _t, s in best_cov):
        return None
    if not best_rec.get('non_wh') or not obligations_covered(best_cov, best_rec['non_wh']):
        return None
    if not _committed_strict(view, best_rec) or not _identity_stable(view, best_fp, best_row):
        return None
    if not _promoted_replays(view, best_fp, best_row, best_row.value):
        return None

    from .decision import Decision
    from .journal import digest
    from .proof import validate, covers_frontier_question
    try:
        if not covers_frontier_question(view, question, best_fp, best_row):
            return None
    except Exception:
        return None
    proof_tuples = tuple(
        (e.source, e.channel, e.detail) for e in (best_row.evidence or ()))
    if not proof_tuples:
        return None
    proofs = ((best_row.value, proof_tuples),)
    program = (best_fp.plan.constraints,)
    plan_hash = digest([(best_fp.plan.constraints, best_fp.plan.soft)])
    evidence = tuple(dict.fromkeys(e.source for e in (best_row.evidence or ())))
    probe = Decision(
        'supported', best_value, evidence=evidence,
        positive=evidence, negative=(),
        program=program, proofs=proofs,
        semantic_hash=view.semantic_hash,
        plan_hash=plan_hash,
        proof_hash=digest([plan_hash, proofs, best_value, 'supported', program]),
        term_coverage=best_cov, probes=tuple(best_fp.plan.soft))
    lang_sources = set()
    try:
        lang_sources = set(view.language.provenance_sources)
    except Exception:
        lang_sources = set()
    allowed_sources = {r.source for r in view.records} | lang_sources
    if not set(evidence) or not set(evidence) <= allowed_sources:
        return None
    try:
        if not validate(view, probe):
            return None
    except Exception:
        return None

    if not _replaying:
        sub_records = tuple(r for r in view.records if r.source in set(evidence))
        if sub_records and len(sub_records) < len(view.records):
            try:
                from .situation import Situation
                witness_view = Situation(sub_records, getattr(view.k, 'beam', 32), view.language, frontier=True)
                w = execute_frontier(witness_view, question, graded=False,
                                     config=cfg, _replaying=True)
            except Exception:
                return None
            if w.status != 'supported' or w.value != best_value:
                return None
    return probe


def execute_frontier(view, question, graded=False, config=None, _replaying=False):
    from .decision import Decision
    from .journal import digest
    cfg = config or FrontierConfig()
    plans = compile_frontier(view, question, cfg)
    program_all = tuple(p.plan.constraints for p in plans[:1])

    # Graded-only lexical alignment: computed only on the comprehend path,
    # never consulted by strict decide (graded=False).
    lexical = ()
    if graded and cfg.fallback_enabled:
        try:
            lexical = lexical_alignment_candidates(view, question, cfg)
        except Exception:
            lexical = ()
    lexical_ok = bool(lexical) and lexical[0][0] >= float(cfg.fallback_min_score)
    plan_hash_all = digest([(p.plan.constraints, p.plan.soft) for p in plans])

    def _lexical_decision(extra_alternatives=()):
        _score, surface, record_key = lexical[0]
        sources = []
        for r in view.records:
            if r.key == record_key and r.source not in sources:
                sources.append(r.source)
        alts = []
        for alt in (*extra_alternatives,
                    *(s for _sc, s, _rk in lexical[1:4])):
            if alt != surface and alt not in alts:
                alts.append(alt)
        return Decision('tentative', surface, evidence=tuple(sources),
                          alternatives=tuple(alts),
                          missing=('lexical alignment',),
                          semantic_hash=view.semantic_hash, program=program_all,
                          plan_hash=plan_hash_all,
                          route='frontier:lexical_alignment')

    by_value = {}
    clean_values = {}
    saw_truncated = False
    has_polar = False
    _person_req = _person_requested(view, question)

    def _with_trunc(missing):
        base = tuple(missing or ())
        if saw_truncated and 'incomplete exploration' not in base:
            return base + ('incomplete exploration',)
        return base

    for fp in plans:
        if fp.blocked:
            continue
        try:
            raw_rows = view.k.solve_partial(fp.plan)
            rows = tuple(r for r in raw_rows if not r.truncated)
            saw_truncated = saw_truncated or len(rows) != len(raw_rows)
        except Exception:
            continue
        if fp.polar:
            # Polar propositions evaluate BOTH channels even when the positive
            # plan yields no rows (denied witness may still refute the proposition).
            has_polar = True
            pos_rows = [r for r in rows if not any(s == 'violated' for _t, s in (r.coverage or ()))]
            neg_rows = []
            if fp.opposite_constraints:
                try:
                    neg_rows = [r for r in view.k.solve(QueryPlan(fp.plan.select, fp.opposite_constraints))
                                if not r.truncated]
                except Exception:
                    neg_rows = []
            if fp.negate:
                pos_rows, neg_rows = neg_rows, pos_rows
            for flag, rlist, is_pos in ((True, pos_rows, True), (False, neg_rows, False)):
                for row in rlist:
                    cov = tuple(getattr(row, 'coverage', ()) or ()) if is_pos else ()
                    key = _coverage_key(cov) if is_pos else (0, 0, 1)
                    _b = dict(row.bindings or ())
                    ev_id = _b.get(fp.ev_var) or _b.get('?event') or _b.get('?plan') or next(
                        (v for v in _b.values() if isinstance(v, str)
                         and (v.removeprefix('frame:') in view.k._event_index or v in view.k.frames)), None)
                    rec = {
                        'key': key, 'mass': float(getattr(row, 'probability', 0.) or 0.),
                        'plan': fp, 'row': row, 'cov': cov, 'non_wh': fp.non_wh_terms if is_pos else (),
                        'ev_id': ev_id, 'value': flag,
                    }
                    slot = by_value.setdefault(flag, {})
                    cur = slot.get(flag)
                    if cur is None or (rec['key'], -rec['mass']) < (cur['key'], -cur['mass']):
                        slot[flag] = rec
            continue
        if not rows:
            continue

        ordinal_selected = False
        if fp.ordinal_index is not None and fp.plan.aggregation is None \
                and not any(t[0] in ('ordinal_event', 'rank') for t in fp.plan.constraints):
            rows = _chronological_slice(view, rows, fp.ordinal_index)
            ordinal_selected = True
        if fp.ordinal_index is not None and fp.plan.aggregation is None and not rows:
            continue

        for row in rows:
            if not fp.plan.aggregation and not getattr(row, 'bindings', None):
                continue
            cov = tuple(getattr(row, 'coverage', ()) or ())
            key = _coverage_key(cov)
            _binds = dict(row.bindings or ())
            _raw_ans = _binds.get('?answer', row.value)
            _type_ok = (not _person_req) or _person_evidenced(view, _raw_ans)
            if not _type_ok:
                # Unknown type membership is a penalty, not a contradiction and
                # never a deletion (AGENTS: a role expectation is not a type).
                key = (key[0], key[1], key[2] + 1)
            rendered = _render_value(view, row, fp)
            if not rendered:
                continue
            rec = {
                'key': key, 'mass': float(getattr(row, 'probability', 0.) or 0.),
                'plan': fp, 'row': row, 'cov': cov, 'non_wh': fp.non_wh_terms,
                'ev_id': dict(row.bindings or ()).get(fp.ev_var),
                'value': rendered, 'ordinal_selected': ordinal_selected,
                'type_ok': _type_ok,
            }
            slot = by_value.setdefault(rendered, {})
            dedup_key = tuple(sorted(dict(row.bindings or ()).items(), key=lambda kv: str(kv[0]))) \
                if row.bindings else ('aggregate', rendered)
            cur = slot.get(dedup_key)
            if cur is None or (rec['key'], -rec['mass']) < (cur['key'], -cur['mass']):
                slot[dedup_key] = rec
            if (cov and all(st == 'satisfied' for _t, st in cov)
                    and getattr(fp, 'primary_wh', True) and _type_ok
                    and fp.non_wh_terms and obligations_covered(cov, fp.non_wh_terms)):
                clean_values.setdefault(rendered, {})[dedup_key] = rec

    if has_polar and any(isinstance(k, bool) for k in by_value):
        by_value = {k: v for k, v in by_value.items() if isinstance(k, bool)}

    if not by_value:
        if lexical_ok:
            return _lexical_decision()
        if saw_truncated:
            return Decision('incomplete', None, missing=('assignment budget',), truncated=True,
                            semantic_hash=view.semantic_hash, program=program_all,
                            plan_hash=plan_hash_all)
        return Decision('unknown', None, missing=('no native frontier candidate',),
                        semantic_hash=view.semantic_hash, program=program_all,
                        plan_hash=plan_hash_all)

    ranked = []
    for value, slot in by_value.items():
        recs = list(slot.values())
        best_tier = min(r['key'] for r in recs)
        tier_recs = [r for r in recs if r['key'] == best_tier]
        mass = max(r['mass'] for r in tier_recs)
        best_rec = max(tier_recs, key=lambda r: r['mass'])
        best_rec = {**best_rec, 'value': value}
        ranked.append((best_tier[0], best_tier[1], best_tier[2], -mass, str(value), best_rec))
    ranked.sort(key=lambda x: (x[0], x[1], x[2], x[3], x[4]))

    best = ranked[0]
    best_rec = best[5]
    best_value = best_rec['value']
    best_fp = best_rec['plan']
    best_row = best_rec['row']
    best_cov = best_rec['cov']
    is_polar_result = isinstance(best_value, bool)

    alternatives = tuple(dict.fromkeys((
        *(r[5]['value'] for r in ranked[1:5] if r[5]['value'] is not None),
        *(s for _sc, s, _rk in lexical[:4] if s != best_value))))

    strict_decision = None
    if not saw_truncated and not is_polar_result and best_value in clean_values and len(clean_values) == 1:
        pool_recs = list(clean_values[best_value].values()) \
            if isinstance(clean_values[best_value], dict) else list(clean_values[best_value])
        pool_recs.sort(key=lambda r: (
            not (getattr(r['plan'], 'primary_wh', True) and r['plan'].source_id == 'compiler'),
            r['key'], -r['mass'], repr(r['plan'].plan.constraints), repr(r['plan'].plan.soft)))
        for cand_rec in pool_recs[:8]:
            cand_rec = {**cand_rec, 'value': best_value}
            strict_decision = _certify_strict(
                view, question, cand_rec, cfg, clean_values, _replaying=_replaying)
            if strict_decision is not None:
                best_rec = cand_rec
                break
    strict_ok = strict_decision is not None

    # Strict channel: never surface a hypothesis or value without certification.
    if not graded:
        if strict_ok:
            return strict_decision
        return Decision(
            'unresolved', None,
            alternatives=tuple(r[5]['value'] for r in ranked[:4]
                               if isinstance(r[5]['value'], str)),
            missing=_with_trunc(('uncertified frontier candidate',) if best[0] == 0
            else ('contradicted frontier candidate',)),
            semantic_hash=view.semantic_hash, program=(best_fp.plan.constraints,),
            plan_hash=digest([(best_fp.plan.constraints, best_fp.plan.soft)]),
            truncated=saw_truncated,
            term_coverage=best_cov, probes=tuple(best_fp.plan.soft))

    if strict_ok:
        return strict_decision

    if best[0] > 0:
        if lexical_ok:
            return _lexical_decision(tuple(
                r[5]['value'] for r in ranked[:4] if isinstance(r[5]['value'], str)))
        return Decision(
            'unresolved', None,
            alternatives=tuple(r[5]['value'] for r in ranked[:4]
                               if isinstance(r[5]['value'], str)),
            missing=_with_trunc(('contradicted frontier candidate',)),
            semantic_hash=view.semantic_hash, program=(best_fp.plan.constraints,),
            plan_hash=digest([(best_fp.plan.constraints, best_fp.plan.soft)]),
            truncated=saw_truncated,
            term_coverage=best_cov, probes=tuple(best_fp.plan.soft))

    if is_polar_result:
        _pmiss = ('uncommitted candidate',) if not _committed_for_rec(view, best_rec) \
            else (('polar proposition',) if best[2] > 0 else ('proof incomplete',))
        return Decision(
            'hypothesis', best_value, alternatives=(not best_value,),
            missing=_with_trunc(_pmiss),
            semantic_hash=view.semantic_hash, program=(best_fp.plan.constraints,),
            plan_hash=digest([(best_fp.plan.constraints, best_fp.plan.soft)]),
            truncated=saw_truncated,
            term_coverage=best_cov, probes=tuple(best_fp.plan.soft))

    unknown_ports = []
    for term, status in best_cov:
        if status != 'unknown':
            continue
        if len(term) > 1 and term[1] in ('op', 'frame_op'):
            unknown_ports.append('operator')
        elif len(term) > 1 and term[1] == 'frame_phase':
            unknown_ports.append('phase')
        elif len(term) > 1 and term[1] == 'scalar':
            unknown_ports.append('amount')
        elif len(term) >= 4:
            unknown_ports.append(str(term[3]))

    if best[2] == 0:
        missing = ('uncommitted candidate',) if not _committed_for_rec(view, best_rec) \
            else ('proof incomplete',)
        if _person_req and not best_rec.get('type_ok', True):
            missing = tuple(missing) + ('person type',)
        return Decision('hypothesis', best_value, alternatives=alternatives,
                        missing=_with_trunc(missing), semantic_hash=view.semantic_hash,
                        program=(best_fp.plan.constraints,),
                        plan_hash=digest([(best_fp.plan.constraints, best_fp.plan.soft)]),
                        truncated=saw_truncated,
                        term_coverage=best_cov, probes=tuple(best_fp.plan.soft))

    if lexical_ok and not cfg.prefer_structural_unknown \
            and lexical[0][1] != best_value:
        return _lexical_decision((best_value, *alternatives))
    _missing_tail = tuple(dict.fromkeys(unknown_ports)) or ('unresolved dependency',)
    if _person_req and not best_rec.get('type_ok', True):
        _missing_tail = tuple(_missing_tail) + ('person type',)
    return Decision('hypothesis', best_value, alternatives=alternatives,
                    missing=_with_trunc(_missing_tail),
                    semantic_hash=view.semantic_hash,
                    program=(best_fp.plan.constraints,),
                    plan_hash=digest([(best_fp.plan.constraints, best_fp.plan.soft)]),
                    truncated=saw_truncated,
                    term_coverage=best_cov, probes=tuple(best_fp.plan.soft))
