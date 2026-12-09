"""Controls for the external-prose receipt harness.

These tests pin stage separation and receipt honesty, not external accuracy.
A preferred answer is never certified, and a known gap or pending work is
never counted as a pass.
"""
import contextlib
import copy
import hashlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from nucleus import Engine
from nucleus import prose_evaluation as pe
from nucleus.model import decode

ROOT = Path(__file__).resolve().parents[1]
SHIPPED = ROOT / 'evaluation' / 'external_prose' / 'manifest.json'


def tiny_case():
    text = 'The cat is in the box.'
    return {
        'id': 'tiny', 'split': 'development', 'mode': 'chat', 'source': text,
        'turns': [{'id': 't1', 'speaker': 'Learner', 'addressee': 'CEMM', 'text': text}],
        'probes': [{'id': 'tiny:where', 'kind': 'original',
                    'question': 'Where is the cat?',
                    'expect': {'status': 'supported',
                               'rationale': 'The source places the cat in the box.'}}],
    }


def tiny_manifest():
    return {
        'schema': pe.MANIFEST_SCHEMA,
        'frozen': True,
        'policy': {'unit_budget': 128, 'max_cases': 8, 'max_probes_per_case': 8},
        'cases': [tiny_case()],
    }


def string_leaves(value, path=()):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from string_leaves(item, path + (str(key),))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from string_leaves(item, path + (index,))
    elif isinstance(value, str):
        yield path, value


