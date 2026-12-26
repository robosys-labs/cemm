from types import SimpleNamespace
import unittest
from cemm_sapiens.cardinality import Measure,domain,frequency,extent_terms

class Atoms(unittest.TestCase):
    def test_bounded_scope(self):
        m=Measure('a','k',9,2,True)
        part=Measure('b','k',4,3,False)
        self.assertEqual(domain(part,[m,Measure('d','z',3,1,True),part]),'a')
        self.assertIsNone(domain(part,[]))
        self.assertIsNone(domain(part,[m,Measure('z','k',11,1,True)]))
        self.assertIsNone(domain(Measure('b','k',12,3,False),[m]))
        self.assertIsNone(domain(part,[Measure('z','k',8,4,True)]))
        self.assertIsNone(domain(part,[Measure('z','k',8,2,False)]))
    def test_count_unique_events(self):
        pool={'x':SimpleNamespace(roles={'frequency':'w','amount':'z'}),
              'y':SimpleNamespace(roles={'amount':'w'})}
        self.assertEqual(frequency('xxy',pool,{'w':3,'z':4}),4)
        self.assertIsNone(frequency('x',pool,{}))
        self.assertIsNone(frequency('x',pool,{'w':1.5}))
    def test_identity_and_magnitude_are_both_bound(self):
        terms=extent_terms('b','a','u')
        self.assertIn(('role','a','item','u'),terms)
        self.assertIn(('compute','equal','?event','b',True),terms)
        self.assertEqual(terms[-1],('compute','equal','?number','?total',True))

from cemm_sapiens import Sapiens

class Integrated(unittest.TestCase):
    def test_whole_vs_part(self):
        for n,want in [('three',False),('seven',True),('eight',None)]:
            s=Sapiens().read(f'Ada put seven rings on a desk. She gave {n} of them to Emma.')
            q='Did Ada give Emma all the rings?'
            d=s.decide(q)
            self.assertIs(d.value,want)
            if want is not None:self.assertTrue(s.verify(q,d))
            self.assertEqual(s.decide('How many rings did Ada put on the desk?').value,7)
            self.assertIsNone(s.decide('How many rings did Ada put under the desk?').value)
        s=Sapiens().read('Ada gave Emma seven rings.')
        self.assertIsNone(s.decide(q).value)
        self.assertIs(s.decide('Did Ada give Emma the rings?').value,True)
    def test_plural_events(self):
        for t,want in [('twice. She tapped the box three times',5),('repeatedly',None),
                       ('thrice',3),('once',1)]:
            s=Sapiens().read('Ada tapped the box '+t+'.')
            q='How many times did Ada tap the box?'
            d=s.decide(q)
            self.assertEqual(d.value,want)
            if want:self.assertTrue(s.verify(q,d))
