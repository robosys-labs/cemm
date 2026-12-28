import unittest

from cemm_sapiens import Sapiens
from cemm_sapiens.frontier import compiler_request_plan, execute_frontier
from cemm_sapiens.nucleus import BeliefKernel, Epistemic, QueryPlan
from cemm_sapiens.questions import Request


class RegressionFixTests(unittest.TestCase):
    def test_compute_output_selected_var_gets_no_event_binder(self):
        v = Sapiens(frontier=True).read('The pump consumed 1500 units.').current
        req = Request(QueryPlan(
            ('?answer',),
            (('event', '?event', 'consum'),
             ('role', '?event', 'amount', 'eX'),
             ('compute', 'plus', 0, 1500, '?stock0'),
             ('compute', 'plus', 0, 1500, '?answer'))))
        fp = compiler_request_plan(v, req)
        self.assertIsNotNone(fp)
        self.assertNotIn(('event', '?answer', '*'), fp.plan.constraints)
        self.assertIn(('compute', 'plus', 0, 1500, '?answer'), fp.plan.constraints)

    def test_polar_denied_witness_returns_false_and_unknown_subject_not_true(self):
        s = Sapiens(frontier=True).read('Omar did not buy baskets. Lena bought baskets.')
        d = s.comprehend('Did Omar buy baskets?')
        self.assertEqual(d.value, False, (d.status, d.value, d.missing))
        d2 = s.comprehend('Did Lena buy baskets?')
        self.assertEqual(d2.value, True, (d2.status, d2.value, d2.missing))
        s2 = Sapiens(frontier=True).read('Lena bought baskets.')
        d3 = s2.comprehend('Did Omar buy baskets?')
        self.assertIsNone(d3.value, (d3.status, d3.value))
        self.assertNotEqual(d3.status, 'supported')

    def test_hard_join_expands_constant_mention_filler(self):
        k = BeliefKernel()
        alice = k.new_entity('alice')
        x = k.new_entity('x')
        y = k.new_entity('y')
        mid = k.mention('ref', 'thing', options=((x, .6), (y, .4)))
        k.add_event('buy', {'actor': alice, 'item': mid}, phase='actual',
                    epistemic=Epistemic.REPORTED, execute=False, identity='ev1')
        rows = k.solve(QueryPlan(('?ans',), (('role', '?e', 'item', mid), ('role', '?e', 'actor', '?ans'))))
        self.assertTrue(rows)
        self.assertEqual(rows[0].value, alice)

    def test_lemma_attested_roots_still_reduce(self):
        lang = Sapiens().language
        self.assertEqual(lang.lemma('watered'), 'water')
        self.assertEqual(lang.lemma('stamping'), 'stamp')


if __name__ == '__main__':
    unittest.main()
