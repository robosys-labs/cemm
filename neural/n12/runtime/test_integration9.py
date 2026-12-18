import unittest
from bilateral import Reader
from engine import Machine
from episodes9 import Experience

class LearnedExperience(unittest.TestCase):
    def setUp(self):
        self.r=Reader()
        self.q='Who opened the case?'
        self.choices=['Mira','Nora']
        self.assertTrue(self.r.observe('alpha','Ivy was cold. The case was white. Ivy opened the case. The case was white.'))
        self.assertTrue(self.r.observe('beta','Lara was warm. The case was white. Lara opened the case. The case was black.'))
        self.m=Machine()
        self.m.retain('Mira was warm. Nora was cold. The case was white. Someone opened the case. The case was white.')

    def test_withdrawn_occurrence(self):
        original=self.r.read(self.m,self.q,self.choices)
        self.assertEqual(original.reply.a,'Nora')
        at=self.m.clock
        self.m.withdraw(4,'document')
        missing=self.r.read(self.m,self.q,self.choices)
        self.assertEqual(missing.reply.status,'clarify')
        self.assertEqual(missing.rank,-1)
        self.assertEqual(missing.metrics['world9']['reason'],'missing occurrence')
        historical=Reader(experience=Experience.load(self.r.experience.dump(),asof=2))
        self.assertEqual(original,historical.read(self.m,self.q,self.choices,asof=at))

    def test_persistence(self):
        h=self.r.experience
        before=h.dump()
        m=self.m.dump()
        a=self.r.read(self.m,self.q)
        self.assertEqual(a.reply.a,'Nora')
        self.assertEqual(a,Reader(experience=Experience.load(before)).read(self.m,self.q))
        self.assertEqual(h.dump(),before)
        self.assertEqual(m,self.m.dump())
        h.withdraw('alpha')
        self.assertNotEqual(self.r.read(self.m,self.q).metrics['route'],'predictive')
        with self.assertRaises(ValueError):
            Experience.load(h.dump(),asof=2).withdraw('alpha')
