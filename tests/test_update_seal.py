import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import update_seal


class UpdateSealTests(TestCase):
    def test_updates_manifest_and_adds_new_python_files(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'cemm_sapiens').mkdir()
            (root / 'cemm_sapiens' / 'a.py').write_text('x = 1\n', encoding='utf8')
            (root / 'cemm_sapiens' / 'b.py').write_text('y = 2\n', encoding='utf8')
            (root / 'other.txt').write_text('old', encoding='utf8')
            (root / 'CONTENTS.sha256').write_text(
                '0000  other.txt\n', encoding='utf8')
            (root / 'a22_langgen_source.seal.json').write_text(
                json.dumps({'aggregate_sha256': 'old', 'note': 'old'}),
                encoding='utf8')
            result = update_seal.update(root, 'milestone note')
            seal = json.loads(
                (root / 'a22_langgen_source.seal.json').read_text(encoding='utf8'))
            self.assertEqual(seal['note'], 'milestone note')
            self.assertEqual(seal['file_count'], 2)
            self.assertNotEqual(seal['aggregate_sha256'], 'old')
            manifest = (root / 'CONTENTS.sha256').read_text(encoding='utf8')
            self.assertIn('cemm_sapiens/a.py', manifest)
            self.assertIn('cemm_sapiens/b.py', manifest)
            expected_other = hashlib.sha256(b'old').hexdigest()
            self.assertIn(expected_other + '  other.txt', manifest)
            self.assertEqual(result['file_count'], 2)

    def test_cli_reads_note_file_with_apostrophes(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'cemm_sapiens').mkdir()
            (root / 'cemm_sapiens' / 'a.py').write_text('x = 1\n', encoding='utf8')
            (root / 'CONTENTS.sha256').write_text('', encoding='utf8')
            note = root / 'note.txt'
            note.write_text("it's ok\n", encoding='utf8')
            rc = update_seal.main(['--root', str(root), '--note-file', str(note)])
            self.assertEqual(rc, 0)
            seal = json.loads(
                (root / 'a22_langgen_source.seal.json').read_text(encoding='utf8'))
            self.assertEqual(seal['note'], "it's ok")


if __name__ == '__main__':
    import unittest
    unittest.main()
