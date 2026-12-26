import unittest
from cemm_sapiens.discourse_joint import Candidate,unify,assignment,container_target,subgroup
class ParticipantAtoms(unittest.TestCase):
    def setUp(self):
        self.d=(Candidate('a','r',human=True),Candidate('b','r',human=True),
                Candidate('c','r',plural=True),Candidate('d','r'))
    def test_person_number(self):
        self.assertEqual([c.ident for c in unify(self.d,True,False,set())],['a','b'])
        self.assertEqual([c.ident for c in unify(self.d,False,False,set())],['d'])
        self.assertEqual([c.ident for c in unify(self.d,False,True,set())],['c'])
    def test_reopen(self):
        raw=unify(self.d,True,False,{'u'})
        self.assertEqual(len(raw),2)
        for i,j in (('a','b'),('b','a')):
            typed={i:[({'u'},'s')],j:[({'v'},'t')]}
            self.assertEqual(unify(self.d,True,False,{'u'},typed)[0].ident,i)
            typed[j].append(({'u'},'y'))
            self.assertEqual(len(unify(self.d,True,False,{'u'},typed)),2)
        self.assertEqual(raw,unify(self.d,True,False,{'u'}))
    def test_coreference(self):
        d={'a':self.d[:1],'b':self.d[:2]}
        self.assertEqual(assignment(d,distinct=[('a','b')])[0]['b'].ident,'b')
        self.assertEqual(assignment(d,reflexive=[('a','b')])[0]['b'].ident,'a')
        self.assertFalse(assignment(d,reflexive=[('a','b')],distinct=[('a','b')]))
        self.assertEqual(len(assignment(d)),2)
        self.assertFalse(assignment(d,limit=1))
    def test_containment(self):
        edges=[('x',1,1,1),('y',1,0,1)]
        self.assertEqual(container_target(edges,portable=True),'x')
        self.assertFalse(container_target(edges,portable=False))
        self.assertFalse(container_target(edges+[('z',1,1,1)],portable=True))
    def test_partitive(self):
        self.assertEqual(subgroup(3,[('x',5),('y',1)]),'x')
        self.assertFalse(subgroup(4,[('y',1)]))
        self.assertFalse(subgroup(2,[('x',5),('y',2)]))

from cemm_sapiens import Sapiens

class SourceBoundReferences(unittest.TestCase):
    def roles(self,c,op):
        v=c.current
        return {p:v.display(x) for claim in v.claims if claim.op==op for p,x in claim.roles}

    def test_retrospective_and_withdrawal(self):
        q='Who smiled?'
        for person,expected in [('Ada','Jo'),('Jo','Ada')]:
            c=Sapiens().read('Ada met Jo. She smiled.',source='start')
            self.assertEqual(set(c.decide(q).alternatives),{'Ada','Jo'})
            c.read(person+' is a boy.',source='later')
            d=c.decide(q)
            self.assertEqual(d.value,expected)
            self.assertTrue(c.verify(q,d))
            self.assertTrue({'start','later'}<=set(d.evidence))
            c.retract('later')
            self.assertFalse(c.verify(q,d))
            self.assertIsNone(c.decide(q).value)
    def test_incompatible_reference(self):
        c=Sapiens().read('A stone fell. He smiled.')
        self.assertFalse(self.roles(c,'smile'))
        c=Sapiens().read('Ada slept. She smiled. Ada was a boy.')
        self.assertFalse(self.roles(c,'smile'))
    def test_personal_role_constraints(self):
        c=Sapiens().read('The girl saw herself.')
        self.assertEqual(self.roles(c,'see'),{'actor':'girl','item':'girl'})
        c=Sapiens().read('The boy met the girl. She thanked him.')
        self.assertEqual(self.roles(c,'thank'),{'actor':'girl','item':'boy'})
        c=Sapiens().read('Ada and Jo walked home. They laughed.')
        self.assertEqual(self.roles(c,'laugh')['actor'],self.roles(c,'walk')['actor'])
    def test_event_anchoring(self):
        c=Sapiens().read('Maya poured milk into a jar and carried it to her father. Her father thanked her.')
        self.assertEqual(self.roles(c,'carry')['item'],'jar')
        self.assertEqual(self.roles(c,'thank')['item'],'Maya')
        c=Sapiens().read('Ali made a boat out of paper. He set it on the water.')
        roles=self.roles(c,'set')
        self.assertEqual((roles['actor'],roles['item']),('Ali','boat'))
    def test_nested_owner_and_group(self):
        c=Sapiens().read("A few drops of rain landed on June's nose. She put on her raincoat and ran down the hill.")
        self.assertEqual(self.roles(c,'put')['actor'],'June')
        self.assertEqual(self.roles(c,'run')['actor'],'June')
        c=Sapiens().read('Omar planted three seeds in a pot. Only two of them grew. He kept the pot.')
        fields=self.roles(c,'grow')
        self.assertEqual((fields['actor/group'],fields['amount']),('seeds','2'))
        self.assertNotEqual(fields['actor'],fields['actor/group'])
        self.assertEqual(self.roles(c,'keep')['actor'],'Omar')

    def test_homonymous_class_evidence(self):
        c=Sapiens().read('Mia is a girl. Jo is a girl. Mia carried a book. Jo carried a bag. She smiled.')
        d=c.decide('Who smiled?')
        self.assertIsNone(d.value)
        self.assertEqual(set(d.alternatives),{'Mia','Jo'})

