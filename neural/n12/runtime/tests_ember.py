"""Acceptance tests for cemm-ember: learned numeric effects, procedures,
transfer, probabilistic validation, and surface learning without a seed grammar."""
import json
import unittest
from fractions import Fraction

from cemm_ember import Ember, Q, Qty, UNKNOWN


def A(axis, *keys):
    return (axis, *keys)


class NumericLearning(unittest.TestCase):
    def test_delta_effect_generalizes_to_unseen_values(self):
        e = Ember()
        for n, m in [(2, 5), (7, 10), (0, 3)]:
            e.teach_episode('advance', {'x': 'c'},
                            {A('count', 'c'): Q(n)}, {A('count', 'c'): Q(m)}, 'w')
        r = e.execute('advance', {'x': 'c'}, {A('count', 'c'): Q(12)})
        self.assertEqual(r.status, 'executed')
        self.assertEqual(r.snapshot[A('count', 'c')], Q(15))

    def test_scale_and_affine_effects(self):
        e = Ember()
        for n, m in [(3, 6), (10, 20)]:
            e.teach_episode('double', {'x': 'c'}, {A('count', 'c'): Q(n)},
                            {A('count', 'c'): Q(m)}, 'w')
        r = e.execute('double', {'x': 'c'}, {A('count', 'c'): Q(21)})
        self.assertEqual(r.snapshot[A('count', 'c')], Q(42))
        e2 = Ember()
        for n, m in [(0, 32), (100, 212)]:  # affine F = 9/5 C + 32, with units
            e2.teach_episode('convert', {'x': 't'},
                             {A('temp', 't'): Q(n, 'C')}, {A('temp', 't'): Q(m, 'F')}, 'w')
        # Units differ C->F, so this is affine across a taught conversion.
        e2.teach_unit('C', 'K', 1, 'w')  # unrelated conversion must not break fit
        p = e2.predict('convert', {'x': 't'}, {A('temp', 't'): Q(20, 'C')})
        self.assertEqual(p.statuses[A('temp', 't')], 'supported')
        self.assertEqual(list(p.distribution[A('temp', 't')]), [Q(68, 'F')])

    def test_sum_of_two_cells_program(self):
        e = Ember()
        for a, b, s in [(2, 3, 5), (10, 20, 30), (7, 8, 15)]:
            e.teach_episode('add', {'x': 'r'},
                            {A('a', 'r'): Q(a), A('b', 'r'): Q(b)},
                            {A('result', 'r'): Q(s)}, 'w', complete=True)
        r = e.execute('add', {'x': 'r'}, {A('a', 'r'): Q(100), A('b', 'r'): Q(23),
                                          A('result', 'r'): Q(0)})
        self.assertEqual(r.snapshot[A('result', 'r')], Q(123))

    def test_threshold_guard_learned(self):
        e = Ember()
        for temp, boiled in [(80, False), (90, False), (100, True), (120, True)]:
            e.teach_episode('heat', {'pan': 'p'},
                            {A('temp', 'p'): Q(temp, 'C'), A('boiled', 'p'): False},
                            {A('temp', 'p'): Q(temp, 'C'), A('boiled', 'p'): boiled}, 'w')
        hot = e.execute('heat', {'pan': 'p'}, {A('temp', 'p'): Q(150, 'C'), A('boiled', 'p'): False})
        self.assertEqual(hot.snapshot[A('boiled', 'p')], True)
        cold = e.execute('heat', {'pan': 'p'}, {A('temp', 'p'): Q(50, 'C'), A('boiled', 'p'): False})
        self.assertEqual(cold.snapshot[A('boiled', 'p')], False)

    def test_unit_conversion_taught(self):
        e = Ember()
        e.teach_unit('cup', 'ml', 240, 'w')
        for n, m in [(1, 240), (2, 480)]:
            e.teach_episode('measure', {'x': 'jug'},
                            {A('amount', 'jug'): Q(n, 'cup')}, {A('amount', 'jug'): Q(m, 'ml')}, 'w')
        r = e.execute('measure', {'x': 'jug'}, {A('amount', 'jug'): Q(3, 'cup')})
        self.assertEqual(r.snapshot[A('amount', 'jug')], Q(720, 'ml'))


