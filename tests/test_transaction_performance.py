"""Transaction controls for speculative native forks.

These pin the invariants that let decoder branches share immutable native
terms: a failed branch leaves no state, replay receipts keep exact
dependency-local invalidation, withdrawn sources stop supporting their
answers, repeated runs agree, and reading never admits into the live world.
They are semantic controls, not a benchmark of external comprehension.
"""
import json
import unittest
from copy import deepcopy

from nucleus import Engine
from nucleus.language import Grounder
from nucleus.model import Form, Number, Ref, Var, atom
from nucleus.reading_replay_dependencies import (
    _hash, _stable, capture_dependencies, dependencies_current,
    finish_dependencies)
from nucleus.world import Entity, Gap, Occurrence, Trace


def snapshot(world):
    """Native mutable state of one world, without disposable caches."""
    return {
        'step': world.step,
        'phase': world.phase,
        'seed': deepcopy(world.seed),
        'entities': {ref: deepcopy(entity)
                     for ref, entity in world.entities.items()},
        'traces': dict(world.traces),
        'assertions': list(world.assertions),
        'claims': dict(world.claims),
        'history': {key: list(rows) for key, rows in world.history.items()},
        'invalidations': {key: list(rows)
                          for key, rows in world.invalidations.items()},
        'gaps': deepcopy(world.gaps),
        'events': list(world.events),
        'compositions': dict(world.compositions),
        'holes': dict(world.holes),
        'bound_refs': dict(world.bound_refs),
        'confirmations': dict(world.confirmations),
        'modal_senses': dict(world.modal_senses),
        'learned_forms': dict(world.learned_forms),
        'learned_frames': dict(world.learned_frames),
        'learned_kinds': dict(world.learned_kinds),
        'learned_modifiers': dict(world.learned_modifiers),
        'focus': world.focus,
        'discourse_participants': world.discourse_participants,
        'discourse_focus': world.discourse_focus,
        'interpretation_refs': list(world.interpretation_refs),
    }


