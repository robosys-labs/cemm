"""Source ownership, contextual ambiguity and revision invariants."""
import unittest
from cemm_grounded import Engine, Ref, Form, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning


def reader(e,text):
    s=ContinuousMeaning(e,relational_composition=True,incremental=True)
    s.append(text);return s


def positive(a):return a['status']=='supported' or a['status']=='probable' and a.get('answer_status')=='supported'


class ContextualIdentity(unittest.TestCase):
    def test_gap_retains_conditional_context_not_proof(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A dog had a bone. Blark zorn. He went to a room.')
            q='Did the dog go to a room?';a=s.converse(q)
            self.assertTrue(positive(a));self.assertEqual(a['evidence_level'],'conditional_reference_hypothesis')
            self.assertEqual(a['source_units'],[0,2]);self.assertEqual(a['open_units'],[1])
            self.assertIsNone(a['interpretation']['unobserved_antecedent_weight'])
            self.assertFalse(positive(s.ask(q)))
            native=Form('past',(atom('go',subject=Ref('dog','kind'),destination=Ref('room','kind')),))
            self.assertTrue(positive(s.ask_meaning(native)))
            self.assertFalse(positive(s.ask_meaning(native,mode='strict')))
            self.assertFalse(positive(s.converse('Does the dog go to a room?')))
            self.assertFalse(positive(s.converse('Did the bone go to a room?')))
            self.assertFalse(e.w.events)

    def test_distinct_introductions_and_competing_actors_stay_open(self):
        with Engine(diagnostics=False) as e:
            for text in ('A dog had a bone. A dog had a box. Blark zorn. He went to a room.',
                         'A dog had a bone. A child had a box. Blark zorn. He went to a room.'):
                s=reader(e,text)
                self.assertFalse(positive(s.converse('Did the dog go to a room?')))

    def test_gap_dependency_survives_dependent_mention(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A dog had a bone. Blark zorn. He went to a room. He went home.')
            rows=s.inspect()['consensus']['discourse_frontier']
            dog=[a for r in rows if r['unit']==3 for a in r['alternatives'] if a['antecedents'][0]['referent']['name']=='dog']
            self.assertTrue(dog)
            self.assertTrue(all(a['open_units']==[1] and a['antecedents'][0]['unit']==0 for a in dog))

    def test_possible_opposition_and_unknown_governing_scope_withhold(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A dog had a bone. Blark zorn. He went to a room.')
            s.append('A dog did not go to a room.')
            self.assertFalse(positive(s.converse('Did the dog go to a room?')))
            s=reader(e,'A dog had a bone. Blark zorn. He went probably home.')
            self.assertFalse(positive(s.converse('Did the dog go home?')))

    def test_nominal_context_is_reusable_but_not_a_learned_type(self):
        with Engine(diagnostics=False) as e:
            q='Did the child have norvel?'
            self.assertFalse(positive(reader(e,'A child had norvel.').converse(q)))
            s=reader(e,'A person has a norvel. Blark zorn. A child had norvel.')
            self.assertTrue(positive(s.converse(q)))
            self.assertNotEqual(s.converse(q)['evidence_level'],'closed_agreement')
            self.assertFalse(positive(s.converse('Does the child have norvel?')))
            self.assertFalse(positive(s.converse('Is a norvel a device?')))
            original=s.text;lesson=s.acquire([{'id':'lesson','text':'Norvel is a device.'}])
            self.assertEqual(len(lesson['categories']),1)
            self.assertEqual(s.converse(q)['evidence_level'],'closed_agreement')
            self.assertEqual(s.text,original)
            e.withdraw(lesson['categories'][0]['step'])
            self.assertTrue(positive(s.converse(q)))
            self.assertNotEqual(s.converse(q)['evidence_level'],'closed_agreement')
            self.assertFalse(e.w.events)

    def test_context_does_not_flatten_disjunction(self):
        with Engine(diagnostics=False) as e:
            s=reader(e,'A person has a norvel. A child had norvel or water.')
            self.assertFalse(positive(s.converse('Did the child have norvel?')))
            self.assertFalse(positive(s.converse('Did the child have water?')))
