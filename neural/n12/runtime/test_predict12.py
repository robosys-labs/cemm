import unittest
from bilateral import Reader
class Continuous(unittest.TestCase):
 def test_transfer(self):
  with Reader().library()as b:
   prior=b.next_roles('open','actor',scope='new')
   for i,who in enumerate(('Alex','Alice','Alan','Ravi')):
    b.ingest(str(i),f'{who} opened the case. Sam greeted {who}.',chapter=i,scope='old')
   pred=b.next_roles('open','actor',scope='new')
   self.assertGreater(pred['patient'],prior['patient'])
   for i in range(4):b.withdraw(str(i))
   self.assertEqual(b.next_roles('open','actor',scope='new'),prior)
   self.assertEqual(b.next_roles('open','actor',scope='new',asof=4),pred)
 def test_denied(self):
  with Reader().library()as b:
   initial=b.next_roles('open','actor')
   b.ingest('a','Tom cannot open the case. Sam greeted Tom.',chapter=1)
   self.assertEqual(b.next_roles('open','actor'),initial)
