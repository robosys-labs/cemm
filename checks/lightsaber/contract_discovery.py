"""No paired seed, word inventory, grammar or answer codes in these controls."""
from dataclasses import replace
import json
from pathlib import Path
import unittest

from cemm_lightsaber.facade import Reader
from cemm_lightsaber.algebra import Force
from cemm_lightsaber.validation import validate


D = json.loads((Path(__file__).parent/'discovery'/'atomic.json').read_text())
A,B,C,E,X,Y,P,Q = D['lexical']


def text(*keys):
    return ' '.join(D[k] for k in keys)


def cold(*keys):
    r = Reader(seed=(), observation_noise=0)
    for key in keys:
        r.ingest(D[key], root=key, family=key)
    return r


class Discovery(unittest.TestCase):
    def test_distinct_slots_before_question(self):
        r = cold()
        source = r.snapshot().analyze(D['paired'])
        self.assertEqual({row.arguments for row in source.relations
                          if row.cue == (P,)}, {(A,X),(B,Y)})
        self.assertTrue(all(row.address.end <= len(D['paired']) for row in source.relations))
        self.assertEqual(r.ask(text('paired','direct')).best, A)
        self.assertEqual(r.ask(text('paired','other')).best, Y)
        self.assertEqual(r.ask(D['multi']).best, B)
        self.assertEqual(source,r.snapshot().analyze(D['paired']))

    def test_induce_inverse_from_unannotated_observations(self):
        # There is no shared predicate between the new assertion and question.
        r = cold('paired','paired2')
        p = r.ask(text('local','inverse'))
        self.assertEqual(p.best,C)
        self.assertTrue({'paired','paired2'} < p.observation_roots)
        self.assertFalse(p.validation.open_dependencies)
        self.assertEqual(r.ask(D['direct']).best,A)
        self.assertEqual(r.ask(D['other']).best,Y)
        self.assertEqual(cold().ask(text('paired','paired2','local','inverse')).best,C)
        self.assertIsNone(r.ask(D['withheld']).best)

    def test_same_pair_and_copies_cannot_choose_an_alignment(self):
        r = cold('one')
        r.ingest(D['one'],root='copy',family='one')
        self.assertIsNone(r.ask(text('local','inverse')).best)
        self.assertIsNone(cold('paired','crossed').ask(text('local','inverse')).best)
        self.assertIsNone(cold('paired','clash').ask(text('local','inverse')).best)

    def test_competing_readings_and_source_isolation(self):
        r = cold()
        p = r.ask(text('rivals','direct'))
        self.assertIsNone(p.best)
        self.assertGreater(p.score(A),0)
        self.assertEqual(p.score(A),p.score(B))
        for k in ('isolated','spliced','probe_only','direct'):
            self.assertIsNone(r.ask(D[k]).best)
        self.assertIsNone(cold('paired').ask(D['isolated']).best)

    def test_retraction_history_and_forgery(self):
        r = cold('paired','paired2')
        journal = r.journal()
        cut = r.snapshot()
        probe = text('local','inverse')
        p = r.ask(probe)
        self.assertEqual(p.best,C)
        self.assertEqual(journal,r.journal())
        self.assertEqual(p.validation, validate(cut,p.request,p.solution,p.binding))
        with self.assertRaises(ValueError):
            forged = replace(p.binding, witnesses=p.binding.witnesses[:-1])
            validate(cut,p.request,replace(p.solution,bindings=(forged,)),forged)
        with self.assertRaises(ValueError):
            cut.solve(replace(p.request, prefix=D['one']))
        r.correct('paired2',D['clash'],new_root='changed')
        self.assertIsNone(r.ask(probe).best)
        self.assertEqual(Reader.replay(journal).ask(probe).best,C)
        self.assertEqual(p.validation, validate(cut,p.request,p.solution,p.binding))
        with self.assertRaises(ValueError):
            validate(r.snapshot(),p.request,p.solution,p.binding)
        r.retract('changed')
        self.assertEqual(r.semantic_snapshot(),cold('paired').semantic_snapshot())
        self.assertIsNone(r.ask(probe).best)

    def test_disabled_and_scoped_text_never_license_transfer(self):
        for options in ({'learn':False},{'force':Force(-1)},{'force':Force(quotation='q')},
                        {'force':Force(modality='hypothetical')}):
            r = cold('paired')
            r.ingest(D['paired2'], root='out',family='out',**options)
            self.assertIsNone(r.ask(text('local','inverse')).best)

    def test_learn_transformation_without_a_named_property(self):
        r = cold('change')
        p = r.ask(D['transfer'])
        self.assertEqual(p.best,E)
        self.assertIn('change',p.observation_roots)
        self.assertTrue(r.learning_events())
        self.assertFalse(r.trials_for('change'))
        self.assertEqual(Reader.replay(r.journal()).ask(D['transfer']).best,E)
        r.correct('change',D['counter'],new_root='alt')
        self.assertEqual(r.ask(D['transfer']).best,C)
        r.retract('alt')
        self.assertIsNone(r.ask(D['transfer']).best)
        self.assertFalse(r.learning_events())

    def test_no_prediction_credit_from_the_question(self):
        r = cold('transfer')
        self.assertFalse(r.learning_events())
        self.assertFalse(r.trials_for('transfer'))
        self.assertIsNone(r.ask(D['transfer']).best)
        self.assertFalse(cold('short').learning_events())
