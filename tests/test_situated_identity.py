"""Invariants for the opt-in, source-local native situation profile."""
import unittest
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import decode


def read(e,text):
    r=ContinuousMeaning(e,situated=True,incremental=True);r.append(text);return r


def positive(a):return a['status']=='supported' or a['status']=='probable' and a.get('answer_status')=='supported'


def receipt(r,i):return r.inspect()['units'][i]['source_activation']['situated_identity']


class SituatedIdentity(unittest.TestCase):
    def test_distinct_instances_and_qualified_question(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'A container is gray. A container is blue. It is warm.')
            first=decode(receipt(r,0)['introduced'][0]['reference'])
            second=decode(receipt(r,1)['introduced'][0]['reference'])
            self.assertNotEqual(first,second)
            self.assertEqual(set(r.inspect()['scene_base'].entities),{first,second})
            self.assertTrue(positive(r.converse('Is a container gray?')))
            self.assertTrue(positive(r.converse('Is a container blue?')))
            self.assertEqual(r.converse('Is the blue container warm?')['status'],'probable')
            self.assertFalse(positive(r.converse('Is the gray container warm?')))
            self.assertTrue(positive(r.converse('Is it warm?')))
            self.assertFalse(e.w.entities);self.assertFalse(e.w.events)
            r.append('A box is blue.')
            self.assertEqual(first,decode(receipt(r,0)['introduced'][0]['reference']))
            self.assertEqual(second,decode(receipt(r,1)['introduced'][0]['reference']))

    def test_owned_core_with_local_unresolved_attachment(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'A child opens a box under a table.')
            a=r.converse('Does a child open a box?')
            self.assertTrue(positive(a));self.assertEqual(a['evidence_level'],'partial_agreement')
            self.assertTrue(any(a['deferred'] for a in r.inspect()['units'][0]['alternatives'] if a['provider']=='native_graph'))
            for t in ('A child might open a box under a table.', 'A child does not open a box under a table.'):
                n=read(e,t);self.assertFalse(positive(n.converse('Does a child open a box?')),t)
            self.assertFalse(e.w.events)

    def test_later_state_generates_but_does_not_certify_earlier_action(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'A child is warm. A box is closed. The child daxes the box.')
            self.assertNotIn('subsequent_state_hypotheses',r.inspect()['units'][2]['source_activation'])
            r.append('The box is open.')
            u=r.inspect()['units'][2];h=u['source_activation']['subsequent_state_hypotheses']
            self.assertTrue(h['unknown_alternative']);self.assertFalse(h['asserted'])
            self.assertIn('open',{a['frame'] for a in h['alternatives']})
            self.assertTrue(any(a.get('subsequent_evidence') for n in r.learning_needs() if n['surface']=='daxes' for a in n.get('contextual_hypotheses',[])))
            self.assertFalse(positive(r.converse('Does the child open the box?')))
            r.teach('Daxes means closes.')
            self.assertTrue(positive(r.converse('Does the child close the box?')))
            self.assertNotIn('subsequent_state_hypotheses',r.inspect()['units'][2]['source_activation'])
            self.assertFalse(e.w.events);self.assertFalse(e.w.entities)
            e.withdraw_lesson('daxes')
            self.assertFalse(positive(r.converse('Does the child close the box?')))

    def test_unrelated_instance_does_not_supply_outcome(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'A child is warm. A box is closed. The child daxes the box. A box is open.')
            self.assertNotIn('subsequent_state_hypotheses',r.inspect()['units'][2]['source_activation'])
            self.assertFalse(positive(r.converse('Does the child open the box?')))

    def test_existential_question_after_explicit_teaching(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'A child opens a box under a table. A child daxes a box.')
            self.assertFalse(positive(r.converse('Does a child close a box?')))
            r.teach('Daxes means closes.')
            self.assertTrue(positive(r.converse('Does a child close a box?')))
            fresh=read(e,'A person daxes a container.')
            self.assertTrue(positive(fresh.converse('Does a person close a container?')))
            e.withdraw_lesson('daxes')
            self.assertFalse(positive(r.converse('Does a child close a box?')))
            self.assertFalse(e.w.events)
