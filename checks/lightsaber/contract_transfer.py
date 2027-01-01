"""Development fixtures for native end-to-end transfer and failure isolation."""
from itertools import permutations
from math import log
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cemm_lightsaber.algebra import Force
from cemm_lightsaber.facade import Reader
from cemm_lightsaber.learning import attribute, family_log_factor, posterior
from cemm_lightsaber.selfmodel import estimate

from .contract_frontier import surface
from .contract_learning import DATA, D1, D2, Q, ALT, FIRST, SECOND, PRIOR, SEED, ask, new


class Transfer(unittest.TestCase):
    def test_raw_probes(self):
        r = new()
        def probe(key):
            return r.ask(Q + '\n' + DATA[key])
        self.assertIsNone(probe('QUESTION').best)
        r.ingest(D1, root='a', family='f')
        self.assertEqual(probe('QUESTION').best, SECOND)
        self.assertIsNone(probe('OWNER_QUERY').best)
        r.ingest(ALT, root='b', family='g')
        self.assertIsNone(probe('OWNER_QUERY').best)
        r.correct('b', D2, new_root='c')
        p = probe('OWNER_QUERY')
        self.assertEqual(p.best, PRIOR)
        self.assertEqual(p.validation.active_roots, {'c'})
        r.retract('c')
        self.assertIsNone(probe('OWNER_QUERY').best)
        self.assertEqual(probe('QUESTION').best, SECOND)
        self.assertEqual(p.best, PRIOR)

    def test_untaught_unrelated_and_shuffled(self):
        r = new()
        r.ingest(DATA['IRRELEVANT'], root='u', family='g')
        self.assertFalse(ask(r, 'H').observation_roots)
        r.ingest(DATA['BACKWARDS'], root='v', family='f')
        self.assertEqual(ask(r, 'H').best, FIRST)
        self.assertIsNone(r.forecast(DATA['DIFFERENT'], 'H', DATA['KEY']).best)
        r.ingest(D2, root='w', family='h')
        self.assertEqual(ask(r, 'H').best, FIRST)
        r.retract('w')
        self.assertEqual(ask(r, 'H').best, FIRST)

    def test_no_transfer_from_negative_or_conditional_scope(self):
        r = new()
        for i, f in enumerate((Force(-1), Force(modality='hypothetical'), Force(quotation='q'))):
            r.ingest(D1, root=str(i), family=str(i), force=f)
            self.assertIsNone(ask(r, 'H').best)
            self.assertTrue(any(e.frame and e.frame.force == f for e in r.snapshot().terms.values()))

    def test_conflicting_noiseless_feedback_is_visible(self):
        r = new()
        r.ingest(D1, root='a', family='f')
        r.ingest(DATA['BACKWARDS'], root='b', family='g')
        p = ask(r, 'H')
        self.assertIsNone(p.best)
        self.assertEqual(p.validation.opposing_roots, {'a','b'})
        self.assertEqual(p.solution.inference.state_for(('program',)), 'infeasible')
        r.retract('b')
        self.assertEqual(ask(r, 'H').best, SECOND)

    def test_no_partial_credit_or_self_teaching(self):
        r = Reader(seed=SEED, budget=2)
        r.ingest(D1, root='a', family='f')
        self.assertFalse(r.learning_events())
        self.assertTrue(r.snapshot().missing)
        self.assertIsNone(ask(r,'H').best)
        r = new()
        r.ingest(D1, root='a', family='f')
        p = ask(r,'H')
        with self.assertRaises(ValueError):
            r.ingest(p, root='fake', family='g')
        with self.assertRaises(ValueError):
            attribute(r.snapshot(), next(iter(r.learning_events()[0].synthetic_ids)), p.request.block)
        self.assertEqual(ask(r,'H').observation_roots, {'a'})

    def test_prequential_credit_and_correction(self):
        r = new()
        for key, family in (('a','f'),('copy','f'),('b','g')):
            r.ingest(D1, root=key, family=family)
        self.assertEqual([r.trials_for(k) for k in ('a','copy','b')], [0,0,1])
        p = ask(r,'H')
        at = r.snapshot()
        model = r.self_model(p.request.owner, at=at, context=p)
        self.assertEqual(model.competence(p.request.path).trials, 1)
        event = attribute(at, 'b', p.request.block, excluded_sources=('a','copy'))
        self.assertFalse(event.prior_families)
        self.assertIsNone(event.score)
        self.assertFalse(set(event.credit_roots) & set(event.synthetic_ids))
        r.retract('a')
        r.retract('copy')
        self.assertEqual(r.trials_for('b'), 0)
        self.assertEqual(r.learning_events()[0].committed_prediction, DATA['D1'].split()[-4])
        with self.assertRaises(ValueError):
            r.self_model(p.request.owner, at=r.snapshot(), context=p)
        self.assertEqual(model, r.self_model(p.request.owner, at=at, context=p))

    def test_reordered_evidence_restart_and_repeated_replay(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'observations'
            r = Reader(seed=SEED, observation_noise=0, path=path)
            r.ingest(D2, root='b', family='g')
            r.ingest(D1, root='a', family='f')
            clean = new()
            clean.ingest(D1, root='a', family='f')
            clean.ingest(D2, root='b', family='g')
            for r in (r, Reader(seed=SEED, observation_noise=0, path=path),
                      Reader.replay(Reader.replay(r.journal()).journal())):
                self.assertEqual(r.semantic_snapshot(), clean.semantic_snapshot())
                self.assertEqual([ask(r,k).best for k in ('H','O')], [SECOND,PRIOR])

    def test_family_and_competence_arithmetic(self):
        pos = (('a',log(.75)),('b',log(.25)))
        neg = (('a',log(.25)),('b',log(.75)))
        f, g = ('f',pos,None), ('g',pos,None)
        for observations, target in (([f],.75),([f,f],.75),([f,g],.9),
                                     ([f,('f',neg,None)],.5)):
            post = posterior({str(k): v for k, v in enumerate(observations)}, ('a','b'))
            self.assertAlmostEqual(post.mass(('program',),('a',)), target, delta=1e-12)
        with self.assertRaises(ValueError):
            family_log_factor({'u':{'a':-float('inf'),'b':-float('inf')}})
        samples = [('one','f',1),('two','f',0),('three','g',1)]
        c = estimate(samples + samples)
        self.assertEqual((c.alpha,c.beta,c.mean,c.trials), (2.5,1.5,.625,3))
        self.assertEqual(estimate(samples[:2]).mean, .5)
        self.assertIsNone(estimate([]).mean)

    def test_missing_site_reopens_after_withdrawal(self):
        r = new()
        r.ingest(Q, root='pending', family='p')
        before = r.semantic_snapshot()
        r.ingest(D1, root='a', family='f')
        self.assertEqual(ask(r, 'H').best, SECOND)
        r.retract('a')
        self.assertEqual(r.semantic_snapshot(), before)
        self.assertIsNone(ask(r, 'H').best)


def all_orders():
    """Systematic intervention within one family. Never count these as new lessons."""
    vocab = {}
    def rename(x):
        return vocab.setdefault(x, 'u'+str(len(vocab)))
    seed = [(' '.join(map(rename, t.split())), (r,rename(k),rename(v))) for t,(r,k,v) in SEED]
    passed = 0
    for order in permutations(range(len(Q.splitlines()[-1].split()))):
        doc, second, ambig, fresh = [surface(t, order, rename) for t in (D1,D2,ALT,Q)]
        for noise in (0.,.1):
            r = Reader(seed=seed, observation_noise=noise)
            def predict(k):
                return r.forecast(fresh, k, rename(DATA['KEY']))
            r.ingest(doc, root='a', family='f')
            assert predict('H').best == rename(SECOND) and predict('O').best is None
            r.ingest(ambig, root='b', family='g')
            tie = predict('O')
            assert tie.score(rename(FIRST)) == tie.score(rename(PRIOR)) > 0
            r.correct('b', second, new_root='c')
            assert predict('O').best == rename(PRIOR)
            r.retract('c')
            assert predict('O').best is None and predict('H').best == rename(SECOND)
            passed += 1
    print(passed, "native order/noise combinations passed")


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError("assertions required")
    all_orders()
