"""Preserve the prior literal grading and separately compare source lifecycle."""
import argparse
from collections import Counter
import json
from pathlib import Path

from compare_m119 import compare, observed


def compare_all(baseline, revised):
    result = compare(baseline, revised)
    before = {r['id']: r for r in baseline.get('lifecycles', [])}
    after = {r['id']: r for r in revised.get('lifecycles', [])}
    if before.keys() != after.keys():
        raise ValueError('lifecycle_schedule_changed')
    changes = []
    for name, first in before.items():
        second = after[name]
        if first.get('specification') != second.get('specification'):
            raise ValueError('lifecycle_specification_changed:' + name)
        for phase, old in first.get('phases', {}).items():
            new = second.get('phases', {}).get(phase)
            if new is None:
                raise ValueError('lifecycle_phase_missing:' + name + ':' + phase)
            old_questions = {q['id']: q for q in old['questions']}
            new_questions = {q['id']: q for q in new['questions']}
            if old_questions.keys() != new_questions.keys():
                raise ValueError('lifecycle_question_schedule_changed')
            for identity, question in old_questions.items():
                other = new_questions[identity]
                if question['text'] != other['text'] or question['expected'] != other['expected']:
                    raise ValueError('lifecycle_probe_changed')
                a, b = observed(question), observed(other)
                changes.append({'case': name, 'phase': phase, 'id': identity,
                                'question': question['text'], 'expected': question['expected'],
                                'before': a, 'after': b, 'changed': a != b})
    if before:
        result['lifecycle'] = {
            'baseline': baseline['lifecycle_summary'],
            'revised': revised['lifecycle_summary'],
            'grade_transitions': dict(Counter(str(r['before']['grade']) + ' -> ' + str(r['after']['grade'])
                                               for r in changes)),
            'observations': changes,
        }
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('baseline')
    parser.add_argument('revised')
    parser.add_argument('output')
    arguments = parser.parse_args()
    result = compare_all(json.loads(Path(arguments.baseline).read_text()),
                         json.loads(Path(arguments.revised).read_text()))
    Path(arguments.output).write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps({name: result[name]['summary'] for name in ('baseline', 'revised')}, sort_keys=True))
