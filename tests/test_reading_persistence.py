"""Reading sources persist as evidence, never as interpreted world facts."""
import tempfile
import unittest
from pathlib import Path

from cemm_grounded import Engine
from cemm_grounded.world import Gap


class ReadingPersistence(unittest.TestCase):
    def test_source_revision_reopen_and_no_world_admission(self):
        with tempfile.TemporaryDirectory() as directory:
            db=Path(directory)/'episode.sqlite'
            with Engine(db,diagnostics=False) as e:
                e.save_reading_source('manual','A norvel is blue.',expected_revision=0)
                self.assertFalse(e.w.entities)
                self.assertFalse(e.w.history)
                self.assertFalse(e.w.events)
                self.assertFalse(e.records)
                head=e.seq
                e.save_reading_source('manual','A norvel is blue.',expected_revision=1)
                self.assertEqual(e.seq,head)
                e.save_reading_source('manual','A norvel is gray.',expected_revision=1)
                with self.assertRaisesRegex(Gap,'stale_reading_source'):
                    e.save_reading_source('manual','A norvel is warm.',expected_revision=1)
            with Engine(db,diagnostics=False) as e:
                self.assertEqual(e.reading_sources['manual'],{'text':'A norvel is gray.','revision':2})
                self.assertFalse(e.w.entities)
                self.assertFalse(e.records)
                e.save_reading_source('manual','',expected_revision=2)
            with Engine(db,diagnostics=False) as e:
                self.assertEqual(e.reading_sources['manual'],{'text':'','revision':3})

    def test_independent_streams_and_stale_writer(self):
        with tempfile.TemporaryDirectory() as directory:
            db=Path(directory)/'episode.sqlite'
            with Engine(db,diagnostics=False) as a, Engine(db,diagnostics=False) as b:
                a.save_reading_source('one','A box is blue.')
                with self.assertRaisesRegex(Gap,'stale_session_reopen'):
                    b.save_reading_source('two','A box is gray.')
                a.save_reading_source('two','A child is warm.')
                a.save_reading_source('one','',expected_revision=1)
                self.assertEqual(a.reading_sources['two']['text'],'A child is warm.')
