import unittest
from cemm_sapiens.joint import (Option,reconstruct,consensus,frontier,signed,
    Obligation,temporal_end,project,dominant,first_cut)

class Atoms(unittest.TestCase):
    def test_domains(self):
        d={'s':[Option('x',i,(i,)) for i in 'ab'],'o':[Option('y','a')]}
        self.assertIsNone(consensus(reconstruct(d)))
        rows=reconstruct(d,separate=[('x','y')])
        self.assertEqual(dict(consensus(rows))['x'],'b')
        self.assertEqual(frontier(rows)[0].evidence,('b',))
    def test_ties_and_limits(self):
        d={'a':[Option('x','a'),Option('x','b')]}
        self.assertEqual(reconstruct(d,limit=1)[0].status,'pending')
        self.assertIsNone(consensus(reconstruct({**d,'b':[]})))
        self.assertFalse(frontier(reconstruct({**d,'b':[Option('x','c')]})))
    def test_signed_world(self):
        self.assertIsNone(signed('a',{'a'},{'a'},True))
        self.assertIsNone(signed('a',{'b'},set(),False))
        self.assertFalse(signed('a',{'b'},set(),True))
        self.assertFalse(signed('b',set(),{'b'},False))
        self.assertIsNone(signed('a',{'a','b'},set(),True))
    def test_guard(self):
        d={'s':[Option('x',i) for i in 'abc']}
        kw=dict(policies=[(('x',),(('r','x','k'),),('lesson',))],
            fact=lambda r,s,v:({'a':True,'b':False}.get(s),('obs',)))
        rows=reconstruct(d,**kw)
        self.assertEqual([r.status for r in rows],['viable','opposed','pending'])
        self.assertIsNone(consensus(rows))
        self.assertEqual(consensus(rows[:2]),(('x','a'),))
        self.assertEqual(rows[0].evidence,('lesson','obs'))
    def test_inverse(self):
        o=Obligation('f','y',(('x',('a',)),),'L')
        g=(('event','i','f'),('role','i','x','a'),('role','i','y','?answer'))
        self.assertTrue(o.covers(g))
        self.assertFalse(o.covers(g[:-1]+(('role','j','y','?answer'),)))
        self.assertFalse(o.covers(g[:-1]+(('role','i','z','?answer'),)))
        self.assertFalse(o.witness({'y':'b'}))
    def test_scope(self):
        a=(0,0,0,1,1);b=(0,0,0,1,0);d=(0,0,1,0,0)
        self.assertEqual(temporal_end([a,(0,1,0,0,0)]),(1,'current'))
        self.assertEqual(temporal_end([a,b,d,(1,0,0,0,0)]),(1,'initial'))
        self.assertEqual(first_cut('x',[(3,'ax'),(1,'ab'),(2,'xy')]),2)
    def test_projection(self):
        for i in range(8):
            self.assertEqual(bool(project('a','b',i&1,i&2,i&4)),i==7)
    def test_branches(self):
        self.assertEqual(dominant([{1},{1,2},{2,3}]),(1,2))

    def test_independent_selection(self):
        from cemm_sapiens.joint import selection,participant_consistency
        self.assertIsNone(selection([],['u']))
        self.assertFalse(selection(['x'],['u']))
        self.assertTrue(selection(['x','u'],['u']))
        self.assertFalse(participant_consistency('a','a',False))
        self.assertTrue(participant_consistency('a','a',True))
    def test_attachment_domain(self):
        from cemm_sapiens.joint import attachment
        self.assertEqual(attachment('ab',[('a','r'),('a','s')]),('a',('r','s')))
        self.assertEqual(attachment('ab',[('a','r'),('b','s')]),(None,()))
        self.assertEqual(attachment('ab',[('c','r')]),(None,()))

    def test_surface_saturation(self):
        from cemm_sapiens.joint import argument_extent,open_port
        self.assertEqual(argument_extent(1,{1},{2},True),2)
        for occupied,unattached,adjacent in [({2},{2},True),({1},{3},True),({1},{2},False)]:
            self.assertEqual(argument_extent(1,occupied,unattached,adjacent),1)
        self.assertFalse(open_port('y',{'x','y'},'opcode'))
        self.assertTrue(open_port('y',{'x','y'},'item'))
        self.assertTrue(open_port('y',{'x'},'opcode'))
