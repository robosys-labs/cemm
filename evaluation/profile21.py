"""Bounded read-cost comparison on the unchanged twelve-sentence M20 sample.

Initialization, lexical coverage and report serialization are outside the read
timer. Diagnostics are compared with the same runtime, with native semantic
digests checked for equality. This is a local microbenchmark, not a throughput
or population estimate. No new unrestricted prose is selected here.
"""
import argparse
from dataclasses import asdict
import hashlib
import inspect
import json
from pathlib import Path
import statistics
import time

from cemm_grounded import Engine
from cemm_grounded.inspection import source_coverage
from cemm_grounded.model import encode
from cemm_grounded.reading import split_units
from diagnose21 import EXTERNAL, fingerprints


def semantic_snapshot(world):
    return {
        'claims': {tr: [encode(n), occurrence] for tr, (n, occurrence) in world.claims.items()},
        'gaps': world.gaps,
        'entities': [asdict(entity) for entity in world.entities.values()],
        'events': [asdict(event) for event in world.events],
        'history': [[encode(ref), slot, encode(rows)] for (ref, slot), rows in world.history.items()],
        'focus': encode(world.focus), 'meaning_focus': encode(getattr(world, 'meaning_focus', None)),
        'discourse': encode([world.discourse_participants, world.discourse_focus,
                             world.discourse_input, world.discourse_step]),
    }


def one_run(options):
    milliseconds = []
    coverage = []
    semantics = []
    trace_events = trace_bytes = 0
    for name, _, text, _ in EXTERNAL:
        with Engine(**options) as engine:
            for sentence in split_units(text):
                before = source_coverage(engine.w, sentence)
                start = time.perf_counter_ns()
                engine.read(sentence)
                milliseconds.append((time.perf_counter_ns() - start) / 1_000_000)
                coverage.append({'document': name, 'text': sentence,
                                 'all_word_pct': before['available_pct'],
                                 'nonfunction_word_pct': before['nonfunction_available_pct'],
                                 'word_count': before['word_count'],
                                 'available_words': before['available_words']})
            semantics.append(semantic_snapshot(engine.w))
            method = getattr(engine, 'decoding_trace', None)
            if method:
                report = method()
                trace_events += sum(len(row['events']) for row in report['sources'])
                trace_bytes += len(json.dumps(report, ensure_ascii=False, separators=(',', ':')).encode())
    canonical = json.dumps(semantics, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return {'total_read_ms': round(sum(milliseconds), 3),
            'per_sentence_ms': [round(value, 3) for value in milliseconds],
            'semantic_sha256': hashlib.sha256(canonical.encode()).hexdigest(),
            'trace_events': trace_events, 'trace_json_bytes': trace_bytes,
            'initial_word_coverage': coverage}


def run(repeats):
    supported = 'diagnostics' in inspect.signature(Engine).parameters
    modes = [('enabled', {'diagnostics': True}), ('disabled', {'diagnostics': False})] if supported else [('unavailable', {})]
    output = {}
    # One warmup per mode. Rotate measured mode order across repetitions to
    # reduce systematic order effects without claiming controlled hardware.
    for _, options in modes:
        one_run(options)
    measured = {name: [] for name, _ in modes}
    for index in range(repeats):
        order = modes if index % 2 == 0 else list(reversed(modes))
        for name, options in order:
            measured[name].append(one_run(options))
    for name, _ in modes:
        runs = measured[name]
        assert len({row['semantic_sha256'] for row in runs}) == 1, 'nondeterministic_semantics'
        output[name] = {'median_total_read_ms': statistics.median(row['total_read_ms'] for row in runs),
                        'initial_word_coverage': runs[0]['initial_word_coverage'],
                        'runs': [{key: value for key, value in row.items() if key != 'initial_word_coverage'} for row in runs]}
    signatures = {result['runs'][0]['semantic_sha256'] for result in output.values()}
    equivalent = len(signatures) == 1
    assert equivalent, 'diagnostics_changed_native_semantics'
    ratio = (output['enabled']['median_total_read_ms'] / output['disabled']['median_total_read_ms']) if supported else None
    return {'profile': Engine.PROFILE, 'runtime_sha256': fingerprints(),
            'evaluator_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'corpus': 'unchanged generalization20.EXTERNAL; exposed development sample',
            'sentences': sum(len(split_units(text)) for _, _, text, _ in EXTERNAL),
            'repeats': repeats, 'read_only_timer': True,
            'initialization_coverage_serialization_excluded': True,
            'semantic_equality_across_modes': equivalent,
            'trace_enabled_to_disabled_median_ratio': round(ratio, 3) if ratio else None,
            'modes': output}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--repeats', type=int, default=5, choices=range(1, 12))
    args = parser.parse_args()
    result = run(args.repeats)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'profile': result['profile'], 'sentences': result['sentences'],
                      'repeats': result['repeats'],
                      'medians_ms': {name: mode['median_total_read_ms'] for name, mode in result['modes'].items()},
                      'trace_enabled_to_disabled_median_ratio': result['trace_enabled_to_disabled_median_ratio'],
                      'semantic_equality_across_modes': result['semantic_equality_across_modes']}, indent=2))
