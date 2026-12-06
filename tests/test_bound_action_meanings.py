import hashlib
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from cemm_grounded import Engine, verify_transitions
from cemm_grounded.model import encode


class BoundActionMeanings(unittest.TestCase):
    lexicon = {'id':'manual', 'text':'To lorve means to become closed.'}

    def test_signed_result_replays_and_applies_to_a_different_participant(self):
        with tempfile.TemporaryDirectory() as folder:
            journal = Path(folder) / 'episode.db'
            with Engine(journal, chronological=True, diagnostics=False) as e:
                case = e.introduce('case','box')
                e.read('The case is open. The case lorved.')
                self.assertFalse(e.w.events)
                self.assertEqual(e.ask('Is the case closed?')['status'], 'denied')
                learned = e.acquire_support([self.lexicon])
                self.assertEqual(len(learned['action_definitions']), 1, learned['action_attempts'])
                digest = hashlib.sha256(self.lexicon['text'].encode()).hexdigest()
                self.assertEqual(learned['action_definitions'][0]['external_source']['sha256'], digest)
                self.assertTrue(e.verify(e.ask('Did the case become closed?')))
                self.assertTrue(e.verify(e.ask('Is the case closed?')))
                self.assertEqual(e.ask('Is the case closed?', at=2)['status'], 'denied')
                latch = e.introduce('latch','door')
                e.read('The latch is open. The latch lorved.')
                answer = e.ask('Did the latch lorve?')
                self.assertTrue(e.verify(answer), answer)
                self.assertEqual({row['external_source']['sha256'] for row in answer['learning_evidence'].values()}, {digest})
                participants = e.ask('What lorved?')
                self.assertTrue(e.verify(participants), participants)
                self.assertCountEqual([r['answer'] for r in participants['bindings']], [encode(case),encode(latch)])
                self.assertEqual({dict(ev.meaning.roles)['subject'] for ev in e.w.events}, {case,latch})
                self.assertTrue(verify_transitions(e.w)['valid'])
                bundle = e.export_knowledge()
            with Engine(journal, diagnostics=False) as e:
                self.assertTrue(e.verify(e.ask('Is the latch closed?')))
                e.withdraw_lesson('lorve')
                self.assertFalse(e.w.events)
                self.assertEqual(e.ask('Is the latch closed?')['status'], 'denied')
            with Engine(chronological=True, diagnostics=False) as e:
                e.import_knowledge(bundle)
                self.assertFalse(e.w.history or e.w.events or e.w.entities)
                e.introduce('drawer','box')
                e.read('The drawer lorved.')
                self.assertTrue(e.verify(e.ask('Did the drawer become closed?')))

    def test_fixed_target_kind_transfers_without_asserting_current_classification(self):
        with Engine(diagnostics=False) as e:
            e.read('Ice nevrals.')
            receipt = e.acquire_support([{'id':'lexicon','text':'To nevral means to change into water.'}])
            self.assertEqual(len(receipt['action_definitions']), 1, receipt['action_attempts'])
            e.read('Snow nevrals.')
            answer = e.ask('Does snow become water?')
            self.assertTrue(e.verify(answer), answer)
            self.assertEqual(e.ask('Is snow water?')['status'], 'unknown')
            self.assertFalse(e.w.events)
            e.read('Air nevrals into steam.')
            self.assertTrue(e.w.gaps)
            self.assertEqual(e.ask('Does air become steam?')['status'], 'unknown')
            e.read('Rain nevrals closed.')
            self.assertEqual(e.ask('Does rain become closed?')['status'], 'unknown')

    def test_negative_question_and_conditional_do_not_execute_the_result(self):
        with Engine(chronological=True, diagnostics=False) as e:
            e.introduce('latch','door')
            e.read('The latch is open. Did the latch lorve?')
            # A separate use makes the word a learning target even if the
            # unresolved question itself has no resolved verb boundary.
            e.read('The latch does not lorve.')
            receipt = e.acquire_support([self.lexicon])
            self.assertTrue(receipt['action_definitions'], receipt['action_attempts'])
            e.read('Did the latch lorve? If the latch lorves, the latch is closed.')
            self.assertFalse(e.w.events)
            self.assertEqual(e.ask('Is the latch closed?')['status'], 'denied')

    def test_indefinite_target_kind_and_late_definition_dependency(self):
        with Engine(diagnostics=False) as e:
            e.read('Water selves.')
            result = e.acquire_support([{'id':'lex','text':'To selve means to change into an animal.'}])
            self.assertTrue(result['action_definitions'], result['action_attempts'])
            self.assertTrue(e.verify(e.ask('Does water become an animal?')))
        with Engine(chronological=True, diagnostics=False) as e:
            e.introduce('case','box')
            e.read('The case lorved.')
            first = {'id':'manual','text':'To lorve means to dreve closed.'}
            waiting = e.acquire_support([first], source_scope='guide')
            self.assertIn('dreve', waiting['action_targets'])
            self.assertFalse(e.w.events)
            second = {'id':'gloss','text':'To dreve means to become.'}
            learned = e.acquire_support([second], source_scope='guide')
            self.assertEqual(len(learned['action_definitions']), 2, learned['action_attempts'])
            answer = e.ask('Is the case closed?')
            self.assertTrue(e.verify(answer), answer)
            self.assertEqual({v['external_source']['document'] for v in answer['learning_evidence'].values()},
                             {'manual','gloss'})
            e.withdraw_lesson('dreve')
            self.assertFalse(e.w.events)

    def test_external_definitions_cannot_fix_an_unwitnessed_instance_or_unlicensed_kind(self):
        for source in ('To lorve means to heat water.', 'To lorve means to become quistal.',
                       'To lorve means to change into you.', 'To lorve means to become the box.',
                       'To lorve means to become closed. To lorve does not mean to become closed.'):
            with self.subTest(source=source), Engine(chronological=True, diagnostics=False) as e:
                e.introduce('latch','door')
                e.read('The latch lorved.')
                receipt = e.acquire_support([{'id':'lexicon','text':source}])
                self.assertFalse(receipt['action_definitions'])
                self.assertFalse(e.w.events)
                self.assertEqual(e.ask('Is the latch closed?')['status'], 'unknown')

    def test_new_word_retains_its_native_subject_contract(self):
        with Engine(diagnostics=False) as native:
            seed = deepcopy(native.base_seed)
        seed['frames']['become']['roles']['subject'] = 'person'
        with Engine(seed=seed, chronological=True, diagnostics=False) as e:
            e.introduce('worker','person')
            e.introduce('case','box')
            e.read('The worker nevrals.')
            e.acquire_support([{'id':'lex','text':'To nevral means to change into water.'}])
            self.assertTrue(e.verify(e.ask('Does the worker become water?')))
            e.read('The case nevrals.')
            self.assertEqual(e.w.gaps[-1]['reason'], 'literal_kind_mismatch:become:subject:person')
            self.assertFalse(e.verify(e.ask('Does the case become water?')))

    def test_alias_preserves_reviewed_lexical_role_restrictions(self):
        with Engine(diagnostics=False) as native:
            seed = deepcopy(native.base_seed)
        seed.setdefault('action_role_domains', {})['become'] = {'subject':'person'}
        with Engine(seed=seed, chronological=True, diagnostics=False) as e:
            e.introduce('worker','person')
            e.introduce('case','box')
            e.read('The worker lorved.')
            e.acquire_support([self.lexicon])
            self.assertTrue(e.verify(e.ask('Did the worker become closed?')))
            e.read('The case lorved.')
            self.assertEqual(len(e.w.events), 1)
            self.assertEqual(e.w.gaps[-1]['reason'], 'lexical_action_domain_unresolved')
