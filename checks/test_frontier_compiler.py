import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))

from cemm_sapiens import Sapiens
from cemm_sapiens.frontier import compile_frontier
from model_guard import forbid_u5_weights


class FrontierCompilerTests(unittest.TestCase):
    def test_compile_emits_soft_role_and_operator_terms_with_polarity(self):
        m = Sapiens(frontier=True).read('Lena bought three baskets at the market.')
        fplans = compile_frontier(m.current, 'What did Lena buy?')
        self.assertTrue(fplans)
        self.assertTrue(any(
            ('polarity', '?ev', 1) in fp.plan.constraints for fp in fplans))
        for fp in fplans:
            self.assertTrue(all(t[0] == 'soft' for t in fp.plan.soft))
            self.assertTrue(all(t[0] != 'soft' for t in fp.plan.constraints))

    def test_comprehend_resolves_direct_role_and_blocks_unseen_proper(self):
        text = ('Lena bought three baskets at the market. '
                'Omar sold his old bicycle near the river.')
        m = Sapiens(frontier=True).read(text)
        with forbid_u5_weights():
            d = m.comprehend('What did Lena buy?')
            self.assertIsNotNone(d.value)
            self.assertIn('basket', str(d.value).lower())
            d2 = m.comprehend('What did Zoran buy?')
            self.assertNotEqual(d2.status, 'supported')

    def test_comprehend_renders_quantified_item_with_amount(self):
        m = Sapiens(frontier=True).read('The money will buy at least three hundred eggs.')
        with forbid_u5_weights():
            d = m.comprehend('What will the money buy?')
            self.assertIsNotNone(d.value)
            self.assertIn('three hundred', str(d.value).lower())
            self.assertIn('egg', str(d.value).lower())


if __name__ == '__main__':
    unittest.main()
