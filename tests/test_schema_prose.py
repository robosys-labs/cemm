"""Ordinary-language integration gates for the native schema algebra."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from cemm_sapiens import Sapiens


class SchemaProse(TestCase):
    def test_attribute_and_cross_sentence_result_state(self):
        child = Sapiens(learning=False).read(
            'Dad rubbed wax on the drawer. The drawer became smooth.', source='story')
        drawer = child.current.names['drawer'][0]
        self.assertEqual(child.current.display(child.nucleus.state('attribute', drawer)[0][0]),
                         'smooth')
        decision=child.decide('What became smooth?')
        self.assertEqual((decision.status,decision.value),('supported','drawer'))

    def test_cause_keeps_ambiguous_subordinate_readings(self):
        child = Sapiens(learning=False).read(
            'The roof leaked because a tile was broken.', source='story')
        links = tuple(child.nucleus.causes.values())
        self.assertEqual(len(links), 2)
        self.assertAlmostEqual(sum(x.confidence for x in links), 1.)
        self.assertTrue(all(x.effect == 'frame:r1.0' for x in links))

    def test_intention_is_goal_not_completed_action(self):
        child = Sapiens(learning=False).read(
            'Ife wanted to make a card. She drew a star on paper.', source='story')
        self.assertEqual(len(child.nucleus.goals), 1)
        goal = next(iter(child.nucleus.goals.values()))
        self.assertEqual(child.current.display(goal.owner), 'Ife')
        make = next(x for x in child.nucleus.events if x.operator == 'make')
        self.assertEqual(make.epistemic.value, 'counterfactual')

    def test_group_event_retains_member_perspectives(self):
        child = Sapiens(learning=False).read(
            'Maya and her uncle got on a bus. They sat near the driver.', source='story')
        links = child.nucleus.perspectives
        self.assertEqual({child.current.display(x.member) for x in links}, {'Maya', 'uncle'})

    def test_motion_keeps_full_ordered_path(self):
        child = Sapiens(learning=False).read(
            'Leo walked from the bridge through a field to his house.', source='story')
        route = child.nucleus.route('frame:r1.0')
        self.assertEqual([(x.stage, child.current.display(x.place)) for x in route],
                         [('origin', 'bridge'), ('waypoint', 'field'),
                          ('destination', 'house')])

    def test_plural_identity_and_bare_destination_survive_into_query(self):
        child=Sapiens(learning=False).read(
            'Sam met Ayo near the gate. They returned home together.',source='story')
        decision=child.decide('Where did they return?')
        self.assertEqual((decision.status,decision.value),('supported','home'))
        event=next(x for x in child.nucleus.events if x.operator=='return')
        group=child.nucleus.binding_options(event.roles['actor'])[0][0]
        self.assertEqual({child.current.display(x) for x,_ in
                          child.nucleus.collections[group].members},{'Sam','Ayo'})

    def test_quantity_preserves_known_sender_and_open_recipient(self):
        child = Sapiens(learning=False).read(
            'Ada had five biscuits. She gave two biscuits to Ben.', source='story')
        ada, ben = (child.current.names[x][0] for x in ('ada', 'ben'))
        self.assertEqual(child.nucleus.quantity(ada, 'biscuit', unit='biscuit')[0][0].value, 3.)
        self.assertFalse(child.nucleus.quantity(ben, 'biscuit', unit='biscuit'))
        self.assertTrue(any(x.subject == ben and x.operator == 'add' and x.amount == 2.
                            for x in child.nucleus.numeric_transitions))

    def test_quantity_result_retains_identity_worlds_across_sentences(self):
        child=Sapiens(learning=False).read(
            'Neve had seven shells. She gave three shells to Luca. '
            'Later she found two more shells.',source='story')
        decision=child.decide(
            'How many shells did Neve have after she found more?')
        self.assertEqual((decision.status,decision.value),('hypothesis',6))
        self.assertEqual(decision.probabilities,
                         ((6,.875),(4,.125)))

    def test_composed_scale_amount_and_measured_head(self):
        # A numeral plus its scale compose one amount, and a measured
        # concrete nominal after an unmeasured item nominal becomes
        # the item its amount measures (the unmeasured nominal is
        # retained as its modifier), instead of the measured head
        # being remapped to a time port with the scale alone as amount.
        child=Sapiens(learning=False).read(
            'The museum houses a collection of over four million objects.',
            source='story')
        claim=next(c for c in child.current.claims if c.op=='houses')
        roles=dict(claim.roles)
        self.assertEqual(child.current.display(roles['item']),'objects')
        self.assertEqual(child.current.display(roles['amount']),'4000000')

    def test_decimal_amounts_join_digit_groups(self):
        # A separator between digit groups is a decimal point, not a
        # clause boundary: the composed amount decodes through the
        # scale, and no bogus predicate is minted from the tail.
        child=Sapiens(learning=False).read(
            'The museum houses a collection of over 4.5 million objects.',
            source='story')
        claim=next(c for c in child.current.claims if c.op=='houses')
        roles=dict(claim.roles)
        self.assertEqual(child.current.display(roles['item']),'objects')
        self.assertIn('4500000',child.current.display(roles['amount']))
        self.assertFalse(any(c.op=='objects' for c in child.current.claims))

    def test_proper_appositive_does_not_steal_actor(self):
        # A proper-name appositive (comma- or bracket-delimited)
        # describes the anchor nominal; it must not become the
        # matrix actor just because it stands nearest the verb.
        # Fronted settings keep their own subject.
        for text in ('The museum, London, houses a collection of objects.',
                     'The museum (London) houses a collection of objects.',
                     'In winter, in London, the museum houses a collection of objects.'):
            child=Sapiens(learning=False).read(text,source='story')
            claim=next(c for c in child.current.claims if c.op=='houses')
            self.assertEqual(child.current.display(dict(claim.roles)['actor']).casefold(),
                             'museum',text)

    def test_nominal_phrase_closes_at_clause_delimiters(self):
        # Pending modifiers never leak across a comma/bracket
        # boundary into the next nominal's head.
        lex=Sapiens(learning=False).language.lexicon
        words=tuple(w for chunk in lex.chunks('as the V&A), London') for w in chunk)
        parts=lex.parts(words)
        self.assertEqual([p.word.form for p in parts],['v','london'])
        self.assertFalse(any(p.word.form=='london' and p.mods for p in parts))

    def test_copula_subject_is_anchor_before_delimited_inserts(self):
        # The copular subject is the anchor nominal preceding
        # parenthetical/appositive inserts, never a nominal fused
        # across the inserts or the nearest post-delimiter nominal.
        child=Sapiens(learning=False).read(
            'The Victoria and Albert Museum (often abbreviated as the '
            'V&A), London, is a museum.',source='story')
        labels=[child.current.display(x) for c in child.current.claims
                for _,x in c.roles]
        self.assertNotIn('V London',labels)
        self.assertTrue(any('museum' in child.current.display(
            dict(c.roles).get('actor','')).casefold()
            for c in child.current.claims if c.op=='be'))
        child=Sapiens(learning=False).read(
            'In winter, in London, the museum is cold.',source='story')
        self.assertTrue(any('museum' in child.current.display(
            dict(c.roles).get('actor','')).casefold()
            for c in child.current.claims if c.op=='be'))

    def test_relative_predicate_not_in_matrix_subject(self):
        # A relative clause inside the subject span does not make
        # the relative predicate or its object the matrix actor.
        child=Sapiens(learning=False).read(
            'The museum that houses objects is large.',source='story')
        actors=[child.current.display(dict(c.roles).get('actor','')).casefold()
                for c in child.current.claims if c.op=='be']
        self.assertTrue(actors)
        self.assertTrue(all(a=='museum' for a in actors),actors)

    def test_unseen_predicate_not_in_subject(self):
        # An unseen predicate between a complete subject nominal
        # and its governed complement is not part of the subject:
        # the nominal before it carries the actor port.
        child=Sapiens(learning=False).read(
            'The ring consists of filaments arranged in rows.',source='story')
        actors=[child.current.display(dict(c.roles).get('actor','')).casefold()
                for c in child.current.claims if c.op=='arrange']
        self.assertTrue(actors)
        self.assertTrue(all(a=='ring' for a in actors),actors)
        child=Sapiens(learning=False).read(
            'Filaments about 5 nanometers across work.',source='story')
        actors=[child.current.display(dict(c.roles).get('actor','')).casefold()
                for c in child.current.claims if c.op=='work']
        self.assertTrue(actors)
        self.assertTrue(all(a=='filaments' for a in actors),actors)

    def test_unknown_purpose_infinitive_inherits_matrix_actor(self):
        # An unseen verb after a goal-link marker is an embedded
        # operation whose actor is the matrix subject, and its
        # patient is not fused into the matrix destination.
        child=Sapiens(learning=False).read(
            'The ring shrinks to squeeze the chloroplast.',source='story')
        squeeze=next(c for c in child.current.claims if c.op=='squeeze')
        roles=dict(squeeze.roles)
        self.assertEqual(child.current.display(roles['actor']).casefold(),'ring')
        self.assertEqual(child.current.display(roles['item']).casefold(),'chloroplast')

    def test_ordinal_survives_as_scoped_identity_constraint(self):
        child = Sapiens(learning=False).read(
            'Gus bought six rolls. He gave the first roll to his aunt.', source='story')
        self.assertEqual(len(child.nucleus.ordinals), 1)
        row = child.nucleus.ordinals[0]
        self.assertEqual((row.index, row.role), (0, 'item'))
        self.assertEqual(child.current.display(row.subject), 'roll')

    def test_ordinal_event_uses_prior_grounded_agreement_without_closing_probability(self):
        child=Sapiens(learning=False).read(
            'Ravi packed four apples. He handed the second apple to Kim. '
            'Later he handed the first apple to Jo.',source='story')
        who=child.decide('Who handed the first apple to Jo?')
        item=child.decide('What did Ravi hand to Jo?')
        self.assertEqual((who.status,who.value),('hypothesis','Ravi'))
        self.assertEqual(who.probabilities,(('Ravi',.875),('Kim',.125)))
        self.assertEqual((item.status,item.value),('supported','apple'))

    def test_question_pronoun_reuses_open_occurrence_domain(self):
        child=Sapiens(learning=False).read(
            'Joel gave his sister a ribbon. The ribbon was green. '
            'She ran into the garden. She tied it around a branch.',source='story')
        gift=child.decide('What did Joel give his sister?')
        item=child.decide('What did she tie around the branch?')
        actor=child.decide('Who tied the ribbon around a branch?')
        self.assertEqual((gift.status,gift.value),('supported','ribbon'))
        self.assertTrue(child.verify('What did Joel give his sister?',gift))
        self.assertEqual((item.status,item.value),('supported','ribbon'))
        self.assertTrue(child.verify('What did she tie around the branch?',item))
        # ``his`` independently types Joel as male, so the later feminine
        # subject has one compatible identity.  This is agreement evidence,
        # not a recency cutoff.
        self.assertEqual((actor.status,actor.value),('supported','sister'))
        self.assertNotIn('Joel',dict(actor.probabilities))
        self.assertTrue(any(term[0]=='denotes' for plan in item.program for term in plan))

    def test_partial_clause_referent_can_support_later_possessive_proof(self):
        child=Sapiens(learning=False).read(
            '“I\'m hungry,” said Emeka. His aunt cut a sandwich in half. '
            'She ate one half and gave the other to Emeka.',source='story')
        decision=child.decide('What did his aunt cut in half?')
        self.assertEqual((decision.status,decision.value),('supported','sandwich'))
        self.assertTrue(child.verify('What did his aunt cut in half?',decision))
        # The quotation remains partial; proof replay licenses only its named
        # referent and does not turn the unfinished clause into a fact.
        self.assertFalse(any(c.uid.startswith('r1.') for c in child.current.claims))

    def test_cross_sentence_result_and_intentional_location_execute(self):
        child=Sapiens(learning=False).read(
            'Before dinner, Paul hid a marble in a tin. While he was outside, '
            'Grace moved it to a drawer. Paul came back and looked in the tin.',
            source='story')
        result=child.decide('Where was the marble at the end?')
        search=child.decide('Where did Paul look for it?')
        self.assertEqual((result.status,result.value),('supported','drawer'))
        self.assertEqual((search.status,search.value),('supported','tin'))
        self.assertTrue(child.verify('Where was the marble at the end?',result))
        self.assertTrue(child.verify('Where did Paul look for it?',search))

    def test_induced_result_is_continuous_and_executable(self):
        child = Sapiens()
        child.read('Mia glorped the coin to Leo. Leo owned the coin.', source='episode-1')
        child.read('Nora glorped the book to Ivo. Ivo owned the book.', source='episode-2')
        child.read('Ada glorped the toy to Ben.', source='transfer')
        decision = child.decide('Who owns the toy?')
        self.assertEqual((decision.status, decision.value), ('supported', 'Ben'))
        self.assertTrue(any(e.channel == 'schema_projection'
                            for row in child.nucleus.states for e in row.evidence))

    def test_schema_acquisition_survives_checkpoint_and_retracts(self):
        child = Sapiens()
        child.read('Mia glorped the coin to Leo. Leo owned the coin.', source='episode-1')
        child.read('Nora glorped the book to Ivo. Ivo owned the book.', source='episode-2')
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'schema.json'
            child.save(path)
            restored = Sapiens.load(path)
        restored.read('Ada glorped the toy to Ben.', source='transfer')
        self.assertEqual(restored.decide('Who owns the toy?').value, 'Ben')
        restored.retract('episode-2')
        decision = restored.decide('Who owns the toy?')
        self.assertNotEqual(decision.status, 'supported')

