"""Read and fresh-Engine initialization costs on the exposed M20 twelve sentences.

Select M21 or M22 with PYTHONPATH from outside both package directories. Each
runtime must preserve native semantics with diagnostics off/on; different
runtime revisions may intentionally differ. Coverage and serialization are
outside read timers. Local timings are not a production-throughput claim.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import statistics
import time

from cemm_grounded import Engine
from cemm_grounded.inspection import source_coverage
from cemm_grounded.reading import split_units
from diagnose21 import EXTERNAL, fingerprints
from diagnose22 import canonical, corpus_fingerprint, word_fractions
from profile21 import semantic_snapshot


def one_run(diagnostics):
    timings, initialization, coverage, semantics = [], [], [], []
    trace_events = trace_bytes = 0
    for document, _, text, _ in EXTERNAL:
        start = time.perf_counter_ns()
        engine = Engine(diagnostics=diagnostics)
        initialization.append((time.perf_counter_ns() - start) / 1_000_000)
        with engine:
            for number, sentence in enumerate(split_units(text), 1):
                before = source_coverage(engine.w, sentence)
                start = time.perf_counter_ns()
                engine.read(sentence)
                timings.append((time.perf_counter_ns() - start) / 1_000_000)
                coverage.append({'document': document, 'sentence': number, 'text': sentence,
                                 **word_fractions(before)})
                semantics.append(hashlib.sha256(canonical(semantic_snapshot(engine.w)).encode()).hexdigest())
            trace = engine.decoding_trace()
            trace_events += sum(len(source['events']) for source in trace['sources'])
            trace_bytes += len(canonical(trace).encode())
    return {
        'total_read_ms': sum(timings), 'per_sentence_read_ms': timings,
        'total_initialization_ms': sum(initialization),
        'per_document_initialization_ms': initialization,
        'semantic_sha256': hashlib.sha256(canonical(semantics).encode()).hexdigest(),
        'per_sentence_semantic_sha256': semantics,
        'trace_events': trace_events, 'trace_json_bytes': trace_bytes,
        'initial_word_coverage': coverage,
    }


def run(repeats):
    modes = [('disabled', False), ('enabled', True)]
    for _, diagnostics in modes:
        one_run(diagnostics)
    measured = {name: [] for name, _ in modes}
    for index in range(repeats):
        for name, diagnostics in (modes if index % 2 == 0 else list(reversed(modes))):
            measured[name].append(one_run(diagnostics))
    output = {}
    for name, _ in modes:
        runs = measured[name]
        assert len({run['semantic_sha256'] for run in runs}) == 1, 'nondeterministic_native_semantics'
        assert all(run['initial_word_coverage'] == runs[0]['initial_word_coverage']
                   for run in runs), 'nondeterministic_initial_coverage'
        output[name] = {
            'median_total_read_ms': statistics.median(run['total_read_ms'] for run in runs),
            'median_total_initialization_ms': statistics.median(run['total_initialization_ms'] for run in runs),
            'initial_word_coverage': runs[0]['initial_word_coverage'],
            'runs': [{key: value for key, value in run.items() if key != 'initial_word_coverage'}
                     for run in runs],
        }
    equal = output['enabled']['runs'][0]['semantic_sha256'] == output['disabled']['runs'][0]['semantic_sha256']
    assert equal, 'diagnostics_changed_native_semantics'
    assert output['enabled']['initial_word_coverage'] == output['disabled']['initial_word_coverage'], 'diagnostics_changed_initial_coverage'
    return {
        'schema': 'cemm.read-profile/2', 'profile': Engine.PROFILE,
        'runtime_sha256': fingerprints(),
        'evaluator_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'evaluator_dependencies_sha256': {
            name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ('profile21.py', 'diagnose22.py', 'diagnose21.py', 'generalization20.py')},
        'corpus': 'unchanged generalization20.EXTERNAL; exposed development sample',
        'corpus_sha256': corpus_fingerprint(),
        'evaluation_use': 'implementation development; not fresh generalization evidence',
        'documents': len(EXTERNAL),
        'sentences': sum(len(split_units(text)) for _, _, text, _ in EXTERNAL),
        'repeats': repeats, 'warmup_runs_per_mode': 1,
        'read_only_timer': True, 'initialization_coverage_serialization_excluded': True,
        'initialization_policy': 'Fresh in-memory Engine per document, measured separately; runtime imports and OS-cache cold starts are not measured.',
        'semantic_snapshot_policy': 'profile21.semantic_snapshot after every sentence; diagnostic metadata excluded',
        'semantic_equality_across_modes': equal,
        'trace_enabled_to_disabled_median_ratio': output['enabled']['median_total_read_ms'] / output['disabled']['median_total_read_ms'],
        'modes': output,
    }


def compare(result, baseline):
    assert result['schema'] == baseline['schema'], 'incomparable_profile_schemas'
    assert result['corpus_sha256'] == baseline['corpus_sha256'], 'incomparable_corpora'
    comparison = {'baseline_profile': baseline['profile'], 'current_profile': result['profile'],
                  'semantic_equality_required_across_revisions': False, 'modes': {}}
    for name in ('disabled', 'enabled'):
        before, after = baseline['modes'][name], result['modes'][name]
        values = {}
        for field in ('median_total_read_ms', 'median_total_initialization_ms'):
            a, b = before[field], after[field]
            values[field] = {'baseline': a, 'current': b,
                             'change_pct': 100 * (b / a - 1) if a else None}
        values['native_semantics_equal_across_revisions'] = before['runs'][0]['semantic_sha256'] == after['runs'][0]['semantic_sha256']
        comparison['modes'][name] = values
    return comparison


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--repeats', type=int, default=5, choices=range(1, 12))
    parser.add_argument('--baseline', type=Path,
                        help='Optional profile22 JSON from M21; adds comparison without requiring cross-revision semantic equality.')
    args = parser.parse_args()
    result = run(args.repeats)
    if args.baseline:
        result['comparison'] = compare(result, json.loads(args.baseline.read_text()))
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'profile': result['profile'], 'sentences': result['sentences'],
                      'repeats': result['repeats'],
                      'medians_ms': {name: {key: mode[key] for key in ('median_total_read_ms', 'median_total_initialization_ms')}
                                     for name, mode in result['modes'].items()},
                      'semantic_equality_across_modes': result['semantic_equality_across_modes'],
                      'comparison': result.get('comparison')}, indent=2))
