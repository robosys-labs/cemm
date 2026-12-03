"""Learning resolves independent morphology and typed conditional relations."""
import tempfile
import unittest
from pathlib import Path

from cemm_grounded import Engine, Ref
from cemm_grounded.acquisition import construction_targets, surface_relation, surface_tense
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.external_learning import acquire_support
from cemm_grounded.grounding import atoms
from cemm_grounded.language import Grounder
from cemm_grounded.model import Form, decode


def reader(engine,text):
    result=ContinuousMeaning(engine,relational_composition=True,incremental=True)
    result.append(text)
    return result


def reuse(session):
    return [row['rehearsal'] for row in session.inspect()['consensus'].get('operation_dependencies',())
            if row['status']=='partial_operation_reuse']


def relations(session):
    return [decode(node) for row in reuse(session) for node in row.get('conditional_relations',())]


class AcquisitionConstructions(unittest.TestCase):
    def test_reviewed_paradigm_survives_unresolved_base_and_revisions(self):
        with tempfile.TemporaryDirectory() as directory:
            db=Path(directory)/'knowledge.db'
            with Engine(db,diagnostics=False) as engine:
                session=ContinuousMeaning(engine,situated=True,relational_composition=True,incremental=True,source_id='paradigm')
                session.append('A child clent a box. The box was blue.')
                self.assertEqual(session.converse('What did the child glent?')['status'],'unknown')
                engine.learn_definition('clent is the past tense of glent.')
                self.assertIn('clent',engine.pending_definitions)
                self.assertNotIn('clent',engine.w.forms)
                self.assertNotIn('glent',engine.w.forms)
                self.assertEqual(surface_tense(engine.w,'clent'),'past')
                link=surface_relation(engine.w,'clent','glent')
                self.assertTrue(link['reviewed']);self.assertTrue(link['evidence'])
                answer=session.converse('What did the child glent?')
                self.assertEqual(answer['status'],'partial_description')
                self.assertEqual({row['label'] for row in answer['binding_references']},{'box'})
                self.assertTrue(answer['source_interpretations'][0]['lexical_dependencies'][0]['reviewed'])
                self.assertEqual(session.converse('What does the child glent?')['status'],'unknown')
                self.assertFalse(engine.w.events)
            with Engine(db,diagnostics=False) as engine:
                session=ContinuousMeaning(engine,situated=True,relational_composition=True,incremental=True,source_id='paradigm')
                self.assertEqual(surface_relation(engine.w,'clent','glent')['relation'],'reviewed_paradigm')
                self.assertEqual(session.converse('What did the child glent?')['status'],'partial_description')
                engine.learn_definition('clent is the past tense of plent.',correct=True)
                self.assertIsNone(surface_relation(engine.w,'clent','glent'))
                self.assertTrue(surface_relation(engine.w,'clent','plent')['reviewed'])
                self.assertEqual(session.converse('What did the child glent?')['status'],'unknown')
                self.assertEqual(session.converse('What did the child plent?')['status'],'partial_description')
                engine.withdraw_lesson('clent')
                self.assertIsNone(surface_tense(engine.w,'clent'))
                self.assertIsNone(surface_relation(engine.w,'clent','plent'))
                self.assertEqual(session.converse('What did the child plent?')['status'],'unknown')
                self.assertEqual(session.converse('Was the box blue?')['status'],'supported')
                self.assertFalse(engine.w.events)

    def test_taught_base_uses_existing_gerund_constructor_and_withdraws(self):
        with Engine(diagnostics=False) as engine:
            engine.learn_definition('glent means to open.')
            self.assertEqual(engine.w.seed['gerunds']['glenting'],'glent')
            self.assertNotIn('glenting',engine.w.forms)
            grounder=Grounder(engine.w.fork())
            node=grounder.pred(Ref('person','kind'),grounder.tokens('is glenting a box'),'is glenting a box',scoped=True)
            self.assertIsInstance(node,Form);self.assertEqual(node.op,'ongoing')
            self.assertTrue(any(a.predicate=='open' for a in atoms(node)))
            self.assertFalse(engine.w.events)
            engine.withdraw_lesson('glent')
            self.assertNotIn('glenting',engine.w.seed['gerunds'])

    def test_owned_possession_consequence_transfers_without_becoming_a_fact(self):
        with Engine(diagnostics=False) as engine:
            session=reader(engine,'A child norgs a box.')
            receipt=session.acquire([{'id':'definition','text':'If a person norgs a container, the person has the container.'}])
            self.assertEqual(len(receipt['action_models']),1)
            self.assertEqual({n.predicate for n in relations(session)},{'has'})
            for row in reuse(session):
                self.assertFalse(row['actual_occurrence']);self.assertFalse(row['evaluated_effects'])
                self.assertEqual(row['effect_gap'],'unmodeled_action_footprint')
                self.assertTrue(all(proof['proof_verified'] for proof in row['source_models']))
            self.assertNotIn(session.converse('Does a child have a box?')['status'],{'supported','probable'})
            self.assertFalse(engine.w.events);self.assertNotIn('norgs',engine.w.forms)
            self.assertEqual({n.predicate for n in relations(reader(engine,'An adult norgs a bottle.'))},{'has'})
            self.assertFalse(relations(reader(engine,'A machine norgs a box.')))

    def test_location_consequence_correction_reopen_and_withdraw(self):
        with tempfile.TemporaryDirectory() as directory:
            db=Path(directory)/'knowledge.db'
            with Engine(db,diagnostics=False) as engine:
                session=reader(engine,'A child glents a room.')
                receipt=session.acquire([{'id':'definition','text':'If a person glents a place, the person is in the place.'}])
                self.assertEqual(len(receipt['action_models']),1)
                self.assertEqual({n.predicate for n in relations(session)},{'in'})
                session.correct_explanation(1,{'id':'correction','text':'If a person glents a place, the person is not in the place.'})
                self.assertTrue(relations(session))
                self.assertTrue(all(isinstance(n,Form) and n.op=='not' for n in relations(session)))
                self.assertNotIn(session.converse('Is a child in a room?')['status'],{'supported','probable'})
            with Engine(db,diagnostics=False) as engine:
                session=reader(engine,'An adult glents a river.')
                self.assertTrue(relations(session))
                self.assertTrue(all(isinstance(n,Form) and n.op=='not' for n in relations(session)))
                engine.withdraw(1)
                self.assertFalse(relations(session));self.assertFalse(engine.w.events)

    def test_scoped_use_and_unowned_consequence_do_not_gain_relational_results(self):
        with Engine(diagnostics=False) as engine:
            session=reader(engine,'A person norgs a container.')
            receipt=session.acquire([{'id':'unowned','text':'If a person norgs a container, a child has the container.'}])
            self.assertFalse(receipt['action_models'])
            session.acquire([{'id':'owned','text':'If a person norgs a container, the person has the container.'}])
            for source in ('A child might norg a box.','A child does not norg a box.','A child wants to norg a box.'):
                self.assertFalse(relations(reader(engine,source)))
            engine.acquire_support([{'id':'opposed','text':'If a person norgs a container, the person does not have the container.'}],topics=['person','container'])
            self.assertFalse(relations(session))
            self.assertTrue(any(row['status']=='competing_operation_models'
                for row in session.inspect()['consensus']['operation_dependencies']))

    def test_failed_known_construction_retrieves_without_category_or_action_holes(self):
        with Engine(diagnostics=False) as engine:
            # The explicit-effect variant now has a native facilitation tree.
            # Keep this retrieval check on the still-open implicit effect.
            session=reader(engine,'Knowing your spending can help you.')
            targets=construction_targets(session.inspect())
            self.assertTrue(any(row['frame']=='help' for row in targets))
            receipt=acquire_support(engine,[
                {'id':'relevant','text':'Helping a child open a box makes it easier for the child to open the box.'},
                {'id':'unrelated','text':'A machine heats food.'}],topics=[],construction_hints=targets)
            self.assertEqual({row['source']['document'] for row in receipt['description_attempts']},{'relevant'})
            self.assertFalse(receipt['action_definitions'])
            self.assertFalse(engine.w.events)

    def test_constructed_anchor_is_not_blocked_by_unrelated_source_hole(self):
        with Engine(diagnostics=False) as engine:
            session=reader(engine,'A child takes a cup and a box, and goes home.')
            self.assertFalse(construction_targets(session.inspect()))
            self.assertTrue(any(row['kind']=='action' and row['surface']=='takes' for row in session.learning_needs()))
            repeated=reader(engine,'A child goes home and goes a box.')
            targets=construction_targets(repeated.inspect())
            self.assertTrue(any(row['frame']=='go' and any(source['span']==[22,26] for source in row['sources']) for row in targets))
            nested=reader(engine,'Knowing what you spend on a book can help you prioritize a task.')
            self.assertFalse(any(row['frame']=='help' for row in construction_targets(nested.inspect())))
            self.assertTrue({'spend','prioritize'}<={row['surface'] for row in nested.learning_needs() if row['kind']=='action'})


if __name__=='__main__':unittest.main()
