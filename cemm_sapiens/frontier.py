"""Symmetric frontier compilation and graded execution over native frames.

Questions and passages share the canonical native port vocabulary from
frames.py. Operator and referential constraints are three-valued soft
terms over SemanticFrame identities; sign, phase namespace and the wh
slot are hard kernel terms. Legacy Compiler plans are converted into
frontier candidates alongside proposal/construction candidates so their
route coverage (state/path/content topologies that convert cleanly) is
retained rather than replaced.
"""
import json
from dataclasses import dataclass, asdict, fields
from pathlib import Path

from .nucleus import QueryPlan
from .logic import coverage_by_value, obligations_covered
from .frames import from_constructions, from_question_proposals, wh_port_candidates

WH_KNOWN_PORTS = ('actor', 'item', 'to', 'location', 'origin', 'time', 'amount', 'value')
_EXTENDED_PORTS = ('instrument', 'purpose', 'manner', 'companion', 'owner',
                   'before', 'after', 'relation', 'attribute', 'color', 'modifier')
_CONVERTIBLE = ('event', 'role', 'participant', 'frame', 'frame_role', 'phase')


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

    def to_dict(self):
        return asdict(self)


def load_frontier_config(path=None):
    if path is None:
        return FrontierConfig()
    data = json.loads(Path(path).read_text(encoding='utf8'))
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


def _role_terms_for_candidate(language, view, cand, wh_port, passage_text, cfg):
    soft = []
    non_wh = []
    blocked = False
    op_names = []
    for lemma, _ in cand.operators[:4]:
        name = str(lemma or '').strip()
        if not name:
            continue
        if name not in op_names:
            op_names.append(name)
        for eq in sorted(language.lexicon.groups.get(name, ()) or ()):
            eqs = str(eq)
            if eqs and eqs not in op_names:
                op_names.append(eqs)
    if op_names:
        term = ('soft', 'frame_op', '?ev', ','.join(op_names[:cfg.ops_per_plan]))
        soft.append(term)
        non_wh.append(term)

    if cand.phase:
        pterm = ('soft', 'frame_phase', '?ev', cand.phase)
        soft.append(pterm)
        non_wh.append(pterm)

    for port, spans in cand.roles:
        if port == wh_port:
            continue
        if port not in WH_KNOWN_PORTS and port not in _EXTENDED_PORTS:
            continue
        if not spans:
            continue
        sp = spans[0]
        if sp.head_lemma in op_names and len(sp.surface.split()) <= 1 and port not in ('actor', 'item'):
            continue
        ids = _resolve_one(view, sp.surface)
        if len(ids) != 1:
            ids2 = _resolve_one(view, sp.head_lemma)
            if len(ids2) == 1:
                ids = ids2
        if len(ids) == 1:
            t = ('soft', 'frame_role', '?ev', port, ids[0])
            soft.append(t)
            non_wh.append(t)
            # Descriptor evidence tied to this filler, when resolvable.
            for shade in sp.shades:
                shade_ids = _resolve_one(view, shade)
                if len(shade_ids) == 1:
                    for dt in (('soft', 'frame_role', '?ev', 'shade', shade_ids[0]),
                               ('soft', 'frame_role', '?ev', 'shade_target', ids[0])):
                        soft.append(dt)
                        non_wh.append(dt)
            for attr in sp.attributes:
                attr_ids = _resolve_one(view, attr)
                if len(attr_ids) == 1:
                    dt = ('soft', 'frame_role', '?ev', port + '_attribute', attr_ids[0])
                    soft.append(dt)
                    non_wh.append(dt)
            for amount_surface, _unit in sp.quantities:
                amount_id = _scalar_id(view, amount_surface, language)
                if amount_id is not None:
                    dt = ('soft', 'frame_role', '?ev', 'amount', amount_id)
                    soft.append(dt)
                    non_wh.append(dt)
        else:
            if sp.proper and sp.surface.casefold() not in passage_text:
                blocked = True
            label = sp.head_lemma if sp.head_lemma else sp.surface
            t = ('soft', 'frame_label', '?ev', port, label)
            soft.append(t)
            non_wh.append(t)
    return tuple(soft), tuple(non_wh), blocked


