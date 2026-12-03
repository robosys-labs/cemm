"""Integrity of locally owned open native relationships, not score gates."""
import unittest
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import decode, Var
from cemm_grounded.grounding import atoms


def read(e,text):
    r=ContinuousMeaning(e,situated=True,incremental=True);r.append(text);return r


def supported(r,q):
    a=r.converse(q)
    return a['status']=='supported' or a['status']=='probable' and a.get('answer_status')=='supported'


class PartialSituation(unittest.TestCase):
    def test_missing_role_never_captures_adjacent_operand(self):
        with Engine(diagnostics=False) as e:
            for text in ('A child eats and opens a box.', 'A child opens a box and eats.'):
                r=read(e,text);s=r.inspect();row=s['units'][0];c=s['consensus']['units'][0]
                self.assertEqual(c['status'],'partial_agreement')
                terms=[a for x in row['alternatives'] if x['provider']=='native_graph' for a in atoms(decode(x['content'])) if a.predicate=='eat']
                self.assertTrue(terms);self.assertTrue(all(isinstance(dict(t.roles)['object'],Var) for t in terms))
                self.assertTrue(supported(r,'Does a child open a box?'))
                self.assertFalse(supported(r,'Does a child eat a box?'))
                self.assertFalse(e.w.entities);self.assertFalse(e.w.events)

    def test_local_spatial_attachment_keeps_distinct_role_ownership(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'A child opens a box under a table and closes the box.')
            s=r.inspect();identity=s['units'][0]['source_activation']['situated_identity'];roles=identity['role_addresses']
            self.assertEqual(len({decode(x['reference']) for x in roles if x['role']=='object'}),1)
            self.assertEqual(len({decode(x['reference']) for x in roles if x['role']=='subject'}),1)
            self.assertTrue(supported(r,'Does the child open the box?'))
            self.assertTrue(supported(r,'Does the child close the box?'))
            self.assertEqual(s['consensus']['units'][0]['status'],'partial_agreement')
            self.assertFalse(e.w.events)

    def test_unknown_lane_learning_correction_and_withdrawal(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'A child opens a box and daxes the box.')
            self.assertTrue(any(n['kind']=='action' and n['surface']=='daxes' for n in r.learning_needs()))
            self.assertTrue(supported(r,'Does a child open a box?'))
            self.assertFalse(supported(r,'Does a child close a box?'))
            r.teach('Daxes means closes.')
            self.assertTrue(supported(r,'Does a child close a box?'))
            self.assertTrue(supported(r,'Does a child open a box?'))
            r.teach('Daxes means opens.',correct=True)
            self.assertFalse(supported(r,'Does a child close a box?'))
            e.withdraw_lesson('daxes')
            self.assertTrue(supported(r,'Does a child open a box?'))
            self.assertFalse(supported(r,'Does a child close a box?'))
            self.assertFalse(e.w.events);self.assertFalse(e.w.entities)

    def test_unknown_only_entity_does_not_certify_existence(self):
        with Engine(diagnostics=False) as e:
            r=read(e,'A child opens a box and daxes a container.')
            s=r.inspect();scene=s['scene_base']
            containers=[v for v in scene.entities.values() if v.kind=='container']
            self.assertTrue(containers);self.assertTrue(all(v.provisional for v in containers))
            self.assertFalse(e.w.entities)

    def test_scope_is_not_flattened(self):
        with Engine(diagnostics=False) as e:
            for text in ('A child might eat and open a box.', 'A child eats or opens a box.', 'A child does not eat and open a box.', 'If a child eats and opens a box, the box is warm.'):
                r=read(e,text);u=r.inspect()['units'][0]
                self.assertNotIn('partial_network',u.get('source_activation',{}).get('situated_identity',{}))
                self.assertFalse(supported(r,'Does a child open a box?'))
