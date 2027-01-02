"""Interior roles, joint contexts and projected reports. No training question."""
from dataclasses import replace
import json
from pathlib import Path
import unittest

from cemm_lightsaber.algebra import Force
from cemm_lightsaber.facade import Reader
from cemm_lightsaber.validation import validate

D = json.loads((Path(__file__).parent/'context/controls.json').read_text())
R,L,M,LONG,V,W = D['vals']


def text(*names):
    return ' '.join(D[x] for x in names)


def read(*names):
    r = Reader(seed=())
    for n,k in enumerate(names):
        r.ingest(D[k],root=str(n),family=str(n))
    return r


class Interior(unittest.TestCase):
    def test_internal_question_uses_both_fixed_ends(self):
        r = read()
        for name,question,answer in [('fresh','open',D['people'][2]),('target','missing',M)]:
            p = r.ask(text(name,question))
            self.assertEqual(p.best,answer)
            row = p.solution.interpretation.options[0].row
            self.assertEqual(len(row.ports),3)
            a,b,c = row.ports
            self.assertLess(a.end,b.start)
            self.assertLess(b.end,c.start)
            self.assertEqual(p.request.prefix[b.start:b.end],answer)
            self.assertEqual(p.validation,validate(r.snapshot(),p.request,p.solution,p.binding))
        self.assertIsNone(r.ask(text('target','tautology')).best)
        self.assertIsNone(r.ask(text('intervene','missing')).best)

    def test_context_partiality_and_constraint(self):
        r = read()
        for q in ('moved','shift'):
            p = r.ask(text('fresh',q))
            self.assertEqual(p.estimate,D['people'][2])
            self.assertIsNone(p.best)
            self.assertTrue(p.validation.open_dependencies)
        self.assertIn(('form',),p.validation.open_dependencies)
        self.assertNotEqual(r.ask(text('fresh','absent')).estimate,D['people'][2])

    def test_joint_alternatives_and_copy(self):
        r = read()
        p = r.ask(D['open_clash'])
        self.assertEqual({b.value for b in p.solution.bindings},{V,W})
        self.assertIsNone(p.estimate)
        self.assertIsNone(p.best)
        self.assertEqual(r.ask(text('repeated','missing')).best,V)
        self.assertIsNone(Reader(seed=(),budget=1).ask(text('multi','missing')).best)


