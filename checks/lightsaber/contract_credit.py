"""Plan 1B. Exercise the same family reducer used by attribution."""
import math
import unittest

from cemm_lightsaber.learning import family_log_factor


class Credit(unittest.TestCase):
    def test_constant_likelihood_cannot_dilute_a_contrast(self):
        informative = {'a': math.log(.75), 'b': math.log(.25)}
        neutral = {'a': math.log(.4), 'b': math.log(.4)}
        alone = family_log_factor({'site': informative})
        combined = family_log_factor({'site': informative, 'other': neutral})
        self.assertEqual(combined, alone)
        self.assertAlmostEqual(combined['a'] - combined['b'], math.log(3), delta=1e-12)

    def test_indistinguishable_predictions_preserve_nonuniform_odds(self):
        for n in (1, 100):
            rows = {i: {'a': math.log(.6), 'b': math.log(.6)} for i in range(n)}
            factor = family_log_factor(rows)
            self.assertEqual(factor, {'a': 0., 'b': 0.})
            self.assertAlmostEqual(7 * math.exp(factor['a'] - factor['b']), 7,
                                   delta=1e-12)

    def test_two_equal_likelihoods_in_informative_block(self):
        # The third candidate makes the row informative for this whole block.
        f = family_log_factor({'x': {'a': math.log(.3), 'b': math.log(.3),
                                     'c': math.log(.1)}})
        self.assertEqual(f['a'], f['b'])
        self.assertAlmostEqual(f['a'] - f['c'], math.log(3), delta=1e-12)
