"""Unread nominal relations remain local; known relations keep their scope."""
import unittest

from cemm_grounded import Engine, Ref, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.grounding import atoms
from cemm_grounded.model import decode


def roots(reader):
    return [decode(a['content']) for u in reader.inspect()['units']
            for a in u['alternatives']]


class NominalDependenciesM121(unittest.TestCase):
    def test_unread_relation_keeps_operands_and_independent_state(self):
        with Engine(diagnostics=False) as engine:
            reader = ContinuousMeaning(engine, situated=True, incremental=True)
            text = 'A person has a token of gratitude. The person is warm.'
            reader.append(text)
            terms = [n for root in roots(reader) for n in atoms(root)]
            attached = [n for n in terms if n.predicate == 'unresolved_fragment'
                        and dict(n.roles).get('reason') == 'nominal_relation_unresolved']
            self.assertTrue(attached)
            for term in attached:
                fields = dict(term.roles)
                self.assertEqual(text[int(fields['start'].value):int(fields['end'].value)],
                                 fields['surface'])
                self.assertEqual(fields['surface'], 'of gratitude')
            self.assertTrue(any(n.predicate == 'marked_argument' and
                                dict(n.roles).get('value') == Ref('gratitude', 'kind')
                                for n in terms))
            self.assertEqual(reader.converse('Is the person warm?')['status'], 'supported')
            self.assertEqual(reader.converse('Does the person have gratitude?')['status'], 'unknown')
            person = decode(reader.describe('person')['reference'])
            self.assertEqual(reader.ask_meaning(atom('composed_of', subject=person,
                content=Ref('gratitude', 'kind')))['status'], 'unknown')
            self.assertEqual(reader.text, text)
            self.assertFalse(engine.w.entities)
            self.assertFalse(engine.w.events)

    def test_modifier_and_possessive_do_not_become_lexical_facts(self):
        with Engine(diagnostics=False) as engine:
            reader = ContinuousMeaning(engine, situated=True, incremental=True)
            reader.append('A dog had a nice piece of meat for his dinner.')
            terms = [n for root in roots(reader) for n in atoms(root)]
            self.assertTrue(any(n.predicate == 'unresolved_nominal' and
                                dict(n.roles).get('identity') == Ref('nice piece', 'kind')
                                for n in terms))
            self.assertFalse(any(n.predicate == 'unresolved_nominal' and
                                 dict(n.roles).get('identity') == Ref('his dinner', 'kind')
                                 for n in terms))
            self.assertEqual(reader.converse('Did the dog have meat?')['status'], 'unknown')
            self.assertEqual(reader.ask_meaning(atom('isa', subject=Ref('nice piece', 'kind'),
                kind=Ref('piece', 'kind')))['status'], 'unknown')
            self.assertFalse(engine.w.entities)

    def test_known_container_relation_precedes_open_preposition(self):
        with Engine(diagnostics=False) as engine:
            reader = ContinuousMeaning(engine, situated=True, incremental=True)
            reader.append('A child has a cup of water.')
            terms = [n for root in roots(reader) for n in atoms(root)]
            self.assertTrue(any(n.predicate == 'filled' for n in terms))
            self.assertFalse(any(n.predicate == 'unresolved_fragment' and
                                 dict(n.roles).get('reason', '').startswith('nominal_relation')
                                 for n in terms))
            self.assertEqual(reader.converse('Does the child have the cup?')['status'], 'supported')
            self.assertEqual(reader.converse('Does the child have water?')['status'], 'unknown')

    def test_nonspatial_dimension_does_not_acquire_spatial_meaning(self):
        with Engine(diagnostics=False) as engine:
            reader = ContinuousMeaning(engine, situated=True, incremental=True)
            reader.append('A person can pay bills on time.')
            terms = [n for root in roots(reader) for n in atoms(root)]
            self.assertTrue(any(n.predicate == 'pay' for n in terms))
            self.assertTrue(any(n.predicate == 'unresolved_fragment' and
                                dict(n.roles).get('reason') == 'nominal_preposition_sense_unresolved'
                                for n in terms))
            self.assertFalse(any(n.predicate == 'located' and
                                 dict(n.roles).get('location') == Ref('time', 'kind')
                                 for n in terms))
            self.assertEqual(reader.converse('Does a person pay bills?')['status'], 'unknown')
            reader.replace('A person can pay bills in a room.')
            self.assertTrue(any(n.predicate == 'located' and
                                dict(n.roles).get('location') == Ref('room', 'kind')
                                for root in roots(reader) for n in atoms(root)))

    def test_unknown_counted_member_stays_in_its_object_collection(self):
        with Engine(diagnostics=False) as engine:
            reader = ContinuousMeaning(engine, situated=True, incremental=True)
            reader.append('Alice glents a loaf of brown bread and five currant buns.')
            actions = [n for root in roots(reader) for n in atoms(root)
                       if n.predicate == 'unresolved_action' and
                       dict(n.roles).get('surface') == 'glents']
            self.assertTrue(actions)
            for action in actions:
                fields = dict(action.roles)
                self.assertEqual(fields['object'].predicate, 'collection')
                members = dict(fields['object'].roles)['content'].args
                self.assertEqual(len(members), 2)
                counted = dict(members[1].roles)['subject']
                self.assertEqual(counted.predicate, 'measured_group')
                self.assertEqual(dict(counted.roles)['count'].value, 5)
                self.assertNotIn('attachment', fields)
            self.assertNotIn('glents', engine.w.forms)
            self.assertFalse(engine.w.entities)
            self.assertFalse(engine.w.events)

    def test_unknown_modifier_is_not_a_property_bearer(self):
        with Engine(diagnostics=False) as engine:
            reader = ContinuousMeaning(engine, situated=True, incremental=True)
            reader.append('A device measures relative humidity.')
            terms = [n for root in roots(reader) for n in atoms(root)]
            self.assertFalse(any(n.predicate == 'property_of' and
                                 dict(n.roles).get('subject') == Ref('relative', 'kind')
                                 for n in terms))
            self.assertTrue(any(n.predicate == 'unresolved_nominal' and
                                dict(n.roles).get('head') == Ref('humidity', 'kind')
                                for n in terms))
            reader.replace('A device measures blood pressure.')
            self.assertTrue(any(n.predicate == 'property_of' and
                                dict(n.roles).get('subject') == Ref('blood', 'kind')
                                for root in roots(reader) for n in atoms(root)))

    def test_concrete_motion_keeps_unread_destination_description(self):
        with Engine(diagnostics=False) as engine:
            reader = ContinuousMeaning(engine, situated=True, incremental=True)
            reader.append('A box fell to the bottom of the stream.')
            terms = [n for root in roots(reader) for n in atoms(root)]
            motions = [n for n in terms if n.predicate == 'motion']
            self.assertTrue(motions)
            self.assertTrue(any(n.predicate == 'unresolved_fragment' and
                                dict(n.roles).get('reason') == 'nominal_relation_unresolved'
                                for n in terms))
            self.assertFalse(any(n.predicate == 'motion' and
                                 dict(n.roles).get('location') == Ref('stream', 'kind')
                                 for n in motions))
            self.assertEqual(reader.ask('Where did the box fall?')['status'], 'unknown')
            self.assertEqual(reader.converse('Where did the box fall?')['status'], 'partial_description')
            self.assertEqual(reader.converse('Did the box fall to the stream?')['status'], 'unknown')
            self.assertFalse(engine.w.entities)
            self.assertFalse(engine.w.events)


if __name__ == '__main__':
    unittest.main()
