import unittest
from cemm_sapiens.nucleus import BeliefKernel, Epistemic, QueryPlan


class PerRowSoftCoverageTests(unittest.TestCase):
    def test_competing_rows_keep_independent_coverage(self):
        k = BeliefKernel()
        a = k.new_entity('alice')
        b = k.new_entity('bob')
        c = k.new_entity('egg')
        d = k.new_entity('gown')
        k.add_event('buy', {'actor': a, 'item': c}, phase='actual',
                    epistemic=Epistemic.REPORTED, execute=False, identity='ev1')
        k.add_event('sell', {'actor': b, 'item': d}, phase='actual',
                    epistemic=Epistemic.REPORTED, execute=False, identity='ev2')
        plan = QueryPlan(
            ('?answer',),
            (('phase', '?ev', '?ph'), ('polarity', '?ev', 1),
             ('frame_role', '?ev', 'item', '?answer')),
            soft=(('soft', 'frame_op', '?ev', 'buy'),
                  ('soft', 'frame_role', '?ev', 'actor', b)),
        )
        rows = k.solve_partial(plan)
        by_value = {row.value: row for row in rows}
        self.assertIn(c, by_value)
        self.assertIn(d, by_value)
        cov_c = dict(by_value[c].coverage)
        cov_d = dict(by_value[d].coverage)
        self.assertEqual(cov_c[plan.soft[0]], 'satisfied')
        self.assertEqual(cov_c[plan.soft[1]], 'violated')
        self.assertEqual(cov_d[plan.soft[0]], 'violated')
        self.assertEqual(cov_d[plan.soft[1]], 'satisfied')

    def test_unrecorded_role_modifier_unknown_on_other_event(self):
        k = BeliefKernel()
        a = k.new_entity('a')
        b = k.new_entity('b')
        c = k.new_entity('c')
        d = k.new_entity('d')
        red = k.new_entity('red')
        blue = k.new_entity('blue')
        k.add_event('buy', {'actor': a, 'item': c, 'shade': red},
                    phase='actual', epistemic=Epistemic.REPORTED,
                    execute=False, identity='ev1')
        k.add_event('buy', {'actor': b, 'item': d},
                    phase='actual', epistemic=Epistemic.REPORTED,
                    execute=False, identity='ev2')
        base = (('event', '?ev', 'buy'),
                ('role', '?ev', 'item', '?answer'))

        # Requested shade exists nowhere: ev1 has another shade (contradicted
        # on that event) while ev2 has no shade evidence at all (unknown).
        contradicted = QueryPlan(
            ('?answer',), base,
            soft=(('soft', 'role', '?ev', 'shade', blue),))
        rows = {row.value: row for row in k.solve_partial(contradicted)}
        self.assertEqual(dict(rows[c].coverage)[contradicted.soft[0]], 'violated')
        self.assertEqual(dict(rows[d].coverage)[contradicted.soft[0]], 'unknown')

        # Requested shade exists on one event: the other event must still
        # surface with unknown coverage rather than being deleted.
        present = QueryPlan(
            ('?answer',), base,
            soft=(('soft', 'role', '?ev', 'shade', red),))
        rows2 = {row.value: row for row in k.solve_partial(present)}
        self.assertIn(c, rows2)
        self.assertIn(d, rows2)
        self.assertEqual(dict(rows2[c].coverage)[present.soft[0]], 'satisfied')
        self.assertEqual(dict(rows2[d].coverage)[present.soft[0]], 'unknown')

    def test_frame_role_modifier_unknown_on_other_event(self):
        k = BeliefKernel()
        a = k.new_entity('a')
        b = k.new_entity('b')
        c = k.new_entity('c')
        d = k.new_entity('d')
        red = k.new_entity('red')
        k.add_event('buy', {'actor': a, 'item': c, 'shade': red},
                    phase='actual', epistemic=Epistemic.REPORTED,
                    execute=False, identity='ev1')
        k.add_event('buy', {'actor': b, 'item': d},
                    phase='actual', epistemic=Epistemic.REPORTED,
                    execute=False, identity='ev2')
        plan = QueryPlan(
            ('?answer',),
            (('phase', '?ev', '?ph'), ('polarity', '?ev', 1),
             ('frame_role', '?ev', 'item', '?answer')),
            soft=(('soft', 'frame_role', '?ev', 'shade', red),),
        )
        rows = {row.value: row for row in k.solve_partial(plan)}
        self.assertIn(c, rows)
        self.assertIn(d, rows)
        self.assertEqual(dict(rows[c].coverage)[plan.soft[0]], 'satisfied')
        self.assertEqual(dict(rows[d].coverage)[plan.soft[0]], 'unknown')

    def test_label_role_requires_whole_alias_phrase(self):
        k = BeliefKernel()
        red_cup = k.new_entity('red cup')
        red_holder = k.new_entity('red cup holder')
        blue_cup = k.new_entity('blue cup')
        mover = k.new_entity('mover')
        for uid, item in (('ev1', red_cup), ('ev2', red_holder),
                          ('ev3', blue_cup)):
            k.add_event('buy', {'actor': mover, 'item': item},
                        phase='actual', epistemic=Epistemic.REPORTED,
                        execute=False, identity=uid)
        base = (('event', '?ev', 'buy'),
                ('role', '?ev', 'item', '?answer'))
        phrase = QueryPlan(
            ('?answer',), base,
            soft=(('soft', 'label_role', '?ev', 'item', 'red cup'),))
        rows = {row.value: row for row in k.solve_partial(phrase)}
        self.assertEqual(dict(rows[red_cup].coverage)[phrase.soft[0]], 'satisfied')
        self.assertEqual(dict(rows[red_holder].coverage)[phrase.soft[0]], 'violated')
        self.assertEqual(dict(rows[blue_cup].coverage)[phrase.soft[0]], 'violated')

        # Existing single-token label behaviour is preserved.
        token = QueryPlan(
            ('?answer',), base,
            soft=(('soft', 'label_role', '?ev', 'item', 'cup'),))
        rows2 = {row.value: row for row in k.solve_partial(token)}
        for value in (red_cup, red_holder, blue_cup):
            self.assertEqual(dict(rows2[value].coverage)[token.soft[0]], 'satisfied')

    def test_soft_probes_are_not_silently_truncated_by_beam(self):
        # beam*32 used to cut the probe relation silently, turning an
        # existing witness beyond the cutoff into 'unknown'.  Every retained
        # row must be probed and the honest ambiguity budget applies instead.
        k = BeliefKernel(beam=1)
        ordinary = k.new_entity('ordinary')
        special = k.new_entity('special')
        items = []
        for index in range(40):
            item = k.new_entity(f'item{index}')
            items.append(item)
            k.add_event('carry', {'actor': special if index == 39 else ordinary,
                                  'item': item},
                        phase='actual', epistemic=Epistemic.REPORTED,
                        execute=False, identity=f'ev{index}')
        plan = QueryPlan(
            ('?answer',),
            (('phase', '?ev', '?ph'), ('polarity', '?ev', 1),
             ('frame_role', '?ev', 'item', '?answer')),
            soft=(('soft', 'frame_role', '?ev', 'actor', special),))
        rows = {row.value: row for row in k.solve_partial(plan)}
        self.assertEqual(len(rows), 40)
        self.assertEqual(dict(rows[items[39]].coverage)[plan.soft[0]], 'satisfied')
        self.assertEqual(dict(rows[items[0]].coverage)[plan.soft[0]], 'violated')

    def test_soft_branch_budget_reports_incomplete_instead_of_dropping(self):
        # Budget counts uncertain (latent) branches, mirroring hard-join
        # materialization: certain branches never consume ambiguity budget.
        # (Step 1 test counted every deterministic branch; replaced per C11.)
        k = BeliefKernel()
        actor = k.new_entity('actor')
        x = k.new_entity('x')
        y = k.new_entity('y')
        mid = k.mention('ref', 'thing', options=((x, .6), (y, .4)))
        for index in range(4):
            item = k.new_entity(f'item{index}')
            k.add_event('carry', {'actor': mid, 'item': item},
                        phase='actual', epistemic=Epistemic.REPORTED,
                        execute=False, identity=f'ev{index}')
        plan = QueryPlan(
            ('?answer',),
            (('phase', '?ev', '?ph'), ('polarity', '?ev', 1),
             ('frame_role', '?ev', 'item', '?answer')),
            max_assignments=2,
            soft=(('soft', 'frame_role', '?ev', 'actor', x),))
        rows = k.solve_partial(plan)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].status, 'incomplete')
        self.assertTrue(rows[0].truncated)

    def test_soft_terms_and_phrase_labels_use_taught_language_data(self):
        # No built-in morphology or role vocabulary: plural normalization
        # comes from kernel data and the role name is an arbitrary taught id.
        k = BeliefKernel()
        k.plural_rules = (('u', '', 2, ()),)
        door = k.new_entity('domu blimu')
        lamp = k.new_entity('domu glimu')
        holder = k.new_entity('pilo')
        k.add_event('mova', {'holder': holder, 'item': door},
                    phase='actual', epistemic=Epistemic.REPORTED,
                    execute=False, identity='ev1')
        k.add_event('mova', {'holder': holder, 'item': lamp},
                    phase='actual', epistemic=Epistemic.REPORTED,
                    execute=False, identity='ev2')
        base = (('event', '?ev', 'mova'), ('role', '?ev', 'item', '?answer'))
        phrase = QueryPlan(
            ('?answer',), base,
            soft=(('soft', 'label_role', '?ev', 'item', 'domu blim'),))
        rows = {row.value: row for row in k.solve_partial(phrase)}
        self.assertEqual(dict(rows[door].coverage)[phrase.soft[0]], 'satisfied')
        self.assertEqual(dict(rows[lamp].coverage)[phrase.soft[0]], 'violated')

        # Without the taught plural rule the same label does not match.
        bare = BeliefKernel()
        bare_door = bare.new_entity('domu blimu')
        bare_mover = bare.new_entity('pilo')
        bare.add_event('mova', {'holder': bare_mover, 'item': bare_door},
                       phase='actual', epistemic=Epistemic.REPORTED,
                       execute=False, identity='ev1')
        bare_plan = QueryPlan(
            ('?answer',),
            (('event', '?ev', 'mova'), ('role', '?ev', 'item', '?answer')),
            soft=(('soft', 'label_role', '?ev', 'item', 'domu blim'),))
        bare_rows = bare.solve_partial(bare_plan)
        self.assertEqual(
            dict(bare_rows[0].coverage)[bare_plan.soft[0]], 'violated')

        frame_plan = QueryPlan(
            ('?answer',),
            (('phase', '?ev', '?ph'), ('polarity', '?ev', 1),
             ('frame_role', '?ev', 'item', '?answer')),
            soft=(('soft', 'frame_role', '?ev', 'holder', holder),))
        frame_rows = {row.value: row for row in k.solve_partial(frame_plan)}
        self.assertEqual(dict(frame_rows[door].coverage)[frame_plan.soft[0]],
                         'satisfied')
        self.assertEqual(dict(frame_rows[lamp].coverage)[frame_plan.soft[0]],
                         'satisfied')

    def test_strict_decide_falls_through_uncertified_frontier_hypothesis(self):
        # Step 3 replaced the Step 1 expectation that clean Lena buy was always
        # an uncertified hypothesis: clean, committed, unique full-coverage facts
        # now certify with proof validation and subset replay. Strict fall-through
        # is exercised on a genuinely ambiguous (multi-value) frontier below.
        from cemm_sapiens import Sapiens
        m = Sapiens(frontier=True).read('Lena bought baskets. Lena bought rings.')
        graded = m.comprehend('What did Lena buy?')
        self.assertIn(graded.status, ('hypothesis', 'unresolved'))
        strict = m.decide('What did Lena buy?')
        self.assertFalse(strict.status == 'hypothesis' and strict.value is not None)


if __name__ == '__main__':
    unittest.main()
