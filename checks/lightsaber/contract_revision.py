"""Regressions for the one-exposure and packaging requirements of Plan 1B."""
from pathlib import Path
import json
import unittest

from cemm_lightsaber.algebra import Force
from cemm_lightsaber.facade import Reader
from cemm_lightsaber.learning import attribute
from cemm_lightsaber.validation import validate
from .contract_learning import DATA, D1, D2, SEED, SECOND, FIRST, PRIOR, ask, new

D = json.loads((Path(__file__).parent/'revision/controls.json').read_text())
X,Y,Z = D['values']


def pack(*docs):
    return '\n'.join(docs)


def probe(r, source='next', query='question'):
    return r.ask(pack(D[source],D[query]))


def receive(*docs):
    r = Reader(seed=())
    for i,k in enumerate(docs):
        r.ingest(D[k],root=str(i),family=str(i))
    return r


class Packaging(unittest.TestCase):
    def test_complementary_observations_in_one_document(self):
        for order in [(D1,D2),(D2,D1)]:
            r = new()
            r.ingest(pack(*order),root='u',family='f')
            self.assertEqual([ask(r,k).best for k in ('H','O')],[SECOND,PRIOR])
            self.assertEqual(len(r.learning_events()),2)
            self.assertEqual(r.trials_for('u'),0)
            r.correct('u',D1,new_root='v')
            self.assertEqual([ask(r,k).best for k in ('H','O')],[SECOND,None])
            self.assertEqual(ask(r,'H').observation_roots,{'v'})

    def test_same_parameter_block_keeps_separate_fields(self):
        lesson = D2.rsplit('\n',1)[0]
        # Generate a separate instance using the same operation on a different key.
        outcome = D1.splitlines()[-1].split()
        outcome[0],outcome[-1] = D2.splitlines()[0].split()[0],D2.split()[-1]
        positive = pack(lesson,' '.join(outcome))
        outcome[0] = D2.splitlines()[1].split()[0]
        reverse = pack(lesson,' '.join(outcome))
        for extra in (positive,reverse):
            r = Reader(seed=SEED)
            r.ingest(pack(D1,extra),root='a',family='f')
            s = Reader(seed=SEED)
            s.ingest(D1,root='a',family='f')
            s.ingest(extra,root='b',family='f')
            p = ask(r,'H')
            self.assertEqual(len(r.learning_events()),2)
            self.assertEqual(len({e.observation_id for e in r.learning_events()}),2)
            self.assertEqual({e.target_root for e in r.learning_events()},{'a'})
            self.assertEqual(p.families,{'f'})
            self.assertEqual(p.best,ask(s,'H').best)
            # Equal odds on the three programs leave two predicting the
            # same value (the first participant is also the prior holder).
            self.assertEqual(p.best,SECOND if extra==positive else FIRST)
            if extra==reverse:
                self.assertAlmostEqual(p.score(FIRST),2/3)
                self.assertAlmostEqual(p.score(SECOND),1/3)
            for v in (FIRST,SECOND):
                self.assertAlmostEqual(p.score(v),ask(s,'H').score(v))
            self.assertEqual(p.best,ask(Reader.replay(r.journal()),'H').best)
            with self.assertRaises(ValueError):
                attribute(r.snapshot(),'a',p.request.block)
            r.retract('a')
            self.assertFalse(r.learning_events())
            self.assertIsNone(ask(r,'H').best)

    def test_ambiguous_repeated_touch_stays_unattributed(self):
        r = new()
        r.ingest(pack(D1,D1),root='a',family='a')
        self.assertFalse(r.learning_events())

    def test_exclusions_survive_attribution_replay(self):
        from cemm_lightsaber import learning
        r = new()
        r.ingest(D1,root='a',family='f')
        learning.observe(r._graph,r._patterns,D1,'b','g',None,Force(),0,64,
                         excluded_sources=('a',))
        for reader in (r,Reader.replay(r.journal())):
            e = next(x for x in reader.learning_events() if x.target_root=='b')
            self.assertFalse(e.training_roots)
            self.assertIn('a',e.excluded_roots)
            self.assertIsNone(e.score)
            self.assertFalse(e.prior_families)


