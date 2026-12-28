"""Dev-only coordinate calibration of FrontierConfig on frozen SQuAD-dev.

Searches squad_dev prefix subsample only; prose_dev foils are guardrails
(any config yielding a foil 'supported' is infeasible). Locked holdout and
prose_holdout are never touched. The full grid from the plan is available
via CLI flags; defaults keep a run within a few minutes by chain-ordering
fields (fallback fields first, which dominate measured variance).
"""
import argparse
import hashlib
import json
import time
from dataclasses import replace
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))

import comprehension_manifest as cm
from model_guard import forbid_u5_weights
import frontier_eval as fe
from cemm_sapiens.frontier import FrontierConfig, load_frontier_config


def _foil_supported_count(language_path, cfg):
    data = json.loads((ROOT / 'evaluation' / 'prose_dev_v1.json').read_text(encoding='utf8'))
    bad = 0
    for st in data['stories']:
        s = fe._make_sapiens(language_path, graded=True, config_path=None)
        s._frontier_config = cfg
        s.read(st['story'])
        for q in st['questions']:
            if not q['answers']:
                d = s.comprehend(q['question'])
                if d.status == 'supported':
                    bad += 1
    return bad


def _dev_f1_subset(language_path, cfg, items):
    import funnel
    f1_sum = 0.0
    for _title, ctx, q in items:
        s = fe._make_sapiens(language_path, graded=True, config_path=None)
        s._frontier_config = cfg
        s.read(ctx)
        d = s.comprehend(q['question'])
        val = '' if d.value is None else str(d.value)
        golds = [a['text'] if isinstance(a, dict) else a for a in q['answers']]
        f1_sum += max((funnel.span_f1(val, a) for a in golds), default=0.0)
    return f1_sum / max(1, len(items))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--language-json', default=r'C:\Users\Son\AppData\Local\Temp\opencode\lexical_language_v1.json')
    ap.add_argument('--out', default=str(ROOT / 'evaluation' / 'frontier_calibration_v1.json'))
    ap.add_argument('--limit', type=int, default=120)
    ap.add_argument('--rounds', type=int, default=1)
    ap.add_argument('--verify-full', action='store_true')
    args = ap.parse_args()

    manifest = cm.load_and_verify(ROOT)
    dev_items_full = cm.materialize_squad('squad_dev')
    dev_items = dev_items_full[:args.limit]
    base = load_frontier_config(None)
    grid = {
        'fallback_enabled': [False, True],
        'prefer_structural_unknown': [True, False],
        'fallback_min_score': [0.20, 0.30],
        'lexical_min_similarity': [0.15, 0.25],
        'lexical_floor_mass': [0.25, 0.40],
    }
    trials = []
    best_cfg = base
    best_score = -1.0
    started = time.time()
    with forbid_u5_weights():
        base_bad = _foil_supported_count(args.language_json, best_cfg)
        base_score = _dev_f1_subset(args.language_json, best_cfg, dev_items)
        trials.append({'field': 'base', 'value': None, 'foil_supported': base_bad,
                       'subsample_f1': round(base_score, 4)})
        best_score = base_score
        for _round in range(args.rounds):
            for field, values in grid.items():
                for val in values:
                    if getattr(best_cfg, field) == val:
                        continue
                    cand = replace(best_cfg, **{field: val})
                    bad = _foil_supported_count(args.language_json, cand)
                    score = -1.0 if bad > 0 else _dev_f1_subset(
                        args.language_json, cand, dev_items)
                    trials.append({'field': field, 'value': val,
                                   'foil_supported': bad,
                                   'subsample_f1': round(score, 4)})
                    print(field, val, 'foil', bad, 'f1', round(score, 4), flush=True)
                    if score > best_score:
                        best_score = score
                        best_cfg = cand
        full_f1 = (_dev_f1_subset(args.language_json, best_cfg, dev_items_full)
                   if args.verify_full else None)

    out_payload = {
        'config': best_cfg.to_dict(),
        'dev_manifest_squad_dev_sha256': hashlib.sha256(
            json.dumps(manifest['squad_dev'], sort_keys=True).encode('utf8')).hexdigest(),
        'trials': trials,
        'subsample_n': len(dev_items),
        'subsample_f1': round(best_score, 4),
        'dev_f1': round(full_f1, 4) if full_f1 is not None else None,
        'seconds': round(time.time() - started, 2),
    }
    Path(args.out).write_text(json.dumps(out_payload, indent=1), encoding='utf8')
    print(json.dumps(out_payload, indent=1))


if __name__ == '__main__':
    main()
