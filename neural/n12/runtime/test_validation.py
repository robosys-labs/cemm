"""Execution invariants spanning competition, journal cuts, inverse writes and language."""
from unittest import TestCase
from unittest.mock import patch
from itertools import permutations
import numpy as np
from engine import Machine
from questions import ask
from test_language import scene,grant,read
from nucleus.validation import validate_support,unify
from composition import Port

class Execution(TestCase):
    def test_wrong_leader_can_never_win(self):
        m=Machine()
        m.retain('Tina designed the radio in 1976. Ali painted a gate in 2019.')
        before=m.dump()
        q='When did Tina design the radio?'
        with patch('reading.logits',lambda x:-np.arange(len(x),dtype=float)):
            answer=ask(m,q,0,audit=True)
            self.assertEqual(answer.details['raw'],'Tina')
            self.assertEqual(answer.details['validation']['eligible'],1)
            self.assertEqual(answer.a,'1976')
            self.assertEqual(ask(m,q,0).a,'1976')
            self.assertEqual(ask(m,q,0,choices=['Tina','2019']).status,'clarify')
            self.assertEqual(ask(m,q,0,choices=['2019','1976']).a,'1976')
        self.assertEqual(before,m.dump())

    def test_swap_premises(self):
        for a,b in permutations(('Jana','Ahmed','Lin'),2):
            m=Machine()
            m.retain(f'{a} designed the radio in 1976. {b} painted a gate in 2019.')
            for q in [f'What did {a} paint?',f'When did {b} design the radio?',
                      f'When did {a} sell the radio?', 'Who painted the radio?',
                      'Who designed the gate?','Who sold the radio?']:
                with self.subTest(q=q):self.assertEqual(ask(m,q,0).status,'clarify')
    def test_agent_in_passive_adjunct(self):
        m=Machine()
        m.retain('The bike was fixed by Eunice in Port Vale. The fan was fixed by Eunice in Mena.')
        self.assertEqual(ask(m,'Where did Eunice fix the bike?',0).a,'Port Vale')
        self.assertEqual(ask(m,'Where did Eunice fix the lock?',0).status,'clarify')
    def test_reconstruct_write(self):
        self.assertEqual(ask(scene(),'Why does Obi own the ball?',1).status,'unknown')
        m,n=grant('Obi gave the ball to Ada.')
        q='Why does Ada own the ball?'
        a=ask(m,q,1)
        self.assertEqual(a.status,'supported')
        self.assertTrue(any('#'+str(n) in line for line in a.trace))
        read(m,'Ada gave the ball to Obi.',2,verified=True)
        self.assertEqual(ask(m,q,3).status,'clarify')
        self.assertEqual(ask(m,q,3,asof=n).a,a.a)
    def test_distinguish_contexts(self):
        m=Machine()
        i,j=m.retain('One record. Another record.')
        k,=m.retain('Other document.')
        v=m.view(0)
        def evidence(v,*ids):return tuple(v.decisions[n].observation for n in ids)
        self.assertTrue(validate_support(v,(i,j),evidence(v,i,j)))
        for ids,claims in [((i,j),evidence(v,j,i)),((i,j),evidence(m.view(0),i,j)),
                           ((i,i),evidence(v,i,i)),((i,k),evidence(v,i,k)),((i,j),evidence(v,i))]:
            self.assertFalse(validate_support(v,ids,claims))
        m.withdraw(i,source='document')
        self.assertFalse(validate_support(m.view(0),(i,j),evidence(v,i,j)))

    def test_pronoun_does_not_create_an_entity(self):
        m=Machine()
        m.retain('Hana Osei repaired a bike. She designed the radio in 1976.')
        q='Who designed the radio?'
        for query,a,expected in ((q,'Hana Osei',[1,2]),('When did Hana Osei design the radio?','1976',[2,1]),
                                 ('What did Hana Osei design?','radio',[2,1])):
            r=ask(m,query,0)
            self.assertEqual(r.a,a)
            self.assertEqual(r.details['candidates'][0]['support'],expected)
        m.withdraw(1,source='document')
        self.assertEqual(ask(m,q,0).status,'clarify')
        self.assertEqual(ask(m,q,0,asof=2).a,'Hana Osei')
        m=Machine()
        m.retain('Asha met Lan. She designed the radio in 1976.')
        self.assertEqual(ask(m,q,0).status,'clarify')
    def test_same_slot_must_unify_in_both_directions(self):
        def port(i):return Port(('id',i),str(i),i,i,i)
        edges=[(1,port(1),port(2),(1,)),(2,port(2),port(3),(2,)),(3,port(3),port(1),(3,))]
        for order in permutations([(1,0,1),(2,1,2),(3,2,0)]):
            (env,ids),=unify(edges,order)
            self.assertEqual({k:v.key[1] for k,v in env.items()},{0:1,1:2,2:3})
            self.assertEqual(set(ids),{1,2,3})
            self.assertFalse(list(unify(edges[:2],order)))
        self.assertFalse(list(unify(edges,[(1,0,0)])))
    def test_relational_premise_ablation(self):
        for story,q,a in [
          ('The pen is in the box. The box is inside the office.', 'Which room is the pen in?', 'office'),
          ('Mara owns the stool. The stool is round.',"What shape is Mara's stool?",'round'),
          ('The port is near the fort. The bridge is near the fort.',
           'Which landmark is near both the port and the bridge?','fort')]:
            for remove in (1,2):
                m=Machine()
                m.retain(story)
                r=ask(m,q,0)
                self.assertEqual(r.a,a)
                self.assertEqual(set(r.details['candidates'][0]['support']),{1,2})
                m.withdraw(remove,source='document')
                self.assertNotEqual(ask(m,q,0).status,'guess')
                self.assertEqual(ask(m,q,0,asof=2).a,a)
    def test_intervening_removal_breaks_carry(self):
        m=Machine()
        m.retain('Ivy packed a cup in a crate. Ivy removed the cup. Lina shipped the crate to Rome.')
        self.assertEqual(ask(m,'Who shipped the crate containing the cup to Rome?',0).status,'clarify')
    def test_question_has_no_authority_to_create_cause(self):
        m=Machine()
        m.retain('The dock closed after the fog lifted.')
        q='Why did the dock close?'
        self.assertEqual(ask(m,q,0,choices=['the fog lifted','the tide rose']).status,'clarify')

    def test_state_across_causal_reference(self):
        q='Why was Keira happy to arrive?'
        m=Machine()
        m.retain('At dawn, Keira arrived happy. She was happy because the train ran early.')
        result=ask(m,q,0)
        self.assertEqual(result.a,'the train ran early')
        self.assertEqual(result.details['candidates'][0]['support'],[2,1])
        for foil in ('Why was Keira happy to leave?', 'Why was Bo happy to arrive?', 'Why did Keira arrive?'):
            self.assertEqual(ask(m,foil,0).status,'clarify')
        m.withdraw(1,source='document')
        self.assertEqual(ask(m,q,0).status,'clarify')
        self.assertEqual(ask(m,q,0,asof=2).a,result.a)
    def test_competing_actor_does_not_satisfy_explanation(self):
        m=Machine()
        m.retain('Jan met Amil. He stopped because the siren sounded.')
        self.assertEqual(ask(m,'Why did Jan stop?',0).status,'clarify')
        self.assertEqual(ask(m,'Why did Amil stop?',0).status,'clarify')
