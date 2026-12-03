"""Native source ownership survives compound operands and clause boundaries."""
import unittest

from cemm_grounded import Engine, Ref, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.model import Form, Number, Var, decode


def read(engine,text):
    result=ContinuousMeaning(engine,situated=True,incremental=True)
    result.append(text)
    return result


def supported(answer):
    return answer['status']=='supported' or answer['status']=='probable' and answer.get('answer_status')=='supported'


class BroadSourceComprehension(unittest.TestCase):
    def test_compound_source_identity_continues_without_nominal_completion(self):
        with Engine(diagnostics=False) as engine:
            reader=read(engine,'A metal container is blue. It is warm.')
            scene=reader.inspect()['scene_base']
            self.assertEqual(len(scene.entities),1)
            ref=next(iter(scene.entities))
            self.assertEqual(scene.entities[ref].label,'metal container')
            self.assertTrue(supported(reader.ask_meaning(atom('state',subject=ref,dimension='color',value=Ref('blue','color')))))
            self.assertTrue(supported(reader.ask_meaning(atom('state',subject=ref,dimension='thermal_level',value=Ref('warm','thermal_level')))))
            self.assertNotIn('metal container',engine.w.seed['kinds'])
            self.assertFalse(engine.w.entities)

    def test_unknown_interaction_owns_whole_compound_nominal(self):
        with Engine(diagnostics=False) as engine:
            reader=read(engine,'A partially molten layer surrounds the iron core.')
            scene=reader.inspect()['scene_base']
            self.assertEqual(len(scene.entities),1)
            ref=next(iter(scene.entities))
            self.assertEqual(scene.entities[ref].label,'partially molten layer')
            needs=reader.learning_needs(ref)
            self.assertTrue(any(n['surface']=='surrounds' for n in needs))
            reader.append('The partially molten layer is warm.')
            self.assertEqual(set(reader.inspect()['scene_base'].entities),{ref})
            self.assertTrue(supported(reader.ask_meaning(atom('state',subject=ref,dimension='thermal_level',value=Ref('warm','thermal_level')))))
            self.assertFalse(engine.w.events)

    def test_punctuated_name_stays_stable_across_lexical_revision(self):
        with Engine(diagnostics=False) as engine:
            reader=read(engine,'Dr. Ada Lovelace is velty. Dr. Ada Lovelace is blue.')
            refs=set(reader.inspect()['scene_base'].entities)
            self.assertEqual(len(refs),1)
            ref=next(iter(refs))
            self.assertTrue(supported(reader.converse('Is Dr. Ada Lovelace blue?')))
            self.assertFalse(supported(reader.ask_meaning(atom('isa',subject=ref,kind=Ref('person','kind')))))
            reader.teach('Velty means warm.')
            self.assertEqual(set(reader.inspect()['scene_base'].entities),refs)
            self.assertTrue(supported(reader.converse('Is Dr. Ada Lovelace warm?')))
            engine.withdraw_lesson('velty')
            self.assertEqual(set(reader.inspect()['scene_base'].entities),refs)
            self.assertFalse(supported(reader.converse('Is Dr. Ada Lovelace warm?')))
            self.assertTrue(supported(reader.converse('Is Dr. Ada Lovelace blue?')))
            self.assertFalse(engine.w.entities)

    def test_initials_are_one_source_name_and_continue_through_pronoun(self):
        with Engine(diagnostics=False) as engine:
            reader=read(engine,'P. Q. Stone is blue. She is warm.')
            result=reader.inspect()
            self.assertEqual(len(result['units']),2)
            self.assertEqual(len(result['scene_base'].entities),1)
            self.assertTrue(supported(reader.converse('Is P. Q. Stone warm?')))
            self.assertFalse(engine.w.events)

    def test_passive_and_active_queries_share_source_participants(self):
        with Engine(diagnostics=False) as engine:
            reader=read(engine,'A router was checked by a technician.')
            entities={e.label:r for r,e in reader.inspect()['scene_base'].entities.items()}
            self.assertEqual(set(entities),{'router','technician'})
            relation=atom('check',subject=entities['technician'],object=entities['router'])
            self.assertTrue(supported(reader.ask_meaning(Form('past',(relation,)))))
            self.assertTrue(supported(reader.converse('Was a router checked by a technician?')))
            self.assertTrue(supported(reader.converse('Did a technician check a router?')))
            answer=reader.converse('Who checked the router?')
            self.assertTrue(supported(answer))
            self.assertIn(entities['technician'],[decode(b['answer']) for b in answer['native_answer']['bindings']])
            self.assertFalse(supported(reader.ask_meaning(relation)))
            self.assertFalse(engine.w.entities)
            self.assertFalse(engine.w.events)

    def test_fronted_native_time_keeps_qualifier_and_source_participants(self):
        with Engine(diagnostics=False) as engine:
            reader=read(engine,'Yesterday a technician checked a router.')
            result=reader.inspect()
            entities={e.label:r for r,e in result['scene_base'].entities.items()}
            self.assertEqual(set(entities),{'router','technician'})
            self.assertTrue(supported(reader.converse('Did a technician check a router?')))
            answer=reader.converse('Who checked the router?')
            self.assertTrue(supported(answer))
            self.assertIn(entities['technician'],[decode(b['answer']) for b in answer['native_answer']['bindings']])
            self.assertFalse(supported(reader.converse('Does a technician check a router?')))
            roots=[decode(a['content']) for a in result['units'][0]['alternatives'] if a['provider']=='native_graph']
            self.assertTrue(roots)
            self.assertTrue(all(root.predicate=='qualified' and dict(root.roles)['time'].sort=='relative_time' for root in roots))
            self.assertFalse(engine.w.entities)
            self.assertFalse(engine.w.events)

    def test_punctuated_name_can_introduce_a_known_interaction(self):
        with Engine(diagnostics=False) as engine:
            reader=read(engine,'Dr. Ada Lovelace opens a box. Dr. Ada Lovelace is warm.')
            entities={e.label:r for r,e in reader.inspect()['scene_base'].entities.items()}
            self.assertEqual(set(entities),{'dr. ada lovelace','box'})
            self.assertTrue(supported(reader.converse('Does Dr. Ada Lovelace open a box?')))
            self.assertTrue(supported(reader.converse('Is Dr. Ada Lovelace warm?')))
            self.assertFalse(engine.w.events)

    def test_unknown_passive_retains_roles_and_past_without_action_guess(self):
        with Engine(diagnostics=False) as engine:
            reader=read(engine,'A box was frinted by a child.')
            entities={e.label:r for r,e in reader.inspect()['scene_base'].entities.items()}
            self.assertEqual(set(entities),{'box','child'})
            operation=atom('unresolved_action',surface='frinted',subject=entities['child'],object=entities['box'])
            answer=reader.ask_meaning(Form('past',(operation,)))
            self.assertEqual(answer['status'],'partial_description')
            self.assertFalse(supported(reader.converse('Did a child open a box?')))
            self.assertFalse(engine.w.events)
            self.assertNotIn('frinted',engine.w.forms)

    def test_open_passive_keeps_structured_agent_measurement(self):
        with Engine(diagnostics=False) as engine:
            reader=read(engine,'A box is blue. It is frinted by a narrow metal shell 7 zelts thick.')
            box=next(iter(reader.inspect()['scene_base'].entities))
            question=atom('unresolved_action',surface='frinted',subject=Var('answer','any'),object=box)
            answer=reader.ask_meaning(question)
            self.assertEqual(answer['status'],'partial_description')
            agent=decode(answer['bindings'][0]['answer'])
            self.assertEqual(agent.predicate,'restricted')
            roles=dict(agent.roles)
            self.assertEqual(roles['subject'],Ref('narrow metal shell','kind'))
            self.assertEqual(dict(roles['content'].roles)['value'],Number(7,'zelts'))
            self.assertTrue(supported(reader.converse('Is the box blue?')))
            self.assertFalse(engine.w.events)

    def test_independent_conjunction_keeps_each_source_witness(self):
        with Engine(diagnostics=False) as engine:
            reader=read(engine,'A technician checks a router, and a child opens a box.')
            self.assertEqual(len(reader.inspect()['scene_base'].entities),4)
            self.assertTrue(supported(reader.converse('Does a technician check a router?')))
            self.assertTrue(supported(reader.converse('Does a child open a box?')))
            reader.append('The box is blue.')
            self.assertTrue(supported(reader.converse('Is the box blue?')))
            self.assertFalse(engine.w.entities)
            other=read(engine,'A child sees a child, and a child opens a box.')
            self.assertEqual(sum(e.kind=='child' for e in other.inspect()['scene_base'].entities.values()),3)

    def test_later_open_modifier_and_role_do_not_hide_independent_relation(self):
        with Engine(diagnostics=False) as engine:
            reader=read(engine,'A child opens a box and then closes it.')
            entities={e.label:r for r,e in reader.inspect()['scene_base'].entities.items()}
            self.assertEqual(set(entities),{'child','box'})
            self.assertTrue(supported(reader.converse('Does a child open a box?')))
            self.assertFalse(supported(reader.converse('Does a child close a box?')))
            projection=reader.inspect()['consensus']['semantic_dependencies']
            child=next(row for row in projection['identities'] if decode(row['reference'])==entities['child'])
            self.assertTrue(any(d['kind']=='role' and d['role']=='object' for d in child['open_dependencies']))
            reader.append('The child is warm.')
            self.assertEqual(set(reader.inspect()['scene_base'].entities),set(entities.values()))
            self.assertTrue(supported(reader.converse('Is the child warm?')))
            self.assertFalse(engine.w.events)

    def test_modal_open_predicates_keep_scope_without_witnesses(self):
        for source,question in [('A child might frint a box.','Might a child frint a box?'),
                                ('A child may frint a box.','May a child frint a box?')]:
            with self.subTest(source=source),Engine(diagnostics=False) as engine:
                reader=read(engine,source)
                self.assertFalse(reader.inspect()['scene_base'].entities)
                answer=reader.converse(question)
                self.assertEqual(answer['status'],'partial_description')
                self.assertFalse(supported(reader.converse('Does a child frint a box?')))
                self.assertFalse(engine.w.claims)

    def test_unknown_measured_property_preserves_number_and_sign_scope(self):
        for operator,source in [('past','The span of a nerm was 7 blips.'),
                                ('not','The span of a nerm is not 7 blips.')]:
            with self.subTest(scope=operator),Engine(diagnostics=False) as engine:
                reader=read(engine,source)
                projection=reader.inspect()['consensus']['semantic_dependencies']
                entry=next(x for x in projection['identities'] if x['label']=='nerm')
                properties=[x for x in entry['open_dependencies'] if x['kind']=='property']
                self.assertTrue(properties)
                self.assertTrue(all(operator in x['scope'] for x in properties))
                self.assertTrue(all(dict(decode(x['meaning']).roles)['value']==Number(7,'blips') for x in properties))
                self.assertFalse(engine.w.history)
                self.assertNotIn('span',engine.w.seed['dimensions'])

    def test_known_negation_uses_existing_source_identities(self):
        with Engine(diagnostics=False) as engine:
            reader=read(engine,'A child is warm. A box is blue.')
            refs=set(reader.inspect()['scene_base'].entities)
            reader.append('The child does not open the box.')
            self.assertEqual(set(reader.inspect()['scene_base'].entities),refs)
            self.assertEqual(reader.converse('Does the child open the box?')['status'],'denied')
            self.assertFalse(engine.w.events)

    def test_generic_plural_and_modal_names_do_not_create_actual_facts(self):
        with Engine(diagnostics=False) as engine:
            generic=read(engine,'Lodges are hollow stick structures with two underwater entrances.')
            self.assertFalse(generic.inspect()['scene_base'].entities)
            self.assertTrue(supported(generic.converse('Are lodges structures?')))
            modal=read(engine,'Dr. Ada Lovelace might be warm.')
            self.assertFalse(supported(modal.converse('Is Dr. Ada Lovelace warm?')))
            self.assertFalse(engine.w.entities)


if __name__=='__main__':unittest.main()
