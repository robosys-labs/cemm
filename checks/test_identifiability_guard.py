import unittest
from cemm_sapiens import Sapiens
from cemm_sapiens.identifiability import (
    role_signatures, role_signatures_identifiable)


class IdentifiabilityTests(unittest.TestCase):
    def test_distinct_signatures_identifiable(self):
        eps = [
            {'actor': 'a1', 'item': 'x1', 'to': 'c1'},
            {'actor': 'a2', 'item': 'x2', 'to': 'c1'},
            {'actor': 'a1', 'item': 'x2', 'to': 'c2'},
            {'actor': 'a2', 'item': 'x1', 'to': 'c2'},
        ]
        self.assertTrue(role_signatures_identifiable(eps))
        self.assertEqual(role_signatures(eps)['actor'], frozenset({'a1', 'a2'}))

    def test_identical_signatures_not_identifiable(self):
        eps = [
            {'actor': 'a', 'item': 'b'},
            {'actor': 'b', 'item': 'a'},
            {'actor': 'a', 'item': 'b'},
            {'actor': 'b', 'item': 'a'},
        ]
        self.assertFalse(role_signatures_identifiable(eps))

    def test_below_support_floor_not_identifiable(self):
        eps = [
            {'actor': 'a1', 'item': 'x1'},
            {'actor': 'a2', 'item': 'x2'},
            {'actor': 'a3', 'item': 'x3'},
        ]
        self.assertFalse(role_signatures_identifiable(eps))

    def test_construction_transfer_demoted_when_signatures_indistinguishable(self):
        lang = Sapiens().language

        def row(src, actor, item, to):
            return {'source': src, 'records': [src],
                    'text': f'{actor} carried {item} to {to}.',
                    'claims': [{'op': 'carry', 'actor': actor, 'item': item, 'to': to}],
                    'anchors': {actor: actor, item: item, to: to},
                    'certified': True, 'key': 'k1'}

        lang.construction_observations = {
            f'o{i}': row(f's{i}', a, b, 'leo')
            for i, (a, b) in enumerate([('nia', 'basket'), ('basket', 'nia'),
                                        ('nia', 'basket'), ('basket', 'nia')])
        }
        lang._rebuild_constructions()
        self.assertNotIn('k1', lang.transfer_keys)

        lang.construction_observations = {
            f'o{i}': row(f's{i}', a, b, t)
            for i, (a, b, t) in enumerate([
                ('nia', 'basket', 'leo'), ('mia', 'parcel', 'ben'),
                ('nia', 'parcel', 'ben'), ('mia', 'basket', 'leo')])
        }
        lang._rebuild_constructions()
        self.assertIn('k1', lang.transfer_keys)


if __name__ == '__main__':
    unittest.main()
