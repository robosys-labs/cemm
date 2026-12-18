"""End-to-end selectors and direction on the same typed and retained episodes."""
from engine import Machine
from questions import ask
from unittest import TestCase

class Integrity(TestCase):
    def setUp(self):
        self.m=Machine()

    def register(self):
        for name in ('Tari','Ada','Lin','key','box'):
            self.m.entity(name.casefold(),name,'person' if name.istitle() else 'object')

    def transfer(self):
        self.register()
        self.m.fact('key','owner','tari',at=0)
        self.m.give('tari','key','ada',at=1)

    def test_shared_grammar_and_priority(self):
        self.transfer()
        self.m.retain('Tari gave a box to Ada. Tari gave the key to Lin.',source='R')
        snapshot=self.m.dump()
        for q,answer,claim in [
            ('What did Tari give Ada?','key','box'),
            ('What did Tari give to Ada?','key','box'),
            ('Who received the key?','Ada','Lin'),
            ('Who did Tari give the key to?','Ada','Lin'),
            ('To whom did Tari give the key?','Ada','Lin')]:
            with self.subTest(q=q):
                self.assertEqual(ask(self.m,q,2).a,answer)
                self.assertEqual(ask(self.m,q,2,choices=[claim,answer]).a,answer)
                response=ask(self.m,q,2,source='R')
                self.assertEqual((response.a,response.status),(claim,'guess'))
        self.assertEqual(self.m.dump(),snapshot)

    def test_typed_occurrence_time_is_not_projected(self):
        self.transfer()
        q='Who received the key'
        self.assertEqual(ask(self.m,q+' at h1?',16).a,'Ada')
        self.assertEqual(ask(self.m,q+' at h15?',16).status,'unknown')
        self.assertEqual(ask(self.m,q+' in the past 2 hours?',16).status,'unknown')
        self.assertEqual(ask(self.m,q+' in the past 2 hours?',3).status,'unknown')
        self.assertEqual(ask(self.m,q+' in the past 3 hours?',3).a,'Ada')
        self.assertEqual(ask(self.m,'Who owns the key at h15?',16).a.split()[0],'Ada')

    def test_selectors_and_replay(self):
        n=self.m.retain('Tari gave the key to Ada.',at=1,source='X')[0]
        self.m.retain('Tari gave the key to Lin.',at=3,source='Y')
        self.m.retain('Tari gave the key to Luz.',at=1,source='X',scope='other')
        q='Who received the key'
        self.assertEqual(ask(self.m,q+'?',3).status,'clarify')
        self.assertEqual(ask(self.m,q+' at h1?',3).a,'Ada')
        self.assertEqual(ask(self.m,q+' 2 hours ago?',3,scope='other').a,'Luz')
        self.assertEqual(ask(self.m,q+' in the last 2 hours?',3).a,'Lin')
        self.assertEqual(ask(self.m,'According to X, '+q+' at h1?',3).a,'Ada')
        self.assertEqual(ask(self.m,'According to X, '+q+'?',3,source='Y').status,'clarify')
        self.m.withdraw(n,source='X')
        self.assertEqual(ask(self.m,q+' at h1?',3).status,'unknown')
        self.assertEqual(ask(self.m,q+' at h1?',3,asof=n).a,'Ada')

    def test_source_substitution(self):
        self.m.retain('Tari did not give the key to Ada.',source='X')
        self.m.retain('Ada moved to Lagos.',source='Y')
        self.m.retain('Lin lent the key to Ada.',source='Z')
        self.assertEqual(ask(self.m,'Who gave the key to Ada?',0).status,'clarify')
        self.assertEqual(ask(self.m,'Who lent the key to Ada?',0).a,'Lin')

    def test_scoped_join(self):
        self.m.retain('Tari owns a key and Ada owns a phone. The key is in Abuja but the phone is in Lagos.')
        for q,answer in [("Where is Tari's key?",'Abuja'),('Who owns the phone in Lagos?','Ada'),
                         ('What does Tari own?','key'),('What does Ada own?','phone')]:
            with self.subTest(q=q):self.assertEqual(ask(self.m,q,0).a,answer)
        self.assertEqual(ask(self.m,"Where is Ada's key?",0).status,'clarify')

    def test_nominal_constraints(self):
        self.m.entity('a','Tari','person')
        self.m.entity('b','Tari','person')
        self.m.retain('Tari moved to Lagos. Tari gave the key to Sia.')
        self.assertEqual(ask(self.m,'Where did Tari move?',0).status,'clarify')
        self.assertEqual(ask(self.m,'Who did Tari give the key to?',0).status,'clarify')
        m=Machine()
        m.retain('Rey met Anu. He gave the key to Sia.')
        self.assertEqual(ask(m,'Who gave the key to Sia?',0).status,'clarify')
        self.assertEqual(ask(m,'Who did he give the key to?',0).status,'clarify')

    def test_explicit_denial_cannot_be_overruled_by_reading(self):
        self.register()
        self.m.propose('give',dict(actor='tari',item='key',to='ada'),at=0,positive=False)
        self.m.retain('Tari gave the key to Ada.',source='X')
        self.assertEqual(ask(self.m,'Who received the key?',0).status,'clarify')
        self.assertEqual(ask(self.m,'Who received the key?',0,source='X').a,'Ada')