class RoleFocus(unittest.TestCase):
    def test_prospective_participant(self):
        # A potential beneficiary is less focal than the event's agent.
        # An actual recipient stays in contention. Gender can reverse focus.
        actor=Candidate('x','r',human=True,origin='actor')
        purpose=Candidate('y','r',human=True,origin='to',prospective=True)
        recipient=Candidate('y','r',human=True,origin='to')
        def choices(options,facts=None):
            focus=unify(options,True,False,{'u'},facts)
            return {row['actor'].ident for row in assignment({'actor':focus})}
        self.assertEqual(choices([actor,purpose]),{'x'})
        self.assertEqual(choices([purpose,actor]),{'x'})
        self.assertEqual(choices([actor,recipient]),{'x','y'})
        self.assertEqual(choices([actor,purpose],{'x':[({'v'},'s')]}),{'y'})

    def test_transport_after_transfer(self):
        c=Sapiens().read('Ravi drew a circle for Mike. He put it in a box.',source='project')
        c.read('A lady gave him a label.',source='transfer')
        c.read('Ravi put it on the box.',source='result')
        v=c.current
        actor,recipient,item=[(v.display(dict(row.roles)[port])) for row,port in
                               zip(v.claims[-3:],('actor','to','item'))]
        self.assertEqual((actor,recipient,item),('Ravi','Ravi','label'))
        self.assertIn('transfer',{e.source for e in v.claims[-1].proof})
        c.retract('transfer')
        v=c.current
        self.assertNotEqual(v.display(dict(v.claims[-1].roles)['item']),'label')

class ProjectionTests(unittest.TestCase):
    def test_presupposition_only(self):
        from cemm_sapiens.discourse_joint import accessible
        for np,answer in [('her gloves',True),('some gloves',False),('the gloves',True)]:
            v=Sapiens().read('Linda might wash '+np+'.').current
            c=v.claims[0]
            self.assertEqual(c.phase,'hypothetical')
            self.assertIs(accessible(v,c,'item'),answer)
            self.assertFalse(any(t[0]==c.uid for t in v.transitions))
    def test_possessed_patient_preserves_reference(self):
        c=Sapiens().read('Linda might wash her gloves. Ben found them.')
        q='Who found the gloves?'
        d=c.decide(q)
        self.assertEqual(d.value,'Ben')
        self.assertTrue(c.verify(q,d))
        self.assertIsNone(c.decide('Who washed the gloves?').value)
