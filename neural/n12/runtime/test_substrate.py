import unittest
from bilateral import Reader
from engine import Machine
def build(t):
    m=Machine();m.retain(t);return m
class Substrate(unittest.TestCase):
    def test_explain_and_reverse(self):
        m=build('Ina owned the lute. Ina handed the lute to Uri. A clock chimed. Uri gave the lute to Ade.')
        r=Reader()
        before=m.dump();at=m.clock
        q='Why could Uri give the lute to Ade?'
        z=r.read(m,q)
        self.assertEqual(z.reply.a,'Ina handed the lute to Uri')
        self.assertEqual(z.metrics['sites'],[1,2,4])
        self.assertEqual(r.read(m,'Who owns the lute now?').reply.a,'Ade')
        self.assertEqual(m.dump(),before)
        m.withdraw(2,'document')
        self.assertNotEqual(r.read(m,q).reply.status,'guess')
        self.assertEqual(r.read(m,q,asof=at),z)
    def test_loan_preserves_owner(self):
        m=build('Mia owned the drum. Mia lent the drum to Rem.')
        self.assertEqual(Reader().read(m,'Who owns the drum now?').reply.a,'Mia')
        self.assertEqual(Reader().read(m,'Who has the drum on loan?').reply.a,'Rem')
    def test_driver_and_item(self):
        m=build('Lou drove the van to Enugu.')
        self.assertNotEqual(Reader().read(m,'Why is the van in Enugu?').reply.status,'guess')
        m=build('Lou was the driver of the van. Lou drove the van to Enugu.')
        z=Reader().read(m,'Why is the van in Enugu?')
        self.assertEqual(z.reply.a,'Lou drove the van to Enugu')
        self.assertEqual(z.metrics['sites'],[1,2])
        self.assertEqual(Reader().read(m,'Where is Lou now?').reply.a,'Enugu')
    def test_learnt_operator(self):
        m=Machine()
        from engine import BUILTINS
        m.teach('zipped',**BUILTINS['give'])
        m.retain('Fia owned the lamp. Fia zipped the lamp to Jan. Jan gave the lamp to Mo.')
        self.assertEqual(Reader().read(m,'Why could Jan give the lamp to Mo?').reply.a,'Fia zipped the lamp to Jan')
    def test_no_missing_premise(self):
        r=Reader()
        for t in ['Ari gave the pen to Bo. Bo gave the pen to Cy.',
                  'Ari owned the pen. Ari lent the pen to Bo. Bo gave the pen to Cy.',
                  'Ari owned the pen. Ari might give the pen to Bo. Bo gave the pen to Cy.',
                  'Ari owned the pen. Ari did not give the pen to Bo. Bo gave the pen to Cy.']:
            self.assertNotEqual(r.read(build(t),'Why could Bo give the pen to Cy?').reply.status,'guess')
    def test_movement(self):
        m=build('Lea moved to Abuja. Lea moved to Jos.')
        self.assertEqual(Reader().read(m,'Where is Lea now?').reply.a,'Jos')
        self.assertEqual(Reader().read(m,'Why is Lea in Jos?').reply.a,'Lea moved to Jos')
