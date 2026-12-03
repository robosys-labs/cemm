"""Behavioral transfer checks for native morphology, narrative and paraphrase."""
import tempfile
import unittest
from pathlib import Path
from cemm_grounded import Engine, Ref, Form, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.world import Gap


def reader(engine,text='',**kw):
    s=ContinuousMeaning(engine,situated=True,incremental=True,**kw)
    if text:s.append(text)
    return s


def supported(answer):
    return answer['status']=='supported' or answer['status']=='probable' and answer.get('answer_status')=='supported'


class NarrativeM114(unittest.TestCase):
    def test_pending_paradigm_correction_withdrawal_and_reopening(self):
        with tempfile.TemporaryDirectory() as d:
            path=str(Path(d)/'journal.sqlite')
            with Engine(path,diagnostics=False) as e:
                s=reader(e,'A child clent a box. The box was blue.',source_id='narrative')
                self.assertFalse(supported(s.converse('Did the child glent the box?')))
                self.assertIn('clent',s.teach('clent is the past tense of glent.')['lesson']['pending_definitions'])
                s.teach('glent means to open.')
                self.assertTrue(supported(s.converse('Did the child open the box?')))
                self.assertTrue(supported(s.converse('Did the child glent the box?')))
                self.assertFalse(supported(s.converse('Does the child glent the box?')))
                self.assertTrue(supported(s.converse('Was the box blue?')))
                self.assertFalse(e.w.events)
            with Engine(path,diagnostics=False) as e:
                s=reader(e,source_id='narrative')
                self.assertTrue(supported(s.converse('Did the child open the box?')))
                s.teach('clent is the past tense of close.',correct=True)
                self.assertFalse(supported(s.converse('Did the child open the box?')))
                self.assertTrue(supported(s.converse('Did the child close the box?')))
                e.withdraw_lesson('clent')
                self.assertFalse(supported(s.converse('Did the child close the box?')))
                self.assertTrue(supported(s.converse('Was the box blue?')))
                self.assertFalse(e.w.events)
    def test_paradigm_is_not_inferred_by_spelling_and_does_not_create_events(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A child blent a box.')
            self.assertFalse(supported(s.converse('Did the child open the box?')))
            s.teach('blent is the past tense of open.')
            self.assertTrue(supported(s.converse('Did the child open the box?')))
            self.assertFalse(supported(s.converse('Does the child open the box?')))
            with self.assertRaises(Gap):s.teach('blent is the past tense of close.')
            with self.assertRaises(Gap):s.teach('brent is the past tense of opened.')
            self.assertFalse(e.w.events)
    def test_explicit_auxiliary_owns_unknown_action_tense(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A child did clent a box. The box is blue.')
            self.assertEqual(s.converse('What did the child clent?')['status'],'partial_description')
            self.assertFalse(supported(s.converse('What does the child clent?')))
            self.assertEqual(s.ask('What did the child clent?',mode='strict')['status'],'unknown')
            self.assertTrue(supported(s.converse('Is the box blue?')))
            self.assertFalse(e.w.events)
    def test_sequence_preserves_past_and_not_present(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A child opened a box. Then the child closed the box. Afterwards the child went to a room.')
            for q in ('Did the child open the box?','Did the child close the box?','Did the child go to a room?'):
                self.assertTrue(supported(s.converse(q)),q)
            self.assertFalse(supported(s.converse('Does the child close the box?')))
            self.assertFalse(e.w.events)
    def test_unmarked_destination_continuity(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A dog once had a bone. Then the dog went home.')
            self.assertTrue(supported(s.converse('Did the dog have a bone?')))
            self.assertTrue(supported(s.converse('Did the dog go home?')))
            self.assertFalse(supported(s.converse('Does the dog go home?')))
    def test_modal_boundary_is_not_erased_by_sequence(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A child might open a box. Then the child opened a door.')
            self.assertFalse(supported(s.converse('Did the child open the box?')))
            self.assertTrue(supported(s.converse('Did the child open the door?')))
            self.assertFalse(e.w.events)
    def test_contrast_positive_and_negative_are_owned_independently(self):
        with Engine(diagnostics=False) as e:
            for join in ('and',', but'):
                s=reader(e,f'A child opened a box {join} the child did not close the box. The box was blue.')
                self.assertTrue(supported(s.converse('Did the child open the box?')))
                self.assertEqual(s.converse('Did the child close the box?')['status'],'denied')
                self.assertTrue(supported(s.converse('Was the box blue?')))
            self.assertFalse(e.w.events)
    def test_negative_sibling_does_not_introduce_positive_event(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A child opened a box and a dog did not open a door.')
            self.assertFalse(supported(s.converse('Did a dog open a door?')))
            self.assertFalse(e.w.events)
    def test_owned_part_paraphrases_share_native_address(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A machine has a screen. The screen is blue.')
            for q in ('Is the screen of the machine blue?',"Is the machine's screen blue?",'Is the machine’s screen blue?'):
                self.assertTrue(supported(s.converse(q)),q)
            self.assertFalse(supported(s.converse('Is the machine blue?')))
            self.assertFalse(supported(s.converse('Is the screen of the dog blue?')))
    def test_universal_classification_projects_one_way(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'Every glinter is a device. A glinter is warm.')
            for q in ('Is every glinter a device?','Is a glinter a device?','Are glinters devices?'):
                self.assertTrue(supported(s.converse(q)),q)
            self.assertTrue(supported(s.ask_meaning(atom('isa',subject=Ref('glinter','kind'),kind=Ref('device','kind')))))
            self.assertFalse(supported(s.converse('Are devices glinters?')))
    def test_existential_negative_conditional_not_universal(self):
        with Engine(diagnostics=False) as e:
            for text in ('Some glinter is a device.','No glinter is a device.','If a child is warm, every glinter is a device.'):
                s=reader(e,text)
                self.assertFalse(supported(s.converse('Is a glinter a device?')),text)
    def test_disputed_universal_classification_keeps_both_signs(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'Every glinter is a device. No glinter is a device.')
            self.assertEqual(s.converse('Is a glinter a device?')['status'],'conflict')
    def test_same_form_does_not_inherit_a_siblings_past(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A child opened a box and children shut boxes.')
            self.assertFalse(supported(s.converse('Did the child close the box?')))
            s=reader(e,'A child opened a box and the child did shut the box.')
            self.assertTrue(supported(s.converse('Did the child close the box?')))
    def test_extended_narrative_uses_retained_participants(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A child had a box. The box was blue. The child went to a room. A machine was warm. The child opened the box. The box was closed. The child closed the box. The box was cold.')
            for q in ('Did the child have the box?','Was the box blue?','Did the child go to a room?','Did the child open the box?','Did the child close the box?','Was the box cold?'):
                self.assertTrue(supported(s.converse(q)),q)
            self.assertFalse(supported(s.converse('Is the box cold?')))
            self.assertFalse(e.w.events)
