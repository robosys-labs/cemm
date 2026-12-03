"""Integrity of recursive source ownership and native state expectations."""
import unittest
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import decode
from cemm_grounded.meaning_graph import _source_evidence


def read(e,text):
    r=ContinuousMeaning(e,situated=True,incremental=True);r.append(text);return r


def receipt(r,i=0):return r.inspect()['units'][i]['source_activation']['situated_identity']

def positive(a):return a['status']=='supported' or a['status']=='probable' and a.get('answer_status')=='supported'


class RecursiveSituation(unittest.TestCase):
    def test_shared_controller_and_definite_patient(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'A child opens a box and closes the box.')
            row=receipt(r);self.assertEqual(len(row['introduced']),2)
            roles=row['role_addresses'];self.assertEqual(len({decode(x['reference']) for x in roles if x['role']=='subject'}),1)
            self.assertEqual(len({decode(x['reference']) for x in roles if x['role']=='object'}),1)
            self.assertTrue(positive(r.converse('Does a child open a box?')))
            self.assertTrue(positive(r.converse('Does the child close the box?')))
            self.assertFalse(e.w.events);self.assertFalse(e.w.entities)

    def test_repeated_indefinite_separate_instance_and_attention(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'A child opens a box and sees a child.')
            row=receipt(r);children=[decode(x['reference']) for x in row['introduced'] if x['kind']['name']=='child']
            self.assertEqual(len(set(children)),2)
            self.assertTrue(all(x in _source_evidence(r.inspect()['units'][0]) for x in children))
            rs=[x for x in row['role_addresses'] if tuple(x['anchor'])==(24,28)]
            self.assertNotEqual(decode(next(x['reference'] for x in rs if x['role']=='subject')),decode(next(x['reference'] for x in rs if x['role']=='object')))
            self.assertTrue(positive(r.converse('Does a child see a child?')))

    def test_ambiguous_definite_keeps_both_native_trees(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'A child sees a child and the child opens a box.')
            row=receipt(r);self.assertEqual(len(row['ambiguous_references'][0]['alternatives']),2)
            self.assertEqual(len(row['role_alternatives']),2)
            self.assertNotIn((29,34),[tuple(x['span']) for x in row['role_addresses']])
            self.assertEqual(r.converse('Does the child open a box?')['status'],'unknown')
            self.assertFalse(e.w.entities)

    def test_native_role_retrieval_from_shared_action_network(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'A machine heats water and cools food.')
            for q,value in [('What does the machine heat?','water'),('What does the machine cool?','food')]:
                a=r.converse(q);self.assertTrue(positive(a));self.assertEqual(a['native_answer']['bindings'][0]['answer']['name'],value)
            self.assertFalse(e.w.events)

    def test_state_guard_hypothesis_and_correction(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'A child is warm. A box is locked. The child daxes the box.')
            a=r.inspect()['units'][2]['source_activation']['prior_state_hypotheses']
            self.assertFalse(a['asserted']);self.assertTrue(a['unknown_alternative'])
            self.assertIn('unlock',{x['frame'] for x in a['alternatives']})
            self.assertFalse(positive(r.converse('Does the child unlock the box?')))
            self.assertTrue(any(x.get('prior_evidence') for n in r.learning_needs() if n['surface']=='daxes' for x in n.get('contextual_hypotheses',[])))
            r.teach('Daxes means closes.')
            self.assertTrue(positive(r.converse('Does the child close the box?')))
            self.assertNotIn('prior_state_hypotheses',r.inspect()['units'][2]['source_activation'])
            e.withdraw_lesson('daxes')
            self.assertFalse(positive(r.converse('Does the child close the box?')))
            self.assertFalse(e.w.events)

    def test_scope_and_unrelated_states_do_not_license_primary_join(self):
        with Engine(diagnostics=False) as e:
            for text in ('A child might open a box and close a container.', 'A child opens a box or closes a container.', 'A child does not open a box and closes a container.'):
                r=read(e,text)
                self.assertNotIn('operation_count',receipt(r))
            r=read(e,'A child is warm. A box is locked. A box is open. The child daxes the box.')
            self.assertNotIn('prior_state_hypotheses',r.inspect()['units'][3]['source_activation'])
            r=read(e,'A child is warm. A box is locked. Blark zorn. The child daxes the box.')
            self.assertNotIn('prior_state_hypotheses',r.inspect()['units'][3]['source_activation'])
