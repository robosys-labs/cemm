"""Epistemic possibility and temporal qualification controls.

``probably locked`` may support a possibility, never a bare locked fact. The
epistemic adverb reuses the native ``possible`` operator, and the existing
temporal qualifier keeps the complete qualified node instead of unwrapping it.
Epistemic operators scope over tense: ``was probably locked`` is
``possible(past(state))``, not ``past(possible(state))``.
"""
import unittest

from nucleus import Engine
from nucleus.language import Grounder
from nucleus.model import Atom, Form, Ref, atom, decode
from nucleus.situations import plan, qualified
from nucleus.world import Gap


def walk(node):
    yield node
    if isinstance(node, Atom):
        for _, value in node.roles:
            yield from walk(value)
    elif isinstance(node, Form):
        for arg in node.args:
            yield from walk(arg)
        yield from walk(node.domain)


def atoms(node):
    return [part for part in walk(node) if isinstance(part, Atom)]


def contained(node, target, container):
    """True iff every ``target`` atom sits inside a ``container`` subtree."""
    def visit(part, within):
        if part is target:
            return within
        if isinstance(part, Atom):
            return all(visit(value, within or container(part))
                       for _, value in part.roles)
        if isinstance(part, Form):
            return (all(visit(value, within or container(part))
                        for value in part.args)
                    and visit(part.domain, within or container(part)))
        return True
    return visit(node, False)


def native_subject(node):
    for part in walk(node):
        for _, value in getattr(part, 'roles', ()):
            if isinstance(value, Ref) and value.sort == 'entity':
                return value
    return None


def locked_states(node):
    return [part for part in atoms(node)
            if part.predicate == 'state'
            and dict(part.roles).get('dimension') == 'locked']


