from unittest import TestCase
from cemm_sapiens import Sapiens,QueryPlan
from cemm_sapiens.meaning import Proposition,window,scoped,invalidated,observations,links,predicate_span

class Mechanisms(TestCase):
    def test_actor_and_incident(self):
        v=Sapiens().read('Ada put a bag in a box. Tom put a coin in a cup.').current
        def event(actor):
            return Proposition('put',(('actor',v.names[actor][0]),('location',v.names['box'][0]),('item','?answer')))
        self.assertEqual(len(v.k.solve(event('ada').plan('?answer'))),1)
        self.assertFalse(v.k.solve(event('tom').plan('?answer')))
    def test_loss(self):
        m=Proposition('x',(('actor','a'),('item','?answer')))
        self.assertTrue(m.covered(m.lower()))
        for i in range(3):
            self.assertFalse(m.covered(m.lower()[:i]+m.lower()[i+1:]))
        self.assertFalse(m.covered((('event','?event','x'),('role','?other','actor','a'),m.lower()[-1])))
    def test_dependencies(self):
        s={'f':[dict(records=['r1','r3'])],'g':[dict(records=['r4'])]}
        self.assertTrue(invalidated([s],{'r3'}))
        self.assertEqual(list(s),['g'])
    def test_late_evidence(self):
        c=Sapiens().read('Ada nalled a cup to Ben.',source='one')
        self.assertFalse(observations(c.current,c.language))
        c.read('After that Ben had the cup and Ada did not.',source='two')
        r=observations(c.current,c.language)['r1.0'][0]
        self.assertIn(('owner','item','to'),r['effects'])
        self.assertEqual(r['sources'],['one','two'])
    def test_scope(self):
        v=Sapiens().read('Ben thought the coin was in the cup. The coin was in the box.').current
        for ctx,val in [('ben','cup'),('','box')]:
            self.assertEqual(v.display(v.k.solve(QueryPlan(('?v',),(('state',scoped(ctx,'location'),v.names['coin'][0],'?v'),)))[0].value),val)
    def test_boundary(self):
        v=Sapiens().read('The ball was blue. Ada painted the ball green. Ada painted the ball red.').current
        last=next(c for c in v.claims if c.op=='paint' and c.time==3)
        for cut,expect in [('before','green'),('after','red')]:
            plan=QueryPlan(('?v',),window('color',v.names['ball'][0],'?v',cut,(('stamp',last.uid,'?boundary'),)))
            self.assertEqual([v.display(x.value) for x in v.k.solve(plan)],[expect])
    def test_links(self):
        v=Sapiens().read('Ada opened the door because Tom knocked.').current
        self.assertEqual(list(links(v.claims,None,False)),[])
        self.assertEqual(next(links(v.claims,1,False))[0].op,'knock')
    def test_span(self):
        l=Sapiens().language
        w=tuple(w for ch in l.lexicon.chunks('She found a bag and gave it to him.') for w in ch)
        self.assertNotIn('gave',[w[i].form for i in predicate_span(w,2)])
    def test_kernel_roundtrip(self):
        import json
        from cemm_sapiens import BeliefKernel
        c=Sapiens().read('Ada put a ring in a cup. Ada put the cup in a box. Ada had five beads.')
        saved=json.loads(json.dumps(c.nucleus.export()))
        other=BeliefKernel.load(saved)
        plan=QueryPlan(('?container',),(('enclosed','location',c.current.names['ring'][0],'?container'),))
        self.assertEqual(other.solve(plan),c.nucleus.solve(plan))
        self.assertEqual(other.scalars,c.nucleus.scalars)
        self.assertTrue(other.scalars)
