import tempfile
import unittest
from pathlib import Path

from cemm_grounded import Engine, Ref, atom, verify_transitions
from cemm_grounded.model import decode


def location(engine, when=None):
    answer = engine.ask('Where is John?', at=when)
    return [engine.w.entities[decode(row['place'])].label for row in answer.get('bindings', [])]


class MotionEndpoints(unittest.TestCase):
    def test_completed_motion_assigns_only_the_destination_with_the_event_as_evidence(self):
        text = 'John travelled from the courtyard through the tunnel to the garden.'
        with Engine(chronological=True) as engine:
            engine.read(text)
            self.assertEqual(location(engine), ['garden'])
            event, = engine.w.events
            roles = dict(event.meaning.roles)
            self.assertEqual({key: engine.w.entities[value].label for key, value in roles.items()},
                             {'subject': 'john', 'origin': 'courtyard', 'route': 'tunnel', 'destination': 'garden'})
            answer = engine.ask('Where is John?')
            self.assertTrue(answer['complete'] and engine.verify(answer))
            self.assertIn(event.trace, answer['trace'])
            self.assertEqual(answer['trace'][event.trace]['text'], text)
            effect, = (row for row in answer['trace'].values() if row['rule'].startswith('frame_effect:'))
            self.assertEqual(effect['dependencies'], (event.trace,))
            self.assertFalse(engine.w.gaps)
            self.assertTrue(engine.verify(engine.ask('Did John travel to the garden?')))
            self.assertFalse(engine.ask('Did John travel to the tunnel?')['proof_verified'])

    def test_ordered_motion_replays_and_withdrawal_restores_the_prior_location(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'motion.db'
            with Engine(path, chronological=True) as engine:
                engine.read('John went to the tower. John travelled into the garden.')
                self.assertEqual(location(engine, 1), ['tower'])
                self.assertEqual(location(engine), ['garden'])
                self.assertTrue(verify_transitions(engine.w)['valid'])
            with Engine(path) as engine:
                self.assertEqual(location(engine), ['garden'])
                engine.replace(2, 'John travelled to the harbor.')
                self.assertEqual(location(engine), ['harbor'])
                engine.withdraw(2)
                self.assertEqual(location(engine), ['tower'])
                self.assertTrue(engine.verify(engine.ask('Where is John?')))

    def test_route_direction_and_position_alone_do_not_supply_an_endpoint(self):
        for preposition, role in [('toward', 'toward'), ('through', 'route'), ('in', 'location')]:
            with self.subTest(preposition=preposition), Engine(chronological=True) as engine:
                engine.read('John went to the tower.')
                engine.read(f'John travelled {preposition} the garden.')
                self.assertEqual(len(engine.w.events), 2)
                self.assertIn(role, dict(engine.w.events[-1].meaning.roles))
                self.assertEqual(location(engine), [])
                self.assertTrue(verify_transitions(engine.w)['valid'])

    def test_scoped_endpoint_is_retained_without_changing_the_reported_location(self):
        for wording in ['John may travel to the garden.', 'John did not travel to the garden.',
                        'John was travelling to the garden.', 'If John travels to the garden, John is cold.',
                        'Travel to the garden.']:
            with self.subTest(wording=wording), Engine(chronological=True) as engine:
                engine.read('John went to the garden. John went to the tower.')
                engine.read(wording, speaker='Mia', addressee='John')
                self.assertEqual(location(engine), ['tower'])
                self.assertEqual(len(engine.w.events), 2)
                self.assertFalse(engine.w.gaps)
                self.assertTrue(verify_transitions(engine.w)['valid'])
        with Engine() as engine:
            engine.read('A person travels to a room.')
            self.assertFalse(engine.w.gaps)
            self.assertFalse(engine.w.events or engine.w.history or engine.w.entities)

    def test_learned_motion_carries_the_endpoint_and_its_lexical_evidence(self):
        with Engine(chronological=True) as engine:
            engine.learn_definition('Glide means to travel.')
            engine.read('John glided to the garden.')
            self.assertEqual(location(engine), ['garden'])
            answer = engine.ask('Where is John?')
            self.assertTrue(engine.verify(answer))
            self.assertTrue(any(engine.lessons['glided']['id'] in row['interpretation']
                                for row in answer['trace'].values()))
            engine.withdraw_lesson('glide')
            self.assertEqual(location(engine), [])
            self.assertFalse(engine.w.events)

    def test_native_motion_rehearsal_uses_the_same_role_conditioned_write(self):
        person, room = Ref('walker'), Ref('gallery')
        with Engine() as engine:
            for role, status in [('destination', 'compatible'), ('toward', 'underdetermined'),
                                 ('route', 'underdetermined')]:
                with self.subTest(role=role):
                    result = engine.simulate_sequence([atom('motion', subject=person, **{role: room})],
                                                      participants={'walker': 'person', 'gallery': 'room'})
                    self.assertEqual(result['status'], status)
                    self.assertEqual([(decode(r['subject']), r['dimension'], decode(r['value']))
                                      for r in result['state']],
                                     [(person, 'location', room)] if role == 'destination' else [])
            self.assertFalse(engine.w.events or engine.w.history or engine.w.entities)

    def test_existing_intransitive_and_transitive_move_keep_their_roles(self):
        with Engine(chronological=True) as engine:
            engine.read('John moved to the tower. John moved a box to the garden.')
            self.assertEqual([event.meaning.predicate for event in engine.w.events], ['go', 'move'])
            self.assertEqual(location(engine), ['tower'])
            self.assertTrue(engine.verify(engine.ask('Is the box in the garden?')))

    def test_return_direction_keeps_the_explicit_goal_and_supplies_no_prior_location(self):
        with Engine(chronological=True) as engine:
            engine.read('John went back to the tower via the footbridge.')
            self.assertEqual(location(engine), ['tower'])
            event, = engine.w.events
            self.assertEqual(dict(event.meaning.roles)['direction'], Ref('return', 'direction'))
            self.assertTrue(engine.verify(engine.ask('Did John go to the tower?')))
            self.assertTrue(engine.verify(engine.ask('Did John travel to the tower?')))
            self.assertEqual(location(engine, 0), [])
            engine.read('John went back.')
            self.assertEqual(location(engine), [])
            self.assertEqual(len(engine.w.events), 2)
            self.assertNotIn('destination', dict(engine.w.events[-1].meaning.roles))
            self.assertEqual(dict(engine.w.events[-1].meaning.roles)['direction'], Ref('return', 'direction'))
            self.assertTrue(verify_transitions(engine.w)['valid'])
