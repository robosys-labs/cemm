from unittest import TestCase
from cemm_sapiens import Sapiens

class Attribution(TestCase):
    def test_reference_from_report_without_importing_its_proposition(self):
        for a,b in [('jar','bag'),('bag','jar'),('barn','shop')]:
            m=Sapiens().read(f'Nora thinks the ring is in the {a}.')
            self.assertIsNone(m.decide('Where is the ring?').value)
            m.read(f'It is really in the {b}.')
            for question,expected in [('Where is the ring?',b),('Where does Nora think the ring is?',a)]:
                d=m.decide(question)
                self.assertEqual(d.value,expected)
                self.assertTrue(m.verify(question,d))
            self.assertTrue({'r1','r2'}<=set(m.decide('Where is the ring?').evidence))
            m.withdraw(1)
            self.assertIsNone(m.decide('Where is the ring?').value)

    def test_older_attention_does_not_override_active_topic(self):
        m=Sapiens().read('Tom held a coin. Eli thinks the scarf is in the barn. It is in the shop.')
        self.assertEqual(m.decide('Where is the scarf?').value,'shop')
        self.assertIsNone(m.decide('Where is the coin?').value)