class TransactionPerformanceTest(unittest.TestCase):
    def setUp(self):
        self.engine = Engine(diagnostics=False)
        self.addCleanup(self.engine.close)

    def world(self):
        return self.engine.w.fork()

    def status(self, answer):
        return answer.get('native_status', answer.get('status'))

    # Immutable sharing: a speculative copy reuses frozen terms exactly,
    # while every mutable container remains independent.

    def test_frozen_native_terms_are_shared_not_rebuilt(self):
        subject = Ref('person', 'kind')
        term = Form('and', (atom('open', subject=subject),
                            atom('close', subject=subject)))
        for value in (term, *term.args, subject, Var('@x', 'entity'),
                      Number(2, 'minutes')):
            self.assertIs(deepcopy(value), value)
        world = self.world()
        trace = world.trace('source', 'source_meaning')
        occurrence = Occurrence(Ref('event'), atom('open', subject=subject),
                                0, None, trace)
        self.assertIs(deepcopy(trace), trace)
        self.assertIs(deepcopy(occurrence), occurrence)
        # A mutable owner is still copied, and nested terms stay shared.
        values = [term, {'nested': term}]
        copied = deepcopy(values)
        self.assertIsNot(copied, values)
        self.assertIs(copied[0], term)
        self.assertIs(copied[1]['nested'], term)

    def test_fork_shares_terms_but_isolates_mutable_records(self):
        world = self.world()
        node = atom('open', subject=Ref('person', 'kind'))
        trace = world.trace('source', 'source_meaning')
        world.assertions.append((world.step, node, trace))
        world.entities[Ref('probe', 'entity')] = Entity(
            Ref('probe', 'entity'), 'person', 'probe', world.step, trace)
        branch = world.fork()
        self.assertIs(branch.assertions[0][1], node)
        self.assertIs(branch.traces[trace], world.traces[trace])
        self.assertIsNot(branch.assertions, world.assertions)
        self.assertIsNot(branch.entities, world.entities)
        self.assertIsNot(branch.entities[Ref('probe', 'entity')],
                         world.entities[Ref('probe', 'entity')])

    def test_fork_shares_seed_until_the_branch_detaches_it(self):
        world = self.world()
        branch = world.fork()
        self.assertIs(branch.seed, world.seed)
        branch.seed = deepcopy(branch.seed)
        self.assertIsNot(branch.seed, world.seed)
        branch.seed['kinds'].setdefault('branch_only', [])
        self.assertNotIn('branch_only', world.seed['kinds'])

    def test_term_subclass_is_rebuilt_not_shared(self):
        class Marked(Ref):
            pass
        value = Marked('person', 'kind')
        object.__setattr__(value, 'extra', ['branch'])
        copied = deepcopy(value)
        self.assertIsNot(copied, value)
        self.assertEqual(copied.name, value.name)
        copied.extra.append('second')
        self.assertEqual(value.extra, ['branch'])

    def test_trace_subclass_is_rebuilt_not_shared(self):
        class MarkedTrace(Trace):
            pass
        trace = MarkedTrace('scene', 'text', 1, 'source_meaning')
        trace.extra = ['branch']
        copied = deepcopy(trace)
        self.assertIsNot(copied, trace)
        self.assertEqual(copied.text, trace.text)
        copied.extra.append('second')
        self.assertEqual(trace.extra, ['branch'])

    # Failed-branch isolation: speculative mutations never reach the parent.

    def test_failed_branch_leaves_committed_world_unchanged(self):
        world = self.world()
        subject = world.introduce('learner', 'person', text='Learner')
        before = snapshot(world)
        branch = world.fork()
        branch.introduce('branch only', 'person', text='branch')
        branch.trace('branch', 'source_meaning')
        branch.gaps.append({'step': branch.step, 'input': 'branch',
                            'text': 'branch', 'reason': 'probe', 'detail': {}})
        branch.history.setdefault((subject, 'location'), []).append(
            (branch.step, Ref('berlin', 'entity'), 'branch'))
        branch.entities[subject].role_types.setdefault('person', []).append(
            'branch')
        self.assertNotEqual(snapshot(branch), before)
        self.assertEqual(snapshot(world), before)

    def test_failed_native_decode_is_transactional(self):
        world = self.world()
        world.active_episode_start = -1
        world.active_reference_horizon = world.step + 1
        before = snapshot(world)
        trial = world.fork()
        with self.assertRaises(Gap):
            Grounder(trial).decode('What should Dana do?', True)
        self.assertEqual(snapshot(world), before)

    def test_fork_preserves_explicit_work_budgets(self):
        world = self.world()
        world.max_entities = 0
        before = snapshot(world)
        branch = world.fork()
        self.assertEqual(branch.max_entities, world.max_entities)
        self.assertEqual(branch.max_steps, world.max_steps)
        with self.assertRaises(Gap):
            branch.introduce('overflow', 'person', text='overflow')
        self.assertEqual(snapshot(world), before)

    # Native receipts: exact inputs stay hashed exactly, dependency guards
    # invalidate only for the evidence they actually read.

    def test_native_receipt_digest_is_unchanged(self):
        value = {'atom': atom('open', subject=Ref('person', 'kind')),
                 'rows': [1, 'two', {'set': {'b', 'a'}}]}
        self.assertEqual(
            _hash(value),
            '05c42f0cbab11c56580a1a2bce529035c77032ac0086e388f4c9cc056031c6a0')
        self.assertEqual(_hash(deepcopy(value)), _hash(value))

    def test_receipt_keeps_stateful_scalar_subclass_fields(self):
        from nucleus.decoding_trace import SourceToken
        first = SourceToken('w', 0, 1, 'a')
        second = SourceToken('w', 2, 3, 'b')
        self.assertNotEqual(_stable(first), _stable(second))
        self.assertEqual(_stable(first), _stable(SourceToken('w', 0, 1, 'a')))

    def test_replay_guard_is_dependency_local(self):
        world = self.world()
        observer = capture_dependencies(world, {})
        len(world.entities)
        guard = finish_dependencies(world, observer)
        self.assertEqual([row['selector'] for row in guard['reads']],
                         [('length', 'entities')])
        self.assertTrue(dependencies_current(world, guard))
        world.traces['unrelated'] = world.trace('unrelated', 'source_meaning')
        self.assertTrue(dependencies_current(world, guard),
                        'unread evidence must not invalidate a guard')
        world.entities[Ref('probe', 'entity')] = Entity(
            Ref('probe', 'entity'), 'person', 'probe', world.step,
            world.trace('probe', 'introduce_entity'))
        self.assertFalse(dependencies_current(world, guard),
                         'a changed read input must invalidate the guard')

    # Source withdrawal: dependent support disappears, independent state
    # remains, and the live world was never mutated by reading.

    def test_withdrawn_source_stops_supporting_its_answer(self):
        before = snapshot(self.engine.w)
        self.engine.read_prose([{'id': 'd1', 'text': 'The account is locked.'}],
                               source_scope='withdraw', unit_budget=128)
        self.assertEqual(
            self.status(self.engine.ask('Is the account locked?',
                                        source_scope='withdraw')),
            'supported')
        self.engine.revise_prose('withdraw', 'd1', None)
        self.engine.read_prose([], source_scope='withdraw', unit_budget=128)
        after = self.engine.ask('Is the account locked?', source_scope='withdraw')
        self.assertEqual(self.status(after), 'unknown')
        self.assertIn('premise_derivation_valid', after)
        self.assertIs(after['premise_derivation_valid'], False)
        self.assertEqual(snapshot(self.engine.w), before)

    def test_revised_source_replaces_the_answer_not_the_history(self):
        self.engine.read_prose([{'id': 'd1', 'text': 'The account is locked.'}],
                               source_scope='revise', unit_budget=128)
        self.assertEqual(
            self.status(self.engine.ask('Is the account locked?',
                                        source_scope='revise')),
            'supported')
        self.engine.revise_prose('revise', 'd1', 'The account is not locked.')
        self.engine.read_prose([], source_scope='revise', unit_budget=128)
        self.assertEqual(
            self.status(self.engine.ask('Is the account locked?',
                                        source_scope='revise')),
            'denied')

    # Determinism and admission boundaries.

    def outcome(self, text):
        engine = Engine(diagnostics=False)
        try:
            reading = engine.read_prose(
                [{'id': 'determinism', 'text': text}],
                source_scope='determinism', unit_budget=128)
            view = {'work': reading['work'],
                    'partial_sources': reading['partial_sources'],
                    'documents': reading['documents']}
            return json.loads(json.dumps(view, sort_keys=True, default=str))
        finally:
            engine.close()

    def test_repeated_runs_are_deterministic(self):
        text = ('Hi support, I cannot log in to my account. '
                'My account is probably locked now.')
        self.assertEqual(self.outcome(text), self.outcome(text))

    def test_reading_does_not_admit_into_the_live_world(self):
        before = snapshot(self.engine.w)
        reading = self.engine.read_prose(
            [{'id': 'live', 'text': 'The account is locked.'}],
            source_scope='live', unit_budget=128)
        self.assertEqual(
            self.status(self.engine.ask('Is the account locked?',
                                        source_scope='live')),
            'supported')
        self.assertFalse(reading['committed'])
        self.assertFalse(reading['authorizes_action'])
        self.assertFalse(reading['certifies_truth'])
        self.assertEqual(snapshot(self.engine.w), before)


if __name__ == '__main__':
    unittest.main()
