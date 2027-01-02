"""Interventions on applicability, distinct from fitting a selected report port."""
from collections import Counter
from itertools import permutations
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from cemm_lightsaber import recurrence as m
from cemm_lightsaber.facade import Reader

D = json.loads((Path(__file__).parent/'correspondence/controls.json').read_text())
V = json.loads((Path(__file__).parent/'correspondence/movement.json').read_text())


def train(name):
    r = Reader(seed=())
    r.ingest(D[name],root='source',family='a')
    return r


def calls(r,name):
    return [f for f in r.event_forecasts(D[name]) if not f.field]


class Correspondence(unittest.TestCase):
    def test_separate_families_can_recover_a_weak_cue(self):
        learned,dependent = Reader(seed=()),Reader(seed=())
        for i,line in enumerate(V['weak']):
            learned.ingest(line,root=str(i),family=str(i))
            dependent.ingest(line,root=str(i),family='f')
            self.assertIsNone(dependent.event_forecasts(V['next'])[0].prediction)
            if i==0:
                self.assertIsNone(learned.event_forecasts(V['next'])[0].prediction)
        self.assertEqual(learned.event_forecasts(V['next'])[0].prediction,V['result'])
        for i in range(1,len(V['weak'])):
            learned.retract(str(i))
        self.assertIsNone(learned.event_forecasts(V['next'])[0].prediction)

    def test_real_field_beyond_left_and_right_copying(self):
        for source,prefix,report,query in [('source','later',V['outcome'],'question'),
                                           ('before','prefix',V['reports'][0],'quiz'),
                                           ('changed','prefix',V['reports'][1],'quiz')]:
            r = Reader(seed=())
            r.ingest(V[source],root='source',family='a')
            f, = [x for x in r.event_forecasts(V[prefix]) if x.field]
            old,new = m._words(f.inputs[1]),m._words(f.action)
            result = m._words(f.inputs[2])[-1]
            i = old.index(result)
            self.assertNotIn(f.prediction.casefold(),(new[0],new[-1],new[i],new[i-len(old)],result))
            prompt = V[prefix]+' '+V[query]
            p = r.ask(prompt)
            with patch.object(m,'project',return_value=None):
                self.assertNotEqual(r.ask(prompt).estimate,p.estimate)
            self.assertEqual(p.estimate,f.prediction)
            self.assertIsNone(p.best)
            r.ingest(V[prefix]+' '+report,root='test',family='b')
            t, = [v for v in r.event_transfers() if v.forecast.field]
            self.assertTrue(t.correct)
            self.assertEqual(t.actual,f.prediction)
            self.assertEqual(t.forecast.prior,f.prior)
            r.retract('source')
            self.assertFalse(any(v.forecast.field for v in r.event_transfers()))

    def test_unordered_overlap_keeps_support_without_a_preference(self):
        for a,b in [('background','random'),('source','scatter'),('short','shared')]:
            candidates = calls(train(a),b)
            self.assertTrue(candidates)
            for f in candidates:
                self.assertTrue(f.rows and f.inputs and f.outputs)
                self.assertIsNone(f.prediction)
                self.assertTrue(f.comparison)
                self.assertAlmostEqual(sum(dict(f.comparison.weights).values()),1)
                self.assertGreaterEqual(dict(f.comparison.weights)[m._NULL],
                                        max(dict(f.comparison.weights).values()))

    def test_anchor_probability_under_permutations(self):
        for terms,cue in [((0,1,2,3),(1,2)),((0,1,1,2),(1,1)),
                          ((0,0,0,1),(0,0)),((0,1,2),(2,)),((1,2),(0,1))]:
            matches = Counter()
            for p in permutations(terms):
                matches[len(m._locations(p,cue))] += 1
            expected = sum(k*n for k,n in matches.items())/sum(matches.values())
            self.assertAlmostEqual(m.accidental(terms,cue),min(1,expected))

    def test_changed_evidence_moves_the_prediction_off_both_edges(self):
        for a,expected in [('source','correct'),('early','other')]:
            r = train(a)
            f, = calls(r,'novel')
            self.assertEqual(f.prediction,D[expected])
            self.assertNotIn(f.prediction,(f.action.value[0][0],f.action.value[-1][0]))
            self.assertGreater(f.comparison.search,0)
            self.assertEqual(len(f.comparison.cue),3)
            self.assertEqual(f,Reader.replay(r.journal()).event_forecasts(D['novel'])[0])
            r.retract('source')
            self.assertFalse(calls(r,'novel'))

    def test_novel_prose_role_with_both_edges_wrong(self):
        r = train('flow')
        f, = calls(r,'continuation')
        self.assertEqual(f.prediction,D['value'])
        r.ingest(D['continuation']+' '+D['observation'],root='other',family='b')
        t, = [t for t in r.event_transfers() if t.forecast.prediction==f.prediction]
        self.assertTrue(t.correct)
        self.assertNotIn(f.prediction,(f.action.value[0][0],f.action.value[-1][0]))

    def test_forecast_flank_failure_is_feedback_not_a_missing_property(self):
        r = train('source')
        r.ingest(D['novel']+' '+D['incompatible'],root='bad',family='b')
        trial, = [t for t in r.event_transfers() if t.forecast.prediction==D['correct']]
        self.assertIsNone(trial.actual)
        self.assertNotEqual(trial.forecast.prior,trial.updated)
        next_call, = calls(r,'again')
        self.assertEqual(next_call.prior,trial.updated)
        self.assertIsNone(next_call.prediction)
        self.assertEqual(next_call,Reader.replay(r.journal()).event_forecasts(D['again'])[0])
        r.retract('bad')
        self.assertEqual(calls(r,'again')[0].prediction,D['last'])

    def test_duplicating_an_episode_cannot_buy_independent_evidence(self):
        r = train('source')
        f, = calls(r,'novel')
        r.ingest(D['source'],root='copy',family='a')
        again, = calls(r,'novel')
        self.assertEqual(f.prior,again.prior)
        self.assertEqual(f.comparison.weights,again.comparison.weights)
        self.assertEqual(f.comparison.search,again.comparison.search)
        r.ingest(D['source'],root='renamed',family='b')
        self.assertEqual(calls(r,'novel')[0].comparison,f.comparison)
        r.retract('source')
        self.assertEqual(calls(r,'novel')[0].comparison,f.comparison)

    def test_competition_preserves_the_original_budget_and_noise_limits(self):
        for args in ({'budget':1},{'observation_noise':1}):
            reader = Reader(seed=(),**args)
            reader.ingest(D['source'],root='r',family='a')
            self.assertFalse(any(f.prediction for f in calls(reader,'novel')))
