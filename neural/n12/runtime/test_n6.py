import unittest,tempfile
from pathlib import Path
from engine import Machine
from bilateral import Reader

def journal(text):
    m=Machine();m.retain(text)
    return m
class Links(unittest.TestCase):
    def test_no_tautological_definition(self):
        n=journal('The silver kite crossed the hill.')
        self.assertNotEqual(Reader().read(n,'What is the silver kite?').metrics['route'],'meaning')
        n=journal('The silver kite is a toy.')
        self.assertEqual(Reader().read(n,'What is the silver kite?').reply.a,'toy')
    def test_measure(self):
        self.check('The company suffered a loss of five coins.','What loss did the company suffer?','five coins',[1])
    def test_compound(self):
        self.check('The mayor united the northern and southern towns.','Which towns did the mayor unite?','northern and southern towns',[1])
    def test_between(self):
        self.check('The silver arrow moves between the gates.','Which arrow moves between the gates?','silver arrow',[1])
    def test_parallel(self):
        self.check('The silver arrow moves between the gates, and the wooden arrow moves between the trees.',
          'Which arrow moves between the gates?','silver arrow',[1])
    def test_second_clause(self):
        self.check('Mira left town and the company suffered a loss of five coins.','What loss did the company suffer?','five coins',[1])
    def test_symmetric(self):
        self.check('The second equation connects heat with the concept of work.','Which equation connects work with heat?','second equation',[1])
    def test_directional(self):
        z=Reader().read(journal('The green bus carried Pete with Bob.'),'Which bus carried Bob with Pete?')
        self.assertNotEqual(z.metrics['route'],'meaning')
    def test_instrument(self):
        self.check('The annual festival starts by using drums.','Which festival starts with drums?','annual festival',[1])
    def test_coherent(self):
        n=journal('The green car drove past the park. The blue car stopped near the lake.')
        self.assertNotEqual(Reader().read(n,'Which car drove past the lake?').metrics['route'],'meaning')
    def test_by_state(self):
        self.check('The gate was green. Mina locked the gate.','What color was the gate that Mina locked?','green',[1,2])
    def test_actor_location(self):
        self.check('Mira lived in Oslo. Mira painted the fence.','Where did the person who painted the fence live?','Oslo',[1,2])
    def test_missing_endpoints(self):
        self.assertNotEqual(Reader().read(journal('She carried a telescope.'),'What did the biologist carry?').reply.status,'guess')
        for a,b,q in [('Mira lived in Oslo.','Mira painted the fence.','Where did the person who painted the fence live?'),
                      ('The gate was green.','Mina locked the gate.','What color was the gate that Mina locked?'),
                      ('Iris is an engineer.','Iris opened the gate.','What did the engineer open?')]:
            for t in [a,b]:self.assertNotEqual(Reader().read(journal(t),q).reply.status,'guess',t)
    def test_projected_head(self):
        from binding6 import boundary
        proof={'rules':['rule:typed-event'],'support':[{'roles':{'role:category':'kite'}}]}
        self.assertEqual(boundary('silver kite','silver',proof),'silver')
        self.assertEqual(boundary('silver kite','kite',proof),'silver kite')
        self.assertEqual(boundary('Pale silver kite','silver',proof),'Pale silver kite')
    def check(self,text,q,expected,sites):
        r=Reader();m=journal(text);raw=m.dump();ans=r.read(m,q)
        self.assertEqual(raw,m.dump())
        self.assertEqual(ans.metrics['route'],'meaning',ans.reply.a)
        self.assertEqual(ans.reply.a,expected)
        self.assertEqual(ans.metrics['sites'],sites)
        self.assertGreaterEqual(len(ans.metrics['meaning']['support']),2)
        for site in range(1,m.clock+1):
            n=Machine.load(raw);n.withdraw(site,'document')
            self.assertEqual(ans,r.read(n,q,asof=m.clock))
            cut=r.read(n,q)
            if site in sites:self.assertFalse(cut.metrics['route']=='meaning' and cut.reply.a==expected)
            else:self.assertEqual(cut.reply.a,expected)
    def test_coref(self):
        self.check('Mira was a pilot. A train arrived. She repaired the radio.','Which pilot repaired the radio?','Mira',[1,3])
    def test_description(self):
        self.check('Nia was a pilot. The pilot repaired the radio.','Who repaired the radio?','Nia',[1,2])
    def test_appositive(self):
        self.check('Nia, a pilot, fixed the radio.','Which pilot fixed the radio?','Nia',[1])
    def test_arg(self):
        self.check('Iris is an engineer. Iris opened the gate.','What did the engineer open?','the gate',[1,2])
    def test_embedded(self):
        self.check('The wind surrounds the town of Rainford.','What town is surrounded by the wind?','Rainford',[1])
    def test_head(self):
        self.check('The silver kite crossed the hill.','Which kite crossed the hill?','silver kite',[1])
    def test_reverse(self):
        self.check('Asha is a sculptor. The statue was made by Asha.','What did the sculptor make?','statue',[1,2])
    def test_location_by_role(self):
        self.check('Mira is a dancer. Mira worked in London.','Where did the dancer work?','London',[1,2])
    def test_ambiguity(self):
        for s in ['Mira is a pilot. Ola is a pilot. She repaired the radio.',
                  'Mira is a pilot. Ben greeted Mira. She repaired the radio.',
                  'Mira was not a pilot. She repaired the radio.',
                  'Mira was a pilot. She might repair the radio.',
                  'Mira is a pilot. She did not repair the radio.']:
            a=Reader().read(journal(s),'Which pilot repaired the radio?')
            self.assertNotEqual(a.metrics['route'],'meaning',s)
    def test_chain(self):
        self.check('Sera was a biologist. She carried a telescope.','What did the biologist carry?','a telescope',[1,2])
    def test_reversed_control(self):
        t='Mira was a pilot. Ada thanked Mira.'
        self.assertNotEqual(Reader().read(journal(t),'Which pilot thanked Ada?').metrics['route'],'meaning')
    def test_reviewed(self):
        from lexeme6 import Lessons
        l=Lessons();m=journal('Ada mended the gate. Ada repaired the gate.')
        tag=l.review(m,'mended','repaired',domain='craft')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bank.json';l.save(p)
            l=Lessons.load(p)
        r=Reader(concepts=l,domain='craft')
        target=journal('Asha is a pilot. Asha mended the radio.')
        q='Which pilot repaired the radio?'
        self.assertEqual(r.read(target,q).metrics['route'],'meaning')
        self.assertEqual(r.read(target,q).reply.a,'Asha')
        self.assertNotEqual(Reader(concepts=l,domain='sport').read(target,q).metrics['route'],'meaning')
        l.revoke(tag)
        self.assertNotEqual(r.read(target,q).metrics['route'],'meaning')
    def test_block_review(self):
        from lexeme6 import Lessons
        for txt in ['Iris praised Ben. Ben thanked Iris.','Iris praised Ben. Iris did not thank Ben.']:
            with self.assertRaises(ValueError):Lessons().review(journal(txt),'praised','thanked',domain='craft')
    def test_reverse_learning(self):
        from transfer_bank import TransferBank
        m=journal('Iris was a pilot. Iris mended the chair.')
        r=Reader()
        self.assertGreater(r.learn_connection(m,'Which pilot mended the chair?'),0)
        b=TransferBank();tag=b.export(r,m,domain='repairs')
        self.assertEqual(next(iter(b.entries.values())).signature[0],'who')
        m.withdraw(1,'document')
        with self.assertRaises(ValueError):TransferBank().export(r,m,domain='repairs')
        r=Reader(bank=b,domain='repairs')
        q='Who mended the gate?'
        n=journal('Lena mended the gate.')
        a=r.read(n,q);self.assertIn(tag,a.metrics['portable'])
        self.assertEqual(a.reply.a,'Lena')
        b.revoke(tag);self.assertFalse(r.read(n,q).metrics.get('portable'))
    def test_intervention(self):
        from neuro_infer import predict
        text='Mira repaired the radio. Mira closed the window.'
        p=predict(text,'Who closed the window?',True)
        z=predict(text,'Who closed the window?',True,links=False)
        self.assertFalse((p.logits==z.logits).all())
        from option_review import rank
        opts=['the radio','the window','the chair','the gate']
        x=rank(p,opts,trace=True)[-1]
        self.assertEqual(len(x['connected']),4)
