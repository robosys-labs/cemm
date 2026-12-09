"""Conditional participants, directives and clause-initial epistemics.

A condition is an owned assumption: it never becomes a fact, a witness or a
bare state. A directive consequent stays a request under the same guard.
A clause-initial epistemic adverb reuses the native ``possible`` operator over
the complete following clause, with or without its comma. An ``if`` inside
quotation, attribution, negation or a modal body stays inside that owner.
"""
import unittest

from nucleus import Engine
from nucleus.language import unresolved
from nucleus.model import Atom, Form, Ref, Var, decode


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


def forms(node, op):
    return [part for part in walk(node)
            if isinstance(part, Form) and part.op == op]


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


class ConditionalScopeTest(unittest.TestCase):
    def open_reader(self, text, scope='s1'):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        result = engine.read_chat(
            [{'id': 't1', 'text': text, 'speaker': 'Learner',
              'addressee': 'CEMM'}],
            source_scope=scope, unit_budget=128)
        return engine, result, result['partial_sources']

    def ask(self, engine, text, scope=None):
        options = {'speaker': 'Learner', 'addressee': 'CEMM'}
        if scope is not None:
            options['source_scope'] = scope
        return engine.ask(text, **options)

    def status(self, answer):
        return answer.get('native_status', answer.get('status'))

    def test_conditional_question_retains_guarded_goal(self):
        engine, _, _ = self.open_reader('My account is locked.')
        answer = self.ask(engine, 'What should I do if the reset page shows an error?',
                          scope='s1')
        self.assertIsNone(answer.get('query_gap'))
        query = decode(answer['query'])
        described = [part for part in atoms(query)
                     if part.predicate == 'described_part']
        self.assertEqual(len(described), 1)
        fields = dict(described[0].roles)
        goals = [part for part in atoms(fields['content'])
                 if part.predicate == 'goal']
        self.assertEqual(len(goals), 1)
        self.assertTrue(any(isinstance(value, Var) and value.name == 'answer'
                            for _, value in goals[0].roles))
        # The condition is retained separately from the goal, never merged
        # into it or dropped by modal-WH selection.
        self.assertIsInstance(fields['context'], (Atom, Form))
        surfaces = ' '.join(
            str(value) for part in atoms(fields['context'])
            for _, value in part.roles if isinstance(value, str))
        self.assertIn('reset page shows an error', surfaces)
        self.assertNotIn(self.status(answer), {'supported', 'certified'})

    def test_conditional_question_matrix_and_condition_are_distinct(self):
        engine, _, _ = self.open_reader('My account is locked.')
        answer = self.ask(engine, 'What should I do if the reset page shows an error?',
                          scope='s1')
        query = decode(answer['query'])
        described = next(part for part in atoms(query)
                         if part.predicate == 'described_part')
        fields = dict(described.roles)
        self.assertFalse(any(part.predicate == 'goal'
                             for part in atoms(fields['context'])))
        self.assertEqual(self.status(self.ask(engine, 'What should I do?', scope='s1')),
                         'unknown')

    def test_definite_guard_participant_is_bound_not_witnessed(self):
        engine, _, rows = self.open_reader(
            'If the account is probably locked, reset the password.')
        self.assertTrue(rows)
        root = decode(rows[0]['refined_root'])
        conditionals = forms(root, 'if')
        self.assertEqual(len(conditionals), 1)
        condition, _ = conditionals[0].args
        possibilities = forms(condition, 'possible')
        self.assertEqual(len(possibilities), 1)
        states = [part for part in atoms(condition)
                  if part.predicate == 'state'
                  and dict(part.roles).get('dimension') == 'locked']
        self.assertEqual(len(states), 1)
        # The definite participant is a bound variable, not an invented entity.
        self.assertIsInstance(dict(states[0].roles)['subject'], Var)
        outer = forms(root, 'forall')
        self.assertEqual(len(outer), 1)
        self.assertEqual(outer[0].domain, Ref('account', 'kind'))
        self.assertEqual(outer[0].var, dict(states[0].roles)['subject'])
        # A guard is not a fact: the bare locked question stays unknown.
        answer = self.ask(engine, 'Is the account locked?', scope='s1')
        self.assertNotIn(self.status(answer), {'supported', 'denied'})
        self.assertFalse(answer.get('bindings'))
        if answer.get('query') is not None:
            self.assertFalse(any(
                isinstance(value, Var) and value.name.startswith('@conditional:')
                for part in atoms(decode(answer['query']))
                for _, value in part.roles))

    def test_conditional_directive_retains_request_under_guard(self):
        engine, _, rows = self.open_reader(
            'If the account is probably locked, reset the password.')
        root = decode(rows[0]['refined_root'])
        conditional = forms(root, 'if')[0]
        _, consequent = conditional.args
        requests = forms(consequent, 'request')
        self.assertEqual(len(requests), 1)
        action = requests[0].args[0]
        self.assertEqual(action.predicate, 'reset')
        self.assertEqual(dict(action.roles).get('object'), Ref('password', 'kind'))
        # No directive executes: every reset occurrence is the requested
        # action inside the request, never an independent performed event.
        resets = [part for part in atoms(root) if part.predicate == 'reset']
        self.assertTrue(resets)
        for part in resets:
            self.assertTrue(contained(
                root, part, lambda node: isinstance(node, Form)
                and node.op == 'request'))

    def test_clause_initial_epistemic_wraps_complete_clause(self):
        for text in ('Probably the account is locked.',
                     'Probably, the account is locked.'):
            with self.subTest(text=text):
                engine, _, rows = self.open_reader(text)
                self.assertTrue(rows, text)
                root = decode(rows[0]['refined_root'])
                possibilities = forms(root, 'possible')
                self.assertEqual(len(possibilities), 1, text)
                states = [part for part in atoms(possibilities[0])
                          if part.predicate == 'state'
                          and dict(part.roles).get('dimension') == 'locked']
                self.assertEqual(len(states), 1, text)
                self.assertFalse(any(
                    part.predicate == 'unresolved_fragment'
                    and dict(part.roles).get('reason') == 'discourse_address_envelope'
                    for part in atoms(root)), text)
                answer = self.ask(engine, 'Is the account locked?', scope='s1')
                self.assertIsNone(answer.get('query_gap'), text)
                self.assertEqual(self.status(answer), 'unknown', text)

    def test_if_in_quotation_stays_owned(self):
        _, _, rows = self.open_reader(
            'The note says "if the account is locked, reset the password".')
        self.assertTrue(rows)
        root = decode(rows[0]['refined_root'])
        self.assertEqual(root.predicate, 'say')
        content = dict(root.roles)['content']
        self.assertTrue(forms(content, 'if'))
        self.assertFalse(isinstance(root, Form) and root.op == 'if')

    def test_if_in_attribution_stays_owned(self):
        _, _, rows = self.open_reader(
            'I think if the account is locked, you should reset the password.')
        self.assertTrue(rows)
        root = decode(rows[0]['refined_root'])
        self.assertEqual(root.predicate, 'think')
        self.assertFalse(isinstance(root, Form) and root.op == 'if')

    def test_if_in_negation_stays_owned(self):
        _, _, rows = self.open_reader(
            'It is not true that if the account is locked, the password resets.')
        self.assertTrue(rows)
        root = decode(rows[0]['refined_root'])
        self.assertIsInstance(root, Form)
        self.assertEqual(root.op, 'not')
        self.assertTrue(forms(root, 'if'))

    def test_guarded_wh_without_a_matrix_contract_stays_open(self):
        # wh() may legitimately return None for these matrices. guarded_wh
        # must return None instead of unpacking None or turning it into a Gap.
        engine, _, _ = self.open_reader('My account is locked.')
        for question in (
                'Why should I reset the password if the account is locked?',
                'When should I reset the password if the account is locked?',
                'Why must I reset the password if the account is locked?',
                'What is the account if the password works?'):
            with self.subTest(question=question):
                answer = self.ask(engine, question, scope='s1')
                self.assertIsInstance(answer, dict)
                self.assertEqual(self.status(answer), 'unknown')
                self.assertNotIn(self.status(answer), {'supported', 'denied'})
                query = answer.get('query')
                if query is None:
                    # Not retained as inquiry: the open/unmapped reason is
                    # explicit rather than hidden behind a crash.
                    self.assertIsNotNone(answer.get('query_gap'), question)
                else:
                    self.assertTrue(unresolved(decode(query)), question)

    def test_clause_initial_epistemic_over_a_past_action_is_not_an_occurrence(self):
        _, _, rows = self.open_reader('Probably the admin deleted the file.')
        self.assertTrue(rows)
        root = decode(rows[0]['refined_root'])
        self.assertIsInstance(root, Form)
        self.assertEqual(root.op, 'possible')
        deletes = [part for part in atoms(root) if part.predicate == 'delete']
        self.assertEqual(len(deletes), 1)
        # The past scope stays inside the epistemic operator.
        self.assertTrue(forms(root, 'past'))

    def test_guard_binders_do_not_leak_into_later_units(self):
        engine, _, rows = self.open_reader(
            'If the account is locked, reset the password. The account is broken.')
        self.assertEqual(len(rows), 2)
        roots = [decode(row['refined_root']) for row in rows]
        broken = [part for root in roots for part in atoms(root)
                  if part.predicate == 'state'
                  and dict(part.roles).get('dimension') == 'broken']
        self.assertTrue(broken)
        answer = self.ask(engine, 'Is the account broken?', scope='s1')
        self.assertEqual(self.status(answer), 'supported')
        query = decode(answer['query'])
        # The stale guard binder is not a discourse subject for a later unit.
        self.assertFalse(any(
            isinstance(value, Var) and value.name.startswith('@conditional:')
            for part in atoms(query) for _, value in part.roles))
        # An unrelated later unit is not blocked by a leftover guard scope.
        _, _, rows = self.open_reader(
            'If the account is locked, reset the password. The server is down.',
            scope='s2')
        reasons = [str(dict(part.roles).get('reason', ''))
                   for row in rows for part in atoms(decode(row['refined_root']))
                   if part.predicate == 'unresolved_fragment']
        self.assertFalse(any('conditional_reference_unresolved' in reason
                             for reason in reasons))

    def test_unrelated_definites_in_consequent_are_not_guard_references(self):
        for text, surface in (
                ('If the account is locked, the server is down.', 'server'),
                ('If the account is locked, the password expires.', 'password'),
                ('The server crashes if the account is locked.', 'server'),
                ('If the account is locked or the server is down, the password expires.',
                 'password')):
            with self.subTest(text=text):
                _, _, rows = self.open_reader(text)
                self.assertTrue(rows, text)
                root = decode(rows[0]['refined_root'])
                self.assertTrue(forms(root, 'if'), text)
                reasons = [str(dict(part.roles).get('reason', ''))
                           for part in atoms(root)
                           if part.predicate == 'unresolved_fragment']
                self.assertFalse(any('conditional_reference_unresolved' in reason
                                     for reason in reasons), text)
                surfaces = ' '.join(
                    str(value) for part in atoms(root)
                    for _, value in part.roles if isinstance(value, str))
                self.assertIn(surface, surfaces, text)

    def test_if_in_unowned_quotation_is_not_hoisted(self):
        # The attribution matrix does not establish a specific speaker, but
        # the quoted conditional still stays inside the reported content.
        _, _, rows = self.open_reader(
            'Someone said "if the account is locked, reset the password".')
        self.assertTrue(rows)
        roots = [decode(row['refined_root']) for row in rows]
        for root in roots:
            self.assertFalse(isinstance(root, Form) and root.op == 'if')
        contents = [dict(part.roles).get('content') for root in roots
                    for part in walk(root)
                    if isinstance(part, Atom) and part.predicate == 'say']
        contents = [content for content in contents if content is not None]
        self.assertTrue(any(forms(content, 'if') for content in contents))

    def test_guarded_wh_with_a_matrix_contract_retains_goal_under_binder(self):
        engine, _, _ = self.open_reader('The server is down.')
        answer = self.ask(engine, 'What should I do if the account is locked?',
                          scope='s1')
        self.assertIsNone(answer.get('query_gap'))
        query = decode(answer['query'])
        described = [part for part in atoms(query)
                     if part.predicate == 'described_part']
        self.assertEqual(len(described), 1)
        fields = dict(described[0].roles)
        goals = [part for part in atoms(fields['content'])
                 if part.predicate == 'goal']
        self.assertEqual(len(goals), 1)
        self.assertTrue(any(isinstance(value, Var) and value.name == 'answer'
                            for _, value in goals[0].roles))
        context = fields['context']
        self.assertIsInstance(context, Form)
        self.assertEqual(context.op, 'forall')
        self.assertIsInstance(context.var, Var)
        self.assertEqual(context.domain, Ref('account', 'kind'))
        state = context.args[0]
        self.assertEqual(state.predicate, 'state')
        self.assertEqual(dict(state.roles).get('subject'), context.var)
        # A guard is an assumption: it supplies no answer by itself.
        self.assertEqual(self.status(answer), 'unknown')
        self.assertFalse(answer.get('bindings'))

    def test_if_in_modal_body_is_not_hoisted(self):
        _, _, rows = self.open_reader(
            'You should know if the account is locked.')
        self.assertTrue(rows)
        root = decode(rows[0]['refined_root'])
        self.assertIsInstance(root, Atom)
        self.assertEqual(root.predicate, 'unresolved_fragment')
        fields = dict(root.roles)
        self.assertEqual(fields.get('reason'), 'embedded_interrogative_scope')
        self.assertIsInstance(fields.get('operand'), Atom)
        content = fields.get('content')
        self.assertIsInstance(content, Form)
        self.assertEqual(content.op, 'question')
        self.assertFalse(isinstance(root, Form) and root.op == 'if')


if __name__ == '__main__':
    unittest.main()
