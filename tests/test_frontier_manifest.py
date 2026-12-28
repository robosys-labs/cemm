import json
from pathlib import Path
from unittest import TestCase
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'evaluation'))

import comprehension_manifest as cm


class FrontierManifestTests(TestCase):
    def test_manifest_exists_and_is_self_consistent(self):
        manifest = cm.load_and_verify(ROOT)
        self.assertEqual(len(manifest['squad_dev']), 300)
        self.assertEqual(len(manifest['squad_holdout']), 600)
        self.assertEqual(len(manifest['mc160']), 60)
        self.assertEqual(len(manifest['summary_dev_sources']), 12)
        self.assertEqual(len(manifest['summary_holdout_sources']), 28)

    def test_splits_are_disjoint_and_round_robin_across_articles(self):
        manifest = cm.load_and_verify(ROOT)
        ids_dev = {row['qa_id'] for row in manifest['squad_dev']}
        ids_hold = {row['qa_id'] for row in manifest['squad_holdout']}
        self.assertFalse(ids_dev & ids_hold)
        art_dev = {row['article'] for row in manifest['squad_dev']}
        art_hold = {row['article'] for row in manifest['squad_holdout']}
        self.assertFalse(art_dev & art_hold)
        # Round-robin selection: every listed article contributes questions.
        self.assertEqual(art_dev, set(manifest['dev_articles']))
        self.assertEqual(art_hold, set(manifest['holdout_articles']))
        self.assertFalse(art_dev & set(manifest['summary_articles']))
        self.assertFalse(art_hold & set(manifest['summary_articles']))
        sctx = set(manifest['excluded_funnel_context_hashes'])
        for row in manifest['squad_dev'] + manifest['squad_holdout']:
            self.assertNotIn(row['context_sha256'], sctx)

    def test_mc160_fixture_has_story_and_four_questions(self):
        data = json.loads(
            (ROOT / 'evaluation' / 'mc160_open_test.json').read_text(encoding='utf8'))
        self.assertEqual(len(data['stories']), 60)
        for story in data['stories']:
            self.assertTrue(story['story'])
            self.assertEqual(len(story['questions']), 4)
            for q in story['questions']:
                self.assertTrue(q['question'])
                self.assertTrue(q['gold'])
                self.assertNotIn('options', q)


if __name__ == '__main__':
    import unittest
    unittest.main()
