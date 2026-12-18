import unittest
from engine import Machine
from questions import ask

class Reduction(unittest.TestCase):
    def test_complete_name(self):
        a=self.ask('Kai Lora Tanner (born 1974) is an artist. Reva Vale (born 1998) is a poet.',
                   'Who was born first, Kai Tanner or Reva Vale?')
        self.assertEqual(a.a,'Kai Lora Tanner')
        self.assertIn('Kai Tanner',str(a.details['candidates'][0]['name_variants']))
    def test_partial_scope(self):
        a=self.ask('Ari is a poet. “Ari designed Echo.”','Which poet designed Echo?')
        self.assertNotEqual(a.status,'guess')
    def test_current_correction(self):
        m=Machine()
        m.retain('Kei is a painter. Kei designed Echo.')
        m.retain('Kei did not design Echo.')
        a=ask(m,'Which painter designed Echo?',0)
        self.assertNotEqual(a.status,'guess')
        self.assertEqual(a.details['state'],'disputed')
    def test_single_quoted(self):
        a=self.ask("Ari is a poet. Ari 'designed' Echo.",'Which poet designed Echo?')
        self.assertNotEqual((a.details or {}).get('operation'),'typed actor')
    def test_qualified_description(self):
        t='The kite (plural kites) is the light, often bright, toy of a child.\n\nThe festival featured kites and flags.'
        a=self.ask(t,'The festival featured what bright toy?')
        self.assertEqual(a.a,'kite')
        self.assertEqual(a.details['operation'],'linked description')
        self.assertEqual(set(a.details['candidates'][0]['support']),{1,2})
        self.assertIn('often bright',str(a.details['candidates'][0]['inputs']))
    def test_restricted_not_admitted(self):
        a=self.ask('The kite is the possible bright toy of a child.\n\nThe festival featured kites and flags.',
                   'The festival featured what bright toy?')
        self.assertNotEqual((a.details or {}).get('operation'),'linked description')
    def test_link_needs_both(self):
        m=Machine()
        m.retain('The kite is the bright toy of a child.\n\nThe festival featured kites and flags.')
        q='The festival featured what bright toy?'
        self.assertEqual(ask(m,q,0).details['operation'],'linked description')
        m.withdraw(2,'document')
        self.assertNotEqual((ask(m,q,0).details or {}).get('operation'),'linked description')
    def test_scope_of_conflict(self):
        a=self.ask('The kite is the bright toy of a child.\n\nThe festival did not feature kites.',
                   'The festival featured what bright toy?')
        self.assertNotEqual((a.details or {}).get('operation'),'linked description')
    def ask(self,text,q):
        m=Machine()
        m.retain(text)
        return ask(m,q,0,audit=True)
    def test_measure(self):
        a=self.ask('Raya is 18 km west of Brin, about 96 km south of Nox.',
                   'Raya is how many km west of Brin?')
        self.assertEqual(a.a,'18 km')
        self.assertEqual(a.details['operation'],'qualified measure')
        self.assertTrue(a.details['candidates'][0]['assumption'])
    def test_anchor(self):
        a=self.ask('Raya is 18 km west of Brin. Nox is 32 km west of Brin.',
                   'Nox is how many km west of Brin?')
        self.assertEqual(a.a,'32 km')
        self.assertEqual(a.details['candidates'][0]['support'],[2])
    def test_measure_conflict(self):
        a=self.ask('Nox is 32 km west of Brin. Nox is 94 km west of Brin.',
                   'Nox is how many km west of Brin?')
        self.assertEqual(a.status,'clarify')
    def test_signed_measure(self):
        a=self.ask('Nox is 32 km west of Brin. Nox is not 32 km west of Brin.',
                   'Nox is how many km west of Brin?')
        self.assertNotEqual(a.status,'guess')
    def test_link(self):
        a=self.ask('Lark is a city in High County.\n\nDara Jay was born in Lark.',
                   'In which county did the birth of Dara Jay take place?')
        self.assertTrue(a.details['paths'])
        c=next(c for c in a.details['candidates'] if c['text']=='High County')
        self.assertEqual(set(c['support']),{1,2})
    def test_typed_options(self):
        a=self.ask('Lex Rao is an architect. Ben Hart is a dancer.',
                   'Which person is a dancer, Lex Rao or Ben Hart?')
        self.assertEqual(a.a,'Ben Hart')
        self.assertEqual(a.details['operation'],'named alternatives')
        self.assertTrue(a.details['candidates'][0]['assumption'])
        self.assertIn('Lex Rao',str(a.details['candidates']))
    def test_both_options(self):
        a=self.ask('Lex Rao is a dancer. Ben Hart is a dancer.',
                   'Which person is a dancer, Lex Rao or Ben Hart?')
        self.assertEqual(a.status,'clarify')
    def test_no_tentative_as_teaching(self):
        a=self.ask('Lex Rao is a dancer. Ben Hart is not a dancer. Ben Hart scored Echo.',
                   'Which dancer scored Echo?')
        self.assertEqual(a.status,'clarify')
        self.assertEqual(a.details['state'],'contradicted')
        self.assertEqual(a.details['answer_state'],'unresolved')
    def test_prior_scope(self):
        a=self.ask('Ari is a singer. Ari won Dawn.','Which singer won Dawn?')
        self.assertIn(1,a.details['candidates'][0]['support'])

