import unittest,tempfile,os
from bilateral import Reader
from engine import Machine
class Worlds(unittest.TestCase):
 def test_anticipation(self):
  with Reader().library() as b:
   b.ingest('one','Noah moved to Cork. Noah will move to Milan.',chapter=2)
   self.assertEqual(b.state('noah','location')['value'],'cork')
   self.assertEqual(b.ask('Where will Noah move?')['answer'],'Milan')
 def test_worlds(self):
  t='Vera moved to Lyon. Vera might move to Paris. Vera did not move to Oslo. Vera will move to Rome. Lily said that Vera moved to Bath.'
  m=Machine();m.retain(t)
  for q,y in [('Where did Vera move?','Lyon'),('Where might Vera move?','Paris'),('Where did Vera not move?','Oslo'),('Where will Vera move?','Rome'),('According to Lily, where did Vera move?','Bath')]:
   with self.subTest(q=q):self.assertEqual(Reader().read(m,q).reply.a,y)
 def test_name(self):
  with Reader().library()as b:
   b.ingest('a','James K. Palmer arrived on June 12, 1994.',chapter=2)
   self.assertEqual(b.ask('When did James K. Palmer arrive?')['answer'],'June 12, 1994')
 def test_no_fiction(self):
  m=Machine();m.retain('Eva might move to Lima.')
  self.assertNotEqual(Reader().read(m,'Where did Eva move?').reply.status,'guess')
 def test_genderless_alias(self):
  with Reader().library()as b:
   b.ingest('a','Ada Morgan is also known as Sky. Ada Morgan moved to Rome.',chapter=1)
   b.ingest('b','Sky moved to London.',chapter=2)
   self.assertEqual(b.ask('Where is Ada Morgan now?')['answer'],'London')
   self.assertEqual(b.ask('Where was Sky previously?')['answer'],'Rome')
   b.withdraw('a')
   self.assertEqual(b.state('ada morgan','location')['status'],'unknown')
   self.assertEqual(b.ask('Where was Sky previously?',asof=2)['answer'],'Rome')
 def test_automatic(self):
  with tempfile.TemporaryDirectory() as d:
   db=os.path.join(d,'learn.db')
   with Reader().library(db)as b:
    for i,(a,x) in enumerate([('June','Lille'),('Joe','Lima'),('Paul','Rome'),('Grace','Leeds')]):
     b.ingest(str(i),f'{a} glided to {x}. {a} was in {x}.',chapter=i+1,scope=str(i))
   with Reader().library(db)as b:
    b.ingest('later','Anita glided to Naples.',chapter=5,scope='new')
    self.assertEqual(b.ask('Where is Anita now?',scope='new')['route'],'learned')
    self.assertEqual(b.ask('Where is Anita now?',scope='new')['answer'],'Naples')
    self.assertEqual(b.state('anita','location',scope='new')['status'],'unknown')
    b.withdraw('0');b.withdraw('1')
    self.assertFalse(b.infer_state('anita','location',scope='new'))
 def test_preference(self):
  from preference12 import confidence
  self.assertTrue(0<confidence([0]*40,[0]*40)[0]<1)