def _converted_legacy_plans(view, question, cfg):
    """Convert convertible legacy Compiler plans to frontier soft plans."""
    try:
        from .questions import Compiler
        reqs = list(Compiler(view).compile(question))
    except Exception:
        return ()
    out = []
    for req in reqs:
        plan = req.plan
        wh_terms = [t for t in plan.constraints
                    if len(t) == 4 and t[0] in ('role', 'participant', 'frame_role')
                    and t[3] == '?answer']
        if len(wh_terms) != 1:
            continue
        if any((not t) or t[0] not in _CONVERTIBLE for t in plan.constraints):
            continue
        wh = wh_terms[0]
        wh_port = wh[2]
        ev_var = wh[1]
        op_names = []
        soft = []
        non_wh = []
        phase_term = None
        ok = True
        for t in plan.constraints:
            if t is wh:
                continue
            if t[0] in ('event', 'frame'):
                name = str(t[2])
                if name not in op_names:
                    op_names.append(name)
                for eq in sorted(view.language.lexicon.groups.get(name, ()) or ()):
                    if str(eq) not in op_names:
                        op_names.append(str(eq))
            elif t[0] == 'phase':
                phase_term = t
            elif t[0] in ('role', 'participant', 'frame_role'):
                if isinstance(t[3], str) and t[3].startswith('?'):
                    ok = False
                    break
                term = ('soft', 'frame_role', ev_var, t[2], t[3])
                soft.append(term)
                non_wh.append(term)
        if not ok:
            continue
        if op_names:
            term = ('soft', 'frame_op', ev_var, ','.join(op_names[:cfg.ops_per_plan]))
            soft.insert(0, term)
            non_wh.insert(0, term)
        if not soft and not op_names:
            continue
        constraints = (
            phase_term if phase_term is not None else ('phase', ev_var, '?ph'),
            ('polarity', ev_var, 1),
            ('frame_role', ev_var, wh_port, '?answer'),
        )
        out.append(FrontierPlan(
            QueryPlan(('?answer',), constraints, soft=tuple(soft),
                      answer_shape=plan.answer_shape),
            '', wh_port, tuple(non_wh), '', 'legacy'))
    return tuple(out)


def compile_frontier(view, question, config=None):
    cfg = config or FrontierConfig()
    language = view.language
    passage_text = ' '.join(
        str(r.data.get('text', '')) for r in view.records if r.kind == 'text').casefold()
    chunks = language.lexicon.chunks(question)
    words = chunks[0] if chunks else ()
    cands = list(from_question_proposals(language, tuple(language.questions(question)), limit=12))
    if words:
        cands.extend(from_constructions(language, words, question=True, limit=12))

    out = []
    seen = set()

    def _add(fp):
        sig = (fp.plan.constraints, fp.plan.soft)
        if sig in seen:
            return
        seen.add(sig)
        out.append(fp)

    for cand in cands[:cfg.max_candidates]:
        occupied = {p for p, _ in cand.roles}
        wh_ports = wh_port_candidates(language, cand.ask_kind, occupied)
        for wh_port in wh_ports[:cfg.wh_ports_per_cand]:
            soft, non_wh, blocked = _role_terms_for_candidate(
                language, view, cand, wh_port, passage_text, cfg)
            constraints = (
                ('phase', '?ev', '?ph'),
                ('polarity', '?ev', _question_sign(cand)),
                ('frame_role', '?ev', wh_port, '?answer'),
            )
            plan = QueryPlan(('?answer',), constraints, soft=tuple(soft), answer_shape=(
                'entity' if cand.ask_kind in ('object', 'person') else 'scalar'))
            _add(FrontierPlan(plan, cand.ask_kind, wh_port, non_wh, cand.phase,
                              cand.identity, blocked))
            if len(out) >= cfg.max_plans:
                return tuple(out)

    for fp in _converted_legacy_plans(view, question, cfg):
        # Legacy event vars differ from '?ev'; normalize by renaming the ev var.
        plan = fp.plan
        ev_var = next((t[1] for t in plan.constraints
                       if len(t) == 4 and t[0] == 'frame_role' and t[3] == '?answer'), '?ev')
        if ev_var != '?ev':
            def _rn(x):
                return '?ev' if x == ev_var else x
            plan = QueryPlan(
                plan.select,
                tuple(tuple(_rn(x) for x in t) for t in plan.constraints),
                aggregation=plan.aggregation, answer_shape=plan.answer_shape,
                soft=tuple(tuple(_rn(x) for x in t) for t in plan.soft))
            fp = FrontierPlan(plan, fp.ask_kind, fp.wh_port,
                              tuple(tuple(_rn(x) for x in t) for t in fp.non_wh_terms),
                              fp.phase_expected, fp.source_id, fp.blocked)
        _add(fp)
        if len(out) >= cfg.max_plans:
            break
    return tuple(out)


