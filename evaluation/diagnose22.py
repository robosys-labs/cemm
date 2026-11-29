"""Comparable M21/M22 diagnostics on the already exposed twelve sentences.

Select the runtime with PYTHONPATH and run outside either package directory.
Source proof attribution and all positive/foil obligations reuse diagnose21.
Retained typed operands are counted separately from claims and native word
alignment. This is implementation-development evidence, not a fresh holdout.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cemm_grounded
from cemm_grounded import Engine, Number
from cemm_grounded.model import decode, encode
import diagnose21 as previous


def canonical(value):
    return json.dumps(encode(value), sort_keys=True, ensure_ascii=False,
                      separators=(',', ':'))


def corpus_fingerprint():
    return hashlib.sha256(canonical(previous.EXTERNAL).encode()).hexdigest()


def word_fractions(coverage):
    """Keep both numerators and denominators, including unknown source words."""
    return {
        'all_words': {'numerator': coverage['available_words'],
                      'denominator': coverage['word_count'],
                      'pct': coverage['available_pct']},
        'nonfunction_words': {'numerator': coverage['available_nonfunction_words'],
                             'denominator': coverage['nonfunction_words'],
                             'pct': coverage['nonfunction_available_pct']},
        'measure': 'lexical_availability_not_contextual_certification',
    }


def alignment_fractions(trace):
    alignment = (trace or {}).get('word_integration')
    if alignment is None:
        return None
    fraction = lambda n, d: {'numerator': n, 'denominator': d,
                            'pct': round(100 * n / d, 2) if d else None}
    return {
        'all_words': fraction(alignment['integrated_words'], alignment['word_count']),
        'nonfunction_words': fraction(alignment['integrated_nonfunction_words'],
                                     alignment['nonfunction_words']),
        'measure': 'conservative_native_alignment_not_contextual_certification',
    }


def _nominals(value):
    """Walk retained serialized graphs; speculative trace values are excluded."""
    if isinstance(value, dict):
        if value.get('type') == 'Atom' and value.get('predicate') == 'unresolved_nominal':
            yield value
        for child in value.values():
            yield from _nominals(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from _nominals(child)


def nominal_retention(row):
    nodes = {}
    for container, values in (('claim', row['claims']), ('gap', row['gaps'])):
        for index, value in enumerate(values):
            detail = value.get('detail', {})
            retained = (value.get('meaning') if container == 'claim' else
                        [detail.get(key) for key in ('meaning', 'attachment', 'attachments')])
            for node in _nominals(retained):
                key = canonical(node)
                entry = nodes.setdefault(key, {'node': node, 'containers': []})
                owner = {'kind': container, 'index': index}
                if owner not in entry['containers']:
                    entry['containers'].append(owner)
    spans = set()
    for entry in nodes.values():
        roles = dict(entry['node']['roles'])
        start, end = decode(roles.get('start')), decode(roles.get('end'))
        entry['source_span'] = None
        entry['span_status'] = 'not_retained'
        if start is not None or end is not None:
            valid = (isinstance(start, Number) and isinstance(end, Number)
                     and start.unit == end.unit == ''
                     and start.value.denominator == end.value.denominator == 1
                     and 0 <= start.value < end.value <= len(row['text'])
                     and row['text'][int(start.value):int(end.value)] == roles.get('surface'))
            entry['span_status'] = 'exact_native_offsets' if valid else 'invalid_native_offsets'
            if valid:
                a, b = int(start.value), int(end.value)
                entry['source_span'] = {'start': a, 'end': b, 'text': row['text'][a:b]}
                spans.add((a, b))
    nominal_gaps = [gap for gap in row['gaps']
                    if gap['reason'] == 'unresolved_nominal_modifier']
    return {
        'operand_holes': len(nodes),
        'holes_in_claim_graphs': sum(any(c['kind'] == 'claim' for c in n['containers'])
                                     for n in nodes.values()),
        'holes_in_retained_gaps': sum(any(c['kind'] == 'gap' for c in n['containers'])
                                     for n in nodes.values()),
        'distinct_source_spans': len(spans),
        'nominal_modifier_gaps': len(nominal_gaps),
        'nominal_gaps_without_typed_attachment': sum(not any(_nominals(gap['detail']))
                                                    for gap in nominal_gaps),
        'nodes': list(nodes.values()),
        'count_unit': 'distinct retained unresolved_nominal nodes, including source offsets when present; repeated graph copies are deduplicated',
        'semantic_credit': 'retention only; neither assertion support nor contextual grounding',
    }


def run():
    rows = previous.external()
    for row in rows:
        row['word_measures'] = {
            'before_read_lexical_availability': word_fractions(row['initial_coverage']),
            'after_read_lexical_availability': word_fractions(row['after_read_coverage']),
            'native_alignment_estimate': alignment_fractions(row['trace']),
        }
        row['nominal_retention'] = nominal_retention(row)
    summary = previous.summarize(rows)
    summary['nominal_retention'] = {
        key: sum(row['nominal_retention'][key] for row in rows)
        for key in ('operand_holes', 'holes_in_claim_graphs', 'holes_in_retained_gaps',
                    'distinct_source_spans', 'nominal_modifier_gaps',
                    'nominal_gaps_without_typed_attachment')}
    summary['nominal_retention']['sentences_with_typed_holes'] = sum(
        bool(row['nominal_retention']['operand_holes']) for row in rows)
    aligned = [row['word_measures']['native_alignment_estimate'] for row in rows
               if row['word_measures']['native_alignment_estimate'] is not None]
    summary['native_alignment_counts'] = {
        group: {field: sum(item[group][field] for item in aligned)
                for field in ('numerator', 'denominator')}
        for group in ('all_words', 'nonfunction_words')} if aligned else None
    return {
        'schema': 'cemm.architecture-evaluation/2', 'profile': Engine.PROFILE,
        'runtime_directory': str(Path(cemm_grounded.__file__).resolve().parent),
        'runtime_sha256': previous.fingerprints(),
        'evaluator_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'evaluator_dependencies_sha256': {
            Path(module.__file__).name: hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
            for module in (previous, __import__('generalization20'))},
        'corpus': 'unchanged generalization20.EXTERNAL; exposed development sample',
        'corpus_sha256': corpus_fingerprint(),
        'evaluation_use': 'implementation development; not fresh generalization evidence',
        'coverage_note': 'Pre-read lexical availability includes unknown words in the denominator. Native alignment, typed-hole retention and source-backed proof support are separate measures; none alone certifies external comprehension.',
        'scoring_note': 'All prespecified obligations and foils are unchanged from diagnose21. Unmapped obligations remain failures; source-specific positive proof, complete verification and globally supported foils are separate.',
        'rows': rows, 'summary': summary,
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = run()
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'profile': result['profile'], 'summary': result['summary']}, indent=2))
