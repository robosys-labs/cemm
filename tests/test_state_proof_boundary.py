import unittest

from cemm_grounded import Engine, atom


class StateProofBoundary(unittest.TestCase):
    def test_new_observation_replaces_old_uncertainty_but_an_increment_reads_its_base(self):
        with Engine(chronological=True) as e:
            question = 'How many marbles does Nia have?'
            e.read('Nia has 1 marble. Nia flisked the cog. Nia has 7 marbles. Nia gets 2 more marbles.')
            answer = e.ask(question)
            self.assertEqual(e.render(answer), '9')
            self.assertTrue(e.verify(answer))
            self.assertEqual({t['step'] for t in answer['trace'].values()}, {3,4})
            self.assertTrue(any(g['reason']=='unknown_action:flisked' for g in e.w.gaps))
            self.assertFalse(e.verify(e.ask(question, at=2)))
            e.withdraw(3)
            older_balance = e.ask(question)
            self.assertFalse(e.verify(older_balance))
            self.assertTrue(older_balance['coverage']['blocking'])

    def test_a_later_named_measurement_can_answer_one_question(self):
        with Engine(chronological=True) as e:
            e.read('Omar is a person. Omar flisked the cog. Lea is online.')
            a = e.ask('Is Lea online?')
            self.assertTrue(e.verify(a), a.get('coverage'))
            self.assertTrue(e.clarifications())

    def test_ground_location_and_exhaustive_containment_have_different_dependencies(self):
        with Engine(chronological=True) as e:
            e.read('Mira is a person. Mira flisked the cog. Mira went to the garden.')
            entities = {v.label:r for r,v in e.w.entities.items()}
            at_garden = atom('in', subject=entities['mira'], object=entities['garden'])
            self.assertTrue(e.verify(e.ask_meaning(at_garden)))
            all_places = e.ask('Where is Mira?')
            self.assertTrue(e.verify_support(all_places))
            self.assertFalse(e.verify(all_places))

    def test_later_gaps_and_unordered_sources_stay_open(self):
        for ordered, text in [
            (True, 'Nia has 7 marbles. Nia flisked the cog.'),
            (False, 'Nia has 1 marble. Nia flisked the cog. Nia has 7 marbles.'),
        ]:
            with self.subTest(ordered=ordered), Engine(chronological=ordered) as e:
                e.read(text)
                self.assertFalse(e.verify(e.ask('How many marbles does Nia have?')))
