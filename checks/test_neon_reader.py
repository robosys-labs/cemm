import pathlib
import re
import unittest

from cemm_neon.language import Construction, Entry, Language
from cemm_neon.reader import Reader

LANGUAGE = Language(
    categories=('name', 'action', 'wh'),
    concepts=('mira', 'jo', 'laughed', 'met'),
    entries=(
        ('mira', (Entry('name', 'mira'),)),
        ('jo', (Entry('name', 'jo'),)),
        ('laughed', (Entry('action', 'laughed'),)),
        ('met', (Entry('action', 'met'),)),
        ('who', (Entry('wh', 'wh'),)),
    ),
    constructions=(
        Construction('act', ('name', 'action'), (('actor', 0),), predicate=1),
        Construction('trans', ('name', 'action', 'name'),
                     (('actor', 0), ('patient', 2)), predicate=1),
        Construction('q-act', ('wh', 'action'), (('actor', 0),),
                     predicate=1, wh='actor'),
        Construction('q-patient', ('name', 'action', 'wh'),
                     (('actor', 0), ('patient', 2)), predicate=1,
                     wh='patient'),
        Construction('q-actor-trans', ('wh', 'action', 'name'),
                     (('actor', 0), ('patient', 2)), predicate=1, wh='actor'),
    ),
)


NEG_LANGUAGE = Language(
    categories=('name', 'action', 'neg', 'wh'),
    concepts=('mira', 'laughed'),
    entries=(('mira', (Entry('name', 'mira'),)),
             ('laughed', (Entry('action', 'laughed'),)),
             ('not', (Entry('neg', 'neg'),)),
             ('who', (Entry('wh', 'wh'),))),
    constructions=(
        Construction('act', ('name', 'action'), (('actor', 0),), predicate=1),
        Construction('neg-act', ('name', 'neg', 'action'), (('actor', 0),),
                     predicate=2, polarity=-1),
        Construction('q-act', ('wh', 'action'), (('actor', 0),),
                     predicate=1, wh='actor'),
        Construction('q-neg', ('wh', 'neg', 'action'), (('actor', 0),),
                     predicate=2, wh='actor', polarity=-1),
    ),
)


IDENTITY_LANGUAGE = Language(
    categories=('name', 'pron', 'action', 'wh'),
    concepts=('mira', 'jo', 'pron', 'laughed', 'met'),
    entries=(
        ('mira', (Entry('name', 'mira', reference='name'),)),
        ('jo', (Entry('name', 'jo', reference='name'),)),
        ('she', (Entry('pron', 'pron', reference='pronoun'),)),
        ('laughed', (Entry('action', 'laughed'),)),
        ('met', (Entry('action', 'met'),)),
        ('who', (Entry('wh', 'wh'),)),
    ),
    constructions=(
        Construction('act', ('name', 'action'), (('actor', 0),), predicate=1),
        Construction('trans', ('name', 'action', 'name'),
                     (('actor', 0), ('patient', 2)), predicate=1),
        Construction('pron-act', ('pron', 'action'), (('actor', 0),),
                     predicate=1),
        Construction('q-act', ('wh', 'action'), (('actor', 0),),
                     predicate=1, wh='actor'),
    ),
)


