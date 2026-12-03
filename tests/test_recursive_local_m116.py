"""Dependency-local source meaning: preserve ownership, evidence and scope."""
import tempfile
import unittest
from pathlib import Path
from cemm_grounded import Engine, Ref, Form, atom
from cemm_grounded.model import decode
from cemm_grounded.grounding import atoms
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.situations import grounded_subtrees
from cemm_grounded.transitions import frame_projections


def reader(e,text,**kw):
    r=ContinuousMeaning(e,situated=True,incremental=True,**kw)
    r.append(text);return r


def roots(r,index=-1):
    return [decode(a['content']) for a in r.inspect()['units'][index]['alternatives'] if a['provider']=='native_graph']


class RecursiveLocalM116(unittest.TestCase):
    def test_independent_past_properties_survive_unknown_sibling(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A box was blue and driff.')
            a=r.converse('Was the box blue?');self.assertEqual(a['status'],'supported');self.assertTrue(a['native_answer']['proof_verified'])
            a=r.converse('Was the box driff?');self.assertEqual(a['status'],'partial_description');self.assertTrue(a['matches_description']);self.assertFalse(a['support_verified'])
            self.assertEqual(r.converse('Is the box blue?')['status'],'unknown')
            self.assertFalse(e.w.events)
    def test_temporal_subordinate_preserves_existing_identity(self):
        with Engine(diagnostics=False) as e:
            for connector in ('As','When','While'):
                for matrix in ('the child frinted a bag','she frinted a bag'):
                    r=reader(e,f'A child had a box. {connector} the box was blue and warm, {matrix}.')
                    ref=decode(r.describe('box')['reference'])
                    for q in ('Was the box blue?','Was the box warm?'):
                        a=r.converse(q);self.assertEqual(a['status'],'supported',(connector,matrix,a));self.assertTrue(a['native_answer']['proof_verified'])
                        self.assertEqual(dict(decode(a['native_answer']['query']).args[0].roles)['subject'],ref)
                    self.assertEqual(r.converse('Is the box blue?')['status'],'unknown')
                    self.assertFalse(e.w.events)
    def test_entirely_open_historical_descriptors_are_partial_not_taxonomy(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A child had a box. As the box was driff and clisty, she frinted a bag.')
            for prop in ('driff','clisty'):
                a=r.converse(f'Was the box {prop}?');self.assertEqual(a['status'],'partial_description');self.assertTrue(a['matches_description'])
                self.assertFalse(a['support_verified']);self.assertFalse(a['committed'])
                self.assertEqual(r.ask(f'Was the box {prop}?',mode='strict')['status'],'unknown')
                self.assertEqual(r.converse(f'Is the box {prop}?')['status'],'unknown')
            self.assertFalse(e.w.events);self.assertFalse(e.records)
    def test_nonfactive_and_ambiguous_scope_not_projected(self):
        with Engine(diagnostics=False) as e:
            for source,q in [('If the box was blue and warm, she frinted a bag.','Was the box warm?'),('As if the box was blue and warm, she frinted a bag.','Was the box warm?'),('While the box is blue and warm, she frints a bag.','Is the box warm?')]:
                r=reader(e,'A child had a box. '+source);self.assertEqual(r.converse(q)['status'],'unknown',source)
            for text in ('A box was blue or warm.','A box might be blue and warm.'):
                r=reader(e,text);self.assertEqual(r.converse('Was the box blue?')['status'],'unknown');self.assertEqual(r.converse('Is the box blue?')['status'],'unknown')
            r=reader(e,'A box was blue. A box was cold. As the box was blue and warm, she frinted a bag.')
            self.assertEqual(r.converse('Was the box warm?')['status'],'unknown');self.assertFalse(e.w.events)
    def test_signed_past_and_recursive_native_projection(self):
        with Engine(diagnostics=False) as e:
            ref=Ref('box','kind');blue=atom('state',subject=ref,dimension='color',value=Ref('blue','color'))
            warm=atom('state',subject=ref,dimension='thermal_level',value=Ref('warm','thermal_level'))
            unknown=atom('unresolved_property',subject=ref,surface='driff')
            past=lambda n:Form('past',(n,))
            signed=Form('not',(warm,));nested=past(Form('and',(blue,Form('and',(signed,unknown)))))
            self.assertIn((past(blue),False),grounded_subtrees(nested));self.assertIn((past(signed),False),grounded_subtrees(nested))
            self.assertNotIn((blue,False),grounded_subtrees(nested));self.assertNotIn((past(warm),False),grounded_subtrees(nested))
            proj=frame_projections(e.w.seed,past(Form('and',(blue,signed))))
            self.assertIn(past(blue),proj);self.assertIn(past(signed),proj);self.assertNotIn(blue,proj);self.assertNotIn(past(warm),proj)
            for scope in ('not','possible','or'):
                term=past(Form(scope,(blue,unknown) if scope=='or' else (Form('and',(blue,unknown)),)))
                self.assertNotIn((past(blue),False),grounded_subtrees(term));self.assertNotIn(past(blue),frame_projections(e.w.seed,term))
    def test_nested_markers_keep_competing_compositions(self):
        with Engine(diagnostics=False) as e:
            r=reader(e,'A child opened a box. The child glents from the top of the old cabinet to the bottom of the blue shelf.')
            nodes=roots(r);attachments=[a for n in nodes for a in atoms(n) if a.predicate=='unresolved_fragment' and dict(a.roles).get('reason')=='marked_argument_attachment']
            self.assertTrue(attachments);tree=dict(attachments[0].roles)['content'];self.assertEqual(tree.op,'or');self.assertEqual(len(tree.args),4)
            shapes={tuple(dict(p.roles)['marker'] for p in (branch.args if isinstance(branch,Form) else (branch,))) for branch in tree.args}
            self.assertEqual(shapes,{('from','of','to','of'),('from','to','of'),('from','of','to'),('from','to')})
            nested=[a for a in atoms(tree) if a.predicate=='unresolved_fragment' and dict(a.roles).get('reason')=='nested_nominal_relation_open']
            self.assertTrue(nested)
            for a in nested:
                fields=dict(a.roles);self.assertIn('of',fields['surface']);self.assertIn('start',fields);self.assertIn('end',fields)
            self.assertEqual(r.converse('What does the child glent?')['status'],'unknown');self.assertFalse(e.w.events)
    def test_revision_and_reopen_keep_source_relative_projections(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/'knowledge.sqlite'
            with Engine(db,diagnostics=False) as e:
                r=reader(e,'A child had a box. While the box was blue and warm, she frinted a bag.',source_id='passage')
                self.assertEqual(r.converse('Was the box blue?')['status'],'supported');ref=r.describe('box')['reference']
            with Engine(db,diagnostics=False) as e:
                r=ContinuousMeaning(e,situated=True,incremental=True,source_id='passage')
                self.assertEqual(r.describe('box')['reference'],ref);self.assertEqual(r.converse('Was the box warm?')['status'],'supported')
                r.replace('A child had a box. While the box was gray and cold, she frinted a bag.')
                self.assertEqual(r.describe('box')['reference'],ref);self.assertEqual(r.converse('Was the box gray?')['status'],'supported');self.assertNotEqual(r.converse('Was the box blue?')['status'],'supported')
                self.assertFalse(e.w.events);self.assertFalse(e.records)