class ManifestTest(unittest.TestCase):
    def test_shipped_manifest_is_valid(self):
        manifest = pe.load_manifest(SHIPPED)
        self.assertIsNone(pe.validate_manifest(manifest))
        self.assertRegex(pe.manifest_sha256(manifest), r'^[0-9a-f]{64}$')

    def test_duplicate_case_id_rejected(self):
        manifest = tiny_manifest()
        second = copy.deepcopy(manifest['cases'][0])
        second['probes'][0]['id'] = 'tiny:other'
        manifest['cases'].append(second)
        with self.assertRaises(ValueError) as caught:
            pe.validate_manifest(manifest)
        self.assertIn('duplicate case id', str(caught.exception))

    def test_duplicate_probe_id_rejected(self):
        manifest = tiny_manifest()
        second = copy.deepcopy(manifest['cases'][0])
        second['id'] = 'other'
        manifest['cases'].append(second)
        with self.assertRaises(ValueError) as caught:
            pe.validate_manifest(manifest)
        self.assertIn('duplicate probe id', str(caught.exception))

    def test_schema_frozen_split_mode_and_policy_are_validated(self):
        mutations = {
            'schema': ('schema', 'wrong/1'),
            'frozen': ('frozen', False),
            'split': ('cases.0.split', 'test'),
            'mode': ('cases.0.mode', 'other'),
            'unit_budget': ('policy.unit_budget', 0),
            'max_cases': ('policy.max_cases', 0),
            'max_probes': ('policy.max_probes_per_case', 0),
        }
        for name, (field, value) in mutations.items():
            with self.subTest(name=name):
                manifest = tiny_manifest()
                if field.startswith('cases.0.'):
                    manifest['cases'][0][field.split('.')[-1]] = value
                elif field.startswith('policy.'):
                    manifest['policy'][field.split('.')[-1]] = value
                else:
                    manifest[field] = value
                with self.assertRaises(ValueError) as caught:
                    pe.validate_manifest(manifest)
                self.assertTrue(str(caught.exception))

    def test_chat_turn_ids_and_envelopes_are_validated(self):
        for mutate in (
                lambda turn: turn.pop('id'),
                lambda turn: turn.pop('speaker'),
                lambda turn: turn.update(addressee=''),
                lambda turn: turn.update(id='')):
            with self.subTest():
                manifest = tiny_manifest()
                mutate(manifest['cases'][0]['turns'][0])
                with self.assertRaises(ValueError):
                    pe.validate_manifest(manifest)
        manifest = tiny_manifest()
        manifest['cases'][0]['turns'].append(dict(manifest['cases'][0]['turns'][0]))
        manifest['cases'][0]['source'] += ' ' + manifest['cases'][0]['source']
        manifest['cases'][0]['turns'][1]['text'] = manifest['cases'][0]['turns'][0]['text']
        with self.assertRaises(ValueError) as caught:
            pe.validate_manifest(manifest)
        self.assertIn('duplicate turn id', str(caught.exception))

    def test_load_manifest_parses_objects_and_rejects_invalid_json(self):
        with tempfile.TemporaryDirectory() as directory:
            good = Path(directory) / 'good.json'
            good.write_text(json.dumps(tiny_manifest()), encoding='utf-8')
            self.assertEqual(pe.load_manifest(good)['schema'], pe.MANIFEST_SCHEMA)
            for name, text in (('array.json', '[]'), ('broken.json', '{"a":'),
                               ('scalar.json', '"text"')):
                path = Path(directory) / name
                path.write_text(text, encoding='utf-8')
                with self.subTest(name=name), self.assertRaises(ValueError):
                    pe.load_manifest(path)

    def test_manifest_hash_is_canonical_and_mismatch_refuses(self):
        manifest = tiny_manifest()
        reordered = {key: manifest[key] for key in reversed(list(manifest))}
        self.assertEqual(pe.manifest_sha256(manifest),
                         pe.manifest_sha256(reordered))
        changed = copy.deepcopy(manifest)
        changed['cases'][0]['source'] = 'The cat is on the box.'
        self.assertNotEqual(pe.manifest_sha256(manifest),
                            pe.manifest_sha256(changed))
        bad = copy.deepcopy(manifest)
        bad['sha256'] = '0' * 64
        with self.assertRaises(ValueError) as caught:
            pe.validate_manifest(bad)
        self.assertIn('sha256', str(caught.exception))
        good = copy.deepcopy(manifest)
        good['sha256'] = pe.manifest_sha256(manifest)
        self.assertIsNone(pe.validate_manifest(good))

    def test_holdout_split_is_valid(self):
        manifest = tiny_manifest()
        manifest['cases'][0]['split'] = 'holdout'
        self.assertIsNone(pe.validate_manifest(manifest))

    def test_probe_envelope_is_validated(self):
        manifest = tiny_manifest()
        manifest['cases'][0]['probes'][0]['envelope'] = {'speaker': 'Dana'}
        self.assertIsNone(pe.validate_manifest(manifest))
        manifest['cases'][0]['probes'][0]['envelope'] = {'unknown': 'Dana'}
        with self.assertRaises(ValueError):
            pe.validate_manifest(manifest)
        prose = tiny_manifest()
        prose['cases'][0]['mode'] = 'prose'
        prose['cases'][0].pop('turns')
        prose['cases'][0]['probes'][0]['envelope'] = {'speaker': 'Dana'}
        with self.assertRaises(ValueError):
            pe.validate_manifest(prose)

    def test_pinned_manifest_digest_matches_receipt(self):
        manifest = tiny_manifest()
        pinned = pe.manifest_sha256(manifest)
        manifest['sha256'] = pinned
        self.assertIsNone(pe.validate_manifest(manifest))
        self.assertEqual(pe.manifest_sha256(manifest), pinned)
        case_receipt = {'case_id': 'tiny', 'split': 'development',
                        'mode': 'chat', 'probes': [], 'reading': {},
                        'timings': {}}
        with mock.patch.object(pe, 'run_case', return_value=case_receipt):
            receipt, _ = pe.run_manifest(manifest)
        self.assertEqual(receipt['manifest_sha256'], pinned)

    def test_policy_unit_budget_uses_engine_bound(self):
        manifest = tiny_manifest()
        manifest['policy']['unit_budget'] = Engine.MAX_PROSE_UNITS
        self.assertIsNone(pe.validate_manifest(manifest))
        manifest['policy']['unit_budget'] = Engine.MAX_PROSE_UNITS + 1
        with self.assertRaises(ValueError):
            pe.validate_manifest(manifest)

    def test_case_and_probe_limits_are_bounded(self):
        manifest = tiny_manifest()
        manifest['policy']['max_probes_per_case'] = 0
        with self.assertRaises(ValueError):
            pe.validate_manifest(manifest)
        manifest = tiny_manifest()
        manifest['policy']['max_cases'] = 1
        manifest['cases'].append(copy.deepcopy(manifest['cases'][0]))
        manifest['cases'][1]['id'] = 'second'
        manifest['cases'][1]['probes'][0]['id'] = 'second:where'
        with self.assertRaises(ValueError):
            pe.validate_manifest(manifest)


