import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'evaluation'))

from cemm_sapiens import Sapiens
from cemm_sapiens.frontier import (
    FrontierConfig, compile_frontier, compiler_request_plan, execute_frontier,
    _render_value, _certify_strict)
from cemm_sapiens.nucleus import QueryPlan
from cemm_sapiens.questions import Compiler, Request
from cemm_sapiens.proof import validate, covers_frontier_question
from model_guard import forbid_u5_weights


class StrictCertificationTests(unittest.TestCase):
    def test_clean_committed_fact_certifies_with_valid_proof_and_replay(self):
        m = Sapiens(frontier=True).read('Lena bought three baskets at the market.')
        with forbid_u5_weights():
            d = m.comprehend('What did Lena buy?')
            self.assertEqual(d.status, 'supported', (d.status, d.value, d.missing))
            self.assertIn('basket', str(d.value).lower())
            self.assertIn('three', str(d.value).lower())
            self.assertTrue(d.proof_hash)
            self.assertTrue(d.term_coverage)
            self.assertTrue(all(s == 'satisfied' for _t, s in d.term_coverage), d.term_coverage)
            v = m.view(frontier=True)
            self.assertTrue(validate(v, d))
            allowed = {r.source for r in v.records} | set(m.language.provenance_sources)
            self.assertTrue(set(d.evidence) <= allowed)
            sd = m.decide('What did Lena buy?')
            self.assertEqual(sd.status, 'supported')
            self.assertEqual(sd.value, d.value)

    def test_location_fluent_clean_fact_certifies(self):
        m = Sapiens(frontier=True).read('Lena bought three baskets at the market.')
        with forbid_u5_weights():
            d = m.comprehend('Where did Lena buy three baskets?')
            self.assertEqual(d.status, 'supported', (d.status, d.value, d.missing))
            self.assertIn('market', str(d.value).lower())

    def test_two_full_coverage_values_never_certify_supported(self):
        m = Sapiens(frontier=True).read(
            'Lena bought a red cup. Omar bought a blue cup. Lena bought a blue hat.')
        q = 'Which cup did Lena buy?'
        v = m.view(frontier=True)
        with forbid_u5_weights():
            strict = execute_frontier(v, q, graded=False)
            self.assertNotEqual(strict.status, 'supported')
            self.assertIsNone(strict.value)
            graded = m.comprehend(q)
            self.assertNotEqual(graded.status, 'supported')
            strict_decide = m.decide(q)
            self.assertFalse(strict_decide.status == 'hypothesis' and strict_decide.value is not None)
            if strict_decide.status != 'supported':
                self.assertIsNone(strict_decide.value)

    def test_withdrawal_invalidates_supported_answer_and_evidence(self):
        m = Sapiens(frontier=True)
        m.read('Lena bought baskets.', source='srcA')
        m.read('Omar sold boxes.', source='srcB')
        with forbid_u5_weights():
            d1 = m.comprehend('What did Lena buy?')
            self.assertEqual(d1.status, 'supported')
            m.retract('srcA')
            d2 = m.comprehend('What did Lena buy?')
            self.assertNotEqual(d2.status, 'supported')
            sd = m.decide('What did Lena buy?')
            self.assertNotEqual(sd.status, 'supported')

    def test_certify_strict_helper_accepts_clean_rec_and_rejects_uncommitted(self):
        m = Sapiens(frontier=True).read('Lena bought baskets at the market.')
        v = m.view(frontier=True)
        q = 'What did Lena buy?'
        cfg = FrontierConfig()
        recs = []
        for fp in compile_frontier(v, q, cfg):
            if fp.blocked or fp.polar:
                continue
            for row in v.k.solve_partial(fp.plan):
                cov = tuple(row.coverage or ())
                if cov and all(s == 'satisfied' for _t, s in cov):
                    recs.append({'plan': fp, 'row': row, 'cov': cov, 'non_wh': fp.non_wh_terms,
                                 'ev_id': dict(row.bindings).get(fp.ev_var), 'value': _render_value(v, row, fp),
                                 'mass': float(row.probability or 0.), 'key': (0, -len(cov), 0)})
        self.assertTrue(recs)
        clean_values = {}
        for r in recs:
            clean_values.setdefault(r['value'], []).append(r)
        single = next(iter(clean_values.values()))[0]
        with forbid_u5_weights():
            certified = _certify_strict(v, q, single, cfg, clean_values)
            self.assertIsNotNone(certified)
            self.assertEqual(certified.status, 'supported')
            # Missing proof or non-committed row rejected.
            bad = dict(single)
            bad['row'] = type('FakeRow', (), {'value': single['row'].value, 'bindings': (), 'evidence': (), 'coverage': single['cov']})()
            self.assertIsNone(_certify_strict(v, q, bad, cfg, clean_values))


