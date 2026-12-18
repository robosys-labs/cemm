import unittest
from engine import Machine
from bilateral import Reader
class N2(unittest.TestCase):
    def test_historical_route(self):
        r=Reader();m=Machine()
        m.retain('The city of Oslo has a green tram. The harbor is nearby.')
        q='What color is the tram in Oslo?'
        cut=m.clock;before=r.read(m,q)
        m.withdraw(1,'document')
        self.assertEqual(r.read(m,q,asof=cut),before)
    def test_modal_name(self):
        r=Reader()
        m=Machine();m.retain('Eva Rose May Lee drafted Hal. Fia Jean Fay Robb drafted Zen.')
        r.teach(m,'Who drafted Hal?','Eva Rose May Lee',sites=[1])
        self.assertEqual(r.read(m,'Who drafted Zen?').metrics.get('learned_proposal'),'Fia Jean Fay Robb')
        m=Machine();m.retain('Eva Rose may draft Hal.')
        with self.assertRaises(ValueError):r.teach(m,'Who drafted Hal?','Eva Rose',sites=[1])
    def test_phrase_feedback(self):
        m=Machine();m.retain('Ada Cole glorped Rio. Nia Day glorped Fen.')
        r=Reader()
        r.teach(m,'Who glorped Rio?','Ada Cole',sites=[1])
        b=r.read(m,'Who glorped Fen?')
        self.assertEqual(b.metrics['learned_proposal'],'Nia Day')
        self.assertEqual(b.metrics['teacher_sites'],[1])
        m.withdraw(1,'document')
        self.assertFalse(r.read(m,'Who glorped Fen?').metrics['feedback'])
    def test_unrelated_word(self):
        m=Machine();m.retain('Lia is a potter. She paints bowls.')
        z=Reader().read(m,'When did Sam buy a violin?')
        self.assertNotEqual(z.reply.status,'guess')
    def test_quoted_reference(self):
        m=Machine();m.retain('Lo is a singer. She never designed Rune.')
        self.assertNotEqual(Reader().read(m,'Which singer designed Rune?').reply.status,'guess')
    def test_cpu(self):
        from neuro_infer import predict
        p=predict('Lia crossed a bridge.','What did Lia cross?',True)
        self.assertEqual(p.backend,'onnx')
        self.assertEqual(len(p.logits),len(p.ms))
    def test_exchange(self):
        r=Reader()
        m=Machine();m.retain('Tara glorped Alda. Siri glorped Tess in Oslo.')
        before=m.dump()
        r.learn(m,'Who glorped Alda?')
        z=r.read(m,'Who glorped Tess?')
        self.assertEqual(z.reply.a,'Siri')
        self.assertTrue(z.metrics['agreement_after_lesson'])
        self.assertEqual(before,m.dump())
        m.withdraw(1,'document')
        self.assertEqual(r.read(m,'Who glorped Tess?').metrics['feedback'],0)
    def test_closed(self):
        for txt in ['Lo is a weaver.', 'Lo is a weaver. Lo did not design Rune.',
            'Lo is a weaver. Lo might have designed Rune.', 'Lo is a weaver. Lea is a weaver. She designed Rune.']:
            m=Machine();m.retain(txt)
            r=Reader()
            for opt in (None,['Lo','Lea','Sky','Kris']):
                z=r.read(m,'Which weaver designed Rune?',choices=opt)
                self.assertNotEqual(z.reply.status,'guess',txt)
    def test_review(self):
        r=Reader()
        m=Machine();m.retain('The regional airport opened in 1998. Flights began the following month.')
        z=r.read(m,'When did the regional airport open?')
        self.assertIn('review',z.metrics)
        self.assertEqual(z.reply.a,'1998')
    def test_retire(self):
        m=Machine();m.retain('Tia is a weaver. Tia designed Flor.')
        at=m.clock;r=Reader();q='Which weaver designed Flor?'
        a=r.read(m,q)
        m.withdraw(2,'document')
        self.assertEqual(r.read(m,q).reply.status,'clarify')
        self.assertEqual(r.read(m,q,asof=at).reply.a,a.reply.a)
