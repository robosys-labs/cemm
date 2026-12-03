"""Continuous ownership across partial prose, scopes and source revisions."""
import tempfile
import unittest
from pathlib import Path

from cemm_grounded import Engine,atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.grounding import atoms
from cemm_grounded.model import Ref,Var,decode


def reader(engine,text='',**kwargs):
    result=ContinuousMeaning(engine,situated=True,incremental=True,**kwargs)
    if text:result.append(text)
    return result


class SourceDependenciesM119(unittest.TestCase):
    def test_object_list_keeps_controller_through_unknown_operation_and_reopen(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/'source.db'
            text='A child takes a cup and a box, and goes home. The child is warm.'
            with Engine(db,diagnostics=False) as engine:
                source=reader(engine,text,source_id='passage')
                owner=source.describe('child')['reference']
                answer=source.converse('What does the child take?')
                self.assertEqual(answer['status'],'partial_description')
                content=decode(answer['bindings'][0]['answer'])
                self.assertEqual(content.predicate,'collection')
                self.assertEqual({dict(n.roles)['subject'].name for n in atoms(content) if n.predicate=='member'},{'cup','box'})
                self.assertFalse(answer['support_verified'])
                self.assertEqual(source.converse('Where does the child go?')['status'],'supported')
                self.assertEqual(source.converse('Is the child warm?')['status'],'supported')
                roles=source.describe('child')['roles']
                self.assertTrue(any(r['predicate']=='unresolved_action' and r['native_path'] for r in roles))
                self.assertTrue(any(n['surface']=='takes' for n in source.learning_needs('child')))
                self.assertFalse(engine.w.events);self.assertFalse(engine.w.entities)
            with Engine(db,diagnostics=False) as engine:
                source=reader(engine,source_id='passage')
                self.assertEqual(source.describe('child')['reference'],owner)
                self.assertEqual(source.converse('Where does the child go?')['status'],'supported')
                source.replace('A child takes a cup and a box, and goes to a room. The child is cold.')
                self.assertEqual(source.describe('child')['reference'],owner)
                self.assertEqual(source.converse('Does the child go home?')['status'],'unknown')
                self.assertEqual(source.converse('Is the child cold?')['status'],'supported')
                source.withdraw()
                self.assertEqual(source.converse('Where does the child go?')['status'],'unknown')

    def test_quantified_patient_does_not_erase_independent_controller(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A child opens a box and a cup, and closes a door. The child is warm.')
            owner=source.describe('child')['reference']
            self.assertEqual(owner['sort'],'entity')
            self.assertEqual(source.converse('Does the child close a door?')['status'],'supported')
            self.assertEqual(source.converse('Is the child warm?')['status'],'supported')
            self.assertFalse(source.describe('child')['open_dependencies'])
            self.assertFalse(engine.w.events)

    def test_unknown_local_governor_blocks_only_its_owned_predicate(self):
        for modifier in ('nearly','allegedly','carefully','roughly'):
            with self.subTest(modifier=modifier),Engine(diagnostics=False) as engine:
                text=f'A child opens a box and {modifier} closes a cup.'
                source=reader(engine,text)
                self.assertEqual(source.converse('Does the child open a box?')['status'],'supported')
                self.assertEqual(source.converse('Does the child close a cup?')['status'],'unknown')
                profile=source.describe('child')
                opening=[r for r in profile['roles'] if r['predicate']=='open']
                closing=[r for r in profile['roles'] if r['predicate']=='close']
                self.assertTrue(opening);self.assertTrue(closing)
                self.assertFalse(opening[0]['dependencies'])
                dependency=next(d for d in closing[0]['dependencies'] if d.get('reason')=='source_predicate_modifier_scope')
                self.assertEqual(dependency['surface'],modifier)
                self.assertTrue(dependency['native_path'])
                a,b=dependency['source_spans'][0]
                self.assertEqual(text[a:b],modifier)
                source.append('The child is warm.')
                self.assertEqual(source.describe('child')['reference'],profile['reference'])
                self.assertEqual(source.converse('Is the child warm?')['status'],'supported')
                self.assertFalse(engine.w.events)

    def test_known_parent_retains_unknown_complement_without_asserting_it(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'Reading a book helps a person glent a topic.')
            answer=source.converse('What helps a person glent a topic?')
            self.assertEqual(answer['status'],'partial_description')
            self.assertEqual(decode(answer['bindings'][0]['answer']).predicate,'activity_content')
            self.assertTrue(answer['unresolved_meaning'])
            self.assertEqual(source.converse('Does a person glent a topic?')['status'],'unknown')
            self.assertTrue(any(n['surface']=='glent' for n in source.learning_needs()))
            source.teach('Glent means understand.')
            self.assertEqual(source.converse('What helps a person understand a topic?')['status'],'supported')
            self.assertEqual(source.converse('Does a person understand a topic?')['status'],'unknown')
            engine.withdraw_lesson('glent')
            self.assertEqual(source.converse('What helps a person glent a topic?')['status'],'partial_description')
            self.assertFalse(engine.w.events);self.assertFalse(engine.w.entities)

    def test_count_and_place_remain_conditions_on_capability_readout(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'One family can build multiple lodges in a single territory.')
            answer=source.converse('Can a family build multiple lodges?')
            self.assertEqual(answer['status'],'partial_description')
            self.assertEqual(answer['answer_scope'],'qualified_source')
            self.assertFalse(answer['identity_resolved']);self.assertFalse(answer['support_verified'])
            self.assertEqual({r['reason'] for r in answer['source_restrictions']},
                {'source_single_participant','source_location_restriction','spatial_attachment_ambiguous'})
            self.assertEqual(source.converse('Does a family build multiple lodges?')['status'],'unknown')
            self.assertEqual(source.ask('Can a family build multiple lodges?',mode='strict')['status'],'unknown')
            source.replace('Two families can build multiple lodges in a single territory.')
            self.assertEqual(source.converse('Can a family build multiple lodges?')['status'],'unknown')
            self.assertEqual(source.converse('Can one family build multiple lodges in a single territory?')['status'],'unknown')
            self.assertFalse(engine.w.events);self.assertFalse(engine.w.entities)

    def test_expository_example_list_reuses_scoped_recursive_operands(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,'A device may be something like a box, a cup, or reading a report.')
            query=atom('modal_unspecified',form='may',content=atom('illustrated',
                subject=Ref('device','kind'),examples=Var('examples','any')))
            answer=source.ask_meaning(query)
            self.assertEqual(answer['status'],'supported')
            self.assertTrue(answer['native_answer']['proof_verified'])
            examples=decode(answer['native_answer']['bindings'][0]['examples'])
            self.assertEqual(examples.op,'and')
            self.assertTrue(any(node.predicate=='activity_content' for node in atoms(examples)))
            self.assertEqual(source.ask_meaning(atom('isa',subject=Ref('box','kind'),kind=Ref('device','kind')))['status'],'unknown')
            source.replace('A device may be something like a box or a cup, and buying coffee each morning.')
            answer=source.ask_meaning(query)
            self.assertEqual(answer['status'],'partial_description')
            self.assertTrue(any(node.predicate=='unresolved_fragment' for node in atoms(decode(answer['bindings'][0]['examples']))))
            self.assertFalse(engine.w.events);self.assertFalse(engine.w.entities)

    def test_new_nested_handle_does_not_shadow_owned_proper_head(self):
        with Engine(diagnostics=False) as engine:
            source=reader(engine,"Earth's Moon has a core.")
            first=source.converse('Does the Moon have a core?')
            self.assertEqual(first['status'],'supported')
            source.append("A layer glents from the top of the Moon's crust.")
            self.assertTrue(any(a['provider']=='native_graph' for a in source.inspect()['units'][1]['alternatives']))
            later=source.converse('Does the Moon have a core?')
            self.assertEqual(later['status'],'supported')
            self.assertEqual(later['native_answer']['query'],first['native_answer']['query'])
            self.assertFalse(engine.w.events);self.assertFalse(engine.w.claims)


if __name__=='__main__':unittest.main()
