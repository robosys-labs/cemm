import unittest
from cemm_sapiens.incidence import project,bearer,ordered,unique_head

class Atoms(unittest.TestCase):
    def test_obligations(self):
        p=dict(x='a',y='b',z='c')
        r=project(p,{'x':('a',),'z':('c',)},'y')
        self.assertTrue(r.matches(p))
        self.assertFalse(r.matches(dict(x='a',y='b')))
        self.assertIsNone(project(p,{'x':('a',),'z':()},'y'))
        self.assertIsNone(project(p,{'x':('a',)},'x'))
    def test_asymmetric(self):
        p={'x':'a','x/extent':'b','y':'c'}
        r=project(p,{'x':('b',)},'y')
        self.assertTrue(r.matches(p))
        self.assertFalse(r.matches({'x/extent':'b','y':'c'}))
        self.assertIsNone(project({'x':'a','x/content':'b','y':'c'},{'x':('b',)},'y'))
        self.assertIsNone(project(p,{'x/extent':('a',)},'y'))
    def test_orientation(self):
        self.assertNotEqual(ordered('a',2),ordered('b',2))
        self.assertIsNone(ordered('a',None))
        self.assertEqual(bearer('x','k','t',{'k'}),('t','x'))
        self.assertIsNone(bearer('x','z','t',{'k'}))
        self.assertIsNone(bearer('x','k','x',{'k'}))
    def test_head_must_be_unique(self):
        self.assertEqual(unique_head([1,3],[1],True),3)
        self.assertIsNone(unique_head([1,3],[],True))
        self.assertIsNone(unique_head([1,3],[1],False))

class CandidateAtoms(unittest.TestCase):
    def test_joint_constraints(self):
        from cemm_sapiens.incidence import candidates
        frames={'x':[(1,True,{'p':'a','q':'b'}),(2,False,{'p':'a','q':'b'}),
                     (3,True,{'p':'c','q':'d'}),(4,True,{'p':'e','p/extent':'a','q':'b'})]}
        def at(a,b):
            return [('event','?e','x'),('role','?e','p',a),('role','?e','q',b)]
        self.assertEqual(candidates([at('a','b')],frames),{1,4})
        self.assertEqual(candidates([at('a','d')],frames),set())
        self.assertEqual(candidates([at('a','?answer'),at('c','d')],frames),{1,3,4})
        self.assertIsNone(candidates([at('a','b')],{}))
        self.assertIsNone(candidates([at('a','b'),[('state','z','c','b')]],frames))

class Connected(unittest.TestCase):
    def where(self,s,q,answer):
        from cemm_sapiens import Sapiens
        m=Sapiens().read(s,source='o')
        d=m.decide(q)
        self.assertEqual(d.value,answer)
        if answer is not None:
            self.assertTrue(m.verify(q,d))
            m.retract('o')
            self.assertFalse(m.verify(q,d))
            self.assertIsNone(m.decide(q).value)

    def test_containment_is_scoped(self):
        q='What was in the box?'
        for op,want in [('put','rice'),('did not put',None),('wanted to put',None)]:
            self.where(f'Mia {op} a box of rice on the table.',q,want)
        self.where('Mia put a box of rice on the table.','Who put rice on the table?',None)
    def test_extent_and_inverse(self):
        s='Mia put a drop of oil on the table.'
        self.where(s,'Who put oil on the table?','Mia')
        self.where(s,'What did Mia put on the table?','drop of oil')
        self.where(s,'Who put oil on the floor?',None)
    def test_direction_and_order(self):
        for word,first in [('after','pear'),('before','peach')]:
            self.where(f'{word.title()} lunch, Mia lost a glove.',
                       'When did Mia lose the glove?',word+' lunch')
            self.where(f'Lee ate a peach {word} he ate a pear.',
                       'What did Lee eat first?',first)
    def test_unsupported_event(self):
        from cemm_sapiens import Sapiens
        for story,q in [('Mia wanted to open the box.','Who opened the box?'),
                        ('Lee put a toy in the box. He saw a book.','Where did Lee put the book?')]:
            m=Sapiens().read(story)
            self.assertIsNone(m.decide(q).value)
            self.assertIsNone(m.decide(q).estimate)
            broad=m.retrieve(q)
            self.assertIn(broad.status,('tentative','unknown'))
            self.assertFalse(broad.proof_hash)
            self.assertIsNone(m.decide(q).value)

class Refinement(unittest.TestCase):
    def test_directed_entailment(self):
        from cemm_sapiens.incidence import refinements
        rules=[dict(heads=['h'],requires=['z'],exclude=['x'],features=['t','s'])]
        senses=[('a',{'s','t'}),('b',{'t'}),('h',{'s','t'})]
        self.assertEqual(list(refinements(rules,'h',{'z':1},senses)),['a'])
        self.assertFalse(list(refinements(rules,'h',{'x':1,'z':1},senses)))
        self.assertFalse(list(refinements(rules,'h',{},senses)))
        self.assertFalse(list(refinements(rules,'a',{'z':1},senses)))

class NominalHead(unittest.TestCase):
    def test_inflection_does_not_promote_capitalized_determiners(self):
        from cemm_sapiens.construction import Part,Word
        from cemm_sapiens.acquired import AcquiredLanguageMemory
        word=Word('h',frozenset({'animate'}),inflected=True)
        for tag in ('number','attribute','color','drop'):
            for cap in (True,False):
                mod=Word('m',frozenset({tag}),proper=cap)
                self.assertEqual(AcquiredLanguageMemory._surface(Part(word,(mod,))),'h')
        verb=Word('v',frozenset({'form:ongoing'}),inflected=True)
        self.assertEqual(AcquiredLanguageMemory._surface(Part(verb,(word,))),'h')

class DirectedReading(unittest.TestCase):
    def test_motion_does_not_imply_a_specific_manner(self):
        from cemm_sapiens import Sapiens
        for noun in ('boys','girls','birds','children'):
            m=Sapiens().read(f'Three {noun} walked to the park.')
            for verb,want in [('went',3),('ran',None),('walked',3)]:
                q=f'How many {noun} {verb} to the park?'
                d=m.decide(q)
                self.assertEqual(d.value,want,(noun,verb))
                if want:self.assertTrue(m.verify(q,d))
    def test_manner_denial_does_not_deny_arrival(self):
        from cemm_sapiens import Sapiens
        m=Sapiens().read('Two boys did not run to the park.')
        self.assertIsNone(m.decide('How many boys went to the park?').value)

class TemporalInterval(unittest.TestCase):
    def test_bounds(self):
        from cemm_sapiens.incidence import state_interval
        from itertools import product
        for t,tense,p,d,b in product([0,2],['present','past','future'],*[ [False,True] ]*3):
            start,end=state_interval(t,tense,p,d,b)
            self.assertGreaterEqual(start,0)
            if end is not None:self.assertGreaterEqual(end,start)
            if tense=='future':self.assertGreater(start,t)
            if tense=='past' and not d and not b:self.assertEqual((start,end),(t,None))
        self.assertEqual(state_interval(2,'future',True,True,False),(3,3))
    def test_future_perfect_is_not_an_observation(self):
        from cemm_sapiens import Sapiens
        m=Sapiens().read('A bird will have been blue.',source='forecast')
        colors=[r for r in m.current.k.states if r.relation=='color']
        self.assertTrue(colors)
        for r in colors:
            self.assertEqual(r.epistemic.value,'predicted')
            self.assertEqual(r.start,r.end)
        self.assertIsNone(m.decide('What color is the bird?').value)
