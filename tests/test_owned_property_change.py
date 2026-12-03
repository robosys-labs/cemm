"""Integrity of partially known directed effects and owned situation queries."""
import unittest
from cemm_grounded import Engine, Ref, atom
from cemm_grounded.model import decode
from cemm_grounded.grounding import atoms
from cemm_grounded.continuous_meaning import ContinuousMeaning


def reader(e):
    return ContinuousMeaning(e,relational_composition=True,incremental=True)


def goal(answer):
    return next((decode(b['answer']) for b in answer.get('bindings',[]) if 'answer' in b),None)


class OwnedPropertyChange(unittest.TestCase):
    def test_unknown_dimension_retains_actor_bearer_direction_and_scope(self):
        with Engine(diagnostics=False) as e:
            for direction in ('increase','decrease'):
                s=reader(e)
                r=s.append(f'A person builds a box to {direction} zorp of water. Blark zorn.')
                a=s.converse('Why does a person build a box?')
                self.assertEqual(a['status'],'probable')
                self.assertFalse(a['support_verified'])
                self.assertFalse(a['committed'])
                g=goal(a);self.assertEqual(g.predicate,'intended')
                prop=atom('property_of',subject=Ref('water','kind'),property=Ref('zorp','kind'))
                effect=atom('property_change',property=prop,direction=Ref(direction,'change'))
                self.assertIn(atom('cause',subject=Ref('person','kind'),effect=effect),set(atoms(g)))
                self.assertFalse(r['consensus']['units'][0]['closed'])
                self.assertTrue(any(n['surface']=='zorp' and {'role':'property','expected':'property dimension'} in n['requirements'] for n in s.learning_needs()))
            self.assertFalse(e.w.events)

    def test_learning_and_withdrawal_change_grounding_not_original_text(self):
        with Engine(diagnostics=False) as e:
            s=reader(e);s.append('A person builds a box to increase zorp of water.')
            original=s.text;q='Why does a person build a box?'
            self.assertEqual(s.converse(q)['status'],'probable')
            result=s.acquire([{'id':'lesson','text':'A zorp is an ordered property.'}])
            self.assertEqual(len(result['categories']),1)
            self.assertEqual(s.converse(q)['status'],'supported')
            t=reader(e);t.append('A person builds a container to decrease zorp of water.')
            self.assertEqual(t.converse('Why does a person build a container?')['status'],'supported')
            e.withdraw(result['categories'][0]['step'])
            self.assertEqual(s.converse(q)['status'],'probable')
            self.assertEqual(s.text,original);self.assertFalse(e.w.events)

    def test_no_unconditional_extraction_from_uncertain_scope(self):
        with Engine(diagnostics=False) as e:
            for text in ('A person does not build a box to increase zorp of water.',
                         'A person may build a box to increase zorp of water.',
                         'A person builds a box to increase zorp of water. A person does not build a box.',
                         'A person builds a box to increase zorp of water. A person builds a box to decrease zorp of water.'):
                s=reader(e);s.append(text)
                self.assertIn(s.converse('Why does a person build a box?')['status'],{'unknown','conflict'})
            self.assertFalse(e.w.events)
