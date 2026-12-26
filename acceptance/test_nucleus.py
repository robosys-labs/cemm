from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cemm_sapiens import (BeliefKernel, Epistemic, Evidence, FactorRanker,
                          GrammarMemory, Sapiens)
from cemm_sapiens.world import World


CURRICULA=Path(__file__).resolve().parents[1]/'curricula'


class NativeMeaningAcceptance(TestCase):
    def test_unknown_operator_uses_roles_effects_and_preserves_unresolved_rival(self):
        k=BeliefKernel(); actor=k.new_entity('mira'); item=k.new_entity('cup'); place=k.new_entity('box')
        k.teach_schema('put-location','put',('subject','object','location'),
            effects=(('location','object','location'),),source='lesson')
        first=k.observe_operator('blicked',
            {'subject':actor,'object':item,'location':place},
            (('location',item,place),),source='scene-1')
        self.assertEqual(first.candidates[0][0],'put')
        self.assertIn('blicked',dict(first.candidates))
        self.assertNotEqual(first.candidates[0][1],1.)
        second=k.observe_operator('blicked',
            {'subject':actor,'object':item,'location':place},
            (('location',item,place),),source='scene-2')
        self.assertGreater(second.candidates[0][1],first.candidates[0][1])
        self.assertEqual(k.operator_aliases()['blicked'],'put')
        k.retract('scene-2')
        self.assertIn('blicked',k.operator_alternatives)
        self.assertAlmostEqual(k.operator_alternatives['blicked'].candidates[0][1],
                               first.candidates[0][1])
        k.retract('scene-1')
        self.assertNotIn('blicked',k.operator_alternatives)

    def test_unknown_operator_remains_ambiguous_without_consequence(self):
        k=BeliefKernel(); actor=k.new_entity('mira'); item=k.new_entity('cup'); place=k.new_entity('box')
        for name,operator in (('put-location','put'),('hide-location','hide')):
            k.teach_schema(name,operator,('subject','object','location'),
                effects=(('location','object','location'),),source='lesson')
        row=k.observe_operator('daxed',
            {'subject':actor,'object':item,'location':place},source='scene')
        self.assertNotIn('daxed',k.operator_aliases())
        self.assertGreaterEqual(len(row.candidates),3)

    def test_identity_alternatives_remain_probabilistic(self):
        k=BeliefKernel()
        mia=k.new_entity('mia',('person',))
        ada=k.new_entity('ada',('person',))
        k.open_identity('she',{mia:.5,ada:.5},(Evidence('u1','language'),))
        self.assertEqual(dict(k.resolve_identity('she')),{mia:.5,ada:.5})
        resolved=dict(k.resolve_identity('she',((mia,.9),(ada,.1))))
        self.assertGreater(resolved[mia],resolved[ada])
        self.assertEqual(len(k.entities),2)
        question=k.clarification()
        self.assertEqual(question['mention'],'she')
        self.assertGreater(question['information_gain'],0.)

    def test_perceived_projected_and_counterfactual_states_do_not_overwrite(self):
        k=BeliefKernel(); obi=k.new_entity('obi'); lagos=k.new_entity('lagos'); abuja=k.new_entity('abuja')
        k.tick(); k.add_state('location',obi,lagos,epistemic=Epistemic.OBSERVED)
        k.add_state('location',obi,abuja,time=2,epistemic=Epistemic.PREDICTED)
        observed=k.state('location',obi,time=1,epistemic=(Epistemic.OBSERVED,))
        predicted=k.state('location',obi,time=2,epistemic=(Epistemic.PREDICTED,))
        self.assertEqual(observed[0][0],lagos)
        self.assertEqual(predicted[0][0],abuja)
        self.assertEqual(k.state('location',obi,time=2,epistemic=(Epistemic.OBSERVED,))[0][0],lagos)

    def test_episode_reset_consolidates_instead_of_erasing(self):
        k=BeliefKernel(); ball=k.new_entity('ball'); shelf=k.new_entity('shelf')
        k.tick(); k.add_state('location',ball,shelf)
        k.end_episode(); k.begin_episode()
        self.assertEqual(k.recall_state('location',ball)[0][0],shelf)
        self.assertIn(ball,k.entities)

    def test_language_and_perception_share_external_identity(self):
        k=BeliefKernel(); ev=(Evidence('frame-1','perception'),)
        perceived=k.external_entity('track-4','object',('perceived',),ev)
        k.alias(perceived,'ball',.9,(Evidence('point-1','joint_attention'),))
        self.assertEqual(k.candidates('ball')[0][0],perceived)

    def test_world_adapter_builds_entities_events_and_states(self):
        w=World(); mia=w.introduce('mia'); ball=w.introduce('ball')
        w.nominate(mia,'mia',('person',)); w.nominate(ball,'ball',('thing',)); w.now=1
        w.record(('ι','v0','op','move'),True,('story',))
        w.record(('ι','v0','subject',mia),True,('story',))
        w.record(('ι','v0','object',ball),True,('story',))
        w.record(('location',ball,'shelf'),True,('story',))
        k=BeliefKernel(); k.ingest_world(w,'story')
        self.assertEqual(k.events[0].operator,'move')
        self.assertTrue(any(x.relation=='location' for x in k.states))
        self.assertTrue(k.candidates('mia'))

    def test_causal_schema_executes_generic_effect(self):
        k=BeliefKernel(); obi=k.new_entity('obi'); ball=k.new_entity('ball'); shelf=k.new_entity('shelf')
        k.teach_schema('placing','place',('agent','object','destination'),
            effects=(('location','object','destination'),),source='lesson')
        k.tick(); k.add_event('place',{'agent':obi,'object':ball,'destination':shelf})
        result=k.state('location',ball,epistemic=(Epistemic.INFERRED,))
        self.assertEqual(result[0][0],shelf)

    def test_event_roles_and_reference_are_inferred_jointly(self):
        k=BeliefKernel(); mia=k.new_entity('mia'); ada=k.new_entity('ada'); ball=k.new_entity('ball')
        proposals=k.propose_event('carry',{
            'subject':{mia:.75,ada:.25},'object':ball})
        self.assertEqual(dict(proposals[0].roles)['subject'],mia)
        self.assertAlmostEqual(sum(x.probability for x in proposals),1.)
        self.assertEqual(len(proposals),2)

    def test_typed_temporal_quantity_identity_and_partitive_operators(self):
        k=BeliefKernel(); a=k.new_entity('a'); b=k.new_entity('b'); c=k.new_entity('c')
        k.add_temporal('wednesday','before','friday')
        self.assertEqual(k.order(('friday','wednesday')),('wednesday','friday'))
        k.add_state('duration',a,'3'); k.add_state('duration',b,'8'); k.add_state('duration',c,'8')
        self.assertEqual(set(k.extrema('duration',(a,b,c))),{b,c})
        k.add_state('price',a,'20'); k.add_state('price',b,'20')
        self.assertTrue(k.equal_by('price',a,b))
        self.assertEqual(k.partitive(('top','middle','bottom'),-1),'bottom')
        self.assertEqual(k.query(('extrema','duration',(a,b,c),'max')),
                         k.extrema('duration',(a,b,c)))

    def test_source_retraction_removes_derived_schema_and_evidence(self):
        k=BeliefKernel(); a=k.new_entity('a'); b=k.new_entity('b')
        e=(Evidence('correction-1','report'),)
        k.add_state('owner',a,b,evidence=e)
        k.teach_schema('s','give',('subject','object'),effects=(('owner','object','subject'),),source='correction-1')
        k.retract('correction-1')
        self.assertFalse(k.states); self.assertNotIn('s',k.schemas)

    def test_contradicted_unresolved_and_unknown_are_distinct(self):
        k=BeliefKernel(); a=k.new_entity('a')
        k.add_state('open',a,'true',epistemic=Epistemic.DENIED)
        k.add_state('color',a,'blue',epistemic=Epistemic.UNRESOLVED)
        self.assertEqual(k.classify('open',a,'true'),'contradicted')
        self.assertEqual(k.classify('color',a,'blue'),'unresolved')
        self.assertEqual(k.classify('owner',a,'nobody'),'unknown')


