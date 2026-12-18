"""Temporal and causal invariants checked against a separate ownership oracle.

Run from U2 with python -m unittest -v test_sequences. The fixtures use integer
hours in the event model and sample the machine's own recording clock. No query
depends on the system clock, generated strings or the implementation's indexes.
"""
import itertools
import random
import unittest

from engine import Machine


PEOPLE = ('obi', 'ada', 'ivo')
OBJECTS = ('ball', 'car', 'house')
TRUSTED = {'supported', 'projected'}


def scene(aliases=None):
    m = Machine()
    ids = aliases if aliases is not None else {k: k for k in PEOPLE + OBJECTS}
    for key in PEOPLE + OBJECTS:
        m.entity(ids[key], str(ids[key]).title(), 'person' if key in PEOPLE else 'object')
    return m


def observe(m, t, obj='ball', asof=None, axis='owner'):
    stamp = m.clock if asof is None else asof
    return m.view(at=t, asof=stamp).ask(obj, axis)


def replay_owner(initial, transfers, query_at):
    """Reference model for complete, persistent, verified exclusive ownership.

    Preconditions are read from one pre-state per distinct hour. This model
    deliberately has no event IDs, dependency edges, clause or inference code.
    """
    result = dict(initial)
    for t, rows in itertools.groupby(sorted(transfers), key=lambda row: row[0]):
        if t > query_at:
            break
        writes = {}
        for _, who, what, target in rows:
            if result.get(what) == who:
                writes.setdefault(what, set()).add(target)
        for obj, targets in writes.items():
            if len(targets) == 1:
                result[obj] = next(iter(targets))
    return result


