import unittest
from cemm_sapiens import BeliefKernel,Epistemic
from cemm_sapiens.joint import Option,consensus
class Cut(unittest.TestCase):
    def setUp(self):
        self.k=k=BeliefKernel()
        self.a,self.b,self.y=[k.new_entity(n) for n in 'aby']
        k.teach_schema('f','op',('x','y'),preconditions=(('r','x','y'),),
                       effects=(('z','x','y'),),source='source')
        self.domains={'i':[Option('x',i) for i in (self.a,self.b)],'j':[Option('y',self.y)]}
        self.options={'x':{self.a:.01,self.b:.99},'y':self.y}
    def test_joint_execution(self):
        k=self.k
        k.add_state('r',self.a,self.y)
        k.propose_event('op',self.options,commit=True)
        self.assertFalse(k.events)
        k.add_state('r',self.b,self.y,polarity=-1)
        rows=k.reconcile('op',self.domains)
        self.assertEqual([r.status for r in rows],['viable','opposed'])
        self.assertFalse(k.events)
        answers=k.propose_event('op',self.options,commit=True,epistemic=Epistemic.OBSERVED)
        self.assertEqual(dict(answers[0].roles)['x'],self.a)
        self.assertEqual(k.events[0].roles['x'],self.a)
        self.assertEqual(k.state('z',self.a)[0][0],self.y)
        self.assertFalse(k.state('z',self.b))
    def test_no_commit_on_missing_port_or_tie(self):
        self.k.propose_event('op',{'x':self.a},commit=True)
        self.k.propose_event('other',self.options,commit=True)
        self.assertFalse(self.k.events)
    def test_denied_event_or_guard_has_no_effect(self):
        for x,polarity in ((self.a,1),(self.b,-1)):
            self.k.add_state('r',x,self.y,polarity=polarity)
            self.k.add_event('op',{'x':x,'y':self.y},polarity=-polarity)
            self.assertFalse(self.k.state('z',x))
    def test_time_and_conflict(self):
        k=self.k
        k.add_state('r',self.a,self.y,time=1,end=2)
        k.add_state('r',self.b,self.y,time=1,polarity=-1)
        self.assertTrue(consensus(k.reconcile('op',self.domains,time=1)))
        self.assertIsNone(consensus(k.reconcile('op',self.domains,time=3)))
        k.add_state('r',self.b,self.y,time=1)
        self.assertIsNone(consensus(k.reconcile('op',self.domains,time=1)))
    def test_epistemic(self):
        self.k.add_state('r',self.a,self.y,epistemic=Epistemic.PREDICTED)
        self.k.add_state('r',self.b,self.y,epistemic=Epistemic.DENIED)
        self.assertEqual([r.status for r in self.k.reconcile('op',self.domains)],['pending','opposed'])
