import tempfile
import unittest
from pathlib import Path

from cemm_grounded import Engine


class DefinitionDisagreement(unittest.TestCase):
    original = {'id': 'first', 'text': 'To lorve means to become closed.'}
    alternative = {'id': 'second', 'text': 'To lorve means to become open.'}

    def test_later_evidence_reopens_the_event_and_its_alias_until_withdrawn(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / 'episode.db'
            with Engine(db, chronological=True, diagnostics=False) as engine:
                engine.introduce('case', 'box')
                engine.read('The case telved.')
                alias = {'id': 'alias', 'text': 'To telve means to lorve.'}
                engine.acquire_support([alias, self.original])
                question = 'Did the case become closed?'
                self.assertTrue(engine.verify(engine.ask(question)))
                review = engine.acquire_support([self.alternative])
                self.assertFalse(engine.verify_support(engine.ask(question)))
                self.assertFalse(engine.w.events)
                self.assertFalse(engine.export_knowledge()['action_definitions'])
                dispute = next(c for c in review['open_questions'] if c['kind'] == 'definition_review'
                               and c['surface'] == 'lorve')
                evidence = dispute['sources']
                self.assertEqual({row['external_source']['document'] for row in evidence}, {'first', 'second'})
                step = next(i for i, row in enumerate(engine.records, 1)
                            if row.get('external_source', {}).get('document') == 'second')
                size = len(engine.records)
                engine.acquire_support([self.alternative])
                self.assertEqual(len(engine.records), size)
            with Engine(db, diagnostics=False) as engine:
                self.assertFalse(engine.verify_support(engine.ask(question)))
                engine.withdraw(step)
                answer = engine.ask(question)
                self.assertTrue(engine.verify(answer))
                self.assertEqual({v['external_source']['document'] for v in answer['learning_evidence'].values()},
                                 {'first', 'alias'})

    def test_same_native_meaning_unrelated_denial_and_unknown_target(self):
        with Engine(chronological=True, diagnostics=False) as engine:
            engine.introduce('case', 'box')
            engine.read('The case lorved.')
            engine.acquire_support([self.original])
            for text in ('To lorve means to change into quistal.', 'Lorve does not mean to travel.',
                         'To lorve means to become closed.'):
                engine.acquire_support([{'id': text, 'text': text}])
                self.assertTrue(engine.verify(engine.ask('Did the case become closed?')), text)
            engine.acquire_support([{'id': 'no', 'text': 'Lorve does not mean to become closed.'}])
            self.assertFalse(engine.verify_support(engine.ask('Did the case become closed?')))

    def test_selecting_the_other_source_replays_in_the_episode(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / 'choice.db'
            with Engine(db, chronological=True, diagnostics=False) as engine:
                engine.introduce('case','box')
                engine.read('The case lorved.')
                engine.acquire_support([self.original])
                review=engine.acquire_support([self.alternative])
                question=next(c for c in review['open_questions'] if c['kind']=='definition_review')
                chosen=next(r['external_source'] for r in question['sources']
                            if r['external_source']['document']=='second')
                engine.respond(question, {'source':chosen})
            with Engine(db, diagnostics=False) as engine:
                repeated=engine.acquire_support([self.original, self.alternative])
                self.assertFalse(any(r.get('requires_review') for r in repeated['action_attempts']))
                answer=engine.ask('Did the case become open?')
                self.assertTrue(engine.verify(answer),answer)
                self.assertEqual({v['external_source']['document'] for v in answer['learning_evidence'].values()},
                                 {'second'})
                self.assertFalse(engine.export_knowledge()['action_definitions'])

    def test_equivalent_native_motion_alias_and_zero_budget_leave_evidence_intact(self):
        with Engine(chronological=True, diagnostics=False) as engine:
            engine.read('John dreved to the hall. John lorved to the garden.')
            engine.acquire_support([{'id': 'trip', 'text': 'To lorve means to travel. To dreve means to travel.'}])
            another = {'id': 'going', 'text': 'To lorve means to dreve.'}
            engine.acquire_support([another])
            self.assertTrue(engine.verify(engine.ask('Where is John?')))
            engine.acquire_support([self.alternative], max_candidates=0)
            self.assertTrue(engine.verify(engine.ask('Where is John?')))