class RoleConstruction(unittest.TestCase):
    def test_one_source_and_equality_switch_before_question(self):
        for doc,value in [('left',X),('right',Y)]:
            r = receive(doc)
            journal = r.journal()
            candidates = r.role_preview(D['next']).implicit
            self.assertTrue(any(x.arguments==(value,Z) for x in candidates))
            p = probe(r)
            self.assertEqual(p.estimate,value)
            self.assertIsNone(p.best)
            self.assertIn(('implicit',),p.validation.open_dependencies)
            self.assertIn('0',p.observation_roots)
            self.assertEqual(p.validation,validate(r.snapshot(),p.request,p.solution,p.binding))
            self.assertEqual(journal,r.journal())
            self.assertFalse(r.trials_for('0'))
        self.assertEqual(probe(receive('left'),query='inverse').estimate,Z)

    def test_local_roles_are_not_globally_bound_words(self):
        for doc in ('intact','collision','collision2'):
            self.assertEqual(probe(receive(),doc,'collision_q').best,D['name'])

    def test_abstract_one_cue_with_a_live_residual(self):
        r = receive('right')
        p = probe(r,'shift')
        self.assertEqual(p.estimate,Y)
        self.assertIsNone(p.best)
        self.assertIn(('predicate',),p.validation.open_dependencies)
        self.assertIsNone(probe(r,'unrelated').estimate)
        self.assertNotEqual(probe(r,'explicit').estimate,Y)

    def test_origin_weight_correct_retract_and_restore(self):
        r = receive('left')
        p = probe(r)
        self.assertEqual(p.estimate,X)
        self.assertGreater(p.score(X),0)
        self.assertLess(p.score(X),1)
        r.ingest(D['left'],root='echo',family='0',time=100)
        self.assertAlmostEqual(p.score(X),probe(r).score(X))
        r.retract('echo')
        old = r.journal()
        r.ingest(D['conflict'],root='b',family='b')
        tie = probe(r)
        self.assertIsNone(tie.estimate)
        self.assertAlmostEqual(tie.score(X),tie.score(Y))
        self.assertGreater(tie.score(Y),0)
        r.correct('b',D['right'],new_root='c')
        self.assertIsNone(probe(r).estimate)
        r.retract('0')
        self.assertEqual(probe(r).estimate,Y)
        r.retract('c')
        self.assertIsNone(probe(r).estimate)
        self.assertEqual(probe(Reader.replay(old)).estimate,X)

    def test_later_and_nonasserting_evidence_cannot_train_the_prefix(self):
        for kwargs in [dict(learn=False),dict(force=Force(-1)),dict(force=Force(quotation='q'))]:
            r = receive()
            r.ingest(D['left'],root='k',family='u',**kwargs)
            self.assertIsNone(probe(r).estimate)
        r = receive()
        self.assertIsNone(r.ask(pack(D['next'],D['left'],D['question'])).estimate)
        result = r.ask(pack(D['left'],D['next'],D['question']))
        self.assertEqual(result.estimate,X)
        self.assertIsNone(probe(r).estimate)

    def test_ordinary_prose_swaps_only_the_antecedent(self):
        for key,value in zip(('open','changed'),D['people']):
            r = receive(key)
            p = probe(r,'fresh','ask')
            self.assertEqual(p.estimate,value)
            self.assertIsNone(p.best)
            self.assertIn(('implicit',),p.validation.open_dependencies)
            self.assertIsNone(probe(receive(),'fresh','ask').estimate)


class ReversibleCorrespondence(unittest.TestCase):
    def test_first_inverse_alignment_participates_without_a_second_vote(self):
        d = json.loads((Path(__file__).parent/'discovery/atomic.json').read_text())
        q = pack(d['local'],d['inverse'])
        expected = d['lexical'][2]
        r = Reader(seed=())
        self.assertIsNone(r.ask(q).estimate)
        r.ingest(d['one'], root='one', family='f')
        candidates = r.role_preview(d['local']).alignments
        self.assertTrue(any(a.answer==expected for a in candidates))
        first = r.ask(q)
        self.assertIsNone(first.best)
        self.assertEqual(first.estimate,expected)
        self.assertIn(('equivalence',),first.validation.open_dependencies)
        self.assertIn('one',first.observation_roots)
        self.assertEqual(len(first.binding.witnesses),3)
        r.ingest(d['one'],root='repeat',family='f')
        self.assertIsNone(r.ask(q).best)
        self.assertEqual(r.ask(q).estimate,expected)
        r.retract('repeat')
        r.retract('one')
        self.assertIsNone(r.ask(q).estimate)
        self.assertFalse(r.role_preview(d['local']).alignments)

    def test_no_self_pair_or_derived_equality_becomes_feedback(self):
        d = json.loads((Path(__file__).parent/'discovery/atomic.json').read_text())
        r = Reader(seed=())
        r.ingest(d['one'],root='a',family='f',force=Force(-1))
        self.assertFalse(r.role_preview(d['local']).alignments)
        self.assertFalse(r.role_preview(d['one']).alignments)
        self.assertIsNone(r.ask(pack(d['local'],d['one'],d['inverse'])).estimate)
        self.assertFalse(r.learning_events())

    def test_static_pair_does_not_erase_an_intervening_event(self):
        from .contract_change import learn,text
        for observed in ('effect','stay'):
            r = learn('before','act',observed)
            prior = r.ask(text('second','question'))
            sensor = r.ask(text('second','sensor'))
            self.assertIn(('effect',),sensor.validation.open_dependencies)
            self.assertEqual({b.value:b.weight for b in sensor.solution.bindings},
                             {b.value:b.weight for b in prior.solution.bindings})
            self.assertGreater(sensor.score(None),0)
            self.assertLess(sensor.score(sensor.estimate),1)
