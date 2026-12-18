import unittest,tempfile
from pathlib import Path
from bilateral import Reader
from engine import Machine,BUILTINS

def story(t):
    m=Machine();m.retain(t);return m
def run(m,q,opts=None,**kw):
    prev=m.dump()
    z=Reader().read(m,q,choices=opts,**kw)
    assert prev==m.dump()
    return z

class Translation(unittest.TestCase):
    def test_reference(self):
        m=story("Kai owned a drum. He handed the drum to Gia. A star shone. Gia gave the drum to Lea.")
        q="Why could Gia give the drum to Lea?"
        z=run(m,q)
        self.assertEqual(z.reply.a,'He handed the drum to Gia')
        self.assertEqual(z.metrics['sites'],[1,2,4])
        self.assertTrue(z.metrics['causal']['translation'])
        at=m.clock;m.withdraw(1,'document')
        self.assertNotEqual(run(m,q).reply.status,'guess')
        self.assertEqual(run(m,q,asof=at),z)
    def test_location(self):
        m=story("Maya was in the school. She walked to the quay. It rained. She went to the square.")
        self.assertEqual(run(m,'Where is Maya now?').reply.a,'square')
        z=run(m,'Where did Maya go?',["At school","The square","Her room"])
        self.assertEqual(z.rank,1)
        self.assertNotEqual(run(story("Maya and Kia went to town. She walked to the quay."),'Where is Maya now?').metrics.get('path'),'causal proof')
    def test_motive(self):
        m=story("Vik needed a ticket. He went to the terminal to buy a ticket. A taxi stopped.")
        q="Why did Vik go to the terminal?"
        opts=['To buy a ticket','To stop a taxi','To see a friend']
        z=run(m,q,opts)
        self.assertEqual(z.reply.a,opts[0]);self.assertEqual(z.metrics['sites'],[1,2])
        self.assertEqual(z.metrics['causal']['mode'],'purpose')
        self.assertEqual(run(m,q,opts[::-1]).rank,2)
        n=Machine.load(m.dump());n.withdraw(1,'document')
        self.assertNotEqual(run(n,q,opts).reply.status,'guess')
        at=m.clock;m.withdraw(2,'document')
        self.assertNotEqual(run(m,q,opts).reply.status,'guess')
        self.assertEqual(run(m,q,opts,asof=at),z)
    def test_payment(self):
        q="Why couldn't Rose buy the watch?"
        opts=['She had no savings','She left her wallet at home','The shop was closed']
        m=story('Rose wanted to buy the watch. Rose left her wallet at home. Rose reached the shop.')
        z=run(m,q,opts)
        self.assertEqual(z.rank,1);self.assertEqual(z.metrics['causal']['mode'],'prerequisite')
        self.assertEqual(z.metrics['sites'],[1,2,3])
        for i in (1,2,3):
            n=Machine.load(m.dump());n.withdraw(i,'document')
            self.assertNotEqual(run(n,q,opts).reply.status,'guess')
    def test_no_unverified_transfer(self):
        for verb in ['never handed','might hand','did not give','promised to give']:
            m=story('Ben owned the pen. He '+verb+' the pen to Gil. Gil gave the pen to Pat.')
            self.assertNotEqual(run(m,'Why could Gil give the pen to Pat?').reply.status,'guess')
    def test_status(self):
        for txt,expect in [('Iris is a pilot.','missing'),('Iris is a pilot. Iris might fly Storm.','uncertain'),
               ('Iris is a pilot. Iris did not fly Storm.','negative')]:
            z=run(story(txt),'Which pilot flew Storm?')
            self.assertNotEqual(z.reply.status,'guess')
            self.assertEqual(z.metrics['interpretation']['condition'],expect)
    def test_memory(self):
        from transfer_bank import TransferBank
        m=story("Ena Grey glorped Toro.")
        r=Reader();r.learn(m,"Who glorped Toro?")
        b=TransferBank();tag=b.export(r,m,domain="club")
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'skills.json';b.save(p);b=TransferBank.load(p)
            self.assertNotIn('Ena',p.read_text())
            new=story("Ola Green glorped Moto.")
            q="Who glorped Moto?"
            s=Reader(bank=b,domain="club")
            z=s.read(new,q)
            self.assertEqual(z.metrics['portable'],[tag])
            self.assertEqual(z.metrics['teacher_sites'],[])
            self.assertFalse(Reader(bank=b,domain='another').read(new,q).metrics.get('portable'))
            self.assertFalse(s.read(new,q,asof=new.clock).metrics.get('portable'))
            b.revoke(tag);self.assertFalse(s.read(new,q).metrics.get('portable'))
    def test_separation(self):
        m=Machine();m.retain("Vik wanted a book.",source="x");m.retain("He walked to the library to get a book.",source="y")
        self.assertNotEqual(run(m,'Why did Vik walk to the library?').metrics.get('route'),'causal')
    def test_type_source_required(self):
        m=story("Jon is a baker. A cake was made by Jon.")
        m.withdraw(1,'document')
        self.assertNotEqual(run(m,'Which baker made a cake?').reply.status,'guess')
    def test_unknown_operation(self):
        from transfer_bank import TransferBank
        b=TransferBank()
        tag=b.demonstrate("Alma swipped the horn to Bina.",domain="club",
            prior=('horn','owner','alma'),effect=('horn','owner','bina'))
        m=story('Zed owned the cap. Zed swipped the cap to Nia. Nia gave the cap to Dan.')
        r=Reader(bank=b,domain="club");q='Why could Nia give the cap to Dan?'
        self.assertEqual(r.read(m,q).reply.a,'Zed swipped the cap to Nia')
        self.assertNotEqual(r.read(m,q,asof=m.clock).reply.status,'guess')
        with tempfile.TemporaryDirectory() as td:
            file=Path(td)/'b.json';b.save(file);backup=TransferBank.load(file)
            self.assertEqual(Reader(bank=backup,domain="club").read(m,q).reply.a,'Zed swipped the cap to Nia')
            self.assertNotIn('Alma',file.read_text())
        b.revoke(tag)
        self.assertNotEqual(r.read(m,q).reply.status,'guess')
        with self.assertRaises(ValueError):
            b.demonstrate("Alma swipped the horn to Bina.",domain='club',
                prior=('horn','owner','dave'),effect=('horn','owner','bina'))
