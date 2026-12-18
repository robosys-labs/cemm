import unittest
from engine import Machine
from reading import charts_for
from questions import ask

class AddressTests(unittest.TestCase):
    def projection(self,m,q):
        from continuity import Context
        from activation import Recall
        from session import Session
        v=m.view(0)
        d,c,_=charts_for(v,'local')
        k=next(iter(c))
        return Recall(Session(v,d,'local',c),Context(d[k],c[k]),q)
    def test_local_evidence(self):
        m=Machine()
        m.retain('Lio Green is a dancer.\n\nLio Green produced Calla.')
        v=self.projection(m,'Which dancer produced Calla?')
        evidence=v.at(5,6)
        self.assertIn('dancer',str(evidence))
        self.assertIn(1,evidence['support'])
        self.assertIn(2,evidence['support'])
        self.assertFalse(m.view(0).history)
        m.withdraw(1,'document')
        v=self.projection(m,'Which dancer produced Calla?')
        self.assertNotIn('dancer',str(v.at(0,1)))
    def test_inherited_restriction(self):
        m=Machine()
        m.retain('Lio is a dancer. Lio designed West.\n\nKari designed North.')
        v=self.projection(m,'Who is the dancer that designed North?')
        evidence=v.at(7,7)
        self.assertEqual(set(evidence['support']),{1,2,3})
        self.assertIn('analogy',str(evidence))
        m.retain('Lio did not design West.')
        v=self.projection(m,'Who is the dancer that designed North?')
        self.assertNotIn('analogy',str(v.at(7,7)))
    def test_scoped(self):
        m=Machine()
        m.retain('Lio is a dancer.\n\nLio might win.')
        self.assertFalse(self.projection(m,'Which dancer won?').at(4,4))
    def test_current_cut(self):
        m=Machine()
        m.retain('Zia is a dancer.\n\nZia composed a march.')
        m.retain('Zia is not a dancer.')
        self.assertNotIn('dancer',str(self.projection(m,'Which dancer?').at(4,4)))
    def test_full_frontier(self):
        m=Machine()
        m.retain('Mina Lake is a dancer.\n\nMina Lake performed at the theatre in May.')
        a=ask(m,'Who is the dancer performing at the theatre?',0,audit=True)
        self.assertIn('acquisition',a.details)
        self.assertGreater(len(a.details['spans']),0)
        self.assertTrue(a.details['acquisition']['activated'])

