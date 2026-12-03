"""Invariants for revisable source explanations, not exact parser rankings."""
import tempfile
import unittest
from pathlib import Path
from cemm_grounded import Engine, Gap
from cemm_grounded.continuous_meaning import ContinuousMeaning


def reader(e,text):
    s=ContinuousMeaning(e,relational_composition=True,incremental=True)
    s.append(text)
    return s


def models(s):return s.inspect()['consensus']['operation_dependencies']


def outcomes(s):
    out=[]
    for d in models(s):
        if d['status']!='partial_operation_reuse':continue
        r=d['rehearsal']
        out.extend((v[0]['name'],v[1],v[2]) for v in r['evaluated_effects']+r['conditional_conclusions'])
    return out


def doc(id,text):return {'id':id,'text':text}


class ExplanationLearning(unittest.TestCase):
    def test_consequence_reuse_without_lexical_equivalence(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A machine frints food.')
            self.assertFalse(outcomes(s))
            r=s.acquire([doc('lesson','If a machine frints food, the food becomes cold.')])
            self.assertTrue(r['action_models'])
            self.assertIn(('object','cold',True),outcomes(s))
            self.assertNotIn('frints',e.w.forms)
            self.assertFalse(e.w.events)
            self.assertNotIn(s.converse('Is food cold?')['status'],{'supported','probable'})
            self.assertTrue(next(n for n in s.learning_needs() if n['surface']=='frints')['known_consequences'])
            self.assertTrue(models(s)[0]['model_sources'])
            self.assertTrue(all(not d['rehearsal']['actual_occurrence'] for d in models(s) if 'rehearsal' in d and 'actual_occurrence' in d['rehearsal']))

    def test_correction_and_transfer_reopen(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'db'
            with Engine(db,diagnostics=False) as e:
                s=reader(e,'A person daxes a container. A device is gray.')
                s.acquire([doc('lesson','If a person daxes a container, the container becomes open.')])
                self.assertIn(('object','open',True),outcomes(s))
                t=reader(e,'A child daxes a box.')
                self.assertIn(('object','open',True),outcomes(t))
                prior=e.seq;original=s.text
                s.correct_explanation(1,doc('correction','If a person daxes a container, the container becomes closed.'))
                ops=[r[0] for r in e.db.execute('SELECT op FROM episode_log WHERE seq>?',(prior,)) if r[0]!='progress']
                self.assertEqual(ops,['replace'])
                self.assertEqual(original,s.text)
                for session in (s,t):
                    self.assertIn(('object','open',False),outcomes(session))
                    self.assertNotIn(('object','open',True),outcomes(session))
                self.assertEqual(s.converse('Is the device gray?')['status'],'supported')
                self.assertFalse(outcomes(reader(e,'A child daxes a computer.')))
            with Engine(db,diagnostics=False) as e:
                t=reader(e,'An adult daxes a bottle.')
                self.assertIn(('object','open',False),outcomes(t))
                e.withdraw(1)
                self.assertFalse(outcomes(t))
                self.assertFalse(e.w.events)

    def test_rejected_revision_is_atomic(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A person daxes a container.')
            s.acquire([doc('lesson','If a person daxes a container, the container becomes open.')])
            seq=e.seq
            for text in ('If a person daxes a box, the box becomes closed.', 'A container becomes closed.', 'If a person daxes a container, a box becomes closed.'):
                with self.assertRaises(Gap):s.correct_explanation(1,doc('bad',text))
                self.assertEqual(e.seq,seq)
                self.assertIn(('object','open',True),outcomes(s))

    def test_independent_contradiction_is_not_overwritten(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A person trivs a device.')
            s.acquire([doc('a','If a person trivs a device, the device becomes online.'),doc('b','If a person trivs a device, the device becomes offline.')])
            self.assertFalse(outcomes(s))
            self.assertTrue(any(d['status']=='competing_operation_models' for d in models(s)))
            e.withdraw(1)
            self.assertIn(('object','online',False),outcomes(s))

    def test_same_source_is_not_relearned_and_budget_is_shared(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A machine frints food.')
            docs=[doc('a','If a machine frints food, the food becomes cold.')]
            seq=e.seq
            r=s.acquire(docs,max_candidates=0)
            self.assertEqual(e.seq,seq);self.assertFalse(r['action_models'])
            r=s.acquire(docs,max_candidates=1)
            self.assertGreaterEqual(r['remaining_candidates'],0)
            self.assertIn(('object','cold',True),outcomes(s))
            seq=e.seq;s.acquire(docs)
            self.assertEqual(e.seq,seq)
            self.assertEqual(s.inspect()['work']['units_generated'],0)

if __name__=='__main__':unittest.main()
