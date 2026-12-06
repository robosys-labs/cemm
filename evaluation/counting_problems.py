"""Score natural questions, including missing answers, against an external sample.

Run with PYTHONPATH=. python evaluation/counting_problems.py SVAMP.json output.json
Dataset: https://github.com/arkilpatel/SVAMP/blob/main/SVAMP.json
"""
import hashlib
import json
import random
import sys
from fractions import Fraction
from pathlib import Path

from cemm_grounded import Engine


def probe(body, question, expected):
    with Engine(chronological=True) as engine:
        engine.read(body)
        answer = engine.ask(question)
        values = []
        for row in answer.get('bindings', []):
            values.extend(v['value']['fraction'] for v in row.values()
                          if isinstance(v, dict) and v.get('type') == 'Number' and not v['unit'])
        passed = (answer['status'] == 'supported' and len(values) == 1
                  and Fraction(values[0]) == Fraction(str(expected)) and engine.verify(answer))
        def source_gap(gap):
            trace = engine.decoding_trace(gap['input']) or {}
            rejected = [event for event in trace.get('events', ())
                        if event.get('reason') == gap['reason'] and event.get('origin')]
            event = rejected[-1] if rejected else {}
            return {**{k: gap[k] for k in ('step', 'text', 'reason')},
                    'origin': event.get('origin'), 'span': event.get('span')}

        return {
            'body': body, 'question': question, 'expected': expected, 'passed': passed,
            'status': answer['status'], 'complete': answer['complete'], 'values': values,
            'query_gap': answer.get('query_gap'), 'source_gaps': [
                source_gap(gap) for gap in engine.w.gaps],
            'proof_sources': [t['text'] for t in answer.get('trace', {}).values()],
        }


if __name__ == '__main__':
    raw = Path(sys.argv[1]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == '5be77703a6d891ae476d7c082787ad361392aa02453b132516cdd5f4e7934e3e'
    # Fix and sample indices before inspecting text or running either system.
    sample = random.Random(40731).sample(json.loads(raw), 30)
    if '--unseen' in sys.argv[3:]:
        development = {'chal-717','chal-520','chal-704','chal-468','chal-892',
                       'chal-498','chal-794','chal-902','chal-42','chal-110'}
        sample = [item for item in json.loads(raw) if item['ID'] not in development]
    rows = []
    for item in sample:
        try:
            row = probe(item['Body'], item['Question'], item['Answer'])
        except Exception as error:
            row = {'body': item['Body'], 'question': item['Question'], 'expected': item['Answer'],
                   'passed': False, 'error': f'{type(error).__name__}: {error}'}
        rows.append(dict(id=item['ID'], **row))
    Path(sys.argv[2]).write_text(json.dumps(rows, indent=2), encoding='utf-8')
    print('Exact, complete, replay-verified:', sum(r['passed'] for r in rows), '/', len(rows))
