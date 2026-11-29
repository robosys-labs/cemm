"""Concept descriptions may be operands; effect bearers must be instances."""
import unittest

from cemm_grounded import Engine, Ref, Form, Gap, atom, verify_transitions
from cemm_grounded.world import Occurrence

K = lambda name: Ref(name, 'kind')


class OccurrenceBearerTests(unittest.TestCase):
    def test_completed_kind_subject_cannot_manufacture_an_event(self):
        for chronological in (False, True):
            for text in ('Water became cold.', 'Water got cold.'):
                with self.subTest(chronological=chronological, text=text), Engine(chronological=chronological) as engine:
                    engine.read(text)
                    self.assertFalse(engine.w.events)
                    self.assertFalse(engine.w.history)
                    gap = engine.w.gaps[-1]
                    self.assertEqual(gap['reason'], 'occurrence_requires_grounded_roles')
                    self.assertEqual(gap['detail']['unregistered_bearers'][0]['path'], 'subject')
                    self.assertTrue(verify_transitions(engine.w)['valid'])

    def test_state_and_possible_effect_targets_must_be_actual(self):
        with Engine(chronological=True) as engine:
            actor = engine.introduce('Ada', 'person')
            water = engine.introduce('sample', 'water')
            condition = lambda subject: atom('state', subject=subject, dimension='cold', value=True)
            for bad in (
                atom('maintain', subject=actor, object=K('water'), condition=condition(K('water'))),
                atom('cool', subject=actor, object=K('water')),
                atom('property_change', property=atom('property_of', subject=K('water'), property=K('temperature')),
                     direction=Ref('decrease', 'change')),
            ):
                with self.subTest(predicate=bad.predicate):
                    before = (dict(engine.w.claims), list(engine.w.events), dict(engine.w.history), dict(engine.w.invalidations))
                    with self.assertRaisesRegex(Gap, '^occurrence_requires_grounded_roles$'):
                        engine.w.admit(bad, 'invalid affected concept', occurrence=True)
                    self.assertEqual(before, (engine.w.claims, engine.w.events, engine.w.history, engine.w.invalidations))
            engine.observe(atom('acquire_state', subject=water, condition=condition(water)), occurrence=True)
            self.assertEqual(len(engine.w.events), 1)
            self.assertTrue(engine.w.invalidations)
            self.assertTrue(verify_transitions(engine.w)['valid'])

    def test_conceptual_argument_is_preserved_with_real_controller(self):
        with Engine(chronological=True) as engine:
            machine = engine.introduce('pump', 'machine')
            engine.observe(atom('use', subject=machine, object=K('electricity')), occurrence=True)
            self.assertEqual(len(engine.w.events), 1)
            self.assertEqual(dict(engine.w.events[0].meaning.roles)['object'], K('electricity'))
            self.assertTrue(verify_transitions(engine.w)['valid'])

    def test_independent_audit_rejects_forged_kind_event_receipt(self):
        with Engine(chronological=True) as engine:
            world = engine.w.fork()
            world.step = 1
            world.input_id = 'forged'
            node = atom('acquire_state', subject=K('water'),
                        condition=atom('state', subject=K('water'), dimension='cold', value=True))
            trace = world.trace('forged kind occurrence', 'source_meaning')
            world.claims[trace] = (node, True)
            event_id = Ref(f'{world.source}:forged:s1:event1', 'event')
            world.events.append(Occurrence(event_id, node, 1, None, trace))
            world.assertions.extend([
                (1, atom('occurred', event=event_id, content=node), trace),
                (1, Form('past', (node,)), trace),
            ])
            result = verify_transitions(world)
            self.assertFalse(result['valid'])
            self.assertIn('occurrence_requires_grounded_roles', result['errors'])


if __name__ == '__main__':
    unittest.main()
