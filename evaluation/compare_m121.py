"""Compare exact external sources and question schedules without regrading.

The frozen literal grades and conversational evidence levels stay separate.
Native construction coverage is a diagnostic, never an answer-success score.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from compare_m119 import observed, source_summary, control_summary


def cases(result):
    return [row for row in result['cases'] if row.get('group', 'external') == 'external']


def structural(case):
    units = case.get('source_snapshot', {}).get('units', [])
    return [{
        'unit': unit['index'], 'text': unit['text'],
        'native_graphs': sum(item['provider'] == 'native_graph'
                             for item in unit.get('alternatives', [])),
        'closed_lexical_graphs': sum(item['provider'] == 'native_graph'
                                   and item.get('lexical', False)
                                   and not item.get('scope_open', False)
                                   for item in unit.get('alternatives', [])),
        'graph_exhausted': unit.get('graph_exhausted', False),
        'graph_diagnostics': unit.get('graph_diagnostics', {}),
    } for unit in units]


def compare(baseline, revised):
    before, after = cases(baseline), cases(revised)
    if [row['id'] for row in before] != [row['id'] for row in after]:
        raise ValueError('external_case_schedule_changed')
    observations, structures = [], []
    for first, second in zip(before, after):
        if 'error' in first or 'error' in second:
            raise ValueError('case_execution_error:' + first['id'])
        if first.get('source_case') != second.get('source_case'):
            raise ValueError('source_or_probe_changed:' + first['id'])
        if len(first['questions']) != len(second['questions']):
            raise ValueError('question_schedule_changed:' + first['id'])
        for old, new in zip(first['questions'], second['questions']):
            for key in ('id', 'text', 'expected', 'accept'):
                if old.get(key) != new.get(key):
                    raise ValueError('question_changed:' + first['id'] + ':' + key)
            a, b = observed(old), observed(new)
            observations.append({'case': first['id'], 'id': old.get('id', old['text']),
                'question': old['text'], 'expected': old['expected'],
                'before': a, 'after': b, 'changed': a != b})
        a, b = structural(first), structural(second)
        if [(r['unit'], r['text']) for r in a] != [(r['unit'], r['text']) for r in b]:
            raise ValueError('source_unit_schedule_changed:' + first['id'])
        structures.append({'case': first['id'], 'before': a, 'after': b})

    def receipt(result):
        selected = {**result, 'cases': cases(result)}
        questions = [q for c in selected['cases'] for q in c['questions']]
        positives = [q for q in questions if q.get('expected') not in {'unknown', 'not_supported'}]
        return {
            'runtime_stable': result.get('runtime_unchanged_during_run'),
            'diagnostics_enabled': result.get('diagnostics_enabled', False),
            'questions': len(questions), 'positive_questions': len(positives),
            'positive_literal_grades': dict(Counter(q['frozen_grade'] for q in positives)),
            'conversational_evidence_bands': dict(Counter(q['evidence_band'] for q in questions)),
            'controls': control_summary(selected)['external'],
            'source': source_summary(selected)['external'],
            'all_source_text_preserved': all(c['source_preserved'] for c in selected['cases']),
            'all_query_graphs_unchanged': all(c['query_graph_unchanged'] for c in selected['cases']),
            'all_durable_worlds_unchanged': all(c['durable_world_unchanged'] for c in selected['cases']),
        }

    return {
        'scope': 'Exact external sources and question schedules; no added lessons or regrading.',
        'unchanged_source_and_question_schedule': True,
        'baseline': receipt(baseline), 'revised': receipt(revised),
        'grade_transitions': dict(Counter(str(r['before']['grade']) + ' -> ' + str(r['after']['grade'])
                                           for r in observations)),
        'observations': observations, 'source_construction': structures,
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('baseline'); parser.add_argument('revised'); parser.add_argument('output')
    args = parser.parse_args()
    result = compare(json.loads(Path(args.baseline).read_text()), json.loads(Path(args.revised).read_text()))
    Path(args.output).write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps({key: result[key] for key in ('baseline', 'revised')}, sort_keys=True))
