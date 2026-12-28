import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))

from cemm_sapiens import Sapiens
from model_guard import forbid_u5_weights


class NativeProvenanceTests(unittest.TestCase):
    def test_decide_and_estimate_never_touch_u5_model(self):
        m = Sapiens().read(
            'Lena placed the red lantern on the porch. Milo carried the basket to the garden.')
        with forbid_u5_weights():
            d = m.decide('Where is the red lantern?')
            self.assertIn(d.status, ('supported', 'hypothesis', 'unresolved', 'unknown', 'disputed'))
            _ = d.estimate
            rsn = d.reasoning
            if rsn is not None and rsn.distribution:
                origins = {o.origin for o in rsn.distribution.options}
                self.assertTrue(origins <= {'binding', 'execution'}, origins)
            self.assertFalse([p for p in (rsn.projections if rsn else ())])

    def test_explicit_retrieve_still_available_outside_native_reasoning(self):
        m = Sapiens().read('Lena placed the red lantern on the porch.')
        r = m.retrieve('Where is the red lantern?')
        self.assertIsNotNone(r)


if __name__ == '__main__':
    unittest.main()