def _render_value(view, row, fp):
    val = row.value
    bindings = dict(row.bindings)
    ev_id = bindings.get('?ev')
    frame = view.k.frames.get(ev_id) if isinstance(ev_id, str) else None
    event = view.k._event_index.get(str(ev_id).removeprefix('frame:')) if ev_id else None
    if isinstance(val, str) and val in view.k.entities:
        label = str(view.display(val))
    else:
        label = str(val)
    if event is not None:
        try:
            from .dependencies import qualify
            label = str(qualify(view, event, fp.wh_port, label))
        except Exception:
            pass
    if frame is not None:
        try:
            from .situation import key as _key
            roles = dict(frame.roles)
            for q_role, amount, unit in frame.quantities:
                if q_role == fp.wh_port and amount and not _key(label).startswith(_key(str(amount))):
                    label = f'{amount} {unit} {label}'.strip() if unit else f'{amount} {label}'
            shade = roles.get('shade')
            if shade and roles.get('shade_target') == val:
                desc = str(view.display(shade))
                if desc and not _key(label).startswith(_key(desc)):
                    label = f'{desc} {label}'
            attr = roles.get(fp.wh_port + '_attribute')
            if attr and val in view.k.entities:
                desc = str(view.display(attr))
                if desc and not _key(label).startswith(_key(desc)):
                    label = f'{desc} {label}'
        except Exception:
            pass
    return str(label)


def _committed(view, ev_id):
    if not isinstance(ev_id, str):
        return False
    uid = ev_id.removeprefix('frame:')
    claim = next((c for c in view.claims if c.uid == uid), None)
    return claim is not None and not claim.interpretation


