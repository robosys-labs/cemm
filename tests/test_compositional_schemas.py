"""Atomic contracts for native, continuously open compositional schemas."""
import json
from unittest import TestCase

from cemm_sapiens import BeliefKernel, Evidence, Epistemic, QueryPlan
from cemm_sapiens.schema_algebra import (
    SchemaAlgebra, SchemaAtom, SchemaTrial, literal, port,
)


class NativeSchemaAtoms(TestCase):
    def setUp(self):
        self.k = BeliefKernel()
        self.ev = (Evidence('atomic', 'report', 1., ('r1', 0, 0, 1, '')),)
        self.ada = self.k.new_entity('Ada', ('person',), self.ev)
        self.ben = self.k.new_entity('Ben', ('person',), self.ev)
        self.ball = self.k.new_entity('ball', ('object',), self.ev)
        self.box = self.k.new_entity('box', ('object',), self.ev)

    def projection(self, family, predicate, *arguments, probability=1., polarity=1):
        atom = SchemaAtom(family, literal(predicate), tuple(literal(x) for x in arguments), polarity)
        return atom.bind({}, probability, 1. - probability, ('atomic',), ('r1',))

    def test_attribute_executes_as_typed_state(self):
        row = self.k.execute_projection(
            self.projection('attribute', 'texture', self.ball, 'smooth'),
            evidence=self.ev, time=1,
        )
        self.assertEqual((row.relation, row.subject, row.value), ('texture', self.ball, 'smooth'))
        self.assertEqual(row.epistemic, Epistemic.INFERRED)

    def test_cause_preserves_direction_kind_and_probability(self):
        cause = self.k.add_event('break', {'actor': self.ada, 'item': self.ball},
                                 identity='cause', evidence=self.ev)
        effect = self.k.add_event('stop', {'actor': self.ben, 'item': self.box},
                                  identity='effect', evidence=self.ev)
        row = self.k.execute_projection(
            self.projection('cause', 'result', 'frame:' + cause.identity,
                            'frame:' + effect.identity, probability=.7),
            evidence=self.ev,
        )
        self.assertEqual((row.cause, row.effect, row.kind),
                         ('frame:cause', 'frame:effect', 'result'))
        self.assertAlmostEqual(row.confidence, .7)

    def test_intention_creates_goal_without_actualizing_content(self):
        target = self.k.add_event('make', {'actor': self.ada, 'item': self.ball},
                                  identity='wanted', phase='attempted',
                                  epistemic=Epistemic.COUNTERFACTUAL, evidence=self.ev)
        row = self.k.execute_projection(
            self.projection('intention', 'active', self.ada, 'frame:' + target.identity),
            evidence=self.ev,
        )
        self.assertEqual((row.owner, row.status), (self.ada, 'active'))
        self.assertIn(('frame', 'frame:wanted', 'make'), row.constraints)
        self.assertFalse(any(e.operator == 'make' and e.epistemic in
                             (Epistemic.OBSERVED, Epistemic.REPORTED)
                             for e in self.k.events))

    def test_group_perspective_is_bidirectional_without_identity_merge(self):
        group = self.k.new_collection((self.ada, self.ben), label='pair', evidence=self.ev)
        left = self.k.execute_projection(
            self.projection('perspective', 'collective', group, self.ada),
            evidence=self.ev,
        )
        right = self.k.execute_projection(
            self.projection('perspective', 'collective', group, self.ben),
            evidence=self.ev,
        )
        self.assertEqual({left.member, right.member}, {self.ada, self.ben})
        self.assertNotEqual(self.ada, self.ben)
        result = self.k.solve(QueryPlan(('?peer',), (
            ('perspective_peer', group, self.ada, '?peer'),
        )))
        self.assertEqual(result[0].value, self.ben)

    def test_path_retains_origin_waypoint_and_destination_order(self):
        event = self.k.add_event('move', {'actor': self.ada}, identity='trip', evidence=self.ev)
        field = self.k.new_entity('field', ('place',), self.ev)
        home = self.k.new_entity('home', ('place',), self.ev)
        for stage, place, index in (
            ('origin', self.box, 0), ('waypoint', field, 1), ('destination', home, 2),
        ):
            self.k.execute_projection(
                self.projection('path', stage, 'frame:' + event.identity,
                                self.ada, place, index), evidence=self.ev,
            )
        self.assertEqual([x.place for x in self.k.route('frame:trip')],
                         [self.box, field, home])

    def test_unknown_quantity_delta_does_not_invent_an_opening_balance(self):
        delta = self.k.execute_projection(
            self.projection('quantity', 'add', self.ben, 'marble', 2., 'marble'),
            evidence=self.ev, time=1,
        )
        self.assertIsNone(delta.before)
        self.assertFalse(self.k.quantity(self.ben, 'marble', unit='marble'))
        self.k.add_quantity(self.ben, 'marble', 5., unit='marble', evidence=self.ev, time=2)
        self.k.execute_projection(
            self.projection('quantity', 'remove', self.ben, 'marble', 2., 'marble'),
            evidence=self.ev, time=3,
        )
        self.assertEqual(self.k.quantity(self.ben, 'marble', unit='marble')[0][0].value, 3.)

    def test_quantity_identity_alternatives_execute_as_correlated_worlds(self):
        self.k.add_quantity(self.ada, 'marble', 4., unit='marble', time=1,
                            evidence=self.ev)
        self.k.add_quantity_alternatives(
            ((self.ada, .75), (self.ben, .25)), 'marble', 2., unit='marble',
            operation='add', choice='event:actor', time=2, evidence=self.ev,
        )
        rows=self.k.solve(QueryPlan(('?n',), (
            ('quantity', self.ada, 'marble', '?n', 'marble'),
        )))
        self.assertEqual([(x.value, x.probability) for x in rows], [(6., .75), (4., .25)])
        self.assertFalse(self.k.quantity(self.ben, 'marble', unit='marble'))
        self.assertTrue(any(x.subject==self.ben and not x.materialized
                            for x in self.k.numeric_transitions))

        restored=BeliefKernel.load(json.loads(json.dumps(self.k.export())))
        replay=restored.solve(QueryPlan(('?n',), (
            ('quantity', self.ada, 'marble', '?n', 'marble'),
        )))
        self.assertEqual([(x.value, x.probability) for x in replay], [(6., .75), (4., .25)])

    def test_ordinal_is_scoped_and_executable(self):
        row = self.k.execute_projection(
            self.projection('ordinal', 'sequence', self.ball, 0, self.box, 'item'),
            evidence=self.ev,
        )
        self.assertEqual((row.subject, row.index, row.scope, row.role),
                         (self.ball, 0, self.box, 'item'))
        result = self.k.solve(QueryPlan(('?item',), (
            ('ordinal', '?item', 0, self.box, 'item'),
        )))
        self.assertEqual(result[0].value, self.ball)

    def test_all_new_native_rows_roundtrip_with_open_projection(self):
        group = self.k.new_collection((self.ada, self.ben), label='pair', evidence=self.ev)
        self.k.add_perspective(group, self.ada, evidence=self.ev)
        event = self.k.add_event('move', {'actor': self.ada}, identity='route', evidence=self.ev)
        self.k.add_path_step('frame:' + event.identity, self.ada, self.box,
                             'destination', 0, evidence=self.ev)
        self.k.add_ordinal(self.ball, 0, self.box, 'item', evidence=self.ev)
        atom = SchemaAtom('result', literal('owner'), (port('item'), port('to')))
        partial = atom.bind({'item': self.ball}, .4, .6, ('teacher',), ('r2',))
        self.k.execute_projection(partial, evidence=self.ev)
        restored = BeliefKernel.load(json.loads(json.dumps(self.k.export())))
        self.assertEqual(restored.perspectives, self.k.perspectives)
        self.assertEqual(restored.paths, self.k.paths)
        self.assertEqual(restored.ordinals, self.k.ordinals)
        self.assertEqual(restored.schema_projections, self.k.schema_projections)


