import unittest,tempfile,os
from bilateral import Reader
from semantic_math.history10 import History
class Timeline(unittest.TestCase):
 def test_revisions(self):
  w=History()
  for key,t,color in [('a',1,'red'),('b',9,'blue'),('c',4,'green')]:
   w.add(key,t,[('state','v','color',color,True)])
  self.assertEqual(w.state('v','color')['value'],'blue')
  self.assertEqual(w.state('v','color',at=5)['value'],'green')
  self.assertEqual(w.state('v','color',at=5,asof=2)['value'],'red')
  w.add('d',9,[('state','v','color','amber',True)])
  self.assertEqual(w.state('v','color')['status'],'conflict')
  w.withdraw('b')
  self.assertEqual(w.state('v','color')['value'],'amber')
  self.assertEqual(w.state('v','color',asof=4)['status'],'conflict')
  self.assertEqual(w.state('v','color',scope='elsewhere')['status'],'unknown')
  with self.assertRaises(ValueError):w.add('a',6,[])
  self.assertEqual(w.clock,5);w.close()
 def test_relations(self):
  w=History()
  w.add('s',2,[('relation','a','knows','b',True),('relation','b','knows','c',True)])
  w.add('t',4,[('relation','a','knows','b',False)])
  self.assertEqual(w.related('a','knows',at=3),{'b'})
  self.assertEqual(w.related('b','knows',inverse=True,at=4),set())
  self.assertEqual(w.related('a','knows'),set())
  self.assertEqual(w.related('b','knows'),{'c'})
  w.close()
 def test_persistence(self):
  with tempfile.TemporaryDirectory()as d:
   path=os.path.join(d,'book.db')
   with Reader().library(path)as lib:
    lib.ingest('one','Mira was in Paris. The lamp was red.',chapter=1)
    lib.ingest('two','Mira was in Rome. The lamp was green.',chapter=2)
    rev=lib.clock
    self.assertEqual(lib.state('lamp','color')['value'],'green')
    self.assertEqual(lib.state('mira','location')['value'],'rome')
    self.assertEqual(lib.state('mira','location',at=1)['value'],'paris')
    lib.withdraw('two')
   with Reader().library(path)as lib:
    self.assertEqual(lib.state('lamp','color')['value'],'red')
    self.assertEqual(lib.state('lamp','color',asof=rev)['value'],'green')
    self.assertTrue(lib.summary())
    self.assertEqual(lib.ask('Where is Mira?')['answer'].casefold(),'paris')
 def test_failure_is_atomic(self):
  w=History()
  with self.assertRaises(ValueError):w.add('s',1,[('state','x','p','a',True),('bogus','y','q','b',True)])
  self.assertEqual(w.clock,0)
  self.assertEqual(w.state('x','p')['status'],'unknown');w.close()
