import unittest

from cemm_lightsaber.validation import validate, Validation
from cemm_lightsaber.facade import Reader
from .contract_learning import D1, D2, Q, SEED, DATA


class FacadeValidation(unittest.TestCase):
    def test_reject_cross_revision_and_circular_prediction(self):
        r = Reader(seed=SEED, observation_noise=.1)
        r.ingest(D1, root='a1', family='a')
        p = r.forecast(Q, relation='H', key=DATA['KEY'], hide_teaching_episodes=True)
        snapshot = r.snapshot()
        v = validate(snapshot, p.request, p.solution, p.binding)
        self.assertEqual(v.revision, snapshot.revision)
        self.assertEqual(v.answer_path, p.request.path)
        self.assertIn('a1', v.active_roots)
        self.assertTrue(v.obligations_with_witnesses)
        self.assertNotIn(p.id, v.active_roots)
        self.assertEqual(r.snapshot(), snapshot)
        r.ingest(D2, root='b1', family='b')
        with self.assertRaises(ValueError):
            validate(r.snapshot(), p.request, p.solution, p.binding)

    def test_exclude_family_and_descendants_from_credit(self):
        r = Reader(seed=SEED, observation_noise=.1)
        r.ingest(D1, root='a1', family='a')
        r.ingest(D2, root='b1', family='b')
        events = tuple(r.learning_events())
        self.assertTrue(events)
        for event in events:
            self.assertFalse(set(event.training_roots) & set(event.excluded_roots))
            self.assertNotIn(event.target_family, event.prior_families)
            self.assertNotIn(event.target_root, event.prediction_roots)
            self.assertFalse(set(event.prediction_roots) & set(event.target_descendants))
            self.assertFalse(set(event.credit_roots) & set(event.synthetic_ids))

    def test_ask_and_interpret_always_pin_validation(self):
        r = Reader(seed=SEED, observation_noise=.1)
        r.ingest(D1, root='a1', family='a')
        base = r.snapshot()
        results = []
        for method in (r.ask, r.interpret):
            for data in (Q, D1, DATA['QUESTION'], DATA['OWNER_QUERY'], DATA['UNSEEN']):
                with self.subTest(method=method.__name__, text=data):
                    result = method(data)
                    self.assertNotIsInstance(result, (str, bytes))
                    self.assertIsInstance(result.validation, Validation)
                    self.assertEqual(result.validation.revision, base.revision)
                    self.assertEqual(result.revision, base.revision)
                    self.assertEqual(result.validation, validate(
                        base, result.request, result.solution, result.binding))
                    results.append(result)
        self.assertEqual(r.snapshot(), base)
        r.ingest(D2, root='b1', family='b')
        self.assertNotEqual(base.revision, r.snapshot().revision)
        for result in results:
            self.assertEqual(result.validation.revision, base.revision)
        self.assertEqual(r.ask(DATA['QUESTION']).validation.revision,
                         r.snapshot().revision)

    def test_competence_is_a_read_only_view_of_eligible_trials(self):
        r = Reader(seed=SEED, observation_noise=.1)
        r.ingest(D1, root='a1', family='a')
        before = r.snapshot()
        result = r.forecast(Q, relation='O', key=DATA['KEY'],
                            hide_teaching_episodes=True)
        projection = r.self_model(result.request.owner, at=before, context=result)
        self.assertIn(result.request.path, projection.unknowns)
        self.assertEqual(projection.revision, before.revision)
        self.assertEqual(projection.competence(result.request.path).trials, 0)
        self.assertEqual(before, r.snapshot())