class LearningAcceptance(TestCase):
    def test_academic_role_lesson_transfers_to_novel_words(self):
        grammar=GrammarMemory()
        grammar.teach('Mia daxed the ball',
                      {'subject':'Mia','operator':'daxed','object':'ball'},'lesson-1','svo')
        roles,_,name=grammar.parse('Tobi glorped the cup')[0]
        self.assertEqual(name,'svo')
        self.assertEqual(roles,{'subject':'tobi','operator':'glorped','object':'cup'})

    def test_ranker_learns_channel_reliability_without_cross_scale_scores(self):
        ranker=FactorRanker()
        self.assertIsNone(ranker.combine((('a',{'x':100.}),('b',{'y':-200.}))).value)
        for i in range(4):
            ranker.learn(f'a{i}','a',1.)
            ranker.learn(f'b{i}','b',0.)
        result=ranker.combine((('a',{'x':100.}),('b',{'y':-200.})))
        self.assertEqual(result.value,'x')
        self.assertGreater(result.alternatives[0][1],.5)

    def test_learning_controller_dispatches_prediction_error(self):
        k=BeliefKernel()
        self.assertEqual(k.learn_ranking('feedback','event',1.),'ranker_updated')
        self.assertGreater(k.ranker.reliability('event'),.5)
        self.assertIn('feedback',k.learning.events)

    def test_missing_answer_feedback_repairs_structure(self):
        m=Sapiens.from_directory(CURRICULA)
        m.read('Mia has a ball. Tom has a cup.')
        question='Who moved the ball?'
        self.assertIsNone(m.ask(question).value)
        self.assertEqual(m.diagnose_correction(question,'mia',source='feedback'),
                         'structure_learned')
        self.assertEqual(m.ask(question).value,'mia')

    def test_taught_construction_enters_normal_event_graph(self):
        m=Sapiens.from_directory(CURRICULA)
        m.teach_grammar('Mia daxed the ball',operator='daxed',subject='Mia',
                        object='ball',source='grammar-1',name='svo-novel')
        m.read('Tobi glorped the cup.')
        self.assertTrue(any(row.atom[0]=='ι' and row.atom[2]=='op' and row.atom[3]=='glorped'
                            for row in m.branches[0].world.live()))

    def test_agent_retrieves_previous_episode_after_attention_reset(self):
        m=Sapiens.from_directory(CURRICULA)
        m.read('Mia has the red ball.')
        self.assertEqual(m.ask('Who has the red ball?').value,'mia')
        m.new_episode()
        self.assertEqual(m.ask('Who has the red ball?').value,'mia')

    def test_nucleus_persists_with_practice(self):
        m=Sapiens.from_directory(CURRICULA)
        m.nucleus.grammar.teach('Mia daxed the ball',
            {'subject':'Mia','operator':'daxed','object':'ball'},'g1','svo')
        with TemporaryDirectory() as directory:
            path=Path(directory)/'practice.json'; m.save_practice(path)
            restored=Sapiens.from_directory(CURRICULA).load_practice(path)
        self.assertEqual(restored.nucleus.grammar.parse('Ada moved the cup')[0][0]['subject'],'ada')

