"""Frozen H_constructed source-event coverage harness + C12 ceiling spike.

Measures, BEFORE any answer ranking, whether gold answers exist as native
role/fluent values in the materialized kernel graph:
  M_gold_any : gold surface is some native entity used as a role/state value
  M_gold_port: additionally on a port allowed by the question's curriculum
               request_ports for its proposed requested kind
  M_op_match : additionally on an occurrence whose operator is equivalent to
               the proposed question operator

Also reports lexical-alignment-only F1 (ceiling spike component) and the
existing fourway decomposition as reference. Evaluation runs under the U5
guard; the caller wraps execution accordingly (main does).
"""
import argparse
import collections
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))

import funnel  # noqa: E402


def _norm(text):
    return funnel.normalize(str(text or ''))


def _gold_entities(view, golds):
    gold_norms = {_norm(g) for g in golds if g}
    out = set()
    for eid in view.k.entities:
        if _norm(view.display(eid)) in gold_norms:
            out.add(eid)
    return out


def _occurrences(view):
    occ = []
    for e in view.k.events:
        occ.append((e.operator, dict(e.roles)))
    for f in view.k.frames.values():
        roles = dict(f.roles)
        occ.append((f.predicate, roles))
    return occ


def _used_surfaces(view):
    """(port, normalized surface, operator) for every native occurrence value."""
    out = []
    for op, roles in _occurrences(view):
        for port, val in roles.items():
            surf = str(view.display(val)) if isinstance(val, str) and val in view.k.entities else str(val)
            out.append((port, _norm(surf), op))
    for f in view.k.frames.values():
        for port, shade in (getattr(f, 'shades', ()) or ()):
            out.append(('shade', _norm(shade), f.predicate))
        for port, attr in (getattr(f, 'attributes', ()) or ()):
            out.append((f'{port}_attribute', _norm(attr), f.predicate))
        for role, amount, _unit in (getattr(f, 'quantities', ()) or ()):
            out.append(('amount', _norm(amount), f.predicate))
    for st in view.k.states:
        out.append((str(st.relation).split('::')[-1], _norm(view.display(st.value)), ''))
        out.append(('subject', _norm(view.display(st.subject)), ''))
    return out


def _op_equivalent(view, proposal_op, occ_op):
    if not proposal_op or not occ_op:
        return True
    lex = view.language.lexicon
    try:
        from .grounding import semantic_operator
    except Exception:
        try:
            from cemm_sapiens.grounding import semantic_operator
        except Exception:
            semantic_operator = None
    bases = {str(proposal_op)}
    try:
        canon = semantic_operator(view, str(proposal_op)) if semantic_operator else None
    except Exception:
        canon = None
    if canon:
        bases.add(str(canon))
    allowed = set(bases)
    for b in list(bases):
        allowed.update(str(x) for x in (lex.groups.get(b, ()) or ()))
        allowed.update(str(x) for x, _m in (view.k.operator_meanings(b) or ()))
    occ_names = {str(occ_op)} | {str(c) for c, _m in (view.k.operator_meanings(str(occ_op)) or ())}
    return bool(occ_names & allowed)


