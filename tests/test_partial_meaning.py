"""Regression controls for guarded head retention and supportive references.

These are the unchanged external probes from the MVP-readiness diagnosis.
They are not a benchmark: they pin the native invariants that an unresolved
argument must not erase an independently licensed head or modal polarity, and
that a grounded supportive phrase must not restrict that head.
"""
import json
import time
import unittest

from nucleus import Engine
from nucleus.concepts import concept_reference_current
from nucleus.language import Grounder
from nucleus.model import Atom, Form, Ref, Var, atom, decode, encode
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


class PartialMeaningTest(unittest.TestCase):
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

    def status(self, answer):
        return answer.get('native_status', answer.get('status'))

    def test_grounded_marked_reference_does_not_restrict_the_head(self):
        engine, _, row = self.open_reader('I cannot log in to my account.')
        root = decode(row['refined_root'])
        self.assertIn('login', [part.predicate for part in atoms(root)])
        answer = self.ask(engine, 'Can I log in?')
        self.assertEqual(self.status(answer), 'denied')

    def test_positive_marked_reference_supports_the_head(self):
        engine, _, _ = self.open_reader('I can log in to my account.')
        answer = self.ask(engine, 'Can I log in?')
        self.assertEqual(self.status(answer), 'supported')

    def test_ungrounded_marked_reference_stays_open(self):
        engine, _, row = self.open_reader(
            'I cannot log in to the flux capacitor.')
        root = decode(row['refined_root'])
        self.assertTrue(any(part.predicate == 'unresolved_fragment'
                            for part in atoms(root)))
        self.assertIn('login', [part.predicate for part in atoms(root)])
        answer = self.ask(engine, 'Can I log in?')
        self.assertNotIn(self.status(answer), {'denied', 'supported'},
                         'an unknown reference must not settle the action')

    def test_negated_source_has_no_positive_login_assertion(self):
        engine, _, row = self.open_reader('I cannot log in to my account.')
        root = decode(row['refined_root'])
        logins = [part for part in atoms(root) if part.predicate == 'login']
        self.assertTrue(logins)
        for part in logins:
            self.assertTrue(
                contained(root, part,
                          lambda n: isinstance(n, Form) and n.op == 'not'),
                'login may appear only under its retained negation')

    def test_no_structural_clarification_is_asked(self):
        engine, _, _ = self.open_reader('I cannot log in to my account.')
        texts = ' '.join(q.get('question', '')
                         for q in engine.clarifications(source_scope='s1', limit=8))
        self.assertNotIn('Which participants and relationships belong together',
                         texts)
        self.assertNotIn('which participants', texts.casefold())

    def test_contracted_negation_denies_the_positive_modal(self):
        engine, _, _ = self.open_reader('I cannot log in.')
        self.assertEqual(self.status(self.ask(engine, 'Can I log in?')),
                         'denied')

    def test_separated_negation_keeps_scope_open(self):
        engine, _, _ = self.open_reader('I can not log in.')
        self.assertNotEqual(self.status(self.ask(engine, 'Can I log in?')),
                            'denied')

    def test_fronted_past_expression_resolves_same_form_tense(self):
        engine, _, _ = self.open_reader('Yesterday I reset the password.')
        self.assertEqual(self.status(self.ask(engine, 'Did I reset the password?')),
                         'supported')

    def test_trailing_past_expression_unchanged(self):
        engine, _, _ = self.open_reader('I reset the password yesterday.')
        self.assertEqual(self.status(self.ask(engine, 'Did I reset the password?')),
                         'supported')

    def test_same_form_tense_without_expression_stays_open(self):
        engine, _, _ = self.open_reader('I reset the password.')
        self.assertNotEqual(self.status(self.ask(engine, 'Did I reset the password?')),
                            'supported')

    def test_source_owned_binding_renders_its_label(self):
        engine, _, _ = self.open_reader('Dana is in Berlin.', scope='s5')
        answer = self.ask(engine, 'Where is Dana?', scope='s5')
        self.assertEqual(self.status(answer), 'supported')
        rendered = engine.render(answer)
        self.assertIn('Berlin', rendered)
        self.assertNotIn('scene:', rendered)

    def test_kind_binding_renders_its_label(self):
        engine, _, _ = self.open_reader('The cat is in the box.', scope='s6')
        answer = self.ask(engine, 'Where is the cat?', scope='s6')
        self.assertEqual(self.status(answer), 'supported')
        rendered = engine.render(answer)
        self.assertIn('box', rendered)
        self.assertNotIn('scene:', rendered)

    def test_declared_predicate_phrase_after_copula(self):
        engine, _, _ = self.open_reader('I am logged in.', scope='s7')
        self.assertEqual(self.status(self.ask(engine, 'Am I logged in?', scope='s7')),
                         'supported')

    def test_contact_topology_composes(self):
        engine, _, _ = self.open_reader('The cat is on the box.', scope='s8')
        self.assertEqual(self.status(self.ask(engine, 'Is the cat on the box?', scope='s8')),
                         'supported')

    def test_ordered_spatial_relation_composes(self):
        engine, _, _ = self.open_reader('The cat is under the box.', scope='s9')
        self.assertEqual(self.status(self.ask(engine, 'Is the cat under the box?', scope='s9')),
                         'supported')

    def test_where_finds_contact_reference(self):
        engine, _, _ = self.open_reader('The cat is on the box.', scope='s10')
        answer = self.ask(engine, 'Where is the cat?', scope='s10')
        self.assertEqual(self.status(answer), 'supported')
        rendered = engine.render(answer)
        self.assertIn('box', rendered)
        self.assertNotIn('contact', rendered)

    def test_where_finds_ordered_reference(self):
        engine, _, _ = self.open_reader('The cat is under the box.', scope='s11')
        answer = self.ask(engine, 'Where is the cat?', scope='s11')
        self.assertEqual(self.status(answer), 'supported')
        rendered = engine.render(answer)
        self.assertIn('box', rendered)
        self.assertNotIn('down', rendered)

    def test_past_copula_action_question_uses_native_past(self):
        engine, _, _ = self.open_reader('I was born in Berlin.', scope='s12')
        self.assertEqual(self.status(self.ask(engine, 'Was I born in Berlin?', scope='s12')),
                         'supported')

    def test_past_copula_state_question_unchanged(self):
        engine, _, _ = self.open_reader('The door was open.', scope='s13')
        self.assertEqual(self.status(self.ask(engine, 'Was the door open?', scope='s13')),
                         'supported')

    def test_how_modal_selects_native_method(self):
        _, _, g = self.native_grounder()
        node, occurrence = g.decode('How can a customer reset a password?', True)
        self.assertFalse(occurrence)
        situations = [part for part in atoms(node)
                      if part.predicate == 'situation']
        self.assertEqual(len(situations), 2)
        action = next(part for part in situations
                      if dict(part.roles)['content'] != Var('answer', 'meaning'))
        method = next(part for part in situations
                      if dict(part.roles)['content'] == Var('answer', 'meaning'))
        content = dict(action.roles)['content']
        self.assertEqual(content.predicate, 'modal_unspecified')
        self.assertEqual(dict(content.roles)['form'], 'can')
        self.assertIsInstance(dict(content.roles)['content'], Atom)
        # The method is a separate situation. The adapter supplies no method,
        # participant or occurrence, and the action is never its own method.
        self.assertNotEqual(dict(action.roles)['id'], dict(method.roles)['id'])
        from nucleus.reasoning import free_vars
        self.assertFalse(any(v.name == 'answer' for v in free_vars(content)))
        links = [part for part in atoms(node)
                 if part.predicate == 'situation_link']
        self.assertEqual(len(links), 1)
        roles = dict(links[0].roles)
        self.assertEqual(roles['facet'], 'how')
        self.assertEqual(roles['source'], dict(method.roles)['id'])
        self.assertEqual(roles['target'], dict(action.roles)['id'])

    def test_how_modal_without_method_evidence_stays_unknown(self):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        answer = engine.ask('How can a customer reset a password?')
        self.assertEqual(self.status(answer), 'unknown')
        self.assertIsNone(answer.get('query_gap'))
        self.assertFalse(answer.get('bindings'))

    def test_how_auxiliary_selects_native_method_without_inventing_one(self):
        engine, _, _ = self.open_reader('I have a password.', scope='s60')
        answer = self.ask(engine, 'How do I reset my password?', scope='s60')
        self.assertEqual(self.status(answer), 'unknown')
        self.assertIsNone(answer.get('query_gap'))
        self.assertFalse(answer.get('bindings'))
        query = decode(answer['query'])
        self.assertTrue(any(
            part.predicate == 'situation_link'
            and dict(part.roles).get('facet') == 'how'
            for part in atoms(query)))
        self.assertFalse(any(isinstance(part, Form) and part.op == 'past'
                             for part in walk(query)))

    def test_how_did_retains_past_scope(self):
        engine, _, _ = self.open_reader('I have a password.', scope='s61')
        answer = self.ask(engine, 'How did I reset my password?', scope='s61')
        self.assertIsNone(answer.get('query_gap'))
        query = decode(answer['query'])
        pasts = [part for part in walk(query)
                 if isinstance(part, Form) and part.op == 'past']
        # Exactly one completion: distributing over a compound must not
        # apply past a second time to an already completed child.
        self.assertEqual(len(pasts), 1)
        self.assertTrue(any(inner.predicate == 'reset'
                            for past in pasts for inner in atoms(past)))

    def test_completed_query_wraps_actions_not_states(self):
        _, world, _ = self.native_grounder()
        from nucleus.composition import completed_query
        action = atom('open', subject=Ref('person', 'kind'),
                      object=Ref('door', 'kind'))
        completed = completed_query(world, action)
        self.assertIsInstance(completed, Form)
        self.assertEqual(completed.op, 'past')
        # contain is a real stative frame in the loaded seed, not a bare atom.
        self.assertTrue(world.seed['frames']['contain'].get('stative'))
        state = atom('contain', subject=Ref('box', 'kind'),
                     object=Ref('cat', 'kind'))
        self.assertIs(completed_query(world, state), state)
        # Existential (and universal) binders keep their variable and domain.
        variable = Var('@member', 'entity')
        domain = Ref('door', 'kind')
        exists = completed_query(
            world, Form('exists', (action,), variable, domain))
        self.assertEqual(exists.op, 'exists')
        self.assertEqual(exists.var, variable)
        self.assertEqual(exists.domain, domain)
        self.assertEqual(exists.args[0].op, 'past')
        exists_state = completed_query(
            world, Form('exists', (state,), variable, domain))
        self.assertEqual(exists_state.args[0], state)
        negated = completed_query(world, Form('not', (action,)))
        self.assertEqual(negated.op, 'not')
        self.assertEqual(negated.args[0].op, 'past')

    def test_completed_query_distributes_over_compound(self):
        _, world, g = self.native_grounder()
        world.speaker = world.introduce('learner', 'person', text='Learner')
        node, _ = g.decode('What did I open and close?', True)
        content = dict(node.roles)['content']
        self.assertEqual(content.op, 'and')
        pasts = [arg for arg in content.args
                 if isinstance(arg, Form) and arg.op == 'past']
        self.assertEqual(len(pasts), 2)
        self.assertEqual({arg.args[0].predicate for arg in pasts},
                         {'open', 'close'})
        for arg in pasts:
            self.assertEqual(dict(arg.args[0].roles)['subject'], world.speaker)
        # Mixed compounds keep state siblings exactly as they were.
        from nucleus.composition import completed_query
        state = atom('contain', subject=Ref('box', 'kind'),
                     object=Ref('cat', 'kind'))
        second = atom('close', subject=Ref('person', 'kind'),
                      object=Ref('window', 'kind'))
        mixed = completed_query(
            world, Form('and', (atom('open', subject=Ref('person', 'kind'),
                                     object=Ref('door', 'kind')),
                                state, Form('or', (second, state)))))
        self.assertEqual(mixed.args[0].op, 'past')
        self.assertIs(mixed.args[1], state)
        self.assertEqual(mixed.args[2].op, 'or')
        self.assertEqual(mixed.args[2].args[0].op, 'past')
        self.assertIs(mixed.args[2].args[1], state)

    def test_how_modal_search_is_bounded(self):
        # A long modal question with many finite cuts must finish quickly.
        _, _, g = self.native_grounder()
        started = time.perf_counter()
        node, _ = g.decode(
            'How should a customer who forgot a password and moved to a '
            'new city and lost a phone reset a password?', True)
        self.assertLess(time.perf_counter() - started, 10.0)
        self.assertTrue(any(
            part.predicate == 'situation_link'
            and dict(part.roles).get('facet') == 'how'
            for part in atoms(node)))
        # Exhausting the capped allowance is an explicit gap, not a hang.
        _, _, g = self.native_grounder()
        started = time.perf_counter()
        with self.assertRaises(Gap) as caught:
            g.decode('How can zzz open close reset move turn?', True)
        self.assertEqual(str(caught.exception), 'question_work_budget')
        self.assertLess(time.perf_counter() - started, 10.0)

    def test_how_modal_without_an_action_cut_is_unresolved(self):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        answer = engine.ask('How can quickly?')
        self.assertEqual(answer.get('query_gap'), 'how_modal_unresolved')

    def test_what_should_do_returns_retained_goal(self):
        # Known limitation: goal atoms carry no temporal/status slot, so a
        # retained past desire can also answer this normative selection. There
        # is no bounded goal-time filter to apply yet; see composition.wh.
        engine, result, _ = self.open_reader(
            'I want to reset my password.', scope='s62')
        answer = self.ask(engine, 'What should I do?', scope='s62')
        self.assertEqual(self.status(answer), 'supported')
        self.assertTrue(answer.get('premise_derivation_valid'))
        self.assertFalse(answer.get('proof_verified'))
        self.assertFalse(answer.get('authorizes_action'))
        self.assertFalse(answer.get('committed'))
        query = decode(answer['query'])
        self.assertIsInstance(query, Atom)
        self.assertEqual(query.predicate, 'goal')
        roles = dict(query.roles)
        self.assertEqual(roles['content'], Var('answer', 'meaning'))
        bindings = answer.get('bindings') or []
        self.assertTrue(bindings)
        content = decode(bindings[0]['answer'])
        self.assertTrue(any(part.predicate == 'reset'
                            for part in atoms(content)))
        # Normative selection is not execution: no event was created.
        self.assertFalse(result['reader'].base.events)

    def test_what_should_do_without_goal_is_unknown(self):
        engine, _, _ = self.open_reader('I am here.', scope='s63')
        answer = self.ask(engine, 'What should I do?', scope='s63')
        self.assertEqual(self.status(answer), 'unknown')
        self.assertIsNone(answer.get('query_gap'))
        self.assertFalse(answer.get('bindings'))

    def test_scoped_or_foreign_goal_is_not_an_answer(self):
        cases = {
            'negated': 'I do not want to reset my password.',
            'quoted': 'Dana said "I want to reset my password."',
            'attributed': 'Dana wants to reset her password.',
            'generic owner': 'Customers want to reset their passwords.',
        }
        for name, source in cases.items():
            with self.subTest(scope=name):
                engine, result, _ = self.open_reader(source, scope='s64')
                answer = self.ask(engine, 'What should I do?', scope='s64')
                self.assertNotEqual(self.status(answer), 'supported')
                self.assertFalse(answer.get('bindings'))
                # The question itself is still the normative goal selection
                # for the speaker, not a different fabricated query.
                query = decode(answer['query'])
                self.assertIsInstance(query, Atom)
                self.assertEqual(query.predicate, 'goal')
                self.assertEqual(dict(query.roles)['owner'],
                                 result['reader'].base.speaker)

    def test_failed_goal_owner_leaves_no_discourse_reference(self):
        _, world, g = self.native_grounder()
        before = list(world.interpretation_refs)
        with self.assertRaises(Gap) as caught:
            g.decode('What should Dana do?', True)
        self.assertEqual(str(caught.exception), 'missing_reference:dana')
        self.assertEqual(world.interpretation_refs, before)

    def test_what_should_do_records_normative_goal_receipt(self):
        _, world, g = self.native_grounder()
        world.speaker = world.introduce('learner', 'person', text='Learner')
        node, occurrence = g.decode('What should I do?', True)
        self.assertFalse(occurrence)
        self.assertIsInstance(node, Atom)
        self.assertEqual(node.predicate, 'goal')
        roles = dict(node.roles)
        self.assertEqual(roles['owner'], world.speaker)
        self.assertEqual(roles['content'], Var('answer', 'meaning'))
        # Repeating the same normative query does not duplicate its receipt.
        g.decode('What should I do?', True)
        receipts = [ref for ref in world.interpretation_refs
                    if isinstance(ref, str)
                    and ref.startswith('query_interpretation:')]
        self.assertEqual(len(receipts), 1)
        receipt = json.loads(receipts[0].split(':', 1)[1])
        self.assertEqual(receipt['kind'], 'normative_goal_selection')
        self.assertEqual(receipt['selection'], 'existing_goal')
        self.assertEqual(decode(receipt['owner']), world.speaker)

    def test_existing_how_copula_and_count_paths_unchanged(self):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        self.assertEqual(engine.ask('How are you?').get('query_gap'),
                         'wh_meaning_unresolved')
        engine.read_chat([{'id': 't1', 'text': 'I have two cats.',
                           'speaker': 'Learner', 'addressee': 'CEMM'}],
                         source_scope='s65', unit_budget=128)
        answer = self.ask(engine, 'How many cats do I have?', scope='s65')
        self.assertEqual(self.status(answer), 'supported')
        self.assertTrue(answer.get('bindings'))

    def test_plain_modal_still_grounds(self):
        engine, _, _ = self.open_reader('I can log in.', scope='s2')
        semantic = engine.grounding_report(source_scope='s2')['semantic']
        self.assertEqual(semantic['coverage_known_sources'], 1)
        self.assertEqual(semantic['coverage_unknown_sources'], 0)

    def test_simple_state_question_unchanged(self):
        engine, _, _ = self.open_reader('My account is locked.', scope='s3')
        self.assertEqual(self.status(
            self.ask(engine, 'Is my account locked?', scope='s3')), 'supported')

    def test_opposite_values_still_conflict(self):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        for index, text in enumerate(('The account is locked.',
                                      'The account is unlocked.'), start=1):
            engine.read_chat([{'id': f't{index}', 'text': text,
                               'speaker': 'Learner', 'addressee': 'CEMM'}],
                             source_scope='s4', unit_budget=128)
        self.assertEqual(self.status(
            self.ask(engine, 'Is the account locked?', scope='s4')), 'conflict')

    def test_help_imperative_retains_one_atom_and_open_suffix(self):
        engine, _, row = self.open_reader(
            'Please help me get back into my account.', scope='s20')
        root = decode(row['refined_root'])
        self.assertEqual(sum(part.predicate == 'help' for part in atoms(root)), 1)
        self.assertTrue(any(
            part.predicate == 'unresolved_fragment'
            and 'get back into my account' in dict(part.roles).get('surface', '')
            for part in atoms(root)))
        self.assertFalse(any(
            part.predicate == 'isa'
            and dict(part.roles).get('kind') == Ref('get back', 'kind')
            for part in atoms(root)))

    def test_known_open_frame_keeps_declared_roles_at_marked_suffix(self):
        engine, _, row = self.open_reader(
            'I opened the door with the key.', scope='s21')
        root = decode(row['refined_root'])
        opens = [part for part in atoms(root) if part.predicate == 'open']
        self.assertTrue(opens)
        self.assertEqual(set(dict(opens[0].roles)), {'subject', 'object'})
        self.assertFalse(any('instrument' in dict(part.roles)
                             for part in atoms(root)))
        self.assertFalse(any(part.predicate in {'has', 'owner'}
                             for part in atoms(root)))

    def test_unattested_marked_operand_stays_open(self):
        engine, _, row = self.open_reader(
            'I opened the door with the flux capacitor.', scope='s22')
        root = decode(row['refined_root'])
        self.assertTrue(any(part.predicate == 'open' for part in atoms(root)))
        marked = [part for part in atoms(root)
                  if part.predicate == 'marked_argument']
        self.assertTrue(marked)
        self.assertEqual(dict(marked[0].roles).get('marker'), 'with')
        value = dict(marked[0].roles).get('value')
        if isinstance(value, Atom):
            self.assertEqual(value.predicate, 'unresolved_nominal')
        else:
            # An unattested bare label stays a hypothesis, not a taxonomy fact.
            self.assertIsInstance(value, Ref)
            self.assertEqual(value.sort, 'kind')
            self.assertNotIn(value.name, engine.w.seed['kinds'])
            self.assertNotIn(value, engine.w.kind_edges())

    def test_unfamiliar_passive_retains_open_action_without_seed_frame(self):
        engine, _, row = self.open_reader(
            'I was charged twice for order 1234.', scope='s23')
        root = decode(row['refined_root'])
        self.assertTrue(any(isinstance(part, Form) and part.op == 'past'
                            for part in walk(root)))
        actions = [part for part in atoms(root)
                   if part.predicate == 'unresolved_action']
        self.assertTrue(actions)
        roles = dict(actions[0].roles)
        self.assertEqual(roles.get('surface'), 'charged')
        self.assertIn('patient', roles)
        self.assertIn('modifier', roles)
        attachment = roles.get('attachment')
        self.assertIsInstance(attachment, Atom)
        self.assertEqual(attachment.predicate, 'marked_argument')
        self.assertEqual(dict(attachment.roles).get('marker'), 'for')
        self.assertEqual(dict(roles['modifier'].roles).get('surface'), 'twice')
        self.assertFalse(any(part.predicate == 'charge'
                             for part in atoms(root)))
        self.assertFalse(any(
            isinstance(value, Ref) and value.sort == 'entity'
            and '1234' in value.name
            for part in atoms(root) for _, value in part.roles))

    def test_modal_reset_keeps_from_span_outside_password_object(self):
        engine, _, row = self.open_reader(
            'Customers can reset their password from the security page.',
            scope='s24')
        root = decode(row['refined_root'])
        resets = [part for part in atoms(root) if part.predicate == 'reset']
        self.assertTrue(resets)
        self.assertTrue(any(isinstance(value, Ref) and value.name == 'customer'
                            for part in resets for _, value in part.roles))
        for part in resets:
            obj = dict(part.roles).get('object')
            self.assertIsNotNone(obj)
            self.assertNotIn('from', str(dict(obj.roles).get('surface', '')))
            self.assertNotIn('security page', str(dict(obj.roles).get('surface', '')))
        marked = [part for part in atoms(root)
                  if part.predicate == 'marked_argument']
        self.assertTrue(marked)
        self.assertEqual(dict(marked[0].roles).get('marker'), 'from')

    def test_negated_modal_open_action_stays_inside_envelope(self):
        engine, _, row = self.open_reader(
            'I cannot open the door with the key.', scope='s25')
        root = decode(row['refined_root'])
        opens = [part for part in atoms(root) if part.predicate == 'open']
        self.assertTrue(opens)
        def envelope(part):
            return ((isinstance(part, Form) and part.op == 'not')
                    or (isinstance(part, Atom)
                        and part.predicate in {'modal_unspecified', 'capable',
                                               'possible', 'permitted'}))
        for part in opens:
            self.assertTrue(contained(root, part, envelope),
                            'an open action escaped its negation/modal owner')

    def test_quoted_open_action_has_no_top_level_marked_argument(self):
        engine, _, row = self.open_reader(
            'Dana said "I opened the door with the flux capacitor."', scope='s26')
        root = decode(row['refined_root'])
        says = [part for part in atoms(root) if part.predicate == 'say']
        self.assertTrue(says)
        fragments = [part for part in atoms(root)
                     if part.predicate == 'unresolved_fragment'
                     and 'with the flux capacitor' in dict(part.roles).get('surface', '')]
        self.assertTrue(fragments,
                        'the quoted suffix must be retained as an owned open attachment')
        for part in fragments:
            self.assertTrue(contained(root, part, lambda n: n in says),
                            'the quoted suffix escaped its say content')
        marked = [part for part in atoms(root)
                  if part.predicate == 'marked_argument']
        self.assertTrue(marked)
        for part in marked:
            self.assertTrue(contained(root, part, lambda n: n in says),
                            'a marked argument escaped the quotation owner')

    def test_plain_open_action_remains_ordinary_atom(self):
        engine, _, row = self.open_reader('I opened the door.', scope='s27')
        root = decode(row['refined_root'])
        self.assertIsInstance(root, Atom)
        self.assertEqual(root.predicate, 'open')
        self.assertEqual(set(dict(root.roles)), {'subject', 'object'})
        self.assertFalse(any(part.predicate == 'unresolved_fragment'
                             for part in atoms(root)))

    def test_incompatible_known_nominal_is_not_hidden_as_pending(self):
        _, world, g = self.native_grounder()
        person = world.introduce('person', 'person', text='person')
        words = g.tokens('the account with the key')
        # 'account' is a digital object, disjoint from the openable role.
        # A pending nominal must not erase that native incompatibility.
        with self.assertRaises(Gap):
            g.frame_arguments(person, 'open', words,
                              'the account with the key', False, True)

    def test_frontier_operand_does_not_duplicate_existing_binders(self):
        _, world, g = self.native_grounder()
        person = world.introduce('person', 'person', text='person')
        existing = Var('@argument:object', 'entity')
        binders = [(existing, Ref('book', 'kind'))]
        words = g.tokens('a customer')
        value, consumed = g.frontier_operand(
            words, 'a customer', key='recipient', binders=binders, owner=person,
            expected='person', query=False, scoped=True, concept=True,
            as_kind=False)
        self.assertEqual(consumed, len(words))
        self.assertEqual(len(binders), 2)
        self.assertEqual(sum(variable.name == '@argument:recipient'
                             for variable, _ in binders), 1)

    def test_frontier_operand_keeps_distinct_binder_domains_ambiguous(self):
        _, world, g = self.native_grounder()
        person = world.introduce('person', 'person', text='person')
        text = 'a key in the box on the flux capacitor'
        # Two evidenced prefixes decode the same participant variable under
        # different native domains; neither is more recent than the other.
        with self.assertRaises(Gap) as caught:
            g.frontier_operand(g.tokens(text), text, key='object', binders=[],
                               owner=person, expected='entity', query=False,
                               scoped=True, concept=True, as_kind=False)
        self.assertEqual(str(caught.exception),
                         'constituent_frontier_ambiguous')

    def test_possessive_apostrophe_is_not_a_quotation_boundary(self):
        _, _, g = self.native_grounder()
        words = g.tokens("the customer's door with the key")
        cuts = [cut for cut, _ in g.constituent_frontier(words)]
        self.assertIn(5, cuts)
        # A real delimiter still owns its contents.
        quoted = g.tokens('the "door with the key"')
        self.assertNotIn(3, [cut for cut, _ in g.constituent_frontier(quoted)])

    def possession_root(self, text, scope):
        engine, _, row = self.open_reader(text, scope=scope)
        return engine, decode(row['refined_root'])

    def assert_generic_possession(self, engine, root, kind='password',
                                  owner='customer'):
        owned = [part for part in atoms(root) if part.predicate == 'possessed']
        self.assertEqual(len(owned), 1,
                         'generic possession was not retained exactly once')
        roles = dict(owned[0].roles)
        self.assertEqual(roles.get('subject'), Ref(kind, 'kind'))
        self.assertEqual(roles.get('owner'), Ref(owner, 'kind'))
        self.assertFalse(any(part.predicate in {'has', 'owner'}
                             for part in atoms(root)),
                         'generic possession asserted an ownership fact')
        self.assertFalse(any(isinstance(value, Ref) and value.sort == 'entity'
                             and value.name in {kind, owner}
                             for part in atoms(root)
                             for _, value in part.roles),
                         'generic possession introduced an entity')
        self.assertFalse(any(part.predicate == 'has'
                             for _, claim, _ in engine.w.assertions
                             for part in atoms(claim)),
                         'generic possession admitted a has fact')
        labels = {entity.label for entity in engine.w.entities.values()}
        self.assertFalse(labels & {kind, owner},
                         'generic possession introduced a world entity')
        return owned[0]

    def test_generic_plural_possessor_retained_inside_modal(self):
        engine, root = self.possession_root(
            'Customers can reset their password.', 's30')
        owned = self.assert_generic_possession(engine, root)
        self.assertTrue(contained(
            root, owned,
            lambda n: isinstance(n, Atom) and n.predicate == 'modal_unspecified'))

    def test_generic_indefinite_customer_uses_same_possession(self):
        engine, root = self.possession_root(
            'A customer can reset their password.', 's31')
        owned = self.assert_generic_possession(engine, root)
        self.assertTrue(contained(
            root, owned,
            lambda n: isinstance(n, Atom) and n.predicate == 'modal_unspecified'))

    def test_generic_plural_possession_without_modal(self):
        engine, root = self.possession_root('Customers reset their passwords.',
                                            's32')
        self.assert_generic_possession(engine, root)
        self.assertFalse(any(isinstance(n, Atom)
                             and n.predicate == 'modal_unspecified'
                             for n in walk(root)))

    def test_generic_plural_possession_preserves_outer_negation(self):
        engine, root = self.possession_root(
            'Customers cannot reset their password.', 's33')
        owned = self.assert_generic_possession(engine, root)
        self.assertTrue(contained(
            root, owned, lambda n: isinstance(n, Form) and n.op == 'not'))
        modal = [part for part in atoms(root)
                 if part.predicate == 'modal_unspecified']
        self.assertTrue(modal)
        self.assertTrue(all(
            contained(root, part, lambda n: isinstance(n, Form) and n.op == 'not')
            for part in modal),
            'the negation must remain outside the modal, not inside it')

    def test_plural_possessor_without_antecedent_stays_unresolved(self):
        _, world, g = self.native_grounder()
        with self.assertRaises(Gap) as caught:
            g.possessive(g.tokens('their password'), 'their password',
                         expected='entity', query=False, allow_new=True)
        self.assertEqual(str(caught.exception), 'plural_possessor_unresolved')
        self.assertFalse(any(part.predicate == 'possessed'
                             for _, claim, _ in world.assertions
                             for part in atoms(claim)))

    def test_their_password_without_antecedent_stays_unresolved(self):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        result = engine.read_chat(
            [{'id': 't1', 'text': 'Their password is wrong.',
              'speaker': 'Learner', 'addressee': 'CEMM'}],
            source_scope='s35', unit_budget=128)
        for row in result['partial_sources']:
            root = decode(row['refined_root'])
            self.assertFalse(any(part.predicate == 'possessed'
                                 and dict(part.roles).get('owner') is not None
                                 for part in atoms(root)))
        self.assertFalse(any(part.predicate == 'possessed'
                             for _, claim, _ in engine.w.assertions
                             for part in atoms(claim)))
        unit = result['documents'][0]['units'][0]
        self.assertIn('plural_possessor_unresolved',
                      [gap['reason'] for gap in unit['gaps']])

    def test_entity_owner_is_not_coerced_into_a_generic_kind(self):
        _, _, row = self.open_reader('Dana can reset their password.',
                                     scope='s34')
        root = decode(row['refined_root'])
        self.assertFalse(any(part.predicate == 'possessed'
                             for part in atoms(root)))
        self.assertFalse(any(isinstance(value, Ref) and value.sort == 'kind'
                             and value.name in {'dana', 'customer'}
                             for part in atoms(root)
                             for _, value in part.roles))
        self.assertTrue(any(part.predicate == 'unresolved_fragment'
                            for part in atoms(root)))

    def test_two_generic_antecedents_are_ambiguous_not_recent(self):
        _, world, g = self.native_grounder()
        world.generic_antecedents = [Ref('admin', 'kind'),
                                     Ref('customer', 'kind')]
        with self.assertRaises(Gap) as caught:
            g.possessive(g.tokens('their password'), 'their password',
                         expected='entity', query=False, allow_new=True)
        self.assertEqual(str(caught.exception), 'ambiguous_generic_possessor')

    def test_unique_generic_antecedent_reuses_relational_bind(self):
        _, world, g = self.native_grounder()
        customer = Ref('customer', 'kind')
        world.generic_antecedents = {customer}
        value = g.possessive(g.tokens('their amount'), 'their amount',
                             expected='entity', query=False, allow_new=True)
        self.assertIsInstance(value, Atom)
        self.assertEqual(value.predicate, 'property_of')
        self.assertEqual(dict(value.roles).get('subject'), customer)
        self.assertEqual(dict(value.roles).get('property'),
                         Ref('amount', 'kind'))

    def test_its_generic_antecedent_override_is_restored(self):
        _, world, g = self.native_grounder()
        entity = world.introduce('thing', 'thing', text='thing')
        world.meaning_focus = entity
        customer = Ref('customer', 'kind')
        world.generic_antecedents = {customer}
        value = g.possessive(g.tokens('its amount'), 'its amount',
                             expected='entity', query=False, allow_new=True)
        self.assertIsInstance(value, Atom)
        self.assertEqual(value.predicate, 'property_of')
        self.assertEqual(dict(value.roles).get('subject'), customer)
        self.assertEqual(dict(value.roles).get('property'),
                         Ref('amount', 'kind'))

    def test_our_possessor_does_not_bind_the_matrix_subject(self):
        _, root = self.possession_root('Customers can reset our password.',
                                       's36')
        self.assertFalse(any(
            part.predicate == 'possessed'
            and dict(part.roles).get('owner') == Ref('customer', 'kind')
            for part in atoms(root)))
        owners = [dict(part.roles)['owner'] for part in atoms(root)
                  if part.predicate == 'possessed']
        self.assertTrue(owners)
        self.assertTrue(all(owner.predicate == 'collection'
                            for owner in owners))
        members = [dict(member.roles)['subject']
                   for owner in owners for member in atoms(owner)
                   if member.predicate == 'member']
        self.assertEqual(len(members), 2)
        self.assertTrue(any(isinstance(member, Ref)
                            and member.sort == 'entity' for member in members))
        self.assertEqual([member for member in members
                          if isinstance(member, Ref) and member.sort == 'kind'],
                         [Ref('person', 'kind')])

    def test_we_possessor_stays_unresolved_without_a_group_entity(self):
        _, root = self.possession_root('We can reset our password.', 's37')
        owned = [part for part in atoms(root) if part.predicate == 'possessed']
        self.assertTrue(owned)
        # Membership is explicit for the speaker and otherwise unresolved;
        # no group entity is invented for WE.
        members = [dict(member.roles)['subject']
                   for item in owned for member in atoms(dict(item.roles)['owner'])
                   if member.predicate == 'member']
        self.assertEqual(len(members), 2)
        self.assertTrue(any(isinstance(member, Ref)
                            and member.sort == 'entity' for member in members))
        self.assertEqual([member for member in members
                          if isinstance(member, Ref) and member.sort == 'kind'],
                         [Ref('person', 'kind')])
        self.assertFalse(any(isinstance(value, Ref) and value.sort == 'kind'
                             and value.name in {'we', 'group', 'customer'}
                             for part in atoms(root)
                             for _, value in part.roles))

    def test_their_own_branch_leaves_marked_suffix_to_frontier(self):
        _, root = self.possession_root(
            'Customers can reset their own password in the app.', 's38')
        owned = [part for part in atoms(root) if part.predicate == 'possessed']
        self.assertEqual(len(owned), 1)
        roles = dict(owned[0].roles)
        self.assertEqual(roles.get('subject'), Ref('password', 'kind'))
        self.assertEqual(roles.get('owner'), Ref('customer', 'kind'))
        marked = [part for part in atoms(root)
                  if part.predicate == 'marked_argument']
        self.assertTrue(marked)
        self.assertEqual(dict(marked[0].roles).get('marker'), 'in')
        self.assertFalse(contained(root, marked[0], lambda n: n is owned[0]))

    def test_marker_suffix_stays_outside_generic_possession(self):
        _, root = self.possession_root(
            'Customers can reset their password to continue.', 's39')
        owned = [part for part in atoms(root) if part.predicate == 'possessed']
        self.assertEqual(len(owned), 1)
        marked = [part for part in atoms(root)
                  if part.predicate == 'marked_argument']
        self.assertTrue(marked)
        self.assertEqual(dict(marked[0].roles).get('marker'), 'to')
        self.assertFalse(contained(root, marked[0], lambda n: n is owned[0]))

    def test_causal_generic_antecedent_completes_possession(self):
        _, root = self.possession_root(
            'Customers wait because their amount is ten.', 's40')
        properties = [part for part in atoms(root)
                      if part.predicate == 'property_of']
        self.assertTrue(properties)
        self.assertEqual(dict(properties[0].roles).get('subject'),
                         Ref('customer', 'kind'))
        self.assertEqual(dict(properties[0].roles).get('property'),
                         Ref('amount', 'kind'))

    def test_attributed_content_does_not_inherit_generic_antecedents(self):
        _, root = self.possession_root(
            'Customers wait because Dana said their amount is ten.', 's41')
        self.assertTrue(any(part.predicate == 'say' for part in atoms(root)))
        self.assertFalse(any(
            part.predicate == 'property_of'
            and dict(part.roles).get('subject') == Ref('customer', 'kind')
            for part in atoms(root)))

    def test_quoted_content_does_not_inherit_generic_antecedents(self):
        _, root = self.possession_root(
            'Customers wait because Dana said "their amount is ten".', 's42')
        self.assertTrue(any(part.predicate == 'say' for part in atoms(root)))
        self.assertFalse(any(
            part.predicate == 'property_of'
            and dict(part.roles).get('subject') == Ref('customer', 'kind')
            for part in atoms(root)))

    def test_prior_unit_generic_subject_does_not_leak(self):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        result = engine.read_chat(
            [{'id': 't1',
              'text': 'Customers can reset it. Their password is wrong.',
              'speaker': 'Learner', 'addressee': 'CEMM'}],
            source_scope='s43', unit_budget=128)
        unit = result['documents'][0]['units'][1]
        self.assertIn('plural_possessor_unresolved',
                      [gap['reason'] for gap in unit['gaps']])
        self.assertFalse(any(
            part.predicate == 'possessed'
            for row in result['partial_sources']
            for part in atoms(decode(row['refined_root']))))

    # The frozen realistic login email. It never identifies its sender as a
    # customer: a customer reference has to be actual source evidence, never a
    # default supplied by the question.
    REALISTIC_EMAIL = (
        'Hi support, I cannot log in to my account. I tried to reset my password '
        'twice from the security page, but the page shows an error after I enter '
        'my email address. I am using the browser on my phone. My account is '
        'probably locked now. Please help me get back into my account.')

    def native_reference_world(self):
        engine, world, g = self.native_grounder()
        world.active_episode_start = -1
        world.active_reference_horizon = world.step + 1
        return engine, world, g

    def retain_reference_source(self, world, root, text='source'):
        trace = world.trace(text, 'source_meaning')
        source = 'reading:test:' + str(len(world.active_roots))
        world.active_roots[source] = {'root': root,
                                      'trace': trace, 'source': text}
        return source, trace

    def assert_no_problem_evidence(self, world):
        self.assertFalse(any(
            part.predicate == 'has'
            and Ref('customer', 'kind') in dict(part.roles).values()
            and Ref('problem', 'kind') in dict(part.roles).values()
            for _, claim, _ in world.assertions for part in atoms(claim)),
            'the query must not install has(customer, problem)')

    def test_realistic_email_retains_no_customer_classification(self):
        # The unchanged email has no customer classification at all. This is
        # the source-authoritative state; the reference below may not invent
        # one, and no problem evidence exists.
        engine, result, _ = self.open_reader(self.REALISTIC_EMAIL, scope='s50')
        world = result['reader'].base
        classifications = [
            dict(part.roles)
            for record in world.active_roots.values()
            for part in atoms(record['root'])
            if isinstance(part, Atom) and part.predicate == 'isa'
            and getattr(dict(part.roles).get('kind'), 'name', None) == 'customer']
        self.assertEqual(classifications, [])
        answer = self.ask(engine, "What is the customer's problem?", scope='s50')
        self.assertEqual(answer.get('query_gap'), 'missing_reference:customer')
        self.assertNotEqual(self.status(answer), 'supported')
        self.assert_no_problem_evidence(world)

    def test_customer_identification_leaves_the_problem_open(self):
        # With an explicit source identification, the customer reference can
        # resolve, but the problem/goal model remains open and nothing is
        # asserted about the customer's problem.
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        result = engine.read_chat([
            {'id': 't1', 'text': 'I am a customer.',
             'speaker': 'Learner', 'addressee': 'CEMM'},
            {'id': 't2', 'text': self.REALISTIC_EMAIL,
             'speaker': 'Learner', 'addressee': 'CEMM'}],
            source_scope='s51', unit_budget=128)
        world = result['reader'].base
        speaker = next(entity.ref for entity in world.entities.values()
                       if entity.label == 'learner')
        self.assertTrue(any(
            isinstance(part, Atom) and part.predicate == 'isa'
            and dict(part.roles).get('subject') == speaker
            and dict(part.roles).get('kind') == Ref('customer', 'kind')
            for _, claim, _ in world.assertions for part in atoms(claim)))
        answer = self.ask(engine, "What is the customer's problem?", scope='s51')
        self.assertEqual(answer.get('query_gap'), 'missing_possession')
        self.assertNotEqual(self.status(answer), 'supported')
        self.assert_no_problem_evidence(world)

    def test_retained_positive_classification_supplies_query_reference(self):
        engine, world, g = self.native_reference_world()
        self.addCleanup(engine.close)
        speaker = world.introduce('speaker', 'person', text='speaker')
        source, trace = self.retain_reference_source(
            world, atom('isa', subject=speaker, kind=Ref('customer', 'kind')),
            'I am a customer.')
        value = g.np(g.tokens('the customer'), 'the customer',
                     query=True, allow_new=False)
        self.assertEqual(value, speaker)
        decision = world.active_decisions[world.input_id][-1]
        self.assertEqual(decision['basis'], 'classified_subject')
        self.assertEqual(decision['source_address'], ['subject'])
        self.assertEqual(decision['target_category'], 'customer')
        self.assertTrue(decision['reference_open'])
        self.assertIs(decision['matrix'], False)
        self.assertFalse(decision['generic'])
        self.assertEqual(decision['classification_address'], [])
        self.assertEqual(decision['classification_kind'], 'customer')
        self.assertIn(trace, decision['dependencies'])
        self.assertTrue(concept_reference_current(world, decision))
        # The preferred reference is not a taxonomy edge or an isa admission.
        self.assertFalse(any(
            isinstance(n, Atom) and n.predicate == 'isa'
            and dict(n.roles).get('kind') == Ref('customer', 'kind')
            for _, n, _ in world.assertions))
        self.assertFalse(any(
            parent == Ref('customer', 'kind')
            for parent, _ in world.kind_edges().get(speaker, ())))
        # Withdrawal of the owning source invalidates the preference.
        del world.active_roots[source]
        self.assertFalse(concept_reference_current(world, decision))

    def test_pending_classified_subject_uses_only_its_identity(self):
        engine, world, g = self.native_reference_world()
        self.addCleanup(engine.close)
        identity = Ref('account holder', 'kind')
        pending = atom('unresolved_nominal', identity=identity,
                       head=Ref('holder', 'kind'), surface='holder',
                       expected=Ref('person', 'kind'), conceptual=True)
        self.retain_reference_source(
            world, atom('isa', subject=pending, kind=Ref('customer', 'kind')),
            'The holder is a customer.')
        # A pending identity is a category: a definite NP may use it only
        # under an explicit generic request.
        value = g.np(g.tokens('the customer'), 'the customer', query=True,
                     subject=True, as_kind=True, allow_new=False)
        self.assertEqual(value, identity)
        decision = world.active_decisions[world.input_id][-1]
        self.assertEqual(decision['basis'], 'classified_subject')
        self.assertEqual(decision['source_address'], ['subject', 'identity'])
        self.assertTrue(decision['reference_open'])
        self.assertTrue(decision['generic'])
        self.assertIs(decision['matrix'], True)

    def test_scoped_classifications_do_not_supply_query_reference(self):
        for name in ('negated', 'quoted', 'conditional'):
            with self.subTest(scope=name):
                engine, world, g = self.native_reference_world()
                self.addCleanup(engine.close)
                speaker = world.introduce('speaker', 'person', text='speaker')
                other = world.introduce('dana', 'person', text='Dana')
                classified = atom('isa', subject=speaker,
                                  kind=Ref('customer', 'kind'))
                root = {
                    'negated': Form('not', (classified,)),
                    'quoted': atom('say', subject=other, content=classified),
                    'conditional': Form('if', (
                        classified,
                        atom('reset', subject=speaker,
                             object=Ref('password', 'kind')))),
                }[name]
                self.retain_reference_source(world, root, name)
                with self.assertRaises(Gap) as caught:
                    g.np(g.tokens('the customer'), 'the customer',
                         query=True, allow_new=False)
                self.assertEqual(str(caught.exception),
                                 'missing_reference:customer')

    def test_denied_classification_does_not_supply_query_reference(self):
        engine, world, g = self.native_reference_world()
        self.addCleanup(engine.close)
        speaker = world.introduce('speaker', 'person', text='speaker')
        classified = atom('isa', subject=speaker,
                          kind=Ref('customer', 'kind'))
        self.retain_reference_source(
            world, Form('and', (classified, Form('not', (classified,)))),
            'I am a customer, but I am not a customer.')
        with self.assertRaises(Gap) as caught:
            g.np(g.tokens('the customer'), 'the customer',
                 query=True, allow_new=False)
        self.assertEqual(str(caught.exception), 'missing_reference:customer')
        self.assertFalse(any(
            d.get('basis') == 'classified_subject'
            for d in world.active_decisions.get(world.input_id, ())))

    def test_incompatible_classified_subject_is_not_a_query_reference(self):
        engine, world, g = self.native_reference_world()
        self.addCleanup(engine.close)
        speaker = world.introduce('speaker', 'person', text='speaker')
        self.retain_reference_source(
            world, atom('isa', subject=speaker, kind=Ref('customer', 'kind')),
            'I am a customer.')
        with self.assertRaises(Gap) as caught:
            g.np(g.tokens('the customer'), 'the customer', expected='container',
                 query=True, allow_new=False)
        self.assertEqual(str(caught.exception), 'missing_reference:customer')

    def test_two_customer_classifications_remain_guarded_alternatives(self):
        engine, world, g = self.native_reference_world()
        self.addCleanup(engine.close)
        speaker = world.introduce('speaker', 'person', text='speaker')
        dana = world.introduce('dana', 'person', text='Dana')
        self.retain_reference_source(
            world, atom('isa', subject=speaker, kind=Ref('customer', 'kind')),
            'I am a customer.')
        self.retain_reference_source(
            world, atom('isa', subject=dana, kind=Ref('customer', 'kind')),
            'Dana is a customer.')
        value = g.np(g.tokens('the customer'), 'the customer',
                     query=True, allow_new=False)
        self.assertIn(value, {speaker, dana})
        decision = world.active_decisions[world.input_id][-1]
        self.assertEqual(decision['basis'], 'classified_subject')
        self.assertEqual(decision['number'], 'singular')
        self.assertIs(decision['matrix'], False)
        self.assertEqual(len(decision['alternatives']), 2)
        self.assertTrue(decision['reference_open'])
        self.assertTrue(concept_reference_current(world, decision))

    def test_plural_definite_over_two_customers_is_ambiguous(self):
        engine, world, g = self.native_reference_world()
        self.addCleanup(engine.close)
        speaker = world.introduce('speaker', 'person', text='speaker')
        dana = world.introduce('dana', 'person', text='Dana')
        self.retain_reference_source(
            world, atom('isa', subject=speaker, kind=Ref('customer', 'kind')),
            'I am a customer.')
        self.retain_reference_source(
            world, atom('isa', subject=dana, kind=Ref('customer', 'kind')),
            'Dana is a customer.')
        with self.assertRaises(Gap) as caught:
            g.np(g.tokens('the customers'), 'the customers',
                 query=True, allow_new=False)
        self.assertEqual(str(caught.exception),
                         'plural_concept_reference_ambiguous')
        self.assertEqual(len(caught.exception.detail['candidates']), 2)

    def test_definite_kind_referent_requires_generic_request(self):
        engine, world, g = self.native_reference_world()
        self.addCleanup(engine.close)
        self.retain_reference_source(
            world, atom('isa', subject=Ref('dog', 'kind'),
                        kind=Ref('animal', 'kind')), 'Dogs are animals.')
        # A definite NP asks for an individual; a classified category is not
        # silently used as one.
        with self.assertRaises(Gap) as caught:
            g.np(g.tokens('the animal'), 'the animal',
                 query=True, allow_new=False)
        self.assertEqual(str(caught.exception), 'missing_reference:animal')
        # An explicit generic request may retrieve the category, recorded as
        # generic in the same decision.
        value = g.np(g.tokens('the animal'), 'the animal', query=True,
                     subject=True, as_kind=True, allow_new=False)
        self.assertEqual(value, Ref('dog', 'kind'))
        decision = world.active_decisions[world.input_id][-1]
        self.assertEqual(decision['basis'], 'classified_subject')
        self.assertTrue(decision['generic'])
        self.assertTrue(decision['reference_open'])

    def test_generic_classified_reference_survives_reselection(self):
        # A dirty generic reference is re-evaluated with the same generic
        # request. Reselecting it as a non-generic definite NP would reject the
        # valid kind and overwrite the decision with unresolved_reference.
        from nucleus.attention_queue import ActiveAttention
        engine, world, g = self.native_reference_world()
        self.addCleanup(engine.close)
        source = 'reading:test:0'
        world.input_id = source
        trace = world.trace('Dogs are animals.', 'source_meaning')
        world.active_roots[source] = {
            'root': atom('isa', subject=Ref('dog', 'kind'),
                         kind=Ref('animal', 'kind')),
            'trace': trace, 'source': 'Dogs are animals.'}
        value = g.np(g.tokens('the animal'), 'the animal', query=True,
                     subject=True, as_kind=True, allow_new=False)
        self.assertEqual(value, Ref('dog', 'kind'))
        decision = world.active_decisions[source][-1]
        self.assertTrue(decision['generic'])
        # Make the returned value the exact construction occurrence.
        world.active_roots[source]['root'] = atom(
            'isa', subject=value, kind=Ref('animal', 'kind'))
        decision['_construction_ref'] = value
        attention = ActiveAttention()
        attention.register_references(
            world, source, world.active_roots[source]['root'], trace)
        key = next(iter(attention.targets))
        self.assertTrue(attention.targets[key]['recipe']['generic'])
        attention.pending[key] = None
        attention.drain(world, 1)
        current = world.active_decisions[source][0]
        self.assertEqual(decode(current['selected']), Ref('dog', 'kind'))
        self.assertNotEqual(current.get('status'), 'unresolved_reference')
        self.assertTrue(attention.reference_status.get(key))

    def test_definite_named_category_keeps_surface_identity(self):
        # An exact source label is ordinary surface identity, not an inferred
        # type, so a non-generic definite NP may still reuse it.
        engine, world, g = self.native_reference_world()
        self.addCleanup(engine.close)
        self.retain_reference_source(
            world, atom('login', subject=Ref('customer', 'kind')),
            'The customer logs in.')
        value = g.np(g.tokens('the customer'), 'the customer',
                     query=True, allow_new=False)
        self.assertEqual(value, Ref('customer', 'kind'))
        decision = world.active_decisions[world.input_id][-1]
        self.assertEqual(decision['basis'], 'exact_identity')

    def test_classification_address_rewrite_invalidates_preference(self):
        engine, world, g = self.native_reference_world()
        self.addCleanup(engine.close)
        speaker = world.introduce('speaker', 'person', text='speaker')
        source, _ = self.retain_reference_source(
            world, atom('isa', subject=speaker, kind=Ref('customer', 'kind')),
            'I am a customer.')
        g.np(g.tokens('the customer'), 'the customer',
             query=True, allow_new=False)
        decision = world.active_decisions[world.input_id][-1]
        self.assertTrue(concept_reference_current(world, decision))
        # The subject address is untouched; only the owned classification is
        # rewritten in place. The decision must not survive on the subject
        # occurrence alone.
        world.active_roots[source]['root'] = atom(
            'isa', subject=speaker, kind=Ref('admin', 'kind'))
        self.assertFalse(concept_reference_current(world, decision))

    def test_stale_reference_source_view_does_not_mark_subject(self):
        engine, world, g = self.native_reference_world()
        self.addCleanup(engine.close)
        speaker = world.introduce('speaker', 'person', text='speaker')
        trace = world.trace('The speaker is a customer.', 'source_meaning')
        source = 'reading:test:0'
        world.active_roots[source] = {
            'root': atom('isa', subject=speaker, kind=Ref('customer', 'kind')),
            'trace': trace, 'source': 'The speaker is a customer.'}
        # The dependency trace exists, but the guarded source view it names
        # is no longer retained.
        world.active_decisions[source] = [{
            'kind': 'concept_reference', 'source': source,
            'selected': encode(speaker), 'basis': 'exact_identity',
            'status': 'preferred_hypothesis', 'reference_open': True,
            'dependencies': [trace], 'source_address': ['subject'],
            'alternatives': [{'ref': encode(speaker),
                              'sources': ['reading:test:gone'],
                              'trace': trace, 'basis': 'exact_identity',
                              'address': ['subject'], 'nested': False}],
            'reference_sources': (), 'target_category': None,
            'classification_address': None, 'classification_kind': None}]
        with self.assertRaises(Gap) as caught:
            g.np(g.tokens('the customer'), 'the customer',
                 query=True, allow_new=False)
        self.assertEqual(str(caught.exception), 'missing_reference:customer')

    def test_qualified_nonoccurrence_classification_supplies_preference(self):
        engine, world, g = self.native_reference_world()
        self.addCleanup(engine.close)
        speaker = world.introduce('speaker', 'person', text='speaker')
        self.retain_reference_source(
            world, atom('qualified', occurrence=False,
                        content=atom('isa', subject=speaker,
                                     kind=Ref('customer', 'kind'))),
            'I am a customer.')
        value = g.np(g.tokens('the customer'), 'the customer',
                     query=True, allow_new=False)
        self.assertEqual(value, speaker)
        decision = world.active_decisions[world.input_id][-1]
        self.assertEqual(decision['basis'], 'classified_subject')
        self.assertEqual(decision['source_address'], ['content', 'subject'])
        self.assertEqual(decision['classification_address'], ['content'])
        self.assertTrue(decision['reference_open'])
        self.assertTrue(concept_reference_current(world, decision))

    def test_disputed_prior_reference_blocks_query_pronoun(self):
        # Deliberate choice: query mode does not fall through to another
        # antecedent when the prior 'it' reference is disputed. No independent
        # current evidence selects a different identity, so falling through
        # would expose a withdrawn choice as current instead of reporting the
        # dependency as unresolved.
        engine, world, g = self.native_reference_world()
        self.addCleanup(engine.close)
        speaker = world.introduce('speaker', 'person', text='speaker')
        trace = world.trace('Earlier source.', 'source_meaning')
        source = 'reading:test:0'
        world.active_roots[source] = {
            'root': atom('login', subject=speaker),
            'trace': trace, 'source': 'Earlier source.'}
        world.active_decisions[source] = [{
            'kind': 'concept_reference', 'source': source,
            'selected': encode(speaker), 'basis': 'exact_identity',
            'matrix': True, 'reference_open': True,
            'dependencies': ['missing:trace']}]
        with self.assertRaises(Gap) as caught:
            g.np(g.tokens('it'), 'it', query=True, subject=True,
                 allow_new=False)
        self.assertEqual(str(caught.exception),
                         'concept_reference_dependency_disputed')

    def test_stale_classification_guard_does_not_mark_subject(self):
        # A separate positive occurrence of the same identity must not borrow
        # the classification basis from an isa occurrence whose own guard is
        # stale. The stale classification is not a usable reference source.
        engine, world, g = self.native_reference_world()
        self.addCleanup(engine.close)
        identity = Ref('account holder', 'kind')
        pending = atom('unresolved_nominal', identity=identity,
                       head=Ref('holder', 'kind'), surface='holder',
                       expected=Ref('person', 'kind'), conceptual=True)
        old_trace = world.trace('The holder is a customer.', 'source_meaning')
        old_source = 'reading:test:0'
        world.active_roots[old_source] = {
            'root': atom('isa', subject=pending, kind=Ref('customer', 'kind')),
            'trace': old_trace, 'source': 'The holder is a customer.'}
        world.active_decisions[old_source] = [{
            'kind': 'concept_reference', 'source': old_source,
            'selected': encode(identity), 'basis': 'attested_inflection',
            'status': 'preferred_hypothesis', 'reference_open': True,
            'dependencies': ['missing:trace'],
            'dependent_occurrences': [
                {'address': ['subject', 'identity'], 'meaning': encode(identity)}]}]
        world.step += 1
        world.active_reference_horizon = world.step + 1
        newer_trace = world.trace('The holder logs in.', 'source_meaning')
        world.active_roots['reading:test:1'] = {
            'root': atom('login', subject=identity),
            'trace': newer_trace, 'source': 'The holder logs in.'}
        with self.assertRaises(Gap) as caught:
            g.np(g.tokens('the customer'), 'the customer',
                 query=True, allow_new=False)
        self.assertEqual(str(caught.exception), 'missing_reference:customer')
        self.assertFalse(any(
            d.get('basis') == 'classified_subject'
            for d in world.active_decisions.get(world.input_id, ())))

    def test_withdrawn_customer_source_invalidates_query_preference(self):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        engine.read_chat([
            {'id': 't1', 'text': 'I am a customer.',
             'speaker': 'Learner', 'addressee': 'CEMM'},
            {'id': 't2', 'text': self.REALISTIC_EMAIL,
             'speaker': 'Learner', 'addressee': 'CEMM'}],
            source_scope='s52', unit_budget=128)
        before = self.ask(engine, "What is the customer's problem?", scope='s52')
        self.assertEqual(before.get('query_gap'), 'missing_possession')
        engine.revise_chat('s52', 't1', None)
        after = self.ask(engine, "What is the customer's problem?", scope='s52')
        self.assertEqual(after.get('query_gap'), 'missing_reference:customer')
        self.assertNotEqual(self.status(after), 'supported')

    def test_discarded_marked_operand_is_a_world_transaction(self):
        _, world, g = self.native_grounder()
        subject = world.introduce('person', 'person', text='subject')
        world.speaker = subject
        world.conversational_reading = True
        world.modal_operand_scope = True
        def snapshot():
            return (len(world.interpretation_refs), dict(world.entities),
                    set(world.claims), dict(world.holes), len(world.gaps))
        before = snapshot()
        node = g.frame_arguments(subject, 'login', g.tokens('to my account'),
                                 'to my account', False, True, surface='login')
        # The marked operand is grounded, so only the login head is retained;
        # its possession decode may not leak into the committed world.
        self.assertEqual(node.predicate, 'login')
        self.assertEqual(set(dict(node.roles)), {'subject'})
        self.assertEqual(snapshot(), before)


if __name__ == '__main__':
    unittest.main()
