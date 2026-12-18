"""Tests for causal reading constraints. No scoring profile or answer key is involved."""
from unittest import TestCase
from engine import Machine
from prose import words
from causality import causal_checks


class CausalTests(TestCase):
    def setUp(self):
        self.m=Machine()

    def resolve(self,text,q,expected,*,scope='local',mandatory=True):
        m=self.m
        if text:m.retain(text)
        snapshot=m.dump()
        v=m.view(0)
        w=words(d.event for d in v.decisions.values() if d.observation)
        edges,required=causal_checks(v,w,q,scope)
        self.assertEqual(required,mandatory,q)
        for e in edges:
            self.assertTrue(e.relation and e.anchors)
            self.assertEqual(w[e.l].site,e.sites[0])
            self.assertEqual(w[e.r].site,e.sites[0])
        values=[(' '.join(a.raw for a in w[e.l:e.r+1]),e.role,e.sites) for e in edges]
        self.assertCountEqual(values,expected,q)
        self.assertEqual(m.dump(),snapshot)

    def test_direction_and_rival_event(self):
        self.resolve('Aria stopped because the road flooded. Bo stopped because the light changed.',
                     'Why did Bo stop?', [('the light changed','cause',(2,))])
        self.resolve('', 'Why did the light change?', [])
        self.resolve('', 'What happened because of the road flooding?', [('Aria stopped','effect',(1,))])

    def test_prefix_and_inversion(self):
        self.resolve('Because of a broken wheel, Nara stopped.', 'Why did Nara stop?',
                     [('a broken wheel','cause',(1,))])
        self.resolve('The storm caused the blackout.', 'What caused the blackout?',
                     [('The storm','cause',(2,))])
        self.resolve('', 'What did the storm cause?', [('the blackout','effect',(2,))])
        self.resolve('The leak was caused by the fracture.', 'What caused the leak?',
                     [('the fracture','cause',(3,))])
        self.resolve('', 'What was the effect of the fracture?', [('The leak','effect',(3,))])

    def test_bridge_and_retraction(self):
        self.resolve('The sky darkened. The road flooded. Therefore, Lio stayed home.',
                     'Why did Lio stay home?', [('The road flooded','cause',(2,3))])
        self.resolve('', 'What was the result of the road flooding?', [('Lio stayed home','effect',(3,2))])
        self.m.withdraw(2,source='document')
        self.resolve('', 'Why did Lio stay home?', [])

    def test_no_chronological_guess(self):
        self.resolve('The lights failed. Then Ria left. Ria left after the storm.',
                     'Why did Ria leave?', [])
        self.resolve('', 'When did Ria leave?', [],mandatory=False)
        self.resolve('Mika won because of skill. Ria left for home.', 'Why did Ria leave?', [])

    def test_ambiguous_reference(self):
        self.resolve('Ivy met Lem because she needed help.', 'Why did Ivy meet Lem?', [])
        self.resolve('Ivy ran because she was late.', 'Why did Ivy run?', [('she was late','cause',(2,))])
        self.m.entity('a','Ivy','person')
        self.m.entity('b','Ivy','person')
        self.resolve('','Why did Ivy run?', [])

    def test_no_unsupported_or_reversed_edges(self):
        self.resolve('Kofi might leave because of rain. "Kofi left because of wind." Kofi did not leave because of snow. '
                     'Kofi left if it rained. X reported Kofi left because of fog.', 'Why did Kofi leave?', [])
        self.resolve('Mia moved the car because it was raining.', 'Why did Mia move?', [])
        self.resolve('Lio called Rey because of a leak.', 'Why did Rey call Lio?', [])
        self.resolve('', 'Why did Lio call Rey?', [('a leak','cause',(7,))])

    def test_multiple_causes_and_join_guards(self):
        self.resolve('Ari left because of storms. Ari left because of fog.',
                     'Why did Ari leave?', [('storms','cause',(1,)),('fog','cause',(2,))])
        self.resolve('','Why did Ari leave?', [],scope='other')
        self.resolve('Therefore, Yan slept.', 'Why did Yan sleep?', [])

    def test_purpose_and_historical_outcome(self):
        self.resolve('Tori paused in order to rest.', 'Why did Tori pause?', [('rest','purpose',(1,))])
        self.resolve('', 'What was the purpose of Tori pausing?', [('rest','purpose',(1,))])
        self.resolve('', 'What effect did Tori cause?', [])
        self.resolve('Nadi ran so that she could catch the bus.', 'Why did Nadi run?',
                     [('she could catch the bus','purpose',(2,))])
        self.resolve('', 'What did Nadi running cause?', [])

    def test_adjacent_pronoun_is_not_an_entity(self):
        self.resolve('Lena felt tired. Therefore she stopped.', 'Why did Lena stop?',
                     [('Lena felt tired','cause',(1,2))])
        self.resolve('Lena saw Hana. Therefore she ran.', 'Why did Lena run?', [])

    def test_causal_deixis_and_prefix(self):
        self.resolve('The bus broke down. Because of this, Ayo walked home.',
                     'Why did Ayo walk home?', [('The bus broke down','cause',(1,2))])
        self.resolve('Ira arrived late. This was because the train stopped.',
                     'Why did Ira arrive late?', [('the train stopped','cause',(4,3))])

    def test_patient_motion_and_expletive_subject(self):
        self.resolve('Ira moved the cart because it was raining.',
                     'Why did Ira move?', [])
        self.resolve('', 'Why did Ira move the cart?', [('it was raining','cause',(1,))])

    def test_alternatives_remain_independent(self):
        self.resolve('Nia stopped because of heat and because of smoke.',
                     'Why did Nia stop?', [('heat','cause',(1,)),('smoke','cause',(1,))])

    def test_direction_of_results(self):
        self.resolve('Blocked drains resulted in a flood.', 'What did blocked drains result in?',
                     [('a flood','effect',(1,))])
        self.resolve('', 'What did the flood result from?', [('Blocked drains','cause',(1,))])
        self.resolve('Una rested because of fatigue.', 'For what reason did Una rest?',
                     [('fatigue','cause',(2,))])

    def test_infinitive_purpose_has_its_own_object(self):
        self.resolve('Ari shifted the boxes to uncover the hatch.',
                     'Why did Ari shift the boxes?', [('uncover the hatch','purpose',(1,))])
        self.resolve('Jules walked to the park to train the dog.',
                     'For what purpose did Jules walk to the park?', [('train the dog','purpose',(2,))])
        self.resolve('Nura went to buy bread.', 'Why did Nura go?', [('buy bread','purpose',(3,))])
        self.resolve('', 'What was the result of Ari shifting the boxes?', [])
        self.resolve('', 'Why did Ari shift the carts?', [])
        self.resolve('', 'Why did Jules train the dog?', [])

    def test_dative_destination_and_control_verb_no_purpose(self):
        self.resolve('Ria moved the crate to the hall. Ria moved the crate to storage.',
                     'Why did Ria move the crate?', [])
        self.resolve('Ari sent the parcel to her uncle.', 'Why did Ari send the parcel?', [])
        self.resolve('Vik ordered the workers to inspect the sewer.',
                     'Why did Vik order the workers?', [])
        self.resolve('Io forced the keeper to open the gate.', 'Why did Io force the keeper?', [])
        self.resolve('Lio was told to repair the valve.', 'Why was Lio told?', [])

    def test_action_requires_assertion_and_exact_patient(self):
        for action in ('did not move','might move','could have moved','wanted to move','tried to move'):
            self.resolve(f'Lora {action} the cart to lift the crate.', 'Why did Lora move the cart?', [])
        self.resolve('Alin moved the pump handle because it was raining.', 'Why did Alin move the pump?', [])
        self.resolve('', 'Why did Alin move the pump handle?', [('it was raining','cause',(6,))])

    def test_end_to_end_infinitive(self):
        from questions import ask
        m=self.m
        a,b=m.retain('Femi shifted the desk to reach the shelf. Femi packed the plates.')
        before=m.dump()
        result=ask(m,'Why did Femi shift the desk?',0)
        self.assertEqual((result.a,result.status),('reach the shelf','guess'))
        self.assertEqual(result.details['candidates'][0]['support'],[a])
        self.assertEqual(result.details['candidates'][0]['role'],'purpose')
        self.assertEqual(ask(m,'Why did Femi pack the plates?',0).status,'clarify')
        self.assertEqual(m.dump(),before)
        m.withdraw(a,source='document')
        self.assertEqual(ask(m,'Why did Femi shift the desk?',0).status,'clarify')
        self.assertEqual(ask(m,'Why did Femi shift the desk?',0,asof=b).a,'reach the shelf')
