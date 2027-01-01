"""Reader lifecycle controls added after the first line-delimited milestone."""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest

from cemm_lightsaber.facade import Reader
from cemm_lightsaber.validation import validate
from .contract_learning import new, D1, D2, DATA, SEED, Q, SECOND, PRIOR, ask


def paragraph(lines):
    return '. '.join(lines.splitlines())+'.'


class Text(unittest.TestCase):
    def test_paragraph_addresses_and_raw_replay(self):
        r = new()
        r.ingest(paragraph(D1), root='a', family='f')
        text = paragraph(Q)+' '+DATA['QUESTION']
        p = r.ask(text)
        self.assertEqual(p.best, SECOND)
        s = r.snapshot()
        self.assertEqual(p.request.question, text)
        self.assertEqual(p.validation, validate(s,p.request,p.solution,p.binding))
        address = p.binding.witnesses[0].address
        self.assertEqual(paragraph(D1)[address.start:address.end], D1.splitlines()[-1])
        self.assertEqual(Reader.replay(r.journal()).ask(text).best, SECOND)
        with self.assertRaises(ValueError):
            s.solve(replace(p.request, question=paragraph(Q)+' '+DATA['OWNER_QUERY']))

    def test_fixed_participant_survives_interrogation(self):
        r = new()
        r.ingest(D1, root='a', family='f')
        for value in (SECOND, PRIOR):
            question = ' '.join((value, *DATA['QUESTION'].split()[1:]))
            p = r.ask(Q+'\n'+question)
            self.assertIs(p.best, value == SECOND)
            self.assertEqual(p.request.givens, ((p.request.path, value),))
        self.assertIsNone(r.ask(Q+'\n'+DATA['UNSEEN']+'?').best)

    def test_unrelated_gaps_are_local(self):
        r = new()
        r.ingest(DATA['UNSEEN']+'\n'+D1, root='a', family='f')
        for lines in ((DATA['UNSEEN'],Q), (Q,DATA['UNSEEN'])):
            p = r.ask('\n'.join((*lines, DATA['QUESTION'])))
            self.assertEqual(p.best, SECOND)
            self.assertEqual(p.observation_roots, {'a'})
        # A competing change to the same object cannot be silently ignored.
        other = DATA['DIFFERENT'].splitlines()[-1]
        self.assertIsNone(r.ask('\n'.join((Q,other,DATA['QUESTION']))).best)

    def test_freeze_stores_observations_without_teaching(self):
        r = new()
        r.ingest(D1,root='a',family='f',learn=False)
        self.assertTrue(r.snapshot().active('a'))
        self.assertIsNone(ask(r,'H').best)
        self.assertFalse(r.learning_events())
        with self.assertRaises(ValueError):
            r.ingest(D1,root='a',family='f',learn=True)

    def test_question_cannot_become_an_outcome(self):
        r = new()
        r.ingest(Q+'\n'+DATA['QUESTION'],root='a',family='f')
        self.assertFalse(r.learning_events())
        self.assertFalse(ask(r,'H').observation_roots)


class Continuation(unittest.TestCase):
    def test_resume_one_page_and_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = dict(seed=SEED, path=Path(tmp)/'journal', budget=1, observation_noise=0)
            r = Reader(**args)
            r.ingest(D1, root='a', family='f')
            before = r.snapshot()
            self.assertTrue(r.pending())
            self.assertFalse(r.learning_events())
            r.resume('a')
            self.assertFalse(r.learning_events())
            old = r.snapshot()
            r = Reader(**args)
            self.assertEqual(old.revision, r.snapshot().revision)
            self.assertTrue(r.resume('a'))
            self.assertFalse(r.pending())
            p = ask(r,'H')
            self.assertEqual(p.best, SECOND)
            self.assertEqual(p.observation_roots, {'a'})
            self.assertFalse(r.trials_for('a'))
            self.assertEqual(len(r.learning_events()), 1)
            self.assertEqual(ask(Reader.replay(r.journal()),'H').best, SECOND)
            self.assertFalse(r.resume('a'))
            self.assertEqual(r.snapshot().revision, p.revision)
            self.assertFalse(before.views['effects'])
            r.retract('a')
            self.assertFalse(r.pending())
            self.assertEqual(r.semantic_snapshot(), Reader(seed=SEED,budget=1,observation_noise=0).semantic_snapshot())

    def test_stale_job_and_correction(self):
        r = Reader(seed=SEED,budget=2,observation_noise=0)
        r.ingest(D1,root='a',family='f')
        r.ingest(D2,root='b',family='g')
        r.correct('a',DATA['BACKWARDS'],new_root='c')
        self.assertFalse(r.resume('a'))
        self.assertTrue(r.resume())
        self.assertEqual(ask(r,'O').best,PRIOR)
        self.assertIsNone(ask(r,'H').best)
        self.assertTrue(r.resume())
        self.assertNotEqual(ask(r,'H').best,SECOND)
        self.assertEqual(ask(r,'H').observation_roots,{'c'})
        self.assertFalse(r.pending())
        self.assertEqual(r.semantic_snapshot(),Reader.replay(r.journal()).semantic_snapshot())
