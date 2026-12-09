"""General event-frequency and numeric-identifier composition controls.

Exact multiplicative counts remain explicit open modifiers: the native
``repeated_action`` contract records repetition but has no exact-count role.
Numeric identifiers similarly retain a known nominal head and a typed Number,
without accommodating an entity for either the head or the identifier.
"""
import unittest

from nucleus import Engine
from nucleus.language import Grounder
from nucleus.model import Atom, Form, Number, Ref, decode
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


def frequencies(node):
    return [part for part in atoms(node)
            if part.predicate == 'unresolved_fragment'
            and dict(part.roles).get('reason') == 'event_frequency_open']


def identifiers(node):
    result = []
    for part in atoms(node):
        if part.predicate != 'restricted':
            continue
        roles = dict(part.roles)
        content = roles.get('content')
        if (roles.get('subject') == Ref('order', 'kind')
                and isinstance(content, Atom)
                and content.predicate == 'unresolved_fragment'
                and dict(content.roles).get('reason') == 'nominal_identifier_open'):
            result.append(part)
    return result


class EventModifierTest(unittest.TestCase):
    def read(self, text):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        result = engine.read_chat(
            [{'id': 't1', 'text': text, 'speaker': 'Learner',
              'addressee': 'CEMM'}],
            source_scope='s1', unit_budget=128)
        rows = result.get('partial_sources') or []
        roots = [decode(row.get('refined_root') or row['root']) for row in rows]
        return engine, result, roots

    def native_grounder(self):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        world = engine.w.fork()
        world.active_reading = True
        world.operand_activation = True
        world.active_roots = {}
        world.active_decisions = {}
        return engine, world, Grounder(world)

    def assert_exact_span(self, text, fragment, surface):
        roles = dict(fragment.roles)
        self.assertEqual(roles.get('surface'), surface)
        start = int(roles['start'].value)
        end = int(roles['end'].value)
        self.assertEqual(text[start:end], surface)

    def test_frequency_does_not_destroy_reset_or_possessed_password(self):
        plain_text = 'I tried to reset my password.'
        _, _, plain = self.read(plain_text)
        self.assertEqual(len(plain), 1)
        self.assertEqual(sum(a.predicate == 'reset' for a in atoms(plain[0])), 1)
        self.assertEqual(sum(a.predicate == 'possessed' for a in atoms(plain[0])), 1)

        text = 'I tried to reset my password twice.'
        _, result, roots = self.read(text)
        self.assertEqual(len(roots), 1)
        root = roots[0]
        resets = [a for a in atoms(root) if a.predicate == 'reset']
        self.assertEqual(len(resets), 1, 'twice must not erase or duplicate reset')
        possessed = [a for a in atoms(root) if a.predicate == 'possessed']
        self.assertEqual(len(possessed), 1)
        self.assertEqual(dict(possessed[0].roles).get('subject'),
                         Ref('password', 'kind'))
        self.assertFalse(any(
            a.predicate == 'unresolved_nominal'
            and 'twice' in dict(a.roles).get('surface', '')
            for a in atoms(root)))
        modifiers = frequencies(root)
        self.assertEqual(len(modifiers), 1)
        roles = dict(modifiers[0].roles)
        self.assertEqual(roles.get('property'), Ref('frequency', 'kind'))
        self.assertEqual(roles.get('count'), Number(2))
        self.assert_exact_span(text, modifiers[0], 'twice')
        # The existing repetition relation has no exact-count slot. Do not
        # upgrade this open description into a false occurrence certificate.
        self.assertFalse(any(a.predicate == 'repeated_action' for a in atoms(root)))
        self.assertFalse(result['reader'].base.events)

    def test_open_passive_has_typed_frequency_marked_operand_and_identifier(self):
        text = 'I was charged twice for order 1234.'
        _, result, roots = self.read(text)
        self.assertEqual(len(roots), 1)
        root = roots[0]
        actions = [a for a in atoms(root)
                   if a.predicate == 'unresolved_action'
                   and dict(a.roles).get('surface') == 'charged']
        self.assertEqual(len(actions), 1)
        roles = dict(actions[0].roles)
        self.assertIn('patient', roles)
        self.assertFalse(any(a.predicate == 'charge' for a in atoms(root)),
                         'the electrical charge frame is not a billing sense')

        modifiers = frequencies(root)
        self.assertEqual(len(modifiers), 1)
        modifier_roles = dict(modifiers[0].roles)
        self.assertEqual(modifier_roles.get('count'), Number(2))
        self.assertEqual(modifier_roles.get('property'), Ref('frequency', 'kind'))
        self.assert_exact_span(text, modifiers[0], 'twice')

        attachment = roles.get('attachment')
        self.assertIsInstance(attachment, Atom)
        self.assertEqual(attachment.predicate, 'marked_argument')
        self.assertEqual(dict(attachment.roles).get('marker'), 'for')
        found = identifiers(root)
        self.assertEqual(len(found), 1)
        identifier = dict(dict(found[0].roles)['content'].roles)
        self.assertEqual(identifier.get('role'), Ref('identifier', 'kind'))
        self.assertEqual(identifier.get('value'), Number(1234))
        self.assert_exact_span(text, dict(found[0].roles)['content'], 'order 1234')
        self.assertFalse(result['reader'].base.events)

    def test_order_number_is_an_owned_value_not_a_nominal_entity(self):
        _, world, grounder = self.native_grounder()
        before = set(world.entities)
        text = 'order 1234'
        try:
            value = grounder.np(grounder.tokens(text), text, concept=True,
                                as_kind=True, allow_new=False)
        except Gap as exc:
            self.fail(f'known order head plus numeric identifier was lost: {exc}')
        found = identifiers(value)
        self.assertEqual(len(found), 1)
        roles = dict(dict(found[0].roles)['content'].roles)
        self.assertEqual(roles.get('value'), Number(1234))
        self.assertEqual(roles.get('role'), Ref('identifier', 'kind'))
        self.assert_exact_span(text, dict(found[0].roles)['content'], 'order 1234')
        self.assertEqual(set(world.entities), before)
        self.assertFalse(any(
            isinstance(part, Ref) and part.sort == 'entity'
            and '1234' in part.name
            for part in walk(value)))

    def test_multiplicative_comparatives_are_not_occurrence_counts(self):
        for phrase in ('twice as large', 'twice the price'):
            with self.subTest(phrase=phrase):
                text = f'I was charged {phrase} for order 1234.'
                _, _, roots = self.read(text)
                self.assertEqual(len(roots), 1)
                self.assertFalse(frequencies(roots[0]))
                self.assertFalse(any(a.predicate == 'repeated_action'
                                     for a in atoms(roots[0])))
                modifiers = [a for a in atoms(roots[0])
                             if a.predicate == 'unresolved_fragment'
                             and dict(a.roles).get('reason') == 'event_modifier_open']
                self.assertEqual(len(modifiers), 1)
                self.assertEqual(dict(modifiers[0].roles).get('surface'), phrase)

    def test_no_frequency_event_or_identifier_witness_is_created(self):
        for text in ('I tried to reset my password twice.',
                     'I was charged twice for order 1234.'):
            with self.subTest(text=text):
                _, result, roots = self.read(text)
                world = result['reader'].base
                self.assertFalse(world.events)
                self.assertFalse(any(rows for rows in world.history.values()))
                self.assertFalse(any('1234' in (entity.label or '')
                                     for entity in world.entities.values()))
                self.assertFalse(any(
                    isinstance(value, Ref) and value.sort == 'entity'
                    and '1234' in value.name
                    for root in roots for part in atoms(root)
                    for _, value in part.roles))


if __name__ == '__main__':
    unittest.main()