def measure_item(view, question, golds, language):
    gold_ents = _gold_entities(view, golds)
    gold_norms = {_norm(g) for g in golds if g}
    used_surfaces = _used_surfaces(view)
    m_any = bool(gold_ents and any(surf in gold_norms for _p, surf, _o in used_surfaces))
    request_ports = (language.lexicon.data.get('request_ports', {}) or {}) if language else {}
    proposals = []
    try:
        proposals = list(language.questions(question) or ())
    except Exception:
        proposals = []
    allowed_ports = set()
    for p in proposals:
        allowed_ports.update(request_ports.get(str(getattr(p, 'requested', '') or ''), ()) or ())
    m_port = False
    m_op = False
    for port, surf, op in used_surfaces:
        if surf not in gold_norms:
            continue
        if port in allowed_ports:
            m_port = True
            for p in proposals:
                if _op_equivalent(view, str(getattr(p, 'operator', '') or ''), op):
                    m_op = True
                    break
    return {'M_gold_any': m_any, 'M_gold_port': m_port, 'M_op_match': m_op,
            'has_proposal': bool(proposals)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--language-json', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--limit', type=int, default=0)
    args = ap.parse_args(argv)

    import comprehension_manifest as cm
    import frontier_eval as fe
    from model_guard import forbid_u5_weights
    from cemm_sapiens import Sapiens
    from cemm_sapiens.frontier import FrontierConfig, lexical_alignment_candidates

    lang_path = args.language_json
    lang = fe._load_language_template(lang_path)
    items = [(ctx, qa['question'], [a['text'] for a in qa['answers']])
             for _i, ctx, qa in cm.materialize_squad('squad_dev')]
    if args.limit:
        items = items[:args.limit]
    cfg = FrontierConfig(fallback_enabled=True)

    agg = {'legacy': collections.Counter(), 'unified': collections.Counter()}
    lex_em = lex_f1 = 0.0
    rows = []
    started = time.time()
    with forbid_u5_weights():
        for ctx, q, golds in items:
            s_leg = Sapiens(language=lang, frontier=True, learning=False)
            s_leg.read(ctx)
            v_leg = s_leg.view(frontier=True)
            m_leg = measure_item(v_leg, q, golds, lang)
            s_uni = Sapiens(language=lang, frontier=True, unified=True, learning=False)
            s_uni.read(ctx)
            v_uni = s_uni._unified_situation()
            m_uni = measure_item(v_uni, q, golds, lang)
            for agg_name, m in (('legacy', m_leg), ('unified', m_uni)):
                for key in ('M_gold_any', 'M_gold_port', 'M_op_match', 'has_proposal'):
                    if m[key]:
                        agg[agg_name][key] += 1
            # Lexical-alignment-only ceiling component (same threshold as fallback channel).
            try:
                cands = lexical_alignment_candidates(v_leg, q, cfg)
            except Exception:
                cands = ()
            val = cands[0][1] if cands and cands[0][0] >= float(cfg.fallback_min_score) else ''
            lex_em += max((1.0 if funnel.normalize(val) == funnel.normalize(g) else 0.0 for g in golds), default=0.0)
            lex_f1 += max((funnel.span_f1(val, g) for g in golds), default=0.0)
            rows.append({'question': q, 'legacy': m_leg, 'unified': m_uni})
    n = len(items)
    summary = {
        'n': n,
        'legacy': {k: round(v / n, 4) for k, v in agg['legacy'].items()},
        'unified': {k: round(v / n, 4) for k, v in agg['unified'].items()},
        'legacy_counts': dict(agg['legacy']),
        'unified_counts': dict(agg['unified']),
        'lexical_only': {'em': round(lex_em / n, 4), 'f1': round(lex_f1 / n, 4)},
        'seconds': round(time.time() - started, 1),
        'guard': 'forbid_u5_weights',
    }
    try:
        import fourway
        summary['fourway_dev60'] = fourway.run_fourway('dev', 60)['modes']
        summary['fourway_holdout60'] = fourway.run_fourway('holdout', 60)['modes']
    except Exception as exc:
        summary['fourway_error'] = f'{type(exc).__name__}: {exc}'

    # Unified scene diagnostic: raw passage (unified kernel) + gold template.
    def _unified_scene(split):
        from cemm_sapiens import templates as T
        ok = 0
        cases = fourway.cases(split)[:60]
        with forbid_u5_weights():
            for case in cases:
                s = Sapiens(language=lang, frontier=True, unified=True, learning=False)
                s.read(case['story'])
                uv = s._unified_situation()
                roles = dict(case['gold_q_ports'])
                roles[case['wh_port']] = T.hole('h0')
                tree = T.frame(case['gold_q_op'], roles)
                fp, _holes = T.lower_query(uv, tree)
                found = False
                for row in uv.k.solve_partial(fp.plan):
                    if row.truncated:
                        continue
                    if funnel.normalize(str(uv.display(row.value))) == funnel.normalize(case['expected_label']):
                        found = True
                        break
                ok += 1 if found else 0
        return {'count': ok, 'total': len(cases), 'rate': round(ok / max(1, len(cases)), 4)}

    try:
        summary['fourway_unified_scene_dev60'] = _unified_scene('dev')
        summary['fourway_unified_scene_holdout60'] = _unified_scene('holdout')
    except Exception as exc:
        summary['fourway_unified_scene_error'] = f'{type(exc).__name__}: {exc}'

    # Unified question mode: gold passage frames supplied as native templates,
    # raw question parsed by the unified grammar, executed on the unified kernel.
    def _unified_question(split):
        from cemm_sapiens import templates as T
        ok = 0
        cases = fourway.cases(split)[:60]
        with forbid_u5_weights():
            for case in cases:
                s = Sapiens(language=lang, frontier=True, unified=True, learning=False)
                s.apply_school_grammar()
                uv = s._unified_situation()
                try:
                    T.materialize(uv, T.frame(case['gold_q_op'], dict(case['roles'])), source_uid='gold')
                except Exception:
                    continue
                trees = s.language.parse_template(case['question'], goal='Q', limit=8)
                for tree in trees:
                    d = T.execute_template(uv, tree, question=case['question'])
                    if (d.value is not None and
                            funnel.normalize(str(d.value)) == funnel.normalize(case['expected_label'])):
                        ok += 1
                        break
        return {'count': ok, 'total': len(cases), 'rate': round(ok / max(1, len(cases)), 4)}

    try:
        summary['fourway_unified_question_dev60'] = _unified_question('dev')
        summary['fourway_unified_question_holdout60'] = _unified_question('holdout')
    except Exception as exc:
        summary['fourway_unified_question_error'] = f'{type(exc).__name__}: {exc}'
    payload = {'summary': summary, 'rows': rows}
    Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf8')
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
