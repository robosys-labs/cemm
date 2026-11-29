"""Regression tests for evidence acquisition and its dependent projections."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .model import Goal
from .nucleus import Nucleus


class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        self.goal = Goal('help', (('subject', 'nia'), ('object', 'sol')))

    def test_lazy_two_hop_seek_requests_missing_terms_and_tracks_receipts(self):
        baby = Nucleus()
        event, = baby.read('Nia dorps Sol.')
        requested = []
        def retrieve(term):
            requested.append(term)
            return ({'bridge': 'Dorps means wels.'} if term == 'dorp' else
                    {'lexicon': 'Wels means helps.'} if term == 'wel' else {})
        learned = baby.seek(self.goal, retrieve)
        self.assertEqual(requested, ['dorp', 'wel'])
        self.assertEqual(learned.sought, ('dorp', 'wel'))
        self.assertEqual(learned.answer.status, 'supported')
        self.assertEqual(set(learned.answer.evidence), {event, *learned.admitted})
        self.assertEqual(len(learned.admitted), 2)

    def test_transitive_competing_glosses_cite_both_and_withdraw_cleanly(self):
        baby = Nucleus()
        event, = baby.read('Nia dorps Sol.')
        result = baby.pursue(self.goal, {
            'bridge': 'Dorps means wels.',
            'positive': 'Wels means helps.',
            'rival': 'Wels means guards.',
        })
        bridge, positive, rival = result.admitted
        self.assertEqual(result.answer.status, 'candidate')
        self.assertEqual(set(result.answer.evidence), {event, bridge, positive, rival})
        self.assertTrue(result.answer.missing)
        baby.withdraw(rival)
        resolved = baby.answer(self.goal)
        self.assertEqual(resolved.status, 'supported')
        self.assertEqual(set(resolved.evidence), {event, bridge, positive})
        baby.withdraw(positive)
        unresolved = baby.answer(self.goal)
        self.assertEqual(unresolved.status, 'open')
        self.assertIn('wel', unresolved.missing)

    def test_budget_does_not_admit_an_incomplete_glossary_branch(self):
        baby = Nucleus()
        baby.read('Nia dorps Sol.')
        docs = {'bridge': 'Dorps means wels.', 'lexicon': 'Wels means helps.'}
        insufficient = baby.pursue(self.goal, docs, budget=1)
        self.assertTrue(insufficient.exhausted)
        self.assertEqual(insufficient.admitted, ())
        self.assertEqual(len(baby.journal), 1)
        self.assertEqual(insufficient.answer.status, 'open')
        complete = baby.pursue(self.goal, docs, budget=2)
        self.assertFalse(complete.exhausted)
        self.assertEqual(len(complete.admitted), 2)
        self.assertEqual(complete.answer.status, 'supported')

    def test_named_source_keeps_its_own_antecedent_after_import_and_reopen(self):
        baby = Nucleus()
        docs = {'manual': 'Heat travels through space. Sol travels through water. This process is called drift.'}
        first = baby.pursue(Goal('motion', (('subject', 'heat'), ('route', 'space'))), docs)
        self.assertEqual(first.answer.status, 'supported')
        self.assertEqual(len(first.admitted), 1)
        naming = Goal('meaning', (('word', 'drift'),))
        imported = baby.pursue(naming, docs)
        self.assertEqual(len(imported.admitted), 2)
        target, name = imported.admitted
        reading, = baby.meaning('drift')
        self.assertEqual(reading.frame.get('subject').label, 'sol')
        self.assertEqual(reading.frame.get('route').label, 'water')
        self.assertEqual(set(reading.evidence), {target, name})
        self.assertNotIn(first.admitted[0], reading.evidence)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'journal.json'
            baby.save(path)
            reopened = Nucleus.load(path)
            reading, = reopened.meaning('drift')
            self.assertEqual(reading.frame.get('route').label, 'water')
            self.assertEqual(set(reading.evidence), {target, name})
            self.assertEqual(reopened.pursue(naming, docs).admitted, ())
            reopened.withdraw(target)
            self.assertEqual(reopened.meaning('drift'), ())

    def test_call_argument_roles_are_indexed_not_insertion_order(self):
        baby = Nucleus()
        source, = baby.read('def difference(a, b):\n    return a - b\n')
        ordered = Goal('call', (('function', 'difference'), ('arg0', '9'), ('arg1', '2')))
        reversed_roles = Goal('call', (('function', 'difference'), ('arg1', '2'), ('arg0', '9')))
        for goal in (ordered, reversed_roles):
            answer = baby.answer(goal)
            self.assertEqual((answer.status, answer.values, answer.evidence), ('supported', ('7',), (source,)))
        invalid = baby.answer(Goal('call', (('function', 'difference'), ('arg0', '9'), ('arg2', '2'))))
        self.assertEqual(invalid.status, 'open')
        self.assertIn('contiguous argument positions', invalid.missing)
        baby.withdraw(source)
        self.assertEqual(baby.answer(ordered).status, 'open')

    def test_effect_prediction_remains_candidate_until_conflict_and_withdrawals(self):
        baby = Nucleus()
        first = [baby.read(text)[0] for text in
                 ('Mira is offline.', 'Mira relors.', 'Mira is online.')]
        current, = baby.read('Tari is offline.')
        prediction = baby.predict('relor', 'tari')
        self.assertEqual((prediction.status, prediction.values), ('candidate', ('online',)))
        self.assertEqual(set(prediction.evidence), set((*first, current)))
        contrary = [baby.read(text)[0] for text in
                    ('Zed is offline.', 'Zed relors.', 'Zed is offline.')]
        disputed = baby.predict('relor', 'tari')
        self.assertEqual(disputed.status, 'disputed')
        self.assertEqual(set(disputed.values), {'online', 'offline'})
        self.assertEqual(set(disputed.evidence), set((*first, current, *contrary)))
        baby.withdraw(contrary[1])
        self.assertEqual(baby.predict('relor', 'tari').status, 'candidate')
        baby.withdraw(first[1])
        self.assertEqual(baby.predict('relor', 'tari').status, 'open')


if __name__ == '__main__':
    unittest.main()
