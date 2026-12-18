import unittest
from engine import Machine
from questions import ask

class AcquisitionTests(unittest.TestCase):
    def test_object_role(self):
        self.add('Mesa is a sculpture crafted by Tess. Ruo crafted Vale.')
        d=self.check('Which sculpture did Ruo craft?','Vale',[1,2])
        self.assertTrue(d['learned'])
        self.add('Vale is not a sculpture.')
        self.assertNotEqual(self.query('Which sculpture did Ruo craft?').status,'guess')
        self.m.withdraw(3,'document')
        self.m.withdraw(1,'document')
        self.assertNotEqual(self.query('Which sculpture did Ruo craft?').status,'guess')
    def test_object_rival(self):
        self.add('Lia wrote Lark. Lia wrote Cove. Cove is a play. Lark is a novel.')
        self.check('Which play did Lia write?','Cove',[2,3])
    def test_unrelated_dispute(self):
        self.add('Ram designed Yari. Ram did not design Yari. Jo designed Echo. Jo is not a dancer.')
        self.assertEqual(self.query(self.q).details['state'],'contradicted')
    def test_individual_negative(self):
        self.add('Jo did not design Echo.')
        self.assertEqual(self.query(self.q).details['state'],'contradicted')
    def setUp(self):
        self.m=Machine()
    def add(self,*texts,**kw):
        for t in texts:self.m.retain(t,**kw)
    def query(self,q,**kw):
        before=self.m.dump()
        a=ask(self.m,q,0,audit=True,**kw)
        self.assertEqual(self.m.dump(),before)
        self.assertFalse(self.m.view(0).history)
        return a
    def check(self,q,name,sites,**kw):
        a=self.query(q,**kw)
        self.assertEqual((a.status,a.a),('guess',name))
        d=a.details
        self.assertTrue(d['acquisition'])
        c=d['candidates'][0]
        self.assertEqual(set(c['support']),set(sites))
        self.assertTrue(c['assumption'])
        self.assertTrue(c['inputs'])
        self.assertTrue(c['expr'])
        self.assertGreater(d['unknown_weight'],0)
        return d
    q='Which dancer designed Echo?'
    def test_typed_argument(self):
        self.add('Ari is a poet. Nell is a dancer. Ari designed Echo. Nell designed Echo.')
        d=self.check(self.q,'Nell',[2,4])
        self.assertIn('Ari',str(d['candidates']))
        self.m.withdraw(2,'document')
        self.assertEqual(self.query(self.q).status,'clarify')
        self.check(self.q,'Nell',[2,4],asof=4)
    def test_multiple_documents(self):
        self.add('Ari designed Echo.','Nell designed Echo.','Nell is a dancer.')
        self.check(self.q,'Nell',[2,3])
        self.m=Machine.load(self.m.dump())
        self.check(self.q,'Nell',[2,3])
        replacement=self.m.correct(3,'Ari is a dancer.',source='document')
        self.check(self.q,'Ari',[1,replacement])
    def test_unrelated_and_denied(self):
        self.add('Nell is a dancer. Nell designed Echo. Nell is not a dancer.')
        self.assertNotEqual(self.query(self.q).status,'guess')
        self.m.withdraw(3,'document')
        self.add('Zola might be a dancer. Ari designed Echo.')
        self.check(self.q,'Nell',[1,2])
    def test_partial_tie(self):
        self.add('Ari designed Echo. Nell designed Echo. Ari is a dancer. Nell is a dancer.')
        self.assertEqual(self.query(self.q).status,'clarify')
    def test_ordinary_analogy(self):
        self.add('Jo is a dancer. Jo designed Delta.','Nell designed Echo.')
        d=self.check(self.q,'Nell',[1,2,3])
        self.assertIn('analogy',d['candidates'][0]['assumption'])
        self.assertTrue(d['learned'])
        self.m.withdraw(2,'document')
        p=self.query(self.q)
        self.assertFalse((p.details or {}).get('learned'))
        self.assertNotEqual(p.status,'guess')
    def test_analogy_rival(self):
        self.add('Jo is a dancer. Jo designed Delta. Jin is an architect. Jin designed Alto. Nell designed Echo.')
        d=self.check(self.q,'Nell',[1,2,5])
        self.assertIn('architect',str(d['acquisition']))
        self.add('Nell is not a dancer.')
        self.assertNotEqual(self.query(self.q).status,'guess')
    def test_no_learner_self_training(self):
        self.add('Jo is a dancer. Jo designed Delta. Nell designed Echo. Nell scored Diva. Xan scored Bay.')
        self.check(self.q,'Nell',[1,2,3])
        self.assertNotEqual(self.query('Which dancer scored Bay?').status,'guess')
    def test_order_and_sources(self):
        self.add('Nell is a dancer.',source='A')
        self.add('Nell designed Echo.',source='B')
        self.assertNotEqual(self.query(self.q).status,'guess')
    def test_scopes(self):
        for info in ['Nell might be a dancer.', 'Nell is a dancer or a pilot.',
                     '“Nell is a dancer.”', 'Nell is a former dancer.', 'If Nell is a dancer, Ari wins.']:
            self.m=Machine()
            self.add(info,'Nell designed Echo.')
            self.assertNotEqual(self.query(self.q).status,'guess',info)
    def test_distant_date(self):
        self.add('Ora is a writer. Ora was born in 1951. Nell is a director. Nell was born in 1967.')
        self.check('In what year was the director born?','1967',[3,4])
        self.add('Nell was not born in 1967.')
        self.assertNotEqual(self.query('In what year was the director born?').status,'guess')
    def test_place_chain(self):
        self.add('Zera was born in Vale.', 'Vale is a village in Pure County.')
        q='What county was Zera born in?'
        self.check(q,'Pure County',[1,2])
        self.m.withdraw(2,'document')
        self.assertNotEqual(self.query(q).status,'guess')
    def test_long_chain(self):
        self.add('Nia was born in Lark. Lark is a town in Ice District. Ice District is in North Province.')
        self.check('Nia was born in what province?','North Province',[1,2,3])
        self.add('Lark is not in Ice District.')
        self.assertNotEqual(self.query('Nia was born in what province?').status,'guess')
    def test_place_role_class(self):
        self.add('Pia was born in Tale. Tale is in Loma. Loma is a county.')
        self.check('Which county was Pia born in?','Loma',[1,2,3])
    def test_bounded(self):
        self.add('Nell designed Echo. Nell is a dancer.')
        self.assertTrue(self.m.view(0).proposals(self.q,budget=1)['incomplete'])
    def test_coordinated(self):
        self.add('Pia is a film director. Ellen is a film writer and director.')
        self.check('Are Pia and Ellen both film directors?','yes',[1,2])
    def test_qualified(self):
        self.add('Pia is a film director. Ellen is a director.')
        self.assertNotEqual(self.query('Are Pia and Ellen both film directors?').status,'guess')
    def test_nominal_alternative(self):
        self.add('Ina is a jazz pianist. Sol is a jazz soloist. Sol composed Tide.')
        d=self.check('Which pianist composed Tide?','Sol',[1,2,3])
        self.assertTrue(d['learned'])
        self.m.withdraw(1,'document')
        self.assertNotEqual(self.query('Which pianist composed Tide?').status,'guess')

