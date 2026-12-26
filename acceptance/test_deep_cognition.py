import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cemm_sapiens import BeliefKernel, Epistemic, Evidence, QueryPlan, Sapiens


CURRICULA=Path(__file__).resolve().parents[1]/'curricula'


class DeepNativeRepresentationAcceptance(TestCase):
    def test_phase_is_separate_from_truth_source(self):
        k=BeliefKernel(); mia=k.new_entity('mia'); stage=k.new_entity('stage')
        plan=k.add_frame('sing',{'subject':mia,'location':stage},phase='intended',
                         modality=Epistemic.REPORTED)
        fact=k.add_frame('sleep',{'subject':mia},phase='actual',
                         modality=Epistemic.REPORTED)
        intended=k.solve(QueryPlan(('?f',),(('frame','?f','sing'),
                                             ('phase','?f','intended'))))
        actual=k.solve(QueryPlan(('?f',),(('frame','?f','sleep'),
                                          ('phase','?f','actual'))))
        self.assertEqual(intended[0].value,plan.identity)
        self.assertEqual(actual[0].value,fact.identity)
        self.assertFalse(k.solve(QueryPlan(('?f',),(('frame','?f','sing'),
                                                     ('phase','?f','actual')))))

    def test_causal_path_preserves_kind_sign_confidence_and_proof(self):
        k=BeliefKernel(); child=k.new_entity('child'); door=k.new_entity('door')
        evidence=(Evidence('experience-1','intervention'),)
        push=k.add_frame('push',{'subject':child,'object':door},evidence=evidence)
        opening=k.add_frame('open',{'subject':door},evidence=evidence)
        alarm=k.add_frame('alarm',{'subject':door},evidence=evidence)
        k.add_cause(push.identity,opening.identity,kind='physical',confidence=.9,
                    evidence=evidence)
        k.add_cause(opening.identity,alarm.identity,kind='prevent',direction=-1,
                    confidence=.8,evidence=evidence)
        positive=k.causal_paths(push.identity,opening.identity)
        signed=k.causal_paths(push.identity,alarm.identity,positive=False)
        self.assertAlmostEqual(positive[0][2],.9)
        self.assertEqual(signed[0][1],-1)
        self.assertAlmostEqual(signed[0][2],.72)

    def test_quantity_ledger_keeps_units_time_and_derivation(self):
        k=BeliefKernel(); mia=k.new_entity('mia')
        evidence=(Evidence('allowance','report'),)
        k.add_quantity(mia,'money',5,unit='dollar',operation='set',time=1,
                       evidence=evidence)
        k.add_quantity(mia,'money',2.5,unit='dollar',operation='add',time=2,
                       evidence=evidence)
        current=k.quantity(mia,'money',unit='dollar',time=2)[0][0]
        earlier=k.quantity(mia,'money',unit='dollar',time=1)[0][0]
        self.assertEqual((earlier.value,current.value),(5.,7.5))
        self.assertEqual(k.numeric_transitions[-1].before,5.)
        self.assertEqual(k.numeric_transitions[-1].after,7.5)

    def test_collection_identity_preserves_members_and_collective_mode(self):
        k=BeliefKernel(); mia=k.new_entity('mia'); ada=k.new_entity('ada')
        group=k.new_collection({mia:.9,ada:.7},label='friends',mode='collective')
        rows=k.solve(QueryPlan(('?member',),(('member',group,'?member'),)))
        self.assertEqual({x.value for x in rows},{mia,ada})
        self.assertEqual(k.collections[group].mode,'collective')
        self.assertGreater(rows[0].probability,rows[1].probability)

    def test_learned_role_types_reject_incompatible_identity(self):
        k=BeliefKernel(); mia=k.new_entity('mia',('person',)); lagos=k.new_entity('lagos',('place',))
        k.teach_role('travel','destination',{'place':1.},source='grounding')
        self.assertGreater(k.role_compatibility('travel','destination',lagos),
                           k.role_compatibility('travel','destination',mia))

    def test_new_memory_retracts_by_source_and_round_trips(self):
        k=BeliefKernel(); mia=k.new_entity('mia'); ball=k.new_entity('ball')
        proof=(Evidence('lesson-x','report'),)
        action=k.add_frame('throw',{'subject':mia,'object':ball},evidence=proof)
        result=k.add_frame('move',{'subject':ball},evidence=proof)
        k.add_cause(action.identity,result.identity,evidence=proof)
        k.add_quantity(ball,'count',1,evidence=proof)
        group=k.new_collection((mia,ball),label='pair',evidence=proof)
        k.add_boundary('outcome',('moved',),evidence=proof)
        restored=BeliefKernel.load(json.loads(json.dumps(k.export())))
        self.assertIn(action.identity,restored.frames)
        self.assertTrue(restored.causes and restored.quantities)
        self.assertIn(group,restored.collections)
        restored.retract('lesson-x')
        self.assertNotIn(action.identity,restored.frames)
        self.assertFalse(restored.causes)
        self.assertFalse(restored.quantities)
        self.assertNotIn(group,restored.collections)


class ChildLikeCompositionAcceptance(TestCase):
    def model(self,story):
        return (Sapiens.from_directory(CURRICULA)
                .teach_comprehension(CURRICULA/'child_comprehension.json')
                .read(story,source='novel-child-story'))

    def test_goal_motivates_practice_across_clauses(self):
        model=self.model('Mia wanted to play on a team. '
                         'Mia went to the park to practice.')
        answer=model.choose('Why was Mia practicing?',
                            ('She wanted to play on a team',
                             'She wanted to avoid her homework'))
        self.assertEqual(answer.value,'She wanted to play on a team')

    def test_projected_lateness_motivates_urgent_action(self):
        model=self.model('Josh had to go to school. Otherwise Josh would be late.')
        answer=model.choose('Why was Josh in a hurry?',
                            ('Josh was late','Josh wanted to go home'))
        self.assertEqual(answer.value,'Josh was late')

    def test_same_document_source_does_not_make_every_clause_a_cause(self):
        model=self.model('Mia opened the box. Ada washed the cup. Tom slept.')
        self.assertFalse(model.nucleus.causes)

    def test_unknown_operation_learning_remains_probabilistic(self):
        k=BeliefKernel(); mia=k.new_entity('mia'); ball=k.new_entity('ball')
        k.teach_schema('carry-schema','carry',('subject','object'),
                       effects=(('owner','object','subject'),),source='lesson')
        row=k.observe_operator('dax',{'subject':mia,'object':ball},
                               (('owner',ball,mia),),source='experience')
        self.assertEqual(row.candidates[0][0],'carry')
        self.assertGreater(row.candidates[0][1],row.candidates[-1][1])
        self.assertIn('experience',k.learning.transactions)

