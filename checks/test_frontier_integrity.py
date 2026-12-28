import unittest
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))

from cemm_sapiens import Sapiens
import comprehension_manifest as cm


class FrontierIntegrityTests(unittest.TestCase):
    def test_mc160_all_stories_ingest_without_exception(self):
        stories = cm.materialize_mc160()
        failures = []
        for st in stories:
            try:
                m = Sapiens().read(st['story'])
                self.assertTrue(m.current.claims, st['id'])
            except Exception as e:
                failures.append((st['id'], f'{type(e).__name__}: {e}'))
        self.assertEqual(failures, [], failures)

    def test_squad_dev_unique_passages_ingest_without_exception(self):
        seen = set()
        failures = []
        for _, ctx, _qa in cm.materialize_squad('squad_dev'):
            if ctx in seen:
                continue
            seen.add(ctx)
            try:
                Sapiens().read(ctx)
            except Exception as e:
                failures.append((ctx[:60], f'{type(e).__name__}: {e}'))
        self.assertEqual(failures, [], failures[:5])

    def test_display_joins_list_valued_labels_defensively(self):
        m = Sapiens().read('Lena carried the red cup to the porch.')
        v = m.current
        eid, = v.resolve('cup', False)
        v.labels[eid] = ['red', 'cup']
        self.assertEqual(v.display(eid), 'red cup')


if __name__ == '__main__':
    unittest.main()
