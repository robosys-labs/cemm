"""Regression and metamorphic checks for the native solver and learning state."""
from copy import deepcopy
import json
from math import log
import unittest

from cemm_sapiens.nucleus import (BeliefKernel, Epistemic as Mode, Evidence,
                                   LearningSignal, QueryPlan)
from cemm_sapiens.relational import RelationalCognition
from cemm_sapiens.world import World


def proof(source):
    return (Evidence(source, 'report'),)


def recover(kernel):
    return BeliefKernel.load(json.loads(json.dumps(kernel.export())))


class KernelCase(unittest.TestCase):
    def setUp(self):
        self.k = BeliefKernel(beam=2)
        self.a = self.k.new_entity('Lin')
        self.b = self.k.new_entity('Tao')
        self.box = self.k.new_entity('box')

    def answer(self, field, *goals):
        return self.k.solve(QueryPlan((field,), goals))

    def values(self, field, *goals):
        return [r.value for r in self.answer(field, *goals)]

    def masses(self, field, *goals):
        return {r.value: round(r.probability, 8) for r in self.answer(field, *goals)}

    def reference(self, p=.8):
        return self.k.mention('they', 'they', ((self.a, p), (self.b, 1. - p)))


class Joins(KernelCase):
    def test_repeated_role_is_one_observation(self):
        mention = self.reference()
        self.k.add_event('open', {'actor': mention, 'item': self.box},
                         evidence=proof('report'), confidence=.75)
        actor = ('role', '?v', 'actor', '?who')
        op = ('event', '?v', 'open')
        for goals in [(actor,), (actor, actor), (op, actor, op),
                      (('identity', mention, '?who'), actor)]:
            self.assertEqual(self.masses('?who', *goals), {self.a: .6, self.b: .15})

    def test_identity_is_shared_between_two_roles_and_a_state(self):
        mention = self.reference()
        self.k.add_event('wash', {'actor': mention, 'patient': mention})
        self.k.add_state('near', self.box, mention)
        first = ('role', '?v', 'actor', self.a)
        second = ('role', '?v', 'patient', self.b)
        self.assertFalse(self.answer('?v', first, second))
        self.assertFalse(self.answer('?v', first, ('state', 'near', self.box, self.b)))
        both = ('role', '?v', 'actor', '?who'), ('role', '?v', 'patient', '?who')
        self.assertEqual(self.masses('?who', *both), {self.a: .8, self.b: .2})

    def test_missing_role_is_not_an_asserted_negative(self):
        self.k.add_event('dance', {'actor': self.a})
        actor = ('role', '?v', 'actor', self.a)
        missing = ('role', '?v', 'with', self.b)
        self.assertFalse(self.answer('?v', actor, ('not', missing)))
        self.assertFalse(self.answer('?unbound', actor))
        self.assertFalse(self.answer('?v', ('not', ('state', 'color', '?v', 'blue'))))

    def test_signed_event_and_alias_survive_restore(self):
        self.k.predicate_aliases = {'wrote': 'write'}
        self.k.add_event('write', {'actor': self.a}, epistemic=Mode.DENIED)
        self.k.add_event('write', {'actor': self.b}, epistemic=Mode.REPORTED)
        self.k = recover(self.k)
        op, role = ('event', '?v', 'wrote'), ('role', '?v', 'actor', '?who')
        self.assertEqual(self.values('?who', op, role), [self.b])
        self.assertEqual(self.values('?who', role, ('not', op)), [self.a])
        self.assertEqual(self.values('?who', ('not', role)), [self.a])

    def test_explicit_denial_and_dispute(self):
        goal = ('state', 'color', self.box, '?which')
        self.k.add_state('color', self.box, 'red', epistemic=Mode.DENIED, evidence=proof('A'))
        self.assertFalse(self.answer('?which', goal))
        self.assertEqual(self.values('?which', ('not', goal)), ['red'])
        self.k.add_state('color', self.box, 'red', evidence=proof('B'))
        disputed = self.k.evaluate_claim(QueryPlan(('?which',), (goal,)), 'red')
        self.assertEqual(disputed.status, 'disputed')
        self.assertEqual(self.answer('?which', goal)[0].status, 'disputed')
        self.assertEqual(self.answer('?which', ('not', goal))[0].evidence, proof('A'))
        self.assertEqual({e.source for e in disputed.evidence}, {'A', 'B'})
        self.k.retract('A')
        self.assertEqual(self.values('?which', goal), ['red'])

    def test_replay_occurrence_and_new_occurrence(self):
        role = {'actor': self.a}
        for _ in range(3):
            self.k.add_event('jump', role, identity='occurrence', evidence=proof('A'))
        self.k = recover(self.k)
        self.k.add_event('jump', role, identity='occurrence', evidence=proof('A'))
        self.k.add_event('jump', role, identity='next', evidence=proof('A'))
        self.assertEqual(self.values('?v', ('event', '?v', 'jump')), ['occurrence', 'next'])
        with self.assertRaises(ValueError):
            self.k.add_event('jump', {'actor': self.b}, identity='occurrence')

    def test_no_past_episode_rows_in_any_current_join(self):
        self.k.add_event('jump', {'actor': self.a})
        self.k.add_quantity(self.box, 'coins', 4)
        self.k.add_state('owner', self.box, self.a)
        self.k.end_episode()
        self.k.begin_episode()
        self.k = recover(self.k)
        for goal in [('event', '?x', 'jump'), ('role', '?x', 'actor', self.a),
                     ('frame', '?x', 'jump'), ('state', 'owner', self.box, '?x'),
                     ('quantity', self.box, 'coins', '?x', 'count')]:
            self.assertFalse(self.answer('?x', goal))
        self.assertEqual(self.k.recall_state('owner', self.box)[0][0], self.a)

    def test_independent_reports_do_not_disappear_when_one_is_withdrawn(self):
        for source in ['A', 'A', 'B']:
            self.k.add_state('owner', self.box, self.a, evidence=proof(source))
        goal = ('state', 'owner', self.box, '?who')
        result, = self.answer('?who', goal)
        self.assertEqual(set(result.proofs), {proof('A'), proof('B')})
        self.k.retract('A')
        result, = self.answer('?who', goal)
        self.assertEqual(result.proofs, (proof('B'),))

    def test_deterministic_count_and_late_join_never_pruned(self):
        for n in range(100):
            child = self.k.new_entity(str(n))
            self.k.add_state('on', child, 'bus')
        self.k.add_state('hat', child, 'green')
        all_rows = ('state', 'on', '?x', 'bus')
        last = ('state', 'hat', '?x', 'green')
        plan = QueryPlan(('?x',), (all_rows,), ('count', '?x'), max_assignments=1)
        result, = self.k.solve(plan)
        self.assertEqual((result.value, result.truncated), (100, False))
        self.assertEqual(self.values('?x', all_rows, last), [child])
        self.assertEqual(self.values('?x', last, all_rows), [child])

    def test_ambiguity_limit_reports_incompleteness(self):
        for _ in range(3):
            self.k.add_event('sit', {'actor': self.reference(.5)})
        terms = (('role', '?v', 'actor', '?x'),)
        args = ('?x',), terms, ('count', '?x')
        result, = self.k.solve(QueryPlan(*args, max_assignments=7))
        self.assertEqual((result.status, result.value, result.truncated),
                         ('incomplete', None, True))
        rows = self.k.solve(QueryPlan(*args, max_assignments=8))
        self.assertEqual({r.value: r.probability for r in rows}, {1: .25, 2: .75})

    def test_branch_mass_paid_once_and_join_obeys_interpretation(self):
        worlds = []
        for color, city, p in [('red', 'Oslo', .8), ('blue', 'Lima', .2)]:
            w = World()
            ball = w.introduce('ball')
            w.now = 1
            w.record(('color', ball, color), True, (city,))
            w.record(('location', ball, city), True, (city,))
            worlds.append((w, log(p)))
        self.k.ingest_worlds(worlds, 'story')
        self.k = recover(self.k)
        where = ('state', 'location', '?x', '?where')
        red = ('state', 'color', '?x', 'red')
        self.assertEqual(self.masses('?where', where), {'Oslo': .8, 'Lima': .2})
        self.assertEqual(self.masses('?where', where, red), {'Oslo': .8})
        result, = self.k.solve(QueryPlan(('?where',), (where,), ('count', '?where')))
        self.assertEqual((result.value, result.probability), (1, 1.))