class ReaderTests(unittest.TestCase):
    def test_statement_then_actor_question(self):
        reader = Reader(LANGUAGE)
        reader.read('mira laughed', 's1')
        answer = reader.ask('who laughed')
        self.assertEqual(answer.status, 'supported')
        self.assertEqual(answer.value, 'mira')
        self.assertTrue(answer.supporting)

    def test_port_symmetry_for_patient_and_actor(self):
        reader = Reader(LANGUAGE)
        reader.read('mira met jo', 's2')
        patient = reader.ask('mira met who')
        self.assertEqual(patient.value, 'jo')
        self.assertEqual(patient.status, 'supported')
        actor = reader.ask('who met jo')
        self.assertEqual(actor.value, 'mira')
        self.assertEqual(actor.status, 'supported')

    def test_competing_answers_are_ambiguous(self):
        reader = Reader(LANGUAGE)
        reader.read('mira laughed', 's1')
        reader.read('jo laughed', 's2')
        answer = reader.ask('who laughed')
        self.assertEqual(answer.status, 'ambiguous')
        self.assertIsNone(answer.value)
        rows = dict(answer.alternatives)
        self.assertAlmostEqual(rows['mira'], 0.5)
        self.assertAlmostEqual(rows['jo'], 0.5)

    def test_no_world_support_is_unknown(self):
        reader = Reader(LANGUAGE)
        answer = reader.ask('who laughed')
        self.assertEqual(answer.status, 'unknown')
        self.assertIsNone(answer.value)

    def test_unknown_word_keeps_partial_meaning(self):
        reader = Reader(LANGUAGE)
        reading = reader.read('mira zorped', 's3')
        self.assertTrue(reading.propositions)
        self.assertTrue(any(row.role('actor') == 'mira'
                            and row.predicate.startswith('?unknown')
                            for row in reading.propositions))

    def test_force_envelope_keeps_negative_content_out_of_positive_answers(self):
        reader = Reader(NEG_LANGUAGE)
        reader.read('mira not laughed', 'n1')
        self.assertEqual(reader.ask('who laughed').status, 'unknown')
        negative = reader.ask('who not laughed')
        self.assertEqual(negative.value, 'mira')
        self.assertEqual(negative.status, 'supported')

    def test_positive_content_does_not_answer_negative_question(self):
        reader = Reader(NEG_LANGUAGE)
        reader.read('mira laughed', 'n2')
        self.assertEqual(reader.ask('who not laughed').status, 'unknown')

    def test_repeated_name_continues_one_individual(self):
        reader = Reader(IDENTITY_LANGUAGE)
        reader.read('mira met jo', 's1')
        reader.read('jo laughed', 's2')
        answer = reader.ask('who laughed')
        self.assertEqual(reader.display(answer.value), 'jo')
        self.assertEqual(answer.status, 'supported')

    def test_pronoun_prefers_focus_and_keeps_alternatives(self):
        reader = Reader(IDENTITY_LANGUAGE)
        reader.read('mira met jo', 's1')
        reader.read('she laughed', 's2')
        answer = reader.ask('who laughed')
        self.assertEqual(reader.display(answer.value), 'jo')
        self.assertEqual(answer.status, 'hypothesis')
        self.assertGreaterEqual(len(answer.alternatives), 2)

    def test_distinct_names_are_distinct_individuals(self):
        reader = Reader(IDENTITY_LANGUAGE)
        reader.read('mira laughed', 's1')
        reader.read('jo laughed', 's2')
        answer = reader.ask('who laughed')
        self.assertEqual(answer.status, 'ambiguous')

    def test_joint_selection_keeps_consistent_overlapping_windows(self):
        reader = Reader(LANGUAGE)
        reading = reader.read('mira met jo', 's4')
        signatures = {(row.predicate, dict(row.roles).get('patient'))
                      for row in reading.propositions}
        self.assertIn(('met', None), signatures)
        self.assertIn(('met', 'jo'), signatures)

    def test_retraction_withdraws_world_support(self):
        reader = Reader(LANGUAGE)
        reader.read('mira laughed', 's1')
        removed = reader.retract('s1')
        self.assertTrue(removed)
        self.assertEqual(reader.ask('who laughed').status, 'unknown')

    def test_question_does_not_learn(self):
        reader = Reader(LANGUAGE)
        reader.read('mira laughed', 's1')
        before = {key: dict(value.facets)
                  for key, value in reader.lattice.concepts.concepts.items()}
        reader.ask('who laughed')
        after = {key: dict(value.facets)
                 for key, value in reader.lattice.concepts.concepts.items()}
        self.assertEqual(before, after)

    def test_custom_language_control(self):
        language = Language(
            categories=('nom', 'op', 'ask'),
            concepts=('A', 'B', 'acts'),
            entries=(('tiv', (Entry('nom', 'A'),)),
                     ('kum', (Entry('ask', 'ask'),)),
                     ('vona', (Entry('op', 'acts'),))),
            constructions=(
                Construction('c', ('nom', 'op'), (('holder', 0),), predicate=1),
                Construction('q', ('ask', 'op'), (('holder', 0),), predicate=1,
                             wh='holder'),
            ),
        )
        reader = Reader(language)
        reader.read('tiv vona', 'x')
        answer = reader.ask('kum vona')
        self.assertEqual(answer.value, 'A')

    def test_no_legacy_imports(self):
        root = pathlib.Path(__file__).resolve().parents[1] / 'cemm_neon'
        pattern = re.compile(r"^\s*(?:from|import)\s+cemm_(?:sapiens|core)\b",
                             re.MULTILINE)
        for path in root.rglob('*.py'):
            text = path.read_text(encoding='utf8')
            self.assertIsNone(pattern.search(text), path)


if __name__ == '__main__':
    unittest.main()
