import unittest,tempfile
from pathlib import Path
from engine import Machine
from bilateral import Reader

class CausalReading(unittest.TestCase):
    def test_rule_intervention(self):
        m=Machine()
        m.retain('If the float rises, the switch closes. If the switch closes, the pump starts. The float rises.')
        r=Reader();at=m.clock
        q='Does the pump start?'
        before=m.dump()
        a=r.read(m,q)
        self.assertEqual(a.reply.a,'Yes')
        self.assertEqual(a.metrics['sites'],[1,2,3])
        self.assertEqual(m.dump(),before)
        m.withdraw(3,'document')
        self.assertNotEqual(r.read(m,q).reply.status,'guess')
        self.assertEqual(r.read(m,q,asof=at),a)
        self.assertEqual(r.read(m,'What ultimately happens if the float rises?').reply.a,'the pump starts')
        self.assertNotEqual(r.read(m,q).reply.status,'guess')
    def test_rule_no_self_justification(self):
        a=self.runq('If the door opens, the bell rings. If the bell rings, the door opens.','Does the bell ring?')
        self.assertNotEqual(a.reply.status,'guess')
    def test_rule_conflict(self):
        a=self.runq('If the float rises, the pump starts. The float rises. The float does not rise.','Does the pump start?')
        self.assertNotEqual(a.reply.status,'guess')
    def runq(self,text,q):
        m=Machine();m.retain(text)
        before=m.dump();z=Reader().read(m,q)
        self.assertEqual(m.dump(),before)
        return z
    def test_chain(self):
        m=Machine();m.retain('Frost caused a fracture. A fracture caused a leak. A leak caused flooding.')
        r=Reader();q='What was the root cause of flooding?'
        at=m.clock
        a=r.read(m,q)
        self.assertEqual(a.reply.a,'Frost')
        self.assertEqual(a.metrics['sites'],[1,2,3])
        self.assertEqual(r.read(m,'What was the final effect of frost?').reply.a,'flooding')
        self.assertEqual(r.read(m,'What caused flooding?').reply.a.lower(),'a leak')
        self.assertEqual(r.read(m,'Did frost cause flooding?').reply.a,'Yes')
        self.assertNotEqual(r.read(m,'Did flooding cause frost?').reply.a,'Yes')
        m.withdraw(2,'document')
        self.assertNotEqual(r.read(m,q).reply.status,'guess')
        self.assertEqual(a,r.read(m,q,asof=at))
    def test_guards(self):
        for text in ['Heat might cause cracks. Cracks caused collapse.',
              'Heat caused cracks. Cracks did not cause collapse.',
              'Heat caused cracks. Cracks caused heat. Cracks caused collapse.',
              'Heat caused cracks. Cold caused cracks. Cracks caused collapse.',
              'Heat happened. Cracks happened. Collapse followed.',
              'Heat caused cracks. Cracks caused collapse. Cracks did not cause collapse.']:
            self.assertNotEqual(self.runq(text,'What was the root cause of collapse?').reply.status,'guess',text)
    def test_owner(self):
        m=Machine();m.retain('Ice caused delays.',source='a');m.retain('Delays caused losses.',source='b')
        self.assertNotEqual(Reader().read(m,'What was the root cause of losses?').reply.status,'guess')
    def test_learner(self):
        r=Reader();m=Machine();m.retain('Eva Cole glorped Rio.',source='tutor')
        r.teach(m,'Who glorped Rio?','Eva Cole',sites=[1],source='tutor')
        m.retain('Lia Brown glorped Ada.',source='tutor')
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'lesson.json'
            r.save_lessons(m,file)
            n=Machine.load(m.dump());r=Reader()
            self.assertEqual(r.load_lessons(n,file),1)
            z=r.read(n,'Who glorped Ada?',source='tutor')
            self.assertEqual(z.metrics.get('learned_proposal'),'Lia Brown')
            self.assertGreater(z.metrics['feedback'],0)
            self.assertEqual(z.reply.a,'Lia Brown')
            n.withdraw(1,'tutor')
            self.assertFalse(r.read(n,'Who glorped Ada?',source='tutor').metrics['feedback'])
            with self.assertRaises(ValueError):r.load_lessons(Machine(),file)
    def test_review(self):
        z=self.runq('Eamon made a chair. Tara made a clock.','Who made the chair?')
        self.assertIn('arbitration',z.metrics)
    def test_no_fact(self):
        a=self.runq('Storms caused flooding. Flooding caused delays.','What was the root cause of delays?')
        self.assertEqual(a.reply.status,'guess')
        self.assertTrue(a.metrics['causal']['live'])
