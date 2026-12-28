"""Unified story measurement: Sapiens(unified=True).comprehend on prose fixtures."""
import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))

import funnel  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--panel', required=True, type=Path)
    ap.add_argument('--language-json', required=True)
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--apply-school-grammar', action='store_true')
    args = ap.parse_args(argv)

    import frontier_eval as fe
    from run_story_panel import normalized, semantic_normalized
    from model_guard import forbid_u5_weights
    from cemm_sapiens import Sapiens

    lang = fe._load_language_template(args.language_json)
    data = json.loads(args.panel.read_text(encoding='utf-8'))
    rows = []
    crashes = 0
    with forbid_u5_weights():
        for st in data['stories']:
            s = Sapiens(language=lang, frontier=True, unified=True, learning=False)
            if args.apply_school_grammar:
                s.apply_school_grammar()
            try:
                s.read(st['story'])
            except Exception as exc:
                crashes += 1
                for q in st['questions']:
                    rows.append({'question': q['question'], 'value': None, 'status': 'read_error',
                                 'skill': q.get('skill', ''), 'has_gold': bool(q.get('answers')),
                                 'pass': False, 'em': 0.0, 'f1': 0.0, 'route': 'read_error',
                                 'error': f'{type(exc).__name__}: {exc}'})
                continue
            for q in st['questions']:
                d = s.comprehend(q['question'])
                val = d.value
                golds = [g for g in (q.get('answers') or []) if g != '']
                em = max((1.0 if funnel.normalize(str(val)) == funnel.normalize(g) else 0.0 for g in golds), default=0.0) if val is not None else 0.0
                f1 = max((funnel.span_f1(str(val), g) for g in golds), default=0.0) if val is not None else 0.0
                exp = q.get('expected_statuses')
                if exp is not None:
                    if golds:
                        ok = (val is not None and any(funnel.normalize(str(val)) == funnel.normalize(g) for g in golds) and d.status in exp)
                    else:
                        ok = (val is None and d.status in exp)
                else:
                    ok = em == 1.0
                rows.append({'question': q['question'], 'value': val, 'status': d.status,
                             'skill': q.get('skill', ''), 'has_gold': bool(golds), 'pass': bool(ok),
                             'em': em, 'f1': f1, 'route': getattr(d, 'route', 'native'),
                             'missing': list(d.missing or ())[:4]})
    n = len(rows)
    ans = [r for r in rows if r['has_gold']]
    foil = [r for r in rows if not r['has_gold']]
    skills = {}
    for sk in sorted({r['skill'] for r in rows}):
        sr = [r for r in rows if r['skill'] == sk]
        skills[sk] = round(sum(r['pass'] for r in sr) / len(sr), 4) if sr else 0.0
    summary = {
        'panel': str(args.panel), 'n': n, 'crashes': crashes,
        'answerable_pass': round(sum(r['pass'] for r in ans) / len(ans), 4) if ans else 0.0,
        'answerable_count': f"{sum(r['pass'] for r in ans)}/{len(ans)}",
        'overall_pass': round(sum(r['pass'] for r in rows) / n, 4) if n else 0.0,
        'foil_pass': round(sum(r['pass'] for r in foil) / len(foil), 4) if foil else 0.0,
        'foil_supported': sum(1 for r in foil if r['status'] == 'supported'),
        'skills': skills,
        'status_counts': dict(collections.Counter(r['status'] for r in rows)),
        'route_counts': dict(collections.Counter(r['route'] for r in rows)),
        'unified_template_rows': sum(1 for r in rows if r['route'] == 'unified-template'),
    }
    payload = {'summary': summary, 'rows': rows}
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf8')
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
