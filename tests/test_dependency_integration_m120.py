"""Integration checks for role, bearer and qualifier dependency ownership."""
import unittest

from cemm_grounded import Engine, Ref, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.grounding import atoms
from cemm_grounded.model import decode


def reader(engine, text):
    source = ContinuousMeaning(engine, situated=True, incremental=True,
                               relational_composition=True)
    source.append(text)
    return source


def reference(source, label):
    return next(ref for ref, entity in source.inspect()['scene_base'].entities.items()
                if entity.label == label)


class DependencyIntegrationM120(unittest.TestCase):
    def test_constructed_possessive_activity_targets_only_its_missing_interaction(self):
        from cemm_grounded.acquisition import construction_targets
        with Engine(diagnostics=False) as engine:
            source = reader(engine, 'Knowing your spending can help you prioritize.')
            report = source.inspect()
            graphs = [decode(a['content']) for a in report['units'][0]['alternatives']
                      if a['provider'] == 'native_graph']
            self.assertTrue(any(a.predicate == 'facilitate' for root in graphs for a in atoms(root)))
            self.assertTrue(any(a.predicate == 'possessed' for root in graphs for a in atoms(root)))
            self.assertFalse(any(row['frame'] == 'help' for row in construction_targets(report)))
            self.assertTrue(any(row['kind'] == 'action' and row['surface'] == 'prioritize'
                                for row in source.learning_needs()))
            self.assertEqual(source.ask_meaning(atom('has', subject=Ref('person', 'kind'),
                                                    object=Ref('spending', 'kind')))['status'], 'unknown')
            self.assertFalse(engine.w.entities); self.assertFalse(engine.w.events)

    def test_explicit_marker_owns_destination_without_role_permutation(self):
        with Engine(diagnostics=False) as engine:
            source = reader(engine, 'A dog has a box. He carries the box to a room.')
            dog, box, room = (reference(source, label) for label in ('dog', 'box', 'room'))
            meaning = atom('move', subject=dog, object=box, destination=room)
            graphs = [decode(a['content']) for a in source.inspect()['units'][-1]['alternatives']
                      if a['provider'] == 'native_graph']
            operations = {n for root in graphs for n in atoms(root) if n.predicate == 'move'}
            self.assertEqual(operations, {meaning})
            self.assertEqual(source.ask_meaning(meaning)['status'], 'supported')
            self.assertEqual(source.converse('Where does the dog carry the box?')['status'], 'supported')
            reversed_roles = atom('move', subject=dog, object=room, destination=box)
            self.assertEqual(source.ask_meaning(reversed_roles)['status'], 'unknown')
            source.replace('A dog has a box. He might carry the box to a room.')
            self.assertEqual(source.converse('Does the dog carry the box to a room?')['status'], 'unknown')
            self.assertFalse(engine.w.entities); self.assertFalse(engine.w.events)

    def test_modified_bearer_readout_keeps_restriction_and_attribution(self):
        with Engine(diagnostics=False) as engine:
            source = reader(engine, 'old Dr. Kemi has a box. Dr. Aria has a cup.')
            answer = source.converse('Does Dr. Kemi have the box?')
            self.assertEqual(answer['status'], 'partial_description')
            self.assertTrue(answer['matches_description'])
            self.assertFalse(answer['support_verified'])
            self.assertTrue(answer['conditional_on_interpretation'])
            self.assertTrue(any(r['reason'] == 'source_bearer_restriction'
                                for r in answer['source_restrictions']))
            self.assertEqual(source.ask('Does Dr. Kemi have the box?', mode='strict')['status'], 'unknown')
            self.assertEqual(source.converse('Does Dr. Aria have the box?')['status'], 'unknown')
            source.replace('Dr. Kemi is warm. A box is cold. '
                           'Dr. Aria says that old Dr. Kemi has the box.')
            query = atom('has', subject=reference(source, 'dr. kemi'),
                         object=reference(source, 'box'))
            self.assertEqual(source.ask_meaning(query)['status'], 'unknown')
            self.assertEqual(source.converse('Does Dr. Kemi have the box?')['status'], 'unknown')
            self.assertFalse(engine.w.claims); self.assertFalse(engine.w.events)

    def test_modifier_head_similarity_is_never_semantic_entailment(self):
        with Engine(diagnostics=False) as engine:
            source = reader(engine, 'A shell is least likely made of iron.')
            answer = source.converse('Is the shell likely made of iron?')
            self.assertEqual(answer['status'], 'partial_description')
            self.assertIsNone(answer['matches_description'])
            self.assertFalse(answer['support_verified'])
            self.assertTrue(answer['ambiguous'])
            comparison = next(r for r in answer['source_restrictions']
                              if r['reason'] == 'source_qualifier_comparison_open')
            self.assertEqual(comparison['source_modifier'], 'least likely')
            self.assertEqual(comparison['query_modifier'], 'likely')
            shell = reference(source, 'shell')
            self.assertEqual(source.ask_meaning(atom('composed_of', subject=shell,
                content=Ref('iron', 'kind')))['status'], 'unknown')
            self.assertEqual(source.converse('Is the shell made of iron?')['status'], 'unknown')
            self.assertFalse(engine.w.entities); self.assertFalse(engine.w.events)


if __name__ == '__main__':
    unittest.main()
