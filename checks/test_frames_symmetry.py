import unittest
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cemm_sapiens import Sapiens
from cemm_sapiens.frames import (
    from_constructions, from_question_proposals, wh_port_candidates)


class FrameSymmetryTests(unittest.TestCase):
    def test_statement_and_question_share_actor_and_item_ports(self):
        s = Sapiens()
        lang = s.language
        words = lang.lexicon.chunks('Lena carried the red basket to the porch.')[0]
        fc = from_constructions(lang, words, question=False)
        self.assertTrue(fc)
        actor_surfs = [sc.surface for c in fc for p, ss in c.roles if p == 'actor' for sc in ss]
        self.assertTrue(any('lena' in a.lower() for a in actor_surfs), actor_surfs)
        # Descriptor metadata survives on the item span.
        item_spans = [sc for c in fc for p, ss in c.roles if p == 'item' for sc in ss]
        self.assertTrue(any(sc.shades for sc in item_spans), item_spans)

        qprops = tuple(lang.questions('Where did Lena carry the red basket?'))
        qfc = from_question_proposals(lang, qprops)
        occupied = {p for c in qfc for p, _ in c.roles}
        wh = wh_port_candidates(lang, 'location', occupied)
        self.assertTrue(set(wh) & {'location', 'to'})

    def test_who_question_keeps_object_on_item_and_opens_actor(self):
        s = Sapiens()
        qprops = tuple(s.language.questions('Who founded Telnet?'))
        qfc = from_question_proposals(s.language, qprops)
        telnet = [sc.surface.lower() for c in qfc for p, ss in c.roles if p == 'item' for sc in ss]
        self.assertTrue(any('telnet' in t for t in telnet), telnet)
        occupied = {p for c in qfc for p, _ in c.roles}
        wh = wh_port_candidates(s.language, qfc[0].ask_kind, occupied)
        self.assertIn('actor', wh)

    def test_custom_language_lesson_supplies_verb_cue(self):
        s = Sapiens()
        lesson = {
            'revision': 1,
            'forms': {'nib': 'carry'},
            'cues': {'interrogative': ['vok'], 'verb_like': ['blim'], 'animate': ['mip']},
            'paradigms': [('blim', 'blimt')],
        }
        s.language.learn(lesson, 'teacher:custom-frontier')
        lex = s.language.lexicon
        self.assertTrue(lex.word('blim').has('verb_like'))
        self.assertTrue(lex.word('mip').has('animate'))
        self.assertEqual(s.language.lemma('nib'), 'carry')
        words = lex.chunks('mip nib mib vok')[0]
        fc = from_constructions(s.language, words, question=False)
        self.assertTrue(fc)


if __name__ == '__main__':
    unittest.main()
