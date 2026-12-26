"""Atomic gates for the three autonomous-learning stages."""
from unittest import TestCase

from cemm_sapiens import Sapiens


class AtomicLearningTests(TestCase):
    def test_construction_consolidates_across_fillers_and_transfers(self):
        child=Sapiens()
        child.read('Nia carried the basket to Leo.',source='episode-1')
        self.assertFalse(child.language.active_construction_keys)
        child.read('Mia carried the parcel to Ben.',source='episode-2')
        self.assertTrue(child.language.active_construction_keys)
        learned=child.language._learned_statements('Ada carried the toy to Sol.')
        self.assertEqual(learned[0][0][0],dict(
            op='carry',actor='ada',item='toy',relation='to',to='sol'))

    def test_event_inverse_uses_observed_ports_not_operator_side_effects(self):
        child=Sapiens().read('Mia carried the parcel to Ben.',source='episode')
        self.assertEqual(child.decide('Who carried the parcel?').value,'Mia')
        self.assertEqual(child.decide('Who did Mia carry the parcel to?').value,'Ben')

    def test_unfamiliar_role_effect_is_executable_and_replayable(self):
        child=Sapiens()
        child.read('Mia glorped the coin to Leo. Leo owned the coin.',source='episode-1')
        child.read('Nora glorped the book to Ivo. Ivo owned the book.',source='episode-2')
        effects,confidence,sources=child.language.effects('glorped')
        self.assertIn(('owner','item','to'),effects)
        self.assertGreaterEqual(confidence,2/3)
        self.assertEqual(set(sources),{'episode-1','episode-2'})
        child.read('Ada glorped the toy to Ben.',source='transfer')
        question='Who owns the toy?'
        decision=child.decide(question)
        self.assertEqual((decision.status,decision.value),('supported','Ben'))
        self.assertTrue(child.verify(question,decision))

    def test_cross_sentence_reference_uses_explicit_person_and_event_state(self):
        child=Sapiens().read(
            'Mia was a girl. Leo was a boy. Mia carried a basket. '
            'Leo carried a box. She gave it to him.',source='episode')
        self.assertEqual(child.decide('Who gave the basket to Leo?').value,'Mia')
        self.assertEqual(child.decide('What did Mia give to Leo?').value,'basket')

    def test_descriptive_reference_is_a_property_join_not_event_role(self):
        child=Sapiens().read(
            'Mia put a red ball in a box. Leo put a blue ball on a shelf. '
            'The red ball was heavy. Mia moved it.',source='episode')
        self.assertEqual(child.decide('Who moved the red ball?').value,'Mia')

