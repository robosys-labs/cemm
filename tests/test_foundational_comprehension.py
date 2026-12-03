"""Semantic invariants for local uncertainty and source-owned learning.
Do not gate on lexical scores, candidate counts or the external corpus.
"""
import unittest
from cemm_grounded import Engine, Ref, Form, atom
from cemm_grounded.model import decode, Number
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.concept_frontier import positive as roots
from cemm_grounded.reading import split_units


def reader(e):return ContinuousMeaning(e,relational_composition=True,incremental=True)
def supported(answer):return answer.get('status')=='supported' or answer.get('status')=='probable' and answer.get('answer_status')=='supported'
def common(r):return {a for row in r['consensus']['units'] for n in row['common'] for a in roots(decode(n))}


class MeaningFirstIntegrity(unittest.TestCase):
    def test_nominal_determiner_is_not_a_relation_requirement(self):
        with Engine(diagnostics=False) as e:
            for text in ('A person has water.','A person has a container.','A person has containers.'):
                s=reader(e);s.append(text)
                self.assertTrue(supported(s.converse('Does a person have water?' if 'water' in text else 'Does a person have a container?')))
            self.assertFalse(e.w.events)

    def test_open_aspect_does_not_become_possession(self):
        with Engine(diagnostics=False) as e:
            s=reader(e);r=s.append('A person has gone.')
            self.assertNotIn(atom('has',subject=Ref('person','kind'),object=Ref('gone','kind')),common(r))
            self.assertFalse(supported(s.converse('Does a person have gone?')))

    def test_explicit_quantity_stays_quantity(self):
        with Engine(diagnostics=False) as e:
            s=reader(e);r=s.append('A person has two boxes.')
            self.assertIn(atom('count_bound',subject=Ref('person','kind'),object=Ref('box','kind'),count=Number(2),order=Ref('minimum','order')),common(r))
            self.assertNotIn(atom('has',subject=Ref('person','kind'),object=Ref('two boxes','kind')),common(r))

    def test_temporal_qualifier_does_not_erase_actor_or_create_current_state(self):
        with Engine(diagnostics=False) as e:
            s=reader(e);r=s.append('A dog once had a bone.')
            self.assertIn(Form('past',(atom('has',subject=Ref('dog','kind'),object=Ref('bone','kind')),)),common(r))
            self.assertFalse(supported(s.converse('Does a dog have a bone?')))

    def test_scope_survives_relaxed_determiner_gate(self):
        with Engine(diagnostics=False) as e:
            for text,q in [('A person does not have water.','Does a person have water?'),('A person may have water.','Does a person have water?'),('A person has a container or a box.','Does a person have a container?')]:
                s=reader(e);s.append(text);self.assertFalse(supported(s.converse(q)))

    def test_shared_meaning_survives_unrelated_gap_but_not_contradiction(self):
        with Engine(diagnostics=False) as e:
            s=reader(e);s.append('Beavers live in waterways. Blark zorn.')
            a=s.converse('Where do beavers live?')
            self.assertTrue(supported(a));self.assertIn('waterways',repr(a.get('bindings')));self.assertFalse(a['support_verified']);self.assertFalse(a['committed'])
            s.append('Beavers do not live in waterways.')
            self.assertFalse(supported(s.converse('Where do beavers live?')))

    def test_graph_dependencies_feed_existing_learning(self):
        with Engine(diagnostics=False) as e:
            s=reader(e);s.append('A norvel has water.')
            self.assertTrue(any(n['surface']=='norvel' and n['kind']=='category' for n in s.learning_needs()))
            original=s.text;s.acquire([{'id':'lesson','text':'A norvel is a device.'}])
            self.assertTrue(supported(s.converse('Is a norvel a device?')))
            self.assertEqual(s.text,original);self.assertFalse(e.w.events)

    def test_sentence_boundary_is_not_name_boundary(self):
        self.assertEqual(len(split_units('Mrs. Rabbit went home. Mr. Rabbit was warm.')),2)
