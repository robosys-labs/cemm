"""Atomic gates for the shared semantic-reconstruction substrate.

These tests assert native records first and ordinary prose second.  They are
deliberately phrased with names and fillers that do not occur in the sealed
evaluation panel.
"""
import json
from unittest import TestCase

from cemm_sapiens import (
    AspectLink,
    BeliefKernel,
    ContentFrameLink,
    Epistemic,
    Evidence,
    InventoryFluent,
    QueryPlan,
    Sapiens,
)


class NativeGraphAtoms(TestCase):
    def setUp(self):
        self.k = BeliefKernel()
        self.ev = (Evidence('atomic-graph', 'report', 1., ('r1', 0, 0, 1, '')),)
        self.aya = self.k.new_entity('Aya', ('person',), self.ev)
        self.kite = self.k.new_entity('kite', ('object',), self.ev)
        self.crate = self.k.new_entity('crate', ('container',), self.ev)

    def test_scoped_content_and_aspect_are_executable_without_actuality_leak(self):
        parent = self.k.add_event('want', {'actor': self.aya}, identity='desire',
                                  evidence=self.ev)
        child = self.k.add_event(
            'paint', {'actor': self.aya, 'item': self.kite}, identity='painting',
            phase='intended', epistemic=Epistemic.PREDICTED,
            evidence=self.ev, parent='frame:desire',
        )
        link = self.k.add_content(
            parent.identity, child.identity, owner=self.aya, mode='want',
            factuality='nonactual', world='frame:desire', control='subject',
            temporal='desired', surface='paint kite', evidence=self.ev,
        )
        aspect = self.k.add_aspect(
            parent.identity, child.identity, 'prospective', controller=self.aya,
            evidence=self.ev,
        )
        self.assertIsInstance(link, ContentFrameLink)
        self.assertIsInstance(aspect, AspectLink)
        rows = self.k.solve(QueryPlan(('?item',), (
            ('event', '?parent', 'want'),
            ('content', '?parent', '?child'),
            ('phase', '?child', '?phase'),
            ('frame', '?child', 'paint'),
            ('frame_role', '?child', 'item', '?item'),
        )))
        self.assertEqual(rows[0].value, self.kite)
        self.assertFalse(self.k.solve(QueryPlan(('?event',), (
            ('event', '?event', 'paint'),
            ('role', '?event', 'item', self.kite),
        ))))
        restored = BeliefKernel.load(json.loads(json.dumps(self.k.export())))
        self.assertEqual(restored.content_links, self.k.content_links)
        self.assertEqual(restored.aspects, self.k.aspects)

    def test_inventory_identity_survives_actor_and_holder_changes(self):
        ledger = self.k.new_inventory(
            'pear', self.crate, holder=self.aya, time=1, evidence=self.ev,
        )
        self.assertIsInstance(self.k.inventories[ledger], InventoryFluent)
        self.k.add_quantity(ledger, 'pear', 9, unit='pear', time=1,
                            evidence=self.ev)
        self.k.add_quantity(ledger, 'pear', 3, unit='pear', operation='remove',
                            time=2, evidence=self.ev)
        other = self.k.new_entity('Ojo', ('person',), self.ev)
        self.k.add_state('custody', ledger, other, time=3,
                         epistemic=Epistemic.INFERRED, evidence=self.ev)
        self.k.add_quantity(ledger, 'pear', 2, unit='pear', operation='add',
                            time=3, evidence=self.ev)
        rows = self.k.solve(QueryPlan(('?amount',), (
            ('inventory', '?inventory', self.crate, 'pear', '?batch'),
            ('quantity', self.crate, 'pear', '?amount', 'pear'),
        )))
        self.assertEqual(rows[0].value, 8.)
        restored = BeliefKernel.load(json.loads(json.dumps(self.k.export())))
        self.assertEqual(restored.inventories, self.k.inventories)
        replay = restored.solve(QueryPlan(('?amount',), (
            ('quantity', self.crate, 'pear', '?amount', 'pear'),
        )))
        self.assertEqual(replay[0].value, 8.)

    def test_group_path_ordinal_and_new_records_roundtrip(self):
        ojo = self.k.new_entity('Ojo', ('person',), self.ev)
        group_a = self.k.new_collection((self.aya, ojo), evidence=self.ev)
        group_b = self.k.new_collection((ojo, self.aya), evidence=self.ev)
        self.assertEqual(group_a, group_b)

        trip = self.k.add_event('move', {'actor': self.aya, 'item': self.kite},
                                identity='trip', evidence=self.ev)
        shed = self.k.new_entity('shed', ('place',), self.ev)
        self.k.add_path_step('frame:' + trip.identity, self.kite, self.crate,
                             'origin', 0, evidence=self.ev)
        self.k.add_path_step('frame:' + trip.identity, self.kite, shed,
                             'destination', 1, evidence=self.ev)
        self.k.add_ordinal(ojo, 1, group_a, 'actor', evidence=self.ev)
        origin = self.k.solve(QueryPlan(('?place',), (
            ('path', trip.identity, self.kite, '?place', 'origin', '?index'),
        )))
        destination = self.k.solve(QueryPlan(('?place',), (
            ('path', trip.identity, self.kite, '?place', 'destination', '?index'),
        )))
        self.assertEqual((origin[0].value, destination[0].value),
                         (self.crate, shed))

        restored = BeliefKernel.load(json.loads(json.dumps(self.k.export())))
        self.assertEqual(restored.paths, self.k.paths)
        self.assertEqual(restored.ordinals, self.k.ordinals)

    def test_collective_participant_and_path_qualifier_preserve_identity(self):
        ojo = self.k.new_entity('Ojo', ('person',), self.ev)
        group = self.k.new_collection((self.aya, ojo), evidence=self.ev)
        trip = self.k.add_event('carry', {'actor': group, 'item': self.kite},
                                identity='shared-trip', evidence=self.ev)
        hall = self.k.new_entity('hall', ('place',), self.ev)
        self.k.add_path_step('frame:' + trip.identity, self.kite, hall,
                             'waypoint', 1, qualifier='through', evidence=self.ev)
        collective = self.k.solve(QueryPlan(('?event',), (
            ('event', '?event', 'carry'),
            ('participant', '?event', 'actor', group),
        )))
        waypoint = self.k.solve(QueryPlan(('?place',), (
            ('path', trip.identity, self.kite, '?place', 'waypoint', '?index'),
            ('path_qualifier', trip.identity, self.kite, '?place',
             'waypoint', '?index', 'through'),
        )))
        self.assertEqual(collective[0].value, trip.identity)
        self.assertEqual(waypoint[0].value, hall)

    def test_recursive_content_edges_join_frame_to_frame(self):
        belief = self.k.add_event('believe', {'actor': self.aya}, identity='belief',
                                  evidence=self.ev)
        desire = self.k.add_event(
            'want', {'actor': self.aya}, identity='desire', phase='hypothetical',
            epistemic=Epistemic.COUNTERFACTUAL, evidence=self.ev,
            parent='frame:belief')
        painting = self.k.add_event(
            'paint', {'actor': self.aya, 'item': self.kite}, identity='painting',
            phase='intended', epistemic=Epistemic.COUNTERFACTUAL,
            evidence=self.ev, parent='frame:desire')
        self.k.add_content(belief.identity, desire.identity, owner=self.aya,
                           mode='believe', factuality='scoped',
                           world='frame:belief', evidence=self.ev)
        self.k.add_content(desire.identity, painting.identity, owner=self.aya,
                           mode='want', factuality='nonactual',
                           world='frame:desire', evidence=self.ev)
        rows = self.k.solve(QueryPlan(('?item',), (
            ('phase', '?belief', '?belief_phase'),
            ('frame', '?belief', 'believe'),
            ('content_frame', '?belief', '?desire'),
            ('phase', '?desire', '?desire_phase'),
            ('frame', '?desire', 'want'),
            ('content_frame', '?desire', '?painting'),
            ('phase', '?painting', '?painting_phase'),
            ('frame', '?painting', 'paint'),
            ('frame_role', '?painting', 'item', '?item'),
        )))
        self.assertEqual(rows[0].value, self.kite)
        self.assertFalse(self.k.solve(QueryPlan(('?event',), (
            ('event', '?event', 'paint'),
        ))))


