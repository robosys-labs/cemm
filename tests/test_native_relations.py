"""Evidence-backed native relations and alternative senses.

These controls distinguish a native relation from the surface that happens to
introduce it. A FROM phrase is an origin/place candidate, not a method; a place
qualifier requires a place-compatible operand; a retained request exposes its
content without becoming a goal; one surface may carry competing native senses;
and OUR owns a group whose membership is only what the source establishes.
"""
import unittest

from nucleus import Engine
from nucleus.model import Atom, Form, Ref, Var, atom, decode
from nucleus.prose_memory import query_view
from nucleus.situations import plan, selection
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


class NativeRelationsTest(unittest.TestCase):
    def open_turns(self, turns, scope='s1'):
        engine = Engine(diagnostics=False)
        self.addCleanup(engine.close)
        engine.read_chat(
            [{'id': 't{}'.format(index), 'text': text,
              'speaker': speaker, 'addressee': addressee}
             for index, (speaker, addressee, text) in enumerate(turns)],
            source_scope=scope, unit_budget=128)
        return engine

    def open_reader(self, text, scope='s1', speaker='Learner',
                    addressee='CEMM'):
        return self.open_turns([(speaker, addressee, text)], scope)

    def reading_world(self, engine, scope='s1'):
        reader, _ = query_view(engine, scope, unit_budget=128)
        return reader._active_cache['world']

    def ask(self, engine, question, scope='s1', speaker='Learner',
            addressee='CEMM'):
        return engine.ask(question, source_scope=scope,
                          speaker=speaker, addressee=addressee)

    def roots(self, engine, scope='s1'):
        return [record['root']
                for record in self.reading_world(engine, scope).active_roots.values()]

    def planned(self, engine, scope='s1'):
        edges, attrs = set(), []
        for root in self.roots(engine, scope):
            try:
                compiled = plan(root, owned=True)
            except Gap:
                continue
            edges.update(kind for _, _, kind in compiled[1])
            attrs.extend(kind for _, kind, _ in compiled[2])
        return edges, attrs

    def source_atoms(self, engine, scope='s1'):
        world = self.reading_world(engine, scope)
        out = []
        for trace, (node, _) in world.claims.items():
            if world.traces[trace].rule == 'source_meaning':
                out.extend(atoms(node))
        return out

    def answers(self, answer):
        return [decode(value) for row in answer.get('bindings', ())
                for value in row.values()]

    def status(self, answer):
        return answer.get('native_status', answer.get('status'))

    def test_explicit_means_forms_a_method_link_but_from_does_not(self):
        engine = self.open_reader(
            'Dana reset the password by resetting the account.')
        edges, _ = self.planned(engine)
        self.assertIn('method', edges)
        # A different content word pair keeps the same structural contract.
        engine = self.open_reader(
            'Dana opened the door by resetting the account.',
            scope='s2')
        edges, _ = self.planned(engine, 's2')
        self.assertIn('method', edges)
        engine = self.open_reader(
            'Dana reset the password from the security page.', scope='s3')
        edges, _ = self.planned(engine, 's3')
        self.assertNotIn('method', edges)
        # Even a place-compatible origin is an origin, never a method.
        engine = self.open_reader(
            'Dana reset the password from the room.', scope='s4')
        edges, attrs = self.planned(engine, 's4')
        self.assertIn('place', attrs)
        self.assertNotIn('method', edges)

    def test_place_qualifier_needs_a_compatible_place_operand(self):
        engine = self.open_reader(
            'The customer resets the password in the room.')
        _, attrs = self.planned(engine)
        self.assertIn('place', attrs)
        answer = self.ask(engine, 'Where does the customer reset the password?')
        self.assertIsNone(answer.get('query_gap'))
        self.assertEqual(self.status(answer), 'supported')
        self.assertTrue(any(isinstance(value, Ref) and value.name == 'room'
                            for value in self.answers(answer)))

    def test_non_place_adjuncts_do_not_support_a_place_qualifier(self):
        # Exact controls first: each unit keeps an active root. The retained
        # marker is checked where the current nominal frontier keeps one; the
        # FOR/BY suffix can still compose into the object nominal, which is a
        # separate retention limitation and never place evidence.
        cases = [
            ('The customer resets the password from Dana.', 'from'),
            ('The customer resets the password for Dana.', 'for'),
            ('The customer resets the password by Dana.', 'by'),
            ('The customer resets the password in five minutes.', 'in'),
            ('The customer resets the password for the customer.', None),
            ('The customer resets the password by the agent.', None),
        ]
        for index, (text, marker) in enumerate(cases):
            scope = 'nonplace' + str(index)
            engine = self.open_reader(text, scope=scope)
            roots = self.roots(engine, scope)
            self.assertTrue(roots, text)
            _, attrs = self.planned(engine, scope)
            self.assertNotIn('place', attrs, text)
            marked = {str(dict(part.roles).get('marker'))
                      for root in roots for part in atoms(root)
                      if part.predicate == 'marked_argument'}
            if marker is not None:
                self.assertIn(marker, marked, text)
            answer = self.ask(
                engine, 'Where does the customer reset the password?', scope)
            self.assertNotEqual(self.status(answer), 'supported', text)
            self.assertFalse(answer.get('bindings'), text)
        # The same non-place markers under coordination retain their marked
        # argument even for the exact nominal types above.
        for index, (text, marker) in enumerate([
                ('The customer reset the password for the customer and left.',
                 'for'),
                ('The customer reset the password by the agent and left.',
                 'by')]):
            scope = 'nonplace-marked' + str(index)
            engine = self.open_reader(text, scope=scope)
            roots = self.roots(engine, scope)
            self.assertTrue(roots, text)
            marked = {str(dict(part.roles).get('marker'))
                      for root in roots for part in atoms(root)
                      if part.predicate == 'marked_argument'}
            self.assertIn(marker, marked, text)
            _, attrs = self.planned(engine, scope)
            self.assertNotIn('place', attrs, text)

    def test_request_content_is_queryable_without_becoming_a_goal(self):
        engine = self.open_reader('Please refund me.')
        world = self.reading_world(engine)
        for question in ('What am I asking?', 'What am I asking for?',
                         'What did I ask for?', 'What did I request?',
                         'What am I requesting?'):
            answer = self.ask(engine, question)
            self.assertIsNone(answer.get('query_gap'), question)
            query = decode(answer['query'])
            self.assertTrue(any(part.predicate == 'request_content'
                                for part in atoms(query)), question)
            self.assertFalse(any(part.predicate == 'goal'
                                 for part in atoms(query)), question)
            self.assertEqual(self.status(answer), 'supported', question)
            self.assertTrue(any(isinstance(value, Atom)
                                and value.predicate == 'refund'
                                for value in self.answers(answer)), question)
        # The directive is not a goal, an event or a state write.
        self.assertFalse([part for part in world.claims.values()
                          for part in atoms(part[0])
                          if part.predicate == 'goal'])
        self.assertFalse(world.events)
        self.assertFalse(world.history)
        goal = self.ask(engine, 'What should I do?')
        self.assertNotEqual(self.status(goal), 'supported')
        self.assertFalse(any(isinstance(value, Atom) and value.predicate == 'refund'
                             for value in self.answers(goal)))

    def test_request_owner_selects_only_the_current_speaker(self):
        engine = self.open_turns([
            ('Learner', 'CEMM', 'Please refund me.'),
            ('CEMM', 'Learner', 'Please help me.'),
        ], scope='two-speakers')
        learner = self.ask(engine, 'What am I asking for?',
                           scope='two-speakers', speaker='Learner')
        learner_content = [value for value in self.answers(learner)
                           if isinstance(value, Atom)]
        self.assertTrue(any(part.predicate == 'refund'
                            for part in learner_content))
        self.assertFalse(any(part.predicate == 'help'
                             for part in learner_content))
        cemm = self.ask(engine, 'What am I asking for?',
                        scope='two-speakers', speaker='CEMM',
                        addressee='Learner')
        cemm_content = [value for value in self.answers(cemm)
                        if isinstance(value, Atom)]
        self.assertTrue(any(part.predicate == 'help'
                            for part in cemm_content))
        self.assertFalse(any(part.predicate == 'refund'
                             for part in cemm_content))

    def test_native_request_selection_exposes_content_not_goal(self):
        body = atom('refund', subject=Ref('customer', 'kind'),
                    object=Ref('order', 'kind'))
        query = selection(Form('request', (body,)), 'what')
        self.assertEqual(query.predicate, 'request_content')
        self.assertEqual(dict(query.roles)['content'], Var('answer', 'meaning'))
        self.assertFalse(any(part.predicate == 'goal' for part in atoms(query)))

    def test_electrical_charge_sense_is_preserved(self):
        engine = self.open_reader('The electricity charges the battery.')
        world = self.reading_world(engine)
        claims = self.source_atoms(engine)
        electrical = [part for part in claims if part.predicate == 'charge']
        self.assertTrue(electrical)
        self.assertFalse([part for part in claims
                          if part.predicate == 'charge_payment'])
        roles = dict(electrical[0].roles)
        self.assertIs(world.compatibility(roles['subject'], 'energy'), True)
        self.assertIs(world.compatibility(roles['object'], 'device'), True)

    def test_commercial_charge_sense_requires_specific_evidence(self):
        engine = self.open_reader('The customer charges the account.')
        world = self.reading_world(engine)
        claims = self.source_atoms(engine)
        commercial = [part for part in claims
                      if part.predicate == 'charge_payment']
        self.assertTrue(commercial)
        self.assertFalse([part for part in claims if part.predicate == 'charge'])
        roles = dict(commercial[0].roles)
        self.assertIs(world.compatibility(roles['subject'], 'agent'), True)

    def test_competing_charge_senses_remain_open(self):
        # Neither participant type settles the sense: no single frame is
        # asserted and both native alternatives are retained. Vacuous ENTITY
        # evidence must not break the tie.
        for index, text in enumerate([
                'The customer charges the phone.',
                'The phone charges the customer.']):
            scope = 'competing' + str(index)
            engine = self.open_reader(text, scope=scope)
            world = self.reading_world(engine, scope)
            ambiguous = [gap for gap in world.gaps
                         if gap['reason'] == 'action_valency_ambiguous']
            self.assertEqual(len(ambiguous), 1, text)
            alternatives = [decode(row['meaning'])
                            for row in ambiguous[0]['detail']['alternatives']]
            self.assertEqual({part.predicate for part in alternatives},
                             {'charge', 'charge_payment'}, text)
            claims = self.source_atoms(engine, scope)
            self.assertFalse([part for part in claims
                              if part.predicate in {'charge', 'charge_payment'}],
                             text)

    def test_our_is_a_group_owner_not_my_or_the_addressee(self):
        engine = self.open_reader('Our account is locked.')
        world = self.reading_world(engine)
        roots = [record['root'] for record in world.active_roots.values()]
        self.assertEqual(len(roots), 1)
        possessed = [part for part in atoms(roots[0])
                     if part.predicate == 'possessed']
        self.assertEqual(len(possessed), 1)
        owner = dict(possessed[0].roles)['owner']
        self.assertIsInstance(owner, Atom)
        self.assertEqual(owner.predicate, 'collection')
        members = [dict(member.roles)['subject']
                   for member in atoms(owner) if member.predicate == 'member']
        self.assertIn(world.speaker, members)
        self.assertNotIn(world.addressee, members)
        self.assertNotEqual(owner, world.speaker)
        # One explicit member and one unresolved generic member: membership is
        # not exhausted by the speaker and is never populated by guesswork.
        unresolved_members = [member for member in members
                              if isinstance(member, Ref)
                              and member.sort == 'kind'
                              and member.name == 'person']
        self.assertEqual(len(unresolved_members), 1)
        self.assertEqual(len(members), 2)
        # Kind-level possession does not assert a HAS/OWNER fact.
        self.assertFalse([part for part in atoms(roots[0])
                          if part.predicate in {'has', 'owner'}])


if __name__ == '__main__':
    unittest.main()
