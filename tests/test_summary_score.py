import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'evaluation'))
from summary_score import content_unit_scores


UNITS = [
    {'id': 'u1', 'salient': True, 'anchors': ['red cup on table'], 'threshold': 0.6},
    {'id': 'u2', 'salient': True, 'anchors': ['dog slept outside'], 'threshold': 0.6},
    {'id': 'u3', 'salient': False, 'anchors': ['blue door hinges'], 'threshold': 0.6},
]


class SummaryScoreTests(unittest.TestCase):
    def test_partial_salient_precision_recall(self):
        r = content_unit_scores('red cup on table', UNITS, 10, cap_ratio=1.0)
        self.assertAlmostEqual(r['precision'], 1.0, places=6)
        self.assertAlmostEqual(r['recall'], 0.5, places=6)
        self.assertAlmostEqual(r['f1'], 2.0 / 3.0, places=4)
        self.assertTrue(r['within_cap'])

    def test_non_salient_inclusion_lowers_precision(self):
        r = content_unit_scores('red cup on table blue door hinges', UNITS, 20, cap_ratio=1.0)
        self.assertAlmostEqual(r['precision'], 0.5, places=6)
        self.assertAlmostEqual(r['recall'], 0.5, places=6)
        self.assertAlmostEqual(r['f1'], 0.5, places=6)

    def test_compression_cap_violation_scores_zero(self):
        r = content_unit_scores('red cup on table dog slept outside blue door hinges', UNITS, 10, cap_ratio=0.5)
        self.assertEqual(r['f1'], 0.0)
        self.assertFalse(r['within_cap'])


if __name__ == '__main__':
    unittest.main()
