"""Continuous associative memory: content addressing, cue recall,
spreading activation, graceful local failure, consolidation, and the
journal/checkpoint integration built on top of it.
"""
import os
import tempfile
import unittest
from pathlib import Path

from cemm_sapiens import Sapiens
from cemm_sapiens.journal import Journal, Record, canonical, digest
from cemm_sapiens.memory_log import MemoryLog, content_address


class AssociativeMemory(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / 'memory.log'

    def tearDown(self):
        self.dir.cleanup()

    def test_content_addressed_roundtrip_and_dedupe(self):
        with MemoryLog(self.path) as log:
            a = log.remember({'kind': 'note', 'text': 'the budget is approved'})
            again = log.remember({'kind': 'note', 'text': 'the budget is approved'})
            self.assertEqual(a, again)
            self.assertEqual(len(log), 1)
            self.assertEqual(log.get(a)['text'], 'the budget is approved')
        with MemoryLog(self.path) as reopened:
            self.assertEqual(reopened.get(a)['kind'], 'note')

    def test_cue_recall_by_partial_tokens(self):
        with MemoryLog(self.path) as log:
            log.remember({'kind': 'mail', 'text': 'Priya sent the budget update'})
            log.remember({'kind': 'mail', 'text': 'Marcus confirmed the contract'})
            hits = log.cue('budget')
            self.assertEqual(len(hits), 1)
            self.assertIn('Priya', hits[0]['text'])
            self.assertEqual(log.cue('nonexistent-token'), ())

    def test_links_spreading_and_retrieve_missing(self):
        with MemoryLog(self.path) as log:
            doc = log.remember({'kind': 'doc', 'text': 'budget approved'})
            person = log.remember({'kind': 'person', 'name': 'Priya'})
            log.link(person, 'authored', doc)
            log.link(doc, 'mentions', '0' * 64)  # dangling target: tolerated
            reached = log.spread([person], depth=1)
            self.assertIn(doc, reached)
            bundle = log.retrieve(person)
            self.assertEqual(bundle['value']['name'], 'Priya')
            self.assertIn('authored', bundle['links'])
            bundle_doc = log.retrieve(doc)
            self.assertIn('0' * 64, bundle_doc['missing'])

    def test_strengthening_persists_and_ranks(self):
        with MemoryLog(self.path) as log:
            a = log.remember({'kind': 'note', 'text': 'alpha banana'})
            b = log.remember({'kind': 'note', 'text': 'beta banana'})
            log.strengthen(a)
            log.strengthen(a)
            hits = log.cue('banana')
            self.assertEqual(hits[0]['text'], 'alpha banana')
        with MemoryLog(self.path) as reopened:
            self.assertEqual(reopened.strength(a), 2)
            self.assertEqual(reopened.cue('banana')[0]['text'], 'alpha banana')

    def test_corrupt_chunk_loses_only_itself(self):
        with MemoryLog(self.path) as log:
            a = log.remember({'kind': 'note', 'text': 'first trace'})
            b = log.remember({'kind': 'note', 'text': 'second trace'})
            c = log.remember({'kind': 'note', 'text': 'third trace'})
        raw = bytearray(self.path.read_bytes())
        # Corrupt one payload byte of the middle chunk.
        idx = raw.find(b'second trace')
        self.assertGreater(idx, 0)
        raw[idx] = ord('S')
        self.path.write_bytes(bytes(raw))
        with MemoryLog(self.path) as reopened:
            self.assertIsNone(reopened.get(b))
            self.assertEqual(reopened.get(a)['text'], 'first trace')
            self.assertEqual(reopened.get(c)['text'], 'third trace')

    def test_torn_tail_recovers_prefix_and_resumes(self):
        with MemoryLog(self.path) as log:
            log.remember({'kind': 'note', 'text': 'complete one'})
            log.remember({'kind': 'note', 'text': 'complete two'})
        size = self.path.stat().st_size
        with open(self.path, 'r+b') as f:
            f.truncate(size - 5)  # crash mid-append
        with MemoryLog(self.path) as reopened:
            self.assertEqual(len(reopened.cue('complete')), 1)
            reopened.remember({'kind': 'note', 'text': 'complete after recovery'})
            self.assertEqual(len(reopened.cue('complete')), 2)
            self.assertEqual(len(reopened.cue('recovery')), 1)

    def test_tombstone_forgets_and_compact_reclaims(self):
        with MemoryLog(self.path) as log:
            keep = log.remember({'kind': 'note', 'text': 'keep me please'})
            gone = log.remember({'kind': 'note', 'text': 'forget me now'})
            self.assertTrue(log.tombstone(gone))
            self.assertIsNone(log.get(gone))
            self.assertEqual(log.cue('forget'), ())
            # Re-learning the same content resurrects the trace.
            again = log.remember({'kind': 'note', 'text': 'forget me now'})
            self.assertEqual(again, gone)
            self.assertIsNotNone(log.get(gone))
            log.tombstone(gone)
            log.compact()
            self.assertIsNone(log.get(gone))
            self.assertEqual(log.get(keep)['text'], 'keep me please')
        with MemoryLog(self.path) as reopened:
            self.assertIsNone(reopened.get(gone))
            self.assertIsNotNone(reopened.get(keep))

    def test_segment_rotation(self):
        with MemoryLog(self.path, max_segment_bytes=300) as log:
            addresses = [log.remember({'kind': 'note', 'text': f'rotation trace {i} with some padding text'})
                         for i in range(12)]
        self.assertTrue((self.path.with_name(self.path.name + '.000001')).exists())
        with MemoryLog(self.path) as reopened:
            for address in addresses:
                self.assertIsNotNone(reopened.get(address))


class JournalMemory(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / 'journal.log'

    def tearDown(self):
        self.dir.cleanup()

    def test_continuous_open_commit_reopen(self):
        journal = Journal.open_log(self.path)
        journal.commit([('s1', 'd1', 'text', {'text': 'Mia had eight coins.'}, None, '', '')])
        journal.commit([('s2', 'd1', 'text', {'text': 'She kept the coin.'}, None, '', '')])
        journal.close()
        reopened = Journal.open_log(self.path)
        self.assertEqual(reopened.revision, 2)
        self.assertEqual(reopened.get(2).data['text'], 'She kept the coin.')
        self.assertEqual(len(reopened.active('d1')), 2)
        reopened.close()

    def test_checkpoint_roundtrip_and_legacy_load(self):
        reader = Sapiens()
        reader.read('Mia had eight coins.', source='stock')
        reader.save(str(self.path))
        restored = Sapiens.load(str(self.path))
        self.assertIsNotNone(restored.decide('How many coins did Mia have?').value)
        restored.journal.close()

        # Legacy monolithic JSON checkpoint still loads.
        legacy = Path(self.dir.name) / 'legacy.json'
        journal = Journal([Record(1, 'stock', 'd1', 'text', canonical({'text': 'Mia had eight coins.'}), 1)])
        value = {'version': 1, 'records': journal.dump(), 'metadata': {'k': 'v'}}
        legacy.write_text(canonical({'payload': value, 'checksum': digest(value)}), encoding='utf-8')
        loaded, meta = Journal.load(str(legacy))
        self.assertEqual(meta, {'k': 'v'})
        self.assertEqual(loaded.revision, 1)

    def test_confirm_checkpoint_roundtrip(self):
        """The demo-found defect: propose+confirm then save/load."""
        reader = Sapiens()
        reader.read('Sana blorfed three coins to Ilya.', source='story')
        reader.propose('blorfed', 'gave', source='hyp')
        confirm_record = f'r{reader.revision}'
        reader.confirm(confirm_record, source='conf')
        checkpoint = Path(self.dir.name) / 'confirmed.log'
        reader.save(str(checkpoint))
        restored = Sapiens.load(str(checkpoint))
        restored.new_episode('again')
        restored.read('Sana blorfed three coins to Ilya.', source='story-2')
        value = restored.decide('Who did Sana give coins to?').value
        restored.journal.close()
        self.assertEqual(value, 'Ilya')

    def test_open_memory_continuous_reader(self):
        reader = Sapiens.open_memory(str(self.path))
        reader.read('Mia had eight coins.', source='stock')
        reader.save(str(self.path))  # same-path checkpoint: meta append only
        reader.journal.close()
        reopened = Sapiens.load(str(self.path))
        self.assertEqual(reopened.decide('How many coins did Mia have?').value, 8)
        reopened.journal.close()


if __name__ == '__main__':
    unittest.main()
