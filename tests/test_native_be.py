from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
import unittest

from cemm_sapiens import Epistemic, Sapiens


class NativeBeTests(unittest.TestCase):
    def _state(self,text,relation,subject,*,time=None,epistemic=None):
        child=Sapiens().read(text,source='story')
        entity,=child.current.resolve(subject,False)
        return child,child.nucleus.state(relation,entity,time=time,epistemic=epistemic)

    def test_learned_be_paradigm_has_explicit_form_features(self):
        child=Sapiens()
        lex=child.language.lexicon
        self.assertTrue(lex.word('is').has('tense:present'))
        self.assertTrue(lex.word('was').has('tense:past'))
        self.assertTrue(lex.word('been').has('aspect:perfect-participle'))
        self.assertTrue(lex.word('being').has('aspect:progressive-participle'))
        self.assertFalse(lex.word('was').has('form:completed'))

    def test_academic_form_grounding_is_live_and_retractable(self):
        child=Sapiens()
        lesson={'revision':1,'forms':{'wuz':'be'},'paradigm_features':{
            'be':{'wuz':['tense:past','agreement:singular']}}}
        child.language.learn(lesson,'teacher:be-form')
        self.assertEqual(child.language.lemma('wuz'),'be')
        self.assertTrue(child.language.lexicon.word('wuz').has('tense:past'))
        child.language.retract('teacher:be-form')
        self.assertNotEqual(child.language.lemma('wuz'),'be')
        self.assertFalse(child.language.lexicon.word('wuz').has('tense:past'))

    def test_be_native_meaning_rule_can_be_forgotten_relearned_and_retracted(self):
        child=Sapiens()
        text='The lion is strong.'
        self.assertTrue(any(row['op']=='state' for row in
                            child.language.statements(text)[0].claims))

        lesson=deepcopy(child.language.lessons['curriculum:be'])
        self.assertTrue(child.language.retract('curriculum:be'))
        self.assertEqual(child.language.lemma('is'),'is')
        self.assertFalse(child.language.lexicon.word('is').has('cop'))
        claims=child.language.statements(text)[0].claims
        self.assertFalse(any(row['op']=='state' for row in claims))

        child.language.learn(lesson,'teacher:be')
        state=next(row for row in child.language.statements(text)[0].claims
                   if row['op']=='state')
        self.assertEqual(state['_semantic_sources'],'teacher:be')
        grounded=child.read(text,source='story')
        native=next(row for row in grounded.nucleus.states
                    if row.relation=='attribute')
        self.assertIn(('teacher:be','semantic_rule'),
                      {(e.source,e.channel) for e in native.evidence})
        self.assertTrue(child.language.retract('teacher:be'))
        self.assertFalse(any(row['op']=='state' for row in
                             child.language.statements(text)[0].claims))

    def test_novel_copular_operator_uses_same_teachable_rule_runtime(self):
        child=Sapiens()
        lesson={'revision':1,
                'cues':{'cop':['zai'],'stable':['zai'],'state':['zai']},
                'semantic_rules':[{
                    'id':'zai.attribute',
                    'match':{'operator':'zai','roles_all':['actor','attribute']},
                    'emit':[{'op':'state','actor':'$actor','relation':'attribute',
                             'value':'$attribute'}]}]}
        child.language.learn(lesson,'teacher:zai')
        claims=child.language.statements('The lion zai hungry.')[0].claims
        state=next(row for row in claims if row['op']=='state')
        self.assertEqual((state['relation'],state['value']),('attribute','hungry'))
        self.assertEqual(state['_semantic_sources'],'teacher:zai')
        child.language.retract('teacher:zai')
        remaining=child.language.statements('The lion zai hungry.')
        self.assertFalse(any(row['op']=='state' for proposal in remaining
                             for row in proposal.claims))

    def test_semantic_rule_learning_and_forgetting_survive_checkpoint(self):
        child=Sapiens()
        child.language.retract('curriculum:be')
        with TemporaryDirectory() as folder:
            path=Path(folder)/'forgotten.json'; child.save(path)
            restored=Sapiens.load(path)
        claims=restored.language.statements('The lion is strong.')[0].claims
        self.assertFalse(any(row['op']=='state' for row in claims))

    def test_same_memory_rules_compile_assertions_and_questions(self):
        child=Sapiens().read(
            'The lion is red. The lion is in the cave. The lion is an animal.',
            source='story')
        expected={'Where is the lion?':'cave',
                  'What color is the lion?':'red',
                  'What is the lion?':'animal',
                  'Is the lion red?':True,
                  'Is the lion in the cave?':True,
                  'Is the lion an animal?':True}
        for question,value in expected.items():
            decision=child.decide(question)
            self.assertEqual((decision.status,decision.value),('supported',value))
            self.assertTrue(all(term[0] in ('state','qualified','not')
                                for plan in decision.program for term in plan))
            self.assertTrue(any(source=='curriculum:be'
                                for source in decision.evidence))

        identity=Sapiens().read('The animal is Simba.',source='story')
        self.assertEqual(identity.decide('Who is Simba?').value,'animal')

    def test_passive_construction_is_living_memory_not_runtime_branch(self):
        language=Sapiens().language
        lesson=deepcopy(language.lessons['curriculum:be'])
        rule=next(dict(row) for row in lesson['construction_rules']
                  if row['id']=='be.passive')
        lesson['construction_rules']=[row for row in lesson['construction_rules']
                                      if row['id']!='be.passive']
        self.assertTrue(language.retract('curriculum:be'))
        language.learn(lesson,'teacher:be-without-passive')
        without=Sapiens(language=language).read(
            'The lion was caught in a net.',source='story')
        self.assertFalse(any(row.relation=='condition' for row in without.nucleus.states))

        rule.pop('source',None)
        language.learn({'revision':1,'construction_rules':[rule]},'teacher:passive')
        restored=Sapiens(language=language).read(
            'The lion was caught in a net.',source='story')
        condition=next(row for row in restored.nucleus.states
                       if row.relation=='condition')
        self.assertIn(('teacher:passive','semantic_rule'),
                      {(e.source,e.channel) for e in condition.evidence})

    def test_inverse_state_and_activity_are_from_the_same_living_package(self):
        child=Sapiens().read(
            "The lion's name is Simba. The ball was blue. The lion is running.",
            source='story')
        expected={"What is the lion's name?":'Simba',
                  'What was blue?':'ball',
                  'What is the lion doing?':'run'}
        for question,value in expected.items():
            decision=child.decide(question)
            self.assertEqual((decision.status,decision.value),('supported',value))
            self.assertIn('curriculum:be',decision.evidence)
        child.retract('curriculum:be')
        for question in expected:
            decision=child.decide(question)
            self.assertNotIn('curriculum:be',decision.evidence)
            self.assertFalse(any(term[0] in ('state','historical_state','frame','phase')
                                 for plan in decision.program for term in plan))

    def test_repeated_grounded_readings_induce_transfer_and_retract_native_rule(self):
        child=Sapiens()
        child.language.learn({'revision':1,
                              'cues':{'cop':['zai'],'stable':['zai'],'state':['zai']}},
                             'teacher:form')
        child.read('The lion zai strong. The lion is strong.',source='book1')
        self.assertFalse(any(row['id'].startswith('induced.') for row in
                             child.language.scene.lex.data['semantic_rules']))
        child.read('The tiger zai hungry. The tiger is hungry.',source='book2')
        induced=[row for row in child.language.scene.lex.data['semantic_rules']
                 if row['id'].startswith('induced.')]
        self.assertEqual(len(induced),1)
        self.assertEqual(induced[0]['support'],['book1','book2'])

        child.read('The bear zai tired.',source='probe')
        bear,=child.current.resolve('bear',False)
        state=child.nucleus.state('attribute',bear)
        self.assertEqual(child.current.display(state[0][0]),'tired')
        self.assertAlmostEqual(state[0][2].confidence,2/3)
        self.assertTrue(any(e.source.startswith('learned:semantic:')
                            for e in state[0][2].evidence))

        with TemporaryDirectory() as folder:
            path=Path(folder)/'induced.json';child.save(path)
            restored=Sapiens.load(path)
        self.assertTrue(any(row['id'].startswith('induced.') for row in
                            restored.language.scene.lex.data['semantic_rules']))
        restored.retract('book2')
        self.assertFalse(any(row['id'].startswith('induced.') for row in
                             restored.language.scene.lex.data['semantic_rules']))

    def test_prior_experience_plus_grammar_induces_be_meaning_across_forms(self):
        child=Sapiens()
        grammar=deepcopy(child.language.lessons['curriculum:be'])
        grammar.pop('semantic_rules');grammar.pop('construction_rules')
        child.retract('curriculum:be')
        child.language.learn(grammar,'teacher:be-grammar')

        child.observe('lion','attribute','strong',source='sense1')
        child.read('The lion is strong.',source='book1')
        child.observe('tiger','attribute','hungry',source='sense2')
        child.read('The tiger is hungry.',source='book2')
        induced=[row for row in child.language.scene.lex.data['semantic_rules']
                 if row['id'].startswith('induced.')]
        self.assertEqual(len(induced),1)
        self.assertEqual(induced[0]['match']['operator'],'be')
        self.assertEqual(induced[0]['support'],
                         ['book1','book2','sense1','sense2'])

        claims=child.language.statements('The bear was hungry.')[0].claims
        state=next(row for row in claims if row['op']=='state')
        self.assertEqual((state['relation'],state['value'],state['_tense']),
                         ('attribute','hungry','past'))
        self.assertAlmostEqual(state['_semantic_confidence'],2/3)
        child.read('The bear was hungry.',source='probe')
        bearer,=child.current.resolve('bear',False)
        learned=next(row for row in child.nucleus.states
                     if row.relation=='attribute' and row.subject==bearer)
        self.assertAlmostEqual(learned.confidence,2/3)
        self.assertEqual({(e.source,e.channel) for e in learned.evidence
                          if e.channel=='semantic_support'},
                         {(x,'semantic_support') for x in
                          ('book1','book2','sense1','sense2')})

        child.retract('sense2')
        self.assertFalse(any(row['id'].startswith('induced.') for row in
                             child.language.scene.lex.data['semantic_rules']))

    def test_comparison_is_a_teachable_native_relation_not_a_be_branch(self):
        child=Sapiens().read(
            'Mia is taller than Obi. Obi is taller than Ada.',source='story')
        decision=child.decide('Is Mia taller than Ada?')
        self.assertEqual((decision.status,decision.value),('supported',True))
        self.assertEqual(decision.program,
                         ((('state','compare:taller',
                            child.current.resolve('mia',False)[0],
                            child.current.resolve('ada',False)[0]),),))
        schema=child.nucleus.relation_schema('compare:taller')
        self.assertFalse(schema.functional)
        self.assertTrue(schema.transitive)
        self.assertIn('curriculum:be',schema.sources)

    def test_copula_compiles_class_attribute_and_location_separately(self):
        child,kind=self._state('The lion is an animal.','kind','lion')
        self.assertEqual(child.current.display(kind[0][0]),'animal')
        child,attribute=self._state('The lion is strong.','attribute','lion')
        self.assertEqual(child.current.display(attribute[0][0]),'strong')
        child,location=self._state('The lion is in the cave.','location','lion')
        self.assertEqual(child.current.display(location[0][0]),'cave')
        self.assertFalse(child.nucleus.state('kind',child.current.resolve('lion',False)[0]))

    def test_definite_nominal_is_identity_not_classification(self):
        child=Sapiens().read('The animal is the lion.',source='story')
        animal,=child.current.resolve('animal',False)
        lion,=child.current.resolve('lion',False)
        self.assertFalse(child.nucleus.state('kind',animal))
        self.assertIn(lion,{x for x,_,_ in child.nucleus.state('identity',animal)})
        self.assertEqual({x for x,_ in child.nucleus.binding_options(animal)},
                         {animal,lion})

    def test_class_belief_resolves_later_unique_definite_description(self):
        child=Sapiens().read('Simba is a lion. The lion is hungry.',source='story')
        simba,=child.current.resolve('simba',False)
        attributes=child.nucleus.state('attribute',simba)
        self.assertEqual(child.current.display(attributes[0][0]),'hungry')

        child=Sapiens().read('A lion is in the cave. The animal is hungry.',
                             source='story')
        lion,=child.current.resolve('lion',False)
        attributes=child.nucleus.state('attribute',lion)
        self.assertEqual(child.current.display(attributes[0][0]),'hungry')

    def test_ambiguous_definite_class_preserves_competing_identities(self):
        child=Sapiens().read(
            'Simba is a lion. Nala is a lion. The lion is hungry.',source='story')
        state=next(x for x in child.nucleus.states if x.relation=='attribute')
        self.assertIn(state.subject,child.nucleus.mentions)
        options={child.current.display(x) for x,_ in
                 child.nucleus.binding_options(state.subject)}
        self.assertEqual(options,{'Simba','Nala'})

    def test_existential_be_preserves_existence_and_place(self):
        child,existence=self._state('There is a lion in the cave.','exists','lion')
        self.assertEqual(child.current.display(existence[0][0]),'true')
        lion,=child.current.resolve('lion',False)
        self.assertEqual(child.current.display(child.nucleus.state('location',lion)[0][0]),
                         'cave')

    def test_past_perfect_and_future_are_distinct_native_intervals(self):
        past,rows=self._state('The lion was hungry.','attribute','lion',time=0)
        self.assertEqual(past.current.display(rows[0][0]),'hungry')
        lion,=past.current.resolve('lion',False)
        self.assertFalse(past.nucleus.state('attribute',lion))
        self.assertEqual(next(x for x in past.nucleus.events if x.operator=='be').tense,'past')

        perfect,rows=self._state('The lion has been hungry.','attribute','lion',time=0)
        self.assertEqual(perfect.current.display(rows[0][0]),'hungry')
        self.assertIn('perfect',next(x for x in perfect.nucleus.events
                                     if x.operator=='be').aspect)

        future,rows=self._state('The lion will be hungry.','attribute','lion',time=2,
                                epistemic=(Epistemic.PREDICTED,))
        self.assertEqual(future.current.display(rows[0][0]),'hungry')
        lion,=future.current.resolve('lion',False)
        self.assertFalse(future.nucleus.state('attribute',lion))

    def test_progressive_is_factual_ongoing_not_counterfactual(self):
        child=Sapiens().read('The lion is running.',source='story')
        event=next(x for x in child.nucleus.events if x.operator=='run')
        self.assertEqual(event.epistemic,Epistemic.REPORTED)
        self.assertEqual(event.aspect,('progressive',))
        self.assertEqual(child.nucleus.frames['frame:'+event.identity].phase,'ongoing')

    def test_negated_attribute_does_not_invent_not_entity_as_class(self):
        child=Sapiens().read('The lion is not hungry.',source='story')
        lion,=child.current.resolve('lion',False)
        denied=child.nucleus.state('attribute',lion,
                                   epistemic=tuple(Epistemic),polarity=-1)
        self.assertEqual(child.current.display(denied[0][0]),'hungry')
        self.assertEqual(denied[0][2].epistemic,Epistemic.REPORTED)
        self.assertFalse(child.nucleus.state('kind',lion,
                                             epistemic=tuple(Epistemic)))

    def test_projected_negative_keeps_both_projection_and_polarity(self):
        child=Sapiens().read('The lion will not be hungry.',source='story')
        lion,=child.current.resolve('lion',False)
        rows=child.nucleus.state('attribute',lion,time=2,
                                 epistemic=(Epistemic.PREDICTED,),polarity=-1)
        self.assertEqual(child.current.display(rows[0][0]),'hungry')

    def test_temporal_form_profile_survives_checkpoint(self):
        child=Sapiens().read('The lion has been hungry.',source='story')
        with TemporaryDirectory() as folder:
            path=Path(folder)/'be.json'; child.save(path)
            restored=Sapiens.load(path)
        event=next(x for x in restored.nucleus.events if x.operator=='be')
        self.assertEqual((event.tense,event.aspect),('present',('perfect',)))
        frame=restored.nucleus.frames['frame:'+event.identity]
        self.assertEqual((frame.tense,frame.aspect),('present',('perfect',)))


if __name__=='__main__':unittest.main()