class TransferAndBoolean(unittest.TestCase):
    def test_boolean_transfer_and_withdrawal(self):
        e = Ember()
        def case(who, power):
            return ({'first': who},
                    {A('seal', who): False, A('power', who): power},
                    {A('seal', who): True, A('power', who): power})
        p, b, a = case('obj', True); e.teach_episode('zink', p, b, a, 'w')
        p, b, a = case('obj2', False)
        e.teach_episode('zink', p, {A('seal', 'obj2'): False, A('power', 'obj2'): False},
                        {A('seal', 'obj2'): False, A('power', 'obj2'): False}, 'w')
        r = e.execute('zink', {'first': 'new'}, {A('seal', 'new'): False, A('power', 'new'): True})
        self.assertEqual(r.snapshot[A('seal', 'new')], True)
        # Withdraw the positive evidence by its source: prediction must reopen.
        e.withdraw(1, 'w')
        r2 = e.execute('zink', {'first': 'new'}, {A('seal', 'new'): False, A('power', 'new'): True})
        self.assertEqual(r2.status, 'unresolved')

    def test_kind_transfer(self):
        e = Ember()
        e.classify('pan1', 'vessel', 'w')
        e.classify('box1', 'container', 'w')
        e.classify('pot1', 'vessel', 'w')
        e.teach_episode('heat', {'item': 'pan1'},
                        {A('temp', 'pan1'): Q(20), A('hot', 'pan1'): False},
                        {A('temp', 'pan1'): Q(20), A('hot', 'pan1'): True}, 'w')
        e.teach_episode('heat', {'item': 'box1'},
                        {A('temp', 'box1'): Q(20), A('hot', 'box1'): False},
                        {A('temp', 'box1'): Q(20), A('hot', 'box1'): False}, 'w')
        r = e.execute('heat', {'item': 'pot1'}, {A('temp', 'pot1'): Q(20), A('hot', 'pot1'): False})
        self.assertEqual(r.snapshot[A('hot', 'pot1')], True)

    def test_scope_does_not_leak(self):
        e = Ember()
        e.teach_episode('heat', {'item': 'p'}, {A('hot', 'p'): False}, {A('hot', 'p'): True},
                        'w', scope='quoted')
        p = e.predict('heat', {'item': 'p'}, {A('hot', 'p'): False}, scope='actual')
        self.assertEqual(p.statuses[A('hot', 'p')], 'open')
        p2 = e.predict('heat', {'item': 'p'}, {A('hot', 'p'): False}, scope='quoted')
        self.assertEqual(p2.statuses[A('hot', 'p')], 'supported')


class Procedures(unittest.TestCase):
    def _cook(self):
        e = Ember()
        for who in ('onion', 'shallot'):
            e.teach_episode('chop', {'item': who},
                            {A('chopped', who): False, A('elapsed', who): Q(0)},
                            {A('chopped', who): True, A('elapsed', who): Q(5)}, 'w')
            e.teach_episode('heat', {'item': who},
                            {A('chopped', who): True, A('cooked', who): False,
                             A('elapsed', who): Q(5)},
                            {A('chopped', who): True, A('cooked', who): True,
                             A('elapsed', who): Q(15)}, 'w')
        e.teach_trace('cook', ['item'], [
            {'pred': 'chop', 'ports': {'item': '$item'},
             'before': {A('chopped', '$item'): False, A('elapsed', '$item'): Q(0)},
             'after': {A('chopped', '$item'): True, A('elapsed', '$item'): Q(5)}},
            {'pred': 'heat', 'ports': {'item': '$item'},
             'before': {A('chopped', '$item'): True, A('cooked', '$item'): False,
                        A('elapsed', '$item'): Q(5)},
             'after': {A('chopped', '$item'): True, A('cooked', '$item'): True,
                       A('elapsed', '$item'): Q(15)}},
        ], 'w')
        return e

    def test_procedure_execution_transfers_to_new_item(self):
        e = self._cook()
        r = e.execute_procedure('cook', {'item': 'leek'},
                                {A('chopped', 'leek'): False, A('cooked', 'leek'): False,
                                 A('elapsed', 'leek'): Q(0)})
        self.assertEqual(r.status, 'executed')
        self.assertEqual(r.snapshot[A('cooked', 'leek')], True)
        self.assertEqual(r.snapshot[A('elapsed', 'leek')], Q(15))

    def test_repeat_until_and_count_up_program(self):
        e = Ember()
        for n in range(4):
            e.teach_episode('incr', {'x': 'c'}, {A('count', 'c'): Q(n)},
                            {A('count', 'c'): Q(n + 1)}, 'w')
        r = e.execute_repeat('incr', {'x': 'c'}, {A('count', 'c'): Q(0)},
                             (A('count', 'c'), '>=', Q(10)), max_iter=20)
        self.assertEqual(r.status, 'executed')
        self.assertEqual(r.snapshot[A('count', 'c')], Q(10))
        self.assertEqual(r.iterations, 10)

    def test_learned_repeat_from_trace(self):
        e = Ember()
        steps = []
        snap = {A('stirs', 's'): Q(0), A('smooth', 's'): False}
        for i in range(3):
            nxt = {A('stirs', 's'): Q(i + 1), A('smooth', 's'): i == 2}
            steps.append({'pred': 'stir', 'ports': {'item': 's'}, 'before': snap, 'after': nxt})
            snap = nxt
        e.teach_trace('sauce', [], steps, 'w')
        templates = e.learn_repeat('sauce')
        self.assertTrue(templates)
        cond = templates[0]
        r = e.execute_repeat('stir', {'item': 's'},
                             {A('stirs', 's'): Q(0), A('smooth', 's'): False},
                             cond, max_iter=10)
        self.assertEqual(r.snapshot[A('smooth', 's')], True)


