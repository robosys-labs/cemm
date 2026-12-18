import unittest
from engine import Machine
from bilateral import Reader
class Roles(unittest.TestCase):
 def check(self,t,q,a):
  m=Machine();m.retain(t)
  z=Reader().read(m,q)
  self.assertEqual(z.reply.a if z.reply.status=='guess'else None,a)
 def test_possible(self):
  self.check('Mona can open the gate.','Who opened the gate?',None)
  self.check('Mona can open the gate. Ivan opened the gate.','Who can open the gate?','Mona')
 def test_permission(self):
  self.check('Alice is allowed to visit Brighton. Jane is able to visit York.','Where is Jane able to visit?','York')
  self.check('Alice is allowed to visit Brighton. Jane is able to visit York.','Where is Alice allowed to visit?','Brighton')
 def test_time(self):
  self.check('Tara will move to Rome.','Where is Tara now?',None)
  self.check('In April, Clara moved to London. In March, Clara moved to Paris.','Where is Clara now?','London')
