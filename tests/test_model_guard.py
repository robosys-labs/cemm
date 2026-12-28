from pathlib import Path
from unittest import TestCase
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))

import frontier_eval as fe
from model_guard import forbid_u5_weights


class ModelGuardTests(TestCase):
    def test_guard_blocks_span_evidence_and_joint_load(self):
        import numpy as np
        from cemm_sapiens import proposals
        with forbid_u5_weights():
            with self.assertRaises(AssertionError):
                proposals.span_evidence(None, 'what?')
            with self.assertRaises(AssertionError):
                np.load(Path('proposals') / 'joint.npz')
        self.assertTrue(callable(proposals.span_evidence))

    def test_holdout_refuses_without_unlock_flag(self):
        with self.assertRaises(SystemExit):
            fe.check_suite_allowed('holdout', unlock=False)
        fe.check_suite_allowed('holdout', unlock=True)
        fe.check_suite_allowed('dev', unlock=False)


if __name__ == '__main__':
    import unittest
    unittest.main()