class ProbabilityAndAutonomy(unittest.TestCase):
    def _ember(self):
        e = Ember()
        e.teach_episode('zink', {'first': 'o'}, {A('seal', 'o'): False, A('power', 'o'): True},
                        {A('seal', 'o'): True, A('power', 'o'): True}, 'w')
        return e

    def test_posterior_distribution_and_design(self):
        e = self._ember()
        p = e.predict('zink', {'first': 'n'}, {A('seal', 'n'): False, A('power', 'n'): False})
        dist = p.distribution[A('seal', 'n')]
        self.assertEqual(sum(dist.values()), Fraction(1))
        self.assertEqual(p.statuses[A('seal', 'n')], 'ambiguous')
        offers = [('powered', 'zink', {'first': 'n'},
                   {A('seal', 'n'): False, A('power', 'n'): True}),
                  ('unpowered', 'zink', {'first': 'n'},
                   {A('seal', 'n'): False, A('power', 'n'): False})]
        choice = e.design_experiment('zink', {'first': 'n'},
                                     {A('seal', 'n'): False, A('power', 'n'): False},
                                     [A('seal', 'n')], offers)
        self.assertGreater(choice.expected_gain, 0)
        n_events = len(e.events)
        sim = e.simulate_outcomes('zink', {'first': 'n'},
                                  {A('seal', 'n'): False, A('power', 'n'): False},
                                  [A('seal', 'n')], samples=200, seed=7)
        self.assertEqual(sum(sim[A('seal', 'n')].values()), Fraction(1))
        self.assertEqual(len(e.events), n_events)  # simulation never admits evidence

    def test_cross_validation_and_frequency(self):
        e = Ember()
        joins = []
        e.teach_episode('join', {'x': 'a'}, {A('ok', 'a'): False, A('pin', 'a'): True},
                        {A('ok', 'a'): True, A('pin', 'a'): True}, 'w')
        e.teach_episode('join', {'x': 'b'}, {A('ok', 'b'): False, A('pin', 'b'): False},
                        {A('ok', 'b'): False, A('pin', 'b'): False}, 'w')
        e.teach_episode('join', {'x': 'c'}, {A('ok', 'c'): False, A('pin', 'c'): True},
                        {A('ok', 'c'): True, A('pin', 'c'): True}, 'w')
        e.teach_episode('join', {'x': 'd'}, {A('ok', 'd'): False, A('pin', 'd'): False},
                        {A('ok', 'd'): False, A('pin', 'd'): False}, 'w')
        report = e.cross_validate()
        self.assertEqual(report['n'], 4)
        self.assertEqual(report['accuracy'], Fraction(1))
        f = e.frequency('join', A('ok', '*'))
        self.assertEqual((f['successes'], f['failures']), (2, 2))
        self.assertEqual(f['mean'], Fraction(1, 2))

    def test_generated_scenarios_find_disagreement(self):
        e = self._ember()
        scenarios = e.generate_scenarios('zink', {'first': 'n'})
        self.assertTrue(scenarios)
        choice = e.design_experiment('zink', {'first': 'n'},
                                     {A('seal', 'n'): False, A('power', 'n'): False},
                                     [A('seal', 'n')], scenarios)
        self.assertIsNotNone(choice.label)


class SurfaceLearning(unittest.TestCase):
    def test_surface_forms_learned_without_seed_grammar(self):
        e = Ember()
        e.teach_surface('blorp the wug', 'blorp', {'item': 'wug'}, 'teacher')
        e.teach_surface('blorp the zed', 'blorp', {'item': 'zed'}, 'teacher')
        r = e.parse_surface('blorp the qux')
        self.assertEqual(r.status, 'parsed')
        self.assertEqual(r.forms, [('blorp', {'item': 'qux'})])
        # A completely new verb is retained unresolved, with known mentions.
        r2 = e.parse_surface('snizzle the wug')
        self.assertEqual(r2.status, 'unknown')
        self.assertIn('wug', r2.mentions)
        self.assertTrue(e.unknown_surfaces)

    def test_surface_observation_round_trip(self):
        e = Ember()
        for word, hot in [('kettle', True), ('pot', True)]:
            e.teach_surface(f'boil the {word}', 'boil', {'item': word}, 't')
            e.observe_surface(f'boil the {word}',
                              {A('hot', word): False}, {A('hot', word): True}, 't')
        r = e.execute('boil', {'item': 'samovar'}, {A('hot', 'samovar'): False})
        self.assertEqual(r.snapshot[A('hot', 'samovar')], True)


class Persistence(unittest.TestCase):
    def test_journal_round_trip(self):
        e = Ember()
        e.classify('pan', 'vessel', 'w')
        e.teach_episode('heat', {'item': 'pan'}, {A('hot', 'pan'): False},
                        {A('hot', 'pan'): True}, 'w')
        data = json.loads(json.dumps(e.events))
        e2 = Ember(data)
        r = e2.execute('heat', {'item': 'pan'}, {A('hot', 'pan'): False})
        self.assertEqual(r.snapshot[A('hot', 'pan')], True)
        self.assertEqual(json.loads(json.dumps(e2.events)), data)


if __name__ == '__main__':
    unittest.main()
