"""Behavioral contracts for source-local dependency recovery and entailment."""
import unittest
from copy import deepcopy
from cemm_grounded import Engine, Ref, Form, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.transitions import frame_entailments,frame_projections


def reader(e,text):
    s=ContinuousMeaning(e,situated=True,incremental=True);s.append(text);return s


def positive(a):
    return a['status']=='supported' or a['status']=='probable' and a.get('answer_status')=='supported'


class DependencyM115(unittest.TestCase):
    def test_open_actions_preserve_controller_and_independent_motion(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'Nora frints a box. She daxes a bag. She went to a room.')
            q='Did Nora go to a room?';a=s.converse(q)
            self.assertTrue(positive(a));self.assertEqual(a['status'],'probable')
            self.assertEqual(a['open_units'],[0,1]);self.assertFalse(a['support_verified']);self.assertFalse(a['committed'])
            self.assertFalse(positive(s.ask(q,mode='strict')))
            self.assertFalse(positive(s.converse('Did Nora open the box?')))
            self.assertFalse(e.w.events)
    def test_new_controller_does_not_certify_reference(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'Nora frints a box. Mira daxes a bag. She went home.')
            a=s.converse('Did Mira go home?')
            self.assertTrue(positive(a));self.assertEqual(a['status'],'probable')
            self.assertFalse(positive(s.ask('Did Mira go home?',mode='strict')))
            self.assertFalse(positive(s.converse('Did Nora go home?')))
            self.assertFalse(e.w.events)
    def test_unknown_landmark_does_not_erase_matrix_or_later_property(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A child opened a box near a zindle. The zindle was blue.')
            self.assertTrue(positive(s.converse('Did the child open a box?')))
            self.assertTrue(positive(s.converse('Was the zindle blue?')))
            self.assertFalse(positive(s.converse('Where was the box?')))
            self.assertFalse(e.w.events)
    def test_attachment_not_permission_to_erase_scope(self):
        with Engine(diagnostics=False) as e:
            for text in ('A child might open a box near a door.','A child did not open a box near a door.'):
                s=reader(e,text);self.assertFalse(positive(s.converse('Did the child open a box?')),text)
            self.assertFalse(e.w.events)
    def test_typed_destination_entails_motion_and_preserves_tense(self):
        with Engine(diagnostics=False) as e:
            for text,q in [('A child returned to a room.','Did the child go to a room?'),('A dog returned home.','Did the dog go home?')]:
                s=reader(e,text);self.assertTrue(positive(s.converse(q)),text)
                self.assertFalse(positive(s.converse(q.replace('Did','Does'))))
            self.assertFalse(e.w.events)
    def test_entailment_not_reversible_or_under_nonasserting_scope(self):
        with Engine(diagnostics=False) as e:
            for text,q in [('A child went to a room.','Did the child return to a room?'),('A child did not return to a room.','Did the child go to a room?'),('A child might return to a room.','Did the child go to a room?')]:
                s=reader(e,text);self.assertEqual(s.converse(q)['status'],'unknown',text)
            self.assertFalse(e.w.events)
    def test_object_return_preserves_existing_native_sense(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A child returned a box.')
            self.assertTrue(positive(s.converse('Did the child return a box?')))
            self.assertFalse(positive(s.converse('Did the child go to a box?')))
            self.assertFalse(e.w.events)
    def test_generic_entailment_contract_type_and_scope_guards(self):
        with Engine(diagnostics=False) as e:
            seed=deepcopy(e.w.seed);source=atom('return_to',subject=Ref('child','kind'),destination=Ref('room','kind'))
            goal=atom('go',subject=Ref('child','kind'),destination=Ref('room','kind'))
            self.assertIn(goal,frame_entailments(seed,source))
            self.assertNotIn(source,frame_entailments(seed,goal))
            self.assertIn(Form('past',(goal,)),frame_projections(seed,Form('past',(source,))))
            self.assertFalse(frame_projections(seed,Form('not',(source,))))
            seed['frames']['return_to']['entails']=[{'frame':'go','roles':{'subject':'destination','destination':'subject'}}]
            self.assertNotIn(goal,frame_entailments(seed,source));self.assertFalse(frame_entailments(seed,source))
