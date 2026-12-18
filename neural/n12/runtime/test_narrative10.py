import unittest
from bilateral import Reader
class Names(unittest.TestCase):
 def test_identity(self):
  with Reader().library()as lib:
   lib.ingest('a','Grace was in Paris. Grace opened the box. Grace was in distress.',chapter=1)
   self.assertTrue(lib.predict_roles('grace')['roles'])
   self.assertEqual(lib.state('grace','location')['value'],'paris')
 def test_distinct_titles(self):
  with Reader().library()as lib:
   lib.ingest('a','Mr. Moore was in London. Mrs. Moore was in Paris.',chapter=1)
   self.assertEqual(lib.state('mr moore','location')['value'],'london')
   self.assertEqual(lib.state('mrs moore','location')['value'],'paris')
   self.assertEqual(lib.state('moore','location')['status'],'unknown')
