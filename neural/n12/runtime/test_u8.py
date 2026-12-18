import unittest
from engine import Machine
from questions import ask

class Reading(unittest.TestCase):
    def setUp(self):
        self.m=Machine()
    def read(self,*texts,**kw):
        for text in texts:self.m.retain(text,**kw)
    def query(self,q,**kw):
        before=self.m.dump()
        a=ask(self.m,q,0,audit=True,**kw)
        self.assertEqual(before,self.m.dump())
        self.assertFalse(self.m.view(0).history)
        return a
    def check(self,q,text,sites,**kw):
        a=self.query(q,**kw)
        self.assertEqual((a.status,a.a),('guess',text))
        d=a.details
        self.assertTrue(d['operation'])
        self.assertGreater(d['unknown_weight'],0)
        c=d['candidates'][0]
        self.assertEqual(set(c['support']),set(sites))
        self.assertTrue(c['assumption'])
        self.assertTrue(c['expr'])
        from chat import show
        self.assertIn(text,show(a))
        return d
    kind='What kind of thing is Rivet?'
    lesson='Luma is a stone arch designed by Mina Lane.'
    use='Jade Wall designed Rivet.'
    def test_one_shot_role_transfer(self):
        self.read(self.lesson,self.use)
        d=self.check(self.kind,'arch',[1,2])
        self.assertTrue(d['learned'])
        self.assertIn('stone arch',str(d['candidates'][0]['inputs']))
        self.m=Machine.load(self.m.dump())
        self.check(self.kind,'arch',[1,2])
        self.m.withdraw(1,'document')
        self.assertNotEqual(self.query(self.kind).status,'guess')
        self.check(self.kind,'arch',[1,2],asof=2)
    def test_ambiguous(self):
        self.read(self.lesson,'Vera designed a steel tower.',self.use)
        a=self.query(self.kind)
        self.assertEqual(a.status,'clarify')
        self.assertEqual({x['text'] for x in a.details['candidates']},{'arch','tower'})
        self.read('Lia designed a glass tower.')
        d=self.check(self.kind,'tower',[2,3,4])
        self.assertAlmostEqual(sum(x['weight'] for x in d['candidates'])+d['unknown_weight'],1)
        self.read('Rivet is not a tower.')
        self.check(self.kind,'arch',[1,3])
    def test_no_circular_learning(self):
        self.read(self.lesson,self.use,'Jade Wall designed Zeno.','Rivet is an arch.')
        self.m.withdraw(1,'document')
        self.check('What kind of thing is Zeno?','arch',[2,3,4])
        self.m.withdraw(4,'document')
        self.assertNotEqual(self.query('What kind of thing is Zeno?').status,'guess')
    def test_locality(self):
        for text in ['Luma might be an arch designed by Mina Lane.','“Luma is an arch designed by Mina Lane.”',
                     'If Luma is an arch designed by Mina Lane, it will fall.',
                     'Mira said Luma is an arch designed by Mina Lane.', 'Luma is an arch or a tower designed by Mina Lane.']:
            self.m=Machine()
            self.read(text,self.use)
            self.assertNotEqual(self.query(self.kind).status,'guess',text)
        self.m=Machine()
        self.read(self.lesson,source='X')
        self.read(self.use,source='Y')
        self.assertNotEqual(self.query(self.kind).status,'guess')
    def test_signed_premises(self):
        self.read(self.lesson,self.use,'Mina Lane did not design Luma.')
        self.assertNotEqual(self.query(self.kind).status,'guess')
        self.m.withdraw(3,'document')
        self.check(self.kind,'arch',[1,2])
        self.read('Jade Wall did not design Rivet.')
        self.assertNotEqual(self.query(self.kind).status,'guess')
    def test_pair_preservation(self):
        self.read("Tess Bell shaped Arla Ray. Arla Ray's maker is Tess Bell.",
                  "Bert Lake shaped Vega Green. Vega Green's maker is Bert Lake.",
                  "Kofi Park shaped Lux Day.")
        self.assertEqual(self.query("Who is Lux Day's maker?").a,'Kofi Park')
    def test_noise(self):
        self.read('London Stansted Airport. Yuck, thought Penelope. Up came Tiny.')
        self.assertFalse([o for o in self.m.view(0).proposals(self.kind)['occurrences'] if o['relation'][0]=='event'])
    first='Who was born first, Ina Lake or Maya Lake?'
    left='Ina Lake (born 2 May 1984) is a flautist.'
    right='Maya Lake (April 11, 1984 – June 20, 2022) was a French flautist.'
    def test_date_and_conjunction(self):
        self.read(self.left,self.right)
        self.check(self.first,'Maya Lake',[1,2])
        self.check('Who is younger, Ina Lake or Maya Lake?','Ina Lake',[1,2])
        self.check('Are Ina Lake and Maya Lake both flautists?','yes',[1,2])
        self.assertNotEqual(self.query('Are Ina Lake and Maya Lake both French flautists?').status,'guess')
        self.m.withdraw(1,'document')
        self.assertNotEqual(self.query(self.first).status,'guess')
    def test_intervals(self):
        self.read('Ina Lake was born in 1984.',self.right)
        self.assertNotEqual(self.query(self.first).status,'guess')
        self.read('Ina Lake was born in 1983.')
        self.assertNotEqual(self.query(self.first).status,'guess')
    def test_no_closed_world(self):
        self.read('Kai is a pilot. Bo is a writer.')
        q='Are Kai and Bo both pilots?'
        self.assertNotEqual(self.query(q).status,'guess')
        self.read('Bo is not a pilot.')
        self.check(q,'no',[1,3])
    def test_synthesis(self):
        self.read('Beryl was founded in 1860. Jade was founded in 1904.')
        self.check('How many years apart were Beryl and Jade founded?','44',[1,2])
        self.check('Which was founded first, Beryl or Jade?','Beryl',[1,2])
    def test_bridge(self):
        self.read('Crown was directed by Mara Green.','Mara Green (born 1963) is a painter.')
        self.check('In what year was the director of Crown born?','1963',[1,2])
        self.m.withdraw(1,'document')
        self.assertNotEqual(self.query('In what year was the director of Crown born?').status,'guess')
    def test_missing_vs_denied(self):
        self.read('Ina Lake was not born in 1980.',self.right)
        self.assertNotEqual(self.query(self.first).status,'guess')
        self.read('Ina Lake was born in 1980.')
        self.assertNotEqual(self.query(self.first).status,'guess')
        self.m.withdraw(1,'document')
        self.check(self.first,'Ina Lake',[2,3])

