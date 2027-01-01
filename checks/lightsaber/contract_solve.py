import math
import unittest

from cemm_lightsaber.solve import Factor, Solver

B = (0, 1)


def factor(scope, *rows):
    return Factor(scope, {key: math.log(w) if w else -math.inf for key, w in rows})


class SolverContract(unittest.TestCase):
    def test_normalize_and_condition(self):
        f = factor(('x',), ((1,), 1), ((2,), 2), ((3,), 3))
        for obs in ({}, {'x': 2}):
            s = Solver().solve({'x': (1, 2, 3)}, [f], observed=obs, query=('x',))
            self.assertTrue(s.complete_for(('x',)))
            for x in (1, 2, 3):
                self.assertAlmostEqual(s.mass(('x',), (x,)),
                                       float(x == 2) if obs else x / 6, delta=1e-12)

    def test_joint_manual(self):
        # Unnormalized weights 2,18,8,2 in lexicographic (x,y) order.
        f = factor(('x',), ((0,), 2), ((1,), 1))
        g = factor(('x', 'y'), ((0, 0), 1), ((0, 1), 9), ((1, 0), 8), ((1, 1), 2))
        s = Solver().solve({'x': B, 'y': B}, [f, g], query=('x', 'y'))
        for k, w in zip(((0, 0), (0, 1), (1, 0), (1, 1)), (2, 18, 8, 2)):
            self.assertAlmostEqual(s.mass(('x', 'y'), k), w / 30, delta=1e-12)
        self.assertAlmostEqual(s.mass(('y',), (0,)), 1 / 3, delta=1e-12)
        self.assertEqual(s.component_of('x'), s.component_of('y'))

    def test_hard_mask_and_failure(self):
        f = factor(('x',), ((0,), 0), ((1,), 1))
        result = Solver().solve({'x': B}, [f], query=('x',))
        self.assertEqual(result.mass(('x',), (0,)), 0)
        for v in (0, 2):
            s = Solver().solve({'x': B}, [f], observed={'x': v}, query=('x',))
            self.assertEqual(s.state_for(('x',)), 'infeasible')
        u = Solver().solve({'x': ()}, [], query=('x',))
        self.assertEqual(u.state_for(('x',)), 'unproposed')

    def test_component_local_budget(self):
        f = factor(('x',), ((0,), 1), ((1,), 3))
        g = factor(('z',), *(((v,), 1) for v in range(4)))
        d = {'x': B, 'z': tuple(range(4))}
        for cap in (2, 4):
            s = Solver(limit=cap).solve(d, [f, g], query=('x', 'z'))
            self.assertNotEqual(s.component_of('x'), s.component_of('z'))
            self.assertTrue(s.complete_for(('x',)))
            self.assertAlmostEqual(s.mass(('x',), (1,)), .75, delta=1e-12)
            self.assertEqual(s.complete_for(('x', 'z')), cap == 4)
            self.assertEqual(s.component_of('z').residual_upper, float(cap<4))
            if cap == 2:
                with self.assertRaises(ValueError):
                    s.mass(('z',), (1,))
            else:
                self.assertAlmostEqual(s.mass(('x', 'z'), (1, 1)), .75 / 4, delta=1e-12)

    def test_equal_marginals_different_worlds(self):
        for pairs, want in [(((0, 0), (1, 1)), .5), (((0, 1), (1, 0)), 0)]:
            f = factor(('a', 'b'), *((p, 1) for p in pairs))
            s = Solver().solve({'a': B, 'b': B}, [f], query=('a', 'b'))
            for name in ('a', 'b'):
                self.assertAlmostEqual(s.mass((name,), (1,)), .5, delta=1e-12)
            self.assertAlmostEqual(s.mass(('a', 'b'), (1, 1)), want, delta=1e-12)

    def test_explanation_limit_cannot_change_belief(self):
        rows = [(('A' if i<32 else 'B', i), 1 if i<32 else .75) for i in range(128)]
        f = factor(('answer', 'variant'), *rows)
        for n in (1, 32, 128):
            s = Solver(keep=n).solve({'answer': ('A', 'B'), 'variant': tuple(range(128))},
                                   [f], query=('answer',))
            self.assertAlmostEqual(s.mass(('answer',), ('B',)), 72 / 104, delta=1e-12)
            self.assertFalse(s.agrees(('answer',)))