class StageTest(unittest.TestCase):
    def test_preferred_is_not_certified(self):
        answer = {'status': 'preferred_supported', 'native_status': 'supported',
                  'premise_derivation_valid': True, 'proof_verified': False,
                  'complete': False, 'native_complete': True}
        stage = pe.proof_stage(answer)
        self.assertEqual(stage['claim_tier'], 'preferred')
        self.assertFalse(stage['certified'])
        self.assertTrue(stage['preferred'])

    def test_certified_needs_proof_and_completeness(self):
        base = {'status': 'supported', 'native_status': 'supported'}
        self.assertEqual(pe.proof_stage({**base, 'proof_verified': True,
                                         'complete': True})['claim_tier'],
                         'certified')
        self.assertFalse(pe.proof_stage({**base, 'proof_verified': True,
                                         'complete': False})['certified'])
        stage = pe.proof_stage({**base, 'proof_verified': False,
                                'complete': True})
        self.assertFalse(stage['certified'])
        self.assertEqual(stage['claim_tier'], 'unknown')

    def test_decode_stage_is_independent_of_proof(self):
        failed = {'status': 'supported', 'native_status': 'supported',
                  'query_gap': 'missing_reference:how'}
        stage = pe.decode_stage(failed)
        self.assertFalse(stage['decoded'])
        self.assertEqual(stage['query_gap'], 'missing_reference:how')
        open_query = {'status': 'unknown', 'query': '{"type":"Atom"}',
                      'query_open': True}
        stage = pe.decode_stage(open_query)
        self.assertTrue(stage['decoded'])
        self.assertTrue(stage['query_open'])

    def test_known_gap_is_not_pass(self):
        self.assertEqual(pe.verdict({'known_gap': {'id': 'g', 'why': 'unimplemented'}}),
                         'known_gap')

    def test_pending_work_is_not_pass(self):
        self.assertEqual(pe.verdict({'pending': {'units': 2}}), 'pending')
        row = {'expect': {'status': 'supported'},
               'proof': {'native_status': 'supported', 'claim_tier': 'preferred'},
               'pending': True}
        self.assertEqual(pe.verdict(row), 'pending')

    def test_verdict_matches_native_status_and_tier(self):
        def row(expected, native, tier='preferred', decode=None):
            return {'expect': {'status': expected},
                    'proof': {'native_status': native, 'claim_tier': tier},
                    'decode': decode or {'query_gap': None, 'query_open': False}}
        self.assertEqual(pe.verdict(row('supported', 'supported')), 'pass')
        self.assertEqual(pe.verdict(row('supported', 'unknown')), 'fail')
        self.assertEqual(pe.verdict(row('denied', 'denied')), 'pass')
        self.assertEqual(pe.verdict(row('unknown', 'unknown')), 'pass')
        self.assertEqual(pe.verdict(row('unknown', 'unknown',
                                        decode={'query_gap': 'missing_reference:x',
                                                'query_open': False})),
                         'unmapped')
        self.assertEqual(pe.verdict(row('unknown', 'unknown',
                                        decode={'query_gap': None,
                                                'query_open': True})),
                         'unmapped')
        self.assertEqual(pe.verdict(row('qualified', 'supported')), 'pass')
        self.assertEqual(pe.verdict(row('qualified', 'supported', 'certified')), 'fail')
        self.assertEqual(pe.verdict({'expect': {'status': 'supported'}}), 'unmapped')
        self.assertEqual(pe.verdict({'skipped': True}), 'skipped')
        self.assertEqual(pe.verdict({'expect': {'status': 'skipped'},
                                     'proof': {}}), 'skipped')

    def test_declared_gap_or_pending_is_not_echoed_after_closure(self):
        def row(expected, native):
            return {'expect': {'status': expected},
                    'proof': {'native_status': native, 'claim_tier': 'query_open'},
                    'decode': {'query_gap': None, 'query_open': True}}
        self.assertEqual(pe.verdict(row('known_gap', 'unknown')), 'known_gap')
        self.assertEqual(pe.verdict(row('known_gap', 'supported')), 'fail')
        self.assertEqual(pe.verdict(row('known_gap', 'denied')), 'fail')
        self.assertEqual(pe.verdict(row('pending', 'supported')), 'fail')
        self.assertEqual(pe.verdict(row('pending', 'unknown')), 'known_gap')

    def test_certified_requires_no_pending_coverage_or_open_query(self):
        base = {'status': 'supported', 'native_status': 'supported',
                'proof_verified': True, 'complete': True}
        self.assertTrue(pe.proof_stage(base)['certified'])
        for extra in ({'coverage': {'pending_source_units': 2}},
                      {'query_gap': 'missing_reference:x'},
                      {'query_open': True}):
            with self.subTest(extra=extra):
                stage = pe.proof_stage({**base, **extra})
                self.assertFalse(stage['certified'])

    def test_outcome_view_keeps_nested_output(self):
        receipt = {'output': 'C:/delivery/receipt.json',
                   'cases': [{'output': 'semantic value'}]}
        view = pe.outcome_view(receipt)
        self.assertNotIn('output', view)
        self.assertEqual(view['cases'][0]['output'], 'semantic value')

    def test_outcome_view_rejects_non_finite_numbers(self):
        with self.assertRaises(ValueError):
            pe.outcome_view({'value': float('nan')})

    def test_outcome_view_excludes_runtime_host_and_timestamps(self):
        first = {'schema': 'x', 'runtime_ns': 10, 'timestamp': 'a',
                 'host': {'cwd': 'C:/secret', 'platform': 'win32'},
                 'cases': [{'timings': {'read_ns': 1, 'ask_ns': 2},
                            'rendered': 'ok', 'verdict': 'pass'}]}
        second = {'schema': 'x', 'runtime_ns': 99, 'timestamp': 'b',
                  'host': {'cwd': 'D:/other', 'platform': 'linux'},
                  'cases': [{'timings': {'read_ns': 8, 'ask_ns': 9},
                             'rendered': 'ok', 'verdict': 'pass'}]}
        self.assertEqual(pe.outcome_view(first), pe.outcome_view(second))
        text = json.dumps(pe.outcome_view(first), sort_keys=True)
        self.assertNotIn('_ns', text)
        self.assertNotIn('secret', text)
        self.assertNotIn('timestamp', text)


