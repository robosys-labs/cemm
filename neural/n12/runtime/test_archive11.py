import unittest,tempfile,os
from bilateral import Reader
class Rehydrate(unittest.TestCase):
 def test_no_reification(self):
  with Reader().library()as lib:
   lib.ingest('a','Ruth opened a window. Eva returned to Ruth. The letter gave Eva some pleasure. Tom was kind to Mr. Green.',chapter=1)
   self.assertFalse(lib.state('eva','location')['value'])
   self.assertFalse(lib.state('pleasure','holder')['value'])
   self.assertFalse(lib.state('tom','location')['value'])
   self.assertTrue(list(lib.occurrences('ruth')))
 def test_retrieval(self):
  with Reader().library()as lib:
   lib.ingest('x','Clara had an old violin.',chapter=1)
   self.assertTrue(lib.find("What was Clara's nickname?"))
   self.assertFalse(lib.find("What was Clara's nickname?",asof=0))
 def test_sequence(self):
  with tempfile.TemporaryDirectory()as d:
   db=os.path.join(d,'context.db')
   with Reader().library(db)as lib:
    lib.ingest('a','Grace moved to Paris. She moved to Rome.',chapter=2)
    lib.ingest('b','Grace moved to Berlin.',chapter=7)
   with Reader().library(db)as lib:
    self.assertEqual(lib.ask('Where was Grace previously?')['answer'].lower(),'rome')
    self.assertEqual(lib.ask('Where was Grace originally?')['answer'].lower(),'paris')
    self.assertEqual(lib.state('grace','location',at=3)['value'],'rome')
    self.assertEqual([r['seq']for r in lib.ask('Where is Grace now?',at=3)['sources']],[1,2])
    lib.withdraw('a')
    self.assertEqual(len(list(lib.occurrences('grace'))),1)
    self.assertEqual(len(list(lib.occurrences('grace',asof=2))),3)
    self.assertFalse(lib.ask('Where was Grace previously?')['answer'])
 def test_frames(self):
  with Reader().library()as lib:
   lib.ingest('s','Jane opened the case. Jan closed the case. Noah gave the book to Grace.',chapter=1)
   self.assertEqual(lib.ask('Who opened the case?')['route'],'frame')
   self.assertEqual(lib.ask('Who opened the case?')['answer'],'Jane')
   self.assertEqual(lib.ask('Who holds the book?')['answer'].lower(),'grace')
   self.assertEqual(len(list(lib.occurrences('case'))),2)
   self.assertEqual(len(list(lib.occurrences('jan'))),1)
   self.assertFalse(list(lib.occurrences('case',scope='separate')))
 def test_world(self):
  with Reader().library()as lib:
   lib.ingest('s','Grace moved to Paris. Grace did not move to Rome. “Grace moved to London.”',chapter=1)
   self.assertEqual(lib.state('grace','location')['value'],'paris')
   self.assertEqual(len(list(lib.occurrences(operator='move'))),3)
