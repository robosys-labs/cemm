"""Public integration, temporal, additional U5 and controlled dialogue regressions."""
from dataclasses import replace
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from cemm_sapiens import Sapiens
from cemm_sapiens.journal import Journal


class PublicRegression(TestCase):
    def check(self,m,q,value,**cut):
        d=m.decide(q,**cut)
        self.assertEqual(d.value,value,(q,d))
        if value is not None:
            self.assertTrue(m.verify(q,d,**cut),q)
        return d

    def test_named_document_isolation_and_withdrawal(self):
        m=Sapiens().read('Mia has a ball.')
        m.new_episode('new')
        self.check(m,'Who has the ball?',None)
        m.read('Tom has a ball.',source='Tom').retract('Tom')
        self.check(m,'Who has the ball?',None)
        self.check(m,'Who has the ball?','Mia',document='d1')

    def test_revision_and_rollback(self):
        m=Sapiens().read('Obi went to Lagos.',at=7)
        m.read('Obi went to Abuja.',at=15)
        m.correct(1,'Obi went to Kano.',source='teacher')
        q='Where is Obi?'
        self.check(m,q,'Kano',at=10)
        self.check(m,q,'Lagos',at=10,as_of=2)
        self.check(m,q,'Abuja')
        m.retract('teacher')
        self.check(m,q,'Lagos',at=10)

    def test_idempotence_atomicity(self):
        m=Sapiens()
        story='Lina owns a toy. Lina ran.'
        m.read(story,delivery='a').read(story,delivery='a')
        self.assertEqual(m.revision,2)
        with self.assertRaises(ValueError):m.read('Lina owns a toy. Ada ran.',delivery='a')
        with self.assertRaises(ValueError):m.withdraw(999)
        with self.assertRaises(ValueError):m.read('Ada ran.',at=-5)
        with self.assertRaises(RuntimeError),patch('cemm_sapiens.facade.Situation',side_effect=[RuntimeError(),m.current]):
            m.read('Ada ran.')
        self.assertEqual(m.revision,2)
        with TemporaryDirectory() as d:
            path=Path(d)/'snapshot'
            m.save(path)
            snapshot=path.read_bytes()
            with self.assertRaises(OSError),patch('cemm_sapiens.journal.os.replace',side_effect=OSError()):
                m.save(path)
            self.assertEqual(path.read_bytes(),snapshot)
            path.write_bytes(snapshot.replace(b'Lina',b'Mira'))
            with self.assertRaises(ValueError):Journal.load(path)

    def test_forged_proof_and_replay(self):
        m=Sapiens().read('Ada owns a bag. Ada gave it to Tom. Tom moved to Paris.')
        q='Where did the recipient of the bag move?'
        d=self.check(m,q,'Paris')
        self.assertTrue({'r1','r2','r3'}<=set(d.evidence))
        self.assertFalse(m.verify(q,replace(d,value='Kano')))
        self.assertFalse(m.verify(q,replace(d,proofs=())))
        m.withdraw(2)
        self.assertFalse(m.verify(q,d))
        self.assertTrue(m.verify(q,d,as_of=3))

    def test_projected_lateness_is_not_historical(self):
        m=Sapiens().read('Josh had to go to school. Otherwise Josh would be late.')
        self.assertEqual(m.choose('Why was Josh in a hurry?',
                         ('Josh was late','Josh wanted to go home')).value,'Josh was late')
        self.check(m,'Was Josh late?',None)
        self.assertTrue(any(c.phase=='hypothetical' for c in m.current.claims))

    def test_controlled_uncertainty_and_clarification(self):
        m=Sapiens().read('Either Ada or John hit the ball.')
        q='Who hit the ball?'
        polar=m.decide('Did Ada hit the ball?')
        self.assertEqual((polar.status,polar.value),('hypothesis',True))
        self.assertEqual(polar.alternatives,(True,False))
        self.assertEqual(dict(m.decide(q).probabilities),{'Ada':.5,'John':.5})
        self.assertEqual(m.clarify(q,'Ada',source='reader').value,'Ada')
        self.check(m,q,'Ada')
        m.retract('reader')
        self.assertEqual(m.decide(q).status,'unresolved')

    def test_transfer_ledger(self):
        m=Sapiens().read('Ada had five coins. She gave two of them to Tom.')
        self.check(m,'How many coins does Ada have?',3)
        m.withdraw(2)
        self.check(m,'How many coins does Ada have?',5)

    def test_colours_do_not_persist_as_types(self):
        m=Sapiens().read('The ball was red. The ball is blue.')
        self.check(m,'Is the ball red?',None)
        self.check(m,'Is the ball blue?',True)
        self.check(m,'Is the ball red?',True,as_of=1)

    def test_two_hop_containment_and_comparison(self):
        m=Sapiens().read('The ball is in the box. The box is in the room.')
        self.check(m,'Is the ball in the room?',True)
        m.withdraw(2)
        self.check(m,'Is the ball in the room?',None)
        m=Sapiens().read('Mia is taller than Obi. Obi is taller than Ada.')
        self.check(m,'Is Mia taller than Ada?',True)
        m.withdraw(1)
        self.check(m,'Is Mia taller than Ada?',None)

    def test_pending_requires_two_sources(self):
        m=Sapiens().read('Ren mipped the ball.')
        q='Who kicked the ball?'
        m.propose('mip','kick',source='child')
        self.check(m,q,None)
        m.confirm(2,source='teacher')
        self.assertTrue({'r1','child','teacher'}<=set(self.check(m,q,'Ren').evidence))
        m.retract('child')
        self.check(m,q,None)

    def test_habit_is_not_historical(self):
        m=Sapiens().read('When it rains, Mia stays inside. She plays with dolls.')
        self.check(m,'Where is Mia?',None)
        self.check(m,'What does Mia play with when it rains?','dolls')

    def test_ordinal_uses_all_predecessors(self):
        m=Sapiens().read('Musa ran. Ada ran. Mary ran.')
        q='Who ran second?'
        self.check(m,q,'Ada')
        m.withdraw(1)
        self.check(m,q,'Mary')


