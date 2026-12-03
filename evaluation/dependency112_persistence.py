"""Independent behavioral checks for durable continuous sources and revisions.

This checks source restoration without caller replay, references across learning,
scope isolation, revision conflicts and atomic budget rejection. It does not
serialize a candidate graph or treat a reading hypothesis as a world fact.
"""
from pathlib import Path
import tempfile
import unittest

from cemm_grounded import Engine, Gap
from cemm_grounded.continuous_meaning import ContinuousMeaning


def reader(engine, source):
    return ContinuousMeaning(engine, source_id=source, situated=True, incremental=True)


def identities(session):
    return {entity.label: ref for ref, entity in session.inspect()['scene_base'].entities.items()}


def positive(session, question):
    answer = session.converse(question)
    return answer['status'] == 'supported' or (
        answer['status'] == 'probable' and answer.get('answer_status') == 'supported')


class DurableDependencyChecks(unittest.TestCase):
    def test_reading_reopens_without_source_resubmission(self):
        source = 'A machine is blue. A box is gray. It frints food.'
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / 'knowledge.sqlite'
            with Engine(database, diagnostics=False) as engine:
                session = reader(engine, 'notes')
                session.append(source)
                original = identities(session)
                session.acquire([{'id': 'manual', 'text':
                    'If a machine frints food, the food becomes cold.'}])
                self.assertEqual(identities(session), original)
                self.assertFalse(engine.w.entities)
                self.assertFalse(engine.w.events)
            with Engine(database, diagnostics=False) as engine:
                session = reader(engine, 'notes')
                self.assertEqual(session.text, source)
                self.assertEqual(identities(session), original)
                self.assertTrue(positive(session, 'Is the machine blue?'))
                self.assertFalse(positive(session, 'Is food cold?'))
                other = reader(engine, 'other-notes')
                other.append(source)
                self.assertTrue(set(original.values()).isdisjoint(identities(other).values()))
                session.withdraw()
                self.assertFalse(positive(session, 'Is the machine blue?'))
                self.assertTrue(positive(other, 'Is the machine blue?'))
            with Engine(database, diagnostics=False) as engine:
                session = reader(engine, 'notes')
                self.assertEqual(session.text, '')
                self.assertFalse(identities(session))
                # Withdrawing one reading source leaves the independently
                # acquired explanation and the other reading source intact.
                self.assertTrue(engine.records)
                self.assertTrue(positive(reader(engine, 'other-notes'), 'Is the machine blue?'))

    def test_stale_source_replacement_cannot_erase_newer_revision(self):
        with Engine(diagnostics=False) as engine:
            first = reader(engine, 'shared')
            first.append('A box is blue.')
            second = reader(engine, 'shared')
            old_text = second.text
            first.replace('A box is gray.')
            with self.assertRaises(Gap):
                second.replace(old_text + ' The box is warm.')
            fresh = reader(engine, 'shared')
            self.assertEqual(fresh.text, 'A box is gray.')
            self.assertTrue(positive(fresh, 'Is the box gray?'))
            self.assertFalse(positive(fresh, 'Is the box blue?'))

    def test_rejected_source_budget_does_not_poison_durable_source(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / 'knowledge.sqlite'
            with Engine(database, diagnostics=False) as engine:
                session = reader(engine, 'bounded')
                session.append('A box is blue.')
                with self.assertRaises(Gap):
                    session.replace(' '.join(['A box is blue.'] * 33))
                self.assertEqual(session.text, 'A box is blue.')
                self.assertTrue(positive(session, 'Is the box blue?'))
            with Engine(database, diagnostics=False) as engine:
                session = reader(engine, 'bounded')
                self.assertEqual(session.text, 'A box is blue.')
                self.assertTrue(positive(session, 'Is the box blue?'))


if __name__ == '__main__':
    unittest.main()
