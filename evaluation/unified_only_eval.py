"""Unified-only measurement: school-grammar templates + bridge, NO legacy fallback.

Q trees come only from taught goal='Q' template grammar (seed applied).
Passages ingest through unified templates with starter bridge fallback per
sentence (bridge is passage construction, not question fallback). Questions
with no parsed template are counted as misses (no_parse), never rescued.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))

import funnel  # noqa: E402


def _run_items(items, lang, label):
    from cemm_sapiens import Sapiens
    from cemm_sapiens import templates as T
    em = f1 = 0.0
    parsed = 0
    rows = []
    for _idx, (ctx, q, golds) in enumerate(items):
        if _idx and _idx % 50 == 0:
            print(f'{label}: {_idx}/{len(items)}', flush=True)
        s = Sapiens(language=lang, frontier=True, unified=True, learning=False)
        s.apply_school_grammar()
        s.read(ctx)
        uv = s._unified_situation()
        _scored = s.language.parse_template_scored(q, goal='Q', limit=8)
        trees = [_m for _m, _s, _src in _scored]
        val = None
        status = 'no_parse'
        if trees:
            parsed += 1
            from cemm_sapiens.frontier import _coverage_key as _covkey
            _best_key = None
            import math as _math
            _scores = [float(_s) for _m, _s, _src in _scored]
            _top = max(_scores) if _scores else 0.
            _den = sum(_math.exp(_s - _top) for _s in _scores) or 1.
            _weights = [_math.exp(_s - _top) / _den for _s in _scores]
            for _ti, tree in enumerate(trees):
                if T.has_pronoun_leaf(tree, lang):
                    continue
                d = T.execute_template(uv, tree, question=q)
                if d.value is not None:
                    _mass = float(d.probabilities[0][1]) if getattr(d, 'probabilities', ()) else 0.
                    _w = _weights[_ti] if _ti < len(_weights) else 0.
                    _key = (0 if d.status == 'supported' else 1,
                            1 if T.tree_incompatible(uv, tree) else 0,
                            0 if d.status == 'hypothesis' else 1,
                            _covkey(d.term_coverage), -T.tree_proposal_agreement(uv, tree, q),
                            -(_w * _mass), -T.tree_role_score(uv, tree))
                    if _best_key is None or _key < _best_key:
                        _best_key = _key
                        val, status = d.value, d.status
        vs = '' if val is None else str(val)
        e = max((1.0 if funnel.normalize(vs) == funnel.normalize(g) else 0.0 for g in golds), default=0.0)
        f = max((funnel.span_f1(vs, g) for g in golds), default=0.0)
        em += e
        f1 += f
        rows.append({'question': q, 'value': val, 'status': status, 'em': e, 'f1': f})
    n = len(items)
    return {'suite': label, 'n': n, 'parsed': parsed, 'parse_rate': round(parsed / n, 4) if n else 0.0,
            'em': round(em / n, 4) if n else 0.0, 'f1': round(f1 / n, 4) if n else 0.0}, rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--language-json', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args(argv)

    import comprehension_manifest as cm
    import frontier_eval as fe
    from model_guard import forbid_u5_weights

    lang = fe._load_language_template(args.language_json)
    squad = [(ctx, qa['question'], [a['text'] for a in qa['answers']])
             for _i, ctx, qa in cm.materialize_squad('squad_dev')]
    mc_items = []
    for st in cm.materialize_mc160():
        for q in st['questions']:
            golds = [q['gold']] if q.get('gold') is not None else []
            mc_items.append((st['story'], q['question'], golds))
    with forbid_u5_weights():
        sq_summary, sq_rows = _run_items(squad, lang, 'squad_dev300')
        mc_summary, mc_rows = _run_items(mc_items, lang, 'mc160_240')
    payload = {'summary': {'squad_dev': sq_summary, 'mc160': mc_summary,
                           'guard': 'forbid_u5_weights', 'mode': 'unified_only_seed_applied'},
               'squad_rows': sq_rows, 'mc160_rows': mc_rows}
    Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf8')
    print(json.dumps(payload['summary'], indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
