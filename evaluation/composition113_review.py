"""Summarize breadth receipts without altering the frozen manifest or grades.

Also verify numeric answer bindings independently of the original numeric
inspection helper: a value appearing only in a source trace receives no credit.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from composition113 import bindings, build, equal


def review(path):
    raw = path.read_bytes()
    receipt = json.loads(raw)
    rows = []
    quantities = []
    for case in receipt['cases']:
        for probe in case['probes']:
            if probe['expected'] in {'unavailable', 'no_positive', 'retained'}:
                continue
            english = probe.get('english', {})
            grade = probe.get('english_grade')
            rows.append({
                'case': case['id'], 'probe': probe['id'], 'question': probe.get('question'),
                'english_grade': grade, 'native_grade': probe.get('native_grade'),
                'status': english.get('status'), 'evidence_level': english.get('evidence_level'),
                'reason': english.get('reason'),
                'externally_verified': english.get('support_verified', False),
                'committed': english.get('committed', False),
            })
            if probe['expected'] == 'quantity':
                target = build(probe['quantity'], None)
                values = bindings(english)
                quantities.append({
                    'case': case['id'], 'probe': probe['id'], 'original_grade': grade,
                    'matched_return_binding': any(equal(v, target) for v in values),
                    'answer_is_partial': english.get('status') == 'partial_description',
                    'positive_description': english.get('matches_description'),
                    'externally_verified': english.get('support_verified', False),
                    'committed': english.get('committed', False),
                })
    correct = [r for r in rows if r['english_grade'].startswith('correct')]
    return {
        'file': str(path), 'sha256': hashlib.sha256(raw).hexdigest(),
        'manifest_sha256': receipt['manifest_sha256'],
        'automatic_summary': receipt['summary'],
        'correct_english_positives': len(correct), 'english_positive_total': len(rows),
        'correct_native_positives': sum(r.get('native_grade', '').startswith('correct')
                                        for r in rows if r.get('native_grade')),
        'native_positive_total': sum(r.get('native_grade') is not None for r in rows),
        'correct_answer_quality': dict(Counter(
            'partial_description' if r['status'] == 'partial_description' else
            'probable' if r['status'] == 'probable' else r['evidence_level'] for r in correct)),
        'source_integrity': {
            'texts_preserved': all(c['source_preserved'] for c in receipt['cases']),
            'answers_uncommitted': all(c['source_answers_uncommitted'] for c in receipt['cases']),
            'no_durable_claims_added': all(c['durable_claims_unchanged'] for c in receipt['cases']),
            'no_durable_entities': all(c['durable_entities'] == 0 for c in receipt['cases']),
            'no_durable_events': all(c['durable_events'] == 0 for c in receipt['cases']),
        },
        'quantity_binding_review': quantities,
        'answerable_probes': rows,
    }


def main(baseline, revised, output):
    old, new = review(Path(baseline)), review(Path(revised))
    report = {
        'scope': 'Authored frozen wording, used during diagnosis; not a blind holdout or a release score gate.',
        'notes': [
            'English probes exercise interpretation and native proof/readout. Native probes bypass the English question adapter.',
            'The two quantity probes have English readout only; raw quantity descriptions do not ground the unknown dimension or unit.',
            'Closed and partial agreement are relative to the supplied source interpretation, not external truth verification.',
            'Quantity binding review is stricter than searching serialized traces and does not modify frozen grades.',
        ],
        'identical_manifest': old['manifest_sha256'] == new['manifest_sha256'],
        'baseline': old, 'revised': new,
    }
    Path(output).write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')
    print({label: {k: value[k] for k in ('correct_english_positives', 'english_positive_total',
                                      'correct_native_positives', 'native_positive_total',
                                      'correct_answer_quality', 'source_integrity')}
           for label, value in (('baseline', old), ('revised', new))})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('baseline')
    parser.add_argument('revised')
    parser.add_argument('output')
    args = parser.parse_args()
    main(args.baseline, args.revised, args.output)