class Transitions(KernelCase):
    def teach(self):
        self.k.teach_schema('unlock', 'turn', ('key', 'box'),
                            preconditions=(('fits', 'key', 'box'),),
                            effects=(('open', 'box', 'yes'),), source='lesson')

    def unlock(self):
        self.k.add_event('turn', {'key': self.a, 'box': self.box}, evidence=proof('turn'))

    def test_nonfactual_event_or_incomplete_phase_never_fires_effect(self):
        self.teach()
        self.k.add_state('fits', self.a, self.box)
        for mode in [Mode.UNRESOLVED, Mode.DENIED, Mode.PREDICTED, Mode.COUNTERFACTUAL]:
            self.k.add_event('turn', {'key': self.a, 'box': self.box}, epistemic=mode)
        for phase in ['attempted', 'prevented', 'hypothetical', 'intended', 'ongoing']:
            self.k.add_event('turn', {'key': self.a, 'box': self.box}, phase=phase)
        self.assertEqual(self.k.classify('open', self.box, 'yes'), 'unknown')
        self.unlock()
        self.assertEqual(self.k.classify('open', self.box, 'yes'), 'supported')

    def test_two_premise_paths_and_downstream_effect_repair(self):
        self.teach()
        self.k.teach_schema('reach', 'look', ('box',),
                            preconditions=(('open', 'box', 'yes'),),
                            effects=(('visible', 'box', 'yes'),), source='lesson')
        for source in ['first', 'second']:
            self.k.add_state('fits', self.a, self.box, evidence=proof(source))
        self.unlock()
        self.k.add_event('look', {'box': self.box}, evidence=proof('look'))
        self.k = recover(self.k)
        self.k.retract('first')
        goal = ('state', 'visible', self.box, '?v')
        result, = self.answer('?v', goal)
        self.assertEqual({e.source for e in result.evidence}, {'second', 'turn', 'look', 'lesson'})
        self.k.retract('second')
        self.assertFalse(self.answer('?v', goal))
        self.assertEqual(self.k.classify('open', self.box, 'yes'), 'unknown')

    def test_alternative_effects_cannot_leak_across_choices(self):
        self.k.teach_schema('paint', 'dip', ('item',),
            alternatives=((.7, (('color', 'item', 'red'), ('texture', 'item', 'rough'))),
                          (.3, (('color', 'item', 'blue'), ('texture', 'item', 'smooth')))),
            source='paint')
        self.k.add_event('dip', {'item': self.box})
        self.k = recover(self.k)
        self.assertEqual(self.masses('?v', ('state', 'color', self.box, 'red'),
                                   ('state', 'texture', self.box, '?v')), {'rough': .7})
        self.assertEqual(self.k.classify('texture', self.box, 'smooth'), 'unresolved')

    def test_reordered_numeric_deltas_and_functional_intervals(self):
        self.k.teach_relation('position', functional=True, source='rule')
        self.k.tick(5)
        for t, place, op, amount in [(1, 'A', 'set', 6), (5, 'C', 'multiply', 2), (3, 'B', 'add', 4)]:
            self.k.add_state('position', self.box, place, time=t, evidence=proof(place))
            self.k.add_quantity(self.box, 'coins', amount, operation=op, time=t, evidence=proof(place))
        self.k = recover(self.k)
        def current(t):
            return (self.values('?x', ('state', 'position', self.box, '?x', t)),
                    self.values('?x', ('quantity', self.box, 'coins', '?x', 'count', t)))
        self.assertEqual(current(2), (['A'], [6.]))
        self.assertEqual(current(4), (['B'], [10.]))
        self.assertEqual(current(5), (['C'], [20.]))
        self.k.retract('B')
        self.assertEqual(current(4), (['A'], [6.]))
        self.assertEqual(current(5), (['C'], [12.]))
        self.k.retract('C')
        self.assertEqual(current(5), (['A'], [6.]))

    def test_event_and_premise_weights_survive_derivation_without_double_use(self):
        self.teach()
        self.k.add_state('fits', self.a, self.box, confidence=.8, evidence=proof('fits'))
        self.k.add_event('turn', {'key': self.a, 'box': self.box}, confidence=.5,
                         evidence=proof('turn'))
        self.k = recover(self.k)
        result = ('state', 'open', '?box', 'yes')
        event = ('event', '?v', 'turn')
        premise = ('state', 'fits', self.a, '?box')
        for goals in [(result,), (result, event), (event, result, premise), (premise, result)]:
            self.assertEqual(self.masses('?box', *goals), {self.box: .4})

    def test_alternative_premises_remain_correlated_through_later_effects(self):
        self.k.teach_schema('roll', 'roll', ('item',),
            alternatives=((.75, (('left', 'item', 'yes'),)), (.25, (('right', 'item', 'yes'),))),
            source='lesson')
        self.k.teach_schema('follow', 'follow', ('item',),
            preconditions=(('left', 'item', 'yes'),), effects=(('seen', 'item', 'yes'),), source='lesson')
        self.k.teach_schema('impossible', 'follow', ('item',),
            preconditions=(('left', 'item', 'yes'), ('right', 'item', 'yes')),
            effects=(('both', 'item', 'yes'),), source='lesson')
        self.k.add_event('roll', {'item': self.box})
        self.k.add_event('follow', {'item': self.box})
        self.k = recover(self.k)
        seen = ('state', 'seen', '?x', 'yes')
        self.assertEqual(self.masses('?x', seen), {self.box: .75})
        self.assertFalse(self.answer('?x', seen, ('state', 'right', '?x', 'yes')))
        self.assertFalse(self.answer('?x', ('state', 'both', '?x', 'yes')))

    def test_inferred_successor_and_temporally_unrelated_uncertainty(self):
        self.k.teach_relation('place', functional=True, source='rules')
        self.k.teach_schema('move', 'move', ('item', 'to'),
                            effects=(('place', 'item', 'to'),), source='rules')
        self.k.add_state('place', self.box, self.a)
        self.k.tick()
        self.k.add_event('move', {'item': self.box, 'to': self.b}, evidence=proof('B'))
        self.k.add_state('open', self.box, 'yes', time=2, epistemic=Mode.UNRESOLVED)
        self.assertEqual(self.k.classify('locked', self.box, 'yes', 0), 'unknown')
        self.assertEqual(self.values('?x', ('state', 'place', self.box, '?x')), [self.b])
        self.k.retract('B')
        self.assertEqual(self.values('?x', ('state', 'place', self.box, '?x')), [self.a])


