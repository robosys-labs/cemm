import unittest
from bilateral import Reader
class Transfer(unittest.TestCase):
 def test_candidate(self):
  with Reader().library()as b:
   b.ingest('a','Anna Green opened the window.',chapter=1)
   self.assertNotIn('anna green',b.cluster('anna'))
   b.ingest('b','Anna Green locked the gate. Anna said hello.',chapter=2)
   self.assertIn('anna green',b.cluster('anna'))
   b.withdraw('b')
   self.assertNotIn('anna green',b.cluster('anna'))
 def test_collision(self):
  with Reader().library()as b:
   b.ingest('a','Ellen Morgan is also known as Blue. Ellen Morgan moved to Cork.',chapter=1)
   b.ingest('b','Paula Blake is also known as Blue. Paula Blake moved to Paris.',chapter=2)
   self.assertEqual(b.state('blue','location')['status'],'unknown')
   self.assertEqual(b.state('blue','location',at=1)['value'],'cork')
 def test_relations(self):
  with Reader().library()as b:
   b.ingest('c','Anne is Mark’s sister.',chapter=1)
   self.assertIn('anne',b.related('mark','sister'))
   self.assertEqual(b.ask("Who is Mark's sister?")['answer'],'Anne')
 def test_duplicates(self):
  with Reader().library()as b:
   for i in range(7):b.ingest(str(i),'Mary glided to Leeds. Mary was in Leeds.',chapter=i)
   b.ingest('new','Kira glided to Rome.',chapter=9)
   self.assertFalse(b.infer_state('kira','location'))
 def test_negative(self):
  with Reader().library()as b:
   for i,a in enumerate(['Clara','Tim','Jack','Lara','Susan']):
    b.ingest(str(i),f'{a} might glide to Leeds. {a} was in Leeds.',chapter=i)
   self.assertFalse(b.rules())
 def test_alias_retraction(self):
  with Reader().library()as b:
   b.ingest('n','Fred Miller is also known as Red.',chapter=1)
   b.ingest('m','Red moved to Paris.',chapter=2)
   self.assertEqual(b.state('fred miller','location')['value'],'paris')
   b.withdraw('n')
   self.assertIsNone(b.state('fred miller','location')['value'])
 def test_roles(self):
  with Reader().library()as b:
   b.ingest('n','Mary can visit France. John is permitted to enter Spain. Mark will enter Peru.',chapter=1)
   self.assertEqual([r['world'].mode for r in b.contexts()],['potential','factual','permission','anticipated'])
