from example import scene
from questions import ask
from language import read,memory,ids,tokenize,context
from engine import Machine,BUILTINS
from primitives import RoleMemory
import unittest

def grant(text,at=1):
    m=scene()
    n=read(m,text,at,verified=True)[0]
    return m,n

class Language(unittest.TestCase):
    def test_transfers(self):
        for s in ['Obi gave the ball to Ada.','Obi gave Ada the ball.','The ball was given to Ada by Obi.',
                  'Obi handed the ball over to Ada.','Obi gave the ball to Ada yesterday.']:
            with self.subTest(s=s):
                m,n=grant(s,25)
                v=m.view(25)
                self.assertEqual(v.ask('ball','owner').value,'ada')
                inv=v.inverse('ball','owner','ada')[0]
                self.assertEqual(inv['roles'],dict(item='ball',actor='obi',to='ada'))
                self.assertEqual(inv['id'],n)
                self.assertEqual(inv['at'],1 if 'yesterday' in s else 25)
    def test_foils(self):
        for s in ['Obi did not give the ball to Ada.','Obi gave the ball to Ada?','Obi planned to give the ball to Ada.',
                  'Obi promised Ada a ball.','Obi supposedly gave the ball to Ada.','Obi almost gave the ball to Ada.',
                  'Did Obi give the ball to Ada?', 'Obi can give the ball to Ada.', 'Obi gave the ball to Ada or Obi.',
                  'Obi gave the ball to Ada and Ben.', 'Ada gave the ball to Obi.','Obi never gave Ada the ball.',
                  'X said Obi gave the ball to Ada.','If Obi gave the ball to Ada, Obi owns the house.']:
            with self.subTest(s=s):
                m,n=grant(s)
                self.assertEqual(m.view(2).ask('ball','owner').value,'obi')
                self.assertNotEqual(m.view(2).decisions[n].phase,'applied')
    def test_different_introductions(self):
        m=Machine()
        m.entity('obi','Obi','person')
        m.entity('ada','Ada','person')
        read(m,'Obi has a car',1,verified=True)
        read(m,'Ada has a car',2,verified=True)
        v=m.view(2)
        self.assertEqual(len(v.resolve('car')),2)
        self.assertNotEqual(v.find('owner','ada'),v.find('owner','obi'))
        self.assertTrue(ask(m,'Who owns the car?',2).a.startswith('Which'))
    def test_competing_identity(self):
        m=scene()
        m.entity('obi-2','Obi','person')
        n=read(m,'Obi gave the ball to Ada',1,verified=True)[0]
        v=m.view(2)
        self.assertEqual(len(v.decisions[n].alternatives),2)
        self.assertEqual(v.decisions[n].roles['actor'],'obi')
        m.fact('ball','owner','obi-2',at=0)
        self.assertFalse(m.view(2).ask('ball','owner').value)
    def test_scope(self):
        m=scene()
        m.entity('obi-2','Obi','person',scope='external')
        self.assertEqual(m.view(3).resolve('Obi'),('obi',))
        self.assertEqual(m.view(3).resolve('Obi','external'),('obi-2',))
        self.assertFalse(m.view(3).resolve('Ada','external'))
    def test_compound(self):
        m=scene()
        a,b=read(m,'Obi did not give the ball to Ada but Obi went to Enugu',3,verified=True)
        v=m.view(3)
        self.assertEqual(v.decisions[a].phase,'held')
        self.assertEqual(v.decisions[b].phase,'applied')
        self.assertEqual(v.ask('obi','location').value,'Enugu')
    def test_late_historical(self):
        m=scene()
        read(m,'Obi went to Enugu',26,verified=True)
        read(m,'Obi went to Lagos yesterday',26,verified=True)
        self.assertEqual(m.view(26).ask('obi','location').value,'Enugu')
        self.assertEqual(m.view(2).ask('obi','location').value,'Lagos')
    def test_each_name_is_a_parameter(self):
        for i in range(24):
            m=Machine()
            for k,kind in [('a','person'),('b','person'),('c','object')]:
                m.entity(k,k+str(i),kind)
            read(m,f'A{i} owns C{i}',0,verified=True)
            read(m,f'C{i} was given to B{i} by A{i}',1,verified=True)
            self.assertEqual(m.view(2).ask('c','owner').value,'b')
    def test_glorpish(self):
        m=scene()
        n=read(m,'Obi is glorpish',2,verified=True)[0]
        v=m.view(2)
        self.assertEqual(v.decisions[n].roles['subject'],'obi')
        self.assertEqual(v.decisions[n].phase,'held')
    def test_question_ownership_and_history(self):
        m,n=grant('Obi gave the ball to Ada')
        original=m.dump()
        for q,expected in [('Who owns the ball?','Ada'),('What does Obi own?','Car, House'),
                           ('Who gave the ball to Ada?','Obi'),('Where was Obi 14 hours ago?','Lagos'),
                           ("What is Obi’s complexion?",'dark'),('How tall is Obi?','182 cm'),
                           ('Why does Ada own the ball?','Ada')]:
            with self.subTest(q=q):self.assertIn(expected,ask(m,q,14).a)
        self.assertEqual(original,m.dump())
    def test_unknown_learn_retract(self):
        m,n=grant('Obi pel dor the ball to Ada')
        for i in range(3):read(m,'Ada can pel dor the car',2,verified=True)
        v=m.view(2)
        self.assertEqual(v.decisions[n].phase,'held')
        mem=RoleMemory(list(memory(v,'local')))
        self.assertEqual(str(mem.estimate(ids(['pel','dor']),1).likelihood),'2/3')
        t=m.teach('pel dor',**BUILTINS['give'])
        self.assertEqual(m.view(2).ask('ball','owner').value,'ada')
        self.assertEqual(m.view(2).ask('car','owner').value,'obi')
        m.withdraw(t)
        self.assertEqual(m.view(2).ask('ball','owner').value,'obi')
    def test_compound_introductions(self):
        m=Machine()
        m.entity('obi','Obi','person')
        ids=read(m,'Obi owns a car, a house and a ball.',0,verified=True)
        self.assertEqual(len(ids),3)
        self.assertEqual(ask(m,'What does Obi own?',14).a,'Car, House, Ball')
        m.withdraw(ids[1],'speaker')
        self.assertEqual(ask(m,'What does Obi own?',14).a,'Car, Ball')
    def test_postposed_and_preposed_guard_do_not_assert_the_premise(self):
        for s in ['If Obi is in Lagos, Obi gave Ada the ball','Obi gave Ada the ball if Obi is in Lagos',
                  'If Obi is in Lagos then Obi gave Ada the ball']:
            with self.subTest(s=s):
                m,n=grant(s,14)
                self.assertEqual(m.view(14).decisions[n].phase,'held')
                self.assertIsNone(m.view(14).ask('obi','location').value)
                m.fact('obi','location','Lagos',at=14,source='X')
                self.assertEqual(m.view(14).decisions[n].phase,'held')
                receipt=m.fact('obi','location','Lagos',at=14)
                self.assertEqual(m.view(15).ask('ball','owner').value,'ada')
                m.withdraw(receipt)
                self.assertEqual(m.view(15).ask('ball','owner').value,'obi')
    def test_time_adverb(self):
        m=Machine()
        m.entity('obi','Obi','person')
        read(m,'Obi was in Lagos 14 hours ago.',20,verified=True)
        self.assertEqual(m.view(6).ask('obi','location').value,'Lagos')
        self.assertEqual(m.view(20).ask('obi','location').status,'stale')
    def test_claim_preserved_without_fabricating_execution(self):
        m=Machine()
        for k in ('obi','ada','ball'):m.entity(k,k.title(),'person' if k!='ball' else 'object')
        n=read(m,'Obi gave the ball to Ada',2,verified=True)[0]
        self.assertEqual(ask(m,'Who gave the ball to Ada?',3).status,'claimed')
        self.assertIsNone(m.view(3).ask('ball','owner').value)
        m.fact('ball','owner','obi',at=1)
        self.assertEqual(ask(m,'Who gave the ball to Ada?',3).a,'Obi')
        self.assertEqual(m.view(3).ask('ball','owner').value,'ada')
    def test_chat_round_trip(self):
        from chat import respond
        from example import story
        m,data=story()
        cut=data['frames'][6]['asof']
        self.assertTrue(respond(m,'Who owns the ball?',14,cut).startswith('Ada'))
        self.assertTrue(respond(m,'Who owns the ball?',14,cut+1).startswith('Obi'))
        self.assertIn('assumed',respond(m,'Where is Obi?',14,None,{'trip':'yes'}))
        self.assertIn('unverified',respond(m,'Where is Obi?',14))
        self.assertIn('held',respond(m,'/observe Obi pel dor the ball to Ada',14))
        respond(m,'/teach give pel dor',14)
        self.assertTrue(respond(m,'Who owns the ball?',14).startswith('Ada'))
        respond(m,'/withdraw '+str(m.clock),14)
        self.assertTrue(respond(m,'Who owns the ball?',14).startswith('Obi'))
    def test_late_word_evidence_only(self):
        from language import review
        m,n=grant('Obi pel dor the ball to Ada')
        first=review(m.view(2),n)
        self.assertEqual(first['state'],'UNKNOWN')
        w=read(m,'Ada can pel dor the car',2)[0]
        self.assertEqual(review(m.view(2),n)['state'],'PROJECTABLE')
        self.assertEqual(review(m.view(2),n)['likelihood'],'2/3')
        self.assertEqual(m.view(2).ask('ball','owner').value,'obi')
        m.withdraw(w,'speaker')
        self.assertEqual(review(m.view(2),n),first)
    def test_property_reconsideration(self):
        m=Machine()
        m.entity('w','Water')
        m.entity('p','Pipe')
        n=read(m,'Water is glorpish',1,verified=True)[0]
        self.assertEqual(m.view(2).decisions[n].phase,'held')
        lesson=m.teach('attribute/glorpish',['subject'],[['$subject','temperature','hot']])
        read(m,'The pipe is glorpish',2,verified=True)
        self.assertEqual(m.view(2).find('temperature','hot'),['p','w'])
        m.withdraw(lesson)
        self.assertFalse(m.view(2).find('temperature','hot'))
