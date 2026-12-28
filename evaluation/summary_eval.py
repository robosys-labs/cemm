"""Locked content-unit summarization evaluator (dev tuning, holdout gated)."""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))

import comprehension_manifest as cm
from model_guard import forbid_u5_weights
from summary_score import content_unit_scores


def _passages_by_hash():
    cache = cm._squad_cache()
    data = json.loads(Path(cache).read_text(encoding='utf8'))
    out = {}
    for a in data['data']:
        for p in a['paragraphs']:
            out[hashlib.sha256(p['context'].encode('utf8')).hexdigest()] = p['context']
    return out


def _summarize_within_cap(reader_factory, text, cap_ratio=0.45):
    cap_words = int(len(text.split()) * cap_ratio)
    best = None
    for limit in (6, 4, 3, 2, 1):
        s = reader_factory()
        s.read(text)
        rep = s.summarize(limit=limit)
        words = len(str(rep.get('text', '')).split())
        candidate = (limit, rep, words)
        if words <= cap_words:
            best = candidate
            break
        if best is None:
            best = candidate
    return best


def run(split, unlock=False, out_path=None, cap_ratio=0.45):
    if split == 'holdout' and not unlock:
        raise SystemExit('summary holdout is locked: pass --unlock-holdout for a milestone gate only')
    manifest = cm.load_and_verify(ROOT)
    hashes = (manifest['summary_dev_sources'] if split == 'dev'
              else manifest['summary_holdout_sources'])
    units_data = json.loads((ROOT / 'evaluation' / 'summary_units_v1.json').read_text(encoding='utf8'))
    units_by_hash = {p['context_sha256']: p['units'] for p in units_data['passages']}
    texts = _passages_by_hash()
    from cemm_sapiens import Sapiens
    started = time.time()
    rows = []
    with forbid_u5_weights():
        for h in hashes:
            text = texts[h]
            units = units_by_hash[h]
            limit, rep, _words = _summarize_within_cap(
                lambda: Sapiens(frontier=True), text, cap_ratio)
            scores = content_unit_scores(rep.get('text', ''), units, len(text.split()), cap_ratio)
            rows.append({
                'context_sha256': h, 'limit': limit, 'verified': bool(rep.get('verified')),
                'summary': rep.get('text', ''), **scores,
            })
    n = len(rows)
    summary = {
        'split': split, 'n': n, 'cap_ratio': cap_ratio,
        'mean_f1': round(sum(r['f1'] for r in rows) / n, 4) if n else 0.0,
        'mean_precision': round(sum(r['precision'] for r in rows) / n, 4) if n else 0.0,
        'mean_recall': round(sum(r['recall'] for r in rows) / n, 4) if n else 0.0,
        'within_cap_count': sum(1 for r in rows if r['within_cap']),
        'verified_count': sum(1 for r in rows if r['verified']),
        'seconds': round(time.time() - started, 2),
    }
    payload = {'summary': summary, 'rows': rows}
    if out_path:
        Path(out_path).write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf8')
    return payload


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--split', required=True, choices=['dev', 'holdout'])
    p.add_argument('--unlock-holdout', action='store_true')
    p.add_argument('--cap-ratio', type=float, default=0.45)
    p.add_argument('--out', required=True)
    args = p.parse_args()
    res = run(args.split, args.unlock_holdout, args.out, args.cap_ratio)
    print(json.dumps(res['summary'], indent=1))


if __name__ == '__main__':
    main()
