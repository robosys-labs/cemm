import unittest
from cemm_sapiens.nucleus import BeliefKernel, Epistemic, QueryPlan
from cemm_sapiens.logic import coverage_by_value, obligations_covered


class FrontierKernelTermTests(unittest.TestCase):
    def _kernel(self):
        k = BeliefKernel()
        m = k.new_entity('money')
        eggs = k.new_entity('eggs')
        gown = k.new_entity('gown')
        k.add_event('buy', {'actor': m, 'item': eggs}, phase='actual',
                    epistemic=Epistemic.REPORTED, execute=False, identity='ev1')
        k.add_event('buy', {'actor': m, 'item': gown}, phase='actual',
                    epistemic=Epistemic.REPORTED, execute=False, identity='ev2')
        k.add_event('purchase', {'actor': m, 'item': eggs}, phase='intended',
                    epistemic=Epistemic.PREDICTED, execute=False, identity='ev3')
        k.add_event('give', {'actor': m, 'item': eggs}, phase='actual',
                    epistemic=Epistemic.REPORTED, execute=False, identity='ev4')
        return k, m, eggs, gown

    def test_polarity_excludes_denied_frames(self):
        k, m, eggs, gown = self._kernel()
        k.add_event('give', {'actor': m, 'item': eggs}, phase='prevented',
                    epistemic=Epistemic.DENIED, polarity=-1, execute=False, identity='evneg')
        neg_plan = QueryPlan(('?ev',), (('phase', '?ev', '?ph'), ('polarity', '?ev', -1)))
        neg_rows = k.solve_partial(neg_plan)
        self.assertEqual({dict(r.bindings)['?ev'] for r in neg_rows}, {'frame:evneg'})
        pos_plan = QueryPlan(
            ('?answer',),
            (('phase', '?ev', '?ph'), ('polarity', '?ev', 1),
             ('frame_role', '?ev', 'item', '?answer')))
        pos_vals = {r.value for r in k.solve_partial(pos_plan)}
        self.assertIn(eggs, pos_vals)
        self.assertIn(gown, pos_vals)

    def test_soft_frame_terms_and_per_value_coverage(self):
        k, m, eggs, gown = self._kernel()
        k.lexicon['purchase'] = (('buy', 0.8), ('purchase', 0.2))
        plan = QueryPlan(
            ('?answer',),
            (('phase', '?ev', '?ph'), ('polarity', '?ev', 1),
             ('frame_role', '?ev', 'item', '?answer')),
            soft=(('soft', 'frame_op', '?ev', 'buy'),
                  ('soft', 'frame_role', '?ev', 'actor', m)),
        )
        rows = k.solve_partial(plan)
        self.assertTrue(rows)
        by_val = {}
        for row in rows:
            cov = coverage_by_value(k, plan.soft, row)
            statuses = [s for _, s in cov]
            key = (statuses.count('violated'), statuses.count('unknown'),
                   -statuses.count('satisfied'), -row.probability, str(row.value))
            by_val.setdefault(row.value, []).append((key, row.value))
        ranked = sorted(min(v)[0] for v in by_val.values())
        self.assertEqual(ranked[0][:3], (0, 0, -2))

    def test_coverage_distinguishes_wrong_operator_as_violated(self):
        from types import SimpleNamespace
        k, m, eggs, gown = self._kernel()
        k.add_event('sell', {'actor': m, 'item': gown}, phase='actual',
                    epistemic=Epistemic.REPORTED, execute=False, identity='evsell')
        ev1_row = SimpleNamespace(
            bindings=(('?ev', 'frame:ev1'), ('?answer', eggs)), evidence=())
        cov_wrong = coverage_by_value(k, (('soft', 'frame_op', '?ev', 'sell'),), ev1_row)
        self.assertEqual(cov_wrong[0][1], 'violated')
        cov_absent = coverage_by_value(k, (('soft', 'frame_op', '?ev', 'frobnicate'),), ev1_row)
        self.assertEqual(cov_absent[0][1], 'unknown')
        cov_right = coverage_by_value(k, (('soft', 'frame_op', '?ev', 'buy'),), ev1_row)
        self.assertEqual(cov_right[0][1], 'satisfied')

    def test_obligations_covered_non_vacuous(self):
        self.assertFalse(obligations_covered((), ()))
        cov = ((('soft', 'frame_role', '?ev', 'actor', 'e0'), 'satisfied'),)
        extra = (('soft', 'frame_op', '?ev', 'buy'), 'unknown')
        self.assertFalse(obligations_covered(cov + (extra,), (cov[0][0], extra[0])))
        self.assertTrue(obligations_covered(cov, (cov[0][0],)))


if __name__ == '__main__':
    unittest.main()
