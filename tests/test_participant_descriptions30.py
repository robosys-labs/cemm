"""Native participant descriptions must remain owned, revisable and source-backed."""
import unittest
from cemm_grounded import Engine,Ref,Var,Form,atom
from cemm_grounded.relational import description_report
from test_relational_models27 import snapshot
K=lambda n:Ref(n,'kind')
def owned(b,c,role):return atom('participant_description',subject=K(b),content=c,role=Ref(role,'role'))
def origin(b,s):return atom('originate',subject=K(b),source=K(s))
def fragment(b):return atom('described_part',content=b,context=Var('ctx','meaning'))
def motion(b):return atom('motion',subject=b,route=K('space'))
def located(b,s):return atom('located',subject=K(b),location=K(s),relation=Ref('in','spatial'))
class ParticipantDescriptions(unittest.TestCase):
    def convergence(self,text,definition,q,foil):
        with Engine() as e:
            e.read(text);self.assertFalse(e.ask_meaning(q)['proof_verified']);self.assertEqual(e.simulate_interaction(q)['status'],'underdetermined')
            e.read(definition);a=e.ask_meaning(q);self.assertTrue(e.verify(a));self.assertEqual({t['input'] for t in a['trace'].values() if t['rule'] in ('source_meaning','retained_meaning')},{'u1r1','u2r1'})
            before=snapshot(e);self.assertEqual(e.simulate_interaction(q)['status'],'compatible');self.assertEqual(before,snapshot(e));self.assertFalse(e.ask_meaning(foil)['proof_verified']);self.assertFalse(e.w.entities or e.w.events)
            e.withdraw(2);self.assertFalse(e.ask_meaning(q)['proof_verified'])
    def test_origin_recovery(self):
        relation=origin('water','narl');self.convergence('Water from a narl travels through space.','A narl is a river.',motion(owned('water',relation,'subject')),relation)
    def test_passive_recovery(self):
        relation=atom('produce',subject=K('narl'),object=K('heat'));self.convergence('Heat produced by a narl travels through space.','A narl is a device.',motion(owned('heat',relation,'object')),relation)
    def test_location_recovery(self):
        b=located('battery','narl');q=atom('acquire_state',subject=b,condition=atom('state',subject=b,dimension='hot',value=True));self.convergence('A battery in a narl becomes hot.','A narl is a vehicle.',q,atom('state',subject=K('battery'),dimension='hot',value=True))
    def test_partial_source_origin(self):
        relation=origin('electricity','narls');q=fragment(owned('electricity',relation,'subject'))
        with Engine() as e:
            e.read('The electricity from the narls zorks a battery in the vesh.');self.assertFalse(e.ask_meaning(q)['proof_verified']);e.read('Narls are devices.');e.read('A vesh is a vehicle.')
            a=e.ask_meaning(q);self.assertTrue(e.verify_support(a));self.assertFalse(e.verify(a));self.assertFalse(e.ask_meaning(relation)['proof_verified']);self.assertFalse(e.ask_meaning(fragment(located('battery','vesh')))['proof_verified']);self.assertFalse(e.w.entities or e.w.events);self.assertTrue(any(g['reason']=='unknown_action:zorks' for g in e.w.gaps))
            e.withdraw(2);self.assertFalse(e.ask_meaning(q)['proof_verified'])
    def test_passive_unknown_main_action(self):
        relation=atom('create',subject=K('velns'),object=K('nerth'));q=fragment(owned('nerth',relation,'object'))
        with Engine() as e:
            e.read('Nerth created by the velns is zorked by the fen control unit (FCU).');e.read('Nerth is energy.');e.read('Velns are devices.');a=e.ask_meaning(q);self.assertTrue(e.verify_support(a));self.assertFalse(e.verify(a));self.assertFalse(e.ask_meaning(relation)['proof_verified']);self.assertFalse(e.w.entities or e.w.events);e.withdraw(3);self.assertFalse(e.ask_meaning(q)['proof_verified'])
    def test_ambiguous_location_not_asserted(self):
        with Engine() as e:
            e.read('A person uses a device in a room.');self.assertFalse(e.w.entities or e.w.events or e.w.assertions);self.assertTrue(any('spatial_attachment_ambiguous' in str(g) for g in e.w.gaps));self.assertFalse(e.ask_meaning(fragment(located('device','room')))['proof_verified'])
    def test_no_universal_projection_under_negation(self):
        relation=origin('water','river');b=owned('water',relation,'subject')
        with Engine() as e:
            e.read('Water from a river does not travel through space.');self.assertFalse(e.ask_meaning(fragment(b))['proof_verified']);self.assertFalse(e.ask_meaning(relation)['proof_verified']);self.assertEqual(e.ask_meaning(motion(b))['status'],'denied')
    def test_wrong_role_binding(self):
        with Engine() as e:
            b=owned('heat',origin('water','river'),'subject');self.assertIs(description_report(e.w,b,e.w.step)[0],False)
