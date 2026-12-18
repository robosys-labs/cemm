import unittest
from engine import Machine
from questions import ask

class Acquisition(unittest.TestCase):
    def test_shared_restriction(self):
        m=Machine()
        m.retain('Daya is a classical violinist.')
        m.retain('Nell is a classical soloist.')
        q='What else might Nell be?'
        a=ask(m,q,0)
        self.assertEqual((a.a,a.status),('violinist','guess'))
        self.assertEqual(set(a.details['candidates'][0]['support']),{1,2})
        self.assertTrue(a.details['learned'])
        self.assertFalse(m.view(0).history)
        self.assertEqual(ask(m,'What kind of thing is Nell?',0).a,'classical soloist')
        m.retain('Nell is not a violinist.')
        self.assertNotEqual(ask(m,q,0).status,'guess')
        m.withdraw(3,'document')
        self.assertEqual(ask(Machine.load(m.dump()),q,0).a,'violinist')
        m.withdraw(1,'document')
        self.assertNotEqual(ask(m,q,0).status,'guess')
    def test_independent(self):
        m=Machine()
        m.retain('Luis is a jazz flautist. Luis is a jazz vocalist.')
        q='What else might Luis be?'
        self.assertNotEqual(ask(m,q,0).status,'guess')
        m.retain('Tina is not a jazz pianist. Kai might be a jazz guitarist.')
        self.assertNotEqual(ask(m,q,0).status,'guess')
        m.retain('Kia is a jazz drummer. Ron is a jazz bassist.')
        a=ask(m,q,0)
        self.assertEqual(a.status,'clarify')
        self.assertEqual({c['text'] for c in a.details['candidates']},{'drummer','bassist'})
    def test_retraction_after_correction(self):
        m=Machine()
        m.retain('Lux is a short film directed by Mia Grey.')
        m.retain('Lana directed Descent.')
        q='What kind of thing is Descent?'
        self.assertEqual(ask(m,q,0).a,'film')
        m.correct(1,'Lux is a play directed by Mia Grey.',source='document')
        self.assertEqual(ask(m,q,0).a,'play')
        self.assertEqual(ask(m,q,0,asof=2).a,'film')
    def test_deny_qualified_type(self):
        m=Machine()
        m.retain('Rio is an arch designed by Sue. Sue designed Alba. Rio is not an arch.')
        self.assertNotEqual(ask(m,'What kind of thing is Alba?',0).status,'guess')
    def test_block_quoted_verb(self):
        m=Machine()
        m.retain('Rio is an arch “designed by Sue”. Sue designed Alba.')
        self.assertNotEqual(ask(m,'What kind of thing is Alba?',0).status,'guess')
    def test_sibling(self):
        m=Machine()
        m.retain('Hero is a play written by Ada Green, who might leave.')
        m.retain('Ann wrote Fall.')
        self.assertEqual(ask(m,'What kind of thing is Fall?',0).a,'play')