class EngineTest(unittest.TestCase):
    def open(self, text='The cat is in the box.', scope='s1'):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        engine.read_chat([{'id': 't1', 'text': text, 'speaker': 'Learner',
                           'addressee': 'CEMM'}], source_scope=scope,
                         unit_budget=128)
        return engine

    def test_run_case_receipt_shape_and_determinism(self):
        first = pe.run_case(tiny_case())
        second = pe.run_case(tiny_case())
        self.assertEqual(first['case_id'], 'tiny')
        self.assertEqual(set(first['timings']), {'read_ns', 'ask_ns', 'render_ns'})
        probe = first['probes'][0]
        for key in ('probe_id', 'question', 'decode', 'proof', 'rendered',
                    'timings', 'verdict'):
            self.assertIn(key, probe)
        self.assertIn(probe['verdict'], pe.VERDICTS)
        self.assertRegex(first['source_sha256'], r'^[0-9a-f]{64}$')
        self.assertEqual(pe.outcome_view(first), pe.outcome_view(second))

    def test_live_world_is_unchanged_by_reading(self):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        before = (engine.w.step, len(engine.w.assertions),
                  len(engine.w.entities), len(engine.w.events),
                  len(engine.w.history))
        engine.read_chat([{'id': 't1', 'text': 'My account is locked.',
                           'speaker': 'Learner', 'addressee': 'CEMM'}],
                         source_scope='s1', unit_budget=128)
        after = (engine.w.step, len(engine.w.assertions),
                 len(engine.w.entities), len(engine.w.events),
                 len(engine.w.history))
        self.assertEqual(before, after)

    def test_text_query_decode_can_fail_while_native_query_succeeds(self):
        engine = self.open('My account is locked.')
        text = engine.ask('Is my account locked?', source_scope='s1',
                          speaker='Learner', addressee='CEMM')
        self.assertEqual(pe.proof_stage(text)['native_status'], 'supported')
        failed = engine.ask('Blorf the wug?', source_scope='s1',
                            speaker='Learner', addressee='CEMM')
        decoded = pe.decode_stage(failed)
        self.assertFalse(decoded['decoded'])
        self.assertIsNotNone(decoded['query_gap'])
        native = engine.ask_meaning(decode(text['query']), source_scope='s1')
        self.assertTrue(pe.decode_stage(native)['decoded'])
        self.assertEqual(pe.proof_stage(native)['native_status'], 'supported')
        self.assertTrue(pe.proof_stage(native)['preferred'])

    def test_holdout_text_is_redacted(self):
        manifest = tiny_manifest()
        manifest['cases'][0]['split'] = 'holdout'
        receipt, summary = pe.run_manifest(manifest, split='holdout')
        text = json.dumps(receipt, ensure_ascii=False)
        self.assertNotIn('The cat is in the box.', text)
        self.assertNotIn('Where is the cat?', text)
        self.assertNotIn('The source places the cat in the box.', text)
        self.assertIn('[holdout redacted]', text)
        self.assertEqual(receipt['cases'][0]['source_sha256'],
                         hashlib.sha256(b'The cat is in the box.').hexdigest())
        self.assertEqual(summary['cases'], 1)

    def test_holdout_redacts_goal_dependencies_and_query_gap(self):
        manifest = pe.load_manifest(SHIPPED)
        email = next(case for case in manifest['cases']
                     if case['id'] == 'realistic-email')
        development = copy.deepcopy(manifest)
        development['cases'] = [next(case for case in development['cases']
                                     if case['id'] == 'realistic-email')]
        dev_receipt, _ = pe.run_manifest(development)
        dev_case = dev_receipt['cases'][0]
        email['split'] = 'holdout'
        manifest['cases'] = [email]
        hold_receipt, _ = pe.run_manifest(manifest, split='holdout')
        hold_case = hold_receipt['cases'][0]
        tokens = {'browser', 'phone', 'probably', 'security', 'locked', 'password'}

        def leaks(value):
            found = []
            for path, text in string_leaves(value):
                if path and path[-1] in {'case_id', 'probe_id', 'kind'}:
                    continue
                if any(re.search(r'\b' + re.escape(token) + r'\b',
                                 text.casefold()) for token in tokens):
                    found.append((path, text))
            return found

        self.assertEqual(leaks(hold_receipt), [])
        dev_probes = {probe['probe_id']: probe for probe in dev_case['probes']}
        for probe in hold_case['probes']:
            full = dev_probes[probe['probe_id']]['decode']['query_gap']
            redacted = probe['decode']['query_gap']
            if full is None:
                self.assertIsNone(redacted)
            else:
                self.assertEqual(redacted, full.split(':', 1)[0])
                self.assertNotIn(':', redacted)

    def test_holdout_redacts_synthetic_pending_goal_dependencies(self):
        goal = {
            'profile': 'owned_state_dependencies',
            'checks': 1,
            'owner': {'type': 'Ref', 'name': 'opaque:subject', 'sort': 'entity'},
            'slot': ['state', 'locked'],
            'pending': [{
                'source': 'reading:chat:opaque:3',
                'address': [],
                'reason': 'retained_head_argument_open',
                'value': {'type': 'Atom', 'predicate': 'unresolved_fragment',
                          'roles': [['surface', 'is probably locked now'],
                                    ['subject', {'type': 'Ref',
                                                 'name': 'opaque:subject',
                                                 'sort': 'entity'}]]},
                'candidate': {'type': 'Atom', 'predicate': 'state',
                              'roles': [['dimension', 'locked'],
                                        ['subject', 'SUBJECT'],
                                        ['value', True]]},
                'expected': 'account kind',
                'relation': 'possibly_locked',
                'bindings': [{'answer': 'the zebracorn quuxmuffin'}],
            }],
        }
        decode_row, proof_row = pe._holdout_stages(
            {'decoded': True, 'query_open': False,
             'query_gap': 'missing_reference:customer'},
            {'native_status': 'unknown', 'claim_tier': 'query_open',
             'goal_dependencies': goal})
        self.assertEqual(decode_row['query_gap'], 'missing_reference')
        self.assertEqual(len(proof_row['goal_dependencies']['pending']), 1)
        self.assertEqual(proof_row['goal_dependencies']['checks'], 1)
        text = json.dumps({'decode': decode_row, 'proof': proof_row},
                          sort_keys=True)
        for token in ('zebracorn', 'quuxmuffin', 'probably', 'locked now',
                      'account kind', 'possibly_locked'):
            self.assertNotIn(token, text)

    def test_native_probe_resolves_subject_and_keeps_possibility_preferred(self):
        text = 'The door is probably open.'
        case = {
            'id': 'native-possibility', 'split': 'development', 'mode': 'chat',
            'source': text,
            'turns': [{'id': 't1', 'speaker': 'Learner', 'addressee': 'CEMM',
                       'text': text}],
            'probes': [
                {'id': 'native-possibility:bare', 'kind': 'original',
                 'question': 'Is the door open?',
                 'expect': {'status': 'unknown',
                            'rationale': 'A probable state is not a fact.'}},
                {'id': 'native-possibility:possible', 'kind': 'semantic_target',
                 'question': 'Is it possible that the door is open?',
                 'native': {'type': 'Form', 'op': 'possible', 'args': [
                     {'type': 'Atom', 'predicate': 'state',
                      'roles': [['subject', 'SUBJECT'], ['dimension', 'open'],
                                ['value', True]]}]},
                 'expect': {'status': 'qualified',
                            'rationale': 'The retained possibility is preferred, not certified.'}},
            ],
        }
        receipt = pe.run_case(case)
        bare, possible = receipt['probes']
        self.assertEqual(bare['proof']['native_status'], 'unknown')
        self.assertFalse(bare['native'])
        self.assertTrue(possible['native'])
        self.assertEqual(possible['proof']['native_status'], 'supported')
        self.assertEqual(possible['proof']['claim_tier'], 'preferred')
        self.assertFalse(possible['proof']['certified'])
        self.assertEqual(possible['verdict'], 'pass')

    def test_chat_envelope_derives_from_case_and_probe_override(self):
        first = 'The cat is in the box.'
        second = 'The cat is under the box.'
        case = {
            'id': 'envelopes', 'split': 'development', 'mode': 'chat',
            'source': first + ' ' + second,
            'turns': [
                {'id': 't1', 'speaker': 'Learner', 'addressee': 'CEMM',
                 'text': first},
                {'id': 't2', 'speaker': 'Dana', 'addressee': 'Support',
                 'text': second},
            ],
            'probes': [
                {'id': 'envelopes:base', 'kind': 'original',
                 'question': 'Where is the cat?',
                 'expect': {'status': 'supported', 'rationale': 'x'}},
                {'id': 'envelopes:override', 'kind': 'original',
                 'question': 'Where is the cat?',
                 'envelope': {'speaker': 'Learner'},
                 'expect': {'status': 'supported', 'rationale': 'x'}},
            ],
        }
        receipt = pe.run_case(case)
        self.assertEqual(receipt['probes'][0]['envelope'],
                         {'speaker': 'Dana', 'addressee': 'Support'})
        self.assertEqual(receipt['probes'][1]['envelope'],
                         {'speaker': 'Learner', 'addressee': 'Support'})

    def test_skipped_probe_is_not_asked(self):
        case = tiny_case()
        case['probes'][0]['expect']['status'] = 'skipped'
        with mock.patch.object(Engine, 'ask',
                               side_effect=AssertionError('must not ask')):
            receipt = pe.run_case(case)
        probe = receipt['probes'][0]
        self.assertEqual(probe['verdict'], 'skipped')
        self.assertEqual(probe['timings'], {'ask_ns': 0, 'render_ns': 0})

    def test_run_manifest_rejects_empty_split(self):
        with self.assertRaises(ValueError):
            pe.run_manifest(tiny_manifest(), split='holdout')


