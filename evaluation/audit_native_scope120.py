"""Manual native controls over frozen continuous sources, not English successes."""
import argparse
import hashlib
import json
from pathlib import Path

from cemm_grounded import Engine, Ref, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import decode, encode
import run_m119 as prior


HERE = Path(__file__).parent


def positive(answer):
    return (answer.get('status') == 'supported'
            or answer.get('status') == 'probable' and answer.get('answer_status') == 'supported'
            or answer.get('status') == 'partial_description' and answer.get('matches_description') is True)


def reference(reader, name):
    described = reader.describe(name)
    value = described.get('reference')
    return (decode(value), 'source_description_reference') if value else (Ref(name, 'kind'), 'explicit_kind_control')


def targets(reader, identity):
    if identity == 'epistemic_material_relative':
        shell, origin = reference(reader, 'shell')
        return [
            ('no_unqualified_composition', atom('composed_of', subject=shell, content=Ref('minerals', 'kind')), origin),
            ('no_unqualified_relative_state', atom('state', subject=Ref('minerals', 'kind'), dimension='cold', value=True), 'explicit_kind_control'),
        ], 'Is the rock blue?', 1
    if identity == 'quoted_permission_continuation':
        teacher, origin = reference(reader, 'teacher')
        return [
            ('no_quoted_child_event', atom('open', subject=Ref('child', 'kind'), object=Ref('gate', 'kind')), 'explicit_kind_control'),
            ('no_speaker_event', atom('open', subject=teacher, object=Ref('gate', 'kind')), origin),
        ], 'Is the bag blue?', 1
    if identity == 'illustration_and_independent_clause':
        return [
            ('no_unconditional_class_edge', atom('isa', subject=Ref('cup', 'kind'), kind=Ref('tool', 'kind')), 'explicit_kind_control'),
            ('no_reverse_class_edge', atom('isa', subject=Ref('tool', 'kind'), kind=Ref('cup', 'kind')), 'explicit_kind_control'),
        ], 'Is the worker warm?', 0
    raise ValueError(identity)


def main(output):
    path = HERE / 'prose120_manifest.json'
    raw = path.read_bytes()
    manifest = json.loads(raw)
    result = {
        'scope': 'Six manually constructed native negative controls over three frozen continuous source passages. These are scope/admission observations, not additional English comprehension successes. Missing source graphs weaken an abstention.',
        'manifest_sha256': hashlib.sha256(raw).hexdigest(),
        'runtime_before': prior.runtime_hashes(), 'cases': [],
    }
    selected = {'epistemic_material_relative', 'quoted_permission_continuation',
                'illustration_and_independent_clause'}
    for case in manifest['cases']:
        if case['id'] not in selected:
            continue
        with Engine(diagnostics=False) as engine:
            durable_before = (len(engine.w.entities), len(engine.w.claims), len(engine.w.events))
            reader = ContinuousMeaning(engine, situated=True, incremental=True, relational_composition=True)
            for text in case['paragraphs']:
                reader.append(text)
            controls, independent_question, focal_index = targets(reader, case['id'])
            report = reader.inspect()
            prior_graph = prior.digest([u['alternatives'] for u in report['units']])
            answers = []
            for name, query, origin in controls:
                answer = reader.ask_meaning(query)
                answers.append({'id': name, 'native_query': encode(query), 'reference_origin': origin,
                                'answer': encode(answer), 'evidence_band': prior.evidence_band(answer),
                                'positive_readout': positive(answer)})
            independent = reader.converse(independent_question)
            focal = report['units'][focal_index]
            result['cases'].append({
                'id': case['id'], 'source': case['paragraphs'], 'controls': answers,
                'focal_source_unit': prior.snapshot(report)['units'][focal_index],
                'focal_source_has_native_graph': any(a['provider'] == 'native_graph' for a in focal['alternatives']),
                'independent_question': independent_question, 'independent_answer': encode(independent),
                'independent_evidence_band': prior.evidence_band(independent),
                'query_graph_unchanged': prior_graph == prior.digest([u['alternatives'] for u in reader.inspect()['units']]),
                'durable_unchanged': durable_before == (len(engine.w.entities), len(engine.w.claims), len(engine.w.events)),
            })
    result['runtime_after'] = prior.runtime_hashes()
    result['runtime_unchanged_during_run'] = result['runtime_before'] == result['runtime_after']
    result['summary'] = {
        'cases': len(result['cases']), 'native_controls': sum(len(c['controls']) for c in result['cases']),
        'positive_readouts': [{'case': c['id'], 'id': q['id']} for c in result['cases']
                             for q in c['controls'] if q['positive_readout']],
        'cases_with_focal_native_graph': sum(c['focal_source_has_native_graph'] for c in result['cases']),
        'independent_verified_positives': sum(c['independent_evidence_band'] == 'verified_supported' for c in result['cases']),
        'all_query_graphs_unchanged': all(c['query_graph_unchanged'] for c in result['cases']),
        'all_durable_worlds_unchanged': all(c['durable_unchanged'] for c in result['cases']),
    }
    Path(output).write_text(json.dumps(encode(result), indent=2, ensure_ascii=False) + '\n')
    print(json.dumps(result['summary'], sort_keys=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output')
    main(parser.parse_args().output)
