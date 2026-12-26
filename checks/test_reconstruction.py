"""Kernel-only experiments with arbitrary symbols. No language acquisition."""
import unittest
from cemm_sapiens import BeliefKernel,QueryPlan
from cemm_sapiens.reconstruction import Anchor,frontier,collection,record,project

class Atomic(unittest.TestCase):
    def setUp(self):
        self.k=k=BeliefKernel()
        if not hasattr(k,'readings'):k.readings={}
        self.units='ax by cz dx ef'.split()
        self.a,self.b,self.c,self.d,self.e=[k.new_entity(s) for s in self.units]
    def event(self,roles,*spans):
        self.k.add_event('p',roles,identity='u',time=1,phase='actual')
        anchors=[Anchor.at(path,self.units,start,end) for path,start,end in spans]
        return record(self.k,'u','p',1,'actual',roles,anchors,self.units)
    def test_collective(self):
        k=self.k
        g=collection(k,[self.a,self.b],'g',())
        self.assertEqual(g,collection(k,[self.b,self.a],'h',()))
        self.assertNotEqual(g,collection(k,[self.b,self.c],'i',()))
        self.assertTrue(self.event({'actor':g},('actor#member',0,1),('actor#member',1,2))['complete'])
        q=QueryPlan(('?m',),(('participant','u','actor','?m'),))
        self.assertEqual({r.value for r in k.solve(q)},{self.a,self.b})
        k._event_index['u'].roles['actor']=self.a
        self.assertFalse(project(k,'u',self.units)['complete'])
    def test_attachment(self):
        k=self.k
        x=k.new_entity('ax by')
        paths={'r':x,'r/q':self.c,'r/next':self.d}
        self.assertTrue(self.event(paths,('r',0,2),('r/q',2,3),('r/next',3,4))['complete'])
        k._event_index['u'].roles['r']=self.a
        self.assertIn('r/next',project(k,'u',self.units)['missing'])
    def test_compatible(self):
        p,q,r=('p','x'),('q','y'),('p','z')
        self.assertEqual(frontier([(p,),(p,q),(r,)],['p','q']),(1,2))
        self.assertEqual(frontier([(p,),(p,q)],['p']),(0,1))
        self.assertEqual(frontier([(p,),(r,q)],['p','q']),(0,1))
    def test_reverse(self):
        self.assertTrue(self.event({'x':self.a,'y':self.c},('x',0,1),('y',2,3))['complete'])
        self.assertFalse(project(self.k,'u',self.units[::-1])['complete'])
        self.k._event_index['u'].roles.update(x=self.c,y=self.a)
        self.assertEqual(set(project(self.k,'u',self.units)['missing']),{'x','y'})

    def test_local_coordination(self):
        from cemm_sapiens.reconstruction import components
        spans=[(2,3),(5,7),(10,11)]
        self.assertEqual(components(spans,{0,11}),((0,),(1,),(2,)))
        self.assertEqual(components(spans,{3,8}),((0,1,2),))
        self.assertEqual(components(spans,{8}),((0,),(1,2)))
        with self.assertRaises(ValueError):components([(0,2),(1,4)],{0})

    def test_bound_instrument(self):
        k=self.k
        k.add_event('p',{'actor':self.a,'item':self.b,'instrument':self.c},identity='u',time=1)
        k.add_event('p',{'actor':self.d,'item':self.e,'instrument':self.c},identity='v',time=2)
        def instruments(person,target):
            return [x.value for x in k.solve(QueryPlan(('?i',),(('event','?e','p'),
                ('role','?e','actor',person),('role','?e','item',target),('role','?e','instrument','?i'))))]
        self.assertEqual(instruments(self.a,self.b),[self.c])
        self.assertEqual(instruments(self.d,self.b),[])
