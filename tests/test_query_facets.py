"""Facet construction and fallback controls for ordinary questions.

A modal ``where`` question is the same bounded option/selection adapter as
``how``: the modal owns the decoded action and the facet supplies its own
native selection contract. A copular ``where`` question stays containment.
A ``what + BE`` classification that cannot close continues to clause
decoding instead of letting one open nominal become the whole question.
None of these adapters supplies a place, a request or a participant.
"""
import time
import unittest

from nucleus import Engine
from nucleus.composition import HOW_MODAL_OPTION_LIMIT
from nucleus.language import Grounder
from nucleus.model import Atom, Form, Ref, Var, atom, decode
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


class QueryFacetTest(unittest.TestCase):
    def native_grounder(self):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        world = engine.w.fork()
        world.active_reading = True
        world.operand_activation = True
        world.active_roots = {}
        world.active_decisions = {}
        return engine, world, Grounder(world)

    def open_reader(self, text, scope='s1'):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        engine.read_chat(
            [{'id': 't1', 'text': text, 'speaker': 'Learner',
              'addressee': 'CEMM'}],
            source_scope=scope, unit_budget=128)
        return engine

    def ask(self, engine, question, scope='s1'):
        return engine.ask(question, source_scope=scope,
                          speaker='Learner', addressee='CEMM')

    def status(self, answer):
        return answer.get('native_status', answer.get('status'))

    def test_where_modal_forms_place_selection(self):
        _, _, g = self.native_grounder()
        node, occurrence = g.decode(
            'Where can a customer reset a password?', True)
        self.assertFalse(occurrence)
        self.assertIsInstance(node, Form)
        self.assertEqual(node.op, 'and')
        situations = [part for part in atoms(node)
                      if part.predicate == 'situation']
        self.assertEqual(len(situations), 1)
        situation = situations[0]
        content = dict(situation.roles)['content']
        self.assertEqual(content.predicate, 'modal_unspecified')
        modal = dict(content.roles)
        self.assertEqual(modal['form'], 'can')
        reset = modal['content']
        self.assertEqual(reset.predicate, 'reset')
        roles = dict(reset.roles)
        self.assertEqual(roles['subject'], Ref('customer', 'kind'))
        self.assertEqual(roles['object'], Ref('password', 'kind'))
        qualifiers = [part for part in atoms(node)
                      if part.predicate == 'qualifier']
        self.assertEqual(len(qualifiers), 1)
        fields = dict(qualifiers[0].roles)
        self.assertEqual(fields['kind'], 'place')
        self.assertIsInstance(fields['value'], Var)
        self.assertEqual(fields['value'].name, 'answer')
        # The qualifier belongs to the selected situation, and no place is
        # supplied merely because the question asks for one.
        self.assertEqual(fields['id'], dict(situation.roles)['id'])
        self.assertFalse(any(
            part.predicate in {'in', 'located', 'spatial_topology',
                               'spatial_order'}
            for part in atoms(node)))

    def test_where_copula_keeps_containment_query(self):
        engine = self.open_reader(
            'Customers can reset their password from the security page.')
        answer = self.ask(engine, 'Where is the security page?')
        self.assertIsNone(answer.get('query_gap'))
        query = decode(answer['query'])
        self.assertIsInstance(query, Atom)
        self.assertEqual(query.predicate, 'in')
        roles = dict(query.roles)
        self.assertEqual(roles['subject'], Ref('security page', 'kind'))
        self.assertIsInstance(roles['object'], Var)
        self.assertEqual(roles['object'].name, 'place')
        # Containment is retained, but no location is invented.
        self.assertEqual(self.status(answer), 'unknown')
        self.assertFalse(answer.get('bindings'))
        self.assertFalse(any(
            part.predicate == 'qualifier' and dict(part.roles).get('kind') == 'place'
            for part in atoms(query)))

    def test_what_copula_falls_through_to_clause_decoding(self):
        _, _, g = self.native_grounder()
        node, occurrence = g.decode('What is the customer asking for?', True)
        self.assertFalse(occurrence)
        self.assertIsInstance(node, Atom)
        self.assertEqual(node.predicate, 'unresolved_fragment')
        roles = dict(node.roles)
        self.assertTrue(str(roles.get('reason', '')).startswith('predicate_open:'))
        self.assertEqual(roles.get('subject'), Ref('customer', 'kind'))
        # Only the contiguous post-subject span is owned; the reordered
        # copular trial does not rewrite the source surface.
        self.assertEqual(roles.get('surface'), 'asking for')
        self.assertIn('start', roles)
        self.assertIn('end', roles)
        # The fallback retains an open clause, not a request or an answer.
        self.assertFalse(any(part.predicate in {'request', 'goal'}
                             for part in atoms(node)))
        self.assertFalse(any(isinstance(value, Var) and value.name == 'answer'
                             for part in atoms(node) for _, value in part.roles))

    def test_what_copula_fallback_in_a_reading_scope(self):
        engine = self.open_reader(
            'Hi, I was charged twice for order 1234. Please refund me. Thanks, Dana')
        answer = self.ask(engine, 'What is the customer asking for?')
        self.assertNotEqual(answer.get('query_gap'),
                            'unresolved_nominal:customer asking for')
        self.assertIsNotNone(answer.get('query'))
        query = decode(answer['query'])
        # No request content is synthesized; the source does not prove one.
        self.assertFalse(any(part.predicate in {'request', 'goal'}
                             for part in atoms(query)))
        self.assertFalse(any(part.predicate == 'goal'
                             and dict(part.roles).get('owner') == Ref('learner', 'kind')
                             for part in atoms(query)))
        self.assertNotIn(self.status(answer), {'supported', 'certified'})

    def test_what_copula_retains_waiting_form_child(self):
        # The reordered clause closes to an ``ongoing``/``past`` Form around
        # the open attachment. The owned child, not the Form, supplies the
        # subject and reason; the retained span stays contiguous.
        for question in ('What is the customer waiting for?',
                         'What was the customer waiting for?'):
            _, _, g = self.native_grounder()
            node, occurrence = g.decode(question, True)
            self.assertFalse(occurrence, question)
            self.assertIsInstance(node, Atom, question)
            self.assertEqual(node.predicate, 'unresolved_fragment', question)
            roles = dict(node.roles)
            self.assertEqual(roles.get('subject'), Ref('customer', 'kind'),
                             question)
            self.assertEqual(roles.get('surface'), 'waiting for', question)
            self.assertEqual(roles.get('reason'),
                             'action_attachment_unresolved', question)
            self.assertIn('start', roles, question)
            self.assertIn('end', roles, question)
        # The same reproductions hold in a reading scope.
        engine = self.open_reader(
            'Customers can reset their password from the security page.')
        for question in ('What is the customer waiting for?',
                         'What was the customer waiting for?'):
            answer = self.ask(engine, question)
            self.assertIsNone(answer.get('query_gap'), question)
            query = decode(answer['query'])
            self.assertEqual(dict(query.roles).get('surface'), 'waiting for',
                             question)

    def test_what_copula_rejects_form_with_a_different_inner_subject(self):
        _, _, g = self.native_grounder()
        customer = Ref('customer', 'kind')
        manager = Ref('manager', 'kind')
        child = atom('unresolved_fragment', subject=manager,
                     reason='action_attachment_unresolved', surface='for')
        wrapped = Form('ongoing', (child,))
        # A Form is not assumed to be an Atom: only its exact owned child
        # licenses the span, and another subject is never borrowed.
        self.assertIsNone(g.owned_open_child(wrapped, customer))
        self.assertIs(g.owned_open_child(wrapped, manager), child)
        owned = atom('unresolved_fragment', subject=customer,
                     reason='action_attachment_unresolved', surface='for')
        nested = Form('past', (Form('ongoing', (owned,)),))
        self.assertIs(g.owned_open_child(nested, customer), owned)

    def test_gerund_noun_after_determiner_is_not_a_predicate_cut(self):
        engine = self.open_reader('The building was open.')
        answer = self.ask(engine, 'Was the building open?')
        self.assertIsNone(answer.get('query_gap'))
        self.assertEqual(self.status(answer), 'supported')
        _, _, g = self.native_grounder()
        # "building" stems to "build", but after a determiner it is a noun;
        # the cut that restores the copula is retained.
        self.assertIn(['the', 'building', 'was', 'open'],
                      g.inversion_options(['the', 'building', 'open'], 'was'))

    def test_where_past_copula_keeps_containment(self):
        # Present evidence cannot satisfy an explicit past copula.
        engine = self.open_reader('The cat is in the box.')
        answer = self.ask(engine, 'Where was the cat?')
        self.assertIsNone(answer.get('query_gap'))
        self.assertEqual(self.status(answer), 'unknown')
        query = decode(answer['query'])
        self.assertIsInstance(query, Form)
        self.assertEqual(query.op, 'past')
        self.assertEqual(query.args[0].predicate, 'in')
        # Past evidence is the supported case.
        engine = self.open_reader('The cat was in the box.', scope='s2')
        answer = self.ask(engine, 'Where was the cat?', scope='s2')
        self.assertIsNone(answer.get('query_gap'))
        self.assertEqual(self.status(answer), 'supported')
        self.assertIn('box', engine.render(answer))

    def test_containment_retry_never_flattens_a_predicate_span(self):
        engine = self.open_reader(
            'Customers can reset their password from the security page.')
        flattened = {
            'Where is the customer waiting for?': 'customer waiting for',
            'Where is the customer not waiting for?': 'customer not waiting for',
            'Where is the customer asking for?': 'customer asking for',
            'Where is Dana?': 'dana',
            'Where is for the customer?': 'for customer',
        }
        for question, label in flattened.items():
            answer = self.ask(engine, question)
            query = decode(answer['query']) if answer.get('query') is not None else None
            self.assertFalse(
                any(isinstance(value, Ref) and value.sort == 'kind'
                    and value.name == label
                    for part in atoms(query) for _, value in part.roles)
                if query is not None else False, question)
            self.assertNotIn(self.status(answer), {'supported', 'certified'})
        # The independently owned whole label stays usable.
        kept = self.ask(engine, 'Where is the security page?')
        self.assertIsNone(kept.get('query_gap'))
        self.assertEqual(dict(decode(kept['query']).roles)['subject'],
                         Ref('security page', 'kind'))

    def test_owned_open_child_keeps_scope_and_duplicate_occurrences(self):
        _, _, g = self.native_grounder()
        customer = Ref('customer', 'kind')
        child = atom('unresolved_fragment', subject=customer,
                     reason='action_attachment_unresolved', surface='for')
        member = Var('@member', 'entity')
        # A binder domain is scoped: its content is not a bare owned child.
        scoped = Form('exists', (atom('isa', subject=member,
                                      kind=Ref('customer', 'kind')),),
                      member, child)
        self.assertIsNone(g.owned_open_child(scoped, customer))
        # Negation and possibility keep their own scope too.
        self.assertIsNone(g.owned_open_child(Form('not', (child,)), customer))
        self.assertIsNone(g.owned_open_child(Form('possible', (child,)),
                                             customer))
        # Two occurrences are two obligations even when equal by value.
        self.assertIsNone(g.owned_open_child(Form('and', (child, child)),
                                             customer))
        # An ordinary scope wrapper is transparent enough to find one child.
        self.assertIs(g.owned_open_child(Form('past', (Form('ongoing', (child,)),)),
                                         customer), child)

    def test_truncated_modal_search_records_a_receipt_on_success(self):
        from nucleus.composition import wh
        _, _, g = self.native_grounder()
        question = ('How can a customer reset a password and open a door '
                    'and close a window and move a box and turn a key?')
        original = Grounder.clause
        attempts = []

        def controlled(self, words, text, query=False, **kwargs):
            if text == question and query:
                attempts.append(list(words))
                if len(attempts) == 1:
                    return atom(
                        'modal_unspecified', form='can',
                        content=atom('reset', subject=Ref('customer', 'kind'),
                                     object=Ref('password', 'kind'))), False
                raise Gap('synthetic_later_cut')
            return original(self, words, text, query, **kwargs)

        Grounder.clause = controlled
        try:
            node, occurrence = wh(g, g.tokens(question), question)
        finally:
            Grounder.clause = original
        self.assertFalse(occurrence)
        self.assertTrue(any(
            part.predicate == 'modal_unspecified'
            and dict(part.roles).get('form') == 'can'
            for part in atoms(node)))
        self.assertGreater(len(attempts), 1)
        self.assertIn('query_modal_search:truncated',
                      g.w.interpretation_refs)

    def test_modal_cut_must_keep_the_modal(self):
        _, _, g = self.native_grounder()
        node, _ = g.decode(
            'How should a customer who forgot a password and moved to a '
            'new city and lost a phone reset a password?', True)
        content = next(dict(part.roles)['content'] for part in atoms(node)
                       if part.predicate == 'situation'
                       and dict(part.roles).get('content') != Var('answer', 'meaning'))
        # The modal is the outermost operator, wrapping the main action.
        self.assertEqual(content.predicate, 'modal_unspecified')
        modal = dict(content.roles)
        self.assertEqual(modal['form'], 'should')
        self.assertEqual(modal['content'].predicate, 'reset')
        # A modal that only modifies a restricted subject does not license
        # the question: the main reset would be left without its modal.
        _, _, g = self.native_grounder()
        with self.assertRaises(Gap):
            g.decode('How can a customer who can wait reset a password?', True)

    def test_inversion_never_inserts_auxiliary_after_owned_participle(self):
        _, _, g = self.native_grounder()
        rest = ['the', 'door', 'opened', 'by', 'dana']
        options = g.inversion_options(rest, 'was')
        self.assertIn(['the', 'door', 'was', 'opened', 'by', 'dana'], options)
        for option in options:
            index = option.index('was')
            self.assertFalse(g.participle_owns_predicate(option[index - 1]),
                             f'auxiliary inserted after a participle: {option}')
        self.assertNotIn(['the', 'door', 'opened', 'was', 'by', 'dana'], options)
        # A gerund and a completed form follow the same invariant.
        for participle in ('accessing', 'written', 'helped'):
            self.assertTrue(g.participle_owns_predicate(participle))
            words = ['the', 'form', participle, 'by', 'dana']
            options = g.inversion_options(words, 'was')
            self.assertFalse(any(
                option.index('was') == words.index(participle) + 1
                for option in options))
        # Negative control: an ordinary nominal boundary is still a cut.
        self.assertIn(['the', 'door', 'was', 'open'],
                      g.inversion_options(['the', 'door', 'open'], 'was'))

    def test_modal_candidate_search_is_bounded(self):
        self.assertIsInstance(HOW_MODAL_OPTION_LIMIT, int)
        self.assertGreater(HOW_MODAL_OPTION_LIMIT, 0)
        self.assertLessEqual(HOW_MODAL_OPTION_LIMIT, 8)
        _, _, g = self.native_grounder()
        started = time.perf_counter()
        node, _ = g.decode('Where can a customer reset a password?', True)
        self.assertLess(time.perf_counter() - started, 10.0)
        self.assertTrue(any(
            part.predicate == 'qualifier'
            and dict(part.roles).get('kind') == 'place'
            for part in atoms(node)))
        # Exhausting the shared allowance is an explicit gap, not a hang.
        _, _, g = self.native_grounder()
        started = time.perf_counter()
        with self.assertRaises(Gap) as caught:
            g.decode('Where can zzz open close reset move turn?', True)
        self.assertEqual(str(caught.exception), 'question_work_budget')
        self.assertLess(time.perf_counter() - started, 10.0)

    def test_well_formed_query_without_evidence_stays_unknown(self):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        answer = engine.ask('Where can a customer reset a password?')
        self.assertIsNone(answer.get('query_gap'))
        self.assertEqual(self.status(answer), 'unknown')
        self.assertFalse(answer.get('bindings'))
        query = decode(answer['query'])
        self.assertTrue(any(
            part.predicate == 'qualifier'
            and dict(part.roles).get('kind') == 'place'
            and isinstance(dict(part.roles).get('value'), Var)
            for part in atoms(query)))
        self.assertFalse(any(
            part.predicate in {'in', 'located'}
            for part in atoms(query)))


if __name__ == '__main__':
    unittest.main()
