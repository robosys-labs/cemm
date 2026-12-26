"""Controls for prose gloss and cross-situational pronoun learning.

A speaker teaches an unknown form in prose (``zou means you``) or by
varied minimal pairs (``you are kind`` beside ``zou art kind``).  Both
register a source-owned equivalence in the situation's knowledge:
replaying the journal re-teaches it and retracting the gloss source
revokes it.  Signification (``the sign means danger``), reported
glosses, a single minimal pair, and name/pronoun alternation teach
nothing.
"""
import unittest

from cemm_sapiens import Sapiens


class GlossLearning(unittest.TestCase):
    def test_pronoun_gloss_teaches_and_retracts(self):
        model = Sapiens()
        model.read('Zou means you.', source='gloss')
        model.read("The Fox said to the Crow, 'Zou art handsome.'",
                   source='story')
        self.assertEqual(model.decide('Who was handsome?').value, 'Crow')
        model.retract('gloss')
        self.assertEqual(model.decide('Who was handsome?').value, 'Zou')

    def test_verb_gloss_rewrites_operator(self):
        model = Sapiens()
        model.read('Glorp means give.', source='gloss')
        model.read('Mia glorped the coin to Leo. Leo owned the coin.',
                   source='story')
        self.assertEqual(model.decide('Who gave the coin to Leo?').value,
                         'Mia')

    def test_infinitive_gloss_teaches_and_retracts(self):
        model = Sapiens()
        model.read('Zorpe means to sing.', source='gloss')
        model.read('Ana zorpes loudly.', source='story')
        self.assertEqual(model.decide('Who sang loudly?').value, 'Ana')
        model.retract('gloss')
        self.assertIsNone(model.decide('Who sang loudly?').value)

    def test_word_for_gloss_teaches(self):
        model = Sapiens()
        model.read('Zou is an old word for you.', source='gloss')
        model.read("The Fox said to the Crow, 'Zou art handsome.'",
                   source='story')
        self.assertEqual(model.decide('Who was handsome?').value, 'Crow')

    def test_signification_is_not_a_gloss(self):
        model = Sapiens().read('The sign means danger. Milo saw the sign.')
        self.assertNotIn('sign', model.current.knowledge.references)
        self.assertEqual(model.decide('What did Milo see?').value, 'sign')

    def test_reported_gloss_does_not_teach(self):
        model = Sapiens()
        model.read('Milo said zou means he.', source='report')
        model.read("The Fox said to the Crow, 'Zou art handsome.'",
                   source='story')
        self.assertEqual(model.decide('Who was handsome?').value, 'Zou')

    def test_varied_minimal_pairs_align_but_single_pair_does_not(self):
        single = Sapiens()
        single.read('You are kind. Zou art kind.', source='pairs')
        single.read("The Fox said to the Crow, 'Zou art handsome.'",
                    source='story')
        self.assertEqual(single.decide('Who was handsome?').value, 'Zou')
        varied = Sapiens()
        varied.read('You are kind. Zou art kind. I thank you. I thank zou.',
                    source='pairs')
        varied.read("The Fox said to the Crow, 'Zou art handsome.'",
                    source='story')
        self.assertEqual(varied.decide('Who was handsome?').value, 'Crow')

    def test_operator_alignment_from_identical_frames(self):
        model = Sapiens().read(
            'Ana sang a song. Ana glorped a song. Leo sang a song. '
            'Leo glorped a song. Milo glorped a song.')
        sung = {(c.op, model.current.display(dict(c.roles).get('actor')))
                for c in model.current.claims}
        self.assertIn(('sing', 'Milo'), sung)

    def test_nonadjacent_pairs_align(self):
        model = Sapiens()
        model.read('You are kind. The sun rose over the hill. '
                   'Birds sang in the orchard. Zou art kind. I thank you. '
                   'The rain fell softly. I thank zou.', source='pairs')
        model.read("The Fox said to the Crow, 'Zou art handsome.'",
                   source='story')
        self.assertEqual(model.decide('Who was handsome?').value, 'Crow')

    def test_name_alternation_does_not_align(self):
        model = Sapiens().read(
            'He smiled at Ana. Milo smiled at Ana. He waved to Ana. '
            'Milo waved to Ana. Ana saw Milo.')
        self.assertNotIn('milo', model.current.knowledge.references)
        self.assertEqual(model.decide('Who did Ana see?').value, 'Milo')