class Persistence(KernelCase):
    def test_binding_update_is_one_source_reversible_distribution(self):
        mid = self.reference(.5)
        self.k.open_identity(mid, {self.a: .5, self.b: .5})
        self.k.update_binding(mid, {self.a: .99, self.b: .01}, 'hint')
        self.k = recover(self.k)
        for expected in [.99, .5]:
            self.assertAlmostEqual(dict(self.k.binding_options(mid))[self.a], expected)
            self.assertEqual(self.k.binding_options(mid), self.k.resolve_identity(mid))
            self.k.retract('hint')

    def test_nested_evidence_roundtrip_preserves_proof_hashes(self):
        ev = Evidence('report', 'text', 1., (['source', 4], {'points': [[3], [4]]}))
        self.k.add_state('color', self.box, 'blue', evidence=(ev,))
        goal = ('state', 'color', self.box, '?x')
        expected = self.answer('?x', goal, goal)
        self.k = recover(self.k)
        self.assertEqual(expected, self.answer('?x', goal, goal))
        self.assertEqual(expected[0].evidence, (ev,))

    def test_learning_handlers_stay_with_branch_after_copy_and_restore(self):
        name = self.k.grammar.teach('Lin waves', {'actor': 'Lin', 'operator': 'waves'}, 'origin')
        for branch in (deepcopy(self.k), recover(self.k), RelationalCognition(self.k).simulate().kernel):
            branch.learn_ranking('branch/update', 'rank', 1.)
            branch.learning.observe(LearningSignal('branch/feedback', 'construction_transfer',
                context=(('construction', name), ('success', False))))
            self.assertAlmostEqual(branch.ranker.reliability('rank'), 2/3)
            self.assertEqual(branch.grammar.constructions[name].failures, 2.)
            self.assertEqual(self.k.ranker.reliability('rank'), .5)
            self.assertEqual(self.k.grammar.constructions[name].failures, 1.)
            branch = recover(branch)
            branch.retract('branch')
            self.assertEqual(branch.ranker.reliability('rank'), .5)
            self.assertEqual(branch.grammar.constructions[name], self.k.grammar.constructions[name])

    def test_prior_schema_role_and_relation_restored_after_correction_withdrawn(self):
        for src, functional, kind, effect in [('A', False, 'person', 'yes'), ('B', True, 'car', 'no')]:
            self.k.teach_relation('owner', functional=functional, inverse=kind, source=src)
            self.k.teach_role('touch', 'actor', {kind: 1.}, source=src, success=not functional)
            self.k.teach_schema('touch', 'touch', ('item',), effects=(('clean', 'item', effect),), source=src)
            if src == 'A':
                expected = (self.k.schemas.copy(), self.k.relation_schemas.copy(),
                            self.k.role_constraints.copy())
        self.k.add_event('touch', {'item': self.box})
        self.k = recover(self.k)
        self.k.retract('B')
        self.assertEqual((self.k.schemas, self.k.relation_schemas, self.k.role_constraints), expected)
        self.assertEqual(self.k.classify('clean', self.box, 'yes'), 'supported')
        self.assertEqual(self.k.classify('clean', self.box, 'no'), 'unknown')


