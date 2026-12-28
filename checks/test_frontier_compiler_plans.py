import unittest

from cemm_sapiens import Sapiens
from cemm_sapiens.frames import FrameCandidate, SpanCandidate
from cemm_sapiens.frontier import (
    FrontierConfig, compile_frontier, execute_frontier, compiler_request_plan,
    candidate_plans_for, _role_terms_for_candidate, _render_value)
from cemm_sapiens.nucleus import BeliefKernel, Epistemic, QueryPlan
from cemm_sapiens.questions import Compiler, Request


def _read_situation(text):
    return Sapiens(frontier=True).read(text).current


class CompilerConversionTests(unittest.TestCase):
    def test_multi_event_topology_retained_not_flattened(self):
        v = _read_situation('Lena bought baskets. Lena sold baskets.')
        buyer_ids = {val for e in v.k.events for role, val in e.roles.items() if role == 'actor'}
        self.assertTrue(buyer_ids)
        some_actor = sorted(buyer_ids)[0]
        # Shared variable ?who links actor of sell (soft) and actor of buy (soft);
        # ?answer is item of buy (exact answer slot, hard).
        req = Request(QueryPlan(
            ('?answer',),
            (('event', '?event', 'sell'),
             ('role', '?event', 'actor', some_actor),
             ('event', '?buyer_event', 'buy'),
             ('role', '?buyer_event', 'item', '?answer'),
             ('role', '?buyer_event', 'actor', '?who'),
             ('role', '?event', 'actor', '?who'))))
        fp = compiler_request_plan(v, req)
        self.assertIsNotNone(fp)
        cons = fp.plan.constraints
        self.assertTrue(all(t[0] != 'soft' for t in cons))
        self.assertTrue(any(
            t[0] in ('role', 'frame_role') and t[3] == '?answer' and t[2] == 'item'
            for t in cons))
        self.assertFalse(any(
            len(t) == 4 and t[0] in ('role', 'participant', 'frame_role') and t[3] == some_actor
            for t in cons))
        self.assertTrue(any(
            t[1] in ('role', 'frame_role') and len(t) == 5 and t[4] == '?who' for t in fp.plan.soft))
        self.assertTrue(any(t[1] == 'op' and t[2] == '?event' for t in fp.plan.soft))
        self.assertTrue(any(t[1] == 'op' and t[2] == '?buyer_event' for t in fp.plan.soft))
        for var in ('?event', '?buyer_event'):
            self.assertTrue(any(var in t[1:] for t in cons), (var, cons))
        rows = v.k.solve_partial(fp.plan)
        self.assertTrue(rows)
        clean = [r for r in rows if not any(s == 'violated' for _t, s in r.coverage)]
        self.assertTrue(clean, [(r.value, r.coverage) for r in rows])
        for row in clean:
            b = dict(row.bindings)
            self.assertIn('?who', b)
        # Shared actor entity is the actual actor of the passage's buy/sell events.
        self.assertEqual({dict(r.bindings)['?who'] for r in clean}, buyer_ids)

    def test_compute_and_state_topologies_remain_hard(self):
        v = _read_situation('Lena bought three baskets.')
        ent_ids = sorted(v.k.entities)
        self.assertGreaterEqual(len(ent_ids), 2)
        req = Request(QueryPlan(
            ('?answer',),
            (('state', 'kind', ent_ids[0], ent_ids[1]),
             ('event', '?event', 'buy'),
             ('role', '?event', 'amount', '?event_amount'),
             ('scalar', '?event_amount', 3.0),
             ('compute', 'plus', 0, 3, '?stock0'),
             ('compute', 'plus', '?stock0', 0, '?answer'))))
        fp = compiler_request_plan(v, req)
        self.assertIsNotNone(fp)
        self.assertIn(('compute', 'plus', 0, 3, '?stock0'), fp.plan.constraints)
        self.assertIn(('compute', 'plus', '?stock0', 0, '?answer'), fp.plan.constraints)
        self.assertTrue(all(t[0] != 'soft' for t in fp.plan.constraints))

    def test_scope_and_curriculum_operator_equivalences_in_soft_op(self):
        s = Sapiens(frontier=True)
        s.language.learn({
            'revision': 1,
            'forms': {},
            'cues': {},
            'paradigms': [],
            'equivalence': [['nib', 'mova']],
        }, 'teacher:equiv-step2')
        v = s.current
        req = Request(QueryPlan(
            ('?answer',),
            (('event', '?event', 'scope1::nib'),
             ('role', '?event', 'item', '?answer'))))
        fp = compiler_request_plan(v, req)
        op_terms = [t for t in fp.plan.soft if t[1] == 'op']
        self.assertTrue(op_terms)
        names = op_terms[0][3].split(',')
        self.assertIn('scope1::nib', names)
        self.assertIn('scope1::mova', names)

    def test_plan_soft_label_role_preserved_as_soft_not_hard(self):
        v = _read_situation('Lena bought baskets.')
        req = Request(QueryPlan(
            ('?answer',),
            (('event', '?event', 'buy'), ('role', '?event', 'item', '?answer')),
            soft=(('soft', 'label_role', '?event', 'actor', 'kem'),)))
        fp = compiler_request_plan(v, req)
        self.assertIsNotNone(fp)
        self.assertIn(('soft', 'label_role', '?event', 'actor', 'kem'), fp.plan.soft)
        self.assertFalse(any(t[0] == 'soft' for t in fp.plan.constraints))
        self.assertTrue(any(t[1] == 'op' for t in fp.plan.soft))

    def test_causal_and_state_plans_compile_from_compiler(self):
        v = _read_situation('Lena bought baskets because she wanted them.')
        reqs = list(Compiler(v).compile('Why did Lena buy baskets?'))
        self.assertTrue(reqs)
        fps = [compiler_request_plan(v, r) for r in reqs]
        fps = [fp for fp in fps if fp is not None]
        self.assertTrue(fps)
        self.assertTrue(any(
            any(t[0] in ('causal_link', 'state') for t in fp.plan.constraints)
            for fp in fps), [fp.plan.constraints for fp in fps])
        all_fp = compile_frontier(v, 'Why did Lena buy baskets?')
        self.assertTrue(any(fp.source_id == 'compiler' for fp in all_fp))

    def test_full_compiler_conversion_preserves_non_convertible_topologies(self):
        v = _read_situation('Lena travelled to the river before Omar arrived.')
        questions = [
            'Where did Lena travel before Omar arrived?',
            'What did Lena do before Omar arrived?',
            'When did Lena travel before Omar arrived?',
        ]
        from cemm_sapiens.frontier import _compiler_frontier_plans
        seen_kinds = set()
        for q in questions:
            for fp in _compiler_frontier_plans(v, q, FrontierConfig(max_plans=200)):
                for t in fp.plan.constraints:
                    seen_kinds.add(t[0])
        expected = {'qualified', 'compute', 'temporal', 'state', 'historical_state',
                    'boundary_state', 'stamp', 'path', 'content'}
        self.assertTrue(seen_kinds & expected, seen_kinds)


