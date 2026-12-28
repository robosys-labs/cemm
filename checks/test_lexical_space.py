import unittest
from cemm_sapiens.lexical_space import LexicalSpace


class LexicalSpaceTests(unittest.TestCase):
    def test_synonym_contexts_and_contrastive_separation_custom_language(self):
        ls = LexicalSpace()
        ctx_a = 'mip tep sok luz ren dim'
        ctx_b = 'paf rok vis den zel bir'
        text = ' '.join(f'glorp {ctx_a}. flim {ctx_a}. plix {ctx_b}.' for _ in range(40))
        ls.learn('book:a', text)
        self.assertGreater(ls.similarity('glorp', 'flim'), 0.999)
        self.assertAlmostEqual(ls.similarity('glorp', 'plix'), 0.0, places=6)

    def test_retract_removes_only_its_own_contributions_exactly(self):
        ls = LexicalSpace()
        ctx_a = 'mip tep sok luz ren dim'
        base = f'glorp {ctx_a}. flim {ctx_a}.'
        ls.learn('book:1', base)
        s_before = ls.similarity('glorp', 'flim')
        ls.learn('book:2', 'glorp extra token.')
        self.assertTrue(ls.retract('book:2'))
        self.assertAlmostEqual(ls.similarity('glorp', 'flim'), s_before, places=12)
        self.assertFalse(ls.retract('book:2'))
        self.assertTrue(ls.retract('book:1'))
        self.assertEqual(ls.similarity('glorp', 'flim'), 0.0)
        self.assertNotIn('glorp', ls.counts)

    def test_export_load_round_trip(self):
        ls = LexicalSpace()
        ls.learn('s', 'glorp mip tep. flim mip tep.')
        data = ls.export()
        restored = LexicalSpace.load(data)
        self.assertAlmostEqual(restored.similarity('glorp', 'flim'), ls.similarity('glorp', 'flim'), places=12)
        self.assertTrue(restored.retract('s'))
        self.assertEqual(restored.similarity('glorp', 'flim'), 0.0)


if __name__ == '__main__':
    unittest.main()
