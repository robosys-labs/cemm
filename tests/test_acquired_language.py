from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cemm_sapiens import Sapiens
from evaluation.gutenberg_child import run as gutenberg


class AcquiredLanguageTests(unittest.TestCase):
    def test_academic_lesson_drives_live_reader_and_retracts(self):
        child=Sapiens()
        child.teach_comprehension({'revision':1,'forms':{'glimpsed':'saw'}},source='teacher')
        child.read('Nia glimpsed the kite.',source='story')
        answer=child.decide('Who saw the kite?')
        self.assertEqual((answer.status,answer.value),('supported','Nia'))
        self.assertIn('teacher',answer.evidence)
        self.assertTrue(child.verify('Who saw the kite?',answer))
        child.retract('teacher')
        self.assertEqual(child.decide('Who saw the kite?').status,'unknown')
        self.assertEqual(child.current.claims[0].op,'glimpse')

    def test_language_memory_survives_checkpoint(self):
        child=Sapiens().teach_comprehension(
            {'revision':1,'forms':{'glimpsed':'saw'}},source='teacher')
        child.read('Nia glimpsed the kite.',source='story')
        with TemporaryDirectory() as folder:
            path=Path(folder)/'practice.json'
            child.save(path)
            restored=Sapiens.load(path)
        self.assertEqual(restored.language.fingerprint,child.language.fingerprint)
        self.assertEqual(restored.decide('Who saw the kite?').value,'Nia')

    def test_interpretation_feedback_is_retractable(self):
        child=Sapiens()
        text='The old man saw the boy running.'
        before=child.language.statements(text)[0].claims[0]['op']
        self.assertEqual(before,'run')
        child.teach_interpretation(text,'see',source='demonstration')
        after=child.language.statements(text)[0].claims[0]['op']
        self.assertEqual(after,'see')
        child.retract('demonstration')
        self.assertEqual(child.language.statements(text)[0].claims[0]['op'],before)

    def test_external_gutenberg_child_prose(self):
        result=gutenberg()
        self.assertEqual(result['summary']['acceptable'],10)
        self.assertEqual(result['summary']['total'],10)
        self.assertGreaterEqual(result['summary']['exact'],6)
        self.assertFalse(result['blocked'])
        self.assertTrue(all(row['decision']['status'] in
                            ('supported','hypothesis','unresolved')
                            for row in result['results']))


if __name__=='__main__':unittest.main()
