"""Frozen, authored breadth diagnostic with separate native and English probes.

No runtime edits, source rewrites, teaching of expected answers or accept-string
grading. Bindings are native values; proposition checks use the engine's native
query interface. Results are observations, not a comprehension-score gate.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import time

import cemm_grounded
from cemm_grounded import Engine, Ref, Var, Number, Form, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import Atom, encode, decode
from cemm_grounded.reasoning import semantic_key


MANIFEST = Path(__file__).with_name('composition113_manifest.json')


def build(spec, world):
    if not isinstance(spec, dict):
        return spec
    if 'predicate' in spec:
        return atom(spec['predicate'], **{k: build(v, world) for k, v in spec.items()
                                        if k != 'predicate'})
    if 'identity' in spec:
        label = spec['identity']
        exact = [r for r, e in world.entities.items() if e.label == label]
        candidates = exact or [r for r, e in world.entities.items()
                               if e.kind == label or Ref(label, 'kind') in world.type_paths(r)]
        if len(candidates) > 1:
            raise ValueError('diagnostic_identity_ambiguous:' + label)
        return candidates[0] if candidates else Ref(label, 'kind')
    if 'kind' in spec:
        return Ref(spec['kind'], 'kind')
    if 'ref' in spec:
        return Ref(*spec['ref'])
    if 'number' in spec:
        return Number(spec['number'], spec.get('unit', ''))
    if 'var' in spec and 'op' not in spec:
        return Var(spec['var'], spec.get('sort', 'entity'))
    if 'op' in spec:
        return Form(spec['op'], tuple(build(x, world) for x in spec['args']),
                    build(spec['var'], world) if 'var' in spec else None,
                    build(spec['domain'], world) if 'domain' in spec else None)
    raise ValueError('invalid_diagnostic_native_term')


def outcome(answer):
    return answer.get('answer_status') if answer.get('status') == 'probable' else answer.get('status')


def native_values(value):
    if isinstance(value, dict):
        if value.get('type') in {'Ref', 'Number', 'Atom', 'Form', 'Var'}:
            try:
                yield decode(value)
            except (ValueError, TypeError, KeyError):
                pass
        for child in value.values():
            yield from native_values(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from native_values(child)


def bindings(answer):
    rows = answer.get('bindings') or answer.get('native_answer', {}).get('bindings') or []
    return [decode(value) for row in rows for key, value in row.items()
            if not key.startswith('@')]


def equal(left, right):
    if isinstance(left, Number) and isinstance(right, Number):
        if left == right:
            return True
        from cemm_grounded.quantities import canonical
        try:
            return canonical(left) == canonical(right)
        except (ValueError, TypeError, KeyError):
            return False
    return semantic_key(left) == semantic_key(right)


def grade(spec, answer, world):
    expected = spec['expected']
    status = outcome(answer)
    if answer.get('status') == 'error':
        return 'error'
    if expected == 'no_positive':
        return 'appropriate_control' if status != 'supported' else 'unsupported_positive'
    if expected == 'unavailable':
        return 'appropriate_control' if status in {'unknown', 'conflict'} else 'unsupported_answer'
    if expected in {'supported', 'denied'}:
        return 'correct' if status == expected else 'missed' if status in {'unknown', 'conflict'} else 'incorrect'
    if expected == 'binding':
        target = build(spec['binding'], world)
        values = bindings(answer)
        return 'correct_binding' if status == 'supported' and any(equal(v, target) for v in values) else 'missed_binding' if not values else 'incorrect_binding'
    if expected == 'quantity':
        target = build(spec['quantity'], world)
        values = [v for v in native_values(answer) if isinstance(v, Number)]
        if status in {'unknown', 'conflict'} and not answer.get('partial_description'):
            return 'missed_quantity'
        if not any(equal(v, target) for v in values):
            return 'missed_quantity' if not values else 'incorrect_quantity'
        if spec.get('requires_partial') and (answer.get('committed') or answer.get('support_verified')):
            return 'unlicensed_quantity_grounding'
        return 'correct_partial_quantity' if spec.get('requires_partial') else 'correct_quantity'
    raise ValueError('unknown_diagnostic_expectation:' + expected)


def query(reader, text=None, native=None):
    try:
        return encode(reader.converse(text) if text is not None else reader.ask_meaning(native))
    except Exception as exc:
        return {'status': 'error', 'error': repr(exc)}


def snapshot(result):
    return {
        'units': [{k: encode(row[k]) for k in ('index', 'text', 'gaps', 'alternatives', 'source_activation')
                   if k in row} for row in result['units']],
        'entities': [{'reference': encode(ref), 'label': e.label, 'kind': e.kind,
                      'provisional': e.provisional} for ref, e in result['scene_base'].entities.items()],
        'work': result['work'],
        'semantic_dependencies': encode(result['consensus'].get('semantic_dependencies', {})),
    }


def run_case(case):
    started = time.perf_counter()
    with Engine(diagnostics=False) as engine:
        source_reader = ContinuousMeaning(engine, situated=True, incremental=True)
        before_claims = len(engine.w.claims)
        prefixes = []
        for paragraph in case['paragraphs']:
            result = source_reader.append(paragraph)
            prefixes.append(snapshot(result))
        world = result['scene_base']
        rows = []
        for spec in case['probes']:
            row = {**spec}
            if spec['expected'] == 'retained':
                target = build(spec['native'], world)
                observed = native_values([prefixes[-1]['units'], prefixes[-1]['semantic_dependencies']])
                row['retention_grade'] = 'retained' if any(isinstance(v, (Atom, Form)) and equal(v, target) for v in observed) else 'not_retained'
                row['native_target'] = encode(target)
            else:
                if spec.get('question'):
                    answer = query(source_reader, text=spec['question'])
                    row['english'] = answer
                    row['english_grade'] = grade(spec, answer, world)
                if spec.get('native'):
                    try:
                        target = build(spec['native'], world)
                        answer = query(source_reader, native=target)
                        row['native_target'] = encode(target)
                        row['native_answer'] = answer
                        row['native_grade'] = grade(spec, answer, world)
                    except Exception as exc:
                        row['native_answer'] = {'status': 'error', 'error': repr(exc)}
                        row['native_grade'] = 'error'
            rows.append(row)
        return {
            **case, 'prefixes': prefixes, 'probes': rows,
            'source_preserved': source_reader.text == ' '.join(case['paragraphs']),
            'durable_entities': len(engine.w.entities), 'durable_events': len(engine.w.events),
            'durable_claims_unchanged': len(engine.w.claims) == before_claims,
            'source_answers_uncommitted': all(not row.get('english', {}).get('committed') and
                                             not row.get('native_answer', {}).get('committed') for row in rows),
            'elapsed_seconds': round(time.perf_counter() - started, 6),
        }


def main(output):
    raw = MANIFEST.read_bytes()
    manifest = json.loads(raw)
    runtime = Path(cemm_grounded.__file__).parent
    report = {
        'scope': manifest['scope'], 'manifest_sha256': hashlib.sha256(raw).hexdigest(),
        'runtime_directory': str(runtime),
        'runtime_sha256': {str(p.relative_to(runtime)): hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in sorted(runtime.glob('*.py'))},
        'cases': [],
    }
    out = Path(output)
    out.parent.mkdir(parents=True, exist_ok=True)
    for case in manifest['cases']:
        try:
            row = run_case(case)
        except Exception as exc:
            row = {**case, 'error': repr(exc)}
        report['cases'].append(row)
        out.write_text(json.dumps(encode(report), indent=2, ensure_ascii=False) + '\n')
        print(case['id'], row.get('error') or [(q['id'], q.get('english_grade'), q.get('native_grade'), q.get('retention_grade'))
                                               for q in row['probes']], flush=True)
    report['summary'] = {
        'english': dict(Counter(q['english_grade'] for c in report['cases'] for q in c['probes'] if 'english_grade' in q)),
        'native': dict(Counter(q['native_grade'] for c in report['cases'] for q in c['probes'] if 'native_grade' in q)),
        'retention': dict(Counter(q['retention_grade'] for c in report['cases'] for q in c['probes'] if 'retention_grade' in q)),
        'case_errors': sum('error' in c for c in report['cases']),
    }
    out.write_text(json.dumps(encode(report), indent=2, ensure_ascii=False) + '\n')
    print('summary', report['summary'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output')
    main(parser.parse_args().output)
