"""Atomic gates for evidence-driven inverse semantic reconstruction.

These tests vary names, predicates, values, attachment depth and question
direction.  They are capability controls, not copies of an evaluation story.
"""
import unittest

from cemm_sapiens import Sapiens


class SemanticEvidenceReconstructionTests(unittest.TestCase):
    def assert_answer(self, reader, question, expected):
        decision = reader.decide(question)
        self.assertEqual(decision.value, expected, (question, decision))
        self.assertTrue(reader.verify(question, decision), (question, decision))

    def test_cardinal_restriction_joins_scalar_not_number_spelling(self):
        reader = Sapiens(learning=False).read(
            'A crate held nine pears. Luma removed two pears. '
            'Kito added three pears to the crate.', source='scalar-control')
        self.assert_answer(reader, 'Who added three pears to the crate?', 'Kito')
        contrast = reader.decide('Who added four pears to the crate?')
        self.assertIsNone(contrast.value, contrast)

    def test_each_qualified_path_step_survives_one_route(self):
        reader = Sapiens(learning=False).read(
            'Ari carried a parcel from the dock across the plaza through '
            'a stone gate to the office.', source='path-control')
        self.assert_answer(reader, 'Where did Ari carry the parcel from?', 'dock')
        self.assert_answer(reader, 'Where did Ari carry the parcel across?', 'plaza')
        self.assert_answer(reader, 'Where did Ari carry the parcel through?', 'stone gate')
        self.assert_answer(reader, 'Where did Ari carry the parcel to?', 'office')

    def test_nominal_complement_is_returned_with_its_head(self):
        reader = Sapiens(learning=False).read(
            'The puppy walked to a jar of milk.', source='nominal-control')
        self.assert_answer(reader, 'Where did the puppy walk?', 'jar of milk')

    def test_nominal_dependent_reuses_the_forward_occurrence_port(self):
        reader = Sapiens(learning=False).read(
            'Mina carried a jar of milk. Ojo carried a jar of honey.',
            source='nominal-schema-control')
        self.assert_answer(reader, 'Who carried a jar of milk?', 'Mina')
        self.assert_answer(reader, 'Who carried a jar of honey?', 'Ojo')

    def test_initial_boundary_selects_pre_transition_location(self):
        reader = Sapiens(learning=False).read(
            'A fox rested beside the tree. Later it walked to the cave.',
            source='initial-control')
        self.assert_answer(reader, 'Where was the fox at first?', 'beside tree')
        self.assert_answer(reader, 'Where was the fox later?', 'cave')

    def test_cause_inverse_returns_the_source_occurrence(self):
        reader = Sapiens(learning=False).read(
            'Because black ink spilled on the paper, the paper became black.',
            source='cause-control')
        self.assert_answer(
            reader, 'Why did the paper become black?',
            'black ink spilled on the paper')

    def test_lexically_ambiguous_result_cannot_cause_itself(self):
        reader = Sapiens(learning=False).read(
            'Because green paint spilled on the cloth, the cloth became green.',
            source='irreflexive-cause-control')
        self.assertFalse(any(edge.cause == edge.effect
                             for edge in reader.nucleus.causes.values()))
        self.assert_answer(
            reader, 'Why did the cloth become green?',
            'green paint spilled on the cloth')

    def test_after_clause_selects_the_result_of_that_occurrence(self):
        reader = Sapiens(learning=False).read(
            'Mira rinsed the shirt, so it became clean. She folded it later.',
            source='result-boundary-control')
        self.assert_answer(
            reader, 'What did the shirt become after she rinsed it?', 'clean')
        contrast = reader.decide(
            'What did the shirt become after Tobi rinsed it?')
        self.assertIsNone(contrast.value, contrast)

    def test_temporal_boundary_executes_positive_and_inverse_state(self):
        reader = Sapiens(learning=False).read(
            'The cup was dirty. Nia washed the cup. The cup became clean.',
            source='temporal-state-control')
        clean = reader.decide('Was the cup clean after Nia washed it?')
        dirty = reader.decide('Was the cup dirty after Nia washed it?')
        before = reader.decide('Was the cup dirty before Nia washed it?')
        self.assertEqual((clean.status, clean.value), ('supported', True), clean)
        self.assertEqual((dirty.status, dirty.value), ('contradicted', False), dirty)
        self.assertEqual((before.status, before.value), ('supported', True), before)
        for question, decision in (
                ('Was the cup clean after Nia washed it?', clean),
                ('Was the cup dirty after Nia washed it?', dirty),
                ('Was the cup dirty before Nia washed it?', before)):
            self.assertTrue(reader.verify(question, decision), decision)

    def test_explicit_negative_state_executes_as_false(self):
        reader = Sapiens(learning=False).read(
            'The cup was heavy, but it was not cracked.',
            source='negative-control')
        decision = reader.decide('Was the cup cracked?')
        self.assertEqual((decision.status, decision.value), ('contradicted', False), decision)
        self.assertTrue(reader.verify('Was the cup cracked?', decision))

    def test_answer_does_not_import_a_queried_or_later_attribute(self):
        reader = Sapiens(learning=False).read(
            'Blue dye spilled on the towel, so the towel became blue. '
            'Neri washed the towel.', source='description-control')
        self.assert_answer(reader, 'What became blue?', 'towel')
        self.assert_answer(reader, 'What did Neri wash?', 'towel')

    def test_collective_answer_realizes_member_names(self):
        reader = Sapiens(learning=False).read(
            'Ayo, Bisi, and Chidi carried the drum to the stage.',
            source='group-control')
        self.assert_answer(
            reader, 'Who carried the drum?', 'Ayo, Bisi, and Chidi')

    def test_coordinated_ordinals_select_exact_members_of_one_sequence(self):
        reader = Sapiens(learning=False).read(
            'Ari was first, Bode was second, and Cora was third.',
            source='coordinated-ordinal-control')
        self.assert_answer(
            reader, 'Who were first and third?', 'Ari and Cora')
        self.assert_answer(
            reader, 'Who were second and third?', 'Bode and Cora')
        decision=reader.decide('Who were first and fourth?')
        self.assertIsNone(decision.value, decision)

    def test_locative_pronoun_reuses_the_matching_inventory_host(self):
        reader = Sapiens(learning=False).read(
            'A hamper contained seven towels. Nosa removed two towels from it. '
            'Ife added one towel to the hamper.', source='inventory-host-control')
        self.assert_answer(
            reader, 'How many towels were in the hamper at first?', 7)
        self.assert_answer(
            reader, 'Who removed two towels from the hamper?', 'Nosa')
        self.assert_answer(
            reader, 'How many towels were in the hamper at the end?', 6)

    def test_contrast_keeps_negation_inside_its_finite_clause(self):
        reader = Sapiens(learning=False).read(
            'The bowl was wooden, but it was not empty.',
            source='clause-polarity-control')
        material = reader.decide('Was the bowl wooden?')
        empty = reader.decide('Was the bowl empty?')
        self.assertEqual((material.status, material.value),
                         ('supported', True), material)
        self.assertEqual((empty.status, empty.value),
                         ('contradicted', False), empty)
        self.assertTrue(reader.verify('Was the bowl wooden?', material))
        self.assertTrue(reader.verify('Was the bowl empty?', empty))

    def test_clause_level_endpoint_does_not_enter_a_possessive_nominal(self):
        reader = Sapiens(learning=False).read(
            'Lina carried a basket. Later she placed her basket beside the gate.',
            source='possessive-endpoint-control')
        self.assert_answer(
            reader, "Where was Lina's basket at the end?", 'beside gate')

    def test_result_subject_reenters_the_causal_patient_not_an_older_topic(self):
        reader = Sapiens(learning=False).read(
            'A cart stood by the shed. Tola loosened the knot, so it became slack.',
            source='causal-participant-control')
        self.assert_answer(
            reader, 'What did the knot become after Tola loosened it?', 'slack')
        event = next(c for c in reader.current.claims if c.op == 'become')
        self.assertEqual(reader.current.display(dict(event.roles)['actor']), 'knot')

    def test_unseen_inflection_uses_one_forward_and_inverse_event_address(self):
        reader = Sapiens(learning=False).read(
            'Mira began daxing the clay.', source='lexical-address-control')
        self.assert_answer(
            reader, 'Who began daxing the clay?', 'Mira')
        self.assert_answer(
            reader, 'What did Mira begin daxing?', 'clay')
        child = next(c for c in reader.current.claims if c.op == 'dax')
        self.assertEqual(child.phase, 'ongoing')
        self.assertLess(child.confidence, 1.0)

    def test_acquired_effect_schema_is_queryable_as_well_as_executable(self):
        reader = Sapiens().read(
            'Tara daxed a shell to Kene. After that Kene had the shell and '
            'Tara did not. Fola daxed a bead to Nuru. After that Nuru had the '
            'bead and Fola did not. Today Esi daxed a key to Pako.',
            source='schema-inverse-control')
        self.assert_answer(
            reader,
            'What happens when someone daxes a thing to another person?',
            'other person has it')
        self.assert_answer(
            reader, 'Who had the key after Esi daxed it?', 'Pako')

    def test_unique_actor_patient_is_a_decisive_discourse_constraint(self):
        reader = Sapiens(learning=False).read(
            'Nia was a girl. Tobe was a boy. Nia carried a basket. Tobe '
            'carried a drum. She gave it to him. '
            'Then he placed it near the gate.', source='centering-control')
        decision=reader.decide('What did Nia give to Tobe?')
        self.assertEqual((decision.status,decision.value),
                         ('supported','basket'),decision)
        self.assertTrue(reader.verify('What did Nia give to Tobe?',decision))

    def test_answer_realizes_discriminating_nominal_modifier(self):
        reader = Sapiens(learning=False).read(
            'Lara put a red cup in the short box. Kemi put a blue cup in the '
            'tall box.', source='nominal-realization-control')
        self.assert_answer(
            reader, 'What did Kemi put in the tall box?', 'blue cup')

    def test_unknown_motion_predicate_projects_every_qualified_path_stage(self):
        reader = Sapiens(learning=False).read(
            'Jori hauled a chest from the porch across the yard through the '
            'arch over the bridge to the barn.', source='open-path-control')
        for question, expected in (
                ('Where did Jori haul the chest from?', 'porch'),
                ('Where did Jori haul the chest across?', 'yard'),
                ('Where did Jori haul the chest through?', 'arch'),
                ('Where did Jori haul the chest over?', 'over bridge'),
                ('Where did Jori haul the chest to?', 'barn')):
            self.assert_answer(reader, question, expected)
        self.assertIsNone(
            reader.decide('Where did Jori haul the chest under?').value)

    def test_unknown_nominal_compound_is_one_lossless_constituent(self):
        reader = Sapiens(learning=False).read(
            'The object was a brass compass.', source='nominal-compound-control')
        self.assert_answer(reader, 'What was the object?', 'brass compass')
        record = reader.account()['records']['r1']
        self.assertTrue(record['accounted'] and record['intact'])
        self.assertFalse(any('brass and compass' in reader.current.display(value)
                             for claim in reader.current.claims
                             for _, value in claim.roles))

    def test_nominal_relational_complement_inverts_its_source_port(self):
        reader = Sapiens(learning=False).read(
            'The parcel was a gift for Nia. The puppy walked to a jar of milk.',
            source='nominal-inverse-control')
        self.assert_answer(reader, 'Who was the gift for?', 'Nia')
        self.assert_answer(reader, 'What was the jar of?', 'milk')
        self.assert_answer(reader, 'Where did the puppy walk?', 'jar of milk')

    def test_first_placement_opens_then_updates_one_container_inventory(self):
        reader = Sapiens(learning=False).read(
            'Pela put five beads in a cup. Later she removed two beads from '
            'the cup.', source='initial-inventory-control')
        self.assert_answer(
            reader, 'How many beads were in the cup at first?', 5)
        self.assert_answer(
            reader, 'How many beads were in the cup at the end?', 3)

    def test_result_chain_supplies_independent_reference_evidence(self):
        reader = Sapiens(learning=False).read(
            'A cart stood near a shed. Sena crimped a strip, so it became '
            'wavy. Later she pinned it to a board.',
            source='result-reference-control')
        self.assert_answer(reader, 'What became wavy?', 'strip')
        self.assert_answer(
            reader, 'Why did the strip become wavy?', 'Sena crimped strip')
        self.assert_answer(reader, 'What did Sena pin?', 'strip')
        constraints = reader.current.reference_constraints['r3.0', 'item']
        self.assertTrue(any(row[0] == 'result_patient_chain'
                            for row in constraints))

    def test_copied_stem_morphology_reenters_one_aspect_content_frame(self):
        reader = Sapiens(learning=False).read(
            'Ivo began rubbing the brass plate in a tray.',
            source='copied-stem-control')
        self.assert_answer(
            reader, 'Who began rubbing the brass plate?', 'Ivo')
        self.assert_answer(
            reader, 'What did Ivo begin rubbing?', 'brass plate')
        children = [claim for claim in reader.current.claims
                    if claim.op == 'rub' and claim.phase == 'ongoing']
        self.assertTrue(children, reader.current.claims)

    def test_endpoint_event_opens_the_result_port_across_an_until_boundary(self):
        reader = Sapiens(learning=False).read(
            'Lio warmed the dough until the dough became soft.',
            source='endpoint-result-control')
        self.assert_answer(
            reader, 'What did the dough become after Lio warmed it?', 'soft')
        self.assertTrue(any(edge.relation == 'ends'
                            for edge in reader.nucleus.temporal))

    def test_secondary_result_host_excludes_its_structural_child_as_a_cause(self):
        reader = Sapiens(learning=False).read(
            'Because a cord pulled the hatch, the hatch swung open.',
            source='secondary-result-control')
        self.assert_answer(
            reader, 'Why did the hatch swing open?', 'cord pulled hatch')
        self.assert_answer(
            reader, 'What happened to the hatch after the cord pulled it?',
            'open')

    def test_shared_head_ordinal_group_executes_one_destination_path(self):
        reader = Sapiens(learning=False).read(
            'Eka was first, Femi was second, Gora was third, Hali was fourth, '
            'and Imani was fifth. The third and fifth children carried flags '
            'to the yard.', source='shared-ordinal-path-control')
        self.assert_answer(
            reader,
            'Where did the third and fifth children carry the flags?',
            'yard')
        item = reader.current.resolve('flags', False)[0]
        self.assertFalse(any(row.subject == item
                             for row in reader.nucleus.ordinals))

    def test_batch_quantity_survives_owner_container_and_return_transitions(self):
        reader = Sapiens(learning=False).read(
            'A sack held ten beans. Zena gave four beans from the sack to '
            'Rafi. Rafi put one of them in a tin and returned the other three '
            'to Zena.', source='batch-continuity-control')
        self.assert_answer(reader, 'How many beans remained with Rafi?', 1)
        self.assert_answer(reader, 'How many beans were in the tin?', 1)
        self.assert_answer(reader, 'How many beans were in the sack?', 6)

    def test_perspective_location_realizes_its_nominal_modifier(self):
        reader = Sapiens(learning=False).read(
            'Ravi believed the coin was under the red cushion.',
            source='perspective-nominal-control')
        self.assert_answer(
            reader, 'Where did Ravi believe the coin was?', 'red cushion')

    def test_temporal_adjacency_becomes_causal_only_with_executable_relation(self):
        reader = Sapiens(learning=False).read(
            'Neri stood on the platform. When the platform tilted, Neri '
            'jumped off.', source='relational-cause-control')
        self.assert_answer(
            reader, 'Why did Neri jump off?', 'platform tilted')
        jump = next(claim for claim in reader.current.claims
                    if claim.op == 'jump')
        self.assertEqual(
            reader.current.display(dict(jump.roles)['particle']), 'off')

        unrelated = Sapiens(learning=False).read(
            'Neri stood on the platform. When the whistle blew, Neri '
            'jumped off.', source='temporal-only-control')
        self.assertIsNone(
            unrelated.decide('Why did Neri jump off?').value)

        nondirectional = Sapiens(learning=False).read(
            'Neri stood on the platform. When the platform tilted, Neri '
            'laughed.', source='relation-only-control')
        self.assertIsNone(
            nondirectional.decide('Why did Neri laugh?').value)

    def test_causative_host_opens_the_embedded_events_incoming_edge(self):
        reader = Sapiens(learning=False).read(
            'Tavi stood on the deck. When the deck shifted, Tavi stepped '
            'back.', source='causative-host-control')
        self.assert_answer(
            reader, 'What made Tavi step back?', 'deck shifted')
        self.assertIsNone(
            reader.decide('What made Tavi step forward?').value)

    def test_perspective_location_reconstructs_a_different_native_modifier(self):
        reader = Sapiens(learning=False).read(
            'Sola believed the key was inside the bronze locker. The key was '
            'actually beneath the mat.', source='perspective-modifier-control')
        self.assert_answer(
            reader, 'Where did Sola believe the key was?', 'bronze locker')
        self.assert_answer(reader, 'Where was the key actually?', 'mat')
        self.assertTrue(any(
            state.relation=='location' and
            reader.current.display(state.qualifier)=='beneath'
            for state in reader.nucleus.states))

    def test_terminal_polyseme_is_a_path_head_not_a_dropped_attribute(self):
        reader = Sapiens(learning=False).read(
            'Niko hauled a trunk from the depot across the square through a '
            'stone tunnel over a footbridge to the lodge.',
            source='polyseme-path-control')
        self.assert_answer(
            reader, 'Where did Niko haul the trunk across?', 'square')
        self.assert_answer(
            reader, 'Where did Niko haul the trunk through?', 'stone tunnel')
        self.assertEqual(
            [(step.stage,reader.current.display(step.place),step.qualifier)
             for step in reader.nucleus.paths],
            [('origin','depot',''),('waypoint','square','across'),
             ('waypoint','stone tunnel','through'),
             ('waypoint','footbridge','over'),('destination','lodge','')])

    def test_definite_class_description_reenters_its_unique_bearer(self):
        reader = Sapiens(learning=False).read(
            'A compass was a prize for Nia. A medal was a keepsake for Omi. '
            'Kalu placed the prize on the shelf.',
            source='description-bearer-control')
        self.assert_answer(reader, 'Who was the prize for?', 'Nia')
        self.assert_answer(reader, 'Where was the prize at the end?', 'shelf')
        placed=next(claim for claim in reader.current.claims
                    if claim.op=='place')
        prize=next(claim for claim in reader.current.claims
                   if claim.op=='state' and
                   reader.current.display(dict(claim.roles).get('value'))=='prize')
        self.assertEqual(dict(placed.roles)['item'],dict(prize.roles)['actor'])

    def test_aspect_boundary_retains_its_temporal_nominal(self):
        reader = Sapiens(learning=False).read(
            'Mira began painting the fence after breakfast.',
            source='aspect-time-control')
        self.assert_answer(
            reader, 'When did Mira begin painting the fence?',
            'after breakfast')
        parent = next(claim for claim in reader.current.claims
                      if claim.op == 'begin' and claim.confidence > .9)
        self.assertEqual(
            reader.current.display(dict(parent.roles)['after']), 'breakfast')

    def test_recursive_path_realizes_its_own_modifier(self):
        reader = Sapiens(learning=False).read(
            'Bisi hauled a parcel from the quay across the plaza through a '
            'brick arch over a metal footbridge to the store.',
            source='recursive-path-modifier-control')
        self.assert_answer(
            reader, 'Where did Bisi haul the parcel over?',
            'over metal footbridge')

    def test_coordinated_ranks_remain_one_executable_group_path(self):
        reader = Sapiens(learning=False).read(
            'Aru was first, Bena was second, Cosi was third, and Dami was '
            'fourth. The second and fourth pupils carried ropes to the gym.',
            source='coordinated-rank-control')
        ranks = reader.decide('Which pupils were second and fourth?')
        self.assertEqual((ranks.status, set(ranks.value.split(' and '))),
                         ('supported', {'Bena', 'Dami'}), ranks)
        self.assertTrue(reader.verify(
            'Which pupils were second and fourth?', ranks))
        self.assert_answer(
            reader,
            'Where did the second and fourth pupils carry the ropes?',
            'gym')

    def test_coordinated_aspect_inherits_actor_and_lexical_anchor(self):
        reader = Sapiens(learning=False).read(
            'Nia measured the cloth. Nia stopped measuring and began sizing '
            'it.', source='coordinated-aspect-control')
        self.assert_answer(
            reader, 'What did Nia begin sizing?', 'cloth')
        child = next(claim for claim in reader.current.claims
                     if claim.op == 'size' and claim.phase == 'ongoing')
        self.assertGreater(child.confidence, 0.)
        self.assertEqual(
            reader.current.display(dict(child.roles)['actor']), 'Nia')

    def test_unique_typed_property_executes_an_unseen_dimension_label(self):
        reader = Sapiens(learning=False).read(
            'Pia placed the coin in a large crate.',
            source='property-dimension-control')
        self.assert_answer(reader, 'What size was the crate?', 'large')

        ambiguous = Sapiens(learning=False).read(
            'Pia placed the coin in a red round crate.',
            source='property-dimension-ambiguity-control')
        self.assertIsNone(
            ambiguous.decide('What size was the crate?').value)

    def test_definite_head_resumes_one_source_owned_compound(self):
        reader = Sapiens(learning=False).read(
            'Mara carried a clay block. Later she placed the block beside the door.',
            source='definite-compound-control')
        self.assert_answer(reader, 'Who carried the clay block?', 'Mara')
        self.assert_answer(reader, 'Where was the block at the end?', 'beside door')
        carried = next(claim for claim in reader.current.claims
                       if claim.op == 'carry')
        placed = next(claim for claim in reader.current.claims
                      if claim.op == 'place')
        self.assertEqual(dict(carried.roles)['item'], dict(placed.roles)['item'])

    def test_ambiguous_definite_head_remains_a_binding_domain(self):
        reader = Sapiens(learning=False).read(
            'Mara carried a clay block. Nia carried a stone block. '
            'Tola placed the block on a shelf.',
            source='definite-compound-ambiguity-control')
        carried = {dict(claim.roles)['item'] for claim in reader.current.claims
                   if claim.op == 'carry'}
        placed = next(claim for claim in reader.current.claims
                      if claim.op == 'place')
        mention = dict(placed.roles)['item']
        self.assertEqual({identity for identity, _ in
                          reader.nucleus.binding_options(mention)}, carried)

    def test_aspect_boundary_recovers_unique_prior_event_patient(self):
        reader = Sapiens(learning=False).read(
            'Mara shaped a clay block. Mara stopped shaping and began '
            'smoothing it before dinner.', source='aspect-patient-control')
        self.assert_answer(reader, 'What did Mara stop shaping?', 'clay block')
        self.assert_answer(reader, 'What did Mara begin smoothing?', 'clay block')
        self.assert_answer(
            reader, 'When did Mara begin smoothing the block?', 'before dinner')

    def test_participial_nominals_remain_distinct_route_landmarks(self):
        reader = Sapiens(learning=False).read(
            'Bisi hauled a parcel from the quay through a painted arch over '
            'a sloping ramp to the depot.', source='participial-route-control')
        self.assert_answer(
            reader, 'Where did Bisi haul the parcel through?', 'painted arch')
        self.assert_answer(
            reader, 'Where did Bisi haul the parcel over?', 'over sloping ramp')

    def test_aspectual_reason_targets_host_with_surface_controller(self):
        reader = Sapiens(learning=False).read(
            'A stone struck a cup, so the cup became cracked. Because the cup '
            'became cracked, Ivo stopped filling the cup.',
            source='aspect-reason-controller-control')
        self.assert_answer(
            reader, 'Why did Ivo stop filling the cup?',
            'the cup became cracked')

    def test_aspect_patient_reenters_after_pronoun_controller_binding(self):
        reader = Sapiens(learning=False).read(
            'Neri folded a cotton cloth. At dinner, she stopped folding and '
            'began sewing it.', source='bound-aspect-patient-control')
        self.assert_answer(reader, 'What did Neri stop folding?', 'cloth')
        self.assert_answer(reader, 'What did Neri begin sewing?', 'cloth')

    def test_competing_aspect_patients_remain_unresolved(self):
        reader = Sapiens(learning=False).read(
            'Neri folded a cloth. Neri folded a towel. She stopped folding.',
            source='open-aspect-patient-control')
        decision=reader.decide('What did Neri stop folding?')
        self.assertIsNone(decision.value, decision)

    def test_fronted_boundary_is_shared_by_coordinated_aspect_frames(self):
        reader = Sapiens(learning=False).read(
            'Neri folded a cotton cloth. At dinner, she stopped folding and '
            'began sewing it.', source='fronted-aspect-time-control')
        self.assert_answer(
            reader, 'When did Neri stop folding the cloth?', 'dinner')
        self.assert_answer(
            reader, 'When did Neri begin sewing the cloth?', 'dinner')

    def test_time_like_nominal_modifier_is_not_a_fronted_boundary(self):
        reader = Sapiens(learning=False).read(
            'The breakfast cook began washing a cup.',
            source='nominal-time-contrast-control')
        host=next(claim for claim in reader.current.claims
                  if claim.op=='begin' and claim.confidence>.9)
        self.assertNotIn('time',dict(host.roles))
        decision=reader.decide(
            'When did the breakfast cook begin washing the cup?')
        self.assertIsNone(decision.value,decision)

    def test_cessation_continues_a_prior_onset_child_event(self):
        reader = Sapiens(learning=False).read(
            'Ivo began washing a cup after lunch. He stopped washing before '
            'dinner.', source='aspect-event-chain-control')
        self.assert_answer(reader, 'What did Ivo stop washing?', 'cup')
        self.assert_answer(
            reader, 'When did Ivo stop washing the cup?', 'before dinner')

    def test_competing_onset_children_do_not_force_later_cessation(self):
        reader = Sapiens(learning=False).read(
            'Ivo began washing a cup. Ivo began washing a plate. He stopped '
            'washing.', source='open-aspect-event-chain-control')
        decision=reader.decide('What did Ivo stop washing?')
        self.assertIsNone(decision.value,decision)


if __name__ == '__main__':
    unittest.main()
