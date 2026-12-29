import unittest

from cemm_neon import (Address, EvidenceLedger, Factor, Graph, Potential, Term,
                       TermKind)


class AddressTests(unittest.TestCase):
    def test_validation(self):
        with self.assertRaises(ValueError):
            Address('', 0, 0, 0, 1)
        with self.assertRaises(ValueError):
            Address('doc', -1, 0, 0, 1)
        with self.assertRaises(ValueError):
            Address('doc', 0, 0, 3, 2)
        with self.assertRaises(ValueError):
            Address('doc', 0, 0, 0, 1, scope=('',))

    def test_derivations_preserve_owner(self):
        base = Address('doc', 2, 1, 0, 10, scope=('reported',))
        child = base.child('agent').scoped('quoted').span(2, 5)
        self.assertEqual(child.document, 'doc')
        self.assertEqual(child.revision, 2)
        self.assertEqual(child.unit, 1)
        self.assertEqual(child.start, 2)
        self.assertEqual(child.end, 5)
        self.assertEqual(child.scope, ('reported', 'quoted'))
        self.assertEqual(child.path, ('agent',))
        with self.assertRaises(ValueError):
            base.span(0, 11)

    def test_frozen_and_hashable(self):
        address = Address('doc', 0, 0, 0, 1)
        self.assertEqual(hash(address), hash(Address('doc', 0, 0, 0, 1)))
        with self.assertRaises(Exception):
            address.document = 'other'


class TermTests(unittest.TestCase):
    def test_frozen_hashable_and_typed(self):
        address = Address('doc', 0, 0, 0, 4)
        term = Term.form('t1', address, 'mira', types=(('person', 0.8),))
        self.assertEqual(term.kind, TermKind.FORM)
        self.assertEqual(hash(term), hash(Term.form('t1', address, 'mira',
                                                  types=(('person', 0.8),))))
        self.assertAlmostEqual(term.type_mass('person'), 0.8)
        self.assertEqual(term.label(), 'mira')

    def test_label_tie_prefers_longer(self):
        term = Term('t', TermKind.CONCEPT, labels=(('b', 0.5), ('aa', 0.5)))
        self.assertEqual(term.label(), 'aa')

    def test_rejects_invalid_fields(self):
        with self.assertRaises(ValueError):
            Term('', TermKind.CONCEPT)
        with self.assertRaises(ValueError):
            Term('t', TermKind.CONCEPT, labels=(('x', -1.0),))
        with self.assertRaises(ValueError):
            Term('t', TermKind.CONCEPT, features=(('x', []),))


class EvidenceTests(unittest.TestCase):
    def test_append_and_transitive_retraction(self):
        ledger = EvidenceLedger()
        root = ledger.append('doc', 'observed')
        child = ledger.append('doc/derived', 'derived', parents=(root,))
        other = ledger.append('other', 'observed')
        self.assertEqual(ledger.get(root).independence, 'doc')
        self.assertTrue(ledger.active(child))
        removed = ledger.retract_source('doc')
        self.assertEqual(removed, {root, child})
        self.assertFalse(ledger.active(root))
        self.assertTrue(ledger.active(other))
        self.assertEqual(ledger.retract_source('doc'), set())

    def test_validation(self):
        ledger = EvidenceLedger()
        with self.assertRaises(ValueError):
            ledger.append('', 'observed')
        with self.assertRaises(ValueError):
            ledger.append('doc', 'observed', reliability=1.5)
        with self.assertRaises(ValueError):
            ledger.append('doc', 'derived', parents=('missing',))


class PotentialTests(unittest.TestCase):
    def test_validation(self):
        with self.assertRaises(ValueError):
            Potential(('x', 'x'))
        with self.assertRaises(ValueError):
            Potential(('x',), ((('a', 'b'), 0.0),))
        with self.assertRaises(ValueError):
            Potential(('x',), ((('a',), float('nan')),))
        with self.assertRaises(ValueError):
            Potential(('x',), ((('a',), float('inf')),))

    def test_lookup_domain_and_restriction(self):
        p = Potential(('x', 'y'), ((('a', 'p'), 0.0), (('b', 'q'), -1.0)),
                      default=-5.0)
        self.assertEqual(p.log_weight(('a', 'p')), 0.0)
        self.assertEqual(p.log_weight(('z', 'z')), -5.0)
        self.assertEqual(p.domain(0), ('a', 'b'))
        restricted = p.restricted('x', 'a')
        self.assertEqual(restricted.variables, ('y',))
        self.assertEqual(restricted.log_weight(('p',)), 0.0)

    def test_function_potential_with_declared_domains(self):
        potential = Potential(
            ('use', 'x'),
            function=lambda values: (0.0 if values[0] == 0 or values[1] == 'a'
                                     else -float('inf')),
            domains=((0, 1), ('a', 'b')))
        self.assertEqual(potential.log_weight((1, 'a')), 0.0)
        self.assertEqual(potential.log_weight((1, 'b')), -float('inf'))
        self.assertEqual(potential.log_weight((0, 'b')), 0.0)
        self.assertEqual(potential.domain(0), (0, 1))
        with self.assertRaises(ValueError):
            potential.table()
        with self.assertRaises(ValueError):
            Potential(('x',), ((('a',), 0.0),), function=lambda v: 0.0)

    def test_factor_validation(self):
        p = Potential(('x',), ((('a',), 0.0),))
        with self.assertRaises(ValueError):
            Factor('', 'lexical', p)
        with self.assertRaises(ValueError):
            Factor('f', 'lexical', p, status='invented')


class GraphTests(unittest.TestCase):
    def test_revision_and_source_retraction(self):
        graph = Graph()
        address = Address('doc', 0, 0, 0, 4)
        evidence = graph.append_evidence('doc', 'observed', addresses=(address,))
        term = Term.form('t1', address, 'mira', evidence=frozenset({evidence}))
        graph.add_term(term)
        factor = graph.add_factor(
            'lexical', Potential(('x',), ((('a',), 0.0),)),
            evidence=(evidence,), dependencies=(address,))
        independent = graph.add_factor(
            'other', Potential(('y',), ((('p',), 0.0),)))
        revision = graph.revision
        affected = graph.retract_source('doc')
        self.assertIn(address, affected)
        self.assertEqual(graph.factor(factor).status, 'retracted')
        self.assertEqual(graph.factor(independent).status, 'active')
        self.assertNotIn('t1', graph.terms)
        self.assertGreater(graph.revision, revision)
        self.assertEqual(len(graph.active_factors()), 1)

    def test_duplicates_rejected(self):
        graph = Graph()
        term = Term.concept('c')
        graph.add_term(term)
        with self.assertRaises(ValueError):
            graph.add_term(term)
        graph.add_factor('k', Potential(('x',), ((('a',), 0.0),)), identity='f')
        with self.assertRaises(ValueError):
            graph.add_factor('k', Potential(('x',), ((('a',), 0.0),)), identity='f')


if __name__ == '__main__':
    unittest.main()
