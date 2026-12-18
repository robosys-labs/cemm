"""Synthesis acceptance: capabilities neither parent has alone on this task set."""
import unittest
from itertools import product

from cemm_next import Synthesis
from cemm_next.nucleus16 import C
from cemm_ember import Q


def A(axis, *keys):
    return (axis, *keys)


class SynthesisTasks(unittest.TestCase):
    def test_bit_addition_and_xor_synthesis(self):
        s = Synthesis()
        s.learn_bit_operator('nand', lambda a, b: not (a and b))
        s.learn_stream_task('add', lambda a, b, w: a + b, width=2)
        s.learn_stream_task('xor', lambda a, b, w: a ^ b, width=0, maxv=2)
        # NOTE: xor learned as width-0 task needs bit-width measures; compose directly.
        for a, b in [(199, 87), (255, 1), (128, 128)]:
            status, value, _src = s.compute_program('add', (a, b), width=8)
            self.assertEqual(status, C.SUPPORTED)
            self.assertEqual(value, a + b)
        status, prog = s.compose_program('xor')
        self.assertEqual(status, C.SUPPORTED)
        self.assertEqual(tuple(s.execute_program(prog, x) for x in product((0, 1), repeat=2)),
                         (0, 1, 1, 0))

    def test_quantity_threshold_and_units(self):
        s = Synthesis()
        s.teach_unit('cup', 'ml', 240, 't')
        for temp, boiled in [(80, False), (90, False), (100, True), (120, True)]:
            s.teach_episode('heat', {'p': 'p'}, {A('temp', 'p'): Q(temp, 'C'), A('b', 'p'): False},
                            {A('temp', 'p'): Q(temp, 'C'), A('b', 'p'): boiled}, 't')
        r = s.execute_quantity('heat', {'p': 'p'}, {A('temp', 'p'): Q(150, 'C'), A('b', 'p'): False})
        self.assertEqual(r.snapshot[A('b', 'p')], True)

    def test_plan_discovery_from_episodes(self):
        # Independent fixture dynamics (like validation/kitchen.py): the
        # planner sees only episodes; order must be discovered by search.
        effects = {'chop': ('chopped', ()),
                   'heat': ('cooked', ('chopped',)),
                   'serve': ('served', ('cooked',))}
        fields = ['chopped', 'cooked', 'served', 'wet']

        def step(state, action):
            target, reqs = effects[action]
            out = dict(state)
            if all(out[r] for r in reqs):
                out[target] = True
            return out

        s = Synthesis()
        for action, (target, _reqs) in effects.items():
            for j, omitted in enumerate([None] + [f for f in fields if f != target]):
                who = f'{action}-demo{j}'
                before = {f: f not in (omitted, target) for f in fields}
                after = step(before, action)
                s.teach_episode(action, {'slot': who},
                                {A(f, who): before[f] for f in fields},
                                {A(f, who): after[f] for f in fields}, 'fixture')
        status, order, provisional = s.plan_from_episodes(
            {'chopped': False, 'cooked': False, 'served': False, 'wet': True},
            {'served': True})
        self.assertEqual(status, 'SUPPORTED', order)
        self.assertEqual(order, ['chop', 'heat', 'serve'])

    def test_rate_and_posterior_agree(self):
        s = Synthesis()
        data = [(i, {1: 0}, 1) for i in range(8)] + [(8, {1: 0}, 0)]
        r = s.rate(data, {1: 0})
        self.assertAlmostEqual(r.estimate, 9 / 11)
        s.teach_episode('zink', {'f': 'o'}, {A('s', 'o'): False, A('p', 'o'): True},
                        {A('s', 'o'): True, A('p', 'o'): True}, 'w')
        p = s.predict_posterior('zink', {'f': 'n'}, {A('s', 'n'): False, A('p', 'n'): False})
        self.assertEqual(sum(p.distribution[A('s', 'n')].values()), 1)

    def test_withdrawal_consistency(self):
        s = Synthesis()
        s.learn_bit_operator('nand', lambda a, b: not (a and b))
        s.learn_stream_task('add', lambda a, b, w: a + b, width=2)
        status, _v, _src = s.compute_program('add', (5, 6), width=4)
        self.assertEqual(status, C.SUPPORTED)
        self.assertTrue(s.withdraw_bit_measurement('add', (3, 3), 6, width=2, recorded=99))
        status2, _prog = s.compose_program('add')
        self.assertNotEqual(status2, C.SUPPORTED)


