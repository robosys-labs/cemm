import tempfile
import unittest
from pathlib import Path

from cemm_grounded import Engine, Ref, atom
from cemm_grounded.model import encode


class ModifiedActionDefinitions(unittest.TestCase):
    source = {'id':'glossary', 'text':'To sorven means to move downward.'}
    meaning = encode(atom('motion', subject=Ref('heat','kind'), direction=Ref('down','direction'),
                          route=Ref('space','kind')))

    def test_alias_preserves_direction_from_an_alternate_sense(self):
        with Engine() as e:
            e.read('Rain kelms. This norp is called vema.')
            e.acquire_support([{'id':'gloss','text':'To kelm means to fall.'}])
            meanings = [r['meaning'] for r in e.ask('What is vema?')['candidate_definitions']]
            self.assertIn(encode(atom('motion',subject=Ref('rain','kind'),direction=Ref('down','direction'))),meanings)

    def test_mapped_roles_survive_a_second_definition_reopen_and_withdrawal(self):
        alias = {'id':'second', 'text':'To teln means to sorven.'}
        with tempfile.TemporaryDirectory() as folder:
            journal = Path(folder) / 'definitions.db'
            with Engine(journal) as e:
                e.read('Heat telns through space. This norp is called vema.')
                receipt = e.acquire_support([alias, self.source])
                self.assertEqual(len(receipt['action_definitions']), 2, receipt['action_attempts'])
                bundle = e.export_knowledge()
            with Engine(journal) as e:
                answer = e.ask('What is vema?')
                self.assertIn(self.meaning, [r['meaning'] for r in answer.get('candidate_definitions', [])])
                self.assertFalse(answer.get('bindings'))
                self.assertFalse(e.w.events)
                e.withdraw_lesson('sorven')
                self.assertNotIn(self.meaning, [r['meaning'] for r in e.ask('What is vema?').get('candidate_definitions', [])])
            with Engine() as other:
                self.assertEqual(other.import_knowledge(bundle)['imported_action_definitions'], 2)
                other.read('Heat telns through space. This norp is called vema.')
                self.assertIn(self.meaning, [r['meaning'] for r in other.ask('What is vema?').get('candidate_definitions', [])])

    def test_a_conflicting_modifier_or_an_unread_gloss_cannot_supply_a_role(self):
        with Engine() as e:
            e.read('Heat sorvens through space.')
            receipt = e.acquire_support([self.source])
            self.assertEqual(len(receipt['action_definitions']), 1)
            e.read('Heat sorvens upward.')
            trace = e.decoding_trace(e.records[-1]['id'])
            self.assertIn('lexical_role_conflict:direction', [event.get('reason') for event in trace['events']])
            self.assertFalse(any(e.w.traces[k].step==2 for k in e.w.claims))
            self.assertFalse(e.w.events)
        with Engine() as e:
            e.read('Heat sorvens.')
            r = e.acquire_support([{'id':'opaque', 'text':'To sorven means to travel nurely.'}])
            self.assertFalse(r['action_definitions'])
            self.assertNotIn('sorvens', e.w.forms)

    def test_unknown_head_of_a_modified_definition_can_itself_be_learned(self):
        with Engine() as e:
            e.read('Heat telns through space. This norp is called vema.')
            pending = e.acquire_support([{'id':'whole','text':'To teln means to sorven downward.'}],
                                        source_scope='glossary')
            self.assertIn('sorven',pending['action_targets'])
            receipt = e.acquire_support([{'id':'action','text':'To sorven means to travel.'}],
                                        source_scope='glossary')
            self.assertEqual(len(receipt['action_definitions']), 2, receipt['action_attempts'])
            self.assertFalse(receipt['action_targets'])
            self.assertIn(self.meaning,[r['meaning'] for r in e.ask('What is vema?')['candidate_definitions']])
