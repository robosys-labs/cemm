import tempfile
import unittest
from pathlib import Path

from cemm_grounded import Engine, Ref, atom
from cemm_grounded.model import decode, encode


class OpenInteractionAcquisition(unittest.TestCase):
    def test_a_determiner_alone_cannot_be_the_subject_of_a_verb(self):
        with Engine() as engine:
            engine.read('The heat travels through space.')
            source, = engine.grounding_report()['sources']
            self.assertEqual(source['text'], 'The heat travels through space.')
            claim, = source['claims']
            self.assertEqual(claim['meaning']['predicate'], 'motion')
            roles = dict(claim['meaning']['roles'])
            self.assertEqual(roles['route']['name'], 'space')
            self.assertEqual(engine.w.entities[decode(roles['subject'])].label, 'heat')
            self.assertTrue(engine.verify(engine.ask_meaning(decode(claim['meaning']))))

    def test_modified_subject_and_predicate_keep_distinct_source_spans(self):
        for subject, verb, adjunct in [
                ('A ringing bell', 'vibrates', 'simultaneously'),
                ('A singing nearla', 'lorves', 'occasionally')]:
            with self.subTest(verb=verb), Engine(diagnostics=False) as engine:
                source = f'{subject} {verb} {adjunct} at a low-pitched fundamental tone and at many higher-pitched overtones, producing a pleasant musical sound.'
                engine.read(source + ' This norp is called vema.')
                targets = [q for q in engine.clarifications() if q['kind'] == 'action']
                self.assertEqual([q['surface'] for q in targets], [verb])
                interaction, = [r for r in engine.w.gaps[0]['detail']['open_interactions'] if r.get('preferred')]
                self.assertEqual([(r['marker'], r['text']) for r in interaction['marked_arguments']],
                                 [('at', 'a low-pitched fundamental tone'), ('at', 'many higher-pitched overtones')])
                self.assertEqual(source[slice(*interaction['subject_span'])], subject)
                self.assertEqual(source[slice(*interaction['predicate_span'])], verb)
                self.assertIn(adjunct, ' '.join(interaction['unintegrated']))
                self.assertEqual(engine.w.traces[interaction['trace']].text, source)
                answer = engine.ask('What is vema?')
                candidate, = [r for r in answer['candidate_definitions'] if r.get('preferred')]
                self.assertEqual(candidate['basis'], 'open_interaction')
                self.assertEqual(candidate['meaning']['predicate'], 'unresolved_action')
                self.assertEqual(dict(candidate['meaning']['roles'])['surface'], verb)
                self.assertFalse(answer.get('bindings'))
                self.assertFalse(engine.verify(answer))
                self.assertFalse(engine.w.events)
                self.assertFalse(engine.w.entities)
                self.assertNotIn('unresolved_fragment', engine.render(answer))

    def test_independent_predicate_use_can_promote_a_weaker_boundary(self):
        with Engine(diagnostics=False) as engine:
            source = 'A singing nearla lorves occasionally at the spire from the plaza.'
            engine.read(source + ' This norp is called vema.')
            rows = engine.ask('What is vema?')['candidate_definitions']
            self.assertTrue(any(dict(r['meaning']['roles'])['surface'] == 'nearla' and not r.get('preferred') for r in rows))
            self.assertFalse(engine.acquire_support([{'id':'unused', 'text':'To nearla means to rotate.'}])['action_definitions'])
            engine.read('Water nearla from the room to the plaza.')
            rows = engine.ask('What is vema?')['candidate_definitions']
            promoted = [r for r in rows if r.get('preferred') and dict(r['meaning']['roles'])['surface'] == 'nearla']
            self.assertTrue(promoted, rows)
            self.assertIn(3, {engine.w.traces[tr].step for tr in promoted[0]['evidence']})
            self.assertFalse(engine.ask('What is vema?').get('bindings'))
            engine.withdraw(3)
            restored = engine.ask('What is vema?')['candidate_definitions']
            self.assertTrue(any(dict(r['meaning']['roles'])['surface'] == 'lorves' and r['preferred'] for r in restored))

    def test_known_gloss_retains_native_frame_and_unresolved_compound_context(self):
        with Engine(diagnostics=False) as engine:
            source = 'A singing nearla lorves occasionally at the spire, producing a sound.'
            engine.read(source + ' This norp is called vema.')
            learned = engine.acquire_support([{'id':'gloss', 'text':'To lorve means to rotate.'}])
            self.assertEqual([a['result'] for a in learned['action_attempts']], ['admitted_action_definition'])
            answer = engine.ask('What is vema?')
            actual = [r for r in answer.get('candidate_definitions', []) if r['meaning']['predicate'] == 'rotate']
            self.assertTrue(actual, answer)
            self.assertIn('singing nearla', actual[0]['subject_text'].lower())
            self.assertIn('producing a sound', ' '.join(actual[0]['unintegrated']))
            self.assertFalse(engine.verify(answer))
            self.assertFalse(engine.w.entities)

    def test_chronological_indefinite_keeps_its_kind_open_and_creates_no_witness(self):
        with Engine(chronological=True, diagnostics=False) as engine:
            engine.introduce('spindle', 'wheel')
            prior = dict(engine.w.entities)
            engine.read('A wheel zarns at the plaza from the room.')
            rows = engine.w.gaps[-1]['detail'].get('open_interactions', [])
            self.assertTrue(rows)
            subject = dict(rows[0]['meaning']['roles'])['subject']
            self.assertEqual(subject['predicate'], 'unresolved_fragment')
            self.assertEqual(dict(subject['roles'])['domain'], encode(Ref('wheel','kind')))
            self.assertEqual(engine.w.entities, prior)
            self.assertFalse(engine.w.events)

    def test_source_definition_replays_a_predicate_hidden_by_a_later_known_verb(self):
        source = 'Water tulvo from the pravin to the jorvek and then returns to the pravin.'
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / 'episode.sqlite'
            with Engine(db, diagnostics=False) as engine:
                engine.read(source + ' This norp is called vema.')
                question = next((q for q in engine.clarifications() if q.get('surface') == 'tulvo'), None)
                self.assertIsNotNone(question)
                interaction, = engine.w.gaps[0]['detail']['open_interactions']
                self.assertEqual([(r['marker'], r['text']) for r in interaction['marked_arguments']],
                                 [('from', 'the pravin'), ('to', 'the jorvek')])
                self.assertTrue(all(source[slice(*r['span'])] == r['text'] for r in interaction['marked_arguments']))
                self.assertIn('and then returns', ' '.join(interaction['unintegrated']))
                initial = engine.ask('What is vema?')
                self.assertEqual(initial['candidate_definitions'][0]['meaning']['predicate'], 'unresolved_action')
                unrelated = engine.acquire_support([{'id':'unused', 'text':'To jorvek means to move.'}])
                self.assertFalse(unrelated['action_definitions'])
                self.assertEqual(engine.ask('What is vema?')['candidate_definitions'], initial['candidate_definitions'])
            with Engine(db, diagnostics=False) as engine:
                self.assertEqual(engine.ask('What is vema?')['candidate_definitions'], initial['candidate_definitions'])
                result = engine.acquire_support([{'id':'gloss', 'text':'To tulvo means to move.'}])
                self.assertEqual([a['result'] for a in result['action_attempts']], ['admitted_action_definition'])
                after = engine.ask('What is vema?')
                self.assertTrue(any(row['meaning']['predicate'] in {'motion','go'} and
                                    dict(row['meaning']['roles']).get('subject') == encode(Ref('water','kind'))
                                    for row in after.get('candidate_definitions', [])), after)
                self.assertFalse(after.get('bindings'))
                self.assertFalse(engine.verify(after))
                engine.withdraw(1)
                self.assertFalse(engine.ask('What is vema?').get('candidate_definitions'))

    def test_tied_boundaries_wait_for_evidence_and_an_ungrounded_gloss_stays_open(self):
        with Engine(diagnostics=False) as engine:
            engine.read('A narev dolma kelvo tevran at the plaza. This norp is called vema.')
            gap = engine.w.gaps[0]
            candidates = gap['detail'].get('open_interactions', [])
            self.assertTrue({'dolma','kelvo','tevran'} <= {r['surface'] for r in candidates}, candidates)
            self.assertFalse(any(q['kind'] == 'action' for q in engine.clarifications()))
            result = engine.acquire_support([{'id':'unresolved', 'text':'To kelvo means to vibrate.'}])
            self.assertIn('vibrate', result['action_targets'])
            self.assertFalse(result['action_definitions'])
            self.assertTrue(all(row['meaning']['predicate'] == 'unresolved_action'
                                for row in engine.ask('What is vema?')['candidate_definitions']))

    def test_scoped_sources_do_not_yield_positive_named_candidates(self):
        for source in ['No wheel zarns simultaneously at the plaza.',
                       'A wheel does not zarn simultaneously at the plaza.',
                       'If a wheel zarns at the plaza, air moves.',
                       'A wheel may zarn simultaneously at the plaza.']:
            with self.subTest(source=source), Engine(diagnostics=False) as engine:
                engine.read(source + ' This process is called vema.')
                self.assertFalse(engine.ask('What is vema?').get('candidate_definitions'))
                self.assertFalse(engine.w.events)

    def test_native_modifier_and_failed_imperative_preserve_the_lexical_question(self):
        with Engine(diagnostics=False) as engine:
            source = 'Heat sorvens upward.'
            engine.read(source + ' This norp is called vema.')
            questions = [q for q in engine.clarifications() if q.get('surface') == 'sorvens']
            self.assertTrue(questions)
            candidate, = questions[0]['open_interactions']
            modifier, = candidate['modifiers']
            self.assertEqual(source[slice(*modifier['span'])], 'upward')
            self.assertIn('direction', modifier['possible_roles'])
            self.assertFalse(engine.ask('What is vema?').get('bindings'))
            learned = engine.acquire_support([{'id':'gloss', 'text':'To sorven means to move downward.'}])
            self.assertEqual([a['result'] for a in learned['action_attempts']], ['admitted_action_definition'])
            answer = engine.ask('What is vema?')
            self.assertFalse(answer.get('bindings'))
            self.assertFalse(answer.get('candidate_definitions'))
            self.assertFalse(engine.verify(answer))

    def test_short_and_full_grounded_motion_projections_remain_distinct(self):
        with Engine(diagnostics=False) as engine:
            engine.read('Heat travels through space. This norp is called vema.')
            answer = engine.ask('What is vema?')
            self.assertCountEqual([r['meaning'] for r in answer['candidate_definitions']], [
                encode(atom('motion', subject=Ref('heat','kind'))),
                encode(atom('motion', subject=Ref('heat','kind'), route=Ref('space','kind')))])
            self.assertFalse(engine.verify(answer))
