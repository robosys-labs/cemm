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
        self.assertIsNone(r.ask(DATA['deep']).best)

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
