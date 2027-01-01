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
            self.assertTrue(r.learning_events()[0].retrospective)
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

class PartialProjection(unittest.TestCase):
    def test_new_actors_without_prior_state(self):
        r = new()
        r.ingest(D1,root='a',family='f')
        r.ingest(D2,root='b',family='g')
        action = Q.splitlines()[-1]
        p = r.ask(action + '. ' + DATA['QUESTION'])
        self.assertEqual(p.best,SECOND)
        self.assertEqual(p.observation_roots,{'a'})
        self.assertFalse(p.validation.open_dependencies)
        check = action + '. ' + DATA['QUESTION'].replace(
            DATA['QUESTION'].split()[0], action.split()[0])
        self.assertIs(r.ask(check).best, False)
        prior = Q.splitlines()[1].replace(action.split()[0],PRIOR)
        self.assertEqual(r.ask(prior+'. '+action+'. '+DATA['QUESTION']).best, SECOND)
        old = r.ask(action + '. ' + DATA['OWNER_QUERY'])
        self.assertIsNone(old.best)
        self.assertIn(('prior',), old.validation.open_dependencies)
        self.assertFalse(r.ask(DATA['DIFFERENT'].splitlines()[-1]+'. '+DATA['QUESTION']).best)
        r.retract('a')
        self.assertIsNone(r.ask(action+'. '+DATA['QUESTION']).best)

    def test_unresolved_reference_is_conditional(self):
        import json
        data = json.loads(Path(__file__).with_name('additional.json').read_text())
        r = Reader(seed=data['seed'])
        for i, text in enumerate(data['lessons']):
            r.ingest(text,root=str(i),family=str(i))
        text = data['ordinary'][0]
        before = r.semantic_snapshot()
        p = r.ask(text)
        self.assertEqual(p.estimate, data['prefix'].split()[-1])
        self.assertIsNone(p.best)
        self.assertIn(('identity',),p.validation.open_dependencies)
        self.assertEqual(r.semantic_snapshot(),before)
        self.assertEqual(p.estimate, Reader.replay(r.journal()).ask(text).estimate)
        r.retract('0')
        self.assertIsNone(r.ask(text).estimate)

    def test_cannot_reinterpret_extra_material_as_a_new_operand(self):
        r = new()
        r.ingest(D1,root='a',family='f')
        action = Q.splitlines()[-1]
        altered = action.replace(' ', ' '+DATA['UNSEEN']+' ', 1)
        self.assertIsNone(r.ask(altered+'. '+DATA['QUESTION']).best)

class Descriptions(unittest.TestCase):
    def setUp(self):
        import json
        folder = Path(__file__).parent
        self.scene = json.loads((folder/'additional.json').read_text())
        self.data = json.loads((folder/'development'/'parallel.json').read_text())
        self.r = Reader(seed=self.scene['seed'])

    def test_parallel_description_reversible_across_question_directions(self):
        r, data = self.r, self.data
        self.assertIsNone(r.ask(data['fresh']).best)
        r.ingest(data['lesson'],root='u',family='f')
        before = r.snapshot()
        for k in ('fresh','reverse','other'):
            p = r.ask(data[k])
            self.assertEqual(p.best, data[k].split()[0 if k!='reverse' else 3].rstrip('.'))
            self.assertEqual(p.observation_roots,{'u'})
            self.assertEqual(p.validation,validate(before,p.request,p.solution,p.binding))
            self.assertEqual(p.best,Reader.replay(r.journal()).ask(data[k]).best)
        self.assertEqual(r.snapshot(),before)
        self.assertIsNone(r.ask(data['multiple']).best)
        r.correct('u',data['wrong'],new_root='v')
        self.assertIsNone(r.ask(data['fresh']).best)
        self.assertEqual(p.validation,validate(before,p.request,p.solution,p.binding))

    def test_opaque_transfer_and_no_self_training(self):
        d = self.data['opaque']
        r = Reader(seed=d['seed'])
        r.ingest(d['lesson'],root='u',family='f')
        p = r.ask(d['question'])
        self.assertEqual(p.best,d['answer'])
        self.assertFalse(r.trials_for('u'))
        r.retract('u')
        self.assertIsNone(r.ask(d['question']).best)

    def test_current_state_not_assumed_after_unresolved_event(self):
        r = self.r
        q = self.scene['ordinary'][1]
        self.assertIsNone(r.ask(q).estimate)
        r.ingest(self.data['lesson'], root='p',family='f')
        result = r.ask(q)
        self.assertEqual(result.estimate, q.split()[0])
        self.assertIsNone(result.best)
        self.assertIn(('interference',),result.validation.open_dependencies)

    def test_frozen_scoped_and_incompatible_anchors(self):
        from cemm_lightsaber.algebra import Force
        for i, (lesson, options) in enumerate((('lesson',dict(learn=False)),
                                               ('lesson',dict(force=Force(-1))),
                                               ('wrong',{}))):
            self.r.ingest(self.data[lesson],root=str(i),family=str(i),**options)
            self.assertIsNone(self.r.ask(self.data['fresh']).best)


class ReadCost(unittest.TestCase):
    def test_only_one_analysis_and_one_independent_replay(self):
        from unittest.mock import patch
        from cemm_lightsaber import facade
        r = new()
        r.ingest(D1, root='a', family='f')
        with patch.object(facade, 'read', wraps=facade.read) as observe:
            p = r.ask(paragraph(Q) + ' ' + DATA['QUESTION'])
            self.assertEqual(p.best, SECOND)
            self.assertEqual(observe.call_count, 2)
            self.assertEqual(observe.call_args_list[0], observe.call_args_list[1])