class Projections(unittest.TestCase):
    def test_prediction_before_report(self):
        r = read('opaque')
        history = r.journal()
        f = r.role_preview(D['target']).reports
        self.assertTrue(any(x.arguments==(R,M) for x in f))
        for q,v in [('query',R),('reverse',M)]:
            p = r.ask(text('target',q))
            self.assertEqual(p.estimate,v)
            self.assertIsNone(p.best)
            self.assertIn(('correspondence',),p.validation.open_dependencies)
            self.assertTrue(0 < p.score(v) < 1)
            self.assertGreater(p.score(None),0)
            self.assertIn('0',p.observation_roots)
            self.assertEqual(len(p.binding.witnesses),3)
            self.assertEqual(p.validation,validate(r.snapshot(),p.request,p.solution,p.binding))
        self.assertEqual(history,r.journal())
        self.assertFalse(r.learning_events())
        self.assertEqual(r.ask(text('multi','multi_query')).estimate,R)
        self.assertIsNone(r.ask(text('different','query')).estimate)

    def test_switch_just_the_observation(self):
        for name,answer in [('opaque',R),('opposite',L)]:
            r = read(name)
            self.assertEqual(r.ask(text('target','query')).estimate,answer)
        for name,val in zip(('example','swapped'),D['people']):
            r = read(name)
            p = r.ask(text('fresh','ask'))
            self.assertEqual(p.estimate,val)
            self.assertIsNone(p.best)
        self.assertEqual(read('example').ask(text('fresh','inverse')).estimate,D['people'][2])

    def test_denial_and_retrospective_scope(self):
        for options in [dict(learn=False),dict(force=Force(-1)),dict(force=Force(quotation='u'))]:
            r = read()
            r.ingest(D['opaque'],root='z',family='z',**options)
            self.assertIsNone(r.ask(text('target','query')).estimate)
        self.assertIsNone(read().ask(text('target','opaque','query')).estimate)
        r = read()
        self.assertEqual(r.ask(text('opaque','target','query')).estimate,R)
        self.assertFalse(r.learning_events())
        self.assertIsNone(r.ask(text('target','query')).estimate)
        self.assertIsNone(read('opaque').ask(text('intervene','query')).estimate)

    def test_family_conflict_and_replay(self):
        r = read('opaque')
        q = text('target','query')
        cut = r.snapshot()
        orig = r.ask(q)
        self.assertEqual(orig.estimate,R)
        before = r.journal()
        r.ingest(D['opaque'],root='echo',family='0')
        self.assertAlmostEqual(orig.score(R),r.ask(q).score(R))
        r.retract('echo')
        r.ingest(D['opposite'],root='t',family='o')
        p = r.ask(q)
        self.assertIsNone(p.estimate)
        self.assertAlmostEqual(p.score(R),p.score(L))
        self.assertGreater(p.score(L),0)
        r.retract('t')
        self.assertAlmostEqual(r.ask(q).score(R),orig.score(R))
        r.correct('0',D['opposite'],new_root='s')
        self.assertEqual(r.ask(q).estimate,L)
        r.retract('s')
        self.assertIsNone(r.ask(q).estimate)
        self.assertEqual(Reader.replay(before).ask(q).estimate,R)
        self.assertEqual(validate(cut,orig.request,orig.solution,orig.binding),orig.validation)
        with self.assertRaises(ValueError):
            validate(r.snapshot(),orig.request,orig.solution,orig.binding)

    def test_no_event_selection_by_position_or_question(self):
        r = read('opaque')
        p = r.ask(text('decoy','query'))
        self.assertIsNone(p.estimate)
        self.assertGreater(p.score(R),0)
        measured = r.ask(text('unknown','query'))
        self.assertEqual(measured.best,D['unknown'].split()[-3])
        self.assertNotEqual(measured.best,R)
        self.assertFalse(measured.validation.open_dependencies)
        self.assertIsNone(read('target').ask(D['query']).estimate)

    def test_relabel_every_token(self):
        source,probe = D['opaque'],text('target','query')
        for offset in (0x4100,0x5800):
            tr = {ord(c):offset+ord(c) for c in source+probe if c.isalnum()}
            r = read()
            r.ingest(source.translate(tr),root='j',family='a')
            p = r.ask(probe.translate(tr))
            self.assertEqual(p.estimate,R.translate(tr))
            self.assertIsNone(p.best)
            bad = replace(p.binding,witnesses=p.binding.witnesses[:-1])
            with self.assertRaises(ValueError):
                validate(r.snapshot(),p.request,replace(p.solution,bindings=(bad,)),bad)

    def test_surprise_is_evidence_and_absence_is_not(self):
        q = text('target','query')
        r = read('opaque')
        prior = r.ask(q)
        self.assertEqual(prior.estimate,R)
        r.ingest(D['untouched'],root='x',family='second')
        self.assertAlmostEqual(prior.score(R),r.ask(q).score(R))
        r.correct('x',D['unpredicted'],new_root='y')
        surprised = r.ask(q)
        self.assertLess(surprised.score(R),prior.score(R))
        self.assertAlmostEqual(surprised.score(R),surprised.score(None))
        self.assertIsNone(surprised.estimate)
        self.assertIn('y',surprised.observation_roots)
        r.correct('y',D['foreign'],new_root='z')
        self.assertGreater(r.ask(q).score(R),prior.score(R))
        r.retract('z')
        self.assertAlmostEqual(prior.score(R),r.ask(q).score(R))

    def test_prefix_precedes_feedback(self):
        r = read('opaque')
        prefix = r.role_preview(D['withheld']).reports
        self.assertTrue(prefix)
        for k in ('seen','wrong'):
            observed = r.role_preview(text('withheld',k)).reports
            actual = [(b.arguments,b.assignment) for b in observed
                      if b.address.start==prefix[0].address.start]
            self.assertEqual(actual,[(b.arguments,b.assignment) for b in prefix])
        self.assertFalse(r.learning_events())

    def test_an_independently_aligned_form_can_reopen_an_interior_port(self):
        q = text('target','alternative')
        self.assertIsNone(read().ask(q).estimate)
        r = read('translation')
        p = r.ask(q)
        self.assertEqual(p.estimate,M)
        self.assertIsNone(p.best)
        self.assertIn(('equivalence',),p.validation.open_dependencies)
        self.assertIn('0',p.observation_roots)
        self.assertEqual(p.estimate,read().ask(text('translation','target','alternative')).estimate)
        self.assertIsNone(read().ask(D['late']).estimate)
        r.correct('0',D['opposite_order'],new_root='z')
        self.assertIsNone(r.ask(q).estimate)
        r.retract('z')
        self.assertIsNone(r.ask(q).estimate)
