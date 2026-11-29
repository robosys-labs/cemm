"""Eight constructed nominal controls, comparable under the M21/M22 runtimes.

Run outside the package directories with the chosen runtime on PYTHONPATH.
These exposed mechanism fixtures are not an unrestricted corpus or a fresh
holdout. Retaining a typed hole earns no proposition-comprehension credit.
Reviewed learning, autonomous decoding, replay and withdrawal have separate
gates. Source proof and global foil checks reuse the M21 evaluation boundary.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import cemm_grounded
from cemm_grounded import Engine, Form, Ref, Var, atom
from cemm_grounded.grounding import atoms
from cemm_grounded.inspection import source_coverage
from cemm_grounded.model import decode, encode
from diagnose21 import check, fingerprints, source_reasoner
from diagnose22 import alignment_fractions, canonical, nominal_retention, word_fractions


K = lambda name: Ref(name, 'kind')


def cold(subject):
    return atom('state', subject=subject, dimension='cold', value=True)


def restricted(name):
    return atom('state_restriction', subject=K(name), condition=cold(K(name)))


def motion(subject, route=None):
    return atom('motion', subject=subject, route=route or K('space'))


def positive(label, query, *, reviewed=False, withdrawal_sensitive=False):
    return {'label': label, 'query': query, 'requires_review': reviewed,
            'withdrawal_sensitive': withdrawal_sensitive}


def foil(label, query):
    return {'label': label, 'query': query}


def source(text, positives, foils, parent=None):
    return {'text': text, 'positives': positives, 'foils': foils,
            'expected_pending_parent': parent}


def fixtures(speaker=Ref('@fixture_speaker', 'entity')):
    """Native obligations are declared before execution; none is parser-derived."""
    movement = motion(restricted('air'))
    door = Var('door', 'entity')
    opening = Form('exists', (atom('open', subject=K('person'), object=door),), door, K('door'))
    intended = atom('intended', content=atom('qualified', content=opening, occurrence=False))
    air_foil = foil('no_blanket_air_property', cold(K('air')))
    return [
        {'id': 'known_copular_property', 'protocol': 'autonomous', 'sources': [source(
            'A machine is a cold device.',
            [positive('classification', atom('isa', subject=K('machine'), kind=K('device'))),
             positive('owned_property', cold(K('machine')))],
            [foil('no_blanket_device_property', cold(K('device')))])]},
        {'id': 'explicit_opaque_classification', 'protocol': 'autonomous', 'sources': [source(
            'Heat energy is energy.',
            [positive('explicit_classification', atom('isa', subject=K('heat energy'), kind=K('energy')))],
            [foil('no_guessed_constituent_equivalence', atom('isa', subject=K('heat energy'), kind=K('heat'))),
             foil('no_reversed_classification', atom('isa', subject=K('energy'), kind=K('heat energy')))])]},
        {'id': 'reviewed_property_transfer', 'protocol': 'transfer_replay_withdrawal', 'sources': [
            source('Blorpy air travels through space.',
                   [positive('restricted_subject', movement, reviewed=True, withdrawal_sensitive=True)],
                   [air_foil], 'motion'),
            source('A machine moves through blorpy space.',
                   [positive('novel_head_and_argument_role', motion(K('machine'), restricted('space')),
                             reviewed=True, withdrawal_sensitive=True)],
                   [foil('no_blanket_space_property', cold(K('space')))], 'motion'),
            source('A machine is a blorpy device.',
                   [positive('novel_copular_classification', atom('isa', subject=K('machine'), kind=K('device')), reviewed=True),
                    positive('novel_copular_owned_property', cold(K('machine')), reviewed=True, withdrawal_sensitive=True)],
                   [foil('no_blanket_device_property', cold(K('device')))], 'isa')]},
        {'id': 'negative_scope', 'protocol': 'reviewed_scope', 'sources': [source(
            'Blorpy air does not travel through space.',
            [positive('negative_motion', Form('not', (movement,)), reviewed=True)],
            [foil('no_positive_motion', movement), air_foil], 'motion')]},
        {'id': 'conditional_scope', 'protocol': 'reviewed_scope', 'sources': [source(
            'If blorpy air travels through space, water is cold.',
            [positive('conditional', Form('if', (movement, cold(K('water')))), reviewed=True)],
            [foil('no_asserted_antecedent', movement), foil('no_asserted_consequence', cold(K('water'))), air_foil], 'motion')]},
        {'id': 'modal_scope', 'protocol': 'reviewed_scope', 'sources': [source(
            'Blorpy air might travel through space.',
            [positive('possible_motion', Form('possible', (movement,)), reviewed=True)],
            [foil('no_actual_motion', movement), air_foil], 'motion')]},
        {'id': 'reported_scope', 'protocol': 'reviewed_scope',
         'context': {'introduce': {'label': 'Ada', 'kind': 'person', 'binding': 'speaker'}},
         'sources': [source('The person says that blorpy air travels through space.',
                            [positive('reported_motion', atom('say', subject=speaker, content=movement), reviewed=True)],
                            [foil('no_asserted_report_content', movement), air_foil], 'say')]},
        {'id': 'purpose_scope', 'protocol': 'reviewed_scope', 'sources': [source(
            'A person uses a blorpy machine to open a door.',
            [positive('restricted_use_object', atom('use', subject=K('person'), object=restricted('machine')), reviewed=True),
             positive('intended_goal', intended)],
            [foil('no_actual_goal_event', opening), foil('no_blanket_machine_property', cold(K('machine')))], 'use')]},
    ]


LESSON = {'operation': 'learn_property', 'surface': 'blorpy', 'known': 'cold',
          'authority': 'explicit reviewed lexical equivalence; never inferred from a test answer'}
PROTOCOLS = {
    'autonomous': ['read', 'probe'],
    'reviewed_scope': ['read', 'probe_before_review', 'review_property', 'probe_after_review'],
    'transfer_replay_withdrawal': ['read_first', 'probe_before_review', 'review_property',
                                 'probe_after_review', 'read_and_probe_novel_sources',
                                 'probe_full_episode_before_reopen', 'reopen_and_probe',
                                 'withdraw_property_and_probe', 'reopen_and_probe_withdrawal'],
}


def read_source(engine, specification):
    coverage = source_coverage(engine.w, specification['text'])
    engine.read(specification['text'])
    return {'input': engine.records[-1]['id'], 'text': specification['text'],
            'before_read_word_availability': word_fractions(coverage),
            'before_read_coverage': coverage, 'stages': []}


def measure(engine, record, specification, stage, allowed_entities, *, pending=False):
    input_id = record['input']
    row = next(row for row in engine.grounding_report()['sources'] if row['input'] == input_id)
    view = source_reasoner(engine, input_id)
    positives = [{**{k: v for k, v in item.items() if k != 'query'},
                  'result': check(engine, item['query'], view)} for item in specification['positives']]
    foils = [{'label': item['label'], 'result': check(engine, item['query'], view)}
             for item in specification['foils']]
    retention = nominal_retention(row)
    retained_parents = sorted({term.predicate for gap in row['gaps']
                               if gap['detail'].get('meaning')
                               for term in atoms(decode(gap['detail']['meaning']))
                               if term.predicate != 'unresolved_nominal'})
    foil_gate = not any(item['result']['sound_support'] for item in foils)
    positive_gate = all(item['result']['source_support'] and item['result']['complete_verified']
                        for item in positives)
    snapshot = {
        'stage': stage, 'positive_obligations': positives, 'foils': foils,
        'source_positive_proof_gate': positive_gate,
        'no_supported_foil_gate': foil_gate,
        'comprehension_probe_gate': positive_gate and foil_gate,
        'current_word_availability': word_fractions(source_coverage(engine.w, record['text'])),
        'native_alignment_estimate': alignment_fractions(row['decoding_trace']),
        'retention': retention, 'retained_parent_predicates': retained_parents,
        'retention_gate': (retention['holes_in_retained_gaps'] > 0
                           and retention['holes_in_claim_graphs'] == 0
                           and specification['expected_pending_parent'] in retained_parents) if pending else None,
        'no_invented_entities_gate': set(engine.w.entities) == allowed_entities,
        'no_actual_events_gate': not engine.w.events,
        'concrete_entities': len(engine.w.entities), 'actual_events': len(engine.w.events),
        'source_claims': row['claims'], 'source_gaps': row['gaps'],
    }
    record['stages'].append(snapshot)
    return snapshot


def run_control(specification):
    protocol = specification['protocol']
    records = []
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'episode.sqlite'
        with Engine(path) as engine:
            if specification.get('context'):
                speaker = engine.introduce('Ada', 'person')
                specification = next(c for c in fixtures(speaker) if c['id'] == specification['id'])
            allowed = set(engine.w.entities)
            first = specification['sources'][0]
            record = read_source(engine, first)
            records.append(record)
            initial = measure(engine, record, first, 'autonomous' if protocol == 'autonomous' else 'before_review',
                              allowed, pending=protocol != 'autonomous')
            if protocol != 'autonomous':
                engine.learn_property(LESSON['surface'], LESSON['known'])
                measure(engine, record, first, 'after_review', allowed)
            if protocol == 'transfer_replay_withdrawal':
                for source_spec in specification['sources'][1:]:
                    record = read_source(engine, source_spec)
                    records.append(record)
                    measure(engine, record, source_spec, 'novel_transfer', allowed)
                # Later incomplete context can change query completeness.
                # Replay fidelity must compare the same full episode.
                for record, source_spec in zip(records, specification['sources']):
                    measure(engine, record, source_spec, 'before_reopen', allowed)

        if protocol == 'transfer_replay_withdrawal':
            with Engine(path) as engine:
                for record, source_spec in zip(records, specification['sources']):
                    measure(engine, record, source_spec, 'persisted_review', allowed)
                engine.withdraw_lesson('blorpy')
                for record, source_spec in zip(records, specification['sources']):
                    measure(engine, record, source_spec, 'withdrawn', allowed, pending=True)
            with Engine(path) as engine:
                for record, source_spec in zip(records, specification['sources']):
                    measure(engine, record, source_spec, 'persisted_withdrawal', allowed, pending=True)

    all_stages = [stage for record in records for stage in record['stages']]
    reviewed = [stage for stage in all_stages if stage['stage'] in {'after_review', 'novel_transfer'}]
    persisted = [stage for stage in all_stages if stage['stage'] == 'persisted_review']
    withdrawn = [stage for stage in all_stages if stage['stage'] in {'withdrawn', 'persisted_withdrawal'}]
    def replay_signature(stage):
        return {key: stage[key] for key in ('positive_obligations', 'foils', 'source_claims',
                                            'source_gaps', 'current_word_availability', 'retention',
                                            'no_invented_entities_gate', 'no_actual_events_gate')}
    replay_equal = all(
        replay_signature(next(s for s in record['stages'] if s['stage'] == before))
        == replay_signature(next(s for s in record['stages'] if s['stage'] == after))
        for record in records for before, after in
        [('before_reopen', 'persisted_review'), ('withdrawn', 'persisted_withdrawal')]) if persisted else None
    gates = {
        'autonomous_comprehension': initial['comprehension_probe_gate'] if protocol == 'autonomous' else None,
        'initial_typed_parent_retention': initial['retention_gate'],
        'no_unreviewed_property_guess': (not any(item['requires_review'] and item['result']['sound_support']
                                               for item in initial['positive_obligations'])) if protocol != 'autonomous' else None,
        'reviewed_comprehension': all(stage['comprehension_probe_gate'] for stage in reviewed) if reviewed else None,
        'persisted_reviewed_comprehension': all(stage['comprehension_probe_gate'] for stage in persisted) if persisted else None,
        'replay_outcomes_unchanged': replay_equal,
        'withdrawal_revokes_dependent_proofs': all(not any(
            item['withdrawal_sensitive'] and item['result']['sound_support']
            for item in stage['positive_obligations']) for stage in withdrawn) if withdrawn else None,
        'withdrawal_retains_typed_parent': all(stage['retention_gate'] for stage in withdrawn) if withdrawn else None,
        'no_supported_foils': all(stage['no_supported_foil_gate'] for stage in all_stages),
        'no_invented_entities_or_events': all(stage['no_invented_entities_gate'] and stage['no_actual_events_gate']
                                             for stage in all_stages),
    }
    return {'id': specification['id'], 'protocol': protocol,
            'context': specification.get('context'), 'reviewed_lesson': LESSON if protocol != 'autonomous' else None,
            'source_obligations': encode(specification['sources']), 'records': records, 'gates': gates}


def summarize(controls):
    names = list(controls[0]['gates'])
    return {name: {'passed': sum(control['gates'][name] is True for control in controls),
                   'applicable': sum(control['gates'][name] is not None for control in controls)}
            for name in names}


def obligation_summary(controls):
    stages = [stage for control in controls for record in control['records'] for stage in record['stages']]
    groups = {'autonomous': {'autonomous'},
              'reviewed_immediate_and_novel_transfer': {'after_review', 'novel_transfer'},
              'novel_transfer_only': {'novel_transfer'},
              'persisted_reviewed_episode': {'persisted_review'}}
    result = {}
    for group, selected in groups.items():
        rows = [stage for stage in stages if stage['stage'] in selected]
        positives = [item['result'] for stage in rows for item in stage['positive_obligations']]
        foils = [item['result'] for stage in rows for item in stage['foils']]
        result[group] = {'source_probe_points': len(rows), 'positive_obligations': len(positives),
                         'source_supported': sum(item['source_support'] for item in positives),
                         'source_supported_complete_verified': sum(item['source_support'] and item['complete_verified']
                                                                    for item in positives),
                         'foil_obligations': len(foils),
                         'sound_supported_foils': sum(item['sound_support'] for item in foils)}
    return result


def run():
    controls = [run_control(specification) for specification in fixtures()]
    return {
        'schema': 'cemm.constructed-nominal-controls/1', 'profile': Engine.PROFILE,
        'runtime_directory': str(Path(cemm_grounded.__file__).resolve().parent),
        'runtime_sha256': fingerprints(),
        'evaluator_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'evaluator_dependencies_sha256': {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                                        for name in ('diagnose21.py', 'diagnose22.py', 'generalization20.py')},
        'fixtures_sha256': hashlib.sha256(canonical({'controls': fixtures(), 'lesson': LESSON,
                                                    'protocols': PROTOCOLS}).encode()).hexdigest(),
        'protocols': PROTOCOLS,
        'evaluation_use': 'constructed development controls; neither fresh holdout nor unrestricted corpus',
        'scoring_note': 'Typed-parent retention earns no comprehension credit. Autonomous, explicitly reviewed, persistence, withdrawal, and foil gates remain separate. Each comprehension gate requires every declared positive to have source-backed proof and complete verification, with no globally sound-supported foil.',
        'coverage_note': 'Each source record stores exact pre-read all-word and nonfunction-word lexical availability counts and percentages. Current availability after review and native alignment are separate estimates; they do not certify contextual correctness.',
        'transfer_note': 'Only blorpy=cold is taught; no phrase, head, sentence, role, scope or gold proposition is taught. The argument and copular transfer inputs are first read after that lesson.',
        'replay_note': 'Replay outcomes compare identical full-episode queries before and after reopening. A later unresolved source may reduce complete verification before close; that is not a persistence failure. Withdrawal of dependent proofs and retention of typed parents are separate gates.',
        'controls': controls, 'summary': summarize(controls),
        'obligation_summary': obligation_summary(controls),
    }


def compare(result, baseline):
    if (result['schema'] != baseline['schema'] or result['fixtures_sha256'] != baseline['fixtures_sha256']
            or result['evaluator_sha256'] != baseline['evaluator_sha256']
            or result['evaluator_dependencies_sha256'] != baseline['evaluator_dependencies_sha256']):
        raise ValueError('The baseline must use the same control schema, texts, obligations and review protocol.')
    # Make an accidental runtime-dependent change of gold operands visible.
    before = {control['id']: control for control in baseline['controls']}
    for control in result['controls']:
        if control['source_obligations'] != before[control['id']]['source_obligations']:
            raise ValueError('Native obligations differ between runtimes: ' + control['id'])
    return {'baseline_profile': baseline['profile'], 'current_profile': result['profile'],
            'identical_texts_native_obligations_and_protocol': True,
            'identical_evaluator_and_dependencies': True,
            'baseline_summary': baseline['summary'], 'current_summary': result['summary'],
            'baseline_obligation_summary': baseline['obligation_summary'],
            'current_obligation_summary': result['obligation_summary'],
            'controls': [{'id': control['id'], 'baseline_gates': before[control['id']]['gates'],
                          'current_gates': control['gates']} for control in result['controls']]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--baseline', type=Path)
    args = parser.parse_args()
    result = run()
    if args.baseline:
        result['comparison'] = compare(result, json.loads(args.baseline.read_text()))
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'profile': result['profile'], 'summary': result['summary'],
                      'obligation_summary': result['obligation_summary'],
                      'baseline_profile': result.get('comparison', {}).get('baseline_profile')}, indent=2))
