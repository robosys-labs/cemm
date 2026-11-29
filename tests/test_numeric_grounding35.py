"""Recursive numeric relationships, late grounding, scope, and exact reuse."""
import unittest,tempfile
from pathlib import Path
from cemm_grounded import Engine,Ref,Number,Form,atom,Gap
from cemm_grounded.model import decode
from cemm_grounded.computation import evaluate
from cemm_grounded.quantities import calculate
from cemm_grounded.situations import qualified
from test_observation_models32 import snapshot
K=lambda n:Ref(n,'kind')
P=lambda p,s:atom('property_of',property=K(p),subject=s)
Pow=lambda p,n:atom('compute:pow',left=p,right=Number(n))
Rel=lambda l,r:atom('proportional',left=l,right=r)
Change=lambda p,s,d:atom('property_change',property=P(p,s),direction=Ref(d,'change'))

class NumericGrounding(unittest.TestCase):
    def test_recursive_powers_and_units(self):
        self.assertEqual(calculate('pow',Number(2,'km'),Number(3)),Number(8000000000,'m^3'))
        self.assertEqual(calculate('pow',Number(4,'m^2'),Number(3)),Number(64,'m^6'))
        self.assertEqual(calculate('div',Number(8,'m^3'),Number(2,'m^3')),Number(4))
        for exponent in (Number(-1),Number('1/2'),Number(9),Number(2,'m')):
            with self.assertRaises(ValueError):calculate('pow',Number(2,'m'),exponent)
        with self.assertRaises(ValueError):calculate('pow',Number(2,'badunit'),Number(2))
    def test_acquire_reuse_nested_ownership(self):
        period=P('orbital period',K('planet'))
        axis=P('semi-major axis',atom('possessed',subject=K('orbit'),owner=K('planet')))
        q=Rel(Pow(period,2),Pow(axis,3));foil=Rel(Pow(period,3),Pow(axis,2))
        with Engine() as e:
            self.assertFalse(e.ask_meaning(q)['proof_verified'])
            e.read('The square of the orbital period of a planet is directly proportional to the cube of the semi-major axis of its orbit.')
            self.assertTrue(e.verify(e.ask_meaning(q)));self.assertFalse(e.ask_meaning(foil)['proof_verified'])
            ref={period:Number(1,'day'),axis:Number(1,'km')}
            before=snapshot(e)
            r=e.rehearse_proportion(q,reference=ref,scenario={period:Number(8,'day'),axis:Number(4000,'m')})
            self.assertEqual(r['status'],'compatible');self.assertEqual(decode(r['left_scale']),Number(64));self.assertEqual(decode(r['right_scale']),Number(64))
            bad=e.rehearse_proportion(q,reference=ref,scenario={period:Number(7,'day'),axis:Number(4,'km')})
            self.assertEqual(bad['status'],'discrepancy');self.assertTrue(bad['question']);self.assertEqual(before,snapshot(e))
            with self.assertRaises(Gap):e.rehearse_proportion(q,reference=ref,scenario={period:Number(8,'m'),axis:Number(4,'km')})
            with self.assertRaises(Gap):e.rehearse_proportion(q,reference=ref,scenario={period:Number(8,'day')})
            wrong=P('semi-major axis',atom('possessed',subject=K('orbit'),owner=K('earth')))
            self.assertFalse(e.ask_meaning(Rel(Pow(period,2),Pow(wrong,3)))['proof_verified'])
            self.assertFalse(e.w.events or e.w.entities)
            e.withdraw(1)
            with self.assertRaises(Gap):e.rehearse_proportion(q,reference=ref,scenario=ref)
    def test_unknown_property_late_grounding_and_replay(self):
        z=P('zindle',K('container'));speed=P('speed',K('vehicle'));q=Rel(z,Pow(speed,2))
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'world.db'
            with Engine(db) as e:
                e.read('The zindle of a container is directly proportional to the square of the speed of a vehicle.')
                self.assertNotIn('zindle',e.w.seed['kinds']);self.assertEqual(e.grounding_report()['sources'][0]['status'],'partial')
                self.assertFalse(e.ask_meaning(q)['proof_verified'])
                e.read('Zindle is a length.')
                self.assertTrue(e.verify(e.ask_meaning(q)));self.assertEqual(e.grounding_report()['sources'][0]['status'],'grounded')
                self.assertFalse(e.ask_meaning(q,at=1)['proof_verified'])
                ref={z:Number(5,'m'),speed:Number(1,'m/s')};case={z:Number(20,'m'),speed:Number(2,'m/s')}
                r=e.rehearse_proportion(q,reference=ref,scenario=case);self.assertEqual(r['status'],'compatible')
                self.assertFalse(e.w.events or e.w.entities or e.lessons)
            with Engine(db) as e:
                self.assertEqual(e.rehearse_proportion(q,reference=ref,scenario=case),r)
                e.withdraw(2);self.assertFalse(e.ask_meaning(q)['proof_verified'])
                self.assertEqual(e.grounding_report()['sources'][0]['status'],'partial')
    def test_temporal_progression_not_causal_or_numeric(self):
        phase=atom('physical_form',subject=K('water'),form=Ref('gas','phase'))
        air=atom('possessed',subject=K('air'),owner=K('atmosphere'))
        cooling=Change('temperature',air,'decrease');rise=Form('ongoing',(Change('elevation',phase,'increase'),))
        q=Form('generic',(Form('while',(qualified(cooling),qualified(rise))),))
        with Engine() as e:
            e.read('Warm water vapor rises up through Earth’s atmosphere. As the water vapor rises higher and higher, the atmosphere’s air cools down.')
            self.assertTrue(e.verify(e.ask_meaning(q)))
            self.assertFalse(e.ask_meaning(Form('because',(qualified(cooling),qualified(rise))))['proof_verified'])
            self.assertFalse(e.w.events or e.w.history or e.w.entities)
    def test_scope_and_invalid_ownership(self):
        q=Rel(P('length',K('container')),Pow(P('speed',K('vehicle')),2))
        for text in ('The length of a container is not proportional to the square of the speed of a vehicle.',
                     'If a door is open, the length of a container is proportional to the square of the speed of a vehicle.',
                     'The length of its container is proportional to the square of the speed of a vehicle.'):
            with Engine() as e:
                e.read(text);self.assertFalse(e.ask_meaning(q)['proof_verified'],text)
    def test_nested_power_transfer(self):
        q=Rel(Pow(Pow(P('length',K('container')),2),3),P('volume',K('container')))
        with Engine() as e:
            e.read('The cube of the square of the length of a container is proportional to the volume of a container.')
            self.assertTrue(e.verify(e.ask_meaning(q)))
            self.assertEqual(evaluate(dict(q.roles)['left'],{P('length',K('container')):Number(2,'m')}),Number(64,'m^6'))

if __name__=='__main__':unittest.main()