class FrontierCoverageAuditTests(unittest.TestCase):
    def test_covers_frontier_question_is_non_vacuous(self):
        m = Sapiens(frontier=True).read('Lena bought three baskets at the market.')
        v = m.view(frontier=True)
        q = 'What did Lena buy?'
        # Wrong wh slot ('item' on a 'time' request or arbitrary slot on 'When' question) rejected:
        when_rows = []
        req = Request(QueryPlan(('?answer',),
                                (('role', '?event', 'item', '?answer'), ('event', '?event', 'be')),
                                soft=(('soft', 'op', '?event', 'be'),)))
        fp = compiler_request_plan(v, req)
        self.assertIsNotNone(fp)
        for row in v.k.solve_partial(fp.plan):
            self.assertFalse(covers_frontier_question(v, 'When was it introduced?', fp, row))
        # Unparseable question with zero curriculum proposals never vacuously passes.
        for fp2 in compile_frontier(v, q):
            for row in v.k.solve_partial(fp2.plan):
                self.assertFalse(covers_frontier_question(v, '', fp2, row))


class NativeRenderingTests(unittest.TestCase):
    def test_item_answer_uses_contiguous_source_span_not_label_assembly(self):
        v = Sapiens(frontier=True).read('Lena bought three baskets at the market.').current
        q = 'What did Lena buy?'
        for fp in compile_frontier(v, q):
            for row in v.k.solve_partial(fp.plan):
                rendered = _render_value(v, row, fp)
                if rendered:
                    # Must be a contiguous source span from the sentence, not joined tokens.
                    self.assertIn(rendered.lower(), 'lena bought three baskets at the market.')
                    break

    def test_entity_set_join_uses_language_declared_conj_form(self):
        v = Sapiens(frontier=True).read('Ada and Ben arrived.').current
        e1 = v.k.new_entity('alpha-one')
        e2 = v.k.new_entity('beta-two')
        v.labels[e1] = 'alpha-one'
        v.labels[e2] = 'beta-two'
        v.k.add_ordinal(e1, 0, 's1', 'actor')
        v.k.add_ordinal(e2, 1, 's1', 'actor')
        req = Request(QueryPlan(
            ('?member0', '?member1'),
            (('ordinal', '?member0', 0, '?scope', 'actor'),
             ('ordinal', '?member1', 1, '?scope', 'actor')),
            answer_shape='entity_set'))
        fp = compiler_request_plan(v, req)
        row = v.k.solve_partial(fp.plan)[0]
        rendered = _render_value(v, row, fp)
        conj = v.language.lexicon.joiner_form(
            'conj', exclude=('alternative', 'contrast', 'consequence'))
        self.assertIn(conj, rendered)


class CustomLanguageStrictTests(unittest.TestCase):
    def test_custom_language_clean_fact_can_certify_without_english(self):
        s = Sapiens(frontier=True)
        s.language.learn({
            'revision': 1,
            'forms': {},
            'actions': ['mova', 'vela'],
            'cues': {
                'verb_like': ['mova', 'vela'],
                'animate': ['pika', 'tulo'],
                'person': ['pika', 'tulo'],
                'thing': ['sok', 'nib'],
                'ask:object': ['kem'],
                'interrogative': ['kem'],
            },
            'paradigms': [],
            'equivalence': [['mova', 'vela']],
        }, 'teacher:custom-step3')
        s.read('pika vela sok.')
        v = s.current
        q = 'kem mova sok'
        cfg = FrontierConfig()
        clean_values = {}
        for fp in compile_frontier(v, q, cfg):
            if fp.blocked or fp.polar:
                continue
            for row in v.k.solve_partial(fp.plan):
                cov = tuple(row.coverage or ())
                if cov and all(st == 'satisfied' for _t, st in cov) and fp.non_wh_terms:
                    val = _render_value(v, row, fp)
                    rec = {'plan': fp, 'row': row, 'cov': cov, 'non_wh': fp.non_wh_terms,
                           'ev_id': dict(row.bindings).get(fp.ev_var), 'value': val,
                           'mass': float(row.probability or 0.), 'key': (0, -len(cov), 0)}
                    clean_values.setdefault(val, []).append(rec)
        self.assertTrue(any('pika' in k for k in clean_values), list(clean_values))
        with forbid_u5_weights():
            d = s.comprehend(q)
            self.assertIsNotNone(d.value)
            self.assertIn('pika', str(d.value))
            target_val = next(k for k in clean_values if 'pika' in k)
            cert = _certify_strict(v, q, clean_values[target_val][0], cfg, clean_values)
            self.assertIsNotNone(cert)
            self.assertTrue(validate(v, cert))


if __name__ == '__main__':
    unittest.main()
