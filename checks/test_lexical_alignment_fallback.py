import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))

from cemm_sapiens import Sapiens
from cemm_sapiens.frontier import FrontierConfig, lexical_alignment_candidates
from model_guard import forbid_u5_weights


def _fallback_sapiens(**overrides):
    cfg = FrontierConfig(fallback_enabled=True, fallback_min_score=0.0, **overrides)
    return Sapiens(frontier=True, frontier_config=cfg)


class LexicalAlignmentFallbackTests(unittest.TestCase):
    def test_denied_clause_span_never_surfaces(self):
        s = _fallback_sapiens(prefer_structural_unknown=False)
        s.read('Lena did not buy the green cup. Omar bought a red hat.')
        with forbid_u5_weights():
            cands = lexical_alignment_candidates(s.current, 'What did Lena buy?')
            surfaces = [surface.casefold() for _score, surface, _rk in cands]
            self.assertNotIn('green cup', surfaces)
            self.assertNotIn('cup', surfaces)
            d = s.comprehend('What did Lena buy?')
            self.assertNotEqual(d.status, 'supported')
            if d.value is not None:
                self.assertNotIn('cup', str(d.value).casefold().split())

    def test_fallback_is_tentative_and_never_in_strict_decide(self):
        s = _fallback_sapiens()
        s.read('The archive preserves portraits of early cartographers.')
        with forbid_u5_weights():
            d = s.comprehend('What does the archive preserve?')
            if d.route == 'frontier:lexical_alignment':
                self.assertEqual(d.status, 'tentative')
            strict = s.decide('What does the archive preserve?')
            self.assertNotIn('lexical_alignment', str(strict.route))
            self.assertNotEqual(strict.status, 'tentative')

    def test_interrogative_head_and_question_echo_excluded(self):
        s = _fallback_sapiens()
        s.read('Lena carried the woven basket to the porch.')
        cands = lexical_alignment_candidates(s.current, 'What did Lena carry?')
        surfaces = [surface.casefold() for _score, surface, _rk in cands]
        self.assertNotIn('what', surfaces)
        self.assertNotIn('lena', surfaces)
        self.assertTrue(any('basket' in surface for surface in surfaces), surfaces)

    def test_custom_language_fallback_uses_taught_cues_only(self):
        s = _fallback_sapiens()
        lesson = {
            'revision': 1,
            'forms': {},
            'cues': {
                'interrogative': ['vok'],
                'verb_like': ['blim'],
                'animate': ['mip'],
                'thing': ['sok'],
            },
            'paradigms': [],
        }
        s.language.learn(lesson, 'teacher:custom-fallback')
        s.read('mip blim sok.')
        cands = lexical_alignment_candidates(s.current, 'vok blim mip?')
        surfaces = [surface.casefold() for _score, surface, _rk in cands]
        self.assertIn('sok', surfaces)
        self.assertNotIn('vok', surfaces)
        self.assertNotIn('mip', surfaces)


if __name__ == '__main__':
    unittest.main()
