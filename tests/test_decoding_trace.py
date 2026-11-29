"""Execution evidence must survive rollback without becoming truth evidence."""
import tempfile
import unittest
from pathlib import Path
from copy import deepcopy

from cemm_grounded import Engine, Ref, Form, Var, Gap, atom
from cemm_grounded.decoding_trace import source_tokens, DecodeTrace


class DecodingTraceTests(unittest.TestCase):
    def test_contractions_preserve_original_ownership(self):
        text = '  Water isn’t cold.  '
        words = source_tokens(text, {"isn't": 'is not'})
        self.assertEqual(list(words), ['Water', 'is', 'not', 'cold'])
        self.assertEqual([(w.start, w.end) for w in words],
                         [(2, 7), (8, 13), (8, 13), (14, 18)])
        self.assertEqual(text[words[1].start:words[1].end], 'isn’t')
        self.assertEqual(words[0].lower().start, 2)

    def test_rejection_has_execution_origin_and_owns_no_grounded_words(self):
        with Engine() as engine:
            engine.read('Water is very blarpy.')
            report = engine.decoding_trace('u1r1')
            self.assertIsNotNone(report['failure'])
            rejected = [event for event in report['events']
                        if event['outcome'] == 'rejected']
            self.assertTrue(rejected)
            self.assertTrue(all(event['origin']['line'] > 0 for event in rejected))
            ids = {event['id'] for event in report['events']}
            self.assertTrue(all(cause in ids for event in rejected
                                for cause in event['caused_by']))
            self.assertFalse(report['source_claims'])
            self.assertEqual(report['word_integration']['integrated_words'], 0)

    def test_trace_observation_does_not_change_semantic_result(self):
        text = 'Water is cold. Water is very blarpy, and ice is cold.'
        with Engine() as traced, Engine(diagnostics=False) as untraced:
            traced.read(text)
            untraced.read(text)
            self.assertEqual(traced.w.claims, untraced.w.claims)
            self.assertEqual(traced.w.gaps, untraced.w.gaps)
            self.assertEqual(traced.w.entities, untraced.w.entities)
            self.assertEqual(untraced.decoding_trace()['sources'], [])
            report = traced.decoding_trace('u1r1')
            self.assertGreater(report['word_integration']['integrated_words'], 0)
            self.assertLessEqual(report['word_integration']['integrated_words'],
                                 report['initial_coverage']['available_words'])
            self.assertTrue(report['source_claims'])
            self.assertNotIn('diagnostic', ' '.join(traced.w.traces))

    def test_reports_and_queries_cannot_mutate_saved_trace(self):
        with Engine() as engine:
            engine.read('Water is cold.')
            original = engine.decoding_trace('u1r1')
            exposed = engine.decoding_trace('u1r1')
            exposed['events'].clear()
            engine.grounding_report()
            engine.ask_meaning(atom('state', subject=Ref('water', 'kind'),
                                   dimension='cold', value=True))
            self.assertEqual(original, engine.decoding_trace('u1r1'))

    def test_trace_replays_deterministically(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'episode.sqlite'
            with Engine(path) as engine:
                engine.read('Water is cold. Water is very blarpy.')
                reports = engine.decoding_trace()['sources']
            with Engine(path) as engine:
                self.assertEqual(reports, engine.decoding_trace()['sources'])

    def test_limit_is_explicit_and_semantically_inert(self):
        with Engine(trace_limit=2) as engine, Engine(diagnostics=False) as plain:
            text = 'Water is cold.'
            engine.read(text)
            plain.read(text)
            trace = engine.decoding_trace('u1r1')
            self.assertTrue(trace['truncated'])
            self.assertGreater(trace['dropped_events'], 0)
            self.assertEqual(len(trace['events']), 2)
            self.assertEqual(engine.w.claims, plain.w.claims)

    def test_native_occurrence_requires_ground_participants(self):
        with Engine(chronological=True) as engine:
            person = engine.introduce('Ada', 'person')
            door = engine.introduce('gate', 'door')
            unknown = Var('door', 'entity')
            action = atom('open', subject=person, object=unknown)
            description = Form('exists', (action,), unknown, Ref('door', 'kind'))
            before = (dict(engine.w.claims), list(engine.w.events), dict(engine.w.history))
            with self.assertRaisesRegex(Gap, '^occurrence_requires_grounded_roles$'):
                engine.w.admit(description, 'existential occurrence', occurrence=True)
            self.assertEqual(before, (engine.w.claims, engine.w.events, engine.w.history))
            engine.observe(description, occurrence=True)
            self.assertEqual(before, (engine.w.claims, engine.w.events, engine.w.history))
            trace = engine.decoding_trace('u3r1')
            self.assertEqual(trace['failure']['reason'], 'occurrence_requires_grounded_roles')
            self.assertIsNone(trace['initial_coverage'])
            self.assertEqual(trace['events'][0]['detail']['expected'], 'positive ground instance event')
            engine.observe(atom('open', subject=person, object=door), occurrence=True)
            self.assertEqual(len(engine.w.events), 1)
            self.assertTrue(engine.w.values(door, 'open'))

    def test_scoped_graph_members_are_not_assertion_evidence(self):
        with Engine() as engine:
            engine.read('Water is not cold.')
            trace = engine.decoding_trace('u1r1')
            self.assertGreater(trace['word_integration']['integrated_words'], 0)
            state = atom('state', subject=Ref('water', 'kind'), dimension='cold', value=True)
            self.assertNotEqual(engine.ask_meaning(state)['status'], 'supported')
            members = [event for event in trace['events'] if isinstance(event.get('value'),dict) and event['value'].get('predicate') == 'state']
            self.assertTrue(members)
            for event in members:
                if event['disposition'] == 'committed':
                    self.assertTrue(all('not[0]' in member['path'] for member in event['source_membership']))

    def test_alignment_respects_lexical_polarity(self):
        state = atom('state', subject=Ref('door', 'kind'), dimension='open', value=True)
        closed = {'role': 'property', 'value': ['open', False]}
        opened = {'role': 'property', 'value': ['open', True]}
        self.assertFalse(DecodeTrace._align(closed, state))
        self.assertTrue(DecodeTrace._align(closed, Form('not', (state,))))
        self.assertTrue(DecodeTrace._align(opened, state))
        self.assertFalse(DecodeTrace._align(opened, Form('not', (state,))))

    def test_branch_shares_immutable_snapshots_public_copy_is_independent(self):
        with Engine() as engine:
            engine.read('Water is cold.')
            branch = engine.w.fork()
            public = deepcopy(engine.w)
            self.assertIs(branch.decoding_records, engine.w.decoding_records)
            self.assertIsNot(public.decoding_records, engine.w.decoding_records)
            public.decoding_records['u1r1']['events'].clear()
            self.assertTrue(engine.decoding_trace('u1r1')['events'])
            engine.read('Ice is cold.')
            self.assertEqual(list(branch.decoding_records), ['u1r1'])
            self.assertEqual(list(engine.w.decoding_records), ['u1r1', 'u2r1'])


if __name__ == '__main__':
    unittest.main()
