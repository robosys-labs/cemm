import json
from pathlib import Path
import unittest

from cemm_lightsaber.facade import Reader

DATA = json.loads(Path(__file__).with_name("episodes.json").read_text(encoding="utf-8"))
SEED = tuple((s, tuple(x)) for s, x in DATA["SEED"])
D1, D2, Q, ALT = (DATA[k] for k in ("D1", "D2", "Q", "ALT"))
FIRST, SECOND, PRIOR = DATA["NAMES"]


def new():
    return Reader(seed=SEED, observation_noise=0)


def ask(reader, relation):
    return reader.forecast(Q, relation=relation, key=DATA['KEY'], hide_teaching_episodes=True)


class Learning(unittest.TestCase):
    def test_one_then_two_and_withdraw(self):
        r = new()
        self.assertFalse(ask(r, 'H').observation_roots)
        r.ingest(D1, root='one', family='a')
        self.assertEqual(ask(r, 'H').best, SECOND)
        self.assertFalse(ask(r, 'O').observation_roots)
        r.ingest(D2, root='two', family='b')
        self.assertEqual(ask(r, 'O').best, PRIOR)
        r.retract('two')
        self.assertEqual(ask(r, 'H').best, SECOND)
        self.assertFalse(ask(r, 'O').observation_roots)
        clean = new()
        clean.ingest(D1, root='one', family='a')
        self.assertEqual(r.semantic_snapshot(), clean.semantic_snapshot())
        self.assertEqual(Reader.replay(r.journal()).semantic_snapshot(), clean.semantic_snapshot())

    def test_tie_correction_and_stale_retry(self):
        r = new()
        r.ingest(D1, root='one', family='a')
        r.ingest(ALT, root='two', family='b')
        a = ask(r, 'O')
        self.assertEqual(a.score(FIRST), a.score(PRIOR))
        self.assertGreater(a.score(FIRST), 0)
        r.correct('two', D2, new_root='revision')
        self.assertEqual(ask(r, 'O').best, PRIOR)
        before = r.semantic_snapshot()
        r.ingest(ALT, root='two', family='b')
        self.assertEqual(r.semantic_snapshot(), before)
        r.correct('revision', DATA['REVERSED'], new_root='next')
        self.assertEqual(ask(r, 'O').best, SECOND)
        self.assertEqual(ask(r, 'H').best, SECOND)

    def test_no_self_teaching(self):
        r = new()
        r.ingest(D1, root='one', family='a')
        before = r.semantic_snapshot()
        for _ in range(100):
            r.ingest(D1, root='one', family='a')
            ask(r, 'H')
        self.assertEqual(before, r.semantic_snapshot())
        self.assertEqual(ask(r, 'H').families, frozenset({'a'}))
        self.assertEqual(ask(r, 'H').observation_roots, frozenset({'one'}))
        self.assertEqual(r.trials_for('one'), 0)

    def test_one_origin_over_time(self):
        r = Reader(seed=SEED, observation_noise=.1)
        r.ingest(D1, root='one', family='a', time=1)
        prior = ask(r, 'H').score(SECOND)
        r.ingest(D1, root='repeat', family='a', time=1000)
        self.assertEqual(ask(r, 'H').families, frozenset({'a'}))
        self.assertAlmostEqual(prior, ask(r, 'H').score(SECOND), delta=1e-12)
