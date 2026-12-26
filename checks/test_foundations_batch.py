"""Regression controls for the candidate/identity/symmetry foundation fixes.

Each case names the first-divergence site it guards:
lemma attestation, coordinated ordinals, subject-head selection,
group canonicalization, path-port symmetry, belief/goal content
traversal, definite ordinals, and quantity ledger continuity.
"""
import unittest

from cemm_sapiens import Sapiens


class LemmaAttestation(unittest.TestCase):
    def test_e_final_past_forms_resolve_to_attested_roots(self):
        model = Sapiens()
        self.assertEqual(model.language.lemma('watered'), 'water')
        self.assertEqual(model.language.lemma('stamped'), 'stamp')
        self.assertEqual(model.language.lemma('walked'), 'walk')

    def test_positive_polar_watering(self):
        model = Sapiens().read('Marta watered the tulips but did not water the roses.')
        decision = model.decide('Did Marta water the tulips?')
        self.assertEqual((decision.status, decision.value), ('supported', True))
        decision = model.decide('Did Marta water the roses?')
        self.assertEqual((decision.status, decision.value), ('contradicted', False))


class CoordinatedOrdinals(unittest.TestCase):
    def test_predicate_ordinal_list(self):
        model = Sapiens().read(
            'Four children lined up at the sink. '
            'Kofi was first, Lila was second, and Sani was third.')
        for question, expected in (('Who was first?', 'Kofi'),
                                   ('Who was second?', 'Lila'),
                                   ('Who was third?', 'Sani')):
            decision = model.decide(question)
            self.assertEqual((decision.status, decision.value),
                             ('supported', expected), question)

    def test_definite_ordinal_subject(self):
        model = Sapiens().read(
            'Four children lined up at the sink. '
            'Kofi was first, Lila was second, and Sani was third. '
            'The second child washed a red cup. '
            'The first child carried a plate to the table.')
        decision = model.decide('What did the second child wash?')
        self.assertIn(decision.value, ('red cup', 'cup'))
        decision = model.decide('Who carried a plate to the table?')
        self.assertEqual(decision.value, 'Kofi')


class SubjectHeadSelection(unittest.TestCase):
    def test_aspectual_subject_label_and_answer(self):
        model = Sapiens().read('Zara began mixing the flour in a bowl.')
        actor = next(dict(c.roles)['actor'] for c in model.current.claims)
        self.assertEqual(model.current.display(actor), 'Zara')
        decision = model.decide('Who began mixing the flour?')
        self.assertEqual(decision.value, 'Zara')
        decision = model.decide('What did Zara begin mixing?')
        self.assertEqual(decision.value, 'flour')

    def test_temporal_subject_head(self):
        model = Sapiens().read('A moment later the baby woke up.')
        decision = model.decide('Who woke up?')
        self.assertEqual(decision.value, 'baby')

    def test_naming_owner(self):
        model = Sapiens().read('Tammy has a dog named Max.')
        decision = model.decide('Who has a dog?')
        self.assertEqual(decision.value, 'Tammy')


class GroupCanonicalization(unittest.TestCase):
    def test_coordinated_subject_question(self):
        model = Sapiens().read(
            'Ruth and Malik walked to the pond together. '
            'They saw a duck near the reeds.')
        decision = model.decide('What did Ruth and Malik see?')
        self.assertEqual((decision.status, decision.value), ('supported', 'duck'))


class PathPortSymmetry(unittest.TestCase):
    def test_origin_and_destination(self):
        model = Sapiens().read(
            'Eva put a silver coin inside a jar. '
            'Her brother moved the jar from the desk to the cupboard.')
        self.assertEqual(model.decide('Where did her brother move the jar from?').value, 'desk')
        self.assertEqual(model.decide('Where did her brother move the jar to?').value, 'cupboard')


