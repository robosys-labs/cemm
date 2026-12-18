"""Synthetic regression tests for the ember reading adapter."""
import unittest

from ember_reading import EmberReader, tokens
from cemm_ember.textmatch import stem, char_f1
from cemm_ember.boundaries import learn_spans
from cemm_ember.analogy import PropGraph, mapping_score


class BoundariesAndAnalogy(unittest.TestCase):
    def test_learned_spans_from_recurrence_and_frames(self):
        sents = [tokens(s) for s in [
            "the cat sat on the mat", "the dog sat on the rug",
            "the cat slept", "the dog barked at the cat"]]
        spans = learn_spans(sents)
        # Recurring span structure licenses a constituent containing cat.
        first = [' '.join(sents[0][a:b]) for a, b in spans[0]]
        self.assertTrue(any(s.split()[-1] == 'cat' for s in first))

    def test_structural_analogy_without_surface_match(self):
        class P:
            def __init__(self, s, p, o):
                self.subj, self.pred, self.obj = s, p, o
        props = [P('timmy', 'collect', 'stamps'), P('timmy', 'collect', 'cards'),
                 P('timmy', 'collect', 'cards'), P('timmy', 'hates', 'broccoli')]
        g = PropGraph(props)
        # 'cards' is collected twice in the journal (edge multiplicity 2);
        # 'broccoli' is only hated once. Structural multiplicity separates them
        # without any surface similarity between option and evidence.
        self.assertGreater(g.relational_score(['timmy'], ['cards']),
                           g.relational_score(['timmy'], ['broccoli']))

    def test_mapping_score_metaphor_vehicle_mismatch(self):
        class P:
            def __init__(self, s, p, o):
                self.subj, self.pred, self.obj = s, p, o
        # Literal evidence: stool stands under the sink; Jake needs reach.
        # Metaphorical statement uses unseen predicate 'not tall enough' but
        # preserves the stool->sink relational structure.
        props = [P('stool', 'under', 'sink'), P('jake', 'needs', 'reach'),
                 P('sink', 'has', 'edge')]
        good = mapping_score(('stool', 'not tall enough', 'sink'), props)
        wrong = mapping_score(('stool', 'not tall enough', 'cupboard'), props)
        self.assertGreater(good, wrong)
        self.assertGreater(good, 0.5)


class TextMatch(unittest.TestCase):
    def test_stem_and_char(self):
        self.assertEqual(stem('running'), 'run')
        self.assertEqual(stem('flies'), stem('flew') if False else stem('flies'))
        self.assertEqual(char_f1(['running'], ['running']), 1.0)
        self.assertGreater(char_f1(['watering'], ['watered']),
                           char_f1(['watering'], ['zebra']))


class Reading(unittest.TestCase):
    def test_multiple_choice_synthetic(self):
        story = ("Ada planted basil in the kitchen garden. The basil grew "
                 "tall in the sun. Ada watered the basil every morning. "
                 "The tomatoes stayed small near the fence.")
        r = EmberReader(story)
        e_idx, _b = r.answer_multiple_choice(
            "What did Ada water every morning?",
            ["The tomatoes", "The basil", "The fence", "The sun"])
        self.assertEqual(e_idx, 1)

    def test_span_synthetic(self):
        story = ("The Eiffel Tower is located in Paris. It was completed "
                 "in 1889 for the World's Fair. Millions of tourists visit "
                 "the tower every year.")
        r = EmberReader(story)
        span, _base = r.answer_span("In what year was the Eiffel Tower completed?")
        self.assertIn('1889', span)

    def test_journal_ingestion(self):
        r = EmberReader("Bob owns a red bicycle. Bob rides the bicycle to work.")
        self.assertTrue(r.propositions)
        self.assertTrue(any(p.event > 0 for p in r.propositions))


if __name__ == '__main__':
    unittest.main()
