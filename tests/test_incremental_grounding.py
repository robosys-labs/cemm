"""Source grounding denominators and native partial-meaning safety."""
import unittest
from cemm_grounded import Engine,Ref,atom
from cemm_grounded.inspection import source_coverage
from cemm_grounded.grounding import shared_action_options
K=lambda s:Ref(s,'kind')
class IncrementalGrounding(unittest.TestCase):
    def test_raw_denominator_and_compound_ownership(self):
        with Engine() as e:
            text="A heat pump doesn't move blarpy water."
            r=source_coverage(e.w,text)
            self.assertEqual(r['word_count'],7)
            self.assertEqual(r['available_words'],6)
            self.assertEqual(r['unknown_words'],1)
            self.assertEqual([x['word'] for x in r['words'] if not x['available']],['blarpy'])
            self.assertTrue(all(text[s['span'][0]:s['span'][1]]==s['word'] for s in r['words']))
            # A synthetic lexicon isolates punctuation from unrelated senses.
            idx={'heat pump':[{'role':'kind','value':'heat pump'}]}
            self.assertEqual(source_coverage(e.w,'heat pump',idx)['available_words'],2)
            self.assertEqual(source_coverage(e.w,'heat, pump',idx)['available_words'],0)
    def test_prefix_knowledge_does_not_leak_from_future(self):
        with Engine() as e:
            e.read('A zorb is a machine. A zorb is hot.')
            rows=e.grounding_report(include_prefix=True)['sources']
            self.assertFalse(rows[0]['prefix_coverage']['words'][1]['available'])
            self.assertTrue(rows[0]['source_coverage']['words'][1]['available'])
            self.assertTrue(rows[1]['prefix_coverage']['words'][1]['available'])
    def test_symmetric_partial_factive_scope(self):
        for text in ('Water is very blarpy, and ice is cold.','Water is very blarpy because ice is cold.'):
            with Engine() as e:
                e.read(text);a=e.ask_meaning(atom('state',subject=K('ice'),dimension='cold',value=True))
                self.assertEqual(a['status'],'supported');self.assertTrue(a['proof_verified']);self.assertTrue(e.w.gaps)
                self.assertFalse(e.ask_meaning(atom('state',subject=K('water'),dimension='cold',value=True))['proof_verified'])
    def test_partial_scope_does_not_assert_disjunction_or_anaphor(self):
        for text in ('Water is very blarpy, or ice is cold.','Water is very blarpy because it is cold.','Water is very blarpy, and it is cold.','Water is very blarpy because the box is cold.'):
            with Engine() as e:
                e.read(text);self.assertFalse(e.w.claims);self.assertTrue(e.w.gaps)
    def test_shared_sense_contracts_are_reviewed_not_assumed(self):
        with Engine() as e:
            e.read('Water glazzes toward the shore. Water glazzes away from the river.')
            domain=shared_action_options(e.w)['glazzes']
            self.assertGreater(len(domain['occurrences'][0]['candidate_frames']),1)
            self.assertEqual(domain['common_frames'],['motion'])
            self.assertFalse(e.w.claims)
            q=next(q for q in e.clarifications() if q['kind']=='action');self.assertEqual(q['choices'][0]['label'],'motion')
            e.respond(q,q['choices'][0]['reply'])
            for role,place in [('toward','shore'),('away_from','river')]:
                a=e.ask_meaning(atom('motion',subject=K('water'),**{role:K(place)}));self.assertTrue(e.verify(a))
            self.assertFalse(e.w.gaps)
    def test_polysemy_is_not_forced(self):
        with Engine() as e:
            e.read('Water glazzes toward the shore. Water glazzes away from the river. A person glazzes a door.')
            domain=shared_action_options(e.w)['glazzes'];self.assertFalse(domain['common_frames']);self.assertFalse(e.w.claims)
            self.assertTrue(e.clarifications())
    def test_morphology_does_not_rename_unknown_singular_labels(self):
        from cemm_grounded.language import Grounder
        with Engine() as e:
            e.read('A zorb is a machine. A zorbs is a machine.')
            g=Grounder(e.w)
            self.assertEqual(g.kind(['a','zorbs']),'zorbs')
            self.assertEqual(g.kind(['doors']),'door')
            self.assertTrue(e.verify(e.ask_meaning(atom('isa',subject=K('zorbs'),kind=K('machine')))))
            self.assertFalse(e.ask_meaning(atom('isa',subject=K('zorbs'),kind=K('zorb')))['proof_verified'])
    def test_explicit_classification_retains_unknown_concept_labels(self):
        with Engine() as e:
            e.read('Zorb fog is a type of blep mist.')
            a=e.ask_meaning(atom('isa',subject=K('zorb fog'),kind=K('blep mist')))
            self.assertTrue(e.verify(a))
            self.assertFalse(e.ask_meaning(atom('isa',subject=K('blep mist'),kind=K('zorb fog')))['proof_verified'])
            self.assertEqual(e.grounding_report()['sources'][0]['status'],'partial')
            self.assertTrue(e.clarifications())
if __name__=='__main__':unittest.main()
