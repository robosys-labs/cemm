import unittest
from fractions import Fraction
from engine import Machine, BUILTINS,edge
from example import scene,story
from questions import ask
from language import read,memory,ids,tokenize,context
from primitives import RoleMemory

class Foundation(unittest.TestCase):
    def setUp(self):self.m=scene()
    def test_distinct_addresses(self):
        v=self.m.view(14)
        self.assertEqual(v.find('owner','obi'),['ball','car','house'])
        self.assertEqual(v.ask('obi','height').value,'182 cm')
        self.assertEqual(v.ask('obi','complexion').value,'dark')
        self.assertEqual(v.ask('house','location').value,'Enugu')
        for x in ('car','ball','obi'):
            self.assertEqual(v.ask(x,'location').status,'stale')
            self.assertIsNone(v.ask(x,'location').value)
        self.assertEqual(v.ask('obi','resident').status,'unknown')
        self.assertEqual(v.ask('obi','location').last[0].value,'Lagos')
    def test_no_backwards_knowledge(self):
        m=self.m
        n=m.fact('obi','location','Kaduna',at=13,until=16)
        j=m.fact('obi','location','Jos',at=3)
        self.assertEqual(m.view(14).ask('obi','location').value,'Kaduna')
        self.assertIsNone(m.view(14,n-1).ask('obi','location').value)
        self.assertEqual(m.view(3).ask('obi','location').value,'Jos')
        self.assertEqual([e['recorded'] for e in m.view(14).timeline('obi','location')][-2:],[j,n])
        self.assertIsNone(m.view(16).ask('obi','location').value)
    def test_no_teleport(self):
        m=self.m
        m.fact('car','location','Lagos',at=1,until=16)
        m.propose('move',dict(actor='obi',to='Jos'),at=14)
        v=m.view(14)
        self.assertEqual([v.ask(s,'location').value for s in ('obi','house','car','ball')],['Jos','Enugu','Lagos',None])
    def test_source_is_not_subject(self):
        m=self.m
        n=read(m,'X says Obi is in Abuja',14,verified=True,origin='p')[0]
        e=m.record(n)
        self.assertEqual((e['source'],e['roles']['subject'],e['verified']),('X','obi',False))
        x=m.view(14).ask('obi','location')
        self.assertEqual((x.status,x.value),('claimed',None))
        self.assertEqual(m.view(14,source='X').ask('obi','location').value,'Abuja')
        with self.assertRaises(PermissionError):m.withdraw(n)
        m.withdraw(n,'X')
        self.assertEqual(m.view(14).ask('obi','location').status,'stale')
        self.assertEqual(m.view(14,n).ask('obi','location').status,'claimed')
    def test_reports_never_promote_themselves(self):
        m=self.m
        for k in range(40):
            m.fact('obi','location','Abuja',source='copy'+str(k),origin='one',at=14)
        self.assertEqual(m.view(14).ask('obi','location').status,'claimed')
        m.fact('obi','location','Abuja',source='B',origin='two',at=14)
        x=m.view(14).ask('obi','location')
        self.assertEqual((x.status,x.value),('corroborated',None))
        m.fact('obi','location','Calabar',source='C',at=14)
        self.assertEqual(m.view(14).ask('obi','location').status,'disputed')
        m.fact('obi','location','Jos',source='verified-site',verified=True,at=14)
        x=m.view(14).ask('obi','location')
        self.assertEqual(x.value,'Jos')
        self.assertEqual(len(x.reports),42)
    def test_superseded_report(self):
        m=Machine()
        for k in ('p','q','x'):m.entity(k,k)
        m.fact('x','owner','p',source='R',at=0)
        m.fact('x','owner','q',source='R',at=1)
        self.assertEqual([w.value for w in m.view(2).ask('x','owner').reports],['q'])
    def test_episodic_inference_requires_matched_lag_and_origin(self):
        m=self.m
        self.assertEqual(m.view(14).estimate('obi','location',14),(2,4,Fraction(3,8)))
        m=Machine()
        for i,b in enumerate([True,False,False,True,False,False]):
            m.episode('location',14,b,'episode-'+str(i),through=-1)
        for _ in range(50):m.episode('location',14,True,'episode-0',through=-1)
        m.episode('location',14,True,'future',through=15)
        v=m.view(14)
        self.assertEqual(v.retention('location',14),(2,4,Fraction(3,8)))
        self.assertIsNone(v.retention('location',13)[2])
        self.assertIsNone(v.ask('obi','location').value)
        m.episode('location',14,False,'episode-0',through=-1)
        self.assertEqual(m.view(14).retention('location',14)[:2],(1,4))
    def test_coincident_dispute_and_negative_guard(self):
        m=self.m
        m.fact('ball','damaged','yes',at=1,positive=False)
        d=m.give('obi','ball','ada',at=2,guard=['ball','damaged','yes',False])
        self.assertEqual(m.view(3).ask('ball','owner').value,'ada')
        m.fact('ball','damaged','yes',at=1)
        v=m.view(3)
        self.assertEqual(v.ask('ball','damaged').status,'disputed')
        self.assertEqual(v.decisions[d].phase,'held')
        self.assertEqual(v.ask('car','owner').value,'obi')
    def test_negative_does_not_erase_other_values(self):
        m=self.m
        m.fact('ball','owner','ada',positive=False,at=1)
        self.assertEqual(m.view(2).ask('ball','owner').value,'obi')
        m.fact('ball','owner','obi',positive=False,at=2)
        self.assertEqual(m.view(2).ask('ball','owner').status,'denied')
    def test_no_missing_as_false(self):
        m=self.m
        d=m.give('obi','ball','ada',at=2,guard=['ball','damaged','yes',False])
        self.assertEqual(m.view(3).decisions[d].phase,'held')
        with self.assertRaises(ValueError):m.give('obi','ball','ada',at=2,guard=['ball','paid','yes','false'])
    def test_nested_guard_proof(self):
        m=self.m
        g={'all':[['$item','owner','$actor'],{'any':[['ball','paid','yes'],['ball','waiver','yes']]}]}
        k=m.give('obi','ball','ada',at=2,guard=g)
        n=m.fact('ball','waiver','yes',at=1)
        other=m.fact('ball','paid','yes',at=1)
        self.assertIn(other,m.view(4).decisions[k].deps)
        m.withdraw(other)
        self.assertIn(n,m.view(4).decisions[k].deps)
        m.withdraw(n)
        self.assertEqual(m.view(4).decisions[k].phase,'held')
    def test_noninterference_and_idempotent_grants(self):
        m=self.m
        m.fact('ball','owner','obi',at=1,source='X',guard=['ball','owner','obi'])
        for _ in range(2):m.give('obi','ball','ada',at=1)
        self.assertEqual(m.view(1).ask('ball','owner').value,'ada')
    def test_atomic_driver_and_vehicle(self):
        m=self.m
        trip=m.propose('drive',dict(actor='obi',item='car',to='Abuja'),at=2)
        n=m.propose('move',dict(actor='obi',to='Jos'),at=2)
        v=m.view(2)
        self.assertEqual(v.decisions[trip].phase,'held')
        self.assertIsNone(v.ask('car','location').value)
        m.withdraw(n)
        v=m.view(2)
        for k in ('car','obi'):
            self.assertEqual(v.ask(k,'location').value,'Abuja')
            self.assertEqual(v.inverse(k,'location','Abuja')[0]['id'],trip)
    def test_no_branch_join(self):
        m=self.m
        m.give('obi','ball','ada',at=3,branch={'case':'A'})
        m.give('obi','car','ada',at=3,branch={'case':'B'})
        for branch in ({},{'case':'A'},{'case':'B'}):
            v=m.view(3,branch=branch)
            self.assertFalse(v.join(('ball','owner','ada'),('car','owner','ada')))
            self.assertEqual(len(v.find('owner','ada')),int(bool(branch)))
        self.assertEqual(m.view(3,branch={'case':'B'}).ask('car','owner').status,'assumed')
        self.assertEqual(len(m.view(3).find('owner','obi')),3)
    def test_multivalued_and_reverse(self):
        m=self.m
        m.relate('obi','knows','ada',at=1)
        m.relate('obi','knows','car',at=1)
        m.relate('obi','knows','car',positive=False,at=2)
        self.assertEqual(len(m.view(1).links('knows',subject='obi')),2)
        self.assertEqual(m.view(3).links('knows',other='ada')[0][:2],('obi','ada'))
        self.assertEqual(len(m.view(3).links('knows')),1)
    def test_join_and_inverse(self):
        m=self.m
        d=m.give('obi','ball','ada',at=1)
        m.give('ada','ball','obi',at=3)
        v=m.view(4)
        self.assertEqual(len(v.inverse('ball','owner','obi')),2)
        inv=v.inverse('ball','owner','ada')[0]
        self.assertEqual((inv['id'],inv['recovered'],inv['roles']['actor'],inv['prior'][1]),
                         (d,{'item':'ball','to':'ada'},'obi','obi'))
        z=v.join(('?asset','owner','?who'),('?who','height','182 cm'),('?asset','location','Enugu'))
        self.assertEqual(z[0][0],{'?asset':'house','?who':'obi'})
        self.assertEqual(len(z),1)
    def test_schema_learned_equals_native(self):
        for op in ('give','zup'):
            m=scene()
            m.teach('zup',**BUILTINS['give'])
            m.fact('ball','available','yes',positive=False,at=1)
            d=m.propose(op,dict(actor='obi',item='ball',to='ada'),at=3)
            self.assertIn('availability',m.view(4).decisions[d].reasons)
    def test_unresolved_operation_and_operand(self):
        m=self.m
        d=m.propose('pel dor',dict(actor='obi',item='ball',to=None),at=3)
        lesson=m.teach('pel dor',**BUILTINS['give'])
        self.assertIn('missing to',m.view(3).decisions[d].reasons)
        n=m.complete(d,to='ada')
        m=Machine.load(m.dump())
        x=m.view(4).ask('ball','owner')
        self.assertEqual(x.value,'ada')
        self.assertTrue({d,lesson,n}<=set(x.proof))
        m.withdraw(lesson)
        self.assertEqual(m.view(4).ask('ball','owner').value,'obi')
        self.assertEqual(m.view(4,n).ask('ball','owner').value,'ada')
    def test_contract_dispute(self):
        m=self.m
        m.propose('pel',dict(actor='obi',item='ball',to='ada'),at=3)
        m.teach('pel',**BUILTINS['give'])
        n=m.teach('pel',**BUILTINS['lend'])
        self.assertEqual(m.view(3).ask('ball','owner').value,'obi')
        m.withdraw(n)
        self.assertEqual(m.view(3).ask('ball','owner').value,'ada')
    def test_visual_history_is_recomputed(self):
        m,doc=story()
        frames=doc['frames']
        self.assertEqual(len(frames),10)
        self.assertEqual([f['nodes'][2]['facts'][0]['value'] for f in frames[6:8]],['Ada','Obi'])
        self.assertEqual([f['nodes'][0]['facts'][0]['status'] for f in frames[-2:]],['assumed','corroborated'])
        self.assertEqual(m.view(14).ask('ball','custodian').value,'ada')
    def test_observations_change_estimate_but_not_fact(self):
        m=Machine()
        m.entity('p','Person')
        m.fact('p','location','L',at=0,origin='start')
        m.fact('p','location','L',at=14,origin='start')
        self.assertIsNone(m.view(15).estimate('p','location',14)[2])
        m.fact('p','location','L',at=20,origin='visit2')
        n=m.fact('p','location','K',at=34,origin='visit3')
        self.assertIsNone(m.view(30).estimate('p','location',14)[2])
        self.assertEqual(m.view(48).estimate('p','location',14),(0,1,Fraction(1,3)))
        self.assertIsNone(m.view(48).ask('p','location').value)
        m.withdraw(n)
        self.assertIsNone(m.view(48).estimate('p','location',14)[2])
    def test_four_states(self):
        m=self.m
        self.assertEqual(m.view(2).truth('car','red','yes'),(False,False))
        n=m.fact('car','red','yes',at=2)
        self.assertEqual(m.view(2).truth('car','red','yes'),(True,False))
        m.fact('car','red','yes',at=2,positive=False)
        self.assertEqual(m.view(2).truth('car','red','yes'),(True,True))
        m.withdraw(n)
        self.assertEqual(m.view(2).truth('car','red','yes'),(False,True))
    def test_guard_cross_product(self):
        # 4 states per premise x 3 premises x 8 polarity patterns.
        from itertools import product
        states=[(),(True,),(False,),(True,False)]
        for values in product(states,repeat=3):
            for signs in product([True,False],repeat=3):
                m=Machine()
                m.entity('x','Item')
                atoms=[]
                expected=[]
                for i,(vals,sign) in enumerate(zip(values,signs)):
                    for b in vals:m.fact('x',str(i),'yes',at=0,positive=b)
                    atoms.append(['x',str(i),'yes',sign])
                    expected.append(vals==(sign,))
                m.fact('x','granted','yes',at=1,guard={'all':[atoms[0],{'any':atoms[1:]}]})
                self.assertEqual(m.view(1).ask('x','granted').value=='yes',
                                 expected[0] and any(expected[1:]),(values,signs))
    def test_six_hundred_reversible_transfers(self):
        m=Machine()
        for k in ('a','b','item'):m.entity(k,k)
        m.fact('item','owner','a',at=0)
        events=[m.give('ab'[i%2],'item','ba'[i%2],at=i+1) for i in range(600)]
        v=m.view(600)
        self.assertEqual(v.ask('item','owner').value,'a')
        self.assertEqual(len(v.inverse('item','owner','a')),301)
        self.assertEqual(len(v.ask('item','owner').proof),601)
        m.withdraw(events[300])
        w=Machine.load(m.dump()).view(600)
        self.assertEqual(w.decisions[events[301]].phase,'held')
        self.assertEqual(w.decisions[events[302]].phase,'applied')
        self.assertEqual(len(w.ask('item','owner').proof),599)
        self.assertEqual(v.ask('item','owner').proof,m.view(600,v.asof).ask('item','owner').proof)
