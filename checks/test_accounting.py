"""Cross-component tests for source coverage, role inversion and discourse."""
import tempfile,unittest
from pathlib import Path
from cemm_sapiens import Sapiens
from cemm_sapiens.proof import validate

class Integration(unittest.TestCase):
    def test_unknown_and_repeated(self):
        c=Sapiens().read('Zzqzz! Zzqzz Zzqzz?')
        for b in c.account()['records'].values():
            self.assertTrue(b['accounted'] and b['intact'])
            self.assertFalse(b['targets_complete'])
            self.assertEqual(''.join(u['surface'] for u in b['units']),b['text'].replace(' ',''))
            for u in b['units']:
                if u['surface']=='Zzqzz':self.assertEqual(u['status'],'unresolved')
        self.assertEqual(len(c.account()['records']),2)

    def test_non_destructive_question(self):
        c=Sapiens().read('Nia turned the lamp off.')
        b=c.account()
        q=c.account('What did Nia turn on?')['question']
        self.assertTrue(q['accounted'])
        self.assertFalse(q['targets_complete'])
        self.assertIsNone(c.decide('What did Nia turn on?').value)
        self.assertEqual(c.decide('What did Nia turn off?').value,'lamp')
        self.assertEqual(c.account(),b)

    def test_unchanged_source_required(self):
        c=Sapiens().read('Nia turned off the lamp.')
        d=c.decide('What did Nia turn off?')
        self.assertTrue(validate(c.current,d))
        c.nucleus.accounts['r1']['units'].pop()
        self.assertFalse(validate(c.current,d))
        self.assertFalse(c.nucleus.check_account('r1'))

    def test_unanchored_binding_required(self):
        c=Sapiens().read('Mia found a kitten. It slept on the rug.')
        v=c.current
        a,b=v.claims
        self.assertEqual(dict(a.roles)['item'],dict(b.roles)['actor'])
        self.assertTrue(c.nucleus.check_account('r2'))
        c.nucleus._event_index[a.uid].roles.pop('item')
        self.assertFalse(c.nucleus.check_account('r2'))
        c=Sapiens().read('The sky was blue.')
        k=c.nucleus
        uid=next(x.uid for x in c.current.claims if x.uid not in k.readings)
        self.assertTrue(k.reconstruct(uid)['bindings_intact'])
        k._event_index[uid].roles.clear()
        self.assertFalse(k.reconstruct(uid)['bindings_intact'])

    def test_particle_and_landmark(self):
        for s in ['Lena put on her coat.','Lena put her coat on.']:
            c=Sapiens().read(s)
            fields=dict(c.current.claims[0].roles)
            self.assertIn('particle',fields)
            self.assertNotIn('location',fields)
            self.assertEqual(c.decide('What did Lena put on?').value,'coat')
            self.assertIsNone(c.decide('Where did Lena put the coat?').value)
        c=Sapiens().read('Lena put her coat on the chair.')
        self.assertNotIn('particle',dict(c.current.claims[0].roles))
        self.assertIsNone(c.decide('What did Lena put on?').value)
        self.assertEqual(c.decide('What did Lena put her coat on?').value,'chair')

    def test_dependencies_and_withdrawal(self):
        c=Sapiens().read('Mira found a kitten.',source='first')
        c.read('She carried it to the barn. She fed it.',source='later')
        self.assertEqual(c.decide('What did Mira feed?').value,'kitten')
        self.assertTrue(c.account()['records']['r3']['references'])
        with tempfile.TemporaryDirectory() as path:
            p=Path(path)/'snapshot'
            c.save(p)
            copy=Sapiens.load(p)
            self.assertEqual(copy.account(),c.account())
            copy.retract('first')
            self.assertNotIn('r1',copy.account()['records'])
            self.assertIsNone(copy.decide('What did Mira feed?').value)

    def test_partitive_agreement(self):
        c=Sapiens().read('A bird flew to one of the ropes that held it. The bird pecked it.')
        p,q,r=c.current.claims
        x=dict(p.roles)['to']
        self.assertIn('partitive',c.nucleus.entities[x].types)
        self.assertEqual(x,dict(q.roles)['actor'])
        self.assertEqual(x,dict(r.roles)['item'])
        self.assertTrue(c.nucleus.reconstruct(p.uid)['complete'])

    def test_live_alias_required_without_legacy_anchor(self):
        c=Sapiens().read('The sky was blue.')
        k=c.nucleus
        uid=next(x.uid for x in c.current.claims if x.uid not in k.readings)
        self.assertTrue(k.reconstruct(uid)['witnesses'])
        k.entities[k._event_index[uid].roles['actor']].aliases.clear()
        self.assertFalse(k.check_account('r1',uid))
        self.assertTrue(k.reconstruct(uid)['broken'])

    def test_open_vocabulary_and_motion_boundary(self):
        c=Sapiens().read('Lou turned on the vesk.')
        self.assertEqual(c.decide('What did Lou turn on?').value,'vesk')
        self.assertNotIn('location',dict(c.current.claims[0].roles))
        c=Sapiens().read('A dog followed Nina home.')
        fields=dict(c.current.claims[0].roles)
        self.assertEqual(c.current.display(fields['item']),'Nina')
        self.assertEqual(c.current.display(fields['to']),'home')

    def test_local_owner(self):
        c=Sapiens().read('Lee put the cup on a stack of books.')
        fields=dict(c.current.claims[0].roles)
        self.assertEqual(c.current.display(fields['location/possessor']),'books')
        self.assertNotIn('possessor',fields)
        self.assertEqual(c.decide('What did Lee put on the stack?').value,'cup')