class CandidateReferentAndDescriptorTests(unittest.TestCase):
    def test_ambiguous_filler_branches_per_referent_never_bare_head_only(self):
        v = _read_situation('Lena bought baskets. Omar sold baskets.')
        a = v.k.new_entity('tuli alpha')
        b = v.k.new_entity('tuli beta')
        v.register('tuli alpha', a)
        v.register('tuli alpha', b)
        cand = FrameCandidate(
            'custom-amb', (('blim', 1.0),),
            (('actor', (SpanCandidate('tuli alpha', 'alpha', 'alpha', 1.0),)),),
            ask_kind='object')
        plans = candidate_plans_for(v, cand, '', FrontierConfig())
        role_terms = [
            t for fp in plans for t in fp.plan.soft
            if t[1] == 'frame_role' and t[3] == 'actor']
        target_ids = {t[4] for t in role_terms}
        self.assertIn(a, target_ids)
        self.assertIn(b, target_ids)
        self.assertFalse(any(
            t[1] == 'frame_label' and t[3] == 'actor' and t[4] == 'alpha'
            for fp in plans for t in fp.plan.soft))

    def test_descriptor_terms_decompose_shade_attribute_quantity_independently(self):
        view = _read_situation('Lena bought three red baskets. Omar bought blue boxes.')
        sp = SpanCandidate(
            'crimson crate', 'crate', 'crate', 1.0,
            shades=('crimson',), attributes=('wooden',),
            quantities=(('three', None),))
        cand = FrameCandidate('c-desc', (('buy', 1.0),), (('item', (sp,)),), ask_kind='object')
        shade_id = view.k.new_entity('crimson')
        view.register('crimson', shade_id)
        attr_id = view.k.new_entity('wooden')
        view.register('wooden', attr_id)
        soft, non_wh, _ = _role_terms_for_candidate(
            view.language, view, cand, 'actor', '', FrontierConfig())
        self.assertTrue(any(t[1] == 'frame_role' and t[3] == 'shade' and t[4] == shade_id for t in soft))
        self.assertTrue(any(t[1] == 'frame_role' and t[3] == 'item_attribute' and t[4] == attr_id for t in soft))
        self.assertTrue(any(t[1] == 'frame_role' and t[3] == 'amount' for t in soft))
        self.assertTrue(len(non_wh) >= 3)


