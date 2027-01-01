"""Conditional state dynamics. The training source never includes a probe."""
import json
from pathlib import Path
import unittest

from cemm_lightsaber.algebra import Force
from cemm_lightsaber.facade import Reader
from cemm_lightsaber.validation import validate

D = json.loads((Path(__file__).parent/'change'/'controls.json').read_text())


def text(*parts):
    return ' '.join(D[p] for p in parts)


def learn(*parts, **options):
    r = Reader(seed=())
    if parts:
        r.ingest(text(*parts),root='r',family='f',**options)
    return r


class Change(unittest.TestCase):
    def test_prequential_contrast(self):
        r = learn()
        f, = r.transition_forecasts(text('before','act'))
        self.assertFalse(f.inputs)
        self.assertEqual(len(f.programs),2)
        trials = []
        for suffix in ('effect','stay','unexpected'):
            a = learn('before','act',suffix)
            t, = a.transition_events()
            self.assertEqual(f.outputs,t.forecast.outputs)
            self.assertEqual(f.prior,t.forecast.prior)
            self.assertNotEqual(t.updated,f.prior)
            self.assertLessEqual(t.forecast.site.address.end,t.report.address.start)
            trials.append(t)
        self.assertEqual([t.preference for t in trials],['write','read','unrelated'])
        self.assertEqual(trials[2].actual,D['novel'])
        self.assertNotIn(D['novel'],dict(f.outputs).values())

    def test_transfer_without_static_calibration(self):
        for suffix,answer in (('effect','next'),('stay','prior')):
            r = learn('before','act',suffix)
            journal = r.journal()
            p = r.ask(text('second','question'))
            self.assertEqual(p.estimate,D[answer])
            self.assertIn('r',p.observation_roots)
            self.assertIsNone(p.best)
            self.assertIn(('alignment',),p.validation.open_dependencies)
            self.assertEqual(p.validation,validate(r.snapshot(),p.request,p.solution,p.binding))
            self.assertEqual(r.journal(),journal)
            a = learn().ask(text('before','act',suffix,'second','question'))
            self.assertEqual(a.estimate,p.estimate)
            self.assertEqual(Reader.replay(journal).ask(text('second','question')).estimate,p.estimate)
        self.assertEqual(learn('mirror').ask(D['reverse']).estimate,D['next'])

    def test_changed_roles_and_language(self):
        for source,probe,expected in ((text('before','act','effect'),text('second','question'),D['next']),
                                      (D['wording'],D['probe'],D['predicted'])):
            for n in (0,12,471):
                mapping = {ord(c):0x5400+n+ord(c.casefold()) for c in source+probe if c.isalnum()} if n else {}
                a = learn()
                a.ingest(source.translate(mapping),root='r',family='f')
                p = a.ask(probe.translate(mapping))
                self.assertEqual(p.estimate,expected.translate(mapping))
                self.assertIsNone(p.best)

    def test_frozen_future_hit_and_miss(self):
        for outcome,correct in (('newreport',True),('stated',False)):
            r = learn('before','act','effect','filler','second',outcome)
            t = r.transition_events()[-1]
            self.assertTrue(t.forecast.inputs)
            self.assertEqual(t.forecast.prediction,D['next'])
            self.assertEqual(t.forecast.prediction==t.actual,correct)
            self.assertTrue(all(e.address.end<=t.forecast.origin.address.start for e in t.forecast.inputs))
            self.assertEqual(t.forecast.prior,learn('before','act','effect').transition_forecasts(
                D['second'])[0].prior)

    def test_no_action_no_credit(self):
        for parts in (('before','act'),('act','before','misbound'),('before','act','misbound'),
                      ('before','double','effect'),('before','act','act'),('before','after'),
                      ('before','act','question'),('before','filler','effect')):
            self.assertFalse(learn(*parts).transition_events(),parts)
        for opts in ({'learn':False},{'force':Force(-1)},{'force':Force(quotation='other')}):
            self.assertFalse(learn('before','act','effect',**opts).transition_events())
        for opts in ({'observation_noise':1},{'budget':1}):
            r = Reader(seed=(),**opts)
            r.ingest(text('before','act','effect'),root='r',family='f')
            self.assertFalse(r.transition_events())

    def test_families_correction_and_noninterference(self):
        source = text('before','act','effect')
        r = learn('before','act','effect')
        q = text('second','question')
        snap,p = r.snapshot(),r.ask(q)
        self.assertNotEqual(r.ask(text('wrong','question')).estimate,D['next'])
        self.assertNotEqual(r.ask(text('second','stated','question')).estimate,D['next'])
        r.ingest(source,root='copy',family='f')
        self.assertEqual(r.ask(q).score(D['next']),p.score(D['next']))
        r.retract('copy')
        r.ingest(text('before','act','stay'),root='other',family='g')
        self.assertIsNone(r.ask(q).estimate)
        r.retract('other')
        r.correct('r',text('before','act','stay'),new_root='alt')
        self.assertEqual(r.ask(q).estimate,D['prior'])
        self.assertEqual(validate(snap,p.request,p.solution,p.binding),p.validation)
        r.retract('alt')
        self.assertFalse(r.transition_events())
        self.assertNotEqual(r.ask(q).estimate,D['next'])

    def test_transition_without_a_named_cause(self):
        r = learn('before','after')
        t, = r.state_changes()
        self.assertNotEqual(t.prior,t.updated)
        self.assertFalse(r.transition_events())
        self.assertEqual(t.actual,D['novel'])
        f, = r.next_states(D['another'])
        self.assertEqual(f.prediction,D['novel'])
        self.assertTrue(f.inputs)
        self.assertEqual(Reader.replay(r.journal()).next_states(D['another']),(f,))
        r.retract('r')
        self.assertFalse(r.next_states(D['another']))
        self.assertFalse(learn('before','before').state_changes())
        self.assertFalse(learn('before','filler').state_changes())

    def test_measured_sensor_can_be_queried(self):
        for observation,expected in (('effect','next'),('stay','prior')):
            r = learn('before','act',observation)
            p = r.ask(text('second','sensor'))
            self.assertEqual(p.estimate,D[expected])
            self.assertIsNone(p.best)
            self.assertTrue(p.validation.open_dependencies)
            self.assertEqual(validate(r.snapshot(),p.request,p.solution,p.binding),p.validation)

    def test_result_absent_from_action_requires_a_later_test(self):
        r = learn('before','act','unexpected')
        proposal, = r.transition_forecasts(D['independent'])
        self.assertIn(D['novel'],dict(proposal.outputs).values())
        self.assertFalse(proposal.rows)
        self.assertIsNone(proposal.prediction)
        r.ingest(text('independent','novel_report'),root='two',family='g')
        trial = r.transition_events()[-1]
        self.assertEqual(trial.forecast.prior,proposal.prior)
        self.assertEqual(trial.preference,'write')
        p = r.ask(text('further','future'))
        self.assertEqual(p.estimate,D['novel'])
        self.assertIsNone(p.best)
        self.assertTrue({'r','two'} <= p.observation_roots)
        self.assertEqual(Reader.replay(r.journal()).ask(text('further','future')).estimate,p.estimate)
        r.retract('r')
        self.assertNotEqual(r.ask(text('further','future')).estimate,p.estimate)
        self.assertEqual(r.transition_events()[0].preference,'unrelated')

    def test_cut_preserves_only_the_conditional_report(self):
        r = learn('interrupted')
        self.assertTrue(r.state_changes())
        self.assertFalse(r.transition_events())

    def test_zero_noise_conflict_retains_unrelated_alternative(self):
        r = Reader(seed=(),observation_noise=0.)
        q = text('second','question')
        r.ingest(text('before','act','effect'),root='r',family='f')
        self.assertEqual(r.ask(q).estimate,D['next'])
        r.ingest(text('before','act','stay'),root='s',family='g')
        p = r.ask(q)
        self.assertIsNone(p.estimate)
        self.assertIsNone(p.best)
        self.assertEqual(p.score(None),1.)
