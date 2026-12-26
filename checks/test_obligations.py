"""Tests of atomic constraints, independent of the text reader."""
import unittest
from cemm_sapiens.obligations import (inventory,valid_source,link,seal,report,Layout,
                                       Focus,antecedents,continuation,intact,snapshot)
from cemm_sapiens import BeliefKernel

class Atomic(unittest.TestCase):
    def test_unparsed_is_retained(self):
        b=inventory(' α  α β-δ 🟠?')
        link(b,[0],'entity','a')
        link(b,[4],'syntax','boundary')
        self.assertEqual(report(b)['counts'],{'linked':1,'unresolved':3,'syntax':1})
        self.assertFalse(report(b)['targets_complete'])
        self.assertTrue(valid_source(b,b['text']))
        old=seal(b)
        del b['units'][1]
        self.assertNotEqual(old,seal(b))
        self.assertFalse(valid_source(b,b['text']))

    def test_unanchored_mutation(self):
        k=BeliefKernel()
        a=k.new_entity('α')
        b=k.new_entity('β')
        k.add_event('p',{'x':a,'y':b},identity='i',time=1,phase='actual')
        spec=snapshot('p',{'x':a,'y':b},1,'actual')
        self.assertTrue(intact(k,'i',spec))
        k._event_index['i'].roles.pop('y')
        self.assertFalse(intact(k,'i',spec))

    def test_role_constraints(self):
        self.assertEqual(Layout(False,True,True,True,True,False,True).candidates(),('particle',))
        self.assertEqual(Layout(True,False,True,True,True).candidates(),('particle',))
        self.assertEqual(Layout(True,True,True,True,True).candidates(),('relation',))
        self.assertEqual(Layout(False,True,True,True,False,True).candidates(),('relation',))
        self.assertEqual(len(Layout(False,True,True,True,True,False,True,True).candidates()),2)

    def test_nonreflexive_and_ties(self):
        rows=[Focus('a','p','a','actor',0),Focus('b','q','b','actor',1),
              Focus('c','z','z','location',0),Focus('d','w','z','item',0,human=True)]
        self.assertEqual(antecedents(rows,'a'),(rows[1],))
        self.assertFalse(antecedents(rows[:1],'a'))
        other=Focus('f','r','f','actor',1)
        self.assertEqual(antecedents(rows+[other],'a'),(rows[1],other))
        self.assertEqual(antecedents(rows+[Focus('g','l','a','item',0)],'a')[0].identity,'g')

    def test_recipients_and_number(self):
        f=Focus('v','c','l','item',0,recipient='g')
        p=Focus('k','k','g','item',1)
        z=Focus('u','p','g','item',0,plural=True)
        self.assertEqual(antecedents([p,f,z],'g'),(f,))
        self.assertEqual(antecedents([p,f,z],'g',plural=True),(z,))
        self.assertEqual(antecedents([p,f,z],'g',exclude={'v'}),(p,))

    def test_continuation(self):
        alternatives=[('b',None),('a','b')]
        self.assertEqual(continuation('a',alternatives,explicit=False,coordinated=True),(1,))
        self.assertFalse(continuation('a',alternatives,explicit=True,coordinated=True))
        self.assertFalse(continuation('a',alternatives,explicit=False,coordinated=False))

    def test_local_attachment(self):
        from cemm_sapiens.obligations import local_host
        self.assertEqual(local_host([('x',1,2),('y',3,4)],4),'y')
        self.assertIsNone(local_host([('x',1,2),('y',3,4)],5))
        self.assertIsNone(local_host([('x',1,4),('y',3,4)],4))

    def test_parallel_role_within_incident(self):
        x=Focus('x','a','x','actor',0)
        y=Focus('y','a','x','item',0)
        self.assertEqual(antecedents([x,y],'z'),(y,))
        self.assertEqual(antecedents([x,y],None,subject=True),(x,))
        self.assertEqual(antecedents([x,y],'y'),(x,))
