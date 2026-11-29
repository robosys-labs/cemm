"""Score natural questions, including missing answers, against an external sample.

Run with PYTHONPATH=. python evaluation/counting_problems.py SVAMP.json output.json
Dataset: https://github.com/arkilpatel/SVAMP/blob/main/SVAMP.json
"""
import argparse
import hashlib
import json
import random
import re
import xml.etree.ElementTree as ET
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
        passed = (expected is not None and answer['status'] == 'supported' and len(values) == 1
                  and Fraction(values[0]) == Fraction(str(expected)) and engine.verify(answer))
        if expected is None:
            passed = not answer['complete'] and not values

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


def asdiv_cases(raw, exclusions, held_out_grade=None):
    assert hashlib.sha256(raw).hexdigest() == 'ef8904068482919ac48c8eeaaf6df344b8a308ba66d048c2d4d87eab82dc4929'
    def normalized(text):
        return ' '.join(re.findall(r'[a-z0-9]+', text.lower()))
    seen = {normalized(r['Body']) for r in json.loads(exclusions.read_bytes())}
    types = {'Addition','Subtraction','Common-Division','Sum','Difference','Comparison',
             'TVQ-Final','TVQ-Change','TVQ-Initial','Surplus','Floor-Division'}
    problems = ET.fromstring(raw).findall('.//Problem')
    grades = {str(held_out_grade)} if held_out_grade else {'1','2'}
    if held_out_grade:
        seen.update(normalized(p.findtext('Body') or '') for p in problems
                    if p.attrib['Grade'].isdigit() and int(p.attrib['Grade']) < held_out_grade)
    for problem in problems:
        if problem.attrib['Grade'] not in grades or problem.findtext('Solution-Type') not in types:
            continue
        answer = re.fullmatch(r'\s*(\d+)(?:\s*\([^()]*\))?\s*', problem.findtext('Answer') or '')
        body = problem.findtext('Body') or ''
        if answer and normalized(body) not in seen:
            if held_out_grade:
                seen.add(normalized(body))
            yield {'ID':problem.attrib['ID'], 'Body':body, 'Question':problem.findtext('Question'),
                   'Answer':int(answer[1])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--unseen', action='store_true', help='All SVAMP cases outside the development set')
    parser.add_argument('--exclude-svamp', type=Path, help='Exclude matching SVAMP bodies from ASDiv')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--held-out-grade', type=int, choices=[3,4,5],
                       help='Exclude SVAMP, all earlier grades, and duplicates within this grade')
    group.add_argument('--grade-three', action='store_const', const=3, dest='held_out_grade',
                       help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.held_out_grade and not args.exclude_svamp:
        parser.error('--held-out-grade requires --exclude-svamp')
    raw = args.dataset.read_bytes()
    if args.exclude_svamp:
        sample = asdiv_cases(raw, args.exclude_svamp, args.held_out_grade)
    elif args.dataset.name == 'counting_stories.json':
        sample = [{'ID':name,'Body':body,'Question':query,'Answer':answer}
                  for name,body,query,answer in json.loads(raw)]
    else:
        assert hashlib.sha256(raw).hexdigest() == '5be77703a6d891ae476d7c082787ad361392aa02453b132516cdd5f4e7934e3e'
        development = {'chal-717','chal-520','chal-704','chal-468','chal-892',
                       'chal-498','chal-794','chal-902','chal-42','chal-110'}
        items = json.loads(raw)
        sample = ([item for item in items if item['ID'] not in development] if args.unseen
                  else random.Random(40731).sample(items, 30))
    rows = []
    for item in sample:
        try:
            row = probe(item['Body'], item['Question'], item['Answer'])
        except Exception as error:
            row = {'body': item['Body'], 'question': item['Question'], 'expected': item['Answer'],
                   'passed': False, 'error': f'{type(error).__name__}: {error}'}
        rows.append(dict(id=item['ID'], **row))
    args.output.write_text(json.dumps(rows, indent=2), encoding='utf-8')
    for numeric in (True, False):
        subset = [r for r in rows if (r['expected'] is not None) == numeric]
        if subset:
            print('Numeric' if numeric else 'Unresolved', sum(r['passed'] for r in subset), '/', len(subset))


if __name__ == '__main__':
    main()
