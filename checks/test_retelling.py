from unittest import TestCase
from dataclasses import replace
from cemm_sapiens.retelling import Scene,Clause,choose,protagonist,fuse

class PlanningAtoms(TestCase):
    def test_motivation_before_outcome(self):
        a=Scene('a',goals=frozenset({('x','y')}))
        b=Scene('b',participants=frozenset('xyz'))
        c=Scene('c',outcomes=frozenset({('x','y')}))
        self.assertEqual(choose([a,b,c],2),(a,c))
        self.assertNotEqual(choose([c,b,a],2),(c,a))
    def test_transition_and_cause(self):
        a=Scene('a',writes=frozenset({('r','x','i')}))
        b=Scene('b',participants=frozenset('xyz'))
        c=Scene('c',writes=frozenset({('r','x','j')}))
        self.assertEqual(choose([a,b,c],2),(a,c))
        d=Scene('d',explanations=frozenset({'a'}))
        self.assertEqual(choose([a,b,d],2),(a,d))
    def test_actors_and_ties(self):
        a=Scene('a',participants=frozenset('xy'),actors=frozenset('x'))
        b=replace(a,key='b')
        self.assertEqual(protagonist([a,b]),'x')
        self.assertIsNone(protagonist([a,replace(b,actors=frozenset('y'))]))
    def test_fusion_guard(self):
        a=Clause('x',('actual',),1,2,True)
        def merge(b):return fuse('A p.','B q.',a,b,'+')
        self.assertEqual(merge(a),'A p + q.')
        for changes in [dict(actor='z'),dict(signature=('possible',)),
                        dict(safe=False),dict(predicate_start=3)]:
            self.assertIsNone(merge(replace(a,**changes)))
    def test_bounds(self):
        scenes=[Scene(str(i)) for i in range(120)]
        result=choose(scenes,2)
        self.assertEqual(len(set(result)),2)
        self.assertEqual(choose([],2),())

class SourceAtoms(TestCase):
    def test_independent_span_replay(self):
        from cemm_sapiens.retelling import replay_text
        names={'a':'X m.','b':'T p.','c':'X q.'}
        edit=dict(record='a',span=[0,1],start=0,end=1,name='X')
        proof=[dict(record='b',span=[0,4],edits=[edit],join='',point=0),
               dict(record='c',span=[0,4],edits=[],join='+',point=0)]
        def replay(ok=True,cut=2):return replay_text(proof,names,lambda *_:ok,lambda *_:cut)
        self.assertEqual(replay(),['X p + q.'])
        self.assertIsNone(replay(False))
        self.assertIsNone(replay(cut=0))
        edit['name']='Y'
        self.assertIsNone(replay())

class NarrativeTest(TestCase):
    def test_provenance_and_compression(self):
        from cemm_sapiens import Sapiens
        from copy import deepcopy
        c=Sapiens().read('Nora read a book. Nora ate an apple.',source='book')
        r=c.summarize()
        self.assertEqual(r['text'],'Nora read a book and ate an apple.')
        self.assertTrue(c.verify_summary(r))
        for k,v in [('join','or'),('span',[1,18]),('source','outside')]:
            wrong=deepcopy(r);wrong['evidence'][-1][k]=v
            self.assertFalse(c.verify_summary(wrong))
        c.current.k._event_index['r1.0'].roles['actor']='obsolete'
        self.assertFalse(c.verify_summary(r))
    def test_safety_and_open_request(self):
        from cemm_sapiens import Sapiens
        from cemm_sapiens.retelling import requested
        c=Sapiens().read('Nora read a book. Nora did not eat an apple.',source='book')
        q='What happened in the story?'
        d=c.decide(q)
        self.assertTrue(c.verify(q,d))
        self.assertIn('did not',d.value)
        self.assertEqual(d.value,c.summarize()['text'])
        self.assertEqual(d.route,'retelling')
        self.assertFalse(c.verify(q,replace(d,value='invented')))
        for name in ['What happened to Nora?','What happened in the kitchen?',
                     'What happened first?', 'What happened next?']:
            self.assertFalse(requested(c.current,name))
        c.retract('book')
        self.assertFalse(c.verify(q,d))
        self.assertIsNone(c.decide(q).value)
    def test_named_origin_dependency(self):
        from cemm_sapiens import Sapiens
        c=Sapiens().read('Nora smiled.',source='one')
        c.read('She bought a book.',source='two')
        summary=c.summarize(limit=1)
        self.assertTrue(c.verify_summary(summary))
        self.assertIn('Nora',summary['text'])
        if summary['records']==['r2']:
            self.assertTrue(summary['evidence'][0]['edits'])
            self.assertEqual(set(summary['sources']),{'one','two'})
        c.retract('one')
        self.assertFalse(c.verify_summary(summary))
    def test_explicit_cause_dominates_disconnected_action(self):
        from cemm_sapiens import Sapiens
        c=Sapiens().read('A truck stopped because the goat was in the way. Lily smiled.',source='book')
        s=c.summarize(1)
        self.assertIn('because',s['text'])
        self.assertTrue(c.verify_summary(s))

class NarrativeClosure(TestCase):
    def test_antecedent_requirement(self):
        i=Scene('1')
        j=Scene('2',participants=frozenset('xyz'),requirements=(frozenset({'1'}),))
        k=Scene('3',participants=frozenset('xyz'),requirements=(frozenset({'2'}),))
        self.assertEqual(choose((i,j,k),2),(i,j))

class StoryGraph(TestCase):
    def test_observed_endpoints(self):
        from cemm_sapiens.retelling import trajectory
        a=Scene('a',writes=frozenset({('r','x','i')}),goals=frozenset({('x','z')}))
        b=Scene('b',writes=frozenset({('r','x','j')}),outcomes=frozenset({('x','z')}))
        self.assertEqual([edge['kind'] for edge in trajectory([a,b])],['goal_match','change'])
        u=Scene('u',writes=a.writes|b.writes)
        self.assertEqual(trajectory([a,u]),[])
    def test_live_goal_chain_and_retraction(self):
        from cemm_sapiens import Sapiens
        c=Sapiens().read('Nora wanted the drum.',source='wish')
        c.read('Nora bought the drum.',source='purchase')
        c.read('Lily laughed.',source='other')
        s=c.summarize()
        self.assertTrue(c.verify_summary(s))
        self.assertIn('goal_match',[arc['kind'] for arc in s['arcs']])
        self.assertEqual(s['protagonist'],'Nora')
        c.retract('purchase')
        self.assertFalse(c.verify_summary(s))
        self.assertFalse(c.summarize()['arcs'])

class ContextGaps(TestCase):
    def test_unbound_object_after_explicit_subject(self):
        from cemm_sapiens import Sapiens
        from cemm_sapiens.retelling import _dangling
        c=Sapiens().read('Nora dropped a ball. John picked it up and kicked it.')
        view=c.current
        book=view.k.account('r2')
        self.assertTrue(_dangling(view,book) or any(r['role']=='item' for r in book['references']))
        c.read('John gave it to Nora.')
        summary=c.summarize()
        self.assertIn('ball',summary['text'])
        self.assertTrue(c.verify_summary(summary))
