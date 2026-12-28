import json
import unittest

from cemm_sapiens import Sapiens
from cemm_sapiens.frontier import FrontierConfig, compile_frontier, load_frontier_config


class FrontierConfigTests(unittest.TestCase):
    def test_round_trip_and_unknown_keys_ignored(self):
        cfg = FrontierConfig(max_plans=7, fallback_enabled=True,
                             fallback_min_score=0.3, prefer_structural_unknown=False)
        self.assertEqual(load_frontier_config(None), FrontierConfig())
        restored = FrontierConfig(**{k: v for k, v in cfg.to_dict().items()})
        self.assertEqual(restored, cfg)
        payload = {'config': {**cfg.to_dict(), 'unknown_key': 1}}
        path = __file__.rsplit('.', 1)[0] + '_tmp_config.json'
        with open(path, 'w', encoding='utf8') as fh:
            json.dump(payload, fh)
        try:
            self.assertEqual(load_frontier_config(path), cfg)
        finally:
            import os
            os.remove(path)

    def test_compiled_plans_respect_max_plans(self):
        m = Sapiens(frontier=True).read('Lena bought three baskets at the market.')
        plans = compile_frontier(m.current, 'What did Lena buy?',
                                 FrontierConfig(max_plans=3))
        self.assertLessEqual(len(plans), 3)


if __name__ == '__main__':
    unittest.main()
