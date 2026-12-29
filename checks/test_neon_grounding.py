import unittest

from cemm_neon import Address
from cemm_neon.ground import (Atom, Concept, ConceptMemory, Distribution,
                              GroundingLattice, SimilaritySpace)
from cemm_neon.learn.loop import LearningLoop


class DistributionTests(unittest.TestCase):
    def test_normalization(self):
        self.assertEqual(dict(Distribution((('a', 0.5), ('b', 0.5))).rows),
                         {'a': 0.5, 'b': 0.5})
        with self.assertRaises(ValueError):
            Distribution((('a', 0.6),))
        with self.assertRaises(ValueError):
            Distribution((('a', 0.5), ('a', 0.5)))
        with self.assertRaises(ValueError):
            Distribution((('a', -0.5), ('b', 1.5)))

    def test_log_weights_drop_negative_infinity(self):
        row = Distribution.from_log_weights((('a', 0.0), ('b', -float('inf'))))
        self.assertEqual(row.rows, (('a', 1.0),))

    def test_map_refuses_ties(self):
        self.assertIsNone(Distribution((('a', 0.5), ('b', 0.5))).map())
        self.assertEqual(Distribution((('a', 0.7), ('b', 0.3))).map(), 'a')


class ConceptTests(unittest.TestCase):
    def test_update_and_retract_restore_exact_counts(self):
        concept = Concept('c')
        concept.update('s1', 'category', 'name', 0.6)
        concept.update('s2', 'category', 'name', 0.4)
        self.assertAlmostEqual(concept.distribution('category')['name'], 1.0)
        concept.retract('s1')
        self.assertAlmostEqual(concept.facets['category']['name'], 0.4)
        concept.retract('s2')
        self.assertEqual(concept.facets, {})
        self.assertEqual(concept.distribution('category').rows, ())

    def test_examples_are_owned_units(self):
        concept = Concept('c')
        concept.count_example('doc|a')
        concept.count_example('doc|a')
        self.assertEqual(concept.examples, 1)
        concept.update('doc|a', 'category', 'name', 0.5)
        concept.retract('doc')
        self.assertEqual(concept.examples, 0)
        self.assertEqual(concept.facets, {})

    def test_form_memory_is_idempotent_and_retractable(self):
        memory = ConceptMemory()
        memory.observe_form('doc|a', 'mira', 'c1', 0.6)
        memory.observe_form('doc|a', 'mira', 'c1', 0.6)
        self.assertAlmostEqual(memory.forms['mira']['c1'], 0.6)
        self.assertAlmostEqual(memory.form_distribution('mira')['c1'], 1.0)
        memory.retract('doc')
        self.assertEqual(memory.form_distribution('mira').rows, ())


class SimilarityTests(unittest.TestCase):
    def test_shared_features_are_more_similar_and_retract(self):
        space = SimilaritySpace(dim=256, width=4)
        space.learn('s1', 'a', ('left', 'right'))
        space.learn('s1', 'b', ('left', 'right'))
        space.learn('s2', 'c', ('up', 'down'))
        self.assertGreater(space.similarity('a', 'b'),
                           space.similarity('a', 'c'))
        self.assertAlmostEqual(space.similarity('a', 'b'), 1.0)
        space.learn('s1', 'a', ('left', 'right'))
        self.assertEqual(space.counts['a']['left'], 1)
        space.retract('s1')
        self.assertEqual(space.vector('a'), {})
        self.assertEqual(space.similarity('a', 'b'), 0.0)


class LatticeTests(unittest.TestCase):
    def _atom(self):
        return Atom(Address('doc', 0, 0, 0, 4), 'mira', facets=(
            ('category', Distribution((('name', 1.0),))),))

    def _responsibilities(self):
        return {'concept': {'c1': 0.7, 'c2': 0.3},
                'category': {'name': 1.0},
                'representation': {'entity': 1.0}}

    def test_observe_learns_and_retracts(self):
        lattice = GroundingLattice()
        transaction = lattice.observe('doc', self._atom(),
                                      self._responsibilities(),
                                      context=('ctx:left', 'ctx:right'))
        self.assertEqual(transaction.source, 'doc')
        self.assertEqual(len(transaction.addresses), 1)
        self.assertAlmostEqual(lattice.concepts.form_distribution('mira')['c1'],
                               0.7)
        self.assertAlmostEqual(lattice.distribution('c1', 'category')['name'],
                               1.0)
        self.assertEqual(lattice.propose('mira').status, 'attested')
        lattice.observe('doc', self._atom(), self._responsibilities(),
                        context=('ctx:left', 'ctx:right'))
        self.assertAlmostEqual(
            lattice.concepts.concepts['c1'].facets['category']['name'], 0.7)
        lattice.retract('doc')
        self.assertEqual(lattice.propose('mira').status, 'unknown')

    def test_propose_uses_similarity_only_as_a_hypothesis(self):
        lattice = GroundingLattice()
        atom = Atom(Address('doc', 0, 0, 1, 2), 'mira')
        lattice.observe('doc', atom, self._responsibilities(),
                        context=('ctx:left', 'ctx:right'))
        proposal = lattice.propose('unseen')
        self.assertEqual(proposal.status, 'unknown')
        similar = Atom(Address('doc2', 0, 0, 1, 2), 'mira')
        lattice.observe('doc2', similar, self._responsibilities(),
                        context=('ctx:left', 'ctx:right'))
        # Same context features make 'mira' a neighbour of 'unseen' only when
        # the unseen form shares learned features; the space is feature-based,
        # so an unrelated unseen form stays unknown.
        self.assertEqual(lattice.propose('unseen').status, 'unknown')

    def test_rejects_unnormalized_responsibilities(self):
        lattice = GroundingLattice()
        with self.assertRaises(ValueError):
            lattice.observe('doc', self._atom(), {'concept': {'c1': 0.5}})

    def test_learning_loop_ledger(self):
        lattice = GroundingLattice()
        loop = LearningLoop(lattice)
        transaction = loop.observe('doc', self._atom(),
                                   self._responsibilities())
        self.assertEqual(len(loop.transactions), 1)
        self.assertGreaterEqual(transaction.prediction_error, 0.0)
        addresses = loop.retract('doc')
        self.assertEqual(addresses,
                         tuple(sorted(transaction.addresses, key=str)))
        self.assertEqual(loop.transactions, {})


if __name__ == '__main__':
    unittest.main()
