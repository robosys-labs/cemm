"""Named and animate participants remain usable through incomplete prose."""
from pathlib import Path
import tempfile
import unittest

from cemm_grounded import Engine, Ref, Var, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.grounding import atoms
from cemm_grounded.language import Grounder
from cemm_grounded.model import decode
from cemm_grounded.world import Gap


def reader(engine,text='',**kwargs):
    source=ContinuousMeaning(engine,situated=True,incremental=True,**kwargs)
    if text:source.append(text)
    return source


def named(source,label):
    world=source.inspect()['scene_base']
    return next(ref for ref,entity in world.entities.items() if entity.label==label)


class NarrativeContinuityM120(unittest.TestCase):
    def test_personal_reference_uses_living_domain_without_asserting_personhood(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A dog has a box. He goes home.')
            self.assertEqual(source.converse('Does the dog go home?')['status'],'supported')
            self.assertEqual(source.ask('Does he go home?')['status'],'supported')
            self.assertEqual(source.converse('Does the box go home?')['status'],'unknown')
            dog=named(source,'dog')
            self.assertEqual(source.ask_meaning(atom('isa',subject=dog,kind=Ref('person','kind')))['status'],'unknown')
            source.replace('A child has a box. An adult has a cup. He goes home.')
            self.assertEqual(source.ask('Does the child go home?',mode='strict')['status'],'unknown')
            self.assertEqual(source.ask('Does the adult go home?',mode='strict')['status'],'unknown')
            source.replace('A dog has a box. A child has a cup. He goes home.')
            self.assertEqual(source.ask('Does the dog go home?',mode='strict')['status'],'unknown')
            self.assertEqual(source.ask('Does the child go home?',mode='strict')['status'],'unknown')
            self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)

    def test_modified_name_keeps_its_address_across_continuation_reopen_and_correction(self):
        with tempfile.TemporaryDirectory() as folder:
            database=Path(folder)/'names.db'
            with Engine(database,diagnostics=False) as engine:
                source=reader(engine,'old Dr. Kemi has a box. She goes home.',source_id='name-flow')
                owner=named(source,'dr. kemi')
                self.assertEqual(source.converse('Does Dr. Kemi go home?')['status'],'supported')
                report=source.inspect()
                roots=[decode(a['content']) for a in report['units'][0]['alternatives'] if a['provider']=='native_graph']
                conditions=[n for root in roots for n in atoms(root)
                            if n.predicate=='unresolved_property' and dict(n.roles).get('surface')=='old']
                self.assertTrue(conditions)
                self.assertTrue(all(dict(n.roles)['subject']==owner for n in conditions))
                self.assertEqual(report['scene_base'].entities[owner].kind,'entity')
                self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)
            with Engine(database,diagnostics=False) as engine:
                source=reader(engine,source_id='name-flow')
                self.assertEqual(named(source,'dr. kemi'),owner)
                self.assertEqual(source.converse('Does Dr. Kemi go home?')['status'],'supported')
                source.replace('red Dr. Kemi has a box. She goes to a room.')
                self.assertEqual(named(source,'dr. kemi'),owner)
                self.assertEqual(source.converse('Does Dr. Kemi go home?')['status'],'unknown')
                self.assertEqual(source.converse('Does Dr. Kemi go to a room?')['status'],'supported')
                source.withdraw()
                self.assertEqual(source.converse('Does Dr. Kemi go to a room?')['status'],'unknown')
                self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)

    def test_name_prefix_does_not_assert_title_categories_or_discard_nonhead_scope(self):
        with Engine(diagnostics=False) as engine:
            world=engine.w.fork();world.chronological=False
            grounder=Grounder(world)
            label='old Dr. Aria'
            value=grounder.np(grounder.tokens(label),label,subject=True)
            owner=dict(value.roles)['subject']
            self.assertEqual(world.entities[owner].display,'Dr. Aria')
            self.assertEqual(world.entities[owner].kind,'entity')
            self.assertIsNone(world.compatibility(owner,'person'))
            before=set(world.entities)
            alleged='alleged Dr. Aria'
            with self.assertRaises(Gap):grounder.np(grounder.tokens(alleged),alleged,subject=True)
            self.assertEqual(set(world.entities),before)
            capitalized='Old Town'
            place=grounder.np(grounder.tokens(capitalized),capitalized,subject=True)
            self.assertEqual(world.entities[place].display,'Old Town')
            self.assertFalse(engine.w.entities);self.assertFalse(engine.w.claims)

    def test_scoped_possessive_retains_owner_without_new_owned_witness(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'Mira has a box.')
            world=source.inspect()['scene_base'].fork();world.chronological=False
            owner=named(source,'mira');before=(set(world.entities),dict(world.claims),list(world.events))
            grounder=Grounder(world);text='her umbrella'
            value=grounder.np(grounder.tokens(text),text,as_kind=True,concept=True,allow_new=False)
            self.assertEqual(value,atom('possessed',subject=Ref('umbrella','kind'),owner=owner))
            self.assertIn('discourse_binding:she:entity:'+owner.name,world.interpretation_refs)
            self.assertEqual((set(world.entities),dict(world.claims),list(world.events)),before)
            self.assertEqual(source.converse('Does Mira have an umbrella?')['status'],'unknown')
            self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)

    def test_local_named_owner_survives_an_unresolved_interaction_and_continuation(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'old Dr. Kemi took a basket and her umbrella.')
            owner=named(source,'dr. kemi')
            answer=source.ask_meaning(atom('unresolved_action',subject=owner,surface='took',object=Var('answer','any')))
            self.assertEqual(answer['status'],'partial_description')
            self.assertTrue(answer['matches_description'])
            collection=decode(answer['bindings'][0]['answer'])
            self.assertEqual(collection.predicate,'collection')
            members=[dict(term.roles)['subject'] for term in atoms(collection) if term.predicate=='member']
            self.assertEqual(set(members),{Ref('basket','kind'),atom('possessed',subject=Ref('umbrella','kind'),owner=owner)})
            self.assertEqual(set(source.inspect()['scene_base'].entities),{owner})
            source.append('She goes home.')
            self.assertEqual(source.converse('Does Dr. Kemi go home?')['status'],'supported')
            self.assertEqual(source.converse('Does Dr. Kemi have an umbrella?')['status'],'unknown')
            self.assertNotIn('took',engine.w.forms)
            self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)

    def test_late_types_resolve_conditional_personal_roles_without_asserting_effects(self):
        for pronoun,kind,participant,domain in (('he','dog','norel','living thing'),('it','person','voxel','person')):
            with self.subTest(pronoun=pronoun),Engine(diagnostics=False) as engine:
                source=ContinuousMeaning(engine,relational_composition=True,incremental=True)
                rule=f'If a norel frints a voxel, {pronoun} becomes warm.'
                source.append(rule)
                self.assertEqual(len(source.inspect()['units'][0]['scoped_operation']['candidates']),2)
                source.append(f'A norel is a {kind}. A voxel is a box.')
                models=source.inspect()['consensus']['operation_dependencies']
                resolved=[row for row in models if row.get('reference_resolution')]
                self.assertEqual(len(resolved),1)
                model=resolved[0]
                self.assertEqual(model['status'],'partial_operation_model')
                self.assertEqual(model['outcomes'][0][0],{'type':'Ref','name':participant,'sort':'kind'})
                evidence=model['reference_resolution']['excluded'][0]['evidence']
                self.assertTrue(evidence)
                self.assertTrue(all(row['expected']==domain and row['evidence_units'] for row in evidence))
                self.assertEqual(source.converse(f'Is a {participant} warm?')['status'],'unknown')
                source.replace(rule)
                self.assertFalse(any(row.get('reference_resolution') for row in source.inspect()['consensus']['operation_dependencies']))
                self.assertNotIn('frints',engine.w.forms)
                self.assertFalse(engine.w.entities);self.assertFalse(engine.w.events)


if __name__=='__main__':unittest.main()