class U5Regression(TestCase):
    check=PublicRegression.check
    def test_u5_directions(self):
        m=Sapiens().read('Lina moved from Accra to Lagos.')
        self.check(m,'Where did Lina move from?','Accra')
        self.check(m,'Where did Lina move to?','Lagos')

    def test_u5_adjuncts(self):
        m=Sapiens().read('Lina moved to Lagos in 2018.')
        self.check(m,'Where did Lina move?','Lagos')
        self.check(m,'When did Lina move?','2018')

    def test_u5_story(self):
        m=Sapiens().read('Lina owns a toy. She gave it to Amos. Amos moved to Ketu. Lina moved to Bam.')
        self.check(m,'Who owns the toy?','Amos')
        self.check(m,'Where did the recipient of the toy move?','Ketu')
        self.check(m,'Where did the owner of the toy move?','Ketu')

    def test_u5_structured(self):
        m=Sapiens().observe('toy','owner','Lina',at=0)
        m.assert_event('give',actor='Lina',item='toy',to='Amos',at=2)
        self.check(m,'Who owns the toy?','Amos')

    def test_u5_opposition(self):
        m=Sapiens().read('Lina gave the toy to Amos. Lina did not give the toy to Amos.')
        q='Who gave the toy to Amos?'
        d=m.decide(q)
        self.assertEqual(d.status,'disputed')
        self.assertTrue(m.verify(q,d))
        m.withdraw(2)
        self.check(m,q,'Lina')

    def test_u5_toys(self):
        m=Sapiens().read('Mira and Nina bought different toys. Mira owns a toy. Nina owns a toy. The toy is blue.')
        for owner in ['Mira','Nina']:
            decision=m.decide(f"What color is {owner}'s toy?")
            self.assertEqual((decision.status,decision.value),('hypothesis','blue'))
            self.assertEqual(decision.probabilities,(('blue',.5),))

    def test_u5_options(self):
        m=Sapiens().read('Mira, a doctor, opened the gate.')
        q='What did Mira open?'
        before=self.check(m,q,'gate')
        for p in permutations(['doctor','gate','watch','shoe']):
            self.assertEqual(m.choose(q,p).value,'gate')
            self.assertEqual(before,m.decide(q))
        self.assertIsNone(m.choose(q,['doctor','watch']).value)
        self.assertIsNone(m.choose(q,['gate','the gate']).value)

    def test_u5_enablement(self):
        m=Sapiens().observe('toy','owner','Lina',source='owner',at=0)
        m.observe('toy','available','no',source='guard',at=0)
        m.assert_event('give',actor='Lina',item='toy',to='Amos',source='transfer',at=2)
        q='Who owns the toy?'
        self.check(m,q,'Lina')
        branch=m.fork('a').observe('toy','available','yes',source='assumption',at=1)
        d=self.check(branch,q,'Amos')
        self.assertEqual(d.status,'assumed')
        self.assertTrue({'owner','assumption','transfer'}<=set(d.evidence))
        self.check(m,q,'Lina')
        branch.retract('assumption')
        self.check(branch,q,'Lina')

    def test_u5_historical(self):
        m=Sapiens().read('Lina owns a toy. She gave it to Amos. Amos moved to Ketu.')
        q='Where did the recipient of the toy move?'
        self.check(m,q,'Ketu')
        m.withdraw(2)
        self.check(m,q,None)
        self.check(m,q,'Ketu',as_of=3)
