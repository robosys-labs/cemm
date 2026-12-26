import unittest
from dataclasses import replace
from cemm_sapiens.learning_gate import Admission, independent, practice

class EvidenceAtoms(unittest.TestCase):
    def test_objective(self):
        ready=Admission(True,True,False,True,True,False,False)
        self.assertTrue(ready.transferable)
        for flag in ready.__dataclass_fields__:
            row=replace(ready,**{flag:not getattr(ready,flag)})
            self.assertFalse(row.transferable)
            self.assertEqual(row.groundable,flag=='closed')
    def test_strict_independence(self):
        rows=[('a','x'),('a','y'),('a','z'),('b','z'),('c','z')]
        for items in (rows,rows[::-1],rows*4):
            self.assertEqual(independent(items),2)
        self.assertEqual(independent(rows+[('c','x')]),3)
        self.assertEqual(independent(rows[:3]),1)
    def test_repetition_caps(self):
        pair=[('a',.25),('a',.99)]
        self.assertFalse(practice(pair[:1]))
        self.assertEqual(practice(pair*50),(.25,.25))
        self.assertEqual(practice(pair+[('b',.70)]),(.25,.70))

class LearningIntegration(unittest.TestCase):
    def setUp(self):
        from cemm_sapiens import Sapiens
        self.c=Sapiens()

    def test_different_names_same_story_are_not_grounding(self):
        c=self.c
        sentence='Nia carried the basket to Leo.'
        for n in range(3):
            c.read(sentence,source=f'copy{n}')
        self.assertTrue(c.language.active_construction_keys)
        self.assertFalse(c.language.transfer_keys)
        self.assertFalse(c.language._learned_statements('Ada carried the toy to Ben.',transfer=True))
        c.read('Mia carried the parcel to Ben.',source='new')
        self.assertTrue(c.language.transfer_keys)
        self.assertTrue(c.language._learned_statements('Ada carried the toy to Ben.',transfer=True))
        c.retract('new')
        self.assertFalse(c.language.transfer_keys)

    def test_no_consolidation_of_contextual_roles(self):
        c=self.c
        from pathlib import Path
        text=(Path(__file__).resolve().parents[1]/'evaluation/final_a4.txt').read_text(encoding='utf-8').splitlines()[0].split('|')[1]
        for n in range(3):c.read(text,source=f'book{n}')
        self.assertFalse(c.language.transfer_keys)
        self.assertTrue(any(r.get('rejections') for r in c.language.exposures.values()))
        for row in c.language.construction_observations.values():
            self.assertFalse(any(c.current.k.account(r)['references'] for r in row['records']))

    def test_semantic_repetition_cannot_license_itself(self):
        c=self.c
        c.language.learn({'revision':1,'cues':{'cop':['zai'],'stable':['zai'],'state':['zai']}},'form')
        c.observe('lion','attribute','strong',source='sense')
        for n in range(4):c.read('The lion zai strong.',source=f'book{n}')
        self.assertFalse(any(rule['id'].startswith('induced.')
                             for rule in c.language.scene.lex.data['semantic_rules']))
        c.observe('tiger','attribute','hungry',source='sense2')
        c.read('The tiger zai hungry.',source='additional')
        observed=[rule for rule in c.language.scene.lex.data['semantic_rules']
                  if rule['id'].startswith('induced.')]
        self.assertEqual(len(observed),1)
        self.assertAlmostEqual(observed[0]['confidence'],2/3)
        c.retract('sense2')
        self.assertFalse(any(rule['id'].startswith('induced.')
                             for rule in c.language.scene.lex.data['semantic_rules']))

    def test_negative_grounding_does_not_create_positive_lesson(self):
        c=self.c
        c.language.learn({'revision':1,'cues':{'cop':['zai'],'stable':['zai'],'state':['zai']}},'form')
        for n,(subject,value) in enumerate([('lion','strong'),('tiger','hungry')]):
            c.observe(subject,'attribute',value,sign=-1,source=f'sense{n}')
            c.read(f'The {subject} zai {value}.',source=f'book{n}')
        self.assertFalse(any(rule['id'].startswith('induced.')
                             for rule in c.language.scene.lex.data['semantic_rules']))

    def test_defensive_syntax_cache(self):
        s='Nia carried the basket to Leo.'
        x=self.c.language.statements(s)
        x[0].claims[0]['actor']='corrupted'
        self.assertNotEqual(self.c.language.statements(s)[0].claims[0]['actor'],'corrupted')

class PairingAtoms(unittest.TestCase):
    def test_both_orders(self):
        from cemm_sapiens.learning_gate import paired_records
        for changed in ('a','b','ab'):
            self.assertEqual(list(paired_records('a','ab',changed)),[('a','b')])
        self.assertEqual(list(paired_records('a','ab','c')),[])

class DelayedEvidence(unittest.TestCase):
    def test_perception_after_words(self):
        from cemm_sapiens import Sapiens
        c=Sapiens()
        c.language.learn({'revision':1,'cues':{'cop':['zai'],'stable':['zai'],'state':['zai']}},'form')
        for n,(subject,value) in enumerate([('lion','strong'),('tiger','hungry')]):
            c.read(f'The {subject} zai {value}.',source=f'book{n}')
            c.observe(subject,'attribute',value,source=f'sense{n}')
        induced=[r for r in c.language.scene.lex.data['semantic_rules'] if r['id'].startswith('induced.')]
        self.assertEqual(len(induced),1)
        self.assertEqual(set(induced[0]['support']),{'sense0','sense1','book0','book1'})
        c.retract('sense1')
        self.assertFalse(any(rule['id'].startswith('induced.')
                             for rule in c.language.scene.lex.data['semantic_rules']))

class SignedContrast(unittest.TestCase):
    def test_one_scope(self):
        from cemm_sapiens.learning_gate import signed_contrast
        edge=('a','r','o','x',1)
        self.assertTrue(signed_contrast('oxy',[edge,('a','r','o','y',-1)]))
        for alt in [('b','r','o','y',-1),('a','r','o','z',-1),
                    ('a','r','o','x',-1),('a','s','o','y',-1)]:
            self.assertFalse(signed_contrast('oxy',[edge,alt]))
