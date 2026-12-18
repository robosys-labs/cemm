import unittest
from engine import Machine
from bilateral import Reader
from scoring import norm
def read(t,q,**kw):
    m=Machine();m.retain(t);b=m.dump()
    z=Reader(**kw).read(m,q)
    assert m.dump()==b
    return z
class Roles(unittest.TestCase):
    def proof(self,t,q,answer,sites):
        z=read(t,q)
        self.assertEqual(z.metrics['route'],'meaning',z.reply.a)
        self.assertEqual(norm(z.reply.a),norm(answer))
        self.assertEqual(z.metrics['sites'],sites)
    def test_shared(self):
        self.proof('Nina repaired the valve and tested the pump.','Who tested the pump?','Nina',[1])
    def test_contrast(self):
        self.proof('Nina did not paint the fence but repaired the gate.','Who repaired the gate?','Nina',[1])
    def test_positive(self):
        self.proof('Nina built the shed but did not paint the fence.','Who built the shed?','Nina',[1])
    def test_relative(self):
        self.proof('Mira, who opened the gallery, lived in Paris.','Who opened the gallery?','Mira',[1])
    def test_relative_patient(self):
        self.proof('The sculpture which Ava made won a prize.','What did Ava make?','sculpture',[1])
    def test_passive(self):
        self.proof('The pump was built and tested by Mira.','Who tested the pump?','Mira',[1])
    def test_typed(self):
        self.proof('Nina is a pilot. Nina repaired the valve and tested the pump.','Which pilot tested the pump?','Nina',[1,2])
    def test_polarity(self):
        for t,q in [('Nina did not paint the fence but repaired the gate.','Who painted the fence?'),
            ('Nina might repair the valve and test the pump.','Who tested the pump?'),
            ('Nina repaired the valve but did not test the pump.','Who tested the pump?'),
            ('Nina did not repair the valve or test the pump.','Who tested the pump?'),
            ('If Nina repaired the valve, she tested the pump.','Who tested the pump?')]:
            with self.subTest(t=t):self.assertNotEqual(read(t,q).metrics['route'],'meaning')
    def test_cross_premise(self):
        t='Nina is a pilot. Nina repaired the valve and tested the pump.';q='Which pilot tested the pump?'
        m=Machine();m.retain(t);b=m.dump();r=Reader()
        z=r.read(m,q)
        for i in [1,2]:
            n=Machine.load(b);n.withdraw(i,'document')
            self.assertNotEqual(r.read(n,q).metrics['route'],'meaning')
            self.assertEqual(z,r.read(n,q,asof=m.clock))
    def test_disabled(self):
        z=read('Nina repaired the valve and tested the pump.','Who tested the pump?',repair_roles=False)
        self.assertNotEqual(z.metrics['route'],'meaning')
class Representation(unittest.TestCase):
    def test_opaque_names(self):
        from semantic_math.completion import Port,Frame,complete
        for a,b,c in [('X','Y','Z'),('記号','σ','Ω')]:
            e=Frame(8,'op:event',((a,'α'),),((b,9),))
            r=complete(e,[Port(9,c,3)],{a:'α'},b)
            self.assertEqual((r.state,r.value,r.sources),('supported',c,(3,8)))
            self.assertEqual(complete(e,[],{a:'α'},b).state,'missing')
            self.assertEqual(complete(e,[Port(9,c,3),Port(9,'ϕ',4)],{a:'α'},b).state,'competing')
            self.assertEqual(complete(e,[Port(9,c,3,context='different')],{a:'α'},b).state,'missing')
            self.assertEqual(complete(e,[Port(9,c,3)],{a:'ϕ'},b).state,'mismatch')
    def test_disjoint(self):
        from semantic_math.completion import assess_scope,Restriction
        for flag in ('denied','hypothetical','pending','conflict'):
            self.assertEqual(assess_scope({3},[Restriction(flag,{4})]),'clear')
            self.assertEqual(assess_scope({3},[Restriction(flag,{3})]),flag)
            self.assertEqual(assess_scope({3},[Restriction(flag,None)]),flag)
        self.assertEqual(assess_scope({3},[Restriction('hypothetical',{3})],{'hypothetical'}),'qualified')
        self.assertEqual(assess_scope({3},[Restriction('conflict',{3})],{'conflict'}),'conflict')

class Reconciliation(unittest.TestCase):
    source='The board could save 200 dollars if the contract changed.'
    def test_qualified(self):
        z=read(self.source,'How much could the board save if the contract changed?')
        self.assertEqual(z.reply.a,'200 dollars')
        self.assertEqual(z.metrics['resolution8']['reach'],'qualified')
    def test_unqualified(self):
        z=read(self.source,'How much did the board save?')
        self.assertNotEqual(z.reply.status,'guess')
    def test_different_condition(self):
        z=read(self.source,'How much could the board save if the market closed?')
        self.assertNotEqual(z.reply.status,'guess')
    def test_other_clause(self):
        z=read('Mira, who did not win the race, published a history of Rome in 1998.','When was the history of Rome published?')
        self.assertEqual(z.reply.a,'1998')
        self.assertEqual(z.metrics['resolution8']['reach'],'clear')
    def test_might(self):
        self.assertNotEqual(read('Mira might repair the clock.','Who repaired the clock?').reply.status,'guess')
    def test_signed_source(self):
        self.assertNotEqual(read('Nina did not paint the fence.','Who painted the fence?').reply.status,'guess')
    def test_signed_core(self):
        from semantic_math.completion import complete,Frame,Port
        from semantic_math.truth import Literal,atom
        frame=Frame(5,'op:event',(('p','e'),('agent','a')),(('x',7),))
        d=Literal(atom('op:event',p='e',agent='a'),False)
        self.assertEqual(complete(frame,[Port(7,'b',5)],{'p':'e'},'x',[('reading',d)]).state,'conflict')
        self.assertEqual(complete(frame,[Port(7,'b',5)],{'p':'e'},'x',[('outside',d)]).state,'supported')

class ScopeTransfer(unittest.TestCase):
    def test_transfer_requires_identity(self):
        from semantic_math.completion import may_restrict,Restriction
        a=(1,4);b=(2,4)
        for marks,pred,native in [([Restriction('denied',{a})],{b},{a}),
                 ([Restriction('denied',None)],{a},{a}),([Restriction('denied',{a})],{a},{b}),
                 ([Restriction('hypothetical',{a})],{a,b},{a}),([Restriction('denied',{a})],{a},set())]:
            self.assertFalse(may_restrict(marks,pred,native))
        self.assertTrue(may_restrict([Restriction('denied',{a})],{a},{a}))
        self.assertFalse(may_restrict([Restriction('denied',{a})],{a},{a},{'denied'}))
    def test_scope_disjoint_negation(self):
        z=read('Nina repaired the motor but did not paint the gate.','Who repaired the motor?')
        self.assertEqual(z.reply.a,'Nina')
        self.assertNotEqual(read('Nina repaired the motor but did not paint the gate.','Who painted the gate?').reply.status,'guess')
