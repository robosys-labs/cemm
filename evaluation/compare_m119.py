"""Compare frozen observations without changing either grader or source text."""
import argparse
from collections import Counter
import json
from pathlib import Path


def questions(result):
    for case in result['cases']:
        for question in case.get('questions', []):
            yield case, question, 'main'
        for question in case.get('before_lessons', []):
            yield case, question, 'before_lessons'
        for question in case.get('transfer', {}).get('questions', []):
            yield case, question, 'learned_transfer'


def key(case, question, phase):
    return case['id'], phase, question.get('id', question['text'])


def observed(question):
    answer = question.get('conversational', {})
    return {
        'grade': question.get('frozen_grade', question.get('assessment', {}).get('grade')),
        'evidence_band': question.get('evidence_band'),
        'status': answer.get('status'),
        'reason': answer.get('reason'),
        'query_reason': question.get('strict', {}).get('reason'),
        'native_target_constructed': question.get('native_target') is not None,
        'native_evidence_band': question.get('native_evidence_band'),
        'observed_labels': question.get('assessment', {}).get('observed_labels'),
        'matches_description': answer.get('matches_description'),
        'ambiguous': answer.get('ambiguous'),
        'identity_resolved': answer.get('identity_resolved'),
    }


def control_summary(result):
    rows = [(c, q, p) for c, q, p in questions(result)
            if q.get('expected') in {'unknown', 'not_supported'}]
    summaries = {}
    for group in ('external', 'authored'):
        selected = [(c, q, p) for c, q, p in rows if c['group'] == group]
        positive = []
        for case, q, phase in selected:
            a = q.get('conversational', {})
            if (a.get('status') == 'supported'
                    or a.get('status') == 'probable' and a.get('answer_status') == 'supported'
                    or a.get('status') == 'partial_description' and a.get('matches_description') is True):
                positive.append({'case': case['id'], 'phase': phase,
                                 'question': q['text'], 'evidence_band': q['evidence_band']})
        summaries[group] = {
            'questions': len(selected),
            'native_target_constructed': sum(q.get('native_target') is not None for _, q, _ in selected),
            'english_query_meaning_open': sum(q.get('strict', {}).get('reason') == 'query_meaning_open'
                                              for _, q, _ in selected),
            'positive_readouts': positive,
        }
    return summaries


def source_summary(result):
    output = {}
    for group in ('external', 'authored'):
        cases = [c for c in result['cases'] if c.get('group') == group]
        units = [u for c in cases for u in c.get('source_snapshot', {}).get('units', [])]
        roots = [a for u in units for a in u.get('alternatives', []) if a['provider'] == 'native_graph']
        output[group] = {
            'units': len(units),
            'units_with_native_graph': sum(any(a['provider'] == 'native_graph' for a in u.get('alternatives', [])) for u in units),
            'units_with_lexical_flag_and_closed_scope': sum(any(a['provider'] == 'native_graph' and a.get('lexical')
                                                      and not a.get('scope_open') for a in u.get('alternatives', [])) for u in units),
            'native_graph_alternatives': len(roots),
            'read_seconds': round(sum(c.get('read_seconds', 0) for c in cases), 6),
            'all_question_routes_seconds': round(sum(q.get('question_seconds', 0)
                                                     for c in cases for q in c.get('questions', [])), 6),
            'graph_exhausted_cases': [c['id'] for c in cases if c.get('source_snapshot', {}).get('graph_exhausted')],
        }
    return output


def compare(baseline, revised):
    if baseline['manifest_sha256'] != revised['manifest_sha256']:
        raise ValueError('authored_manifest_changed')
    if baseline['external_manifest_sha256'] != revised['external_manifest_sha256']:
        raise ValueError('external_manifest_changed')
    first = {key(c, q, p): (c, q) for c, q, p in questions(baseline)}
    second = {key(c, q, p): (c, q) for c, q, p in questions(revised)}
    if first.keys() != second.keys():
        raise ValueError('question_schedule_changed')
    delta = []
    for address, (case, question) in first.items():
        other, next_question = second[address]
        if case.get('source_case') != other.get('source_case'):
            raise ValueError('source_or_probe_changed:' + case['id'])
        old, new = observed(question), observed(next_question)
        delta.append({'case': case['id'], 'phase': address[1], 'id': address[2],
                      'group': case['group'], 'question': question['text'],
                      'expected': question['expected'], 'before': old, 'after': new,
                      'changed': old != new})
    return {
        'scope': baseline['scope'],
        'manifest_sha256': baseline['manifest_sha256'],
        'external_manifest_sha256': baseline['external_manifest_sha256'],
        'unchanged_source_and_question_schedule': True,
        'baseline': {'runtime': baseline['runtime'], 'runtime_stable': baseline.get('runtime_unchanged_during_run'),
                     'summary': baseline['summary'], 'controls': control_summary(baseline),
                     'source': source_summary(baseline)},
        'revised': {'runtime': revised['runtime'], 'runtime_stable': revised.get('runtime_unchanged_during_run'),
                    'summary': revised['summary'], 'controls': control_summary(revised),
                    'source': source_summary(revised)},
        'grade_transitions': dict(Counter(str(row['before']['grade']) + ' -> ' + str(row['after']['grade']) for row in delta)),
        'observations': delta,
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('baseline')
    parser.add_argument('revised')
    parser.add_argument('output')
    args = parser.parse_args()
    result = compare(json.loads(Path(args.baseline).read_text()), json.loads(Path(args.revised).read_text()))
    Path(args.output).write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps({k: v['summary'] for k, v in result.items() if k in {'baseline', 'revised'}}, sort_keys=True))
