"""Exhaustive enumeration checks for native probabilistic execution.

Small kernels are enumerated by hand (all latent identity worlds) and the
solver's per-value masses are compared exactly, rather than only spot-checked.
"""
import unittest

from cemm_sapiens.nucleus import BeliefKernel, Epistemic, QueryPlan


def _event(k, op, roles, identity):
    k.add_event(op, roles, phase='actual', epistemic=Epistemic.REPORTED,
                execute=False, identity=identity)


class ProbabilityEnumerationTests(unittest.TestCase):
    def test_mention_identity_masses_match_enumeration(self):
        k = BeliefKernel()
        actor = k.new_entity('actor')
        a = k.new_entity('a')
        b = k.new_entity('b')
        mid = k.mention('ref', 'thing', options=((a, .6), (b, .4)))
        _event(k, 'buy', {'actor': actor, 'item': mid}, 'ev1')
        rows = k.solve(QueryPlan(('?answer',), (
            ('event', '?e', 'buy'), ('role', '?e', 'item', '?answer'))))
        masses = {r.value: r.probability for r in rows}
        self.assertAlmostEqual(masses[a], .6)
        self.assertAlmostEqual(masses[b], .4)
        self.assertAlmostEqual(sum(masses.values()), 1.0)

    def test_independent_mentions_aggregate_matches_joint_enumeration(self):
        k = BeliefKernel()
        actor = k.new_entity('actor')
        a = k.new_entity('a')
        b = k.new_entity('b')
        m1 = k.mention('ref1', 'thing', options=((a, .6), (b, .4)))
        m2 = k.mention('ref2', 'thing', options=((a, .6), (b, .4)))
        _event(k, 'buy', {'actor': actor, 'item': m1}, 'ev1')
        _event(k, 'buy', {'actor': actor, 'item': m2}, 'ev2')
        plan = QueryPlan(('?answer',), (
            ('event', '?e', 'buy'), ('role', '?e', 'item', '?answer')),
            aggregation=('count', '?answer'))
        rows = k.solve(plan)
        masses = {r.value: r.probability for r in rows}
        # Worlds (m1,m2): (a,a) and (b,b) -> 1 distinct value; (a,b)/(b,a) -> 2.
        brute = {2: .48, 1: .52}
        self.assertEqual(set(masses), set(brute))
        for value, expected in brute.items():
            self.assertAlmostEqual(masses[value], expected, places=12)
        self.assertAlmostEqual(sum(masses.values()), 1.0)

    def test_soft_coverage_statuses_match_direct_evaluation(self):
        k = BeliefKernel()
        a = k.new_entity('a')
        b = k.new_entity('b')
        x = k.new_entity('x')
        y = k.new_entity('y')
        shade = k.new_entity('shade')
        _event(k, 'carry', {'actor': a, 'item': x, 'shade': shade}, 'ev1')
        _event(k, 'carry', {'actor': b, 'item': y}, 'ev2')
        plan = QueryPlan(('?answer',), (
            ('event', '?e', 'carry'), ('role', '?e', 'item', '?answer')),
            soft=(('soft', 'role', '?e', 'shade', shade),))
        rows = {r.value: dict(r.coverage)[plan.soft[0]] for r in k.solve_partial(plan)}
        # Direct enumeration: ev1 has the shade (satisfied), ev2 has no shade
        # evidence at all (unknown), never a silent drop.
        self.assertEqual(rows[x], 'satisfied')
        self.assertEqual(rows[y], 'unknown')


if __name__ == '__main__':
    unittest.main()
