import unittest
from math import exp

from cemm_neon import Graph, Potential
from cemm_neon.solve import Solver


def graph_with(*rows):
    graph = Graph()
    for kind, potential in rows:
        graph.add_factor(kind, potential)
    return graph


class ExactSolverTests(unittest.TestCase):
    def test_single_factor_normalizes(self):
        graph = graph_with(('p', Potential(('x',), ((('a',), 0.0),
                                                    (('b',), -1.0),
                                                    (('c',), -2.0)))))
        solution = Solver().solve(graph)
        total = exp(0) + exp(-1) + exp(-2)
        self.assertAlmostEqual(solution.mass('x', 'a'), 1 / total, places=12)
        self.assertAlmostEqual(sum(p for _, p in solution.marginal('x')), 1.0,
                               places=12)

    def test_two_factors_share_a_variable(self):
        graph = graph_with(
            ('left', Potential(('x', 'y'), ((('a', 'p'), 0.0),
                                            (('a', 'q'), -1.0),
                                            (('b', 'p'), -2.0),
                                            (('b', 'q'), -3.0)))),
            ('right', Potential(('y',), ((('p',), 0.0), (('q',), 0.0)))))
        solution = Solver().solve(graph)
        total = 1 + exp(-1) + exp(-2) + exp(-3)
        self.assertAlmostEqual(solution.mass('x', 'a'),
                               (1 + exp(-1)) / total, places=12)
        self.assertAlmostEqual(solution.mass('y', 'p'),
                               (1 + exp(-2)) / total, places=12)

    def test_hard_mask_excludes_assignments(self):
        graph = graph_with(('hard', Potential(('x', 'y'), ((('a', 'p'), 0.0),))))
        solution = Solver().solve(graph)
        self.assertAlmostEqual(solution.mass('x', 'a'), 1.0)
        self.assertAlmostEqual(solution.mass('y', 'p'), 1.0)
        self.assertEqual(solution.status, 'supported')
        self.assertTrue(solution.agreement('x'))

    def test_observation_restricts(self):
        graph = graph_with(('p', Potential(('x', 'y'), ((('a', 'p'), 0.0),
                                                       (('b', 'q'), 0.0)))))
        solution = Solver().solve(graph, {'x': 'a'})
        self.assertAlmostEqual(solution.mass('y', 'p'), 1.0)
        self.assertEqual(solution.mass('y', 'q'), 0.0)

    def test_incompatible_observation_has_no_model(self):
        graph = graph_with(('p', Potential(('x',), ((('a',), 0.0),))))
        solution = Solver().solve(graph, {'x': 'b'})
        self.assertEqual(solution.models, ())
        self.assertEqual(solution.status, 'unknown')
        self.assertEqual(solution.marginal('x'), ())

    def test_independent_components_do_not_cross_talk(self):
        graph = graph_with(('px', Potential(('x',), ((('a',), 0.0),
                                                    (('b',), -1.0)))),
                           ('py', Potential(('y',), ((('p',), 0.0),
                                                    (('q',), -2.0)))))
        solution = Solver().solve(graph)
        self.assertAlmostEqual(solution.mass('x', 'a'), 1 / (1 + exp(-1)),
                               places=12)
        self.assertAlmostEqual(solution.mass('y', 'p'), 1 / (1 + exp(-2)),
                               places=12)
        self.assertEqual(set(dict(solution.models[0].assignment)), {'x', 'y'})

    def test_budget_exhaustion_is_explicit(self):
        variables = tuple(f'x{i}' for i in range(10))
        graph = graph_with(('wide', Potential(
            variables,
            (((0,) * 10, 0.0), ((1,) * 10, 0.0)),
            default=-1.0)))
        solution = Solver(limit=10, beam=8).solve(graph)
        self.assertEqual(solution.status, 'incomplete')
        self.assertFalse(solution.complete)
        self.assertEqual(solution.residual, 1.0)
        self.assertAlmostEqual(sum(p for _, p in solution.marginal('x0')), 1.0,
                               places=12)

    def test_deterministic_support(self):
        graph = graph_with(('p', Potential(('x',), ((('a',), 0.0),
                                                    (('b',), -float('inf'))))))
        solution = Solver().solve(graph)
        self.assertEqual(solution.status, 'supported')
        self.assertTrue(solution.agreement('x'))
        self.assertEqual(solution.value('x'), 'a')

    def test_empty_graph(self):
        solution = Solver().solve(Graph())
        self.assertEqual(solution.status, 'unknown')
        self.assertEqual(solution.models, ())


if __name__ == '__main__':
    unittest.main()
