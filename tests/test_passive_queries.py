"""Addressed passive actions and inquiry-scope possession controls.

A retained passive is one owned interaction, not a lexical sense or an
asserted event. Its patient is addressable through the exact native path that
still owns the frequency/marked-argument guards. A possession question may
describe an owner and a kind without creating a witness or a ``has`` fact.
"""
import unittest

from nucleus import Engine
from nucleus.acquisition import descriptive_observation_parts
from nucleus.model import Atom, Form, Ref, Var, atom, decode
from nucleus.situations import descriptive_addresses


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


def unresolved_actions(node):
    return [part for part in atoms(node) if part.predicate == 'unresolved_action']


class PassiveQueryTest(unittest.TestCase):
    def read(self, text, scope='s1'):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        result = engine.read_chat(
            [{'id': 't1', 'text': text, 'speaker': 'Learner',
              'addressee': 'CEMM'}],
            source_scope=scope, unit_budget=128)
        rows = result.get('partial_sources') or []
        roots = [decode(row.get('refined_root') or row['root'])
                 for row in rows]
        return engine, result, roots

    def ask(self, engine, question, scope='s1'):
        return engine.ask(question, source_scope=scope,
                          speaker='Learner', addressee='CEMM')

    def status(self, answer):
        return answer.get('native_status', answer.get('status'))

    def targets(self, result):
        attention = result['reader'].base.active_attention
        return [(key, attention.targets[key])
                for key in attention.action_keys]

    def target_at(self, result, address):
        found = [target for key, target in self.targets(result)
                 if tuple(key[1]) == tuple(address)]
        self.assertEqual(len(found), 1, f'expected one target at {address}')
        return found[0]

    def test_past_event_voice_open_has_addressed_guarded_target(self):
        engine, result, roots = self.read('I was helped with the form.')
        self.assertEqual(len(roots), 1)
        root = roots[0]
        self.assertIsInstance(root, Form)
        self.assertEqual(root.op, 'past')
        envelope = root.args[0]
        self.assertIsInstance(envelope, Atom)
        fields = dict(envelope.roles)
        self.assertEqual(envelope.predicate, 'unresolved_fragment')
        self.assertEqual(fields.get('reason'), 'event_voice_open')
        action = fields['content']
        self.assertEqual(action.predicate, 'unresolved_action')
        # The exact address survives the past and the voice envelope.
        addressed = dict(descriptive_addresses(root, event_scope=True))
        self.assertEqual(addressed.get((0, 'content')), action)
        target = self.target_at(result, (0, 'content'))
        surface, roles = target['action']
        self.assertEqual(surface, 'helped')
        self.assertIn('patient', roles)
        self.assertNotIn('subject', roles)
        self.assertNotIn('agent', roles)
        # Role addresses stay in the same source coordinate system.
        self.assertEqual(tuple(target['role_addresses']['patient']),
                         (0, 'content', 'patient'))
        self.assertIn('attachment', target['role_addresses'])
        # The interaction guard keeps the owned marked argument.
        guard = target.get('context_guard')
        self.assertIsInstance(guard, Atom)
        self.assertEqual(dict(guard.roles).get('attachment'),
                         dict(action.roles).get('attachment'))

    def test_who_was_helped_selects_patient_not_an_agent(self):
        engine, result, _ = self.read('I was helped with the form.')
        answer = self.ask(engine, 'Who was helped?')
        self.assertIsNone(answer.get('query_gap'))
        query = decode(answer['query'])
        actions = unresolved_actions(query)
        self.assertEqual(len(actions), 1)
        roles = dict(actions[0].roles)
        self.assertIn('patient', roles)
        self.assertIsInstance(roles['patient'], Var)
        self.assertEqual(roles['patient'].name, 'answer')
        self.assertNotIn('subject', roles)
        self.assertNotIn('agent', roles)
        self.assertEqual((answer.get('query_interpretation') or {}).get('role'),
                         'patient')
        # The open interaction is carried as a description, never dropped.
        self.assertTrue(any(part.predicate == 'described_part'
                            for part in atoms(query)))
        # A wh question selects a participant; it is not wrapped in past.
        self.assertFalse(isinstance(query, Form) and query.op == 'past')
        self.assertEqual(answer.get('native_status'), 'supported')
        bindings = answer.get('bindings') or []
        self.assertTrue(bindings)
        retained = dict(self.target_at(result, (0, 'content'))['action'][1])['patient']
        self.assertEqual(decode(bindings[0]['answer']), retained)

    def test_was_i_helped_preserves_past_scope(self):
        engine, _, _ = self.read('I was helped with the form.')
        answer = self.ask(engine, 'Was I helped?')
        self.assertIsNone(answer.get('query_gap'))
        query = decode(answer['query'])
        self.assertIsInstance(query, Form)
        self.assertEqual(query.op, 'past')
        actions = unresolved_actions(query)
        self.assertEqual(len(actions), 1)
        roles = dict(actions[0].roles)
        self.assertIn('patient', roles)
        self.assertNotIn('answer', {v.name for v in roles.values()
                                    if isinstance(v, Var)})
        self.assertNotIn('subject', roles)
        self.assertNotIn('agent', roles)

    def test_who_was_charged_twice_keeps_modifier_and_marked_arguments(self):
        engine, result, roots = self.read('I was charged twice for order 1234.')
        answer = self.ask(engine, 'Who was charged twice?')
        self.assertIsNone(answer.get('query_gap'))
        query = decode(answer['query'])
        self.assertFalse(isinstance(query, Form) and query.op == 'past')
        actions = unresolved_actions(query)
        self.assertEqual(len(actions), 1)
        roles = dict(actions[0].roles)
        self.assertIn('patient', roles)
        self.assertIsInstance(roles['patient'], Var)
        self.assertIn('attachment', roles)
        # Frequency and the marked operand stay in the owned guard even
        # though the action core does not repeat the modifier.
        target = self.target_at(result, (0, 'content'))
        guard = target.get('context_guard')
        guard_roles = dict(guard.roles)
        self.assertIn('modifier', guard_roles)
        self.assertIn('attachment', guard_roles)
        self.assertNotIn('modifier', dict(target['action_core'].roles))
        # The passive surface does not assert the electrical/commercial frame.
        self.assertFalse(any(part.predicate == 'charge'
                             for root in roots for part in atoms(root)))
        self.assertFalse(any(part.predicate == 'charge' for part in atoms(query)))
        # The retained patient is selected; no billing sense is supplied.
        bindings = answer.get('bindings') or []
        self.assertTrue(bindings)
        self.assertEqual(decode(bindings[0]['answer']), guard_roles['patient'])

    def test_two_possible_patients_remain_ambiguous(self):
        # Same participle and same marked operand: only the patient differs.
        # A semantic key that drops the owner would silently choose one.
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        result = engine.read_chat(
            [{'id': 't1', 'text': 'I was helped with the form.',
              'speaker': 'Learner', 'addressee': 'CEMM'},
             {'id': 't2', 'text': 'I was helped with the form.',
              'speaker': 'Dana', 'addressee': 'CEMM'}],
            source_scope='s1', unit_budget=128)
        self.assertGreaterEqual(len(self.targets(result)), 2)
        answer = self.ask(engine, 'Who was helped?')
        self.assertEqual(answer.get('query_gap'), 'symbolic_question_ambiguous')
        self.assertNotIn(self.status(answer), {'supported', 'certified'})

    def test_another_transitive_frame_uses_the_same_patient_contract(self):
        # Structural variant: a different known transitive frame and content
        # words follow the same retained patient path without a new handler.
        engine, result, _ = self.read('I was paid with the card.')
        answer = self.ask(engine, 'Who was paid?')
        self.assertIsNone(answer.get('query_gap'))
        actions = unresolved_actions(decode(answer['query']))
        self.assertEqual(len(actions), 1)
        roles = dict(actions[0].roles)
        self.assertIsInstance(roles.get('patient'), Var)
        self.assertNotIn('subject', roles)
        self.assertNotIn('agent', roles)
        bindings = answer.get('bindings') or []
        self.assertTrue(bindings)
        retained = dict(self.target_at(result, (0, 'content'))['action'][1])['patient']
        self.assertEqual(decode(bindings[0]['answer']), retained)
        # Negative control: an unrelated participle does not borrow the
        # retained owner merely because it is also a transitive frame.
        control = self.ask(engine, 'Who was helped?')
        self.assertIsNotNone(control.get('query_gap'))

    def test_present_passive_attachment_keeps_the_requested_marker(self):
        engine, result, _ = self.read('The package is delivered to Dana.')
        target = self.target_at(result, ('content',))
        retained = dict(target['action'][1])['attachment']
        self.assertEqual(dict(retained.roles).get('marker'), 'to')
        # The marker actually present in the source is the one returned.
        matching = self.ask(engine, 'Who is the package delivered to?')
        self.assertIsNone(matching.get('query_gap'))
        self.assertEqual(matching.get('native_status'), 'supported')
        values = [decode(row['answer'])
                  for row in matching.get('bindings') or []]
        self.assertIn(dict(retained.roles)['value'], values)
        # A different requested marker must not return the TO operand.
        other = self.ask(engine, 'Who is the package delivered by?')
        values = [decode(row['answer']) for row in other.get('bindings') or []]
        self.assertNotIn(retained, values)
        # A past question does not select this present-tense occurrence.
        past_question = self.ask(engine, 'Who was the package delivered to?')
        values = [decode(row['answer'])
                  for row in past_question.get('bindings') or []]
        self.assertNotIn(dict(retained.roles)['value'], values)

    def test_past_state_is_not_a_current_observation(self):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        world = engine.w
        account = world.introduce('account', 'account', named=True, text='account')
        root = Form('past', (atom('state', subject=account,
                                  dimension='locked', value=True),))
        states, actions, _, _, opaque, _ = descriptive_observation_parts(world, root)
        self.assertEqual(states, {})
        self.assertEqual(actions, [])
        # The envelope stays visible to the observation reader instead of
        # being silently installed as a current state at this step.
        self.assertTrue(opaque)

    def test_past_claim_keeps_its_exact_envelope_in_the_shared_walk(self):
        # independent_trace compares one exact positive claim with the walked
        # parts of an earlier root. A past claim must remain that exact form.
        claim = Form('past', (atom('state', subject=Ref('account', 'kind'),
                                   dimension='locked', value=True),))
        root = Form('and', (claim, atom('isa', subject=Ref('account', 'kind'),
                                        kind=Ref('account', 'kind'))))
        exact = [part for _, part in descriptive_addresses(root)]
        self.assertIn(claim, exact)
        self.assertNotIn(claim.args[0], exact)
        # Explicit event scope may still expose the inner occurrence.
        scoped = [part for _, part in descriptive_addresses(root, event_scope=True)]
        self.assertIn(claim.args[0], scoped)

    def test_password_question_describes_possession_without_witness(self):
        engine, result, _ = self.read(
            'I tried to reset my password twice from the security page. '
            'I enter my email address.')
        answer = self.ask(engine, 'How do I reset my password?')
        self.assertIsNone(answer.get('query_gap'))
        query = decode(answer['query'])
        possessed = [part for part in atoms(query)
                     if part.predicate == 'possessed']
        self.assertTrue(possessed)
        self.assertEqual(dict(possessed[0].roles).get('subject'),
                         Ref('password', 'kind'))
        self.assertFalse(any(part.predicate == 'has' for part in atoms(query)))
        self.assertFalse(any(
            isinstance(value, Ref) and value.sort == 'entity'
            and value.name == 'password'
            for part in atoms(query) for _, value in part.roles))
        # The email address is not a selected reset method.
        self.assertNotIn(self.status(answer), {'supported', 'certified'})
        self.assertFalse(any(
            part.predicate in {'means', 'method'}
            and any(isinstance(value, Ref) and value.name == 'email'
                    for _, value in part.roles)
            for part in atoms(query)))


if __name__ == '__main__':
    unittest.main()
