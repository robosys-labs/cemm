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
    def test_first_mention_candidate_is_generated_before_outcome(self):
        r = cold()
        before = r.snapshot().analyze(D['sparse_prefix'])
        candidates = [(s,p) for s,p in before.pages if X in s.targets]
        self.assertGreater(len(candidates),1)
        self.assertTrue(any(B in site.arguments for site,_ in candidates))
        self.assertEqual(before.pages,r.snapshot().analyze(D['sparse']).pages)
        self.assertEqual(r.ask(text('sparse','unobserved')).best,E)
        trained = cold('sparse')
        self.assertEqual(len(trained.learning_events()),1)
        self.assertEqual(trained.ask(D['unobserved']).best,E)
        self.assertIsNone(cold('sparse_prefix').ask(D['unobserved']).best)
        self.assertFalse(cold('sparse_ambiguous').learning_events())
        limited = Reader(seed=(),budget=2)
        self.assertTrue(limited.snapshot().analyze(D['sparse']).incomplete_fields)
        self.assertEqual(limited.ask(D['unrelated_budget']).best,A)
        limited.ingest(D['sparse'],root='one',family='one')
        self.assertFalse(limited.learning_events())
        trained.retract('sparse')
        self.assertIsNone(trained.ask(D['unobserved']).best)

    def test_competing_embedded_operand_in_both_directions(self):
        r = cold()
        for key in ('embedded','reverse_embedded','extended'):
            p = r.ask(D[key])
            self.assertTrue(p.estimate)
            self.assertIsNone(p.best)
            self.assertIn(('embedded',),p.validation.open_dependencies)
        self.assertIsNotNone(r.ask(D['simple']).best)
        self.assertIsNone(r.ask(D['anchored']).estimate)

    def test_representing_a_source_twice_does_not_double_effect_weight(self):
        r = Reader(seed=())
        r.ingest(D['change'],root='one',family='one')
        once = r.ask(D['transfer'])
        repeated = r.ask(text('change','transfer'))
        self.assertAlmostEqual(once.score(E), repeated.score(E))
        self.assertEqual(once.best,repeated.best)

    def test_illustrations_are_single_read_probes(self):
        data = json.loads((Path(__file__).parent/'discovery'/'illustrations.json').read_text())
        for item in data:
            r = Reader(seed=())
            before = r.journal()
            result = r.ask(item['story']+'\n'+item['question'])
            self.assertEqual(result.best,item['answer'])
            self.assertEqual(result.validation.observation_channels,{'passage'})
            self.assertEqual(before,r.journal())
            self.assertIsNone(r.ask(item['question']).best)

    def test_read_state_and_chain_without_seeds(self):
        for source,single,double in (('change',E,D['final_value']),('counter',C,None)):
            r = cold(source)
            self.assertEqual(r.ask(D['unobserved']).best,single)
            self.assertEqual(cold().ask(text(source,'unobserved')).best,single)
            for reader,prompt in ((r,D['double']),(cold(),text(source,'double'))):
                out = reader.ask(prompt)
                self.assertEqual(out.best,double)
                self.assertEqual(len(out.validation.reconstruction[2].steps),2)
                if double is None:
                    # A read and a copy of argument zero agreed in the source.
                    # They diverge here. The original evidence cannot decide.
                    self.assertEqual(out.score(C),.5)
                    self.assertEqual(out.score(E),.5)
            self.assertEqual(r.ask(D['last']).best,D['new_value'])
        self.assertIsNone(cold().ask(D['unobserved']).best)

    def test_discover_path_equation_and_revoke_it(self):
        r = cold('paths')
        self.assertEqual(r.ask(D['newpath']).best,C)
        self.assertIsNone(r.ask(D['broken']).best)
        self.assertEqual(cold().ask(text('paths','newpath')).best,C)
        r.ingest(D['exception'],root='x',family='x')
        self.assertIsNone(r.ask(D['newpath']).best)
        r.retract('x')
        self.assertEqual(r.ask(D['newpath']).best,C)
        r.retract('paths')
        self.assertIsNone(r.ask(D['newpath']).best)

    def test_local_incompleteness_and_ownership(self):
        r = cold()
        for key,value in (('residual',A),('interior',X)):
            result = r.ask(D[key])
            self.assertIsNone(result.best)
            self.assertEqual(result.estimate,value)
            self.assertTrue(result.validation.open_dependencies)
        self.assertIsNone(r.ask(D['question_stop']).best)
        self.assertIsNone(r.ask(D['future']).best)
        incomplete = Reader(seed=(),budget=1).ask(D['multi'])
        self.assertIsNone(incomplete.best)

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

    def test_inline_outcome_is_usable_only_after_observation(self):
        r = cold()
        before = r.journal()
        for source, value in (('change',E),('counter',C)):
            p = r.ask(text(source,'transfer'))
            self.assertEqual(p.best,value)
            self.assertEqual(p.validation.observation_channels, {'passage'})
            self.assertEqual(len(p.observation_roots),1)
            self.assertTrue(p.validation.reconstruction[2])
        self.assertFalse(r.learning_events())
        self.assertEqual(r.journal(),before)
        self.assertIsNone(r.ask(D['transfer']).best)
        # A different event's later outcome cannot change an earlier state.
        prompt = D['short']+' '+D['change']+' '+D['transfer'].rsplit('. ',1)[-1]
        self.assertIsNone(r.ask(prompt).best)

    def test_form_swap_and_local_lineage(self):
        r = cold()
        prompt = text('paired','paired2','local','inverse')
        for shift in (11,234,512):
            encoded = {ch:chr(0x4e00+ord(ch)+shift) for ch in set(prompt) if ch.isalnum()}
            def convert(x):
                return ''.join(encoded.get(ch,ch) for ch in x)
            p = r.ask(convert(prompt))
            self.assertEqual(p.best,convert(C))
            for edge,_,_ in p.validation.replay_trace:
                a = edge.address
                self.assertLessEqual(a.end,len(p.request.prefix))
                self.assertEqual(convert(prompt)[a.start:a.end],
                                 ' '.join(w[0] for w in edge.value))
