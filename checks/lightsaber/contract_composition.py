"""Opaque tests for recursive attachment and joint temporal execution."""
from dataclasses import replace
import json
from pathlib import Path
import unittest

from cemm_lightsaber.facade import Reader
from cemm_lightsaber.validation import validate

DATA = json.loads((Path(__file__).parent / 'composition' / 'atomic.json').read_text())
X,Y,Z,P,M,U,V,T,N,Q = DATA['literals']


def train(noise=0., budget=64):
    r = Reader(seed=DATA['seed'], observation_noise=noise, budget=budget)
    for name in ('embedding','write','copy','preserve'):
        r.ingest(DATA['lessons'][name], root=name, family=name)
    return r


class Structures(unittest.TestCase):
    def test_lifetime_of_a_field_and_repeated_phrases(self):
        r = train()
        for name in ('reference1', 'reference2'):
            r.ingest(DATA[name],root=name,family=name)
        for key,value in (('case_anchor',U),('early',M),('shadow',M)):
            with self.subTest(key=key):
                p = r.ask(DATA[key])
                self.assertEqual(p.best,value)
                self.assertEqual(len(p.validation.reconstruction[2].steps),2)
        self.assertIsNone(r.ask(DATA['gap']).best)

    def test_nested_attachment_owns_exact_child_spans(self):
        r = train()
        for key, value in [('nested',Y), ('scope',Z), ('deep',T), ('both',P), ('unrelated',Z)]:
            with self.subTest(key=key):
                p = r.ask(DATA[key])
                self.assertEqual(p.best, value)
                self.assertEqual(p.observation_roots, {'embedding'})
        facts, _, _ = r.ask(DATA['deep']).validation.reconstruction
        self.assertEqual([(k,v) for _,_,k,v in facts], [(X,N),(X,Y),(Y,Z),(Z,T)])
        for (outer,*_), (child,*_) in zip(facts,facts[1:]):
            self.assertTrue(outer.contains(child))
            self.assertLess(child.end-child.start, outer.end-outer.start)

    def test_rival_expansions_preserve_only_agreement(self):
        r = train()
        r.ingest(DATA['lessons']['alternative'],root='v',family='rival')
        e = r.snapshot().analyze(DATA['deep'].split('.')[0])
        self.assertTrue(e.pending)
        self.assertEqual([(k,v) for _,_,k,v in e.facts], [(X,N)])
        self.assertIsNone(r.ask(DATA['deep']).best)
        r.retract('v')
        self.assertEqual(r.ask(DATA['deep']).best,T)
        r.retract('embedding')
        self.assertIsNone(r.ask(DATA['deep']).best)

    def test_no_truncation_into_a_winner(self):
        r = train(budget=1)
        e = r.snapshot().analyze(DATA['deep'].split('.')[0])
        self.assertTrue(e.pending)
        self.assertTrue(e.exhausted)
        self.assertIsNone(r.ask(DATA['deep']).best)

    def test_repeated_and_independent_programs_match_enumeration(self):
        # Enumerate the two independent latent codes, reusing a sampled code
        # at every occurrence of its block. This is an oracle for the solver.
        from collections import defaultdict
        from itertools import product
        from math import prod
        from cemm_lightsaber.learning import posterior
        from cemm_lightsaber.situation import Program
        r = train(.1)
        for key in ('mixed','cross','other','combined','contrast'):
            p = r.ask(DATA[key])
            steps = p.validation.reconstruction[2].steps
            blocks = tuple(dict.fromkeys(s.block for s in steps))
            choices = []
            for block in blocks:
                rows = r.snapshot().views['effects'][block]
                codes = tuple(c for c,_ in next(iter(rows.values()))[1])
                joint = posterior(rows,codes).component_of('program').joint
                choices.append([(c,w) for (c,),w in joint.items()])
            expected = defaultdict(float)
            for world in product(*choices):
                ops = dict(zip(blocks,world))
                state = {}
                for step in steps:
                    inputs = tuple(state.get(k,v) for k,v in zip(step.targets, step.before))
                    outputs = Program(*ops[step.block][0]).apply(replace(step,before=inputs))
                    state.update(zip(step.targets,outputs))
                expected[state[p.request.owner]] += prod(w for _,w in world)
            self.assertAlmostEqual(sum(expected.values()), 1)
            for value, weight in expected.items():
                self.assertAlmostEqual(p.score(value),weight,places=12)

    def test_temporal_composition_and_observed_reset(self):
        r = train()
        for name,value in [('repeat',V),('mixed',M),('rev',Z),('reset',V),
                           ('noise',M),('combined',M)]:
            with self.subTest(name=name):
                p = r.ask(DATA[name])
                self.assertEqual(p.best, value)
                self.assertEqual(p.best,r.forecast(p.request.prefix, *p.request.path, p.request.owner).best)
                self.assertFalse(p.validation.open_dependencies)
        for name in ('gap','unknown'):
            self.assertIsNone(r.ask(DATA[name]).best)

    def test_cross_object_dependency_and_order(self):
        r = train()
        for name, expected in [('cross',M),('other',T),('cross_swap',P)]:
            with self.subTest(name=name):
                p = r.ask(DATA[name])
                self.assertEqual(p.best, expected)
        p = r.ask(DATA['cross'])
        self.assertEqual(p.observation_roots, {'write','copy'})
        r.retract('write')
        self.assertIsNone(r.ask(DATA['cross']).best)

    def test_one_shared_program_variable_per_construction(self):
        r = train(.1)
        p = r.ask(DATA['contrast'])
        self.assertAlmostEqual(p.score(U), 19/21)
        self.assertAlmostEqual(p.score(M), 1/21)
        self.assertAlmostEqual(p.score(P), 1/21)
        self.assertEqual(p.observation_roots, {'write'})
        r.ingest(DATA['lessons']['write'], root='copy2', family='write')
        self.assertAlmostEqual(r.ask(DATA['contrast']).score(U), 19/21)

    def test_gaps_and_long_chains(self):
        r = train(.1)
        intro, first, second, question = DATA['contrast'].split('. ')
        text = '. '.join([intro] + [first, second]*20)
        p = r.ask(text + '. ' + question)
        self.assertEqual(p.best, U)
        self.assertEqual(len(p.validation.reconstruction[2].steps), 40)
        self.assertEqual(r.interpret(text).best, p.best)
        self.assertAlmostEqual(p.score(U), 19/21)

    def test_embedded_question_constraints_use_source_evidence(self):
        r = train()
        statement, question = DATA['deep'].split('. ')
        query = DATA['both'].rsplit('. ', 1)[1]
        operand = statement.split(' ', 2)[2]
        self.assertEqual(r.ask(statement + '. ' + query.replace(X,operand)).best, N)
        self.assertIsNone(r.ask(statement + '. ' + query.replace(X,operand.replace(T,M))).best)
        self.assertIsNone(r.ask(statement + '. ' + query.replace(X,operand.replace(Z,T))).best)

    def test_embedding_inside_an_event_and_a_new_predicate(self):
        r = train()
        p = r.ask(DATA['wrapped'])
        self.assertEqual(p.best,M)
        facts,_,chain = p.validation.reconstruction
        self.assertEqual([(k,v) for _,_,k,v in facts],[(X,Y),(Y,Z)])
        self.assertEqual(chain.steps[0].before,(Y,))
        self.assertEqual(p.observation_roots, {'embedding','write','preserve'})
        self.assertEqual(r.ask(DATA['projected']).best, Z)
        self.assertIsNone(r.ask(DATA['foil']).best)
        r.retract('embedding')
        self.assertIsNone(r.ask(DATA['wrapped']).best)

    def test_correction_replay_and_forged_step(self):
        r = train()
        cut, journal = r.snapshot(), r.journal()
        p = r.ask(DATA['mixed'])
        self.assertEqual(p.best,M)
        self.assertEqual(p.observation_roots, {'write','preserve'})
        self.assertEqual(journal,r.journal())
        facts,links,chain = p.validation.reconstruction
        self.assertEqual(len(chain.steps),2)
        fake = replace(chain,steps=chain.steps[::-1])
        with self.assertRaises(ValueError):
            validate(cut,p.request,replace(p.solution,reconstruction=(facts,links,fake)),p.binding)
        r.correct('write',DATA['lessons']['reverse'],new_root='changed')
        self.assertEqual(r.ask(DATA['mixed']).best,P)
        self.assertEqual(Reader.replay(journal).ask(DATA['mixed']).best,M)
        self.assertEqual(validate(cut,p.request,p.solution,p.binding),p.validation)
        with self.assertRaises(ValueError):
            validate(r.snapshot(),p.request,p.solution,p.binding)
        self.assertEqual(r.semantic_snapshot(),Reader.replay(r.journal()).semantic_snapshot())
