"""Acquisition before definition, source-supported rehearsal and discrepancy."""
import unittest,tempfile
from pathlib import Path
from cemm_grounded import Engine,Ref,atom,Gap
from cemm_grounded.model import decode
from test_observation_models32 import snapshot
K=lambda n:Ref(n,'kind')
P=lambda n:Ref(n,'phase')

def rehearse(e,label='condensation',initial='gas',observed=None,**kwargs):
    return e.rehearse_process(label,participant=K('water'),initial=P(initial) if initial else None,observed=P(observed) if observed else None,**kwargs)

class ProcessRehearsal(unittest.TestCase):
    def test_convergence_within_session(self):
        with Engine() as e:
            self.assertNotIn('condensation',e.w.seed['kinds'])
            e.read('Condensation causes clouds to form.')
            q=atom('cause',subject=K('condensation'),effect=atom('form',subject=K('cloud')))
            self.assertTrue(e.verify(e.ask_meaning(q)))
            self.assertEqual(rehearse(e)['questions'][0]['reason'],'definition_missing')
            e.read('Condensation is the process of water vapor turning back into liquid water.')
            before=snapshot(e);r=rehearse(e)
            self.assertEqual(r['status'],'compatible');self.assertEqual(decode(r['final']),P('liquid'))
            self.assertEqual(len(r['models']),1);self.assertTrue(r['models'][0]['verified'])
            self.assertTrue(e.verify(e.ask_meaning(decode(r['models'][0]['definition']))))
            self.assertFalse(r['committed'] or r['actual_occurrence'] or r['causal_law'])
            self.assertTrue(e.verify(e.ask_meaning(q)));self.assertEqual(before,snapshot(e))
            self.assertEqual(rehearse(e,at=1)['questions'][0]['reason'],'definition_missing')
            self.assertFalse(e.w.entities or e.w.events or e.lessons)
            e.withdraw(2);self.assertIsNone(rehearse(e)['final'])
    def test_unseeded_name_and_prediction_discrepancy(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'a.db'
            with Engine(db) as e:
                e.read('Zelation is the process of water vapor turning back into liquid water.')
                self.assertNotIn('zelation',e.w.seed['kinds'])
                r=rehearse(e,'zelation',observed='solid');self.assertEqual(r['status'],'discrepancy')
                q=r['questions'][0];self.assertEqual(q['reason'],'prediction_discrepancy')
                self.assertEqual(decode(q['predicted']),P('liquid'));self.assertEqual(decode(q['observed']),P('solid'))
                self.assertEqual(rehearse(e,'zelation','solid')['questions'][0]['reason'],'initial_state_mismatch')
                self.assertEqual(rehearse(e,'zelation',None)['questions'][0]['reason'],'initial_state_missing')
                self.assertIsNone(e.rehearse_process('zelation',participant=K('air'),initial=P('gas'))['final'])
                with self.assertRaises(Gap):rehearse(e,'zelation','bogus')
            with Engine(db) as e:self.assertEqual(rehearse(e,'zelation',observed='solid'),r)
    def test_competing_descriptions_do_not_select_an_outcome(self):
        with Engine() as e:
            e.read('Zelation is the process of water vapor turning back into liquid water. Zelation is the process of water vapor turning into solid water.')
            r=rehearse(e,'zelation');self.assertEqual(len(r['models']),2)
            self.assertIsNone(r['final']);self.assertEqual(r['questions'][0]['reason'],'competing_outcomes')

if __name__=='__main__':unittest.main()
