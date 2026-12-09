"""Discourse/address envelope controls at the decode boundary.

A clause-initial span before a comma is a general discourse candidate, not a
greeting word. When the ordinary whole-clause decode fails, the body is kept
only inside an unresolved address envelope: it is not an independent conjunct
and a bare query cannot answer it. An independent matrix is exported only with
positive address evidence (an existing nominal/name). Successful ordinary
readings are untouched.
"""
import unittest

from nucleus import Engine
from nucleus.language import Grounder
from nucleus.model import Atom, Form, Number, Ref, Var, decode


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


def contained(node, target, accept):
    """True iff every occurrence of target sits inside an accepted subtree."""
    def visit(part, within):
        if part is target:
            return within
        if isinstance(part, Atom):
            return all(visit(value, within or accept(part))
                       for _, value in part.roles)
        if isinstance(part, Form):
            return (all(visit(value, within or accept(part)) for value in part.args)
                    and visit(part.domain, within or accept(part)))
        return True
    return visit(node, False)


def shape(node, names=None):
    """Structural meaning with source-local introduction identities normalized.

    Entity introduction IDs and source offsets differ between independently
    decoded trials; every role name, predicate, form and non-positional value
    is preserved. Entity occurrences are alpha-normalized by first appearance.
    """
    names = {} if names is None else names
    if isinstance(node, Ref):
        if node.sort == 'kind':
            return ('kind', node.name)
        if node not in names:
            names[node] = len(names)
        return ('entity', names[node])
    if isinstance(node, Number):
        return ('number', str(node.value), node.unit)
    if isinstance(node, Atom):
        return ('atom', node.predicate,
                tuple((role, shape(value, names)) for role, value in node.roles
                      if role not in {'start', 'end'}))
    if isinstance(node, Form):
        return ('form', node.op, tuple(shape(arg, names) for arg in node.args),
                shape(node.domain, names))
    if isinstance(node, Var):
        return ('var', node.sort, node.name)
    return node


