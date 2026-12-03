"""M120 evaluation using unchanged M119 question/answer measurement helpers.

Select the runtime with absolute PYTHONPATH. The legacy suite preserves the
original external and M119 authored manifests. The fresh suite adds a frozen
six-passage manifest plus a separate persistent source lifecycle observation.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import tempfile

import run_m119 as prior
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import encode


HERE = Path(__file__).parent


def durable(engine):
    return (len(engine.w.entities), len(engine.w.claims), len(engine.w.events))


def identities(reader, labels):
    return {label: reader.describe(label).get('reference') for label in labels}


def phase(reader, probes, expected_text):
    report = reader.inspect()
    before = prior.digest([u['alternatives'] for u in report['units']])
    questions = [prior.query(reader, report, q) for q in probes]
    return {
        'questions': questions,
        'source_snapshot': prior.snapshot(report),
        'source_preserved': reader.text == expected_text,
        'query_graph_unchanged': before == prior.digest(
            [u['alternatives'] for u in reader.inspect()['units']]),
    }


def lifecycle(case):
    spec = case['lifecycle']
    labels = spec['track_labels']
    result = {'id': case['id'], 'specification': spec, 'phases': {}}
    with tempfile.TemporaryDirectory() as folder:
        database = Path(folder) / 'source.db'
        with Engine(database, diagnostics=False) as engine:
            initial_durable = durable(engine)
            reader = ContinuousMeaning(engine, situated=True, incremental=True,
                                       relational_composition=True,
                                       source_id=spec['source_id'])
            for paragraph in case['paragraphs']:
                reader.append(paragraph)
            result['initial_identities'] = identities(reader, labels)
            reader.replace(spec['replacement'])
            result['revised_identities'] = identities(reader, labels)
            result['phases']['after_replace'] = phase(reader, spec['after_replace'],
                                                      spec['replacement'])
            result['durable_unchanged_before_close'] = durable(engine) == initial_durable
        with Engine(database, diagnostics=False) as engine:
            reopened_durable = durable(engine)
            reader = ContinuousMeaning(engine, situated=True, incremental=True,
                                       relational_composition=True,
                                       source_id=spec['source_id'])
            result['reopened_identities'] = identities(reader, labels)
            result['phases']['after_reopen'] = phase(reader, spec['after_reopen'],
                                                     spec['replacement'])
            reader.withdraw()
            result['phases']['after_withdraw'] = phase(reader, spec['after_withdraw'], '')
            result['withdrawn_scene_empty'] = not reader.inspect()['scene_base'].entities
            result['durable_unchanged_after_reopen'] = durable(engine) == reopened_durable
        with Engine(database, diagnostics=False) as engine:
            reader = ContinuousMeaning(engine, situated=True, incremental=True,
                                       relational_composition=True,
                                       source_id=spec['source_id'])
            result['withdrawal_persists'] = reader.text == '' and not reader.inspect()['scene_base'].entities
    result['identity_survives_revision'] = all(
        result['initial_identities'][label] is not None and
        result['initial_identities'][label] == result['revised_identities'][label]
        for label in labels)
    result['identity_survives_reopen'] = all(
        result['revised_identities'][label] is not None and
        result['revised_identities'][label] == result['reopened_identities'][label]
        for label in labels)
    return result


def lifecycle_summary(rows):
    questions = [q for r in rows for phase in r.get('phases', {}).values()
                 for q in phase['questions']]
    controls = [q for q in questions if q['expected'] == 'not_supported']
    return {
        'cases': len(rows), 'questions': len(questions),
        'grades': dict(Counter(q['assessment']['grade'] for q in questions)),
        'evidence_bands': dict(Counter(q['evidence_band'] for q in questions)),
        'controls': len(controls),
        'control_query_meaning_open': sum(q.get('strict', {}).get('reason') == 'query_meaning_open'
                                          for q in controls),
        'positive_control_readouts': [q['id'] for q in controls
                                     if q['assessment']['grade'] == 'unsupported_positive_readout'],
        'case_errors': [r['id'] for r in rows if 'error' in r],
        'all_source_text_preserved': all(p['source_preserved'] for r in rows
                                         for p in r.get('phases', {}).values()),
        'all_query_graphs_unchanged': all(p['query_graph_unchanged'] for r in rows
                                         for p in r.get('phases', {}).values()),
        'all_durable_worlds_unchanged': all(r.get('durable_unchanged_before_close')
                                           and r.get('durable_unchanged_after_reopen') for r in rows),
        'all_identities_survive_revision': all(r.get('identity_survives_revision') for r in rows),
        'all_identities_survive_reopen': all(r.get('identity_survives_reopen') for r in rows),
        'all_withdrawals_persist': all(r.get('withdrawal_persists') for r in rows),
    }


def main(output, suite, only):
    if suite == 'fresh':
        prior.MANIFEST = HERE / 'prose120_manifest.json'
    prior.main(output, only, 'authored' if suite == 'fresh' else 'all')
    if suite != 'fresh':
        return
    result = json.loads(Path(output).read_text())
    manifest = json.loads(prior.MANIFEST.read_text())
    result['lifecycles'] = []
    for case in manifest['cases']:
        if 'lifecycle' not in case or only and case['id'] not in only:
            continue
        try:
            row = lifecycle(case)
        except Exception as exc:
            row = {'id': case['id'], 'error': repr(exc)}
        result['lifecycles'].append(row)
    result['lifecycle_summary'] = lifecycle_summary(result['lifecycles'])
    result['runtime_after'] = prior.runtime_hashes()
    result['runtime_unchanged_during_run'] = result['runtime_before'] == result['runtime_after']
    Path(output).write_text(json.dumps(encode(result), indent=2, ensure_ascii=False) + '\n')
    print('lifecycle', json.dumps(result['lifecycle_summary'], sort_keys=True), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output')
    parser.add_argument('--suite', choices=('legacy', 'fresh'), default='legacy')
    parser.add_argument('--only', nargs='*')
    arguments = parser.parse_args()
    main(arguments.output, arguments.suite, arguments.only)
