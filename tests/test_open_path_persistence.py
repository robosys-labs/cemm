import copy
import tempfile
import unittest
from pathlib import Path

from cemm_grounded import Engine, atom, verify_transitions
from cemm_grounded.model import decode


class OpenPathPersistence(unittest.TestCase):
    def test_unresolved_endpoint_breaks_current_support_without_creating_an_arrival(self):
        with Engine(chronological=True) as engine:
            engine.read('Inez travelled to the kitchen. Inez flisked to the orrery.')
            answer = engine.ask('Where is Inez?')
            self.assertFalse(engine.verify_support(answer))
            self.assertFalse(answer['proof_verified'] or answer.get('bindings'))
            previous, = answer['last_known_locations']
            self.assertEqual(engine.w.entities[decode(previous['value'])].label, 'kitchen')
            self.assertEqual(previous['step'], 1)
            self.assertEqual(previous['uncertain_since'], 2)
            self.assertEqual({t['step'] for t in previous['trace'].values()}, {1, 2})
            self.assertIn('kitchen', engine.render(answer))
            self.assertTrue(engine.verify(engine.ask('Where is Inez?', at=1)))
            self.assertFalse(engine.w.candidates('orrery'))
            self.assertEqual(len(engine.w.events), 1)
            self.assertTrue(verify_transitions(engine.w)['valid'])
            actor, place = [next(r for r,e in engine.w.entities.items() if e.label==label)
                            for label in ('inez','kitchen')]
            self.assertFalse(engine.verify_support(engine.ask_meaning(atom('in',subject=actor,object=place))))
            self.assertFalse(engine.verify_support(engine.ask_meaning(atom('contain',subject=place,object=actor))))

    def test_actor_path_and_recipient_are_distinct(self):
        for source, interrupted in [
                ('Inez flisked toward the room.', True), ('Inez flisked through the room.', True),
                ('Inez flisks to the orrery.', True), ('Does Inez flisk to the orrery?', False),
                ('Inez does not flisk to the orrery.', False), ('Inez might flisk to the orrery.', False),
                ('Omar flisked to the shed.', False), ('Inez flisked to Omar.', False),
                ('Inez flisked the parcel to the room.', False), ('Inez did not flisk to the room.', False),
                ('Did Inez flisk to the room?', False), ('Inez may flisk to the room.', False)]:
            with self.subTest(source=source), Engine(chronological=True) as engine:
                engine.read('Omar is a person. Inez travelled to the kitchen.')
                engine.read(source)
                answer = engine.ask('Where is Inez?')
                self.assertEqual(engine.verify_support(answer), not interrupted)
                self.assertEqual(bool(answer.get('bindings')), not interrupted)

    def test_resolution_withdrawal_and_later_observation_are_replayable(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'places.db'
            with Engine(path, chronological=True) as engine:
                engine.read('Inez went to the kitchen. Inez flisked to the shed.')
                self.assertFalse(engine.verify_support(engine.ask('Where is Inez?')))
                engine.read('Inez is in the garage.')
                answer = engine.ask('Where is Inez?')
                self.assertTrue(engine.verify(answer), answer.get('coverage'))
                self.assertEqual(engine.render(answer), 'garage')
            with Engine(path) as engine:
                self.assertTrue(engine.verify(engine.ask('Where is Inez?')))
                engine.withdraw(3)
                self.assertFalse(engine.verify_support(engine.ask('Where is Inez?')))
                engine.learn_definition('Flisked means travelled.')
                self.assertEqual(engine.render(engine.ask('Where is Inez?')), 'shed')
                engine.withdraw_lesson('flisked')
                self.assertFalse(engine.verify_support(engine.ask('Where is Inez?')))
                engine.withdraw(2)
                self.assertEqual(engine.render(engine.ask('Where is Inez?')), 'kitchen')

    def test_known_nonspatial_action_preserves_an_actor_location(self):
        with Engine(chronological=True) as engine:
            engine.read('Inez is a person. Omar is a person. Inez went to the kitchen.')
            engine.read('Inez gave a parcel to Omar.')
            self.assertTrue(engine.verify(engine.ask('Where is Inez?')))

    def test_receipt_checks_open_operands_roles_and_source_qualifiers(self):
        with Engine(chronological=True) as engine:
            engine.read('Inez went to the kitchen. Inez flisked back to the orrery.')
            self.assertTrue(verify_transitions(engine.w)['valid'])
            for change in ('operand','role','modifier','removed'):
                trial = copy.deepcopy(engine.w)
                detail = trial.gaps[-1]['detail']
                receipt = detail['possible_location_change']
                if change == 'operand':
                    receipt['arguments'][0]['operand'] = receipt['subject']
                elif change == 'role':
                    receipt['arguments'][0]['role'] = 'toward'
                elif change == 'modifier':
                    detail['open_interactions'][0]['modifiers'][0]['text'] = 'up'
                else:
                    del detail['possible_location_change']
                    trial.invalidations.clear()
                self.assertFalse(verify_transitions(trial)['valid'],change)
            engine.read('The orrery is a room.')
            self.assertTrue(verify_transitions(engine.w)['valid'])
            self.assertFalse(engine.verify_support(engine.ask('Where is Inez?', at=2)))