class MainTest(unittest.TestCase):
    def test_invalid_input_returns_two(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(pe.main([]), 2)
            self.assertEqual(pe.main(['--wat']), 2)
            self.assertEqual(pe.main(['--output']), 2)
            self.assertEqual(pe.main(['missing-manifest.json']), 2)
            with tempfile.TemporaryDirectory() as directory:
                broken = Path(directory) / 'broken.json'
                broken.write_text('{"schema":', encoding='utf-8')
                self.assertEqual(pe.main([str(broken)]), 2)
                invalid = Path(directory) / 'invalid.json'
                invalid.write_text(json.dumps({'schema': 'wrong'}), encoding='utf-8')
                self.assertEqual(pe.main([str(invalid)]), 2)

    def test_main_exit_codes_follow_summary(self):
        manifest = pe.load_manifest(SHIPPED)
        cases = []
        summaries = {
            0: {'failures': 0, 'pending': 0},
            1: {'failures': 1, 'pending': 0},
            3: {'failures': 0, 'pending': 1},
        }
        for code, summary in summaries.items():
            with self.subTest(code=code):
                receipt = {'schema': pe.RECEIPT_SCHEMA, 'cases': cases,
                           'summary': summary}
                with mock.patch.object(pe, 'run_manifest',
                                       return_value=(receipt, summary)), \
                        contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(pe.main([str(SHIPPED)]), code)

    def test_main_writes_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest_path = Path(directory) / 'manifest.json'
            manifest_path.write_text(json.dumps(tiny_manifest()), encoding='utf-8')
            output = Path(directory) / 'receipt.json'
            code = pe.main([str(manifest_path), '--output', str(output)])
            self.assertIn(code, (0, 1, 3))
            receipt = json.loads(output.read_text(encoding='utf-8'))
            self.assertEqual(receipt['schema'], pe.RECEIPT_SCHEMA)
            self.assertEqual(len(receipt['cases']), 1)


if __name__ == '__main__':
    unittest.main()
