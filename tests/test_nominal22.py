"""Semantic acceptance for retained nominal operands and reviewed composition.

These are constructed mechanism controls, not a new external corpus. A typed
hole is useful retained structure, but it earns no proposition-comprehension
credit. Positive checks require source-backed proof as well as replay; foils
reject globally supported or conflicting assertions.
"""
from pathlib import Path
import sys
import tempfile
import unittest

from cemm_grounded import Engine, Form, Ref, Var, atom
from cemm_grounded.grounding import atoms
from cemm_grounded.inspection import source_coverage
from cemm_grounded.model import Atom, Number, decode

# Reuse the independently exercised source-attribution evaluation boundary.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'evaluation'))
try:
    from diagnose21 import check, source_reasoner
finally:
    sys.path.pop(0)


K = lambda label: Ref(label, 'kind')


def cold(subject):
    return atom('state', subject=subject, dimension='cold', value=True)


def restricted(label):
    return atom('state_restriction', subject=K(label), condition=cold(K(label)))


def motion(subject, route=None):
    return atom('motion', subject=subject, route=route or K('space'))


def source_claims(engine, input_id):
    return [node for trace, (node, _) in engine.w.claims.items()
            if engine.w.traces[trace].rule == 'source_meaning'
            and engine.w.traces[trace].input_id == input_id]


def retained_meanings(engine, input_id):
    return [decode(gap['detail']['meaning']) for gap in engine.w.gaps
            if gap['input'] == input_id and gap['detail'].get('meaning')]


