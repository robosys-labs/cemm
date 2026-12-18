import unittest
from engine import Machine
from questions import ask

class DependentRole(unittest.TestCase):
    q='Which theatre director currently works for the theatre company founded in 1948?'
    def setUp(self):
        self.m=Machine()
        self.t='Crane is a theatre company. It was founded in 1948.'
        self.u='Emi Vale is a theatre director who currently works for Crane.'
    def read(self):
        state=self.m.dump()
        a=ask(self.m,self.q,0,audit=True)
        self.assertEqual(state,self.m.dump())
        self.assertFalse(self.m.view(0).history)
        return a
    def test_qualified(self):
        self.m.retain(self.t+'\n\n'+self.u)
        a=self.read()
        self.assertEqual(a.a,'Emi Vale')
        self.assertEqual(a.details['operation'],'typed relation')
        c=a.details['candidates'][0]
        self.assertEqual(set(c['support']),{1,2,3})
        self.assertIn('It',str(c['inputs']))
        self.assertIn('Crane',str(c['inputs']))
        self.assertIn('assum',c['assumption'])
        self.m.withdraw(2,'document')
        self.assertNotEqual(self.read().status,'guess')
        self.assertEqual(ask(self.m,self.q,0,asof=3).a,'Emi Vale')
    def test_no_future_antecedent(self):
        self.m.retain('It was founded in 1948. Crane is a theatre company. '+self.u)
        self.assertNotEqual(self.read().status,'guess')
    def test_competing_identity(self):
        self.m.retain(self.t+' '+self.u+' Tam Zee is a theatre director who currently works for Crane.')
        self.assertEqual(self.read().status,'clarify')
    def test_signed(self):
        self.m.retain(self.t+' '+self.u+' Crane was not founded in 1948.')
        self.assertNotEqual(self.read().status,'guess')
    def test_anaphora_discontinuity(self):
        self.m.retain('Crane is a theatre company.')
        self.m.retain('It was founded in 1948. '+self.u)
        self.assertNotEqual(self.read().status,'guess')
    def test_independent_example(self):
        self.m.retain('Hale is a workshop. Hale was established in 2016. Ben is a sculptor who works at Hale.')
        self.q='What sculptor works at the workshop established in 2016?'
        a=self.read()
        self.assertEqual(a.a,'Ben')
        self.assertEqual(len(a.details['candidates'][0]['support']),3)
    def test_explicit_target(self):
        self.m.retain('Tia is a pilot who flies for Dawn.')
        self.q='Which pilot flies for Dawn?'
        self.assertEqual(self.read().a,'Tia')
    def test_modal(self):
        self.m.retain(self.t+' Emi Vale is a theatre director who might currently work for Crane.')
        self.assertNotEqual((self.read().details or {}).get('operation'),'typed relation')
    def test_capitalized_modifier(self):
        self.m.retain('Crane is a Canadian theatre company. It was founded in 1948. '+self.u)
        self.assertEqual(self.read().a,'Emi Vale')
    def test_no_borrowing(self):
        self.m.retain('Crane is a theatre company in Pine. It was founded in 1948. '+self.u)
        self.assertNotEqual(self.read().status,'guess')
    def test_controlled_adjunct(self):
        self.m.retain('Crane is a theatre company located in Pine. It was founded in 1948. '+self.u)
        a=self.read()
        self.assertEqual(a.a,'Emi Vale')
        self.assertIn('Pine',a.details['candidates'][0]['assumption'])

