import unittest
from engine import Machine
from questions import ask
def read(m,q,**kw):
    try:from bilateral import Reader
    except ModuleNotFoundError as exc:
        if exc.name!='bilateral':raise
        return ask(m,q,0,**kw)
    return Reader().read(m,q,**kw).reply

class CrossCheck(unittest.TestCase):
    def test_lost_premise(self):
        m=Machine()
        m.retain('Lin is a weaver. Lin designed Sol.')
        q='Which weaver designed Sol?'
        at=m.clock
        self.assertEqual(read(m,q).a,'Lin')
        m.withdraw(2,'document')
        self.assertEqual(read(m,q).status,'clarify')
        self.assertEqual(read(m,q,asof=at).a,'Lin')
    def test_unsupported_from_start(self):
        m=Machine();m.retain('Bess is a sculptor.')
        self.assertEqual(read(m,'Which sculptor designed West?').status,'clarify')
    def test_bidirectional(self):
        m=Machine();m.retain('Ira introduced Tess to Val. Leo introduced Val to Tess.')
        for q,a in [('Who introduced Tess to Val?','Ira'),('Who introduced Val to Tess?','Leo')]:
            self.assertEqual(read(m,q).a,a)
    def test_polarity(self):
        m=Machine();m.retain('Lana is a writer. Lana did not design Eon.')
        self.assertNotEqual(read(m,'Which writer designed Eon?').status,'guess')
    def test_truth_unchanged(self):
        m=Machine();m.retain('Mona lives in a village. She bought a bicycle.')
        before=m.dump()
        read(m,'What did Mona buy?')
        self.assertEqual(before,m.dump())
    def test_learning(self):
        try:from bilateral import Reader
        except ImportError:self.fail('neural reader missing')
        m=Machine();m.retain('Rina painted Cedar. Lora painted Willow.')
        r=Reader();q='Who painted Cedar?'
        pre=r.read(m,q)
        r.teach(m,q,'Rina',sites=[1])
        self.assertGreater(r.read(m,q).metrics['feedback'],0)
        n=Machine();n.retain('Rina painted Cedar. Lora painted Willow.')
        self.assertEqual(r.read(n,q).metrics['feedback'],0)
        m.withdraw(1,'document')
        self.assertEqual(r.read(m,q).metrics['feedback'],0)
        self.assertIn('neural',pre.metrics)
    def test_token_grounding(self):
        try:from neuro_features import encode_text
        except ImportError:self.fail('role features missing')
        w,x=encode_text('Mara signed the deed. She did not sell it.')
        self.assertTrue(any(row[6] for row in x))
        self.assertTrue(any(row[7] for row in x))
        self.assertEqual(len(w),len(x))