class NominalMeaning(unittest.TestCase):
    def assert_source(self, engine, input_id, meaning, *, complete=True):
        result = check(engine, meaning, source_reasoner(engine, input_id))
        self.assertTrue(result['source_support'], result)
        if complete:
            self.assertTrue(result['complete_verified'], result)

    def assert_unsupported(self, engine, meaning):
        answer = engine.ask_meaning(meaning)
        self.assertFalse(answer['status'] in {'supported', 'conflict'}
                         and answer.get('proof_verified'), answer)

    def assert_nominal_pending(self, engine, input_id):
        retained = retained_meanings(engine, input_id)
        self.assertTrue(retained, engine.w.gaps)
        holes = [term for meaning in retained for term in atoms(meaning)
                 if term.predicate == 'unresolved_nominal']
        self.assertTrue(holes, retained)
        self.assertFalse(any(term.predicate == 'unresolved_nominal'
                             for meaning in source_claims(engine, input_id)
                             for term in atoms(meaning)))
        self.assertTrue(any(target['kind'] == 'nominal_head'
                            and target['gap']['input'] == input_id
                            for target in engine.learning_targets()))
        return retained, holes

    def test_incomplete_operands_keep_parent_role_and_exact_source_ownership(self):
        cases = [
            ('Blorpy air travels through space.', 'blorpy air', 'air', 'subject'),
            ('A blorpy machine moves through space.', 'blorpy machine', 'machine', 'subject'),
            ('Blorpy machines move through space.', 'blorpy machine', 'machine', 'subject'),
            ('A machine moves through blorpy space.', 'blorpy space', 'space', 'route'),
        ]
        for text, label, head, role in cases:
            with self.subTest(text=text), Engine() as engine:
                before = source_coverage(engine.w, text)
                self.assertEqual(before['unknown_words'], 1)
                self.assertEqual(before['available_words'], before['word_count'] - 1)
                engine.read(text)
                input_id = engine.records[-1]['id']
                retained, holes = self.assert_nominal_pending(engine, input_id)
                parents = [term for meaning in retained for term in atoms(meaning)
                           if term.predicate == 'motion'
                           and isinstance(dict(term.roles).get(role), Atom)
                           and dict(term.roles)[role].predicate == 'unresolved_nominal']
                self.assertTrue(parents, retained)
                hole = dict(parents[0].roles)[role]
                fields = dict(hole.roles)
                self.assertEqual(fields['identity'], K(label))
                self.assertEqual(fields['head'], K(head))
                self.assertIsInstance(fields['expected'], Ref)
                self.assertEqual(fields['expected'].sort, 'kind')
                self.assertIsInstance(fields['start'], Number)
                self.assertIsInstance(fields['end'], Number)
                span = (int(fields['start'].value), int(fields['end'].value))
                self.assertEqual(text[slice(*span)].casefold(), fields['surface'].casefold())
                self.assertIn('blorpy', fields['surface'].casefold())
                self.assert_unsupported(engine, atom('isa', subject=K(label), kind=K(head)))
                guessed = (motion(K(label)) if role == 'subject'
                           else motion(K('machine'), K(label)))
                self.assert_unsupported(engine, guessed)
                self.assertFalse(engine.w.entities)
                self.assertFalse(engine.w.events)
                trace = engine.decoding_trace(input_id)
                self.assertEqual(trace['initial_coverage']['available_words'], before['available_words'])
                self.assertEqual(trace['word_integration']['integrated_words'], 0)

    def test_property_review_transfers_to_new_head_and_role_then_replays_and_withdraws(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'episode.sqlite'
            with Engine(path) as engine:
                engine.read('Blorpy air travels through space.')
                first = engine.records[-1]['id']
                self.assert_nominal_pending(engine, first)
                self.assert_unsupported(engine, motion(restricted('air')))
                engine.learn_property('blorpy', 'cold')
                self.assert_source(engine, first, motion(restricted('air')))
                self.assert_unsupported(engine, cold(K('air')))

                # No example involving space as a restricted argument or a
                # device as a copular description was supplied to the lesson.
                engine.read('A machine moves through blorpy space.')
                second = engine.records[-1]['id']
                self.assert_source(engine, second, motion(K('machine'), restricted('space')))
                self.assert_unsupported(engine, cold(K('space')))
                engine.read('A machine is a blorpy device.')
                third = engine.records[-1]['id']
                self.assert_source(engine, third, atom('isa', subject=K('machine'), kind=K('device')))
                self.assert_source(engine, third, cold(K('machine')))
                self.assert_unsupported(engine, cold(K('device')))
                self.assertFalse(engine.w.events)
                self.assertFalse(engine.w.entities)
                source_ids = (first, second, third)

            with Engine(path) as engine:
                first, second, third = source_ids
                self.assert_source(engine, first, motion(restricted('air')))
                self.assert_source(engine, second, motion(K('machine'), restricted('space')))
                self.assert_source(engine, third, cold(K('machine')))
                engine.withdraw_lesson('blorpy')
                for input_id in source_ids:
                    self.assert_nominal_pending(engine, input_id)
                for query in (motion(restricted('air')),
                              motion(K('machine'), restricted('space')),
                              cold(K('machine'))):
                    self.assert_unsupported(engine, query)
                self.assertFalse(engine.w.events)

            # Withdrawal is itself retained evidence, not a transient edit.
            with Engine(path) as engine:
                for input_id in source_ids:
                    self.assert_nominal_pending(engine, input_id)
                self.assert_unsupported(engine, cold(K('machine')))

    def test_compound_head_confirmation_does_not_teach_an_unknown_modifier(self):
        with Engine() as engine:
            engine.read('Blorpy air travels through space.')
            first = engine.records[-1]['id']
            self.assert_nominal_pending(engine, first)
            question = next(q for q in engine.clarifications()
                            if q['kind'] == 'nominal'
                            and q.get('proposal', {}).get('surface') == 'blorpy air')
            engine.respond(question, 'yes')
            self.assert_source(engine, first, motion(K('blorpy air')))
            self.assert_unsupported(engine, motion(restricted('air')))
            self.assert_unsupported(engine, cold(K('air')))

            text = 'Blorpy water travels through space.'
            self.assertEqual(source_coverage(engine.w, text)['unknown_words'], 1)
            engine.read(text)
            second = engine.records[-1]['id']
            self.assert_nominal_pending(engine, second)
            self.assert_unsupported(engine, motion(K('blorpy water')))
            self.assert_unsupported(engine, atom('isa', subject=K('blorpy water'), kind=K('water')))
            self.assert_unsupported(engine, cold(K('water')))

    def test_known_copular_modifier_describes_its_bearer(self):
        with Engine() as engine:
            text = 'A machine is a cold device.'
            self.assertEqual(source_coverage(engine.w, text)['available_pct'], 100)
            engine.read(text)
            input_id = engine.records[-1]['id']
            self.assert_source(engine, input_id, atom('isa', subject=K('machine'), kind=K('device')))
            self.assert_source(engine, input_id, cold(K('machine')))
            self.assert_unsupported(engine, cold(K('device')))
            self.assertFalse(engine.w.entities)
            self.assertFalse(engine.w.events)

    def test_explicit_compound_classification_does_not_guess_constituent_meaning(self):
        with Engine() as engine:
            text = 'Blorpy air is air.'
            self.assertLess(source_coverage(engine.w, text)['available_pct'], 100)
            engine.read(text)
            input_id = engine.records[-1]['id']
            self.assert_source(engine, input_id, atom('isa', subject=K('blorpy air'), kind=K('air')))
            self.assert_unsupported(engine, atom('isa', subject=K('blorpy air'), kind=K('blorpy')))
            self.assert_unsupported(engine, atom('isa', subject=K('air'), kind=K('blorpy air')))
            self.assertFalse(engine.w.entities)
            self.assertFalse(engine.w.events)

    def test_negative_conditional_and_modal_scope_survive_operand_review(self):
        movement = motion(restricted('air'))
        consequence = cold(K('water'))
        cases = [
            ('Blorpy air does not travel through space.', Form('not', (movement,)), [movement]),
            ('If blorpy air travels through space, water is cold.',
             Form('if', (movement, consequence)), [movement, consequence]),
            ('Blorpy air might travel through space.', Form('possible', (movement,)), [movement]),
        ]
        for text, positive, foils in cases:
            with self.subTest(text=text), Engine() as engine:
                before = source_coverage(engine.w, text)
                self.assertEqual(before['unknown_words'], 1)
                engine.read(text)
                input_id = engine.records[-1]['id']
                self.assert_nominal_pending(engine, input_id)
                for foil in [positive, *foils, cold(K('air'))]:
                    self.assert_unsupported(engine, foil)
                engine.learn_property('blorpy', 'cold')
                self.assert_source(engine, input_id, positive)
                for foil in [*foils, cold(K('air'))]:
                    self.assert_unsupported(engine, foil)
                self.assertFalse(engine.w.entities)
                self.assertFalse(engine.w.events)
                engine.withdraw_lesson('blorpy')
                self.assert_nominal_pending(engine, input_id)
                self.assert_unsupported(engine, positive)

    def test_reported_operand_never_becomes_an_asserted_motion(self):
        with Engine() as engine:
            speaker = engine.introduce('Ada', 'person')
            text = 'The person says that blorpy air travels through space.'
            self.assertEqual(source_coverage(engine.w, text)['unknown_words'], 1)
            engine.read(text)
            input_id = engine.records[-1]['id']
            movement = motion(restricted('air'))
            report = atom('say', subject=speaker, content=movement)
            self.assert_nominal_pending(engine, input_id)
            self.assert_unsupported(engine, report)
            self.assert_unsupported(engine, movement)
            engine.learn_property('blorpy', 'cold')
            self.assert_source(engine, input_id, report)
            self.assert_unsupported(engine, movement)
            self.assert_unsupported(engine, cold(K('air')))
            self.assertEqual(set(engine.w.entities), {speaker})
            self.assertFalse(engine.w.events)

    def test_purpose_operand_does_not_execute_or_assert_the_goal(self):
        door = Var('door', 'entity')
        opening = Form('exists', (atom('open', subject=K('person'), object=door),), door, K('door'))
        intended = atom('intended', content=atom('qualified', content=opening, occurrence=False))
        with Engine() as engine:
            text = 'A person uses a blorpy machine to open a door.'
            self.assertEqual(source_coverage(engine.w, text)['unknown_words'], 1)
            engine.read(text)
            input_id = engine.records[-1]['id']
            self.assert_nominal_pending(engine, input_id)
            self.assert_unsupported(engine, opening)
            self.assertFalse(engine.w.events)
            engine.learn_property('blorpy', 'cold')
            self.assert_source(engine, input_id, atom('use', subject=K('person'), object=restricted('machine')))
            self.assert_source(engine, input_id, intended)
            self.assert_unsupported(engine, opening)
            self.assert_unsupported(engine, cold(K('machine')))
            self.assertFalse(engine.w.entities)
            self.assertFalse(engine.w.events)

    def test_copular_negation_does_not_assert_a_positive_modifier(self):
        with Engine() as engine:
            engine.read('A machine is not a cold device.')
            input_id = engine.records[-1]['id']
            description = Form('and', (atom('isa', subject=K('machine'), kind=K('device')),
                                       cold(K('machine'))))
            self.assert_source(engine, input_id, Form('not', (description,)))
            self.assert_unsupported(engine, cold(K('machine')))
            self.assert_unsupported(engine, cold(K('device')))
            self.assertFalse(engine.w.entities)
            self.assertFalse(engine.w.events)


if __name__ == '__main__':
    unittest.main()
