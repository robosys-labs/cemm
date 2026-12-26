from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cemm_sapiens import (BeliefKernel, Epistemic, Evidence, QueryPlan,
                          Sapiens)
from cemm_sapiens.classroom import Classroom
from cemm_sapiens.inference import Branch
from cemm_sapiens.world import World


CURRICULA=Path(__file__).resolve().parents[1]/'curricula'


class UnifiedSituationAcceptance(TestCase):
    def test_unknown_relations_are_additive_and_functionality_is_taught(self):
        k=BeliefKernel(); obi=k.new_entity('obi'); car=k.new_entity('car'); house=k.new_entity('house')
        lagos=k.new_entity('lagos'); abuja=k.new_entity('abuja')
        k.tick(); k.add_state('owns',obi,car)
        k.tick(); k.add_state('owns',obi,house)
        self.assertEqual({x[0] for x in k.state('owns',obi)},{car,house})
        k.teach_relation('location',functional=True,source='lesson')
        k.tick(); k.add_state('location',obi,lagos)
        k.tick(); k.add_state('location',obi,abuja)
        self.assertEqual(k.state('location',obi)[0][0],abuja)
        self.assertEqual(k.state('location',obi,time=3)[0][0],lagos)

    def test_reference_binding_remains_live_inside_event(self):
        k=BeliefKernel(); mia=k.new_entity('mia'); ada=k.new_entity('ada'); ball=k.new_entity('ball')
        mention=k.mention('she','she',((mia,.5),(ada,.5)))
        event=k.add_event('carry',{'subject':mention,'object':ball})
        plan=QueryPlan(('?who',),(('role',event.identity,'subject','?who'),))
        self.assertEqual({x.value for x in k.solve(plan)},{mia,ada})
        k.update_binding(mention,((mia,.99),(ada,.01)),'later-clue')
        result=k.solve(plan)
        self.assertEqual(result[0].value,mia)
        self.assertGreater(result[0].probability,result[1].probability)

    def test_all_world_branches_enter_canonical_memory(self):
        worlds=[]
        for name,score in (('mia',0.),('ada',-1.)):
            w=World(); actor=w.introduce(name); ball=w.introduce('ball')
            w.nominate(actor,name,('person',)); w.nominate(ball,'ball',('thing',)); w.now=1
            w.record(('ι','v','op','carry'),True,(name,))
            w.record(('ι','v','subject',actor),True,(name,))
            w.record(('ι','v','object',ball),True,(name,))
            worlds.append(Branch(w,score))
        k=BeliefKernel(); hypotheses=k.ingest_worlds(worlds,'story')
        self.assertEqual(len(hypotheses),2)
        self.assertEqual(len(k.interpretations),2)
        self.assertAlmostEqual(sum(x.probability for x in hypotheses),1.)
        self.assertEqual({x.interpretation for x in k.events},set(k.interpretations))

    def test_language_is_reported_and_perception_is_observed(self):
        w=World(); item=w.introduce('ball'); w.nominate(item,'ball',('thing',)); w.now=1
        w.record(('color',item,'red'),True,('story',))
        k=BeliefKernel(); k.ingest_world(w,'story')
        self.assertEqual(k.states[-1].epistemic,Epistemic.REPORTED)
        k.ingest_perception(('track',),(('color','track','blue'),),2,'camera')
        self.assertEqual(k.states[-1].epistemic,Epistemic.OBSERVED)

    def test_event_role_goal_and_aggregation_use_one_solver(self):
        k=BeliefKernel(); mia=k.new_entity('mia'); ball=k.new_entity('ball')
        first=k.add_event('kick',{'subject':mia,'object':ball})
        k.add_event('kick',{'subject':mia,'object':ball})
        goal=k.add_goal(mia,(('state','location',ball,'goal'),))
        who=k.solve(QueryPlan(('?who',),(('event','?e','kick'),('role','?e','subject','?who'))))
        self.assertEqual(who[0].value,mia)
        count=k.solve(QueryPlan(('?e',),(('event','?e','kick'),),('count','?e')))
        self.assertEqual(count[0].value,2)
        active=k.solve(QueryPlan(('?owner',),(('goal',goal.identity,'?owner','active'),)))
        self.assertEqual(active[0].value,mia)
        self.assertEqual(first.operator,'kick')

    def test_learning_is_prediction_observation_credit_transaction(self):
        k=BeliefKernel()
        row=k.learning.transact('lesson',(('a',.5),('b',.5)),('a',),
                                  (('a',.9),('b',.1)),(('construction',.6),('reference',.4)))
        self.assertAlmostEqual(row.prediction_error,.4)
        self.assertEqual(dict(row.credit),{'construction':.6,'reference':.4})
        k.retract('lesson')
        self.assertNotIn('lesson',k.learning.transactions)

    def test_unknown_word_meaning_is_graded_inside_native_event_query(self):
        k=BeliefKernel(); mia=k.new_entity('mia'); ball=k.new_entity('ball')
        k.lexicon['daxed']=(('kick',.7),('carry',.3))
        event=k.add_event('daxed',{'subject':mia,'object':ball})
        kick=k.solve(QueryPlan(('?e',),(('event','?e','kick'),)))
        carry=k.solve(QueryPlan(('?e',),(('event','?e','carry'),)))
        self.assertEqual(kick[0].value,event.identity)
        self.assertEqual(carry[0].value,event.identity)

    def test_practice_round_trip_preserves_new_cognition(self):
        k=BeliefKernel(); a=k.new_entity('a'); b=k.new_entity('b')
        k.teach_relation('location',functional=True,source='r')
        m=k.mention('it','it',((a,.6),(b,.4)))
        k.add_goal(m,(('state','safe',m,'true'),),evidence=(Evidence('g','lesson'),))
        with TemporaryDirectory() as directory:
            path=Path(directory)/'nucleus.json'
            import json
            path.write_text(json.dumps(k.export()))
            restored=BeliefKernel.load(json.loads(path.read_text()))
        self.assertTrue(restored.relation_schemas['location'].functional)
        self.assertEqual(restored.bindings[m],k.bindings[m])
        self.assertEqual(len(restored.goals),1)

    def test_partial_percept_preserves_order_types_and_possession(self):
        model=(Sapiens.from_directory(CURRICULA)
               .teach_comprehension(CURRICULA/'child_comprehension.json')
               .read("George's wife was nearby. Her name was Nancy."))
        rows=sorted(model.nucleus.partials.values(),key=lambda x:x.time)
        self.assertEqual(rows[0].tokens[0][0],'george')
        self.assertIn('genitive',rows[0].tokens[0][1])
        self.assertEqual(rows[1].tokens[-1][0],'nancy')


