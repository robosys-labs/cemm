"""Observation acquisition, mathematical uncertainty and hypothesis boundaries."""
import copy, tempfile, unittest
from pathlib import Path
from cemm_grounded import Engine, Ref, Number, atom, Gap, verify_transitions
from cemm_grounded.model import decode, encode
R=Ref

def episode(a,b,x,y,z,w,surface='zorked'):
    return (f'{a} is a container. {b} is a container. '
            f'{a} has a volume of {x}. {b} has a volume of {y}. '
            f'{a} {surface} {b}. {a} has a volume of {z}. {b} has a volume of {w}.')
A=episode('Alpha','Beta','2 L','0 L','1500 mL','500 mL')
B=episode('Gamma','Delta','3 L','1 L','2500 mL','1500 mL')

def model(e,surface='zorked'):
    return next(p for p in e.action_models(surface) if p.get('mode')=='observational_hypothesis')

def simulate(e,p,a=4,b=1,initial=True):
    return e.simulate_sequence([atom('unresolved_action',surface=p['surface'],subject=R('a'),object=R('b'))],
        participants={k:decode(p['roles'])[role].name for k,role in [('a','subject'),('b','object')]},
        initial=[(R('a'),'volume',Number(a,'L')),(R('b'),'volume',Number(b,'L'))] if initial else [],observed_model=p['id'])

def values(r):return {(decode(s['subject']).name,s['dimension']):decode(s['value']) for s in r['state']}

def snapshot(e):return copy.deepcopy((e.seq,e.w.claims,e.w.history,e.w.entities,e.w.gaps,e.w.events,e.lessons))

class ObservationModels(unittest.TestCase):
    def test_owned_measurements_and_dimensions(self):
        with Engine(chronological=True) as e:
            e.read('Alpha is a container. Alpha has a volume of 500 mL. Alpha has a mass of 2 kg.')
            ref=next(iter(e.w.entities));self.assertEqual(e.w.values(ref,'volume')[0][0],Number('1/2','L'))
            self.assertEqual(e.w.values(ref,'mass')[0][0],Number(2,'kg'))
            e.read('Alpha has a volume of 2 kg. Alpha has 2 L.')
            self.assertEqual(len(e.w.gaps),2);self.assertFalse(any(n.predicate=='count' for n,_ in e.w.claims.values() if hasattr(n,'predicate')))
            self.assertTrue(verify_transitions(e.w)['valid'])
    def test_induction_rehearsal_without_alias_or_occurrence(self):
        with Engine(chronological=True) as e:
            e.read(A);self.assertFalse(model(e)['rehearsal_ready']);e.read(B)
            p=model(e);self.assertTrue(p['rehearsal_ready']);self.assertEqual(p['paired_samples'],2)
            self.assertEqual({(x['role'],x['op'],x['value']) for x in decode(p['effects'])},{('subject','add',Number('-1/2','L')),('object','add',Number('1/2','L'))})
            before=snapshot(e);r=simulate(e,p);self.assertEqual(values(r),{('a','volume'):Number('7/2','L'),('b','volume'):Number('3/2','L')})
            self.assertEqual(r['status'],'underdetermined');self.assertEqual(r['completed_steps'],0);self.assertEqual(before,snapshot(e));self.assertFalse(e.w.events or e.lessons);self.assertNotIn('zorked',e.w.forms)
            self.assertFalse(model(e)['lexically_resolved'])
    def test_missing_quantity_and_atomic_negative_rejection(self):
        with Engine(chronological=True) as e:
            e.read(A+' '+B);p=model(e)
            r=simulate(e,p,initial=False);self.assertEqual(r['steps'][0]['effect_gap'],'unresolved_observational_input');self.assertEqual(values(r),{})
            r=simulate(e,p,a=0,b=1);self.assertEqual(r['status'],'incompatible');self.assertEqual(values(r),{('a','volume'):Number(0,'L'),('b','volume'):Number(1,'L')})
    def test_competing_models_need_a_discriminating_example(self):
        with Engine(chronological=True) as e:
            e.read(episode('Alpha','Beta','2 L','0 L','1 L','1 L')+' '+episode('Gamma','Delta','2 L','0 L','1 L','1 L'))
            p=model(e);self.assertFalse(p['rehearsal_ready']);self.assertGreater(len(p['outcomes'][0]['alternatives']),1)
            with self.assertRaises(Gap):simulate(e,p)
            q=next(q for q in e.clarifications() if q.get('action_model'));self.assertIn('starting value',q['question'])
            e.respond(q,{'evidence':episode('Epsilon','Theta','4 L','2 L','3 L','3 L')})
            self.assertTrue(model(e)['rehearsal_ready'])
    def test_inconsistent_observations_block_model(self):
        with Engine(chronological=True) as e:
            e.read(A+' '+B+' '+episode('Epsilon','Theta','4 L','2 L','1 L','5 L'))
            p=model(e);self.assertFalse(p['rehearsal_ready']);self.assertTrue(any(not x['alternatives'] for x in p['outcomes']))
    def test_ambiguous_state_block_is_not_dropped(self):
        with Engine(chronological=True) as e:
            e.read(A+' '+B+' '+episode('Epsilon','Theta','4 L','2 L','3500 mL','2500 mL')+' Epsilon has a volume of 1 L. Theta has a volume of 9 L.')
            p=model(e);self.assertFalse(p['rehearsal_ready']);self.assertTrue(any(s['ambiguous_window'] for s in p['observations']))
    def test_scope_and_intervening_event_exclusion(self):
        for action in ('Alpha may zork Beta.','Alpha did not zork Beta.','Alpha will zork Beta.'):
            with self.subTest(action=action),Engine(chronological=True) as e:
                e.read(A.replace('Alpha zorked Beta.',action));self.assertEqual(e.action_models('zork'),[])
        with Engine(chronological=True) as e:
            e.read(A.replace('Alpha has a volume of 1500 mL.','A person opens a door. Alpha has a volume of 1500 mL.'))
            self.assertFalse(e.action_models('zorked'))
    def test_historical_replay_and_withdrawal(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'episode.db'
            with Engine(db,chronological=True) as e:
                e.read(A+' '+B);p=model(e);self.assertFalse(e.action_models('zorked',at=7)[0]['rehearsal_ready'])
            with Engine(db) as e:
                self.assertEqual(model(e)['id'],p['id']);e.withdraw(12)
                self.assertFalse(model(e)['rehearsal_ready'])
                with self.assertRaises(Gap):simulate(e,p)
    def test_tampered_action_receipt_is_rejected(self):
        with Engine(chronological=True) as e:
            e.read(A+' '+B);g=e.w.gaps[0];m=decode(g['detail']['meaning']);r=dict(m.roles);r['subject'],r['object']=r['object'],r['subject'];g['detail']['meaning']=encode(atom('unresolved_action',**r))
            self.assertFalse(verify_transitions(e.w)['valid']);self.assertRaises(Gap,e.action_models,'zorked')

if __name__=='__main__':unittest.main()
