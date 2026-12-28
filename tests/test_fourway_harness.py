import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'evaluation'))
import fourway


class FourWayTests(unittest.TestCase):
    def test_given_and_scene_score_high_on_dev(self):
        res = fourway.run_fourway(split='dev', limit=24)
        for mode in ('given', 'scene', 'question', 'both'):
            self.assertIn(mode, res['modes'])
        self.assertGreaterEqual(res['modes']['given']['rate'], 0.99)
        self.assertGreaterEqual(res['modes']['scene']['rate'], 0.90)

    def test_oracle_passage_and_oracle_query_wiring(self):
        case = fourway.cases('dev')[0]
        kernel, plan = fourway.given_kernel_and_plan(case)
        rows = kernel.solve(plan)
        self.assertTrue(any(
            str(r.value) == case['expected_label']
            or fourway._label_of(kernel, r.value) == case['expected_label']
            for r in rows))


if __name__ == '__main__':
    unittest.main()