def execute_frontier(view, question, graded=False, config=None):
    from .decision import Decision
    from .journal import digest
    cfg = config or FrontierConfig()
    plans = compile_frontier(view, question, cfg)
    program_all = tuple(p.plan.constraints for p in plans[:1])

    # Collect candidate records; deduplicate by (value, frame) keeping the
    # best coverage tier, and aggregate mass per value by MAX (never summed
    # across overlapping plans, which would double-count shared evidence).
    by_value = {}
    for fp in plans:
        if fp.blocked:
            continue
        try:
            rows = view.k.solve_partial(fp.plan)
        except Exception:
            continue
        for row in rows:
            if not getattr(row, 'bindings', None):
                continue
            cov = coverage_by_value(view.k, fp.non_wh_terms, row)
            statuses = [s for _, s in cov]
            viol = statuses.count('violated')
            unk = statuses.count('unknown')
            sat = statuses.count('satisfied')
            rendered = _render_value(view, row, fp)
            if not rendered:
                continue
            ev_id = dict(row.bindings).get('?ev')
            # Project ranking doctrine: contradictions, then satisfied,
            # then penalty (unknown), then probability mass.
            key = (viol, -sat, unk)
            rec = {
                'key': key, 'mass': float(getattr(row, 'probability', 0.) or 0.),
                'plan': fp, 'row': row, 'cov': cov, 'ev_id': ev_id,
                'viol': viol, 'unk': unk, 'sat': sat,
            }
            slot = by_value.setdefault(rendered, {})
            dedup_key = (str(ev_id), tuple(sorted(dict(row.bindings).items(), key=lambda kv: kv[0])))
            cur = slot.get(dedup_key)
            if cur is None or (rec['key'], -rec['mass']) < (cur['key'], -cur['mass']):
                slot[dedup_key] = rec

    if not by_value:
        return Decision('unknown', None, missing=('no native frontier candidate',),
                        semantic_hash=view.semantic_hash, program=program_all,
                        plan_hash=digest([(p.plan.constraints, p.plan.soft) for p in plans]))

    ranked = []
    for value, slot in by_value.items():
        recs = list(slot.values())
        best_tier = min(r['key'] for r in recs)
        tier_recs = [r for r in recs if r['key'] == best_tier]
        mass = max(r['mass'] for r in tier_recs)
        best_rec = max(tier_recs, key=lambda r: r['mass'])
        # best_tier is (viol, -sat, unk); rank tuple mirrors it plus mass.
        ranked.append((best_tier[0], best_tier[1], best_tier[2], -mass, value, best_rec, mass))
    ranked.sort(key=lambda x: (x[0], x[1], x[2], x[3], x[4]))

    best = ranked[0]
    best_value = best[4]
    best_rec = best[5]
    best_fp = best_rec['plan']
    best_row = best_rec['row']
    best_cov = best_rec['cov']

    if best[0] > 0:
        # Every candidate is contradicted: never present a contradicted value.
        return Decision('unresolved', None, alternatives=tuple(r[4] for r in ranked[:4]),
                        missing=('contradicted frontier candidate',),
                        semantic_hash=view.semantic_hash, program=program_all,
                        plan_hash=digest([(p.plan.constraints, p.plan.soft) for p in plans]))

    alternatives = tuple(r[4] for r in ranked[1:5])
    unknown_ports = []
    for term, status in best_cov:
        if status != 'unknown':
            continue
        if term[1] == 'frame_op':
            unknown_ports.append('operator')
        elif term[1] == 'frame_phase':
            unknown_ports.append('phase')
        elif len(term) >= 4:
            unknown_ports.append(str(term[3]))

    # Strict certification: full soft coverage + committed (non-rival) frame
    # + native proof validation over the exact row evidence.
    strict_ok = False
    strict_decision = None
    if obligations_covered(best_cov, best_fp.non_wh_terms) and _committed(view, best_rec['ev_id']):
        try:
            from .proof import validate
            proof_tuples = tuple(
                (e.source, e.channel, e.detail) for e in (best_row.evidence or ()))
            proofs = ((best_value, proof_tuples),)
            program = (best_fp.plan.constraints,)
            plan_hash = digest([(best_fp.plan.constraints, best_fp.plan.soft)])
            evidence = tuple(dict.fromkeys(e.source for e in (best_row.evidence or ())))
            probe = Decision(
                'supported', best_value, evidence=evidence,
                program=program, proofs=proofs,
                semantic_hash=view.semantic_hash,
                plan_hash=plan_hash,
                proof_hash=digest([plan_hash, proofs, best_value, 'supported', program]))
            lang_sources = set()
            try:
                lang_sources = set(view.language.provenance_sources)
            except Exception:
                lang_sources = set()
            if validate(view, probe) and set(evidence) <= (
                    {r.source for r in view.records} | lang_sources):
                strict_ok = True
                strict_decision = probe
        except Exception:
            strict_ok = False

    if strict_ok:
        return strict_decision

    if best[2] == 0:
        missing = ('uncommitted candidate',) if not _committed(view, best_rec['ev_id']) \
            else ('proof incomplete',)
        return Decision('hypothesis', best_value, alternatives=alternatives,
                        missing=missing, semantic_hash=view.semantic_hash,
                        program=(best_fp.plan.constraints,),
                        plan_hash=digest([(best_fp.plan.constraints, best_fp.plan.soft)]))

    return Decision('hypothesis', best_value, alternatives=alternatives,
                    missing=tuple(dict.fromkeys(unknown_ports)) or ('unresolved dependency',),
                    semantic_hash=view.semantic_hash,
                    program=(best_fp.plan.constraints,),
                    plan_hash=digest([(best_fp.plan.constraints, best_fp.plan.soft)]))
