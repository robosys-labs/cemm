"""Source-only regression contrasts for open path synthesis."""
from dataclasses import replace
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from cemm_lightsaber.algebra import Force
from cemm_lightsaber.facade import Reader
from cemm_lightsaber.validation import validate

D = json.loads((Path(__file__).parent/'synthesis'/'atomic.json').read_text())
A, B, C, E, X, Y = D['output']


def read(*docs):
    r = Reader(seed=())
    for n, doc in enumerate(docs):
        r.ingest(doc, root=str(n), family=str(n))
    return r


def ask(r, story, question):
    return r.ask(D[story] + '\n' + D[question])


class GraphDiscovery(unittest.TestCase):
    def test_no_construction_in_memory_and_ablation(self):
        r = read()
        self.assertIsNone(ask(r,'third','forward').estimate)
        self.assertIsNone(ask(read(D['unrelated']), 'third', 'forward').estimate)
        first = read(D['first'])
        tentative = ask(first,'third','forward')
        self.assertEqual(tentative.estimate, E)
        self.assertIsNone(tentative.best)
        self.assertTrue(tentative.validation.open_dependencies)
        from cemm_lightsaber import synthesis
        r = read(D['first'],D['second'])
        with patch.object(synthesis, 'extend', side_effect=lambda *a: a[-1]):
            self.assertIsNone(ask(r,'third','forward').estimate)
        self.assertEqual(ask(r,'third','forward').best, E)

    def test_discovery_is_before_question_and_before_outcome(self):
        r = read(D['first'],D['second'])
        journal = r.journal()
        trace = r.meaning_preview(D['third'])
        p, = [p for p in trace.pending if p.values == (A,E)]
        self.assertEqual(len(p.path.steps),3)
        self.assertEqual(len(p.examples),2)
        self.assertFalse(p.inverse)
        for k, v in (('next', True), ('wrong', False)):
            observed = r.meaning_preview(D['third']+' '+D[k])
            t, = [t for t in observed.trials if t.prediction.frozen == p.frozen]
            self.assertEqual(t.matched, v)
            self.assertLessEqual(max(e.address.end for e in p.path.witnesses),
                                 t.observation.address.start)
            self.assertNotIn(t.observation.witness, t.prediction.support)
        self.assertEqual(r.journal(),journal)

    def test_forward_inverse_and_all_dependencies(self):
        r = read(D['first'],D['second'])
        for query,value in [('forward',E),('reverse',A)]:
            p = ask(r,'third',query)
            self.assertEqual(p.best,value)
            self.assertEqual(len(p.binding.witnesses),11)
            self.assertEqual(p.validation,validate(r.snapshot(), p.request,p.solution,p.binding))
            self.assertEqual(p.validation.observation_channels,{'exposure','passage'})
            self.assertFalse(r.learning_events())
            with self.assertRaises(ValueError):
                validate(r.snapshot(),p.request,p.solution,replace(p.binding,witnesses=()))
        inline = read().ask(' '.join(D[k] for k in ('first','second','third','reverse')))
        self.assertEqual(inline.best,A)
        self.assertEqual(inline.validation.observation_channels,{'passage'})

    def test_recover_an_unobserved_internal_link_as_a_possibility(self):
        r = read(D['first'],D['second'])
        old = r.journal()
        for query,value in [('middle',C),('other',B)]:
            p = ask(r,'partial',query)
            self.assertEqual(p.estimate,value)
            self.assertIsNone(p.best)
            self.assertIn(('abduction',),p.validation.open_dependencies)
        self.assertEqual(r.journal(),old)
        self.assertIsNone(r.ask(D['middle']).estimate)

    def test_uncertainty_scope_and_identity(self):
        r = read(D['first'],D['second'])
        p = ask(r,'collision','forward')
        self.assertIsNone(p.best)
        self.assertEqual({b.value for b in p.solution.bindings},{E,X})
        for k in ('swap','order'):
            self.assertIsNone(ask(r,k,'forward').estimate)
        r.ingest(D['split'][0], root='2', family='2')
        self.assertIsNone(r.ask(D['split'][1]+' '+D['forward']).estimate)

    def test_correction_replay_copy_and_withdrawal(self):
        r = read(D['first'],D['second'])
        old = r.journal()
        r.correct('1',D['broken'],new_root='2')
        self.assertIsNone(ask(r,'third','forward').best)
        self.assertEqual(ask(Reader.replay(old),'third','forward').best,E)
        r.correct('2',D['again'],new_root='3')
        self.assertEqual(ask(r,'third','forward').best,E)
        self.assertEqual(r.meaning_preview(D['third']),
                         Reader.replay(r.journal()).meaning_preview(D['third']))
        r.retract('3')
        self.assertIsNone(ask(r,'third','forward').best)
        r.retract('0')
        self.assertIsNone(ask(r,'third','forward').estimate)
        self.assertIsNone(ask(read(D['first'],D['first']),'third','forward').best)

    def test_signed_and_unlearnable_exposures(self):
        for options in (dict(force=Force(-1)),dict(learn=False),dict(force=Force(quotation='q'))):
            r = read()
            r.ingest(D['first'],root='0',family='0',**options)
            self.assertIsNone(ask(r,'third','forward').estimate)

    def test_opaque_reversed_edges_and_variable_depth(self):
        a,b,c,q1,q2,v1,v2 = D['opaque']
        r = read(a,b)
        for q,expected in ((q1,v1),(q2,v2)):
            self.assertEqual(r.ask(c+' '+q).best, expected)
        self.assertEqual(ask(read(),'reuse','repeated').best,D['end'])

    def test_page_resume_preserves_prior_frontier(self):
        r = read(D['first'],D['second'])
        complete = r.meaning_preview(D['third'])
        partial = r.meaning_preview(D['third'], work=1)
        self.assertTrue(partial.checkpoint)
        self.assertFalse(partial.complete)
        more = partial.resume(10000)
        self.assertEqual(complete.pending,more.pending)
        self.assertEqual(complete.trials,more.trials)
        self.assertTrue(more.complete)
        self.assertFalse(partial.complete)

    def test_earlier_reversed_alias_reopens_path(self):
        r = read(D['first'],D['second'])
        self.assertIsNone(ask(r,'changed','forward').estimate)
        r.ingest(D['aliases'],root='links',family='other')
        p = ask(r,'changed','forward')
        self.assertEqual(p.best,E)
        self.assertIn('links',p.observation_roots)
        self.assertEqual(ask(r,'changed','reverse').best,A)
        r.retract('links')
        self.assertIsNone(ask(r,'changed','forward').estimate)

    def test_partial_alignment_keeps_unexplained_material(self):
        r = read(D['extra'])
        p = ask(r,'third','forward')
        self.assertEqual(p.estimate,E)
        self.assertIn(('residual',),p.validation.open_dependencies)
        self.assertIsNone(p.best)

    def test_disagreement_is_not_a_second_confirmation(self):
        r = read(D['first'],D['second'])
        t = r.meaning_preview(D['unsupported'])
        self.assertTrue(any(not trial.matched for trial in t.trials))
        self.assertFalse(any(p.values==(A,E) for p in t.pending))
        self.assertEqual(ask(r,'unsupported','forward').best,Y)

    def test_repeated_source_does_not_supply_prediction_credit(self):
        r = read(D['first'],D['first'])
        self.assertFalse(r.meaning_preview(D['third']).trials)
        r.ingest(D['second'],root='2',family='0')
        trace = r.meaning_preview(D['third'])
        self.assertEqual(len(trace.trials),1)
        original = read(D['first'],D['second']).meaning_preview(D['third'])
        self.assertEqual([p.weights for p in original.pending if p.values==(A,E)],
                         [p.weights for p in trace.pending if p.values==(A,E)])

    def test_empty_inline_chart_cannot_inherit_a_remote_binding(self):
        r = read(D['first'],D['second'],D['third'])
        self.assertEqual(r.ask(D['forward']).best, E)
        self.assertIsNone(r.ask(C+'. '+D['forward']).estimate)
