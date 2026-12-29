"""Frozen school-grammar probe: unified template parse+execute vs legacy frontier."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--probes', default=str(Path(__file__).with_name('school_grammar_probes.json')))
    ap.add_argument('--out', required=True)
    args = ap.parse_args(argv)

    from model_guard import forbid_u5_weights
    from cemm_sapiens import Sapiens
    from cemm_sapiens import templates as T

    data = json.loads(Path(args.probes).read_text(encoding='utf-8'))
    rows = []
    uni_ok = leg_ok = 0
    with forbid_u5_weights():
        for case in data['cases']:
            exp = case['expected']
            # Unified: parse Q template, execute on unified kernel.
            s = Sapiens(unified=True).apply_school_grammar()
            s.read(case['passage'])
            trees = s.language.parse_template(case['question'], goal='Q', limit=8)
            d_val = None
            d_status = 'no_parse'
            _has_trans = any(T.TRANS in T.tree_topology(_tree) for _tree in trees)
            for _tree in trees:
                d = T.execute_template(s._unified_situation(), _tree, question=case['question'])
                if d.value is not None:
                    if d_val is None:
                        d_val, d_status = d.value, d.status
                    _clean = all(_s == 'satisfied' for _t, _s in (getattr(d, 'term_coverage', ()) or ()))
                    if _clean and (_has_trans is False or T.TRANS in T.tree_topology(_tree)):
                        d_val, d_status = d.value, d.status
                        break
            uni_pass = (d_val is True) if exp == '__true__' else (
                d_val is not None and exp.casefold() in str(d_val).casefold())
            # Legacy frontier reference.
            s2 = Sapiens(frontier=True)
            s2.read(case['passage'])
            dl = s2.comprehend(case['question'])
            leg_pass = (dl.value is True) if exp == '__true__' else (
                dl.value is not None and exp.casefold() in str(dl.value).casefold())
            uni_ok += 1 if uni_pass else 0
            leg_ok += 1 if leg_pass else 0
            rows.append({'id': case['id'], 'purpose': case['purpose'], 'question': case['question'],
                         'expected': exp, 'unified_value': d_val, 'unified_status': d_status,
                         'unified_pass': bool(uni_pass), 'legacy_value': dl.value,
                         'legacy_status': dl.status, 'legacy_pass': bool(leg_pass),
                         'parsed': bool(trees)})
    n = len(rows)
    summary = {'n': n, 'unified_pass': uni_ok, 'unified_rate': round(uni_ok / n, 4) if n else 0.0,
               'legacy_pass': leg_ok, 'legacy_rate': round(leg_ok / n, 4) if n else 0.0,
               'guard': 'forbid_u5_weights'}
    payload = {'summary': summary, 'rows': rows}
    Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf8')
    print(json.dumps(summary, indent=1))
    for r in rows:
        print(('PASS' if r['unified_pass'] else 'MISS'), r['id'], 'uni=', r['unified_value'],
              'leg=', r['legacy_value'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
