import unittest
from engine import Machine
from bilateral import Reader
from semantic_math.competition10 import Context,Need
from semantic_math.world9 import Step,Memory

class TestCompetition(unittest.TestCase):
 def test_binding(self):
  a=Step(1,4,'P','A','x','k')
  b=Step(1,4,'P','B','y','k')
  c=Step(1,9,'P','A','z','k')
  d=Step(44,5,'Q','B','x','k')
  u=Step(45,3,'Q','B','z','k',context='other')
  m=Memory()
  for i in range(6):m.learn(str(i),[a,Step(2,1,'Q','B','x','k')])
  ctx=Context([a,b,c,d,u],m)
  goal=Need({'P'},{'A'},{'y'})
  self.assertEqual(ctx.examine(a,goal)['state'],'aligned')
  self.assertEqual(ctx.examine(a,goal)['future_site'],44)
  self.assertNotEqual(ctx.examine(c,goal)['state'],'aligned')
  self.assertNotIn('future_site',ctx.examine(c,goal))
 def test_same_request(self):
  m=Machine();m.retain('Nina repaired the valve and tested the pump.')
  before=m.dump()
  z=Reader().read(m,'Who tested the pump?')
  self.assertEqual(z.reply.a,'Nina')
  self.assertEqual(z.metrics['n10']['phase'],'before binding')
  self.assertTrue({'native','neural'}<=set(y['origin']for y in z.metrics['n10']['branches']))
  self.assertEqual(before,m.dump())
 def test_deny(self):
  m=Machine();m.retain('Mira did not open the door. Lena opened the door.')
  z=Reader().read(m,'Who opened the door?')
  self.assertNotEqual(z.reply.a,'Mira')