class UnifiedChoiceAcceptance(TestCase):
    def test_classroom_is_knowledge_not_a_second_reasoner(self):
        self.assertFalse(hasattr(Classroom(),'choose'))

    def test_choice_does_not_use_factor_ranker_or_rescan_passage(self):
        model=Sapiens.from_directory(CURRICULA)
        model.nucleus.ranker.combine=lambda *args,**kwargs: (_ for _ in ()).throw(
            AssertionError('legacy answer ranker used'))
        model.read('Mia has the red ball.')
        answer=model.choose('Who has the red ball?',('tom','mia','ada'))
        self.assertEqual(answer.value,'mia')
        self.assertEqual(answer.status,'native-supported')

    def test_choice_order_changes_only_index(self):
        model=Sapiens.from_directory(CURRICULA).read('Mia has the red ball.')
        a=model.choose('Who has the red ball?',('tom','mia','ada'))
        b=model.choose('Who has the red ball?',('mia','ada','tom'))
        self.assertEqual(a.value,b.value)
        self.assertNotEqual(a.index,b.index)

    def test_argument_order_distinguishes_owner_from_named_object(self):
        model=(Sapiens.from_directory(CURRICULA)
               .teach_comprehension(CURRICULA/'child_comprehension.json')
               .read('Tammy has a dog named Max.'))
        answer=model.choose('Who has a dog?',('Max','Tammy','Jo'))
        self.assertEqual(answer.value,'Tammy')

    def test_naming_uses_apposition_and_pronoun_bridge_not_comention(self):
        model=(Sapiens.from_directory(CURRICULA)
               .teach_comprehension(CURRICULA/'child_comprehension.json')
               .read("In the pond was a duck named George. George's wife was there. "
                     'Her name was Nancy.'))
        answer=model.choose("What was George's wife's name?",
                            ('George','Nancy','Leonard'))
        self.assertEqual(answer.value,'Nancy')

    def test_adjacent_actions_compose_inside_temporal_episode(self):
        model=(Sapiens.from_directory(CURRICULA)
               .teach_comprehension(CURRICULA/'child_comprehension.json')
               .read('When it rains, Mia stays inside. She plays with dolls. '
                     'She has a tea party. When sunny, she goes to the park.'))
        answer=model.choose('What does Mia do when it rains?',
                            ('goes to the park','plays with dolls and has a tea party'))
        self.assertEqual(answer.value,'plays with dolls and has a tea party')
