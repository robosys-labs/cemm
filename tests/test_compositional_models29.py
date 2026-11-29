"""Source-grounded taxonomy, owned modifiers and provisional reuse."""
import unittest
from cemm_grounded import Engine, Ref, Number, Gap, Form, atom
from cemm_grounded.relational import classify
from test_relational_models27 import snapshot, values
K=lambda n:Ref(n,'kind')
R=Ref
BASE='A narl is a container. A velt is a container. A narl uses electricity to transfer 500 mL to a velt.'
DOE='Heat pumps move heat from one place to another using electricity. Air conditioners and refrigerators are two common examples of heat pumps.'
def isa(a,b):return atom('isa',subject=K(a),kind=K(b))
def use(a,b):return atom('use',subject=K(a),object=K(b))
class CompositionalModels(unittest.TestCase):
    def test_external_enumeration(self):
        with Engine() as e:
            e.read(DOE);self.assertFalse(e.w.entities or e.w.events or e.w.gaps)
            for a in ('air conditioner','refrigerator'):
                self.assertTrue(e.ask_meaning(isa(a,'heat pump'))['proof_verified'])
                self.assertNotEqual(e.ask_meaning(isa('heat pump',a))['status'],'supported')
                m=e.functional_models(a)[0];self.assertEqual(m['applicability'],'hypothesis');self.assertTrue(m['inheritance']['classification_proof'])
    def test_count_and_alternatives_do_not_assert_members(self):
        for text in ('Machines and devices are three examples of artifacts.', 'Machines or devices are examples of artifacts.', 'Alice is an example of a person.', 'James and Bob are examples of people.'):
            with self.subTest(text=text),Engine() as e:
                e.read(text);self.assertTrue(e.w.gaps);self.assertFalse(e.w.entities or e.w.events or e.w.assertions)
    def test_owned_resource_modifier(self):
        with Engine() as e:
            e.read('A narl is an electric machine.')
            self.assertFalse(e.w.gaps or e.w.entities or e.w.events)
            self.assertTrue(e.ask_meaning(isa('narl','machine'))['proof_verified'])
            self.assertTrue(e.ask_meaning(use('narl','electricity'))['proof_verified'])
            self.assertNotEqual(e.ask_meaning(use('machine','electricity'))['status'],'supported')
    def test_no_rebinding_unsupported_or_wrong_bearer(self):
        with Engine() as e:
            for body in (use('person','electricity'),use('machine','unknowndatum'),atom('use',subject=K('machine'))):
                operand=atom('restricted',subject=K('machine'),content=body)
                with self.assertRaises(Gap):classify(e.w,K('narl'),operand)
    def test_inherited_rehearsal_is_explicit_and_conservative(self):
        with Engine() as e:
            e.read(BASE+' A glorp is a narl.');before=snapshot(e)
            m=e.functional_models('glorp')[0];direct=e.functional_models('narl')[0]
            self.assertEqual(m['applicability'],'hypothesis');self.assertNotEqual(m['id'],direct['id']);self.assertTrue(m['source_proof'] and m['inheritance']['classification_proof'])
            self.assertEqual(m['role_domains']['source']['domain'],{'type':'Ref','name':'glorp','sort':'kind'})
            kw=dict(participants={'a':'glorp','b':'velt'},bindings={'source':'a','destination':'b'},initial=[(R('a'),'volume',Number(2,'L')),(R('b'),'volume',Number(0,'L'))],assume_execution=True)
            r=e.rehearse_function('glorp',m['id'],**kw);self.assertEqual(r['status'],'underdetermined');self.assertEqual(r['questions'][0]['reason'],'inherited_function_applicability_unconfirmed')
            r=e.rehearse_function('glorp',m['id'],assume_applicability=True,**kw);self.assertEqual(r['status'],'compatible');self.assertTrue(r['applicability_assumed']);self.assertEqual(values(r['simulation']),{('a','volume'):Number('3/2','L'),('b','volume'):Number('1/2','L')});self.assertEqual(before,snapshot(e))
    def test_recursive_taxonomy_reuse_and_withdrawal(self):
        with Engine() as e:
            e.read(BASE+' A glorp is a narl. A zerp is a glorp.')
            m=e.functional_models('zerp')[0];self.assertTrue(m['inheritance']['classification_proof']);self.assertFalse(e.functional_models('zerp',at=3))
            e.withdraw(4);self.assertFalse(e.functional_models('zerp'));self.assertFalse(e.functional_models('glorp'));self.assertTrue(e.functional_models('narl'))
            with self.assertRaises(Gap):e.rehearse_function('zerp',m['id'],participants={},bindings={},assume_execution=True,assume_applicability=True)
    def test_unrelated_category_not_a_model(self):
        with Engine() as e:
            e.read(BASE+' A glorp is a container.');self.assertFalse(e.functional_models('glorp'))
    def test_scoped_roles_keep_independent_identity(self):
        with Engine() as e:
            e.read(DOE);m=e.functional_models('refrigerator')[0]
            self.assertEqual(m['role_domains']['subject']['domain'],{'type':'Ref','name':'refrigerator','sort':'kind'})
            for role in ('origin','destination'):
                self.assertEqual(m['role_domains'][role]['domain'],{'type':'Ref','name':'place','sort':'kind'})
            self.assertNotEqual(m['role_domains']['origin']['variable'],m['role_domains']['destination']['variable'])