class SoftKernelExtensionTests(unittest.TestCase):
    def test_soft_role_with_mention_filler_expands_binding_options(self):
        k = BeliefKernel()
        alice = k.new_entity('alice')
        x = k.new_entity('x')
        y = k.new_entity('y')
        mid = k.mention('ref', 'thing', options=((x, 0.6), (y, 0.4)))
        self.assertTrue(k.binding_options(mid))
        k.add_event('buy', {'actor': alice, 'item': mid}, phase='actual',
                    epistemic=Epistemic.REPORTED, execute=False, identity='ev1')
        k.add_event('sell', {'actor': alice, 'item': x}, phase='actual',
                    epistemic=Epistemic.REPORTED, execute=False, identity='ev2')
        k.add_event('carry', {'actor': alice, 'item': y}, phase='actual',
                    epistemic=Epistemic.REPORTED, execute=False, identity='ev3')
        loose = QueryPlan(
            ('?ev',), (('event', '?ev', '*'),),
            soft=(('soft', 'role', '?ev', 'item', mid),))
        rows = k.solve_partial(loose)
        by_ev = {dict(r.bindings)['?ev']: (r, dict(r.coverage)) for r in rows}
        # ev1 has item mention mid whose bindings include x and y -> satisfied.
        self.assertEqual(by_ev['ev1'][1][loose.soft[0]], 'satisfied')
        # ev2 has item x directly: x is one of mid's referent options, so it matches.
        self.assertEqual(by_ev['ev2'][1][loose.soft[0]], 'satisfied')
        # A third event with item outside mid's options (none here) would be violated;
        # verify mismatch coverage explicitly with a fresh non-option entity.
        z = k.new_entity('z')
        k.add_event('carry', {'actor': alice, 'item': z}, phase='actual',
                    epistemic=Epistemic.REPORTED, execute=False, identity='ev4')
        rows2 = k.solve_partial(loose)
        cov4 = {dict(r.bindings)['?ev']: dict(r.coverage)[loose.soft[0]] for r in rows2}['ev4']
        self.assertEqual(cov4, 'violated')

    def test_soft_participant_supported_with_three_valued_coverage(self):
        k = BeliefKernel()
        group = k.new_collection((k.new_entity('m1'), k.new_entity('m2')), label='duo')
        k.add_event('move', {'actor': group}, phase='actual',
                    epistemic=Epistemic.REPORTED, execute=False, identity='ev1')
        plan = QueryPlan(
            ('?ev',), (('event', '?ev', 'move'),),
            soft=(('soft', 'participant', '?ev', 'actor', group),))
        rows = k.solve_partial(plan)
        self.assertTrue(rows)
        self.assertEqual(dict(rows[0].coverage)[plan.soft[0]], 'satisfied')


