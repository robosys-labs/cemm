import unittest
from lex11 import canonical,identity
from grounded5 import Chart
from english9 import steps,request
from english10 import scene,goal
from predictive9 import default
from bilateral import Reader
from engine import Machine
class Language(unittest.TestCase):
 def test_nouns_and_verbs(self):
  for s in ['Jane','Jan','Grace','Paris','News','plane','case','cas','dress','process','Fleece','Sunrise','James','Glass','Reeve']:
   self.assertEqual(identity(s),s.casefold())
  for raw,tag,word in [('moved','VBD','move'),('went','VBD','go'),('opened','VBD','open'),('plans','VBZ','plan'),('planned','VBN','plan'),('cases','NNS','case'),('dresses','NNS','dress')]:
   self.assertEqual(canonical(raw,tag),word)
   self.assertEqual(canonical(word,'VB'if tag.startswith('V')else 'NN'),word)
 def test_no_false_edges(self):
  chart=Chart([(1,'Jane opened the case.'),(2,'Jan closed the case.')])
  doc=scene(chart.clauses,{1:0,2:22},default())
  z=[x[0]for x in doc.index.values()]
  self.assertIn('jane',doc.byid);self.assertIn('jan',doc.byid)
  self.assertEqual(len(doc.byid['case']),2)
  self.assertFalse('future_site'in doc.world.examine(doc.byid['jane'][0],goal('Who opened the case?').need))
  self.assertEqual(doc.world.examine(doc.byid['case'][0],goal('Who opened the case?').need)['future_site'],2)
  self.assertEqual(doc.byid['case'][1].operator,'close')
 def test_world_time(self):
  m=Machine();m.retain('Grace moved to Paris. Grace then moved to Rome.')
  self.assertEqual(Reader().read(m,'Where is Grace now?').reply.a,'Rome')
