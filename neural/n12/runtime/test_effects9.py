import json,unittest
from semantic_math.effects9 import History,Observation,Branch,resolve
class Contract(unittest.TestCase):
 def setUp(self):
  self.H=History()
  self.H.learn('a',True,True);self.H.learn('b',False,False)
  self.h=[Branch('P',True,1),Branch('Q',False,2)]
 def runit(self,z,**kw):return resolve(self.H,self.h,z,**kw)
 def test_reverse(self):
  self.assertEqual(self.runit([Observation(True,4)])['pick'],'P')
  self.assertEqual(self.runit([Observation(False,4)])['pick'],'Q')
 def test_no_evidence(self):
  self.assertIsNone(self.runit([])['pick'])
  self.assertIsNone(self.runit([Observation(False,4),Observation(True,5)])['pick'])
  self.assertIsNone(self.runit([Observation(True,4,mode='hypothetical')])['pick'])
  self.assertIsNone(self.runit([Observation(True,4,context='elsewhere')])['pick'])
 def test_competition(self):
  self.assertIsNone(resolve(self.H,[Branch('P',True,1),Branch('Q',True,2)],[Observation(True,4)])['pick'])
  self.assertIsNone(resolve(self.H,[Branch('P',True,1),Branch('Q',None,2)],[Observation(True,4)])['pick'])
 def test_retraction(self):
  base=self.runit([Observation(False,4)])
  self.H.remove('b')
  self.assertIsNone(self.runit([Observation(False,4)])['pick'])
  self.assertEqual(self.runit([Observation(False,4)],asof=2),base)
 def test_conflicting_history(self):
  self.H.learn('c',False,True)
  self.assertIsNone(self.runit([Observation(True,4)])['pick'])
 def test_no_retraining(self):
  frozen=self.H.dump()
  r=self.runit([Observation(True,4)])
  self.assertEqual(r,resolve(History(frozen),self.h[::-1],[Observation(True,4)]))
  self.assertEqual(self.H.dump(),frozen)
 def test_no_self_confirmation(self):
  with self.assertRaises(ValueError):self.H.learn('a',True,True)
  with self.assertRaises(TypeError):self.H.learn('copy',True,self.runit([Observation(True,4)]))
 def test_imperfect(self):
  self.H.check('d',True,False)
  self.assertIsNone(self.runit([Observation(True,4)])['pick'])
 def test_renaming(self):
  self.assertEqual(resolve(self.H,[Branch('X',True,2),Branch('Y',False,3)],[Observation(False,5)])['pick'],'Y')
if __name__=='__main__':unittest.main()
