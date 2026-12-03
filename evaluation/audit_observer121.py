"""Trace on/off equivalence with the same source identity namespace.

Independent transient readers normally receive different native UUIDs. The
paired readers here have an explicit common namespace, in isolated Engines,
so source addresses and derived proof identifiers can be compared exactly.
No source, constructor, proof, budget, or expected-answer input is changed.
"""
import argparse
import json
from pathlib import Path

from run_m121 import HERE, run_case
from run_m119 import runtime_hashes


def semantic(value):
    if isinstance(value, dict):
        return {key: semantic(child) for key, child in value.items()
                if 'seconds' not in key and key != 'decoding'}
    if isinstance(value, list):
        return [semantic(child) for child in value]
    return value


def main(output):
    result = {'scope': __doc__, 'runtime_before': runtime_hashes(), 'cases': []}
    for suite, filename in (('original', 'realistic91_manifest.json'),
                            ('natural', 'natural121_manifest.json')):
        data = json.loads((HERE / filename).read_text())
        cases = data if isinstance(data, list) else data['cases']
        for case in cases:
            namespace = 'reading:observer121:' + case['id']
            common = {'pre_read_questions': suite == 'original', 'namespace': namespace}
            plain = run_case(case, traces=False, **common)
            traced = run_case(case, traces=True, **common)
            row = {'suite': suite, 'case': case['id'], 'namespace': namespace,
                   'source_snapshots_equal': plain['source_snapshot'] == traced['source_snapshot'],
                   'learning_needs_equal': plain['learning_needs'] == traced['learning_needs'],
                   'answers_equal': semantic(plain['questions']) == semantic(traced['questions']),
                   'entire_semantic_receipt_equal': semantic(plain) == semantic(traced),
                   'all_queries_pure': all(r['query_graph_unchanged'] and r['durable_world_unchanged']
                                           for r in (plain, traced))}
            result['cases'].append(row)
            Path(output).write_text(json.dumps(result, indent=2) + '\n')
            print(json.dumps(row), flush=True)
    result['runtime_after'] = runtime_hashes()
    result['runtime_unchanged'] = result['runtime_before'] == result['runtime_after']
    result['all_equal'] = all(row['entire_semantic_receipt_equal'] and row['all_queries_pure']
                              for row in result['cases'])
    Path(output).write_text(json.dumps(result, indent=2) + '\n')
    if not result['all_equal'] or not result['runtime_unchanged']:
        raise SystemExit('observer_semantic_difference')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('output')
    main(parser.parse_args().output)
