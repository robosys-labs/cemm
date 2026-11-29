"""Descriptive and observed temporal relationships: source proof and reuse."""
import unittest
from cemm_grounded import Engine, Ref, Number, atom, Gap
from cemm_grounded.model import decode
from test_observation_models32 import episode, model, values, snapshot
K=lambda n:Ref(n,'kind')

def rate(delta=Number(1,'L'), duration=Number(2,'s')):
    return atom('rate_change',property=atom('property_of',property=K('volume'),subject=K('container')),delta=delta,duration=duration)

def timed(a,b,x,y,z,w,seconds):
    return episode(a,b,x,y,z,w).replace(f'{a} zorked {b}.',f'{a} zorked {b} for {seconds} seconds.')
A=timed('Alpha','Beta','2 L','0 L','1 L','1 L',2)
B=timed('Gamma','Delta','5 L','1 L','3 L','3 L',4)

def simulate(e,p,a=10,b=1,duration=Number(6,'s')):
    roles={'surface':'zorked','subject':Ref('a'),'object':Ref('b')}
    if duration is not None:roles['duration']=duration
    return e.simulate_sequence([atom('unresolved_action',**roles)],participants={'a':'container','b':'container'},initial=[(Ref('a'),'volume',Number(a,'L')),(Ref('b'),'volume',Number(b,'L'))],observed_model=p['id'])

class TemporalProse(unittest.TestCase):
    def test_prose_rate_source_and_rehearsal(self):
        with Engine() as e:
            e.read('The volume of a container increases by 1 L every 2 seconds.')
            q=rate();self.assertTrue(e.verify(e.ask_meaning(q)))
            self.assertFalse(e.ask_meaning(rate(Number(2,'L')))['proof_verified'])
            before=snapshot(e);r=e.rehearse_rate(q,initial=Number(4,'L'),elapsed=Number(6,'s'))
            self.assertEqual(decode(r['final']),Number(7,'L'));self.assertFalse(r['committed']);self.assertEqual(before,snapshot(e))
            with self.assertRaises(Gap):e.rehearse_rate(q,initial=Number(4,'L'),elapsed=Number(3,'s'))
            e.withdraw(1)
            with self.assertRaises(Gap):e.rehearse_rate(q,initial=Number(4,'L'),elapsed=Number(6,'s'))
    def test_rate_dimension_rejection(self):
        with Engine() as e:
            e.read('The volume of a container increases by 1 kg every 2 seconds.')
            self.assertFalse(e.ask_meaning(rate(Number(1,'kg')))['proof_verified'])
    def test_induce_and_compose_timed_effects(self):
        with Engine(chronological=True) as e:
            e.read(A);self.assertFalse(model(e)['rehearsal_ready']);e.read(B)
            p=model(e);self.assertTrue(p['rehearsal_ready']);self.assertEqual(p['temporal'],'explicit_duration')
            self.assertEqual({(x['role'],x['op'],x['value']) for x in decode(p['effects'])},{('subject','rate',Number('-1/2','L/s')),('object','rate',Number('1/2','L/s'))})
            before=snapshot(e);r=simulate(e,p)
            self.assertEqual(values(r),{('a','volume'):Number(7,'L'),('b','volume'):Number(4,'L')});self.assertEqual(r['status'],'underdetermined');self.assertEqual(before,snapshot(e))
            r=simulate(e,p,a=1);self.assertEqual(r['status'],'incompatible');self.assertEqual(values(r),{('a','volume'):Number(1,'L'),('b','volume'):Number(1,'L')})
            with self.assertRaises(Gap):simulate(e,p,duration=None)
            e.withdraw(12);self.assertFalse(model(e)['rehearsal_ready'])
    def test_duration_and_state_need_discriminating_evidence(self):
        with Engine(chronological=True) as e:
            e.read(A+' '+timed('Gamma','Delta','2 L','0 L','1 L','1 L',2));p=model(e)
            self.assertFalse(p['rehearsal_ready']);self.assertIn('elapsed time',p['question'])
            e.read(B.replace('Gamma','Epsilon').replace('Delta','Theta'));self.assertTrue(model(e)['rehearsal_ready'])