class ContinuousResultAcquisition(TestCase):
    @staticmethod
    def result_atom():
        return SchemaAtom('result', literal('owner'), (port('item'), port('to')))

    def trial(self, source, occurrence, actor, item, target, *, probability=1., opposed=()):
        return SchemaTrial(
            'glorp', ('actor', 'item', 'to'),
            (self.result_atom(),), source, occurrence,
            (('actor', actor), ('item', item), ('to', target)),
            probability=probability, residual=1. - probability, opposed=opposed,
        )

    def test_result_learning_is_continuous_retractable_and_role_relative(self):
        memory = SchemaAlgebra()
        memory.observe(self.trial('episode-1', 'r1', 'Mia', 'coin', 'Leo'))
        first = memory.project('glorp', {'actor': 'Ada', 'item': 'toy', 'to': 'Ben'})[0]
        self.assertGreater(first.probability, 0.)
        self.assertGreater(first.residual, 0.)

        memory.observe(self.trial('episode-2', 'r2', 'Nora', 'book', 'Ivo'))
        learned = memory.project('glorp', {'actor': 'Ada', 'item': 'toy', 'to': 'Ben'})[0]
        self.assertEqual((learned.family, learned.predicate, learned.arguments),
                         ('result', 'owner', ('toy', 'Ben')))
        self.assertGreater(learned.probability, first.probability)

        incomplete = memory.project('glorp', {'actor': 'Ada', 'item': 'toy'})[0]
        self.assertEqual(incomplete.missing, ('to',))
        self.assertGreater(incomplete.probability, 0.)
        self.assertGreater(incomplete.residual, learned.residual)

        memory.observe(self.trial('episode-3', 'r3', 'Uma', 'key', 'Sol',
                                  opposed=(self.result_atom(),)))
        revised = memory.project('glorp', {'actor': 'Ada', 'item': 'toy', 'to': 'Ben'})[0]
        self.assertLess(revised.probability, learned.probability)
        self.assertGreater(revised.probability, 0.)

        memory.retract('episode-3')
        restored = memory.project('glorp', {'actor': 'Ada', 'item': 'toy', 'to': 'Ben'})[0]
        self.assertAlmostEqual(restored.probability, learned.probability)

    def test_complete_result_projection_executes_but_partial_one_stays_open(self):
        memory = SchemaAlgebra()
        memory.observe(self.trial('episode-1', 'r1', 'Mia', 'coin', 'Leo'))
        memory.observe(self.trial('episode-2', 'r2', 'Nora', 'book', 'Ivo'))
        k = BeliefKernel()
        ev = (Evidence('transfer', 'report', 1., ('r3', 0, 0, 1, '')),)
        toy = k.new_entity('toy', ('object',), ev)
        ben = k.new_entity('Ben', ('person',), ev)
        full = memory.project('glorp', {'item': toy, 'to': ben})[0]
        row = k.execute_projection(full, evidence=ev, time=1, derived_from='r3.0')
        self.assertEqual((row.relation, row.subject, row.value), ('owner', toy, ben))
        self.assertEqual(row.epistemic, Epistemic.INFERRED)

        partial = memory.project('glorp', {'item': toy})[0]
        self.assertIsNone(k.execute_projection(partial, evidence=ev, time=2))
        self.assertIn(partial, k.schema_projections)

    def test_schema_memory_roundtrip_preserves_statistics(self):
        memory = SchemaAlgebra()
        memory.observe(self.trial('episode-1', 'r1', 'Mia', 'coin', 'Leo'))
        memory.observe(self.trial('episode-2', 'r2', 'Nora', 'book', 'Ivo'))
        restored = SchemaAlgebra.load(json.loads(json.dumps(memory.export())))
        roles = {'actor': 'Ada', 'item': 'toy', 'to': 'Ben'}
        self.assertEqual(restored.project('glorp', roles), memory.project('glorp', roles))

