"""Test entity and field identity independently of answer correctness."""
import json
from pathlib import Path
import unittest

from cemm_lightsaber.facade import Reader
from cemm_lightsaber.algebra import Force
from cemm_lightsaber.validation import validate
from .composition_eval import BASE, cases

HERE = Path(__file__).parent
D = json.loads((HERE/'identity/controls.json').read_text())


def text(*names):
    return ' '.join(D[n] for n in names)


def train(*names):
    r = Reader(seed=())
    if names:
        r.ingest(text(*names),root='one',family='f')
    return r


class Identity(unittest.TestCase):
    def test_existing_false_changes_replayed_on_identical_offsets(self):
        # Prior review selected all predicted writes. Keep every case.
        data = json.loads((HERE/'change/audit.json').read_text())
        count = 0
        for name,panel in data.items():
            stories = {sid:s for sid,s,*_ in cases(BASE/name)}
            for sid,row in panel['stories'].items():
                for old in row['events']:
                    if old['preference']!='write':
                        continue
                    r = train()
                    r.ingest(stories[sid],root='one',family='f')
                    t, = (t for t in r.transition_events() if old['spans']==[
                        [e.address.start,e.address.end] for e in (t.forecast.origin,t.forecast.action,t.report)])
                    with self.subTest(sid=sid):
                        self.assertNotEqual(t.preference,'write')
                        self.assertNotIn(t.sensor,[s for f in r.transition_forecasts(
                            stories[sid][:t.forecast.action.address.end]) for s in f.sensors])
                    count += 1
        self.assertEqual(count,4)

    def test_alias_during_action_and_after_action(self):
        for a,b in (('intervention','effect'),('event','other'),('intervention','counter')):
            r = train('anchors','first',a,b)
            expected = D['prior' if b=='counter' else 'next']
            p = r.ask(D['query'])
            self.assertEqual(p.estimate,expected)
            self.assertIsNone(p.best)
            self.assertEqual(p.validation,validate(r.snapshot(),p.request,p.solution,p.binding))
            self.assertGreaterEqual(len([e for e,_,_ in p.validation.replay_trace if e.owner=='one']),7)
            self.assertEqual(Reader.replay(r.journal()).ask(D['query']).estimate,p.estimate)
            r.retract('one')
            self.assertNotEqual(r.ask(D['query']).score(expected),p.score(expected))

    def test_identity_is_local_reciprocal_and_non_circular(self):
        for parts in ((),('single',),('single','single'),('anchors','clash'),('anchors','collide')):
            with self.subTest(parts=parts):
                r = train(*parts,'first','intervention','effect')
                self.assertNotEqual(r.ask(D['query']).estimate,D['next'])
        r = train('anchors')
        r.ingest(text('first','intervention','effect'),root='other',family='other')
        self.assertNotEqual(r.ask(D['query']).estimate,D['next'])
        late = train('first','intervention','effect','anchors')
        self.assertNotEqual(late.ask(D['query']).estimate,D['next'])

    def test_distinct_identities_in_train_and_probe(self):
        r = train('first','event','effect')
        p = r.ask(D['alias_target'])
        self.assertEqual(p.estimate,D['next'])
        self.assertIsNone(p.best)
        self.assertTrue(p.validation.open_dependencies)
        self.assertEqual(p.validation,validate(r.snapshot(),p.request,p.solution,p.binding))
        alternate = r.ask(D['alias_probe'])
        self.assertEqual(alternate.estimate,D['next'])
        self.assertIsNone(alternate.best)
        self.assertIn(('identity',),alternate.validation.open_dependencies)
        self.assertTrue(len(alternate.validation.replay_trace)>=9)

    def test_alternative_measurements_compete(self):
        r = train('longer')
        t, = r.transition_events()
        self.assertNotEqual(t.preference,'write')
        self.assertNotEqual(r.ask(D['query']).estimate,D['next'])
        self.assertFalse(t.forecast.inputs)
        # Choosing the terminal with hindsight would score this as a write.
        self.assertGreater(len(t.readings),1)
        self.assertEqual(len(t.readings),len(D['broad'].split())-2)
        r = train('first','event','effect')
        t, = r.transition_events()
        self.assertEqual(t.preference,'write')
        self.assertEqual(len(t.readings),1)

    def test_prior_measurement_can_recover_a_broad_report(self):
        r = train('alt')
        r.ingest(D['longer'],root='event',family='g')
        p = r.ask(D['query'])
        self.assertEqual(p.estimate,D['next'])
        self.assertTrue({'one','event'}<=p.observation_roots)
        self.assertIsNone(p.best)
        self.assertEqual(Reader.replay(r.journal()).ask(D['query']).estimate,p.estimate)
        r.correct('one',D['crossed'],new_root='revised')
        self.assertNotEqual(r.ask(D['query']).estimate,D['next'])
        for parts in (('half','half'),('crossed',)):
            self.assertNotEqual(train(*parts,'longer').ask(D['query']).estimate,D['next'])

    def test_interpret_new_prestate_through_independent_equations(self):
        r = train('first','event','effect')
        q = text('shift','shift_question')
        self.assertNotEqual(r.ask(q).estimate,D['next'])
        r.ingest(D['alt'],root='map',family='map')
        p = r.ask(q)
        self.assertEqual(p.estimate,D['next'])
        self.assertTrue({'one','map'}<=p.observation_roots)
        self.assertEqual(p.validation,validate(r.snapshot(),p.request,p.solution,p.binding))
        r.ingest(text('shift','shift_post'),root='later',family='later')
        t = r.transition_events()[-1]
        self.assertEqual(t.forecast.prediction,t.actual)
        self.assertEqual(t.actual,D['next'])
        r.retract('map')
        self.assertIsNone(r.transition_events()[-1].forecast.prediction)

    def test_scope_and_partial_fields(self):
        for options in ({'force':Force(-1)},{'force':Force(quotation='other')},{'learn':False}):
            r = train()
            r.ingest(D['alt'],root='map',family='f',**options)
            r.ingest(D['longer'],root='real',family='g')
            self.assertNotEqual(r.ask(D['query']).estimate,D['next'])
        self.assertFalse(train('partial').state_changes())

    def test_action_identity_from_reversed_pairs(self):
        r = train('first','event','effect')
        self.assertNotEqual(r.ask(D['op_probe']).estimate,D['next'])
        r.ingest(D['op_map'],root='operation',family='other')
        p = r.ask(D['op_probe'])
        self.assertEqual(p.estimate,D['next'])
        self.assertIsNone(p.best)
        self.assertTrue({'one','operation'}<=p.observation_roots)
        r.retract('operation')
        self.assertNotEqual(r.ask(D['op_probe']).estimate,D['next'])

    def test_two_transitions_can_align_a_new_initial_field(self):
        initial = ('first','event','effect')
        q = text('withheld','withheld_probe')
        for extra in ((),initial,('reversed',)):
            r = train(*initial,*extra)
            self.assertNotEqual(r.ask(q).estimate,D['next'])
        r = train(*initial,'disjoint')
        prior, = r.transition_forecasts(D['withheld'])
        self.assertEqual(prior.prediction,D['next'])
        p = r.ask(q)
        self.assertEqual(p.estimate,D['next'])
        self.assertIsNone(p.best)
        self.assertEqual(len(prior.rows),2)
        self.assertEqual(p.validation,validate(r.snapshot(),p.request,p.solution,p.binding))
        r.ingest(text('withheld','withheld_outcome'),root='new',family='g')
        t = r.transition_events()[-1]
        self.assertEqual(t.forecast.prediction,t.actual)
        self.assertEqual(t.forecast.prior,prior.prior)
        r.correct('one',text(*initial,'reversed'),new_root='change')
        revised, = (t for t in r.transition_events() if t.report.owner=='new')
        self.assertIsNone(revised.forecast.prediction)
        fresh, = r.transition_forecasts(D['withheld'])
        self.assertIsNone(fresh.prediction)

    def test_plain_event_discovery_without_paired_descriptions(self):
        r = train('prose')
        f, = r.transition_forecasts(D['prose_transfer'])
        self.assertEqual(f.prediction,D['prose_expected'])
        r.ingest(text('prose_transfer','prose_result'),root='other',family='g')
        event = r.transition_events()[-1]
        self.assertEqual(event.forecast.prediction,event.actual)
        self.assertEqual(f.prior,event.forecast.prior)
        self.assertTrue(all(e.owner=='one' for e in f.inputs))
        r.retract('one')
        self.assertIsNone(r.transition_events()[-1].forecast.prediction)

    def test_variable_context_has_to_be_learned(self):
        q = D['varied_probe']
        for parts in (('varied_one',),('varied_one','varied_one'),('varied_one','varied_conflict')):
            self.assertNotEqual(train(*parts).ask(q).estimate,D['next'])
        r = train('varied_one')
        r.ingest(D['varied_two'],root='two',family='g')
        self.assertNotEqual(r.ask(D['broken_probe']).estimate,D['next'])
        p = r.ask(q)
        self.assertEqual(p.estimate,D['next'])
        self.assertIsNone(p.best)
        self.assertTrue({'one','two'}<=p.observation_roots)
        self.assertEqual(p.validation,validate(r.snapshot(),p.request,p.solution,p.binding))
        r.retract('two')
        self.assertNotEqual(r.ask(q).estimate,D['next'])

    def test_new_action_context_and_new_initial_wording_together(self):
        for source,prefix,expected in ((('varied_one','varied_two'),'varied_event','next'),
                                       (('varied_prose',),'varied_transfer','prose_expected')):
            r = train(*source)
            f, = r.transition_forecasts(D[prefix])
            self.assertEqual(f.prediction,D[expected])
            self.assertEqual(len(f.rows),2)
            self.assertEqual(Reader.replay(r.journal()).transition_forecasts(D[prefix]),(f,))

    def test_plain_and_transliterated_prose(self):
        story,probe = text('descriptions','arrival'),text('link','probe')
        for n in (0,172):
            m = {ord(c):0x5000+n+ord(c.casefold()) for c in story+probe if c.isalnum()} if n else {}
            r = train()
            r.ingest(story.translate(m),root='r',family='f')
            without_identity = r.ask(D['probe'].translate(m))
            self.assertNotEqual(without_identity.estimate,D['place'].translate(m))
            p = r.ask(probe.translate(m))
            self.assertEqual(p.estimate,D['place'].translate(m))
            self.assertIsNone(p.best)
            self.assertEqual(r.journal(),Reader.replay(r.journal()).journal())
