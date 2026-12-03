"""Native tense, role ownership and category-learning invariants."""
import unittest
from cemm_grounded import Engine, Ref, Form, atom
from cemm_grounded.model import decode
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.external_learning import category_claims
from cemm_grounded.world import Gap


def reader(e,text):
    s=ContinuousMeaning(e,relational_composition=True,incremental=True);s.append(text);return s

def positive(a):return a['status']=='supported' or a['status']=='probable' and a.get('answer_status')=='supported'

def root(p,**roles):return Form('past',(atom(p,**{k:Ref(v,'kind') for k,v in roles.items()}),))

class NarrativeContinuity(unittest.TestCase):
    def test_historical_mentions_remain_available_without_present_fact(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A dog once had a bone. He went to a room.')
            self.assertTrue(positive(s.converse('Did the dog have a bone?')))
            self.assertTrue(positive(s.converse('Did the dog go to a room?')))
            self.assertFalse(positive(s.converse('Does the dog have a bone?')))
            self.assertFalse(positive(s.converse('Does the dog go to a room?')))
            self.assertFalse(positive(s.converse('Did the bone go to a room?')))
            self.assertFalse(e.w.events)

    def test_unknown_adverb_is_not_destination_or_proof(self):
        with Engine(diagnostics=False) as e:
            for qualifier in ('sadly','probably','allegedly'):
                s=reader(e,f'A dog went {qualifier} home.')
                r=s.inspect();alts=[a for a in r['units'][0]['alternatives'] if a['provider']=='native_graph']
                self.assertTrue(any(decode(a['content'])==root('go',subject='dog',destination='home') and a['scope_open'] for a in alts))
                self.assertFalse(any(decode(a['content'])==root('go',subject='dog',destination=qualifier+' home') for a in alts))
                self.assertFalse(positive(s.converse('Did the dog go home?')))
            self.assertFalse(e.w.events)

    def test_unmarked_destination_and_past_state_are_shared_by_question_and_source(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A dog went home. A device was warm.')
            self.assertTrue(positive(s.converse('Did the dog go home?')))
            self.assertTrue(positive(s.converse('Was the device warm?')))
            self.assertFalse(positive(s.converse('Does the dog go home?')))
            self.assertFalse(positive(s.converse('Is the device warm?')))
            self.assertFalse(e.w.events)

    def test_unparsed_interval_does_not_certify_antecedent(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A dog had a bone. Blark zorn. He went to a room.')
            self.assertFalse(positive(s.ask('Did the dog go to a room?')))
            self.assertTrue(positive(s.converse('Did the dog have a bone?')))

    def test_bare_category_definition_repairs_the_original_reader(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A person builds a box to increase zorp of water.')
            q='Why does a person build a box?';original=s.text
            self.assertEqual(s.converse(q)['status'],'probable')
            a=s.acquire([{'id':'lesson','text':'Zorp is an ordered property.'}])
            self.assertEqual(len(a['categories']),1)
            self.assertEqual(s.converse(q)['status'],'supported')
            self.assertEqual(s.text,original)
            e.withdraw(a['categories'][0]['step'])
            self.assertEqual(s.converse(q)['status'],'probable')
            self.assertFalse(e.w.events)

    def test_bare_target_does_not_override_scope_or_a_distinct_subject(self):
        with Engine(diagnostics=False) as e:
            subject=Ref('zorp','kind')
            for text in ('Zorp may be an ordered property.','If a device is warm, zorp is an ordered property.', 'A box is an ordered property.'):
                try:claims=category_claims(e.w,text,subject)
                except Gap:continue
                self.assertFalse(any(p for p,_,_ in claims))
            claims=category_claims(e.w,'Zorp is not an ordered property.',subject)
            self.assertTrue(claims and not any(p for p,_,_ in claims))
