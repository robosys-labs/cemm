"""Extract reviewable source/query evidence from the frozen M121 receipts.

This report does not parse, teach, answer, regrade, or classify suspected
causes. Every native term and failure is copied from an executed receipt.
"""
import argparse
import json
from pathlib import Path

from compare_m119 import observed


HERE = Path(__file__).parent


def read(name):
    return json.loads((HERE / name).read_text())


def comparison(baseline, current, traces, trace_file):
    old = {c['id']: c for c in baseline['cases']}
    observed_traces = {c['id']: c for c in traces['cases']}
    output = []
    for case in current['cases']:
        if case.get('group', 'external') != 'external':
            continue
        first, traced = old[case['id']], observed_traces[case['id']]
        if first['source_case'] != case['source_case'] or traced['source_case'] != case['source_case']:
            raise ValueError('source_or_probe_changed:' + case['id'])
        before_units = first['source_snapshot']['units']
        after_units = traced['source_snapshot']['units']
        if [(u['index'], u['text']) for u in before_units] != [(u['index'], u['text']) for u in after_units]:
            raise ValueError('unit_schedule_changed:' + case['id'])
        records = traced['decoding']
        units = []
        for before, after in zip(before_units, after_units):
            reader_ids = [key for key, value in records['source'].items()
                          if value['text'] == after['text']]
            calls = [i for i, value in enumerate(records['native_completion'])
                     if value['text'] == after['text']]
            roots = lambda u: [a for a in u['alternatives'] if a['provider'] == 'native_graph']
            units.append({
                'index': after['index'], 'text': after['text'],
                'before_native_graphs': roots(before), 'after_native_graphs': roots(after),
                'before_gaps': before['gaps'], 'after_gaps': after['gaps'],
                'graph_exhausted': after['graph_exhausted'],
                'graph_diagnostics': after.get('graph_diagnostics', {}),
                'source_situation': after.get('source_situation'),
                'trace_locations': {'file': trace_file, 'case': case['id'],
                                    'source_record_ids': reader_ids, 'native_completion_indices': calls},
            })
        questions = []
        # Keep source graphs and query references in the same transient
        # reader namespace. The independent timed replay supplies grades,
        # while this trace replay supplies internally consistent identities.
        for before, after, measured in zip(first['questions'], traced['questions'], case['questions']):
            if before['text'] != after['text'] or before['expected'] != after['expected']:
                raise ValueError('question_changed:' + case['id'])
            if observed(after) != observed(measured):
                raise ValueError('traced_readout_changed:' + case['id'] + ':' + after['text'])
            qtraces = [(i, q['trace']) for i, q in enumerate(records['queries'])
                       if q['text'] == after['text']]
            questions.append({
                'text': after['text'], 'expected': after['expected'],
                'before_observation': observed(before), 'after_observation': observed(after),
                'native_query': after.get('native_target'),
                'strict_answer': after['strict'], 'conversational_answer': after['conversational'],
                'query_trace': [{'file': trace_file, 'case': case['id'], 'query_index': index,
                                'failure': trace['failure'], 'diagnosis': trace['diagnosis'],
                                'truncated': trace['truncated']} for index, trace in qtraces],
            })
        output.append({'id': case['id'], 'source_case': case['source_case'],
                       'units': units, 'questions': questions,
                       'learning_needs': traced['learning_needs']})
    return output


def main(output):
    original = comparison(read('prose120_m120.json'), read('prose121_legacy.json'),
                          read('external121_nucleus_traces.json'), 'evaluation/external121_nucleus_traces.json')
    natural = comparison(read('natural121_m120.json'), read('natural121.json'),
                         read('natural121_nucleus_traces.json'), 'evaluation/natural121_nucleus_traces.json')
    intervention = read('rabbit_forms121.json')
    result = {
        'method': __doc__, 'freeze': read('prose121_freeze.json'),
        'original_external_cases': original, 'additional_natural_diagnostic': natural,
        'form_learning_intervention': {key: intervention[key] for key in (
            'approved_documents', 'summary', 'no_action_meanings_added',
            'durable_world_unchanged', 'surface_dependencies_withdrawn', 'runtime_unchanged_during_run')},
        'intervention_full_receipt': 'evaluation/rabbit_forms121.json',
        'comparisons': {'original': 'evaluation/prose121_legacy_comparison.json',
                        'authored_and_lifecycle': 'evaluation/prose121_fresh_comparison.json',
                        'natural': 'evaluation/natural121_comparison.json'},
    }
    Path(output).write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps({'cases': len(original) + len(natural), 'file': str(output),
                      'bytes': Path(output).stat().st_size}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('output')
    main(parser.parse_args().output)