class DiscourseEnvelopeTest(unittest.TestCase):
    def read(self, text, scope='s1'):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        result = engine.read_chat(
            [{'id': 't1', 'text': text, 'speaker': 'Learner', 'addressee': 'CEMM'}],
            source_scope=scope, unit_budget=64)
        rows = result.get('partial_sources') or []
        roots = [decode(row.get('refined_root') or row['root']) for row in rows]
        return engine, result, roots

    def status(self, answer):
        return answer.get('native_status', answer.get('status'))

    def ask(self, engine, question):
        return engine.ask(question, source_scope='s1',
                          speaker='Learner', addressee='CEMM')

    def envelopes(self, node):
        return [part for part in atoms(node)
                if part.predicate == 'unresolved_fragment'
                and dict(part.roles).get('reason') == 'discourse_address_envelope']

    def guarded(self, root):
        found = self.envelopes(root)
        return found[0] if len(found) == 1 else None

    def matrix_parts(self, root):
        """The clause operands, excluding or unwrapping an address envelope."""
        if isinstance(root, Form) and root.op == 'and':
            kept = tuple(part for part in root.args if not self.envelopes(part))
            if kept != root.args:
                return kept
        marker = self.guarded(root)
        if marker is not None:
            content = dict(marker.roles).get('content')
            if content is not None:
                return (content,)
        return (root,)

    def shapes(self, parts):
        names = {}
        return tuple(shape(part, names) for part in parts)

    def assert_discourse_only(self, marker):
        """The envelope carries no nominal/entity role, only span metadata."""
        for role, value in marker.roles:
            self.assertNotIn(role, {'subject', 'object', 'patient', 'agent', 'owner'})
            if isinstance(value, Ref):
                self.assertEqual(value.sort, 'discourse')

    def test_vocative_keeps_the_same_open_charge_core(self):
        # Before the envelope candidate this comma form retained zero roots
        # while both matrix-only controls retained one.
        _, _, comma = self.read('Hi, I was charged twice for order 1234.')
        _, _, plain = self.read('Hi I was charged twice for order 1234.')
        _, _, matrix = self.read('I was charged twice for order 1234.')
        self.assertEqual(len(comma), 1)
        self.assertEqual(len(plain), 1)
        self.assertEqual(len(matrix), 1)
        marker = self.guarded(comma[0])
        self.assertIsNotNone(marker, 'unknown Hi stays inside the guarded envelope')
        charges = [part for part in atoms(comma[0])
                   if part.predicate == 'unresolved_action']
        self.assertTrue(charges)
        self.assertEqual(dict(charges[0].roles).get('surface'), 'charged')
        expected = self.shapes((matrix[0],))
        self.assertEqual(self.shapes(self.matrix_parts(comma[0])), expected)
        self.assertEqual(self.shapes((plain[0],)), expected)
        roles = dict(marker.roles)
        self.assertEqual(roles['surface'], 'Hi')
        self.assertEqual((int(roles['start'].value), int(roles['end'].value)), (0, 2))
        self.assert_discourse_only(marker)

    def test_vocative_keeps_the_same_modal_login_core(self):
        engine, _, vocative = self.read('Hi support, I cannot log in to my account.')
        plain_engine, _, plain = self.read('I cannot log in to my account.')
        self.assertEqual(len(vocative), 1)
        self.assertEqual(len(plain), 1)
        logins = [part for part in atoms(vocative[0]) if part.predicate == 'login']
        self.assertTrue(logins)
        self.assertEqual(self.shapes(self.matrix_parts(vocative[0])),
                         self.shapes((plain[0],)))
        marker = self.guarded(vocative[0])
        self.assertIsNotNone(marker)
        roles = dict(marker.roles)
        self.assertEqual(roles['surface'], 'Hi support')
        self.assertEqual((int(roles['start'].value), int(roles['end'].value)), (0, 10))
        self.assert_discourse_only(marker)
        # The guarded body may not answer as the independent matrix would.
        self.assertEqual(self.status(self.ask(plain_engine, 'Can I log in?')), 'denied')
        self.assertNotIn(self.status(self.ask(engine, 'Can I log in?')),
                         {'supported', 'denied', 'certified'})

    def test_scope_and_attitude_prefixes_do_not_become_bare_facts(self):
        texts = ['Maybe, the account is locked.',
                 'Under no circumstances, the account is locked.',
                 'Never, the account is locked.',
                 'According to Dana, the account is locked.',
                 'Allegedly, the account is locked.',
                 'Reportedly, the account is locked.',
                 'Supposedly, the account is locked.',
                 'Apparently, the account is locked.',
                 'Per Dana, the account is locked.',
                 'Otherwise, the account is locked.',
                 'Alternatively, the account is locked.',
                 'Conceivably, the account is locked.',
                 'Presumably, the account is locked.',
                 'Hardly, the account is locked.',
                 'Rarely, the account is locked.',
                 'Seldom, the account is locked.']
        for text in texts:
            with self.subTest(text=text):
                engine, _, roots = self.read(text)
                self.assertNotIn(self.status(self.ask(engine, 'Is the account locked?')),
                                 {'supported', 'certified'})
                for root in roots:
                    for part in atoms(root):
                        if (part.predicate != 'state'
                                or dict(part.roles).get('dimension') != 'locked'):
                            continue
                        self.assertTrue(
                            contained(root, part, lambda n: (
                                isinstance(n, Form)
                                and n.op in {'possible', 'not', 'necessary',
                                             'obligatory', 'permitted'}
                                or isinstance(n, Atom)
                                and n.predicate in {'described_part', 'say', 'report',
                                                    'think', 'believe', 'notice'}
                                or isinstance(n, Atom)
                                and n.predicate == 'unresolved_fragment'
                                and dict(n.roles).get('reason') == 'discourse_address_envelope')),
                            'scope-bearing prefix content cannot become a bare fact')

    def test_guarded_content_is_not_a_bare_assertion(self):
        engine, result, roots = self.read('Allegedly, the account is locked.')
        self.assertEqual(len(roots), 1)
        root = roots[0]
        marker = self.guarded(root)
        self.assertIsNotNone(marker)
        body = dict(marker.roles).get('content')
        self.assertIsNotNone(body)
        world = result['reader'].base
        for _, (claim, _) in world.claims.items():
            self.assertFalse(any(part.predicate == 'state'
                                 and dict(part.roles).get('dimension') == 'locked'
                                 for part in atoms(claim)))
        from nucleus.situations import descriptive_addresses
        self.assertEqual([address for address, _ in descriptive_addresses(root)], [()])
        self.assertFalse(any('address_alternative' in ref
                             for ref in world.interpretation_refs))
        self.assertNotIn(self.status(self.ask(engine, 'Is the account locked?')),
                         {'supported', 'certified'})

    def test_positive_address_evidence_may_export_the_matrix(self):
        engine, result, roots = self.read('Support, the account is locked.')
        self.assertEqual(len(roots), 1)
        self.assertIsNone(self.guarded(roots[0]))
        self.assertEqual(self.status(self.ask(engine, 'Is the account locked?')),
                         'supported')
        world = result['reader'].base
        decisions = [d for rows in world.active_decisions.values() for d in rows]
        self.assertTrue(any(d.get('kind') == 'discourse_address'
                            and d.get('surface') == 'Support' for d in decisions))

    def test_quotation_boundary_is_not_an_address(self):
        text = '"Hi, I was charged twice," she said.'
        engine, _, roots = self.read(text)
        grounder = Grounder(engine.w)
        words = grounder.tokens(text)
        from nucleus.decoding_trace import quotation_regions
        regions = quotation_regions(words)
        self.assertIsNotNone(regions)
        comma = [str(w) for w in words].index(',')
        self.assertTrue(any(start < comma < end for start, end in regions))
        self.assertIsNone(grounder._address_envelope_cut(words))
        self.assertFalse(any(dict(part.roles).get('mode') == Ref('address', 'discourse')
                             for root in roots for part in atoms(root)))
        self.assertNotIn(self.status(self.ask(engine, 'Was I charged twice?')),
                         {'supported', 'certified'})

    def test_fronted_temporal_constituent_keeps_its_ordinary_context(self):
        engine, _, roots = self.read('In the morning, the account is locked.')
        self.assertEqual(len(roots), 1)
        root = roots[0]
        self.assertIsInstance(root, Atom)
        roles = dict(root.roles)
        self.assertEqual(roles.get('reason'), 'descriptive_context_open')
        self.assertEqual(roles.get('surface'), 'In the morning')
        self.assertNotIn(self.status(self.ask(engine, 'Is the account locked?')),
                         {'supported', 'certified'})

    def test_fronted_topics_are_not_exported_as_independent_matrix(self):
        cases = {'On Monday, the account is locked.': 'On Monday',
                 'The order, the account is locked.': 'The order',
                 'Because of the delay, the account is locked.': 'Because of the delay'}
        for text, surface in cases.items():
            with self.subTest(text=text):
                engine, _, roots = self.read(text)
                self.assertEqual(len(roots), 1)
                marker = self.guarded(roots[0])
                self.assertIsNotNone(marker)
                self.assertEqual(dict(marker.roles).get('surface'), surface)
                self.assertIsNotNone(dict(marker.roles).get('content'))
                self.assertNotIn(self.status(self.ask(engine, 'Is the account locked?')),
                                 {'supported', 'certified'})
        engine, _, roots = self.read('(In the morning), the account is locked.')
        self.assertFalse(any(dict(part.roles).get('mode') == Ref('address', 'discourse')
                             for root in roots for part in atoms(root)))
        self.assertNotIn(self.status(self.ask(engine, 'Is the account locked?')),
                         {'supported', 'certified'})

    def test_envelope_body_is_an_owned_slice_not_the_whole_source(self):
        text = 'Hi, I was charged twice for order 1234.'
        _, result, roots = self.read(text)
        grounder = Grounder(result['reader'].base)
        words = grounder.tokens(text)
        cut = grounder._address_envelope_cut(words)
        self.assertEqual(cut, 1)
        body = words[cut + 1:]
        span = (body[0].start, body[-1].end)
        self.assertTrue(grounder._owns_source(body, text, span))
        self.assertFalse(grounder._owns_source(body, text))
        self.assertTrue(grounder._owns_source(words, text))
        self.assertNotIn('_decode_owned_span', result['reader'].base.__dict__)
        # End-to-end: an operand inside the envelope keeps real full-text offsets.
        values = [part for part in atoms(roots[0])
                  if part.predicate == 'unresolved_fragment'
                  and dict(part.roles).get('surface') == 'order 1234']
        self.assertTrue(values)
        roles = dict(values[0].roles)
        start, end = int(roles['start'].value), int(roles['end'].value)
        self.assertEqual(text[start:end], 'order 1234')

    def test_closing_signature_does_not_establish_speaker_or_charge(self):
        engine, result, roots = self.read(
            'Hi, I was charged twice for order 1234. Please refund me. Thanks, Dana')
        world = result['reader'].base
        self.assertEqual(world.entities[world.speaker].label, 'learner')
        self.assertEqual(world.entities[world.addressee].label, 'cemm')
        self.assertNotIn('dana', {entity.label for entity in world.entities.values()})
        self.assertFalse(any(entity.label == 'dana'
                             for ref, entity in world.entities.items()
                             if ref in world.discourse_participants))
        focus = world.entities.get(world.discourse_focus)
        self.assertNotEqual(focus.label if focus else None, 'dana')
        for root in roots:
            for part in atoms(root):
                fields = dict(part.roles)
                self.assertNotEqual(fields.get('surface'), 'Dana')
                for _, value in part.roles:
                    self.assertFalse(isinstance(value, Ref)
                                     and value.name.casefold() == 'dana')
        answer = self.ask(engine, 'Was Dana charged twice?')
        status = self.status(answer)
        self.assertNotIn(status, {'supported', 'denied', 'certified'})
        self.assertTrue(answer.get('query_open'))
        self.assertIsInstance(answer.get('query_gap'), str)
        self.assertFalse(answer.get('proof_verified'))

    def test_chronological_reading_does_not_fabricate_an_event(self):
        engine = Engine(diagnostics=False, chronological=True)
        self.addCleanup(engine.close)
        world = engine.w
        world.speaker = world.introduce('Learner', 'person', named=True)
        node, occurrence = Grounder(world).decode(
            'Hi support, I cannot log in to my account.')
        self.assertFalse(occurrence)
        self.assertEqual(world.events, [])
        self.assertFalse(any(rows for rows in world.history.values()))
        self.assertTrue(any(part.predicate == 'login' for part in atoms(node)))

    def test_numeric_comma_is_not_an_address(self):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        grounder = Grounder(engine.w)
        for text in ('1234, I was charged twice.',
                     'Order 1234, I was charged twice.'):
            with self.subTest(text=text):
                self.assertIsNone(grounder._address_envelope_cut(grounder.tokens(text)))


if __name__ == '__main__':
    unittest.main()
