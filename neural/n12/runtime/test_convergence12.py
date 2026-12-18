import unittest
from bilateral import Reader
class Context(unittest.TestCase):
 def test_convergence(self):
  with Reader().library()as b:
   b.ingest('x','Ada can move to Rome.',chapter=1)
   b.ingest('y','Ada is able to move to Rome.',chapter=2)
   b.ingest('z','Ada is allowed to move to Paris.',chapter=3)
   self.assertEqual(b.modal_senses('ada','move')[0]['resolved'],'ability')
   self.assertIsNone(b.modal_senses('ada','move',at=1)[0]['resolved'])
   b.ingest('w','Ada is allowed to move to Rome.',chapter=4)
   self.assertIsNone(b.modal_senses('ada','move')[0]['resolved'])
   b.withdraw('y')
   self.assertEqual(b.modal_senses('ada','move')[0]['resolved'],'permission')
   self.assertIsNone(b.modal_senses('ada','move',asof=4)[0]['resolved'])
   self.assertFalse(b.state('ada','location')['value'])
 def test_negative(self):
  with Reader().library()as b:
   b.ingest('x','Ada can move to Rome. Ada is unable to move to Rome.',chapter=1)
   self.assertIsNone(b.modal_senses('ada','move')[0]['resolved'])
