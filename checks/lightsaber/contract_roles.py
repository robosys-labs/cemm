"""Role equality must carry source dependencies and survive arbitrary renaming."""
import json
from pathlib import Path
import unittest
from dataclasses import replace
from unittest.mock import patch

from cemm_lightsaber.facade import Reader
from cemm_lightsaber.algebra import Force
from cemm_lightsaber.validation import validate

D = json.loads((Path(__file__).parent/'roles/atomic.json').read_text())


def join(*keys):
    return ' '.join(D[x] for x in keys)


def trained(*docs):
    r = Reader(seed=())
    for i,doc in enumerate(docs):
        r.ingest(doc,root=str(i),family=str(i))
    return r


class SharedRoles(unittest.TestCase):
    def test_role_precedes_request(self):
        r = trained()
        source = join('actor','second')
        old = r.journal()
        chart = r.role_preview(source)
        links = [x for x in chart.links if x.value==D['name']]
        self.assertTrue(links)
        for a in links[0].ports:
            self.assertEqual(source[a.start:a.end],D['name'])
        p = r.ask(join('actor','second','query'))
        self.assertEqual(p.best,D['name'])
        self.assertEqual(r.journal(),old)
        self.assertEqual(len(p.binding.witnesses),2)
        self.assertEqual(p.validation,validate(r.snapshot(),p.request,p.solution,p.binding))
        bad = replace(p.binding,witnesses=p.binding.witnesses[:1])
        with self.assertRaises(ValueError):
            validate(r.snapshot(),p.request,replace(p.solution,bindings=(bad,)),bad)

    def test_new_context_changes_extent_without_moving_the_question_or_event(self):
        r = trained()
        for k,v in [('second','name'),('changed','short')]:
            self.assertEqual(r.ask(join('actor',k,'query')).best,D[v])
        for k in ('removed','actor'):
            self.assertNotEqual(r.ask(join('actor',k,'query')).best,D['name'])
        self.assertEqual(r.ask(join('second','actor','query')).best,D['name'])
        self.assertEqual(r.ask(join('other','patient','reverse')).best,D['patient_name'])

    def test_competitors_survive(self):
        p = trained().ask(join('actor','second','rival','query'))
        self.assertEqual({b.value for b in p.solution.bindings},{D['alternate'],D['name']})
        self.assertIsNone(p.best)

    def test_stored_revision_replay_and_isolation(self):
        r = trained(join('actor','second'))
        old = r.journal()
        self.assertEqual(r.ask(D['query']).best,D['name'])
        r.correct('0',join('actor','changed'),new_root='x')
        self.assertEqual(r.ask(D['query']).best,D['short'])
        self.assertEqual(Reader.replay(old).ask(D['query']).best,D['name'])
        self.assertEqual(Reader.replay(r.journal()).ask(D['query']).best,D['short'])
        r.retract('x')
        self.assertIsNone(r.ask(D['query']).best)
        self.assertNotEqual(trained(D['actor'],D['second']).ask(D['query']).best,D['name'])

    def test_no_training_from_hypothetical_frozen_or_quoted_material(self):
        for kwargs in (dict(force=Force(-1)),dict(learn=False),dict(force=Force(quotation='q'))):
            r = trained()
            r.ingest(join('actor','second'),root='r',family='f',**kwargs)
            self.assertIsNone(r.ask(D['query']).best)

    def test_opaque_relabeling(self):
        text = join('actor','second','query')
        for shift in (357,801):
            mapping = {ord(c):ord(c)+0x4e00+shift for c in set(text) if c.isalnum()}
            self.assertEqual(trained().ask(text.translate(mapping)).best,D['name'].translate(mapping))

    def test_learn_shared_role_across_new_assignments(self):
        r = trained(*D['role_pairs'])
        before = r.journal()
        for key,answer in zip(('missing_q','miss_inverse'),D['inherited']):
            p = r.ask(join('missing',key))
            self.assertEqual(p.estimate,answer)
            self.assertIn(('implicit',),p.validation.open_dependencies)
            self.assertIsNone(p.best)
            self.assertTrue({'0','1'} <= p.observation_roots)
        self.assertEqual(before,r.journal())
        self.assertIsNone(r.ask(join('independent','missing_q')).estimate)
        self.assertNotEqual(r.ask(join('different','missing_q')).estimate,D['inherited'][0])
        r.retract('0')
        self.assertNotEqual(r.ask(join('missing','missing_q')).best,D['inherited'][0])

    def test_missing_role_is_not_a_new_observation(self):
        r = trained(D['role_pairs'][0],D['negative'])
        p = r.ask(join('missing','missing_q'))
        self.assertIsNone(p.best)
        self.assertFalse(r.learning_events())

    def test_shared_port_participates_in_graph_before_query(self):
        r = trained(D['internal'],D['two'])
        trace = r.meaning_preview(D['third'])
        self.assertTrue(any(p.values[0]==D['result'] and not p.inverse for p in trace.pending))
        p = r.ask(join('third','chain'))
        self.assertEqual(p.best,D['result'])
        r.retract('1')
        self.assertIsNone(r.ask(join('third','chain')).best)

    def test_interrupted_referent_is_conditional(self):
        r = trained()
        p = r.ask(join('interrupted','gate'))
        self.assertEqual(p.estimate,D['agents'][0])
        self.assertIsNone(p.best)
        self.assertIn(('implicit',),p.validation.open_dependencies)
        q = r.ask(join('ambiguous','gate'))
        self.assertEqual(set(D['agents']),{b.value for b in q.solution.bindings})
        self.assertIsNone(q.estimate)

    def test_an_interrupted_boundary_stays_open_on_an_echo(self):
        p = trained().ask(join('collision','collision_q'))
        self.assertIsNone(p.best)
        self.assertIn(('boundary',),p.validation.open_dependencies)

    def test_graph_inverse_and_no_late_evidence(self):
        r = trained(D['internal'],D['two'])
        p = r.ask(join('third','chain_inverse'))
        self.assertEqual(p.best,D['isle'])
        head,bridge,*rest = D['third'].split('. ')
        prefix = '. '.join((head,*rest))
        self.assertIsNone(r.ask(prefix+' '+D['chain']).best)
        self.assertFalse(any(p.values[0]==D['result'] for p in r.meaning_preview(prefix).pending))
        self.assertTrue(p.validation.replay_trace)
