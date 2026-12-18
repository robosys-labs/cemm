import unittest
from semantic_math.world9 import Step,Memory,observations
class WorldTests(unittest.TestCase):
 def story(self,identity='A',r='receiver'):
  return [Step(1,2,'k','sender',identity,'v1'),Step(2,3,'p',r,identity,'v1')]
 def test_no_cross_doc(self):
  a,b=self.story()
  self.assertFalse(any(x[0]=='future' for x in observations([a])))
  self.assertFalse(any(x[0]=='future'for x in observations([a,Step(2,3,'p','receiver','B','v2')])))
  self.assertFalse(any(x[0]=='future'for x in observations([a,Step(2,3,'p','receiver','A','v1','denied')])))
  self.assertTrue(any(x[0]=='future'for x in observations([a,b])))
 def test_context(self):
  a,b=self.story()
  self.assertFalse(any(x[0]=='future' for x in observations([a,Step(2,3,'p','receiver','A','v1',context='else')])))
 def test_learn(self):
  bank=Memory()
  for i in range(12):bank.learn(str(i),self.story(str(i)))
  for i in range(12):bank.learn('d'+str(i),[Step(1,2,'x','patient','X','v2'),Step(2,3,'p','agent','X','v2')])
  a,b=self.story()
  yes=bank.forecast('future',a,'receiver');no=bank.forecast('future',a,'agent')
  self.assertGreater(yes[0],no[0])
  self.assertEqual(yes,Memory.load(bank.dump()).forecast('future',a,'receiver'))
  with self.assertRaises(ValueError):bank.learn('0',self.story())
  for i in range(12):bank.withdraw(str(i))
  self.assertEqual(bank.forecast('future',a,'receiver')[1],0)
  self.assertEqual(bank.forecast('future',a,'receiver')[2],0)
 def test_opaque(self):
  a,b=self.story()
  bag=Memory();bag.learn('e1',[a,b])
  z=bag.dump();bag.branch(a,[b]);self.assertEqual(z,bag.dump())
  self.assertFalse(bag.branch(a,[]).get('future'))