class EpistemicQualificationTest(unittest.TestCase):
    def open_reader(self, text, scope='s1'):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        result = engine.read_chat(
            [{'id': 't1', 'text': text, 'speaker': 'Learner', 'addressee': 'CEMM'}],
            source_scope=scope, unit_budget=128)
        return engine, result, result['partial_sources'][0]

    def ask(self, engine, text, scope='s1'):
        return engine.ask(text, source_scope=scope,
                          speaker='Learner', addressee='CEMM')

    def query(self, engine, node, scope='s1'):
        return engine.ask_meaning(node, source_scope=scope, unit_budget=128)

    def native_grounder(self):
        """A disposable active-reading world for direct native contracts."""
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        world = engine.w.fork()
        world.active_reading = True
        world.operand_activation = True
        world.active_roots = {}
        world.active_decisions = {}
        return engine, world, Grounder(world)

    def locked_state(self, root):
        subject = native_subject(root)
        self.assertIsNotNone(subject)
        return atom('state', subject=subject, dimension='locked', value=True)

    def qualifier_fields(self, root):
        qualifiers = [part for part in atoms(root)
                      if part.predicate == 'qualified']
        self.assertEqual(len(qualifiers), 1)
        return dict(qualifiers[0].roles)

    def test_probably_locked_retains_possible_state_with_present_time(self):
        _, _, row = self.open_reader('My account is probably locked now.')
        root = decode(row['refined_root'])
        fields = self.qualifier_fields(root)
        self.assertEqual(set(fields), {'content', 'occurrence', 'time'})
        self.assertIs(fields['occurrence'], False)
        # The existing present relative-time qualifier is projected, not
        # dropped in favour of a bare state.
        self.assertEqual(fields['time'].sort, 'relative_time')
        self.assertTrue(fields['time'].name.endswith(':present'))
        state = self.locked_state(root)
        self.assertEqual(fields['content'], Form('possible', (state,)))
        self.assertFalse(any(
            part.predicate == 'unresolved_fragment'
            and 'relative_state_scope_unresolved'
            in str(dict(part.roles).get('reason', ''))
            for part in atoms(root)))

    def test_bare_locked_query_remains_unknown_and_state_is_scoped(self):
        engine, _, row = self.open_reader('My account is probably locked now.')
        root = decode(row['refined_root'])
        state = self.locked_state(root)
        answer = self.query(engine, state)
        self.assertEqual(answer.get('native_status'), 'unknown')
        self.assertNotIn(answer.get('native_status'), {'supported', 'denied'})
        matching = locked_states(root)
        self.assertTrue(matching)
        for part in matching:
            self.assertTrue(contained(
                root, part,
                lambda n: isinstance(n, Form) and n.op == 'possible'))

    def test_possible_state_is_preferred_not_certified(self):
        engine, _, row = self.open_reader('My account is probably locked now.')
        state = self.locked_state(decode(row['refined_root']))
        answer = self.query(engine, Form('possible', (state,)))
        self.assertEqual(answer.get('status'), 'preferred_supported')
        self.assertEqual(answer.get('native_status'), 'supported')
        self.assertTrue(answer.get('premise_derivation_valid'))
        self.assertFalse(answer.get('proof_verified'))
        self.assertFalse(answer.get('complete'))

    def test_probably_not_locked_scopes_possibility_over_denial(self):
        engine, _, row = self.open_reader('My account is probably not locked now.')
        root = decode(row['refined_root'])
        state = self.locked_state(root)
        self.assertEqual(self.qualifier_fields(root)['content'],
                         Form('possible', (Form('not', (state,)),)))
        self.assertEqual(self.query(engine, state).get('native_status'), 'unknown')
        self.assertEqual(
            self.query(engine, Form('possible', (Form('not', (state,)),))).get('native_status'),
            'supported')

    def test_not_probably_locked_keeps_outer_denial(self):
        engine, _, row = self.open_reader('My account is not probably locked now.')
        root = decode(row['refined_root'])
        state = self.locked_state(root)
        self.assertEqual(self.qualifier_fields(root)['content'],
                         Form('not', (Form('possible', (state,)),)))
        self.assertEqual(self.query(engine, state).get('native_status'), 'unknown')
        self.assertEqual(
            self.query(engine, Form('possible', (state,))).get('native_status'),
            'denied')
        self.assertEqual(
            self.query(engine, Form('not', (Form('possible', (state,)),))).get('native_status'),
            'supported')

    def test_past_epistemic_nesting_is_possible_over_past(self):
        # Chosen explicitly: the speaker is uncertain about a past proposition,
        # so the epistemic operator owns the past operator. The reverse
        # nesting would mean "it was possible that it was locked", which is a
        # different claim. This is enforced in Grounder.pred, not by which
        # copular branch happens to run first.
        engine, _, row = self.open_reader('My account was probably locked.')
        root = decode(row['refined_root'])
        state = self.locked_state(root)
        self.assertEqual(root, Form('possible', (Form('past', (state,)),)))
        self.assertEqual(self.query(engine, state).get('native_status'), 'unknown')
        self.assertEqual(
            self.query(engine, Form('past', (Form('possible', (state,)),))).get('native_status'),
            'unknown')
        answer = self.query(engine, Form('possible', (Form('past', (state,)),)))
        self.assertEqual(answer.get('native_status'), 'supported')
        self.assertTrue(answer.get('premise_derivation_valid'))

    def test_quoted_and_attributed_possibility_stays_inside_its_owner(self):
        for text, owner in (('"My account is probably locked."', 'quotation'),
                            ('The note says "my account is probably locked".',
                             'say')):
            with self.subTest(owner=owner):
                engine, _, row = self.open_reader(text)
                root = decode(row['refined_root'])
                self.assertEqual(root.predicate, owner)
                content = dict(root.roles)['content']
                self.assertIsInstance(content, Form)
                self.assertEqual(content.op, 'exists')
                state = next(part for part in atoms(content)
                             if part.predicate == 'state')
                self.assertEqual(content.args[0], Form('possible', (state,)))
                bare = Form('exists', (state,), content.var, content.domain)
                answer = self.query(engine, bare)
                self.assertEqual(answer.get('native_status'), 'unknown')
                self.assertNotIn(answer.get('native_status'),
                                 {'supported', 'denied'})

    def test_bound_member_possibility_is_not_a_state(self):
        engine, _, row = self.open_reader('Every account is probably locked.')
        root = decode(row['refined_root'])
        self.assertIsInstance(root, Form)
        self.assertEqual(root.op, 'forall')
        state = next(part for part in atoms(root) if part.predicate == 'state')
        self.assertEqual(root.args[0], Form('possible', (state,)))
        self.assertEqual(root.var, dict(state.roles)['subject'])
        self.assertEqual(
            self.query(engine, Form('forall', (state,), root.var, root.domain)
                       ).get('native_status'),
            'unknown')
        self.assertEqual(
            self.query(engine, Form('forall', (Form('possible', (state,)),),
                                    root.var, root.domain)).get('native_status'),
            'supported')

    def test_explicit_denial_is_denied_and_possibility_is_not_a_contradiction(self):
        engine, result, _ = self.open_reader(
            'My account is probably locked now. My account is not locked now.')
        answer = self.ask(engine, 'Is my account locked?')
        self.assertEqual(answer.get('native_status'), 'denied')
        self.assertEqual(answer.get('status'), 'preferred_denied')
        self.assertFalse(answer.get('gaps'))
        # The first read already owns both units: the retained possibility is a
        # separate native meaning, not the asserted state and not a
        # contradiction of the explicit denial.
        roots = [decode(row['refined_root'])
                 for row in result['partial_sources']]
        self.assertEqual(len(roots), 2)
        self.assertTrue(any(isinstance(n, Form) and n.op == 'possible'
                            for root in roots for n in walk(root)))

    def test_withdrawal_removes_the_possibility(self):
        engine, _, row = self.open_reader('My account is probably locked now.')
        state = self.locked_state(decode(row['refined_root']))
        possible = Form('possible', (state,))
        self.assertEqual(self.query(engine, possible).get('native_status'),
                         'supported')
        engine.revise_chat('s1', 't1', None)
        after = self.query(engine, possible)
        self.assertEqual(after.get('native_status'), 'unknown')
        self.assertFalse(after.get('premise_derivation_valid'))

    def test_revision_replaces_possibility_with_plain_state(self):
        engine, _, row = self.open_reader('My account is probably locked now.')
        old_state = self.locked_state(decode(row['refined_root']))
        self.assertEqual(
            self.query(engine, Form('possible', (old_state,))).get('native_status'),
            'supported')
        engine.revise_chat('s1', 't1', 'My account is locked now.')
        current = engine.read_chat([], source_scope='s1',
                                   unit_budget=128)['partial_sources'][0]
        root = decode(current['refined_root'])
        self.assertFalse(any(isinstance(n, Form) and n.op == 'possible'
                             for n in walk(root)))
        # Query the revised root's own subject, not the withdrawn parse's.
        state = self.locked_state(root)
        plain = self.ask(engine, 'Is my account locked?')
        self.assertEqual(plain.get('native_status'), 'supported')
        self.assertTrue(plain.get('premise_derivation_valid'))
        stale = self.query(engine, Form('possible', (state,)))
        self.assertEqual(stale.get('native_status'), 'unknown')

    def test_plain_state_and_plain_denial_unchanged(self):
        for text, expected in (('My account is locked now.', 'supported'),
                               ('My account is not locked now.', 'denied')):
            engine, _, row = self.open_reader(text)
            state = self.locked_state(decode(row['refined_root']))
            answer = self.query(engine, state)
            self.assertEqual(answer.get('native_status'), expected, text)
            root = decode(row['refined_root'])
            self.assertEqual(root.predicate, 'qualified')
            self.assertEqual(set(dict(root.roles)), {'content', 'occurrence', 'time'})

    def test_unknown_qualifier_attributes_are_rejected(self):
        state = atom('state', subject=Ref('account', 'entity'),
                     dimension='locked', value=True)
        with self.assertRaises(Gap) as caught:
            plan(qualified(state, occurrence=False,
                           strength=Ref('probable', 'strength')))
        self.assertEqual(str(caught.exception), 'invalid_situation_qualifier')

    def test_epistemic_surfaces_share_the_possible_operator(self):
        _, world, grounder = self.native_grounder()
        subject = world.introduce('account', 'account', text='my account')
        for surface in ('probably', 'likely', 'possibly', 'perhaps', 'maybe'):
            node = grounder.pred(subject, grounder.tokens('is ' + surface + ' locked'),
                                 'is ' + surface + ' locked')
            self.assertEqual(
                node, Form('possible', (atom('state', subject=subject,
                                             dimension='locked', value=True),)),
                surface)
            self.assertIn('seed:epistemic_context:' + surface + ':possible',
                          world.interpretation_refs)

    def test_failed_complement_does_not_append_provenance(self):
        _, world, grounder = self.native_grounder()
        subject = world.introduce('account', 'account', text='my account')
        before = list(world.interpretation_refs)
        with self.assertRaises(Gap) as caught:
            grounder.pred(subject, grounder.tokens('is probably'), 'is probably')
        self.assertEqual(str(caught.exception), 'missing_complement')
        self.assertEqual(world.interpretation_refs, before)

    def test_epistemic_adverbs_are_not_finite_modals_or_certainty_words(self):
        _, world, _ = self.native_grounder()
        epistemic = world.seed['epistemic_adverbs']
        self.assertEqual(set(epistemic),
                         {'probably', 'likely', 'possibly', 'perhaps', 'maybe'})
        # The table carries the native operator only. No probability value or
        # score may be attached to a surface.
        self.assertEqual({s: dict(row) for s, row in epistemic.items()},
                         {s: {'operator': 'possible'} for s in epistemic})
        for surface in epistemic:
            self.assertNotIn(surface, world.seed['modal_forms'])
            self.assertIn(surface, world.seed['non_head_modifiers'])
        for certainty in ('certainly', 'definitely'):
            self.assertNotIn(certainty, epistemic)
            self.assertNotIn(certainty, world.seed['non_head_modifiers'])

    def test_temporal_state_scope_is_bounded(self):
        _, _, grounder = self.native_grounder()
        state = atom('state', subject=Ref('account', 'entity'),
                     dimension='locked', value=True)
        self.assertTrue(grounder.temporal_state_scope(state))
        self.assertTrue(grounder.temporal_state_scope(
            Form('possible', (Form('not', (state,)),))))
        self.assertTrue(grounder.temporal_state_scope(
            Form('necessary', (Form('possible', (Form('not', (state,)),)),))))
        # Exactly four envelopes are accepted; a fifth is not.
        four = state
        for _ in range(4):
            four = Form('possible', (four,))
        self.assertTrue(grounder.temporal_state_scope(four))
        self.assertFalse(grounder.temporal_state_scope(Form('possible', (four,))))
        self.assertFalse(grounder.temporal_state_scope(Form('past', (state,))))
        self.assertFalse(grounder.temporal_state_scope(
            Form('and', (state, state))))
        # A non-Form term is not a state envelope.
        self.assertFalse(grounder.temporal_state_scope(Ref('account', 'entity')))
        self.assertFalse(grounder.temporal_state_scope(
            atom('unresolved_fragment', surface='locked')))

    def test_chronological_reading_keeps_the_strict_temporal_guard(self):
        engine = Engine(diagnostics=False, chronological=True)
        self.addCleanup(engine.close)
        world = engine.w
        subject = world.introduce('person', 'person', text='account')
        grounder = Grounder(world)
        node, occurrence = grounder.anchored(
            subject, grounder.tokens('is locked now'), 'is locked now')
        self.assertFalse(occurrence)
        self.assertEqual(node.predicate, 'qualified')
        with self.assertRaises(Gap):
            grounder.anchored(subject, grounder.tokens('is probably locked now'),
                              'is probably locked now')


if __name__ == '__main__':
    unittest.main()
