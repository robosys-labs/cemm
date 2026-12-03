"""Invariants for one learning journal and continuously revisable comprehension.
No expected candidate count, ranking score, exact decoder path, or old corpus
accuracy is a gate. Only semantic evidence, revocation and reuse are tested.
"""
import tempfile
import unittest
from pathlib import Path
from cemm_grounded import Engine, Gap
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.grounding import digest


def reader(e):return ContinuousMeaning(e,relational_composition=True,incremental=True)
def positive(a):return a.get('status')=='supported' or a.get('status')=='probable' and a.get('answer_status')=='supported'


class AdaptiveMeaning(unittest.TestCase):
    def test_gap_is_source_owned_and_deduplicated(self):
        with Engine(diagnostics=False) as e:
            s=reader(e);s.append('A device is velty. A container is velty.')
            n=next(n for n in s.learning_needs() if n['surface']=='velty')
            self.assertEqual(n['kind'],'property');self.assertEqual({u['unit'] for u in n['sources']},{0,1})
            self.assertFalse(positive(s.converse('Is the device warm?')))
            self.assertNotIn('velty',e.seed['properties'])
            s.teach('velty means warm');self.assertTrue(positive(s.converse('Is the device warm?')))
            self.assertTrue(positive(s.converse('Is the container warm?')))

    def test_correction_revises_retained_readers_once(self):
        with Engine(diagnostics=False) as e:
            s=reader(e);s.append('A device is gray and velty.')
            s.teach('velty means warm');other=reader(e);other.append('A box is velty.')
            self.assertTrue(positive(other.converse('Is the box warm?')))
            seq=e.seq;original=s.text
            s.teach('velty means cold',correct=True)
            self.assertEqual(e.seq,seq+1);self.assertEqual(s.text,original)
            for session,noun in [(s,'device'),(other,'box')]:
                self.assertTrue(positive(session.converse(f'Is the {noun} cold?')))
                self.assertFalse(positive(session.converse(f'Is the {noun} warm?')))
                self.assertEqual(session.inspect()['work']['units_generated'],0)
            self.assertTrue(positive(s.converse('Is the device gray?')))

    def test_action_correction_durable_and_withdrawn(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'journal.db'
            with Engine(db,diagnostics=False) as e:
                s=reader(e);s.append('A container frints water.')
                s.teach('frints means contains');self.assertTrue(positive(s.converse('Does a container contain water?')))
                s.teach('frints means uses',correct=True);self.assertTrue(positive(s.converse('Does a container use water?')))
                self.assertFalse(positive(s.converse('Does a container contain water?')))
            with Engine(db,diagnostics=False) as e:
                s=reader(e);s.append('A box frints food.');self.assertTrue(positive(s.converse('Does a box use food?')))
                self.assertFalse(positive(s.converse('Does a box contain food?')))
                e.withdraw_lesson('frints');self.assertFalse(positive(s.converse('Does a box use food?')))

    def test_invalid_correction_does_not_publish(self):
        with Engine(diagnostics=False) as e:
            s=reader(e);s.append('A container frints water.');s.teach('frints means contains')
            rev=e.seq
            for lesson in ['frints means frints','frints means blarpy']:
                with self.assertRaises(Gap):s.teach(lesson,correct=True,kind='action')
                self.assertEqual(e.seq,rev);self.assertTrue(positive(s.converse('Does a container contain water?')))
            with self.assertRaises(Gap):e.learn_property('warm','cold',correct=True)
            self.assertEqual(e.seq,rev)

    def test_dependent_property_lesson_revoked(self):
        with Engine(diagnostics=False) as e:
            e.learn_property('velty','warm');e.learn_property('klimsy','velty')
            s=reader(e);s.append('A device is klimsy.')
            self.assertTrue(positive(s.converse('Is the device warm?')))
            e.learn_property('velty','cold',correct=True)
            self.assertNotIn('klimsy',e.seed['properties'])
            self.assertFalse(positive(s.converse('Is the device warm?')))

    def test_reviewed_definition_chain_reconverges(self):
        with Engine(diagnostics=False) as e:
            e.learn_definition('frints means contains');e.learn_definition('plints means frints')
            s=reader(e);s.append('A container plints water.')
            self.assertTrue(positive(s.converse('Does a container contain water?')))
            e.learn_definition('frints means uses',correct=True)
            self.assertTrue(positive(s.converse('Does a container use water?')))
            self.assertFalse(positive(s.converse('Does a container contain water?')))

    def test_approved_acquisition_scope_and_transfer(self):
        with Engine(diagnostics=False) as e:
            s=reader(e);s.append('A scanner is offline. A person reboots a computer.')
            documents=[{'id':'source:scanner','text':'A scanner is a device.'},{'id':'source:action','text':'To reboot means to restart a computer.'}]
            s.acquire(documents)
            self.assertTrue(positive(s.converse('Is a scanner a device?')))
            self.assertTrue(positive(s.converse('Does a person restart a computer?')))
            wrong=reader(e);wrong.append('A person reboots a printer.')
            self.assertFalse(positive(wrong.converse('Does a person restart a printer?')))
            self.assertFalse(e.w.events)
            self.assertFalse(s.converse('Does a person restart a computer?')['committed'])
            with self.assertRaises(Gap):e.learn_definition('reboot means to restart',correct=True)

    def test_no_admission_from_conflicting_source(self):
        with Engine(diagnostics=False) as e:
            s=reader(e);s.append('A person reboots a computer.')
            s.acquire([{'id':'first','text':'To reboot means to restart a computer.'},{'id':'second','text':'To reboot means to check a computer.'}])
            self.assertNotIn('reboot',e.definitions)
            self.assertFalse(positive(s.converse('Does a person restart a computer?')))

    def test_no_automatic_assertion_and_zero_budget(self):
        with Engine(diagnostics=False) as e:
            s=reader(e);s.append('A container frints water.');before=digest([e.w.claims,e.w.forms,e.w.events]);seq=e.seq
            s.learning_needs();s.converse('Does a container use water?');s.acquire([{'id':'x','text':'To frint means to use.'}],max_rounds=0,max_candidates=0)
            self.assertEqual(seq,e.seq);self.assertEqual(before,digest([e.w.claims,e.w.forms,e.w.events]))

    def test_stale_writer_not_read(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'j.db'
            with Engine(db,diagnostics=False) as a,Engine(db,diagnostics=False) as b:
                s=reader(a);s.append('A device is velty.');b.learn_property('velty','warm')
                with self.assertRaises(Gap):s.converse('Is the device warm?')

if __name__=='__main__':unittest.main()