class Adapters(KernelCase):
    def test_perception_preserves_tracks_and_epistemic_source(self):
        track = self.k.ingest_perception((7,), [('color', 7, 'blue')], 1, 'eye')[7]
        self.k = recover(self.k)
        self.assertEqual(self.k.ingest_perception((7,), [], 2, 'new eye')[7], track)
        goal = ('state', 'color', track, '?c')
        self.assertEqual(self.answer('?c', goal)[0].evidence[0].channel, 'perception')
        self.k.retract('eye')
        self.assertFalse(self.answer('?c', goal))
        self.assertEqual(self.k.candidates('7')[0][0], track)

    def test_percept_type_and_alias_follow_surviving_source(self):
        track = self.k.ingest_perception((8,), [], 1, 'sensor')[8]
        self.k = recover(self.k)
        self.k.retract('sensor')
        self.assertFalse(self.answer('?x', ('type', '?x', 'perceived')))
        self.assertFalse(self.k.candidates('8'))
        self.assertEqual(self.k.ingest_perception((8,), [], 2, 'camera')[8], track)
        result, = self.answer('?x', ('type', '?x', 'perceived'))
        self.assertEqual(result.evidence[0].source, 'camera')

    def test_riddle_requires_joint_support_with_explicit_denial(self):
        self.k.add_state('part', self.box, 'key', interpretation='left')
        cog = RelationalCognition(self.k)
        q = 'What has keys but cannot open locks?'
        self.assertEqual(cog.solve(q).status, 'unknown')
        self.k.add_state('capability', self.box, 'open lock', interpretation='right',
                         epistemic=Mode.DENIED)
        self.assertEqual(cog.solve(q).status, 'unknown')
        self.k.add_state('capability', self.box, 'open lock', interpretation='left',
                         epistemic=Mode.DENIED)
        self.assertEqual(cog.solve(q).value, 'box')

    def test_analogy_signatures_honor_time_episode_and_modality(self):
        cog = RelationalCognition(self.k)
        self.k.add_state('function', self.box, 'stale', end=0)
        self.k.add_state('function', self.box, 'future', time=3)
        self.k.add_state('function', self.box, 'denied', epistemic=Mode.DENIED)
        self.k.add_state('function', self.box, 'good')
        self.k.add_frame('planned', {'actor': self.box}, phase='intended')
        self.k.add_frame('gone', {'actor': self.box}, end=1)
        self.k.add_frame('future', {'actor': self.box}, time=3)
        self.k.tick(2)
        self.assertEqual([r.predicate for r in cog.signatures(self.box)], ['good'])
        self.k.begin_episode()
        self.assertFalse(cog.signatures(self.box))


if __name__ == '__main__':
    unittest.main()
