"""Source descriptions, quantified roles, and explicit hypothetical execution."""
import unittest
from cemm_grounded import Engine,Ref,Var,Form,Number,Gap,atom
from cemm_grounded.model import decode
from test_relational_models27 import snapshot,values
R=Ref;K=lambda s:R(s,'kind')
DOE='Heat pumps move heat from one place to another using electricity.'
BASE='A narl is a container. A velt is a container. '
PURPOSE=BASE+'A narl uses electricity to transfer 500 mL to a velt.'
METHOD=BASE+'A narl transfers 500 mL to a velt by using electricity.'
class FunctionalModels(unittest.TestCase):
    def test_external_description_and_queries(self):
        with Engine() as e:
            e.read(DOE);self.assertFalse(e.w.gaps or e.w.entities or e.w.events)
            x,y=Var('x','entity'),Var('y','entity')
            q=lambda obj:Form('exists',(Form('exists',(atom('transfer',subject=K('heat pump'),object=K(obj),origin=x,destination=y),),y,K('place')),),x,K('place'))
            self.assertTrue(e.ask_meaning(q('heat'))['proof_verified']);self.assertNotEqual(e.ask_meaning(q('water'))['status'],'supported')
            for text in ('What do heat pumps use?','What do heat pumps transfer?','How do heat pumps transfer heat?'):
                self.assertTrue(e.ask(text)['proof_verified'],text)
            for text in ('Where do heat pumps transfer heat?','What did heat pumps transfer?'):
                self.assertEqual(e.ask(text)['status'],'unknown',text)
    def test_distinct_scoped_roles(self):
        with Engine() as e:
            e.read(DOE);m=e.functional_models('heat pump')[0];self.assertTrue(m['grounded']);self.assertNotEqual(m['role_domains']['origin']['variable'],m['role_domains']['destination']['variable'])
            args=dict(participants={'p':'heat pump','a':'place','b':'place'},assume_execution=True)
            r=e.rehearse_function('heat pump',m['id'],bindings={'subject':'p','origin':'a'},**args)
            self.assertIn('destination',[q.get('role') for q in r['questions']]);self.assertEqual(r['status'],'underdetermined')
            r=e.rehearse_function('heat pump',m['id'],bindings={'subject':'p','origin':'a','destination':'a'},**args);self.assertEqual(r['status'],'incompatible')
            r=e.rehearse_function('heat pump',m['id'],bindings={'subject':'p','origin':'a','destination':'b'},**args);self.assertEqual(r['status'],'underdetermined');self.assertFalse(e.w.entities or e.w.events)
    def test_purpose_and_method_simulation(self):
        for text,mode in ((PURPOSE,'purpose'),(METHOD,'means')):
            with self.subTest(mode=mode),Engine() as e:
                e.read(text);m=e.functional_models('narl')[0];self.assertEqual(m['mode'],mode);self.assertTrue(m['source_proof']);before=snapshot(e)
                args=dict(participants={'a':'narl','b':'velt'},bindings={'source':'a','destination':'b'},initial=[(R('a'),'volume',Number(2,'L')),(R('b'),'volume',Number(0,'L'))])
                r=e.rehearse_function('narl',m['id'],**args);self.assertEqual(r['status'],'underdetermined');self.assertNotIn('simulation',r)
                r=e.rehearse_function('narl',m['id'],assume_execution=True,**args);self.assertEqual(r['status'],'compatible');self.assertEqual(r['resource_availability'],'not_evaluated');self.assertFalse(r['committed'] or r['actual_occurrence']);self.assertEqual(values(r['simulation']),{('a','volume'):Number('3/2','L'),('b','volume'):Number('1/2','L')});self.assertEqual(before,snapshot(e))
                args['initial']=[(R('a'),'volume',Number(0,'L')),(R('b'),'volume',Number(0,'L'))];self.assertEqual(e.rehearse_function('narl',m['id'],assume_execution=True,**args)['status'],'incompatible')
                args['participants']={'a':'velt','b':'narl'}
                with self.assertRaises(Gap):e.rehearse_function('narl',m['id'],assume_execution=True,**args)
    def test_ambiguous_attachment(self):
        with Engine() as e:
            e.read(BASE+'A narl transfers 500 mL to a velt using electricity.')
            self.assertFalse(e.functional_models('narl'));self.assertEqual(e.w.gaps[0]['reason'],'instrumental_attachment_ambiguous');q=e.clarifications()[0];self.assertEqual(len(q['alternatives']),2);self.assertIn('Which participant',q['question'])
    def test_resource_grounding_from_later_prose_and_withdrawal(self):
        with Engine() as e:
            e.read('A narl is a device. A narl moves heat from one place to another using blorf.');m=e.functional_models('narl')[0];self.assertFalse(m['grounded'])
            r=e.rehearse_function('narl',m['id'],participants={},bindings={},assume_execution=True);self.assertEqual(r['questions'][0]['reason'],'unknown_function_resource')
            e.read('Blorf is energy.');self.assertTrue(e.functional_models('narl')[0]['grounded']);self.assertFalse(e.functional_models('narl',at=2)[0]['grounded'])
            e.withdraw(3);self.assertFalse(e.functional_models('narl')[0]['grounded']);e.withdraw(2);self.assertFalse(e.functional_models('narl'))
            with self.assertRaises(Gap):e.rehearse_function('narl',m['id'],participants={},bindings={},assume_execution=True)
    def test_nonasserting_descriptions_not_executable(self):
        for text in ('A narl does not use electricity to transfer 500 mL to a velt.','A narl may use electricity to transfer 500 mL to a velt.'):
            with self.subTest(text=text),Engine() as e:
                e.read(BASE+text);self.assertFalse(e.functional_models('narl'));self.assertFalse(e.w.entities or e.w.events)
