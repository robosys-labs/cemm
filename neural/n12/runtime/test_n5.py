import unittest
from engine import Machine
from bilateral import Reader
class Meaning(unittest.TestCase):
    def test_complete_date(self):
        txt='The station opened on April 13, 1990.'
        self.probe(txt,'When did the station open?','April 13, 1990',[1])
        self.probe(txt,'In what year did the station open?','1990',[1])
    def test_quantity(self):
        self.probe('The park holds 150 trees. The garden holds 37 trees.','How many trees does the park hold?','150',[1])
        m=Machine();m.retain('The garden holds 37 trees.')
        self.assertNotEqual(Reader().read(m,'How many trees does the park hold?').reply.status,'guess')
    def test_statement(self):
        opts=['Nora called Isha.','Felix called Nora.','Felix called Isha.','Nora called Felix.']
        self.probe('Isha called Felix. Nora called Isha.','Which statement is true?',opts[0],[2],opts)
    def test_completion(self):
        self.probe('Isha called Felix. Nora called Isha.','Isha called ___.','Felix',[1],['Nora','Isha','Felix','Alan'])
    def test_statement_join(self):
        opts=['The pilot fixed the radio.','The painter fixed the radio.','The nurse bought the radio.']
        self.probe('Tara is a pilot. Ada is a painter. Tara fixed the radio.','Which statement is true?',opts[0],[1,3],opts)
    def test_unrelated_modifier(self):
        from grounded5 import Chart
        c=Chart([(1,'Lea won the 1995 prizes.')])
        self.assertFalse(any(dict(f.literal.atom.args).get('role:predicate')=='quantity' for f in c.facts))
    def test_calendar_attachment(self):
        m=Machine();m.retain('Lea opened the shop near the gallery in 1988.')
        self.assertNotEqual(Reader().read(m,'When did Lea open the gallery?').metrics['route'],'meaning')
    def test_missing_support(self):
        for text,q in [('Nilo is in Veda.','Which place contains Nilo indirectly?'),
                       ('Zara opened the window.','Which nurse opened the window?'),
                       ('Nia opened the museum.','Who closed the museum?'),
                       ('Isha called Felix.','Who called Isha?')]:
            m=Machine();m.retain(text)
            self.assertNotEqual(Reader().read(m,q).reply.status,'guess',text)
    def probe(self,text,q,expect,sites,options=None):
        r=Reader();m=Machine();m.retain(text);before=m.dump()
        a=r.read(m,q,choices=options)
        self.assertEqual(m.dump(),before)
        self.assertEqual(a.reply.a,expect)
        self.assertEqual(a.metrics['route'],'meaning')
        self.assertEqual(a.metrics['sites'],sites)
        self.assertTrue(a.metrics['meaning']['rules'])
        for i in sites:
            n=Machine.load(before);n.withdraw(i,'document')
            self.assertEqual(r.read(n,q,asof=m.clock,choices=options),a)
            b=r.read(n,q,choices=options)
            self.assertFalse(b.metrics.get('route')=='meaning' and b.reply.a==expect)
        return a
    def test_where(self):
        self.probe('Nilo is in Veda. A drum sounded. Veda is in Pati.','Which place contains Nilo indirectly?','Pati',[1,3])
    def test_history(self):
        self.probe('The lamp was blue. The lamp turned yellow.','What color was the lamp before it turned yellow?','blue',[1,2])
    def test_color(self):
        self.probe('The bag was yellow. The kite was blue.','What color was the bag?','yellow',[1],['red','blue','yellow'])
    def test_relation(self):
        self.probe('Uma built the house. Ida repaired the house.','Who repaired the house?','Ida',[2])
    def test_year(self):
        self.probe('Lea closed the shop in 1988. A train arrived.','When did Lea close the shop?','1988',[1])
    def test_type(self):
        self.probe('Zara is a nurse. Biko is a teacher. Zara opened the window.','Which nurse opened the window?','Zara',[1,3])
    def test_alias(self):
        self.probe('The dog was named Juno. Juno chased a rabbit.','What did the dog chase?','a rabbit',[1,2])
    def test_signed(self):
        for txt in ['Arin did not build the shed.','Arin may build the shed.','Arin built the shed. Arin did not build the shed.']:
            m=Machine();m.retain(txt);a=Reader().read(m,'Who built the shed?')
            self.assertFalse(a.reply.status=='guess' and a.reply.a=='Arin')
    def test_episodes(self):
        m=Machine()
        for i in range(5):m.episode('temperature',2,i<4,'origin'+str(i),through=2)
        m.episode('temperature',2,True,'origin1',through=2)
        m.episode('temperature',3,False,'origin10',through=2)
        r=Reader()
        self.assertEqual(r.read(m,'How often did temperature stay the same after 2 hours?',at=3).reply.a,'4 of 5')
        self.assertNotEqual(r.read(m,'How often did temperature stay the same after 2 hours?',at=1).reply.status,'guess')
    def test_axis(self):
        m=Machine(policies={'temperature':None});m.entity('oven','oven')
        for i,t in enumerate(['cold','cold','hot','warm']):
            m.fact('oven','temperature',t,at=i,verified=True,origin='obs'+str(i))
        q='How often did the temperature of the oven stay the same after 1 hour?'
        r=Reader()
        self.assertEqual(r.read(m,q,at=4).reply.a,'1 of 2')
        self.assertEqual(r.read(m,'What was the temperature of the oven previously?',at=3).reply.a,'hot')
        self.assertEqual(r.read(m,q,at=2).reply.a,'1 of 1')
    def test_rule_explanation(self):
        self.probe('If the wire melts, the relay opens. If the relay opens, the motor stops. The wire melts.',
            'Why did the motor stop?','the relay opens',[1,2,3])
    def test_cross_source(self):
        m=Machine();m.retain('The dog was named Juno.',source='A');m.retain('Juno chased a rabbit.',source='B')
        self.assertNotEqual(Reader().read(m,'What did the dog chase?').metrics['route'],'meaning')
