"""Continuous identities retain native local facts and revisable dependencies."""
import unittest

from cemm_grounded import Engine, Ref, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.meaning_graph import interaction_evidence
from cemm_grounded.model import decode


def positive(answer):
    return answer['status']=='supported' or answer['status']=='probable' and answer.get('answer_status')=='supported'


def reader(engine,text):
    result=ContinuousMeaning(engine,situated=True,incremental=True)
    result.append(text)
    return result


class DependencyIdentity(unittest.TestCase):
    def test_opaque_instances_are_distinct_and_queryable(self):
        with Engine(diagnostics=False) as engine:
            r=reader(engine,'A norvel is blue. A norvel is gray. It is warm.')
            scene=r.inspect()['scene_base']
            identities=[ref for ref,e in scene.entities.items() if e.kind=='norvel']
            self.assertEqual(len(identities),2)
            self.assertTrue(positive(r.converse('Is a norvel blue?')))
            self.assertTrue(positive(r.converse('Is a norvel gray?')))
            self.assertTrue(positive(r.converse('Is the gray norvel warm?')))
            self.assertFalse(positive(r.converse('Is the blue norvel warm?')))
            self.assertFalse(positive(r.converse('Is a norvel a device?')))
            self.assertFalse(engine.w.entities)
            self.assertFalse(engine.w.events)

    def test_separate_opaque_roles_do_not_collapse(self):
        with Engine(diagnostics=False) as engine:
            r=reader(engine,'A norvel sees a norvel.')
            scene=r.inspect()['scene_base']
            self.assertEqual(len(scene.entities),2)
            self.assertTrue(positive(r.converse('Does a norvel see a norvel?')))
            descriptions=r.inspect()['consensus']['semantic_dependencies']['identities']
            self.assertEqual(len([d for d in descriptions if d['kind']=='norvel']),2)

    def test_open_action_participants_survive_revisions(self):
        with Engine(diagnostics=False) as engine:
            r=reader(engine,'A child daxes a box. The box is blue. The child is warm.')
            initial={e.label:ref for ref,e in r.inspect()['scene_base'].entities.items()}
            self.assertEqual(set(initial),{'child','box'})
            self.assertTrue(all(e.provisional for e in r.inspect()['scene_base'].entities.values()))
            claim=atom('state',subject=initial['box'],dimension='color',value=Ref('blue','color'))
            self.assertTrue(positive(r.ask_meaning(claim)))
            for definition,correct in [('Daxes means closes.',False),('Daxes means opens.',True)]:
                r.teach(definition,correct=correct)
                self.assertEqual(initial,{e.label:ref for ref,e in r.inspect()['scene_base'].entities.items()})
                self.assertTrue(positive(r.ask_meaning(claim)))
            engine.withdraw_lesson('daxes')
            self.assertEqual(initial,{e.label:ref for ref,e in r.inspect()['scene_base'].entities.items()})
            self.assertTrue(positive(r.ask_meaning(claim)))
            self.assertFalse(positive(r.converse('Does the child open the box?')))
            self.assertFalse(engine.w.entities)
            self.assertFalse(engine.w.events)

    def test_unknown_property_does_not_erase_bearer(self):
        with Engine(diagnostics=False) as engine:
            r=reader(engine,'A norvel is velty. The norvel is blue.')
            identities=r.inspect()['scene_base'].entities
            self.assertEqual(len(identities),1)
            ref=next(iter(identities))
            self.assertTrue(positive(r.ask_meaning(atom('state',subject=ref,dimension='color',value=Ref('blue','color')))))
            needs=r.learning_needs(ref)
            self.assertTrue(any(n['surface']=='velty' for n in needs))
            self.assertFalse(positive(r.converse('Is the norvel warm?')))
            r.teach('Velty means warm.')
            self.assertIn(ref,r.inspect()['scene_base'].entities)
            self.assertTrue(positive(r.converse('Is the norvel warm?')))
            engine.withdraw_lesson('velty')
            self.assertFalse(positive(r.converse('Is the norvel warm?')))
            self.assertTrue(positive(r.converse('Is the norvel blue?')))

    def test_later_definite_type_enriches_same_identity(self):
        with Engine(diagnostics=False) as engine:
            r=reader(engine,'A norvel is blue.')
            original=next(iter(r.inspect()['scene_base'].entities))
            r.append('The norvel is a device. The device is warm.')
            self.assertEqual(set(r.inspect()['scene_base'].entities),{original})
            self.assertTrue(positive(r.converse('Is the norvel warm?')))
            self.assertTrue(positive(r.converse('Is the device blue?')))
            r.append('A device is gray.')
            self.assertEqual(len(r.inspect()['scene_base'].entities),2)
            self.assertFalse(positive(r.converse('Is the gray device warm?')))
            self.assertNotIn('norvel',engine.w.seed['kinds'])

    def test_learned_interaction_ranks_without_exclusive_domain(self):
        with Engine(diagnostics=False) as engine:
            r=reader(engine,'A machine is blue. A box is gray. It frints food.')
            initial={e.label:ref for ref,e in r.inspect()['scene_base'].entities.items()}
            before=r.inspect()['graph']['pending_hypotheses']
            self.assertEqual({dict(p['choices'][-1].node.roles)['subject'] for p in before},set(initial.values()))
            self.assertEqual(dict(before[0]['choices'][-1].node.roles)['subject'],initial['box'])
            r.acquire([{'id':'manual','text':'If a machine frints food, the food becomes cold.'}])
            result=r.inspect();paths=result['graph']['pending_hypotheses']
            self.assertEqual(initial,{e.label:ref for ref,e in result['scene_base'].entities.items()})
            self.assertEqual({dict(p['choices'][-1].node.roles)['subject'] for p in paths},set(initial.values()))
            preferred=paths[0]['choices'][-1].node
            self.assertEqual(dict(preferred.roles)['subject'],initial['machine'])
            evidence=interaction_evidence(result['scene_base'],preferred)
            self.assertTrue(any(e['applicable'] for e in evidence))
            self.assertTrue(all(not e['exclusive_domain'] and not e['asserted'] for e in evidence))
            self.assertFalse(positive(r.converse('Is food cold?')))
            engine.withdraw(1)
            after=r.inspect()
            self.assertEqual(dict(after['graph']['pending_hypotheses'][0]['choices'][-1].node.roles)['subject'],initial['box'])
            self.assertFalse(any(interaction_evidence(after['scene_base'],p['choices'][-1].node) for p in after['graph']['pending_hypotheses']))

    def test_negative_property_keeps_its_identity(self):
        with Engine(diagnostics=False) as engine:
            r=reader(engine,'A norvel is not blue. It is warm.')
            self.assertEqual(len(r.inspect()['scene_base'].entities),1)
            self.assertFalse(positive(r.converse('Is the norvel blue?')))
            self.assertTrue(positive(r.converse('Is the norvel warm?')))

    def test_past_negative_state_does_not_become_present(self):
        with Engine(diagnostics=False) as engine:
            r=reader(engine,'A box was closed. The box is open.')
            self.assertTrue(positive(r.converse('Was the box closed?')))
            self.assertTrue(positive(r.converse('Is the box open?')))
            self.assertFalse(positive(r.converse('Is the box closed?')))
            self.assertFalse(engine.w.events)

    def test_ambiguous_roles_are_marked_conditional(self):
        with Engine(diagnostics=False) as engine:
            r=reader(engine,'A norvel is blue. A norvel is gray. It is warm.')
            projection=r.inspect()['consensus']['semantic_dependencies']
            warmth=[role for entry in projection['identities'] for role in entry['roles'] if role['unit']==2]
            self.assertEqual(len(warmth),2)
            self.assertTrue(all(role['conditional'] and role['open'] for role in warmth))
            self.assertTrue(any(d['status']=='ambiguous' for d in projection['reference_domains']))

    def test_definite_role_ambiguity_is_retained_in_entity_inspection(self):
        with Engine(diagnostics=False) as engine:
            r=reader(engine,'A child is warm. A child is cold. The child opens a box.')
            projection=r.inspect()['consensus']['semantic_dependencies']
            domains=[d for d in projection['reference_domains'] if d['unit']==2]
            self.assertEqual(len(domains),1)
            self.assertEqual(len(domains[0]['candidates']),2)
            actions=[role for entry in projection['identities'] for role in entry['roles'] if role['unit']==2]
            self.assertTrue(actions)
            self.assertTrue(all(role['conditional'] and role['open'] for role in actions))
            earlier=[role for entry in projection['identities'] for role in entry['roles'] if role['unit']<2]
            self.assertTrue(earlier)
            self.assertTrue(all(not role['conditional'] for role in earlier))

    def test_unrelated_reader_mentions_have_distinct_namespace(self):
        with Engine(diagnostics=False) as engine:
            a=reader(engine,'A norvel is blue.')
            b=reader(engine,'A norvel is blue.')
            self.assertNotEqual(set(a.inspect()['scene_base'].entities),set(b.inspect()['scene_base'].entities))

    def test_classification_plural_is_not_a_capitalized_named_instance(self):
        with Engine(diagnostics=False) as engine:
            r=reader(engine,'Norvels are devices.')
            self.assertFalse(r.inspect()['scene_base'].entities)
            self.assertTrue(positive(r.converse('Are norvels devices?')))

    def test_location_roles_keep_identity_without_modal_witnesses(self):
        with Engine(diagnostics=False) as engine:
            r=reader(engine,'A box is in a room. It is blue. A child opens the box.')
            identities={e.kind:ref for ref,e in r.inspect()['scene_base'].entities.items()}
            self.assertEqual(set(identities),{'box','room','child'})
            self.assertTrue(positive(r.ask_meaning(atom('in',subject=identities['box'],object=identities['room']))))
            self.assertTrue(positive(r.converse('Is the box blue?')))
            for source in ('A box might be in a room.','If a box is in a room, it is warm.'):
                scoped=reader(engine,source)
                self.assertFalse(scoped.inspect()['scene_base'].entities)
                self.assertFalse(positive(scoped.converse('Is a box in a room?')))
            self.assertFalse(engine.w.entities)
            self.assertFalse(engine.w.events)

    def test_provisional_participants_continue_inside_speech_scope(self):
        with Engine(diagnostics=False) as engine:
            r=reader(engine,'Nara is velty. Bob is flarn.')
            initial={e.label:ref for ref,e in r.inspect()['scene_base'].entities.items()}
            self.assertEqual(set(initial),{'nara','bob'})
            r.append('Nara says to Bob, "You are warm."')
            self.assertEqual(initial,{e.label:ref for ref,e in r.inspect()['scene_base'].entities.items()})
            self.assertTrue(positive(r.converse('What does Nara say?')))
            self.assertFalse(positive(r.converse('Is Bob warm?')))
            self.assertFalse(positive(r.ask_meaning(atom('isa',subject=initial['bob'],kind=Ref('person','kind')))))
            self.assertTrue(all(e.provisional for e in r.inspect()['scene_base'].entities.values()))
            self.assertFalse(engine.w.entities)
            self.assertFalse(engine.w.events)
