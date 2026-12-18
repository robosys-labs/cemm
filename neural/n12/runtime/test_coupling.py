import unittest
from engine import Machine

class Coupling(unittest.TestCase):
    def test_learnt_boundary(self):
        from bilateral import Reader
        m=Machine();m.retain('Tara glorped Alda. Siri glorped Tess in Oslo.')
        r=Reader();r.learn(m,'Who glorped Alda?')
        self.assertEqual(r.read(m,'Who glorped Tess?').metrics['learned_proposal'],'Siri')
    def test_implicit_item_parse(self):
        from bilateral import Reader
        m=Machine();m.retain('In 2018, Orla returned to classes.')
        r=Reader().read(m,'What year did Orla return to school?')
        self.assertNotEqual(r.metrics['path'],'missing relation')
        self.assertEqual(r.reply.a,'2018')
    def test_hypothesis_provenance(self):
        from bilateral import Reader
        m=Machine();m.retain('Rey picked up a coin. A bell rang.')
        z=Reader().read(m,'What did Rey pick up?')
        a,b=z.metrics['range']
        self.assertEqual(z.metrics['neural'],'Rey picked up a coin. A bell rang.'[a:b])
        self.assertGreaterEqual(z.metrics['anchor'],1)
    def test_gap(self):
        from bilateral import Reader
        m=Machine();m.retain('Ada saw a bird. Was it blue? The bird was red.')
        r=Reader().read(m,'What color was the bird?',choices=['red','blue','green','grey'])
        self.assertGreaterEqual(r.rank,0)
        self.assertIsNotNone(r.metrics['neural'])
        self.assertNotIn(2,r.metrics['sites'])
    def test_distill(self):
        from bilateral import Reader
        m=Machine();m.retain('Pia carved Elm. Ora carved Oak.')
        r=Reader()
        self.assertGreater(r.learn(m,'Who carved Elm?'),0)
        self.assertTrue(r.read(m,'Who carved Oak?').metrics['teacher_sites'])
        self.assertEqual(r.read(m,'Who carved Oak?',asof=m.clock).metrics['feedback'],0)
    def test_ambiguity_after_withdrawal(self):
        from bilateral import Reader
        m=Machine();m.retain('Eli is a weaver. Eli designed Ark.')
        m.withdraw(1,'document')
        self.assertEqual(Reader().read(m,'Which weaver designed Ark?').reply.status,'clarify')
    def test_ownership(self):
        from bilateral import Reader
        m=Machine();m.retain('Lea is a weaver.',source='A')
        m.retain('Lea designed Rio.',source='B')
        r=Reader()
        self.assertEqual(r.read(m,'Which weaver designed Rio?',source='A').reply.status,'clarify')
        self.assertIsNone(r.read(m,'Who designed Rio?').metrics['neural'])
    def test_options(self):
        from neuro_infer import predict,choice_features
        import numpy as np
        s='Jo found three shells. Tom found five.'
        q='How many shells did Jo find?'
        a=['three','five','ten','eight']
        p=predict(s,q)
        self.assertTrue(np.allclose(choice_features(p,a),choice_features(p,a[::-1])[::-1]))
    def test_transfer(self):
        from bilateral import Reader
        m=Machine();m.retain('Tara glorped Alda. Siri glorped Tess.')
        r=Reader()
        r.teach(m,'Who glorped Alda?','Tara',sites=[1])
        t=r.read(m,'Who glorped Tess?')
        self.assertGreater(t.metrics['feedback'],0)
        self.assertEqual(t.reply.a,'Siri')
        m.withdraw(1,'document')
        self.assertEqual(r.read(m,'Who glorped Tess?').metrics['feedback'],0)
    def test_false_label(self):
        from bilateral import Reader
        m=Machine();m.retain('Ula moved to Lagos.')
        with self.assertRaises(ValueError):Reader().teach(m,'Who moved to Lagos?','Ula',sites=[99])
    def test_uncertain(self):
        from bilateral import Reader
        m=Machine();m.retain('Tess is a weaver. Ava is a weaver. She designed Yew.')
        self.assertNotEqual(Reader().read(m,'Which weaver designed Yew?').reply.status,'guess')
    def test_link(self):
        from bilateral import Reader
        m=Machine();m.retain('Nora is a sculptor. She designed Kilo.')
        result=Reader().read(m,'Which sculptor designed Kilo?')
        self.assertEqual(result.reply.a,'Nora')
        self.assertEqual(result.metrics['sites'],[1,2])
        self.assertEqual(result.reply.status,'guess')
