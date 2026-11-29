"""Evaluation must distinguish source support, consistency and verification."""
from pathlib import Path
import sys
import unittest

from cemm_grounded import Engine, Ref, atom

# Evaluation is deliberately outside the runtime package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'evaluation'))
try:
    from diagnose21 import check, source_reasoner
finally:
    sys.path.pop(0)


class EvaluationMeaning(unittest.TestCase):
    def test_replay_verified_global_conflict_is_not_positive_success(self):
        with Engine() as engine:
            engine.read('Water is not cold. Water is cold.')
            query = atom('state', subject=Ref('water', 'kind'), dimension='cold', value=True)
            answer = engine.ask_meaning(query)
            self.assertEqual(answer['status'], 'conflict')
            self.assertTrue(engine.verify(answer))
            result = check(engine, query, source_reasoner(engine, engine.records[-1]['id']))
            self.assertTrue(result['source_support'])
            self.assertTrue(result['sound_support'])
            self.assertFalse(result['complete_verified'])

    def test_source_proof_uses_same_signed_normalization_as_engine_query(self):
        with Engine() as engine:
            engine.read('A door is closed.')
            query = atom('state', subject=Ref('door', 'kind'), dimension='open', value=False)
            result = check(engine, query, source_reasoner(engine, engine.records[-1]['id']))
            self.assertEqual(result['status'], 'supported')
            self.assertTrue(result['source_support'])
            self.assertTrue(result['complete_verified'])


if __name__ == '__main__':
    unittest.main()
