import json
import unittest
from cemm_sapiens import Sapiens, Epistemic
from cemm_sapiens.nucleus import QueryPlan


class LexicalOperatorPriorTests(unittest.TestCase):
    def test_lexical_priors_match_paraphrased_operator_via_kernel_sense_factors(self):
        text = ' '.join(
            'glorp mip tep sok luz ren dim. flim mip tep sok luz ren dim.' for _ in range(30))
        s = Sapiens(frontier=True)
        s.language.lexical_space.learn('exp:contexts', text)
        priors = s.language.lexical_operator_priors(
            ('glorp',), candidate_ops=('flim', 'carry', 'sell'))
        d = dict(priors['glorp'])
        self.assertIn('flim', d)
        self.assertGreater(d['flim'], 0.3)

        k = s.current.k
        a = k.new_entity('pilo')
        b = k.new_entity('mora')
        k.add_event('flim', {'actor': a, 'item': b}, phase='actual',
                    epistemic=Epistemic.REPORTED, execute=False, identity='ex1')
        k.lexicon['flim'] = tuple(priors['glorp'])
        plan = QueryPlan(('?answer',), (('phase', '?ev', '?ph'),
                                        ('frame', '?ev', 'glorp'),
                                        ('frame_role', '?ev', 'item', '?answer')))
        rows = k.solve(plan)
        vals = {r.value for r in rows}
        self.assertIn(b, vals)

    def test_export_load_preserves_lexical_space_and_retract_updates(self):
        s = Sapiens(frontier=True)
        s.language.lexical_space.learn('s1', 'glorp mip tep. flim mip tep.')
        before = s.language.lexical_space.similarity('glorp', 'flim')
        exported = s.language.export(include_lexical=True)
        from cemm_sapiens.acquired import AcquiredLanguageMemory
        restored = AcquiredLanguageMemory.load(json.loads(json.dumps(exported)))
        self.assertAlmostEqual(restored.lexical_space.similarity('glorp', 'flim'), before, places=12)
        self.assertTrue(restored.lexical_space.retract('s1'))
        self.assertEqual(restored.lexical_space.similarity('glorp', 'flim'), 0.0)

    def test_learn_text_is_idempotent_per_record_and_retracts(self):
        s = Sapiens()
        self.assertTrue(s.language.learn_text('rX', 'Lena bought the basket.'))
        once = dict(s.language.lexical_space.counts.get('buy', {}))
        self.assertTrue(s.language.learn_text('rX', 'Lena bought the basket.'))
        self.assertEqual(s.language.lexical_space.counts.get('buy', {}), once)
        self.assertTrue(s.language.lexical_space.retract('rX'))
        self.assertEqual(s.language.lexical_space.similarity('buy', 'buy'), 0.0)


if __name__ == '__main__':
    unittest.main()