class ContentTraversal(unittest.TestCase):
    def test_belief_contents_scoped(self):
        model = Sapiens().read(
            'Ruth thought the duck was sleeping, '
            'but Malik believed it was looking for food.')
        self.assertEqual(model.decide('What did Ruth think the duck was doing?').value, 'sleeping')
        self.assertEqual(model.decide('What did Malik believe the duck was doing?').value, 'looking for food')
        # Scoped content must not leak as fact.
        self.assertIsNone(model.decide('Was the duck sleeping?').value)

    def test_goal_contents_both_shapes(self):
        model = Sapiens().read('Zara wanted to bake bread for her aunt.')
        self.assertEqual(model.decide('What did Zara want to bake?').value, 'bread')
        self.assertEqual(model.decide('Who did Zara want to bake bread for?').value, 'aunt')
        model = Sapiens().read('Mia wanted to paint a boat. Mia planned to paint a ship.')
        self.assertEqual(model.decide('What did Mia want to paint?').value, 'boat')
        self.assertEqual(model.decide('What did Mia plan to paint?').value, 'ship')
        self.assertIsNone(model.decide('What did Mia paint?').value)


class ScalarAndPathInvariants(unittest.TestCase):
    def test_scalar_word_joins_numeric_identity(self):
        model = Sapiens().read(
            'A large basket held eighteen oranges. '
            'Naya removed six oranges from the basket and gave the basket to Obo. '
            'Obo added four oranges to it.')
        decision = model.decide('Who added four oranges to the basket?')
        self.assertEqual((decision.status, decision.value), ('supported', 'Obo'))
        self.assertEqual(model.decide('How many oranges were in the basket at the end?').value, 16)

    def test_nested_path_landmark_is_its_own_stage(self):
        model = Sapiens().read(
            'Tari, Ugo, and Vina carried a lantern from the shed '
            'across the courtyard through a narrow arch to the hall.')
        self.assertEqual(model.decide('Where did they carry the lantern from?').value, 'shed')
        self.assertIn(model.decide('Where did they carry the lantern through?').value, ('arch', 'narrow arch'))
        self.assertEqual(model.decide('Where did they carry the lantern to?').value, 'hall')

    def test_initial_location_boundary(self):
        model = Sapiens().read(
            'A cat crouched beside the fence. '
            'In fact, the cat walked to a bowl of water.')
        self.assertIn(model.decide('Where was the cat at first?').value, ('fence', 'beside fence'))

    def test_result_cause_and_after_boundary(self):
        model = Sapiens().read(
            'Because red paint spilled on the cloth, the cloth became red. '
            'Eno washed the cloth, so it became clean.')
        why = model.decide('Why did the cloth become red?')
        self.assertEqual(why.status, 'supported')
        self.assertIn('spilled', str(why.value))
        after = model.decide('What did the cloth become after Eno washed it?')
        self.assertEqual((after.status, after.value), ('supported', 'clean'))

    def test_negated_copular_polarity_is_clause_local(self):
        model = Sapiens().read('The lantern was brass, but it was not broken.')
        self.assertEqual(model.decide('Was the lantern brass?').value, True)
        decision = model.decide('Was the lantern broken?')
        self.assertEqual((decision.status, decision.value), ('contradicted', False))

    def test_object_control_embedded_subject(self):
        model = Sapiens().read('Mari wanted Tobi to bake bread for her aunt.')
        self.assertEqual(model.decide('What did Mari want Tobi to bake?').value, 'bread')
        self.assertEqual(model.decide('Who did Mari want to bake bread?').value, 'Tobi')

    def test_unseen_aspectual_verb(self):
        model = Sapiens().read('Mara began polishing the brass lamp.')
        self.assertEqual(model.decide('Who polished the brass lamp?').value, 'Mara')
        self.assertIn(model.decide('What did Mara begin polishing?').value, ('brass lamp', 'lamp'))


class QuantityContinuity(unittest.TestCase):
    def test_acquisition_ledger_composes(self):
        model = Sapiens().read(
            'Tomas bought six fish. '
            'He gave two fish to his sister Ana and kept the rest in a basket.')
        self.assertEqual(model.decide('How many fish did Tomas buy?').value, 6)
        self.assertEqual(model.decide('How many fish did Tomas keep?').value, 4)

    def test_container_ledger(self):
        model = Sapiens().read(
            'Mina had nine oranges in a basket. '
            'She gave three oranges to her neighbor and used two oranges for juice. '
            'Later, her son added one orange to the basket.')
        self.assertEqual(model.decide('How many oranges did Mina have at first?').value, 9)
        self.assertEqual(
            model.decide('How many oranges were in the basket after he added one?').value, 5)


if __name__ == '__main__':
    unittest.main()
