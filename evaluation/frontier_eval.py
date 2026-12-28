"""Pre-registered benchmark runner. Verifies frozen hashes and blocks U5 weights."""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))

import funnel
import comprehension_manifest as cm
from model_guard import forbid_u5_weights


def check_suite_allowed(suite, unlock):
    if suite == 'holdout' and not unlock:
        raise SystemExit('SQuAD holdout is locked: pass --unlock-holdout for a milestone gate only')


_LANG_CACHE = {}


def _load_language_template(language_path):
    key = str(Path(language_path).resolve())
    if key not in _LANG_CACHE:
        from cemm_sapiens.acquired import AcquiredLanguageMemory
        _LANG_CACHE[key] = AcquiredLanguageMemory.load(
            json.loads(Path(language_path).read_text(encoding='utf8')))
    return _LANG_CACHE[key]


def _make_sapiens(language_path=None, graded=False, config_path=None):
    from cemm_sapiens import Sapiens
    from cemm_sapiens.frontier import load_frontier_config
    cfg = load_frontier_config(config_path)
    if language_path:
        # Shared frozen pretrained language: loaded once per run, never
        # mutated by evaluation reads (learning disabled for isolation).
        return Sapiens(language=_load_language_template(language_path),
                       frontier=graded, frontier_config=cfg, learning=False)
    return Sapiens(frontier=graded, frontier_config=cfg)


def _read_story_scores(text, questions, reader_factory):
    from run_story_panel import normalized, semantic_normalized
    s = reader_factory()
    err = None
    try:
        s.read(text)
    except Exception as e:
        err = f'{type(e).__name__}: {e}'
    out = []
    for q in questions:
        if err is not None:
            out.append({'question': q['question'], 'value': None, 'status': 'read_error',
                        'route': 'read_error', 'error': err, 'pass': False, 'em': 0.0, 'f1': 0.0})
            continue
        if getattr(s, '_frontier', False) and hasattr(s, 'comprehend'):
            d = s.comprehend(q['question'])
        else:
            d = s.decide(q['question'])
        val = d.value
        val_s = '' if val is None else str(val)
        golds = q.get('answers') or ([q['gold']] if q.get('gold') is not None else [])
        golds = [g for g in golds if g != '']
        em = max((1.0 if funnel.normalize(val_s) == funnel.normalize(g) else 0.0 for g in golds), default=0.0)
        f1 = max((funnel.span_f1(val_s, g) for g in golds), default=0.0)
        exp_status = q.get('expected_statuses')
        if exp_status is not None:
            if golds:
                ok = (val is not None and any(funnel.normalize(val_s) == funnel.normalize(g) for g in golds)
                      and d.status in exp_status)
            else:
                ok = val is None and d.status in exp_status
        elif q.get('gold') is not None:
            nv = normalized(d.value)
            ok = (val is not None and (nv in {normalized(g) for g in golds}
                 or (semantic_normalized(val) is not None
                     and semantic_normalized(val) in {semantic_normalized(g) for g in golds})))
        else:
            ok = em == 1.0
        out.append({
            'question': q['question'], 'value': val, 'status': d.status,
            'route': getattr(d, 'route', 'native'),
            'missing': list(d.missing or ())[:4], 'pass': bool(ok), 'em': em, 'f1': f1,
        })
    return err, out


def _run_unchecked(suite, channel, unlock, language_path=None, config_path=None):
    graded = channel == 'graded'
    factory = lambda: _make_sapiens(language_path, graded, config_path)
    rows = []
    by_origin_rows = {}
    if suite in ('dev', 'holdout'):
        group = 'squad_dev' if suite == 'dev' else 'squad_holdout'
        items = [(ctx, qa['question'],
                  [a['text'] if isinstance(a, dict) else a for a in qa['answers']])
                 for _, ctx, qa in cm.materialize_squad(group)]
        n_em = n_sup = n_sup_em = n_crash = 0
        f1_sum = 0.0
        for ctx, question, golds in items:
            err, r = _read_story_scores(ctx, [{'question': question, 'answers': golds}], factory)
            if err is not None:
                n_crash += 1
                rows.append({'question': question, 'error': err, 'em': 0.0, 'f1': 0.0,
                             'status': 'read_error', 'route': 'read_error'})
                continue
            row = r[0]
            n_em += row['em']
            f1_sum += row['f1']
            if row['status'] == 'supported':
                n_sup += 1
                n_sup_em += row['em']
            rows.append(row)
            _origin = 'lexical_alignment' if 'lexical_alignment' in str(row.get('route', '')) else 'structural_or_certified'
            by_origin_rows.setdefault(_origin, []).append(row['f1'])
        n = len(items)
        by_origin = {k: {'count': len(v), 'f1': round(sum(v) / len(v), 4)}
                     for k, v in by_origin_rows.items()}
        summary = {'suite': suite, 'channel': channel, 'n': n, 'em': round(n_em / n, 4),
                   'f1': round(f1_sum / n, 4), 'supported_count': n_sup,
                   'supported_em': n_sup_em, 'read_errors': n_crash, 'by_origin': by_origin}
    elif suite == 'mc160':
        stories = cm.materialize_mc160()
        crashes = 0
        for st in stories:
            err, r = _read_story_scores(st['story'], st['questions'], factory)
            if err is not None:
                crashes += 1
            for x in r:
                x['story'] = st['id']
            rows.extend(r)
        n = len(rows)
        summary = {'suite': suite, 'channel': channel, 'n': n,
                   'pass_rate': round(sum(x['pass'] for x in rows) / n, 4),
                   'pass_count': sum(x['pass'] for x in rows), 'read_crashes': crashes}
    else:
        raise ValueError(f'unsupported suite: {suite}')
    return summary, rows


def run_suite(suite, channel, unlock=False, out_path=None, enforce_guard=True,
              language_path=None, config_path=None):
    check_suite_allowed(suite, unlock)
    started = time.time()
    if enforce_guard:
        with forbid_u5_weights():
            summary, rows = _run_unchecked(suite, channel, unlock, language_path, config_path)
    else:
        summary, rows = _run_unchecked(suite, channel, unlock, language_path, config_path)
    summary['guard'] = 'forbid_u5_weights' if enforce_guard else 'disabled_baseline_only'
    summary['language_path'] = language_path
    summary['config_path'] = config_path
    summary['seconds'] = round(time.time() - started, 2)
    payload = {'summary': summary, 'rows': rows}
    if out_path:
        Path(out_path).write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf8')
    return payload


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--suite', required=True, choices=['dev', 'holdout', 'mc160'])
    p.add_argument('--channel', default='certified', choices=['certified', 'graded'])
    p.add_argument('--unlock-holdout', action='store_true')
    p.add_argument('--no-guard', action='store_true',
                   help='M0 contaminated-baseline receipts only; never for gate claims')
    p.add_argument('--language-json', default=None)
    p.add_argument('--config', default=None)
    p.add_argument('--out', required=True)
    args = p.parse_args()
    res = run_suite(args.suite, args.channel, args.unlock_holdout, args.out,
                    enforce_guard=not args.no_guard,
                    language_path=args.language_json, config_path=args.config)
    print(json.dumps(res['summary'], indent=1))


if __name__ == '__main__':
    main()
