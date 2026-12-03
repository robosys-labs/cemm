"""Continuous recursive descriptions keep local uncertainty and source scope."""
import json
from pathlib import Path
import tempfile
import unittest

from cemm_grounded import Engine, Ref, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning
from cemm_grounded.grounding import atoms
from cemm_grounded.model import Form, decode


def reader(engine, source_id=None):
    return ContinuousMeaning(engine, situated=True, relational_composition=True,
                             incremental=True, **({'source_id': source_id} if source_id else {}))


def retained(report):
    return [decode(a['content']) for u in report['units']
            for a in u['alternatives'] if a['provider'] == 'native_graph']


class RecursiveProseM120(unittest.TestCase):
    def test_qualified_material_continuity_reopen_revision_and_withdrawal(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'material.db'
            with Engine(path, diagnostics=False) as engine:
                source = reader(engine, 'material')
                source.append('A shell is likely made of iron. The shell is cold.')
                answer = source.converse('Is the shell likely made of iron?')
                self.assertEqual(answer['status'], 'partial_description')
                self.assertTrue(answer['matches_description'])
                self.assertFalse(answer['support_verified'])
                self.assertEqual(source.converse('Is the shell made of iron?')['status'], 'unknown')
                self.assertEqual(source.converse('Is the shell cold?')['status'], 'supported')
                self.assertFalse(engine.w.entities); self.assertFalse(engine.w.events)
            with Engine(path, diagnostics=False) as engine:
                source = reader(engine, 'material')
                self.assertEqual(source.converse('Is the shell likely made of iron?')['status'], 'partial_description')
                source.replace('A shell is likely made of wood. The shell is cold.')
                self.assertEqual(source.converse('Is the shell likely made of iron?')['status'], 'unknown')
                self.assertEqual(source.converse('Is the shell likely made of wood?')['status'], 'partial_description')
                self.assertEqual(source.converse('Is the shell made of wood?')['status'], 'unknown')
                source.withdraw()
                self.assertEqual(source.converse('Is the shell likely made of wood?')['status'], 'unknown')
                self.assertFalse(engine.w.entities); self.assertFalse(engine.w.events)

    def test_modifier_strength_and_negation_remain_source_requirements(self):
        with Engine(diagnostics=False) as engine:
            source = reader(engine)
            source.append('A shell is most likely made of iron. The shell is cold.')
            exact = source.converse('Is the shell most likely made of iron?')
            self.assertEqual(exact['status'], 'partial_description')
            self.assertTrue(exact['matches_description'])
            weaker = source.converse('Is the shell likely made of iron?')
            self.assertEqual(weaker['status'], 'partial_description')
            self.assertIsNone(weaker['matches_description'])
            self.assertFalse(weaker['support_verified'])
            self.assertEqual(source.converse('Is the shell made of iron?')['status'], 'unknown')
            self.assertEqual(source.converse('Is the shell likely made of wood?')['status'], 'unknown')
            source.replace('A shell is not likely made of iron. The shell is cold.')
            opposing = source.converse('Is the shell likely made of iron?')
            self.assertEqual(opposing['status'], 'partial_description')
            self.assertFalse(opposing['matches_description'])
            self.assertEqual(source.converse('Is the shell made of iron?')['status'], 'unknown')
            self.assertTrue(any(isinstance(n, Form) and n.op == 'not' for n in retained(source.inspect())))
            self.assertFalse(engine.w.entities); self.assertFalse(engine.w.events)

    def test_original_moon_retains_nested_material_without_bare_assertions(self):
        manifest = Path(__file__).resolve().parents[1] / 'evaluation/realistic91_manifest.json'
        case = next(c for c in json.loads(manifest.read_text()) if c['id'] == 'moon')
        with Engine(diagnostics=False) as engine:
            source = reader(engine)
            for paragraph in case['paragraphs']:
                report = source.append(paragraph)
            last = [decode(a['content']) for a in report['units'][-1]['alternatives']
                    if a['provider'] == 'native_graph']
            self.assertTrue(last)
            self.assertTrue(any(sum(a.predicate == 'composed_of' for a in atoms(n)) >= 2 for n in last))
            self.assertTrue(any(a.predicate == 'unresolved_nominal' and
                                dict(a.roles).get('surface') == 'oxygen atoms'
                                for n in last for a in atoms(n)))
            pending = next(n for n in source.learning_needs()
                           if n['kind'] == 'category' and n['surface'] == 'oxygen atoms')
            self.assertEqual(decode(pending['subject']), Ref('oxygen atoms', 'kind'))
            self.assertEqual(pending['requirements'], [{'role': 'nominal', 'expected': 'entity'}])
            self.assertTrue(pending['nominal_candidates'])
            for use in pending['nominal_candidates']:
                self.assertEqual(decode(use['candidate_head']), Ref('atoms', 'kind'))
                self.assertFalse(use['asserted'])
                span = use['source_span']
                self.assertEqual(report['units'][use['unit']]['text'][span['start']:span['end']],
                                 'oxygen atoms')
            self.assertEqual(source.ask_meaning(atom('isa', subject=Ref('oxygen atoms', 'kind'),
                                                    kind=Ref('atoms', 'kind')))['status'], 'unknown')
            self.assertEqual(source.converse('Does the Moon have a core?')['status'], 'supported')
            qualified = source.converse('Is the mantle likely made of minerals?')
            self.assertEqual(qualified['status'], 'partial_description')
            self.assertFalse(qualified['support_verified'])
            self.assertIsNone(qualified['matches_description'])
            self.assertEqual(source.converse('Is the mantle made of minerals?')['status'], 'unknown')
            self.assertEqual(source.converse('Is the core made of wood?')['status'], 'unknown')
            self.assertEqual(source.ask_meaning(atom('isa', subject=Ref('olivine', 'kind'),
                                                    kind=Ref('minerals', 'kind')))['status'], 'unknown')
            self.assertFalse(engine.w.entities); self.assertFalse(engine.w.claims); self.assertFalse(engine.w.events)

    def test_unread_shared_continuation_does_not_erase_owned_first_relation(self):
        with Engine(diagnostics=False) as engine:
            source = reader(engine)
            source.append("A child opens a box and goes to the baker's. The child is warm.")
            self.assertEqual(source.converse('Does the child open a box?')['status'], 'supported')
            self.assertEqual(source.converse('Is the child warm?')['status'], 'supported')
            self.assertEqual(source.converse('Where does the child go?')['status'], 'unknown')
            self.assertTrue(any(a.predicate == 'unresolved_fragment' and
                                dict(a.roles).get('reason', '').startswith('shared_predicate:')
                                for n in retained(source.inspect()) for a in atoms(n)))
            source.replace("A child might open a box and goes to the baker's. The child is warm.")
            self.assertEqual(source.converse('Does the child open a box?')['status'], 'unknown')
            self.assertFalse(engine.w.entities); self.assertFalse(engine.w.events)

    def test_original_rabbit_compound_keeps_possessive_member_before_shared_predicate(self):
        # Exercise the bounded clause constructor at the same narrative
        # boundary used by the situated reader. Source tokens retain their
        # original offsets; this does not settle the full passage's owners.
        from cemm_grounded.language import Grounder
        from cemm_grounded.meaning_graph import narrative_prefix
        text = "Then old Mrs. Rabbit took a basket and her umbrella, and went through the wood to the baker's."
        with Engine(diagnostics=False) as engine:
            trial = engine.w.fork()
            trial.chronological = False
            trial.continuous_partial = True
            trial.situated_reading = True
            grounder = Grounder(trial)
            words = grounder.tokens(text)
            node, occurrence = grounder.decode_words(words[len(narrative_prefix(trial, words)):], text)
            self.assertFalse(occurrence)
            taking = next(a for a in atoms(node) if a.predicate == 'unresolved_action'
                          and dict(a.roles).get('surface') == 'took')
            roles = dict(taking.roles)
            owner = dict(roles['subject'].roles)['subject']
            self.assertIn(owner, trial.entities)
            self.assertEqual(roles['object'].predicate, 'collection')
            members = [dict(a.roles)['subject'] for a in atoms(roles['object'])
                       if a.predicate == 'member']
            self.assertEqual(len(members), 2)
            self.assertIn(Ref('basket', 'kind'), members)
            possession = next(m for m in members if getattr(m, 'predicate', None) == 'possessed')
            self.assertEqual(dict(possession.roles), {'owner': owner, 'subject': Ref('umbrella', 'kind')})
            self.assertFalse(any(a.predicate == 'unresolved_action' and
                                 dict(a.roles).get('surface') == 'umbrella' for a in atoms(node)))
            continuation = next(a for a in atoms(node) if a.predicate == 'unresolved_fragment'
                                and dict(a.roles).get('reason', '').startswith('shared_predicate:'))
            self.assertEqual(dict(continuation.roles)['subject'], roles['subject'])
            self.assertEqual(dict(continuation.roles)['surface'], "went through the wood to the baker's")
            self.assertFalse(engine.w.entities); self.assertFalse(engine.w.events)


if __name__ == '__main__':
    unittest.main()