class UnifiedJournal(unittest.TestCase):
    def _built(self):
        s = Synthesis()
        s.learn_bit_operator('nand', lambda a, b: not (a and b))
        s.learn_stream_task('add', lambda a, b, w: a + b, width=2)
        for n, m in [(2, 5), (7, 10)]:
            s.teach_episode('advance', {'x': 'c'}, {A('count', 'c'): Q(n)},
                            {A('count', 'c'): Q(m)}, 'w')
        return s

    def test_single_journal_round_trip(self):
        import json
        s = self._built()
        data = json.loads(json.dumps(s.events))
        s2 = Synthesis(data)
        st, v, _ = s2.compute_program('add', (199, 87), width=8)
        self.assertEqual((st, v), (C.SUPPORTED, 286))
        r = s2.execute_quantity('advance', {'x': 'c'}, {A('count', 'c'): Q(12)})
        self.assertEqual(r.snapshot[A('count', 'c')], Q(15))
        self.assertEqual(json.loads(json.dumps(s2.events)), data)

    def test_single_withdrawal_both_engines(self):
        s = self._built()
        # Event ids: 1=nand measures, 2=add measures, 3..4=episodes.
        s.withdraw(2, 'synthesis')
        st, _v, _src = s.compute_program('add', (5, 6), width=4)
        self.assertNotEqual(st, C.SUPPORTED)
        s.withdraw(3, 'w')
        s.withdraw(4, 'w')
        r = s.execute_quantity('advance', {'x': 'c'}, {A('count', 'c'): Q(12)})
        self.assertEqual(r.status, 'unresolved')

    def test_plan_discovery_executed_numerically(self):
        effects = {'chop': ('chopped', (), {}),
                   'heat': ('cooked', ('chopped',), {}),
                   'serve': ('served', ('cooked',), {})}
        fields = ['chopped', 'cooked', 'served', 'wet']

        def step(state, action):
            target, reqs, sets = effects[action]
            out = dict(state)
            if all(out[r] for r in reqs):
                out[target] = True
                out.update(sets)
            return out

        s = Synthesis()
        for action, (target, _r, _s) in effects.items():
            for j, omitted in enumerate([None] + [f for f in fields if f != target]):
                who = f'{action}-demo{j}'
                before = {f: f not in (omitted, target) for f in fields}
                before['temp'] = Q(120, 'C') if omitted != 'temp' else Q(80, 'C')
                after = step(dict(before), action)
                # Fixture: heat only actually fires at temp>=100 in episodes
                # where the temp field is present as observed below.
                s.teach_episode(action, {'slot': who},
                                {**{A(f, who): before[f] for f in fields},
                                 A('temp', who): before['temp']},
                                {**{A(f, who): after[f] for f in fields},
                                 A('temp', who): after.get('temp', before['temp'])}, 'fixture')
        status, order, _prov = s.plan_from_episodes(
            {'chopped': False, 'cooked': False, 'served': False, 'wet': True,
             'temp': Q(120, 'C')},
            {'served': True})
        self.assertEqual(status, 'SUPPORTED', order)
        self.assertEqual(order, ['chop', 'heat', 'serve'])
        # Explicit threshold evidence for ember execution (temp 80 vs 120),
        # taught after discovery so it does not contaminate plan models.
        for temp, cooked in [(80, False), (120, True)]:
            s.teach_episode('heat', {'slot': 'thermo'},
                            {A('chopped', 'thermo'): True, A('cooked', 'thermo'): False,
                             A('served', 'thermo'): False, A('wet', 'thermo'): True,
                             A('temp', 'thermo'): Q(temp, 'C')},
                            {A('chopped', 'thermo'): True, A('cooked', 'thermo'): cooked,
                             A('served', 'thermo'): False, A('wet', 'thermo'): True,
                             A('temp', 'thermo'): Q(temp, 'C')}, 'fixture')
        r = s.execute_plan(order, {'slot': 'leek'},
                           {A('chopped', 'leek'): False, A('cooked', 'leek'): False,
                            A('served', 'leek'): False, A('wet', 'leek'): True,
                            A('temp', 'leek'): Q(120, 'C')})
        self.assertEqual(r.status, 'executed')
        self.assertEqual(r.snapshot[A('served', 'leek')], True)
        # Numeric guard enforced at execution: at 80C each action executes
        # but heat does not fire, so the goal is not reached.
        r2 = s.execute_plan(order, {'slot': 'leek'},
                            {A('chopped', 'leek'): False, A('cooked', 'leek'): False,
                             A('served', 'leek'): False, A('wet', 'leek'): True,
                             A('temp', 'leek'): Q(80, 'C')})
        self.assertEqual(r2.status, 'executed')
        self.assertEqual(r2.snapshot[A('cooked', 'leek')], False)
        self.assertEqual(r2.snapshot[A('served', 'leek')], False)


if __name__ == '__main__':
    unittest.main()