class OrdinaryProseComposition(TestCase):
    def assert_answer(self, reader, question, value, status='supported'):
        decision = reader.decide(question)
        self.assertEqual((decision.status, decision.value), (status, value), question)
        self.assertTrue(reader.verify(question, decision), question)

    def test_intended_entity_remains_referable_but_action_stays_scoped(self):
        reader = Sapiens(learning=False).read(
            'Nora wanted to paint a kite. Nora began painting it.',
            source='content-story',
        )
        self.assert_answer(reader, 'What did Nora want to paint?', 'kite')
        self.assert_answer(reader, 'What did Nora begin painting?', 'kite')
        wanted = next(link for link in reader.nucleus.content_links
                      if link.mode == 'want')
        begun = next(link for link in reader.nucleus.content_links
                     if link.mode == 'begin')
        self.assertEqual((wanted.factuality, begun.factuality),
                         ('nonactual', 'actual'))
        reader.retract('content-story')
        self.assertFalse(reader.nucleus.content_links)
        self.assertFalse(reader.nucleus.aspects)

    def test_perspective_truth_is_scoped_from_actual_world(self):
        reader = Sapiens(learning=False).read(
            'Lena thought the shell was in the cup. The shell was in the box.',
            source='perspective-story',
        )
        self.assert_answer(reader, 'Where did Lena think the shell was?', 'cup')
        self.assert_answer(reader, 'Did Lena think the shell was in the cup?', True)
        self.assert_answer(reader, 'Did Lena think the shell was in the box?', False,
                           status='contradicted')
        self.assert_answer(reader, 'Where was the shell really?', 'box')

    def test_ordinals_group_questions_paths_and_container_quantity(self):
        ordinal = Sapiens(learning=False).read(
            'Three children lined up. Tomi was first, Bisi was second, and '
            'Femi was third. The third child carried a bowl.', source='ordinal-story')
        self.assert_answer(ordinal, 'Who was second?', 'Bisi')
        self.assert_answer(ordinal, 'Who carried a bowl?', 'Femi')

        group = Sapiens(learning=False).read(
            'Tola and Kunle saw a goat by the fence.', source='group-story')
        self.assert_answer(group, 'What did Tola and Kunle see?', 'goat')

        path = Sapiens(learning=False).read(
            'Kola moved the parcel from the bench to the shed.', source='path-story')
        self.assert_answer(path, 'Where did Kola move the parcel from?', 'bench')
        self.assert_answer(path, 'Where did Kola move the parcel to?', 'shed')

        stock = Sapiens(learning=False).read(
            'Mira had eight pears in a crate. She gave three pears to Ojo. '
            'Her daughter added two pears to the crate.', source='stock-story')
        self.assert_answer(stock, 'How many pears are in the crate now?', 7)

    def test_nested_content_is_recursive_queryable_and_nonactual(self):
        reader = Sapiens(learning=False).read(
            'Nneka believed that Ivo wanted to carry a drum to the hall. '
            'Ivo began carrying it.', source='nested-content-story')
        self.assert_answer(reader,
                           'Who believed that Ivo wanted to carry a drum?', 'Nneka')
        self.assert_answer(reader, 'What did Ivo want to carry?', 'drum')
        self.assert_answer(reader,
                           'Where did Ivo want to carry the drum to?', 'hall')
        self.assert_answer(reader, 'What did Ivo begin carrying?', 'drum')
        links={(x.mode, reader.current.display(x.owner))
               for x in reader.nucleus.content_links}
        self.assertTrue({('believe', 'Nneka'), ('want', 'Ivo'),
                         ('begin', 'Ivo')} <= links)

    def test_serial_group_uses_same_identity_in_assertion_and_question(self):
        reader = Sapiens(learning=False).read(
            'Ade, Boma, and Cyri saw a goat near the wall. They rested under a tree.',
            source='serial-group-story')
        self.assertEqual(len(reader.nucleus.collections), 1)
        group = next(iter(reader.nucleus.collections.values()))
        self.assertEqual({reader.current.display(x) for x, _ in group.members},
                         {'Ade', 'Boma', 'Cyri'})
        self.assert_answer(reader, 'What did Ade, Boma, and Cyri see?', 'goat')
        self.assert_answer(reader, 'Where did they rest?', 'under tree')

    def test_container_inventory_survives_transfer_and_later_actor(self):
        reader = Sapiens(learning=False).read(
            'A basket held eleven pears. Lami removed three pears from the basket '
            'and gave the basket to Tayo. Tayo added four pears to it.',
            source='holder-stock-story')
        self.assert_answer(reader,
                           'How many pears were in the basket at the end?', 12)
        ledger = next(iter(reader.nucleus.inventories))
        holder = reader.current.resolve('Tayo', False)[0]
        self.assertEqual(reader.nucleus.state('custody', ledger)[0][0], holder)

    def test_ordinal_event_and_fronted_cause_use_native_edges(self):
        ordinal = Sapiens(learning=False).read(
            'Ola was first, Kemi was second, and Yaro was third. '
            'The third child opened a box.', source='ordinal-event-story')
        self.assert_answer(ordinal, 'What did the third child open?', 'box')

        causal = Sapiens(learning=False).read(
            'Because smoke filled the room, the alarm rang.',
            source='fronted-cause-story')
        self.assert_answer(causal, 'Why did the alarm ring?',
                           'smoke filled room')

    def test_aspect_continuation_conditions_on_the_prior_event(self):
        reader = Sapiens(learning=False).read(
            'Amina wanted to paint a flag. Amina began painting it in the studio. '
            'Later, she put the flag inside a cabinet.', source='aspect-continuity-story')
        self.assert_answer(reader, 'What did Amina begin painting?', 'flag')
        child = next(c for c in reader.current.claims
                     if c.op == 'paint' and c.phase == 'ongoing')
        intended = next(c for c in reader.current.claims
                        if c.op == 'paint' and c.phase == 'intended')
        self.assertEqual(reader.nucleus.identity_domains[child.uid]['item'],
                         reader.nucleus.identity_domains[intended.uid]['item'])

    def test_group_path_keeps_origin_waypoint_and_destination_material(self):
        reader = Sapiens(learning=False).read(
            'Ravi and Sade carried a drum from the porch through the corridor '
            'to the stage.', source='group-path-story')
        questions=(
            ('Where did Ravi and Sade carry the drum from?', 'porch', 'origin'),
            ('Where did they carry the drum through?', 'corridor', 'waypoint'),
            ('Where did they carry the drum to?', 'stage', 'destination'),
        )
        for question,value,stage in questions:
            self.assert_answer(reader, question, value)
            decision=reader.decide(question)
            self.assertTrue(any(term[0]=='path' and term[4]==stage
                                for branch in decision.program for term in branch))
            if stage=='waypoint':
                self.assertTrue(any(term[0]=='path_qualifier'
                                    for branch in decision.program for term in branch))

    def test_subordinate_group_perspective_retains_all_members(self):
        reader = Sapiens(learning=False).read(
            'A rabbit waited by the gate. Neri believed it wanted water, while '
            'Pako and Sumi believed it wanted grass.', source='group-belief-story')
        self.assert_answer(reader,
                           'What did Pako and Sumi believe the rabbit wanted?',
                           'grass')
        group=next(row for row in reader.nucleus.collections.values()
                   if {reader.current.display(x) for x,_ in row.members} ==
                      {'Pako','Sumi'})
        believer=next(c for c in reader.current.claims
                      if c.op=='believe' and dict(c.roles).get('actor')==group.identity)
        self.assertIn(believer.uid, {link.parent.removeprefix('frame:')
                                    for link in reader.nucleus.content_links})

    def test_resultative_assertion_and_question_share_roles(self):
        reader = Sapiens(learning=False).read(
            'Because juice spilled on the napkin, the napkin became wet.',
            source='resultative-story')
        self.assert_answer(reader, 'What became wet?', 'napkin')
        self.assert_answer(reader, 'Why did the napkin become wet?',
                           'juice spilled on the napkin')
        event=next(c for c in reader.current.claims if c.op=='become')
        roles=dict(event.roles)
        self.assertEqual((reader.current.display(roles['actor']),
                          reader.current.display(roles['attribute'])),
                         ('napkin','wet'))

    def test_resultative_transition_does_not_capture_static_copula(self):
        reader = Sapiens(learning=False).read(
            'There was a green dog named Piko. The dog was calm.',
            source='static-state-story')
        self.assert_answer(reader, "What is the green dog's name?", 'Piko')
        self.assert_answer(reader, 'What color was Piko?', 'green')
        self.assertFalse(any(c.op=='become' for c in reader.current.claims))

    def test_productive_content_joins_instead_of_replacing_matrix_event(self):
        reader = Sapiens(learning=False).read(
            'Lio shut the window because he wanted to stop the rain.',
            source='joined-content-story')
        self.assert_answer(reader, 'What did Lio shut?', 'window')
        self.assert_answer(reader, 'What did Lio want to stop?', 'rain')
        self.assert_answer(reader, 'Why did Lio shut the window?',
                           'he wanted to stop the rain')
        events={c.op:c.uid for c in reader.current.claims
                if c.op in ('shut','want') and c.confidence>.5}
        self.assertEqual(set(events), {'shut','want'})
        self.assertTrue(any(link.cause=='frame:'+events['want'] and
                            link.effect=='frame:'+events['shut']
                            for link in reader.nucleus.causes.values()))

    def test_wh_conditioning_preserves_polar_identity_uncertainty(self):
        reader = Sapiens(learning=False).read(
            'Either Ada or John hit the ball.', source='alternative-actor-story')
        decision=reader.decide('Did Ada hit the ball?')
        self.assertEqual((decision.status,decision.value), ('hypothesis',True))
        self.assertEqual(decision.alternatives, (True,False))
        self.assertEqual(dict(decision.probabilities),
                         {'Either John Or Ada hit ball':.5})

    def test_serial_group_question_recovers_predicate_after_all_names(self):
        reader = Sapiens(learning=False).read(
            'Rina, Vero, and Zaki watched a rabbit beside the hedge.',
            source='serial-question-story')
        self.assert_answer(reader,
                           'What did Rina, Vero, and Zaki watch?', 'rabbit')

    def test_partial_inverse_rivals_survive_outside_the_proof_certificate(self):
        reader = Sapiens(learning=False).read(
            'Ravi and Sade carried a drum from the porch through the corridor '
            'to the stage.', source='open-inverse-story')
        decision = reader.decide('Where did they carry the drum through?')
        self.assertEqual((decision.status, decision.value),
                         ('supported', 'corridor'))
        # The old inverse approximation (destination/to) remains observable
        # with partial mass; it is not selected by a compiler mode switch.
        attempts = tuple(a.terms for a in decision.reasoning.attempts)
        self.assertTrue(any(any(t[:3] == ('role', '?event', 'to')
                                 for t in terms) for terms in attempts))
        self.assertIn('stage', dict(decision.probabilities))
        # Only the complete waypoint+qualifier graph is proof-certified.
        self.assertTrue(all(any(t[0] == 'path_qualifier' for t in terms)
                            for terms in decision.program))
        self.assertTrue(reader.verify('Where did they carry the drum through?',
                                      decision))

    def test_false_polar_keeps_parse_completion_separate_from_truth(self):
        reader = Sapiens(learning=False).read(
            'Lena thought the shell was in the cup. The shell was in the box.',
            source='false-content-story')
        decision = reader.decide('Did Lena think the shell was in the box?')
        self.assertEqual((decision.status, decision.value),
                         ('contradicted', False))
        self.assertGreater(decision.coverage, .8)
        self.assertEqual(decision.reasoning.distribution.leader.value, False)
        self.assertTrue(any(any(t[0] == 'content' for t in terms)
                            for terms in decision.program))
        self.assertTrue(reader.verify('Did Lena think the shell was in the box?',
                                      decision))

    def test_unknown_from_one_route_cannot_demote_complete_affordance(self):
        reader = Sapiens(learning=False).read(
            'A glim was a small brush for dusting shelves. '
            'Rhea dusted shelves with the glim.', source='affordance-story')
        question='What could Vero use to dust shelves?'
        from cemm_sapiens.questions import Compiler
        compiler=Compiler(reader.current)
        tuple(compiler.compile(question))
        self.assertIn('vero',compiler.unknown)
        decision=reader.decide(question)
        self.assertEqual((decision.status,decision.value),
                         ('supported','glim'))
        self.assertTrue(reader.verify(question,decision))

    def test_incomplete_relation_remains_live_without_answer_commitment(self):
        reader=Sapiens(learning=False).read(
            'Toma walked under the cedar.',source='partial-relation-story')
        decision=reader.decide('What did Toma walk behind?')
        self.assertEqual((decision.status,decision.value),('unresolved',None))
        self.assertIn('cedar',str(decision.estimate))
        self.assertGreater(decision.confidence,0.)
        self.assertLess(decision.coverage,1.)
        self.assertFalse(reader.verify('What did Toma walk behind?',decision))

    def test_temporal_false_state_uses_same_executable_witness_channel(self):
        reader=Sapiens(learning=False).read(
            'Femi wanted the bell from a high cupboard. '
            'He carried a crate beside the cupboard. '
            'He stood on the crate and took the bell.',
            source='temporal-negative-story')
        question='Did Femi already have the bell when he first wanted it?'
        decision=reader.decide(question)
        self.assertEqual((decision.status,decision.value),
                         ('contradicted',False))
        self.assertTrue(reader.verify(question,decision))

