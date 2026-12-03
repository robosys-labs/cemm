"""Interaction learning reconnects existing source identities defeasibly."""
import tempfile
import unittest
from pathlib import Path

from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import decode


def uses(reader):
    result=reader.inspect()
    return {result['scene_base'].entities[decode(row['roles']['subject'])].label:row
            for row in result['consensus'].get('operation_dependencies',())
            if decode(row['roles']['subject']) in result['scene_base'].entities}


def effects(row):
    return {(value[1],value[2]) for value in row.get('rehearsal',{}).get('evaluated_effects',())}


class LearnedDependencyReuse(unittest.TestCase):
    def test_learned_interaction_reconsiders_identity_without_certifying_it(self):
        with tempfile.TemporaryDirectory() as directory:
            db=Path(directory)/'session.sqlite'
            with Engine(db,diagnostics=False) as e:
                r=ContinuousMeaning(e,situated=True,incremental=True,source_id='passage')
                r.append('A machine is blue. A box is gray. It frints food.')
                identities={item.label:ref for ref,item in r.inspect()['scene_base'].entities.items()}
                self.assertEqual(set(uses(r)),{'machine','box'})
                result=r.acquire([{'id':'manual','text':'If a machine frints food, the food becomes cold.'}])
                self.assertEqual(len(result['action_models']),1)
                branches=uses(r)
                self.assertEqual(branches['machine']['status'],'partial_operation_reuse')
                self.assertIn(('cold',True),effects(branches['machine']))
                self.assertEqual(branches['box']['status'],'open_operation')
                self.assertTrue(branches['machine']['conditional_on_interpretation'])
                self.assertTrue(branches['machine']['interpretation']['unknown_alternative'])
                self.assertEqual(identities,{item.label:ref for ref,item in r.inspect()['scene_base'].entities.items()})
                self.assertEqual(r.converse('Is food cold?')['status'],'unknown')
                self.assertTrue(any(q['dependency']['kind']=='identity' for q in r.clarifications(limit=8)))
                r.correct_explanation(1,{'id':'revision','text':'If a machine frints food, the food becomes hot.'})
                self.assertIn(('hot',True),effects(uses(r)['machine']))
                self.assertNotIn(('cold',True),effects(uses(r)['machine']))
                self.assertFalse(e.w.entities)
                self.assertFalse(e.w.events)
                self.assertNotIn('frints',e.w.forms)
            with Engine(db,diagnostics=False) as e:
                r=ContinuousMeaning(e,situated=True,incremental=True,source_id='passage')
                self.assertEqual(identities,{item.label:ref for ref,item in r.inspect()['scene_base'].entities.items()})
                self.assertIn(('hot',True),effects(uses(r)['machine']))
                e.withdraw(1)
                self.assertFalse(effects(uses(r)['machine']))
                self.assertEqual(set(uses(r)),{'machine','box'})
                self.assertFalse(e.w.events)

    def test_nonasserting_actions_do_not_acquire_unconditional_effects(self):
        with Engine(diagnostics=False) as e:
            learner=ContinuousMeaning(e,situated=True,incremental=True)
            learner.append('A machine frints food.')
            learner.acquire([{'id':'manual','text':'If a machine frints food, the food becomes cold.'}])
            for text in ('A machine might frint food.',
                         'A machine does not frint food.',
                         'A machine wants to frint food.'):
                reader=ContinuousMeaning(e,situated=True,incremental=True)
                reader.append(text)
                self.assertFalse(any(row['status']=='partial_operation_reuse'
                    for row in reader.inspect()['consensus'].get('operation_dependencies',())))
                self.assertNotIn(reader.converse('Is food cold?')['status'],{'supported','probable'})
            self.assertFalse(e.w.events)
