"""Unchanged-source external replay with built-in decoding observations.

Select the runtime using an absolute PYTHONPATH. Expected answers are used
only by the unchanged grader, never as input to the reader or its learning.
The natural suite preserves its original read-first question schedule.
"""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import time
import traceback

import run_m119 as prior
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.decoding_trace import DecodeTrace
from cemm_grounded.language import Grounder
from cemm_grounded.model import encode
import cemm_grounded.continuous_meaning as continuous_module
import cemm_grounded.meaning_graph as graph_module


HERE = Path(__file__).parent


@contextmanager
def observe(enabled):
    """Use the native observer without changing construction or proof rules."""
    records = {'source': {}, 'queries': [], 'native_completion': []}
    if not enabled:
        yield records
        return
    original_process, original_decode = Engine._process, Grounder.decode
    original_completion = continuous_module.complete_native_island

    def process(world, record):
        previous = world.diagnostics, world.trace_limit
        world.diagnostics, world.trace_limit = True, 4096
        try:
            return original_process(world, record)
        finally:
            trace = world.decoding_records.get(record['id'])
            if trace and record['id'].startswith('hypothetical:continuous:'):
                records['source'][record['id']] = trace
            world.diagnostics, world.trace_limit = previous

    def decode(grounder, text, query=False):
        world = grounder.w
        if not query or getattr(world, 'decoding_observer', None) is not None:
            return original_decode(grounder, text, query)
        observer = DecodeTrace(world, text, world.input_id, limit=4096)
        old_observer = getattr(world, 'decoding_observer', None)
        old_selected = getattr(world, '_decode_selected', set())
        world.decoding_observer, world._decode_selected = observer, set()
        value, error = None, None
        try:
            value = original_decode(grounder, text, query)
            return value
        except Exception as exc:
            error = exc
            raise
        finally:
            records['queries'].append({'text': text, 'return': encode(value),
                                      'trace': observer.finish(world, error)})
            world.decoding_observer, world._decode_selected = old_observer, old_selected

    def completion(world, text, group, references, **options):
        # The graph provider calls recursive constructors directly, outside
        # Engine._process. Observe that real execution too; returned native
        # roots are recorded separately from successful speculative events.
        if getattr(world, 'decoding_observer', None) is not None:
            return original_completion(world, text, group, references, **options)
        observer = DecodeTrace(world, text, world.input_id, limit=4096)
        old_observer = getattr(world, 'decoding_observer', None)
        old_selected = getattr(world, '_decode_selected', set())
        world.decoding_observer, world._decode_selected = observer, set()
        value, error = None, None
        try:
            value = original_completion(world, text, group, references, **options)
            return value
        except Exception as exc:
            error = exc
            raise
        finally:
            records['native_completion'].append({
                'text': text, 'options': options,
                'retained_roots': [encode(choice.node) for choice in value[0]] if value else [],
                'completion_diagnostics': encode(value[1]) if value else None,
                'trace': observer.finish(world, error),
            })
            world.decoding_observer, world._decode_selected = old_observer, old_selected

    Engine._process, Grounder.decode = staticmethod(process), decode
    continuous_module.complete_native_island = graph_module.complete_native_island = completion
    try:
        yield records
    finally:
        Engine._process, Grounder.decode = staticmethod(original_process), original_decode
        continuous_module.complete_native_island = graph_module.complete_native_island = original_completion


def snapshot(report):
    result = prior.snapshot(report)
    for saved, unit in zip(result['units'], report['units']):
        for key in ('graph_diagnostics', 'context_continuation', 'source_situation',
                    'source_references'):
            if key in unit:
                saved[key] = encode(unit[key])
    result['consensus_units'] = encode(report['consensus'].get('units', []))
    result['graph_attempted'] = report['graph'].get('attempted')
    return result


def run_case(case, *, pre_read_questions, traces, namespace=None):
    with Engine(diagnostics=False) as engine:
        reader = ContinuousMeaning(engine.w, situated=True, relational_composition=True,
                                   incremental=True)
        # Only observer-equivalence checks supply this common address space
        # for two isolated readers. Ordinary corpus replay keeps native UUIDs.
        if namespace is not None:
            reader._source_namespace = namespace
        durable = len(engine.w.entities), len(engine.w.claims), len(engine.w.events)
        if pre_read_questions:
            before = reader.inspect()
            for probe in case['questions']:
                answer = reader._ask_agreed(probe['text'], before)
                if answer['status'] == 'unknown':
                    reader._ask_probable(probe['text'], before, answer)
        with observe(traces) as records:
            report, prefixes, seconds = prior.read(reader, case['paragraphs'])
        before = prior.digest([u['alternatives'] for u in report['units']])
        questions = []
        for probe in case['questions']:
            # One traced strict decoding, followed by the unchanged measured
            # routes. Trace timings are deliberately excluded from query time.
            if traces:
                with observe(True) as query_trace:
                    reader._ask_agreed(probe['text'], report)
                records['queries'].extend(query_trace['queries'])
            questions.append(prior.query(reader, report, probe, external=True))
        return {
            'id': case['id'], 'group': 'external', 'source_case': case,
            'pre_read_question_schedule': pre_read_questions,
            'prefixes': prefixes, 'read_seconds': seconds,
            'questions': questions, 'source_snapshot': snapshot(report),
            'learning_needs': encode(reader.learning_needs()),
            'decoding': records if traces else None,
            'source_preserved': reader.text == ' '.join(case['paragraphs']),
            'query_graph_unchanged': before == prior.digest(
                [u['alternatives'] for u in reader.inspect()['units']]),
            'durable_world_unchanged': durable ==
                (len(engine.w.entities), len(engine.w.claims), len(engine.w.events)),
        }


def main(output, suite, only, traces):
    manifest = HERE / ('realistic91_manifest.json' if suite == 'original'
                       else 'natural121_manifest.json')
    raw = manifest.read_bytes()
    data = json.loads(raw)
    cases = data if isinstance(data, list) else data['cases']
    if only:
        cases = [case for case in cases if case['id'] in only]
    result = {'suite': suite, 'manifest_sha256': hashlib.sha256(raw).hexdigest(),
              'runtime_before': prior.runtime_hashes(), 'cases': [],
              'method': 'Unchanged natural source/question text; native strict, conversational '
                        'and frozen literal grades kept separate; no teaching.',
              'diagnostics_enabled': traces}
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    for case in cases:
        started = time.perf_counter()
        try:
            row = run_case(case, pre_read_questions=suite == 'original', traces=traces)
        except Exception as exc:
            row = {'id': case['id'], 'error': repr(exc), 'traceback': traceback.format_exc()}
        row['elapsed_seconds'] = round(time.perf_counter() - started, 6)
        result['cases'].append(row)
        result['summary'] = prior.summarize(result['cases'])
        path.write_text(json.dumps(encode(result), indent=2, ensure_ascii=False) + '\n')
        print(case['id'], row.get('error') or
              [(q['text'], q['frozen_grade'], q['evidence_band']) for q in row['questions']],
              flush=True)
    result['runtime_after'] = prior.runtime_hashes()
    result['runtime_unchanged_during_run'] = result['runtime_before'] == result['runtime_after']
    path.write_text(json.dumps(encode(result), indent=2, ensure_ascii=False) + '\n')
    print(json.dumps(result['summary'], sort_keys=True), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output')
    parser.add_argument('--suite', choices=('original', 'natural'), default='original')
    parser.add_argument('--only', nargs='*')
    parser.add_argument('--traces', action='store_true')
    args = parser.parse_args()
    main(args.output, args.suite, args.only, args.traces)