class PlanShapesAndExecutionTests(unittest.TestCase):
    def test_entity_set_multi_select_plan_executes_and_renders(self):
        v = _read_situation('Ada and Ben arrived.')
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
        self.assertIsNotNone(fp)
        self.assertEqual(fp.plan.select, ('?member0', '?member1'))
        self.assertEqual(fp.plan.answer_shape, 'entity_set')
        rows = v.k.solve_partial(fp.plan)
        self.assertTrue(rows)
        row = rows[0]
        self.assertEqual(set(row.value), {e1, e2})
        rendered = _render_value(v, row, fp)
        self.assertIn('alpha-one', rendered)
        self.assertIn('beta-two', rendered)

    def test_aggregation_plan_preserves_aggregation_and_executes(self):
        v = _read_situation('Lena bought baskets. Lena bought eggs.')
        req = Request(QueryPlan(
            ('?answer',),
            (('event', '?event', 'buy'), ('role', '?event', 'item', '?answer')),
            aggregation=('count', '?answer'), answer_shape='scalar'))
        fp = compiler_request_plan(v, req)
        self.assertIsNotNone(fp)
        self.assertEqual(fp.plan.aggregation, ('count', '?answer'))
        rows = v.k.solve_partial(fp.plan)
        self.assertTrue(rows)
        self.assertTrue(any(isinstance(r.value, (int, float)) for r in rows))
        rendered = _render_value(v, rows[0], fp)
        self.assertTrue(rendered.isdigit(), rendered)

    def test_polar_plan_grader_bool_and_strict_never_hypothesis_value(self):
        v = _read_situation('Lena bought baskets.')
        reqs = list(Compiler(v).compile('Did Lena buy baskets?'))
        self.assertTrue(any(r.polar for r in reqs), reqs)
        d = execute_frontier(v, 'Did Lena buy baskets?', graded=True)
        self.assertIn(d.status, ('supported', 'hypothesis', 'unresolved', 'unknown'))
        s_dec = execute_frontier(v, 'Did Lena buy baskets?', graded=False)
        if s_dec.status != 'supported':
            self.assertIsNone(s_dec.value)

    def test_strict_frontier_never_returns_hypothesis_value(self):
        s = Sapiens(frontier=True).read('Lena bought baskets at the market. Omar sold boxes.')
        v = s.current
        d = execute_frontier(v, 'What did Lena buy?', graded=False)
        self.assertTrue(d.value is None or d.status == 'supported')
        self.assertFalse(d.status == 'hypothesis' and d.value is not None)
        # Strict facade decide on frontier instance never surfaces hypothesis values.
        for q in ('What did Lena buy?', 'What did Omar sell?', 'What did Zoran buy?'):
            fd = s.decide(q)
            self.assertFalse(fd.status == 'hypothesis' and fd.value is not None, (q, fd.status, fd.value))
        # Graded comprehension reports per-term coverage on result records.
        g = execute_frontier(v, 'What did Lena buy?', graded=True)
        if g.status != 'unknown':
            self.assertIsInstance(g.term_coverage, tuple)


class CustomLanguageFrontierTests(unittest.TestCase):
    def _make_sapiens(self, with_equiv):
        s = Sapiens(frontier=True)
        lesson = {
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
        }
        if with_equiv:
            lesson['equivalence'] = [['mova', 'vela']]
        s.language.learn(lesson, 'teacher:custom-step2')
        s.read('pika vela sok.')
        return s

    def test_custom_language_taught_operator_equivalence_drives_soft_op_and_answer(self):
        s_eq = self._make_sapiens(True)
        s_no = self._make_sapiens(False)
        q = 'pika mova kem'
        reqs_eq = list(Compiler(s_eq.current).compile(q))
        self.assertTrue(reqs_eq)
        converted = [compiler_request_plan(s_eq.current, r) for r in reqs_eq]
        converted = [fp for fp in converted if fp is not None]
        self.assertTrue(converted)
        self.assertTrue(any(
            t[1] == 'op' and 'vela' in t[3].split(',')
            for fp in converted for t in fp.plan.soft))
        reqs_no = list(Compiler(s_no.current).compile(q))
        converted_no = [compiler_request_plan(s_no.current, r) for r in reqs_no]
        self.assertFalse(any(
            t[1] == 'op' and 'vela' in t[3].split(',')
            for fp in converted_no if fp is not None for t in fp.plan.soft))
        d = s_eq.comprehend(q)
        self.assertIsNotNone(d.value)
        self.assertIn('sok', str(d.value))


if __name__ == '__main__':
    unittest.main()
