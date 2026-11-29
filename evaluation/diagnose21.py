"""Architecture diagnostics on exposed development text, never a new holdout.

Run this script with the runtime selected by PYTHONPATH from outside either
package directory. M20 and M21 use the same excerpts, obligations and scoring.
Before-read raw-word availability is distinct from decoder integration. Native
proofs, query completeness and proof attribution to the source are separate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import statistics
import time

import cemm_grounded
from cemm_grounded import Engine, Form, Ref, atom
from cemm_grounded.grounding import atoms
from cemm_grounded.inspection import source_coverage
from cemm_grounded.model import decode, encode
from cemm_grounded.reading import split_units
from cemm_grounded.reasoning import Reasoner
from generalization20 import EXTERNAL


K = lambda label: Ref(label, 'kind')


def source_reasoner(engine, input_id):
    """Recheck source-backed projected roots, excluding seed-only answers.

    Projection already carries audited role, taxonomy and scope consequences.
    Filtering those roots avoids crediting a seed-only proof, even if it is the
    first proof returned by the ordinary engine query. Prior source context is
    allowed when it is an actual dependency of this source-backed projection.
    """
    roots, provenance = engine.w.projected()
    selected = []
    for root in roots:
        traces = engine.w.explain_trace(provenance[root.id]['dependencies'])
        if any(t['input'] == input_id and t['rule'] in {'source_meaning','retained_meaning'}
               for t in traces.values()):
            selected.append(root)
    return Reasoner(selected, max_work=16000)


def check(engine, node, source_view):
    if node is None:
        return {'mapped': False, 'status': 'unmapped', 'sound_support': False,
                'complete_verified': False, 'source_support': False}
    answer = engine.ask_meaning(node)
    sound = bool(answer.get('proof_verified'))
    local = source_view.query(engine.w.normalize(node))
    local_sound = bool(local.proof) and all(source_view.verify(p) for p in local.proof)
    source_inputs = sorted({t['input'] for t in answer.get('trace', {}).values()
                            if t['rule'] in {'source_meaning','retained_meaning'}})
    return {
        'mapped': True, 'query': encode(node), 'status': answer['status'],
        'proof_verified': sound, 'complete': bool(answer.get('complete')),
        'complete_verified': answer['status'] == 'supported' and engine.verify(answer),
        # A conflict includes a supported positive; it must fail a foil too.
        'sound_support': answer['status'] in {'supported', 'conflict'} and sound,
        'answer_source_inputs': source_inputs,
        'source_status': local.status, 'source_proof_verified': local_sound,
        'source_support': local.status == 'supported' and local_sound,
        'source_conflict': local.status == 'conflict' and local_sound,
        'source_evidence': [x['id'] for x in local.evidence],
    }


def decode_trace(engine, input_id):
    method = getattr(engine, 'decoding_trace', None)
    return method(input_id) if method is not None else None


def external(corpus=EXTERNAL):
    rows = []
    for name, url, text, obligations in corpus:
        units = split_units(text)
        assert len(units) == len(obligations), (name, len(units), len(obligations))
        with Engine() as engine:
            for number, (unit, gold) in enumerate(zip(units, obligations), 1):
                before = source_coverage(engine.w, unit)
                start = time.perf_counter()
                engine.read(unit)
                elapsed = (time.perf_counter() - start) * 1000
                source = engine.grounding_report()['sources'][-1]
                view = source_reasoner(engine, source['input'])
                probes = []
                for obligation in gold:
                    positive = check(engine, obligation['query'], view)
                    foil = check(engine, obligation['foil'], view)
                    probes.append({'obligation': obligation['label'],
                                   'positive': positive, 'foil': foil})
                rows.append({
                    'document': name, 'url': url, 'sentence': number,
                    'input': source['input'], 'text': unit,
                    'evaluation_point': 'immediately_after_read',
                    'initial_coverage': before,
                    'after_read_coverage': source_coverage(engine.w, unit),
                    'status': source['status'], 'claims': source['claims'],
                    'gaps': source['gaps'], 'clarifications': source['clarification_ids'],
                    'trace': decode_trace(engine, source['input']),
                    'probes': probes, 'read_ms': round(elapsed, 3),
                    'all_obligations_source_supported': all(
                        p['positive']['source_support'] and not p['foil']['sound_support']
                        for p in probes),
                    'all_obligations_complete_verified': all(
                        p['positive']['source_support'] and p['positive']['complete_verified']
                        and not p['foil']['sound_support'] for p in probes),
                })
    return rows


def controlled():
    """Mechanism regressions, deliberately separate from ordinary prose."""
    cold_air = atom('state_restriction', subject=K('air'),
                    condition=atom('state', subject=K('air'), dimension='cold', value=True))
    vapor = atom('physical_form', subject=K('water'), form=Ref('gas', 'phase'))
    cases = [
        ('noun_action_branch', 'Heat is energy.',
         atom('isa', subject=K('heat'), kind=K('energy')),
         atom('isa', subject=K('energy'), kind=K('heat'))),
        ('generic_argument_scope', 'A person opens a door.',
         None, None),
        ('modified_subject', 'Cold air travels through space.',
         atom('motion', subject=cold_air, route=K('space')),
         atom('state', subject=K('air'), dimension='cold', value=True)),
        ('phase_subject', 'Water vapor travels through space.',
         atom('motion', subject=vapor, route=K('space')),
         atom('state', subject=K('water'), dimension='phase', value=Ref('gas', 'phase'))),
    ]
    rows = []
    for label, text, positive, foil in cases:
        with Engine() as engine:
            before = source_coverage(engine.w, text)
            engine.read(text)
            source = engine.grounding_report()['sources'][0]
            view = source_reasoner(engine, source['input'])
            checks = {'positive': check(engine, positive, view), 'foil': check(engine, foil, view)}
            means = [n for tr, (n, _) in engine.w.claims.items()
                     if engine.w.traces[tr].rule == 'source_meaning']
            open_retained = any(a.predicate == 'open' for n in means for a in atoms(n))
            no_world_witness = not engine.w.entities and not engine.w.events
            if label == 'generic_argument_scope':
                passed = open_retained and no_world_witness and not engine.w.gaps
            else:
                passed = (checks['positive']['source_support']
                          and checks['positive']['complete_verified']
                          and not checks['foil']['sound_support'] and no_world_witness)
            rows.append({'case': label, 'text': text, 'initial_coverage': before,
                         'status': source['status'], 'claims': source['claims'],
                         'gaps': source['gaps'], 'trace': decode_trace(engine, source['input']),
                         'checks': checks, 'concrete_entities': len(engine.w.entities),
                         'actual_events': len(engine.w.events), 'passed': passed})
    return rows


def group(rows):
    probes = [p for row in rows for p in row['probes']]
    failures = {}
    for row in rows:
        trace = row.get('trace') or {}
        failure = trace.get('failure') or {}
        events = {event['id']: event for event in trace.get('events', [])}
        origins = failure.get('origin_events') or [failure.get('origin_event')]
        for event_id in dict.fromkeys(origins):
            origin = events.get(event_id, {})
            if origin:
                key = origin.get('stage', '?') + ':' + origin.get('component', '?')
                failures[key] = failures.get(key, 0) + 1
    words = sum(row['initial_coverage']['word_count'] for row in rows)
    available = sum(row['initial_coverage']['available_words'] for row in rows)
    nonfunction = sum(row['initial_coverage']['nonfunction_words'] for row in rows)
    nonfunction_available = sum(row['initial_coverage']['available_nonfunction_words'] for row in rows)
    alignment = [(row.get('trace') or {}).get('word_integration') for row in rows]
    alignment = [report for report in alignment if report is not None]
    alignment_words = sum(report['word_count'] for report in alignment)
    integrated = sum(report['integrated_words'] for report in alignment)
    alignment_nonfunction = sum(report['nonfunction_words'] for report in alignment)
    integrated_nonfunction = sum(report['integrated_nonfunction_words'] for report in alignment)
    return {
        'sentences': len(rows), 'source_words': words,
        'lexically_available_words': available,
        'lexically_available_pct': round(100 * available / words, 2) if words else None,
        'nonfunction_words': nonfunction,
        'lexically_available_nonfunction_words': nonfunction_available,
        'lexically_available_nonfunction_pct': round(100 * nonfunction_available / nonfunction, 2) if nonfunction else None,
        'alignment_measured_sentences': len(alignment),
        'native_aligned_words': integrated if alignment else None,
        'native_aligned_pct': round(100 * integrated / alignment_words, 2) if alignment_words else None,
        'native_aligned_nonfunction_pct': round(100 * integrated_nonfunction / alignment_nonfunction, 2) if alignment_nonfunction else None,
        'alignment_is_conservative_estimate': True,
        'alignment_certifies_contextual_correctness': False,
        'status': {s: sum(row['status'] == s for row in rows)
                   for s in ('grounded', 'partial', 'unresolved')},
        'obligations': len(probes),
        'mapped_obligations': sum(p['positive']['mapped'] for p in probes),
        'source_supported_obligations': sum(p['positive']['source_support'] for p in probes),
        'complete_verified_obligations': sum(p['positive']['source_support'] and
                                             p['positive']['complete_verified'] for p in probes),
        'sound_supported_foils': sum(p['foil']['sound_support'] for p in probes),
        'mapped_foils': sum(p['foil']['mapped'] for p in probes),
        'all_obligations_source_supported': sum(row['all_obligations_source_supported'] for row in rows),
        'all_obligations_complete_verified': sum(row['all_obligations_complete_verified'] for row in rows),
        'causal_failures_by_stage_component': failures,
        'failure_count_unit': 'causal origin events; multiple rejected alternatives may exceed sentence count',
        'median_read_ms': round(statistics.median(row['read_ms'] for row in rows), 3) if rows else None,
    }


def summarize(rows):
    summary = group(rows)
    for field in ('available_pct', 'nonfunction_available_pct'):
        summary[field] = {
            f'{low}-<{high}' if high < 101 else f'{low}-100': group([
                row for row in rows if row['initial_coverage'][field] is not None
                and low <= row['initial_coverage'][field] < high])
            for low, high in ((0, 20), (20, 40), (40, 60), (60, 80), (80, 101))}
    return summary


def fingerprints():
    root = Path(cemm_grounded.__file__).resolve().parent
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.iterdir()) if p.suffix in {'.py', '.json'}}


def run(corpus=EXTERNAL, *, corpus_label='unchanged generalization20.EXTERNAL; exposed development sample', corpus_sha256=None):
    rows = external(corpus)
    mechanisms = controlled()
    return {
        'schema': 'cemm.architecture-evaluation/1', 'profile': Engine.PROFILE,
        'runtime_directory': str(Path(cemm_grounded.__file__).resolve().parent),
        'runtime_sha256': fingerprints(),
        'evaluator_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'corpus': corpus_label, 'corpus_sha256': corpus_sha256,
        'coverage_note': 'Pre-read lexical availability is not contextual grounding. Native word alignment is a conservative execution-based estimate, not a formal bound or certification; recorded separately when available.',
        'scoring_note': 'Every prespecified obligation remains in the denominator. Source-only proof support, complete replay verification and foil support are separate. Conflict fails positives and foils.',
        'rows': rows, 'summary': summarize(rows),
        'controlled_mechanisms': mechanisms,
        'controlled_summary': {'cases': len(mechanisms), 'passed': sum(r['passed'] for r in mechanisms)},
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--corpus', type=Path,
                        help='Precommitted JSON documents with encoded native obligations; default is the exposed M20 sample.')
    args = parser.parse_args()
    if args.corpus:
        payload = json.loads(args.corpus.read_text())
        corpus = [(document['name'], document['url'], document['text'],
                   [[{'label': p['label'], 'query': decode(p.get('query')),
                      'foil': decode(p.get('foil'))} for p in sentence]
                    for sentence in document['obligations']])
                  for document in payload['documents']]
        result = run(corpus, corpus_label=payload['label'],
                     corpus_sha256=hashlib.sha256(args.corpus.read_bytes()).hexdigest())
    else:
        result = run()
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'profile': result['profile'], 'summary': result['summary'],
                      'controlled_summary': result['controlled_summary']}, indent=2))
