"""Native contextual predictions must remain revisable, never lexical proof."""
import unittest
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.meaning_graph import predict_open_action
from cemm_grounded.model import decode


def reader(e,text):
    s=ContinuousMeaning(e,relational_composition=True,incremental=True)
    s.append(text);return s


def unit(s):return s.inspect()['units'][-1]
def predictions(s):return unit(s)['source_activation'].get('operation_predictions',{})


class AttentionConstruction(unittest.TestCase):
    def test_context_constructs_alternatives_but_does_not_assert(self):
        with Engine(diagnostics=False) as e:
            for verb,first,second in [('opens','open','close'),('closes','close','open')]:
                s=reader(e,f'A child {verb} a box. A child daxes a box.')
                p=predictions(s);a=p['alternatives']
                self.assertEqual(a[0]['frame'],first)
                self.assertTrue(any(x['frame']==second and x['spread_activation']>0 for x in a))
                self.assertTrue(p['unknown_alternative'])
                self.assertTrue(all(not x['lexical_support'] and not x['asserted'] for x in a))
                self.assertEqual(s.inspect()['graph']['status'],'unresolved')
                self.assertEqual(s.ask(f'Does a child {second} a box?')['status'],'unknown')
                self.assertFalse(e.w.events)
            self.assertFalse(predictions(reader(e,'A child daxes a box.'))['alternatives'])

    def test_budget_retains_unknown_domain(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A child opens a box. A child daxes a box.')
            u=unit(s);p=predict_open_action(s.base,decode(u['open_operation']),u['source_activation'],limit=1)
            self.assertEqual(p['checks'],1);self.assertTrue(p['unsearched_frames']);self.assertTrue(p['unknown_alternative'])
            self.assertFalse(p['asserted'])

    def test_contradictory_lesson_overrides_preference_and_withdrawal_reopens(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A machine heats food. A machine vasks water.')
            text=s.text;seq=e.seq
            self.assertEqual(predictions(s)['alternatives'][0]['frame'],'heat')
            needs=[n for n in s.learning_needs() if n['surface']=='vasks']
            self.assertTrue(needs[0]['contextual_hypotheses']);self.assertEqual(e.seq,seq)
            q='Does a machine cool water?';foil='Does a machine heat water?'
            self.assertEqual(s.converse(foil)['status'],'unknown')
            s.teach('vasks means cools.',kind='action')
            self.assertEqual(s.converse(q)['status'],'supported')
            self.assertEqual(s.converse(foil)['status'],'unknown')
            self.assertFalse(predictions(s));self.assertEqual(s.text,text)
            e.withdraw_lesson('vasks')
            self.assertEqual(s.converse(q)['status'],'unknown')
            self.assertTrue(predictions(s)['unknown_alternative']);self.assertFalse(e.w.events)

    def test_retained_prefix_does_not_license_assertion(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A DOG once had a nice piece of meat for his dinner. the dog had meat in his mouth.')
            choices=[a for a in unit(s)['alternatives'] if a['provider']=='native_graph']
            self.assertTrue(choices);self.assertTrue(all(a['scope_open'] for a in choices))
            self.assertEqual(s.ask('Does the dog have meat?')['status'],'unknown')
            self.assertEqual(s.ask('Did the dog have meat?')['status'],'unknown')
            self.assertFalse(e.w.events)
