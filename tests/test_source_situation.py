"""Native source-role identity and query integrity, not fixed parser scores."""
import unittest
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import decode


def read(e,text):
    r=ContinuousMeaning(e,situated=True,incremental=True);r.append(text);return r


def receipt(r,unit):return r.inspect()['units'][unit]['source_activation']['situated_identity']


class SourceSituation(unittest.TestCase):
    def test_same_kind_separate_role_addresses(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'A child sees a child.')
            row=receipt(r,0);roles={x['role']:decode(x['reference']) for x in row['role_addresses']}
            self.assertNotEqual(roles['subject'],roles['object'])
            self.assertEqual(set(r.inspect()['scene_base'].entities),set(roles.values()))
            self.assertEqual(r.converse('Does a child see a child?')['status'],'supported')
            self.assertFalse(e.w.entities);self.assertFalse(e.w.events)

    def test_open_modifier_retains_provisional_identity_not_assertion(self):
        for modifier in ('carefully','nearly','allegedly'):
            with self.subTest(modifier=modifier),Engine(diagnostics=False) as e:
                r=read(e,f'A child {modifier} opens a box.')
                scene=r.inspect()['scene_base'];row=receipt(r,0)
                self.assertTrue(row['scope_open']);self.assertTrue(all(v.provisional for v in scene.entities.values()))
                first=decode(row['introduced'][0]['reference'])
                self.assertNotEqual(r.converse('Does a child open a box?')['status'],'supported')
                r.append('The child is warm.')
                self.assertEqual(decode(receipt(r,1)['resumed'][0]['reference']),first)
                self.assertEqual(r.converse('Is the child warm?')['evidence_level'],'partial_agreement')
                self.assertEqual(r.converse('Does the child open the box?')['status'],'unknown')
                self.assertFalse(e.w.entities);self.assertFalse(e.w.events)

    def test_source_attachment_and_native_role_query(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'A machine heats water in a metal container.')
            a=r.converse('What does the machine heat?')
            self.assertEqual(a['status'],'supported');self.assertEqual(a['evidence_level'],'partial_agreement')
            self.assertEqual(a['native_answer']['bindings'][0]['answer']['name'],'water')
            self.assertFalse(e.w.events)

    def test_past_wh_retrieves_narrated_relationship_not_occurrence(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'A child carried a box to a room.')
            a=r.converse('What did the child carry?');b=r.converse('Where did the child carry the box?')
            self.assertEqual(a['status'],'supported');self.assertEqual(b['status'],'supported')
            self.assertEqual(a['native_answer']['bindings'][0]['answer']['sort'],'entity')
            destination=decode(b['native_answer']['bindings'][0]['answer'])
            self.assertEqual(r.inspect()['scene_base'].entities[destination].kind,'room')
            self.assertEqual(r.converse('What does the child carry?')['status'],'unknown')
            self.assertFalse(e.w.events)

    def test_scope_and_ambiguous_identity_remain_open(self):
        with Engine(diagnostics=False) as e:
            for text in ('A child might open a box under a table.','A child does not open a box under a table.','If a child opens a box, the box is warm.'):
                r=read(e,text);a=r.converse('Does a child open a box?');self.assertNotIn(a['status'],{'supported','probable'},text)
            r=read(e,'A child nearly opens a box. A child is warm. The child is cold.')
            self.assertEqual(r.converse('Is the child cold?')['status'],'unknown')