class SequenceTests(unittest.TestCase):
    def assert_owner(self, m, t, owner, obj='ball', asof=None):
        a = observe(m, t, obj, asof)
        self.assertIn(a.status, TRUSTED, (t, obj, asof, a))
        self.assertEqual(a.value, owner, (t, obj, asof, a))

    def assert_unsettled(self, m, t, obj='ball', asof=None):
        a = observe(m, t, obj, asof)
        self.assertNotIn(a.status, TRUSTED, (t, obj, asof, a))
        self.assertIsNone(a.value, (t, obj, asof, a))

    def test_late_guard_expiry_and_historical_withdrawal(self):
        m = scene()
        m.fact('ball', 'owner', 'obi', at=0, until=4)
        m.give('obi', 'ball', 'ada', at=3, guard=['ball', 'paid', 'yes'])
        pending = m.clock
        self.assert_owner(m, 3, 'obi')
        self.assert_unsettled(m, 4)
        # The guard is learned *after* the transfer but was true at its hour.
        receipt = m.fact('ball', 'paid', 'yes', at=2, until=4)
        licensed = m.clock
        self.assertLess(pending, licensed)
        self.assert_owner(m, 2, 'obi')
        self.assert_owner(m, 3, 'ada')
        self.assert_owner(m, 14, 'ada')
        m = Machine.load(m.dump())
        m.withdraw(receipt)
        self.assertGreater(m.clock, licensed)
        for machine in (m, Machine.load(m.dump())):
            self.assert_unsettled(machine, 14, asof=pending)
            self.assert_owner(machine, 14, 'ada', asof=licensed)
            self.assert_owner(machine, 3, 'obi')
            self.assert_unsettled(machine, 14)

    def test_expiry_is_exclusive_at_event_time(self):
        for event_hour in (3, 4, 5):
            with self.subTest(event_hour=event_hour):
                m = scene()
                m.fact('ball', 'owner', 'obi', at=1, until=4)
                m.give('obi', 'ball', 'ada', at=event_hour)
                if event_hour == 3:
                    self.assert_owner(m, 8, 'ada')
                else:
                    self.assert_unsettled(m, 8)

    def test_missing_claimed_or_future_premise_does_not_execute(self):
        m = scene()
        m.give('obi', 'ball', 'ada', at=3)
        self.assert_unsettled(m, 3)
        m.fact('ball', 'owner', 'obi', at=1, source='X', verified=False, origin='clipping')
        self.assert_unsettled(m, 3)
        m.fact('ball', 'owner', 'obi', at=4)
        self.assert_unsettled(m, 3)
        self.assert_owner(m, 5, 'obi')

    def test_guard_cannot_borrow_truth_from_a_later_hour_or_another_object(self):
        m = scene()
        m.fact('ball', 'owner', 'obi', at=0)
        m.give('obi', 'ball', 'ada', at=3, guard=['ball', 'paid', 'yes'])
        m.fact('car', 'paid', 'yes', at=1)
        m.fact('ball', 'paid', 'yes', at=4)
        m.fact('ball', 'paid', 'yes', at=2, source='X', verified=False, origin='receipt')
        self.assert_owner(m, 8, 'obi')
        m.fact('ball', 'paid', 'yes', at=1, positive=False)
        self.assert_owner(m, 8, 'obi')

    def test_competing_writes_local_disjoint_writes_commute(self):
        # Overlapping writes must not invalidate unrelated state or transfers.
        actions = [('obi', 'ball', 'ada'), ('obi', 'ball', 'ivo'),
                   ('obi', 'car', 'ada'), ('obi', 'house', 'ivo')]
        for orders in itertools.permutations(actions):
            with self.subTest(orders=orders):
                m = scene()
                for o in OBJECTS:
                    m.fact(o, 'owner', 'obi', at=0)
                m.fact('obi', 'height', '180 cm', at=0)
                for a in orders:
                    m.give(*a, at=1)
                self.assert_owner(m, 1, 'obi')
                self.assert_owner(m, 1, 'ada', 'car')
                self.assert_owner(m, 1, 'ivo', 'house')
                self.assertEqual(observe(m, 1, 'obi', axis='height').value, '180 cm')

    def test_withdrawing_one_competitor_unlocks_exactly_its_branch(self):
        m = scene()
        m.fact('ball', 'owner', 'obi', at=0)
        m.give('obi', 'ball', 'ada', at=1)
        conflict = m.give('obi', 'ball', 'ivo', at=1)
        m.give('ada', 'ball', 'ivo', at=2)
        blocked = m.clock
        self.assert_owner(m, 2, 'obi')
        m.withdraw(conflict)
        self.assert_owner(m, 1, 'ada')
        self.assert_owner(m, 2, 'ivo')
        self.assert_owner(m, 2, 'obi', asof=blocked)

    def test_same_hour_does_not_supply_its_own_precondition(self):
        for order in (False, True):
            m = scene()
            m.fact('ball', 'owner', 'obi', at=0)
            rows = [('obi', 'ball', 'ada'), ('ada', 'ball', 'ivo')]
            for args in rows[::-1] if order else rows:
                m.give(*args, at=1)
            self.assert_owner(m, 2, 'ada')

    def test_identity_renaming_and_restart_preserve_the_graph(self):
        rng = random.Random(147)
        for step in range(12):
            ids = dict(zip(PEOPLE + OBJECTS, [f'node{z}' for z in rng.sample(range(10000), 6)]))
            m = scene(ids)
            for o in OBJECTS:
                m.fact(ids[o], 'owner', ids['obi'], at=0)
            m.give(ids['obi'], ids['car'], ids['ada'], at=2)
            m.give(ids['ada'], ids['car'], ids['ivo'], at=3)
            m = Machine.load(m.dump())
            with self.subTest(step=step):
                for obj, who in [('ball', 'obi'), ('house', 'obi'), ('car', 'ivo')]:
                    self.assert_owner(m, 5, ids[who], ids[obj])

    def test_seeded_out_of_order_cascades_against_oracle(self):
        # Independently synthesize 12 histories of 18 grants each, shuffled in
        # recorded order. Every deletion may disable or enable later transfers.
        for seed in range(12):
            rng = random.Random(8100 + seed)
            m = scene()
            initial = {o: rng.choice(PEOPLE) for o in OBJECTS}
            for o, who in initial.items():
                m.fact(o, 'owner', who, at=0)
            provisional = dict(initial)
            rows = []
            for hour in range(1, 7):
                for obj in OBJECTS:
                    actor = provisional[obj] if rng.random() < .75 else rng.choice(PEOPLE)
                    target = rng.choice([p for p in PEOPLE if p != actor])
                    rows.append((hour, actor, obj, target))
                    if actor == provisional[obj]:
                        provisional[obj] = target
            rng.shuffle(rows)
            live = {}
            samples = [(m.clock, [])]
            for hour, actor, obj, target in rows:
                rid = m.give(actor, obj, target, at=hour)
                self.assertNotIn(rid, live)
                live[rid] = (hour, actor, obj, target)
                if len(live) in (6, 12, 18):
                    samples.append((m.clock, list(live.values())))
            for rid in rng.sample(list(live), 4):
                m.withdraw(rid)
                del live[rid]
                samples.append((m.clock, list(live.values())))
            m = Machine.load(m.dump())
            before = m.dump()
            for stamp, events in samples:
                for hour in range(8):
                    expected = replay_owner(initial, events, hour)
                    for obj in OBJECTS:
                        with self.subTest(seed=seed, stamp=stamp, hour=hour, obj=obj):
                            self.assert_owner(m, hour, expected[obj], obj, stamp)
            self.assertEqual(before, m.dump(), 'queries must not alter the persisted journal')


if __name__ == '__main__':
    unittest.main()
