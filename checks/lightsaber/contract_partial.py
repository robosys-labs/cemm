"""Unpaired observations, disjoint transfer and counterfactual controls."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from cemm_lightsaber import induction
from cemm_lightsaber.algebra import Force
from cemm_lightsaber.facade import Reader
from cemm_lightsaber.validation import validate

D = json.loads((Path(__file__).parent/'partial'/'controls.json').read_text())


def text(*parts):
    return ' '.join(D[k] for k in parts)


def train(*parts, **kwargs):
    r = Reader(seed=())
    if parts:
        r.ingest(text(*parts),root='r',family='f',**kwargs)
    return r


class Partial(unittest.TestCase):
    def test_indirect_is_a_distinct_observation(self):
        r = train()
        before = r.snapshot().analyze(text('calibration','prior'))
        after = r.snapshot().analyze(text('calibration','prior','outcome'))
        self.assertTrue(before.pages)
        self.assertEqual(before.pages,after.pages[:len(before.pages)])
        self.assertFalse(before.indirect)
        self.assertFalse(after.observed)
        self.assertEqual(len(after.indirect),1)
        event, = after.indirect
        self.assertEqual(len(event.witnesses),4)
        self.assertTrue(all(e.address.end <= event.site.start for e in event.witnesses))
        self.assertLessEqual(event.site.end,event.address.start)
        self.assertEqual(event.value,D['outcome'].split()[-1].rstrip('.'))

    def test_reusable_update_flips_without_a_repeated_field(self):
        for source,expected in (('outcome','last'),('counter','unchanged')):
            r = train('calibration','prior',source)
            events = r.learning_events()
            self.assertEqual(len(events),1)
            self.assertEqual(len(events[0].indirect[0]),4)
            self.assertNotEqual(events[0].prior,events[0].updated)
            self.assertIsNone(events[0].score)
            result = r.ask(D['probe'])
            self.assertEqual(result.best,D[expected])
            self.assertIn('r',result.observation_roots)
            self.assertEqual(Reader.replay(r.journal()).ask(D['probe']).best,result.best)
            self.assertEqual(result.validation,validate(r.snapshot(),result.request,result.solution,result.binding))
            self.assertEqual(train().ask(text('calibration','prior',source,'probe')).best,result.best)

    def test_support_is_frozen_and_cannot_vote_twice(self):
        for parts in (('calibration','prior'),('one','one','prior','outcome'),
                      ('prior','calibration','outcome'),('crossed','prior','outcome'),
                      ('calibration','contradiction','prior','outcome'),
                      ('calibration','reverse_conflict','prior','outcome'),
                      ('calibration','prior','other'),('calibration','prior','outcome','counter')):
            with self.subTest(parts=parts):
                r = train(*parts)
                self.assertFalse(r.learning_events())
                self.assertIsNone(r.ask(D['probe']).best)
        with patch.object(induction.Frontier,'indirect_outcomes',return_value=()):
            self.assertIsNone(train('calibration','prior','outcome').ask(D['probe']).best)

    def test_withdrawal_and_correction_rebuild_the_program(self):
        r = train('calibration','prior','outcome')
        old = r.snapshot()
        p = r.ask(D['probe'])
        r.correct('r',text('calibration','prior','counter'),new_root='alt')
        self.assertEqual(r.ask(D['probe']).best,D['unchanged'])
        self.assertEqual(p.validation,validate(old,p.request,p.solution,p.binding))
        r.retract('alt')
        self.assertIsNone(r.ask(D['probe']).best)
        self.assertFalse(r.learning_events())

    def test_new_slot_width_is_learned_before_the_probe(self):
        r = train('first','echo')
        self.assertTrue(r.boundary_events())
        self.assertLessEqual(max(e.measurement.address.end for e in r.boundary_events()),
                             len(text('first','echo')))
        p = r.ask(D['colder'])
        self.assertEqual(p.estimate,D['pair'])
        self.assertIsNone(p.best)
        self.assertTrue(p.validation.open_dependencies)
        self.assertIn('r',p.observation_roots)
        self.assertGreater(p.score(D['pair']),p.score(D['full']))
        self.assertEqual(p.validation,validate(r.snapshot(),p.request,p.solution,p.binding))
        self.assertEqual(Reader.replay(r.journal()).ask(D['colder']).estimate,p.estimate)
        r.correct('r',text('first','less'),new_root='alt')
        self.assertEqual(r.ask(D['colder']).estimate,D['short'])
        r.retract('alt')
        self.assertNotEqual(r.ask(D['colder']).estimate,D['short'])

    def test_disjoint_partial_transfer_and_frozen_prediction(self):
        r = train()
        before = r.journal()
        p = r.ask(text('first','echo','colder'))
        self.assertEqual(p.estimate,D['pair'])
        self.assertIsNone(p.best)
        self.assertEqual(r.journal(),before)
        a = r.snapshot().analyze(text('first','echo','second','observed'))
        scored = [e for e in a.boundaries if e.prediction == D['pair']]
        self.assertTrue(scored)
        for e in scored:
            self.assertTrue(e.inputs)
            self.assertTrue(all(edge.address.end<=e.origin.address.start for edge in e.inputs))
            self.assertLessEqual(e.origin.address.end,e.measurement.address.start)
            self.assertGreater(e.mass,1/len(e.domain))
        self.assertIsNone(r.ask(D['query']).best)
        aligned = r.ask(text('first','echo','second','query'))
        self.assertEqual(aligned.estimate,D['entity'])
        self.assertIsNone(aligned.best)
        self.assertIn(('residual',),aligned.validation.open_dependencies)
        self.assertIsNone(r.ask(text('second','query')).estimate)

    def test_no_credit_for_questions_copies_or_scoped_material(self):
        self.assertFalse(train('first','first').boundary_events())
        self.assertFalse(train('first').boundary_events())
        for opts in ({'force':Force(-1)},{'force':Force(quotation='other')},{'learn':False}):
            r = train('first','echo','calibration','prior','outcome',**opts)
            self.assertFalse(r.boundary_events())
            self.assertFalse(r.learning_events())
        r = train('first','echo')
        p = r.ask(D['colder'])
        r.ingest(text('first','echo'),root='copy',family='f')
        self.assertAlmostEqual(r.ask(D['colder']).score(D['pair']),p.score(D['pair']))

    def test_reordered_labels_and_disagreement_preserve_uncertainty(self):
        a,b = train('first','echo'),train('first','less')
        a.ingest(text('first','less'),root='other',family='other')
        b.ingest(text('first','echo'),root='other',family='other')
        for r in (a,b):
            p = r.ask(D['colder'])
            self.assertIsNone(p.best)
            self.assertIsNone(p.estimate)
            self.assertEqual(p.score(D['pair']),p.score(D['short']))
        silent = Reader(seed=(),observation_noise=1)
        silent.ingest(text('first','echo'),root='one',family='one')
        self.assertFalse(silent.boundary_events())

    def test_changed_script_preserves_the_indirect_program(self):
        prompt = text('calibration','prior','outcome','probe')
        for offset in (1,71,811):
            mapping = {ord(ch):0x4e00+offset+ord(ch) for ch in set(prompt) if ch.isalnum()}
            r = train()
            p = r.ask(prompt.translate(mapping))
            self.assertEqual(p.best,D['last'].translate(mapping))
            self.assertEqual(p.validation,validate(r.snapshot(),p.request,p.solution,p.binding))
