"""Invariant tests for bounded learning, uncertainty and hypothetical state."""
import copy
import unittest
from cemm_grounded import Engine, Ref, Form, Number, atom, Gap
from cemm_grounded.model import Root, decode
from cemm_grounded.reasoning import Reasoner, verify
from cemm_grounded.audit import verify_transitions

K=lambda s:Ref(s,'kind')
def state(s,d,v):return atom('state',subject=K(s),dimension=d,value=v)
def isa(s,k):return atom('isa',subject=K(s),kind=K(k))
def transfer(a,b,n):return atom('transfer_volume',source=Ref(a),destination=Ref(b),quantity=n)
def snapshot(e):return copy.deepcopy((e.seq,e.w.claims,e.w.entities,e.w.history,e.w.events,e.w.gaps))
def amounts(r):return {(decode(s['subject']).name,s['dimension']):decode(s['value']) for s in r['state']}

class Rehearsal(unittest.TestCase):
    def test_constituent_identity_and_no_witness(self):
        with Engine() as e:
            e.read('A flarn is vesk device. Vesk is machine.')
            for q in (isa('flarn','machine'),isa('flarn','device'),isa('flarn','vesk')):
                a=e.ask_meaning(q);self.assertEqual(a['status'],'supported');self.assertTrue(e.verify(a));self.assertEqual({t['input'] for t in a['trace'].values() if t['step']},{'u1r1','u2r1'})
            self.assertFalse(e.w.entities or e.w.events or e.lessons)
            self.assertTrue(verify_transitions(e.w)['valid'])
            e.withdraw(2);self.assertNotEqual(e.ask_meaning(isa('flarn','machine'))['status'],'supported')

    def test_partial_support_without_unrelated_questions(self):
        with Engine() as e:
            e.read('Radiation is heat energy that travels through space. A machine glazzes a door.')
            report=e.assess('Where does radiation travel?')
            a=report['answer'];self.assertEqual(report['state'],'partial');self.assertTrue(report['support_verified']);self.assertFalse(e.verify(a));self.assertFalse(report['clarifications'])
            self.assertTrue(any(v.get('name')=='space' for b in a['bindings'] for v in b.values() if isinstance(v,dict)))
            tampered=copy.deepcopy(a);tampered['complete']=True;self.assertFalse(e.verify_support(tampered))
            e.read('A device is cold.');self.assertFalse(e.verify_support(a))

    def test_question_budget_preserves_unresolved_status(self):
        with Engine() as e:
            e.read('A machine glazzes a door. A device flirps water.')
            r=e.assess('What does a machine do?',question_budget=1)
            self.assertLessEqual(len(r['clarifications']),1);self.assertNotEqual(r['state'],'complete')
            self.assertEqual(e.assess('What does a machine do?',question_budget=0)['clarifications'],[])

    def test_conditional_chain_and_observation_boundary(self):
        with Engine() as e:
            e.read('A narl is a device. If a narl is active, it is hot. If a narl is hot, it is cold.')
            assumption=state('narl','active',True);target=state('narl','cold',True)
            before=snapshot(e);r=e.rehearse([assumption],[target])
            self.assertEqual(r['status'],'conditional_support');p=r['results'][0];self.assertTrue(p['proof_verified']);self.assertEqual(p['assumptions_used'],['hypothesis:1']);self.assertEqual(p['status'],'supported')
            self.assertTrue(p['source_trace']);self.assertEqual(before,snapshot(e))
            self.assertEqual(e.ask_meaning(target)['status'],'unknown')
            e.read('A narl is active.');a=e.ask_meaning(target);self.assertEqual(a['status'],'supported');self.assertTrue(e.verify(a))
            e.withdraw(4);self.assertEqual(e.ask_meaning(target)['status'],'unknown')

    def test_conflict_is_not_support_of_one_side(self):
        with Engine() as e:
            e.read('A narl is a device. A narl is not active.')
            x=state('narl','active',True);r=e.rehearse([x],[x]);self.assertEqual(r['status'],'disputed');self.assertTrue(r['assumptions_disputed']);self.assertEqual(r['results'][0]['status'],'conflict')
            self.assertEqual(e.ask_meaning(x)['status'],'denied')

    def test_assumption_authority_requires_explicit_hypothetical_reasoner(self):
        q=state('water','cold',True);root=Root('test','test','assumed',q,'assumption')
        self.assertEqual(Reasoner([root]).query(q).status,'unknown')
        r=Reasoner([root],hypothetical=True);a=r.query(q);self.assertEqual(a.status,'supported');self.assertTrue(r.verify(a.proof[0]));self.assertFalse(verify(a.proof[0],[root]))

    def test_simulated_quantities_and_atomic_failure(self):
        with Engine() as e:
            e.read('A narl is a container.');before=snapshot(e)
            actions=[transfer('a','b',Number(500,'mL')),transfer('a','b',Number('3/2','L')),transfer('a','b',Number(1,'L'))]
            r=e.simulate_sequence(actions,participants={'a':'narl','b':'container'},initial=[(Ref('a'),'volume',Number(2,'L')),(Ref('b'),'volume',Number(0,'L'))])
            self.assertEqual(r['status'],'incompatible');self.assertEqual(r['completed_steps'],2);self.assertEqual(amounts(r),{('a','volume'):Number(0,'L'),('b','volume'):Number(2,'L')});self.assertIn('nonnegative',r['steps'][-1]['effect_gap']);self.assertEqual(before,snapshot(e));self.assertTrue(r['participants'][0]['kind_evidence'])
            with self.assertRaises(Gap):e.simulate_sequence(actions[:1],participants={'a':'narl','b':'container'},at=0)

    def test_missing_quantities_are_not_zero(self):
        with Engine() as e:
            r=e.simulate_sequence([transfer('a','b',Number(1,'L'))],participants={'a':'container','b':'container'},initial=[(Ref('a'),'volume',Number(2,'L'))]);self.assertEqual(r['status'],'underdetermined');self.assertEqual(r['completed_steps'],0);self.assertNotIn(('b','volume'),amounts(r))

    def test_guard_order_and_unknown_guard(self):
        with Engine() as e:
            d,p=Ref('d'),Ref('p');open_=atom('open',subject=p,object=d);unlock=atom('unlock',subject=p,object=d);kw={'participants':{'d':'door','p':'person'}}
            self.assertEqual(e.simulate_sequence([open_],**kw)['status'],'underdetermined')
            self.assertEqual(e.simulate_sequence([open_],initial=[(d,'locked',True)],**kw)['status'],'incompatible')
            r=e.simulate_sequence([unlock,open_],initial=[(d,'locked',True)],**kw);self.assertEqual(r['status'],'compatible');self.assertEqual(amounts(r),{('d','locked'):False,('d','open'):True})

    def test_possible_effect_invalidates_without_inventing_outcome(self):
        with Engine() as e:
            a,b=Ref('a'),Ref('b');q=atom('heat',subject=a,object=b)
            r=e.simulate_sequence([q],participants={'a':'person','b':'water'},initial=[(b,'cold',True)])
            self.assertEqual(r['status'],'underdetermined');self.assertEqual(r['completed_steps'],0);self.assertNotIn(('b','cold'),amounts(r));self.assertTrue(any(x['dimension']=='cold' for x in r['uncertain_addresses']))

    def test_old_state_does_not_become_prediction_after_unresolved_event(self):
        with Engine(chronological=True) as e:
            e.read('John is a person. Dax is a door. Dax is not locked. John glazzed Dax.')
            p=next(r for r,x in e.w.entities.items() if x.label=='john')
            d=next(r for r,x in e.w.entities.items() if x.label=='dax')
            q=atom('open',subject=p,object=d)
            r=e.simulate_sequence([q]);self.assertEqual(r['status'],'underdetermined');self.assertEqual(r['steps'][0]['guards'][0]['status'],'unknown')
            e.read('Dax is not locked.');r=e.simulate_sequence([q]);self.assertEqual(r['status'],'compatible')

    def test_containment_cycle(self):
        with Engine() as e:
            a,b,p=Ref('a'),Ref('b'),Ref('p');q=atom('place',subject=p,object=b,destination=a)
            r=e.simulate_sequence([q],participants={'a':'container','b':'container','p':'person'},initial=[(a,'location',b)])
            self.assertEqual(r['status'],'incompatible');self.assertEqual(amounts(r),{('a','location'):b});self.assertEqual(r['steps'][0]['effect_gap'],'containment_cycle')
            with self.assertRaises(Gap):e.simulate_sequence([q],participants={'a':'container','b':'container','p':'person'},initial=[(a,'location',b),(b,'location',a)])

if __name__=='__main__':unittest.main()
