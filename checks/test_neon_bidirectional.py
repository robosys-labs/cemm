import unittest

from cemm_neon import Address, Graph, Potential
from cemm_neon.ground import Atom, GroundingLattice
from cemm_neon.solve import Solver


def build(first='m1', second='v1'):
    graph = Graph()
    graph.add_factor('lexical', Potential(('?form', '?category', '?concept'), (
        ((first, 'name', 'c1'), 0.0),
        ((second, 'action', 'c2'), 0.0),
        ((first, 'action', 'c2'), -2.0),
        ((second, 'name', 'c1'), -2.0),
    )))
    graph.add_factor('construction', Potential(
        ('?category', '?role', '?concept'), (
            (('name', 'actor', 'c1'), 0.0),
            (('action', 'actor', 'c2'), -2.0),
            (('name', 'item', 'c1'), -3.0),
            (('action', 'item', 'c2'), -3.0),
        )))
    return graph


class BidirectionalTests(unittest.TestCase):
    def test_forward_form_to_meaning(self):
        solution = Solver().solve(build(), {'?form': 'm1'})
        self.assertGreater(solution.mass('?category', 'name'),
                           solution.mass('?category', 'action'))
        self.assertGreater(solution.mass('?concept', 'c1'),
                           solution.mass('?concept', 'c2'))

    def test_backward_meaning_to_form(self):
        solution = Solver().solve(build(), {'?role': 'actor'})
        self.assertGreater(solution.mass('?form', 'm1'),
                           solution.mass('?form', 'v1'))

    def test_swapped_forms_swap_results_exactly(self):
        forward = Solver().solve(build(), {'?form': 'm1'})
        swapped = Solver().solve(build('v1', 'm1'), {'?form': 'v1'})
        for variable in ('?category', '?concept', '?role'):
            self.assertEqual(forward.marginal(variable),
                             swapped.marginal(variable))

    def test_learning_from_backward_responsibilities_retracts(self):
        graph = build()
        solution = Solver().solve(graph, {'?form': 'm1'})
        responsibilities = {
            'concept': dict(solution.marginal('?concept')),
            'category': dict(solution.marginal('?category')),
        }
        lattice = GroundingLattice()
        atom = Atom(Address('doc', 0, 0, 0, 2), 'm1')
        lattice.observe('doc', atom, responsibilities, context=('ctx:actor',))
        learned = lattice.concepts.form_distribution('m1')
        self.assertGreater(learned['c1'], 0.5)
        lattice.retract('doc')
        self.assertEqual(lattice.concepts.form_distribution('m1').rows, ())


if __name__ == '__main__':
    unittest.main()
