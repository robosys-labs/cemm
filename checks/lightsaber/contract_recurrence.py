"""Prior-only recurrence, with no access to question labels or future spans."""
import json
from pathlib import Path
import unittest

from cemm_lightsaber.algebra import Force
from cemm_lightsaber.facade import Reader
from cemm_lightsaber.validation import validate

D = json.loads((Path(__file__).parent/'recurrence/controls.json').read_text())
PAIR = json.loads((Path(__file__).parent/'recurrence/participants.json').read_text())


def text(*names):
    return ' '.join(D[k] for k in names)


def train(*names,**kwargs):
    r = Reader(seed=())
    if names:
        r.ingest(text(*names),root='r',family='f',**kwargs)
    return r


class Recurrence(unittest.TestCase):
    def test_bind_two_roles_from_separate_previous_windows(self):
        for flip in (True,False):
            def orient(label):
                return '. '.join(' '.join(reversed(s.split())) if flip else s
                                 for s in PAIR[label][:-1].split('. '))+'.'
            r = train()
            r.ingest(orient('source'),root='r',family='f')
            prefix = orient('prefix')
            f, = [x for x in r.event_forecasts(prefix) if x.prediction==D['arg']]
            companion, = f.partners
            self.assertEqual(companion.prediction,PAIR['fresh'])
            self.assertEqual(companion.source.owner,'r')
            self.assertLessEqual(companion.context.address.end,f.action.address.start)
            for reply,hit in (('reply',True),('incorrect',False)):
                copy = Reader.replay(r.journal())
                copy.ingest(prefix+' '+orient(reply),root='n',family='g')
                trial, = [t for t in copy.event_transfers() if t.forecast.partners]
                self.assertTrue(trial.correct)
                self.assertEqual(trial.pair_correct,hit)
                self.assertEqual(trial.forecast.partners[0].prediction,companion.prediction)
                copy.retract('r')
                self.assertFalse(any(t.forecast.partners for t in copy.event_transfers()))

    def test_joint_role_ambiguity_does_not_erase_a_single_binding(self):
        r = train()
        r.ingest(PAIR['source'],root='r',family='f')
        prefix = PAIR['competing']+' '+PAIR['prefix']
        f, = [x for x in r.event_forecasts(prefix) if x.prediction==D['arg']]
        self.assertEqual({x.prediction for x in f.partners},{PAIR['fresh'],PAIR['different']})
        self.assertIsNone(f.partner)
        alone, = [x for x in r.event_forecasts(D['prefix']) if x.prediction==D['arg']]
        self.assertEqual(alone.partners,())

    def test_variable_intervals_with_disjoint_action_vocabulary(self):
        r = train('dispatch','relocation')
        f, = [f for f in r.event_forecasts(D['journey']) if f.field]
        self.assertTrue(f.structural)
        self.assertEqual(f.prediction,D['destination'])
        self.assertEqual(r.ask(text('journey','request')).estimate,D['destination'])
        self.assertFalse(any(f.field for f in train('dispatch').event_forecasts(D['journey'])))
        for outcome,success in [('arrival',True),('alt',False),('unrelated',False)]:
            reader = Reader.replay(r.journal())
            reader.ingest(text('journey',outcome),root='last',family='g')
            t, = [t for t in reader.event_transfers() if t.forecast.field]
            self.assertEqual(t.forecast.prediction,f.prediction)
            self.assertEqual(t.correct,success)
            if outcome=='unrelated':
                self.assertEqual(t.forecast.prior,t.updated)

    def test_negative_role_measurement_survives_until_withdrawn(self):
        r = train('local')
        r.ingest(D['failed'],root='fail',family='b')
        t, = r.event_transfers()
        self.assertFalse(t.correct)
        f, = r.event_forecasts(D['fourth'])
        self.assertEqual(len(f.rows),2)
        self.assertEqual(t.updated,f.prior)
        self.assertIsNone(f.prediction)
        r.retract('fail')
        restored, = r.event_forecasts(D['fourth'])
        self.assertEqual(restored.prediction,D['next_arg'])

    def test_changed_action_words_without_a_shared_literal(self):
        for a,b,expected in (('base','second','novel'),('hold1','counter','prior')):
            r = train(a,b)
            # With persistence, the inverse direction also survives.
            forecasts = r.event_forecasts(D['third'])
            f, = [x for x in forecasts if x.site.before==(D['prior'],)]
            if expected=='prior':
                self.assertEqual(len({x.field for x in forecasts}),2)
            self.assertEqual(f.prediction,D[expected])
            self.assertEqual(len(f.inputs),6)
            self.assertEqual(len(f.rows),2)
            p = r.ask(text('third','query'))
            self.assertEqual(p.estimate,D[expected])
            self.assertIsNone(p.best)
            self.assertIn(('recurrence',),p.validation.open_dependencies)
            self.assertEqual(p.validation,validate(r.snapshot(),p.request,p.solution,p.binding))
            self.assertEqual(train().ask(text(a,b,'third','query')).estimate,p.estimate)
            self.assertIn('r',p.observation_roots)

    def test_negative_and_nonidentifiable_cases(self):
        for parts in ((),('base',),('base','base'),('base','counter')):
            r = train(*parts)
            self.assertFalse(any(f.prediction==D['novel'] for f in r.event_forecasts(D['third'])))
        for name in ('repeated','wrong','foreign'):
            r = train('base','second')
            self.assertFalse(any(f.prediction==D['novel'] for f in r.event_forecasts(D[name])))

    def test_multiword_owners_and_internal_arguments(self):
        r = train('old')
        f, = [f for f in r.event_forecasts(D['fresh']) if f.field]
        self.assertEqual(f.prediction,D['location'])
        self.assertTrue(f.site.positions)
        self.assertEqual(r.ask(text('fresh','question')).estimate,D['location'])
        r.ingest(text('fresh','result'),root='second',family='g')
        t, = [t for t in r.event_transfers() if t.forecast.field]
        self.assertTrue(t.correct)
        self.assertEqual(t.forecast.prior,f.prior)

    def test_blind_held_out_result_and_counterfactual(self):
        before = []
        for label,correct in (('outcome',True),('denial',False)):
            r = train('base','second')
            r.ingest(text('third',label),root='new',family='g')
            t, = [t for t in r.event_transfers() if t.forecast.field]
            self.assertTrue(all(e.owner=='r' for e in t.forecast.inputs))
            self.assertEqual(t.correct,correct)
            self.assertNotEqual(t.forecast.prior,t.updated)
            before.append(t.forecast)
        self.assertEqual(*before)

    def test_witness_replay_and_revision(self):
        r = train('source')
        q = text('target','probe')
        prior = r.journal()
        p = r.ask(q)
        self.assertEqual(p.estimate,D['arg'])
        self.assertEqual(prior,r.journal())
        self.assertEqual(Reader.replay(prior).ask(q).estimate,p.estimate)
        snap = r.snapshot()
        r.correct('r',D['other'],new_root='change')
        self.assertEqual(r.ask(q).estimate,D['stay'])
        self.assertEqual(p.validation,validate(snap,p.request,p.solution,p.binding))
        r.retract('change')
        self.assertNotEqual(r.ask(q).estimate,D['arg'])

    def test_first_prediction_is_new_role_at_a_fixed_slot(self):
        for a,b,c,label in (('local','prefix','hit','arg'),('flow','next','follows','word')):
            r = train(a)
            f, = r.event_forecasts(D[b])
            self.assertFalse(f.field)
            self.assertEqual(f.prediction,D[label])
            self.assertEqual(f.offset,1)
            self.assertFalse(train().event_forecasts(D[b]))
            r.ingest(text(b,c),root='next',family='g')
            t, = r.event_transfers()
            self.assertTrue(t.correct)
            self.assertEqual(t.forecast.prediction,f.prediction)
            self.assertEqual(Reader.replay(r.journal()).event_transfers(),(t,))
            r.retract('r')
            self.assertFalse(r.event_transfers())

    def test_wrong_slot_and_wrong_value_are_misses(self):
        for label in ('miss','echo'):
            t, = train('local','prefix',label).event_transfers()
            self.assertFalse(t.correct)
            self.assertEqual(t.forecast.prediction,D['arg'])
            self.assertLessEqual(max(e.address.end for e in t.forecast.inputs),t.forecast.action.address.start)
            self.assertLessEqual(t.forecast.action.address.end,t.report.address.start)

    def test_no_source_self_credit_and_no_question_as_measurement(self):
        for args in ({'learn':False},{'force':Force(-1)},{'force':Force(quotation='other')}):
            r = train('local',**args)
            self.assertFalse(r.event_forecasts(D['prefix']))
        r = train('local')
        self.assertFalse(r.event_forecasts(D['local']))
        r.ingest(text('prefix','query'),root='q',family='q')
        self.assertFalse(r.event_transfers())
        for options in ({'budget':1},{'observation_noise':1}):
            r = Reader(seed=(),**options)
            r.ingest(text('base','second'),root='r',family='f')
            self.assertFalse(r.event_forecasts(D['third']))

    def test_relabelled_alphabet_and_family_dependence(self):
        for shift in (0,211):
            sample = text('source','target','probe')
            m = {ord(c):ord(c)+0x5000+shift for c in sample if c.isalnum()} if shift else {}
            r = train()
            source = D['source'].translate(m)
            q = text('target','probe').translate(m)
            r.ingest(source,root='one',family='a')
            a = r.ask(q)
            self.assertEqual(a.estimate,D['arg'].translate(m))
            r.ingest(source,root='two',family='a')
            self.assertEqual(r.ask(q).score(a.estimate),a.score(a.estimate))
            r.ingest(D['other'].translate(m),root='other',family='b')
            self.assertIsNone(r.ask(q).estimate)
