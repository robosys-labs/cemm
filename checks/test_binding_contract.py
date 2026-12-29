"""Binding-contract properties (informed by CEMM-Ultra a22 bindings).

Hard core terms filter independently of optional soft probes; the bearer of a
resulting property never fills a missing agent slot; partial bindings expose
core (hard program) and probes (soft conditions).
"""
import unittest

from cemm_sapiens import Sapiens
from cemm_sapiens.nucleus import BeliefKernel, Epistemic, QueryPlan
from cemm_sapiens.frontier import _promoted_hard_plan


def _read_kernel():
    k = BeliefKernel()
    a = k.new_entity('a')
    b = k.new_entity('b')
    c = k.new_entity('c')
    box = k.new_entity('box')
    book = k.new_entity('book')
    blue = k.new_entity('blue')
    green = k.new_entity('green')
    k.add_event('read', {'actor': a, 'item': box, 'shade': blue}, phase='actual',
                epistemic=Epistemic.REPORTED, execute=False, identity='ev1')
    k.add_event('read', {'actor': b, 'item': box}, phase='actual',
                epistemic=Epistemic.REPORTED, execute=False, identity='ev2')
    k.add_event('read', {'actor': c, 'item': book, 'shade': blue}, phase='actual',
                epistemic=Epistemic.REPORTED, execute=False, identity='ev3')
    k.add_event('read', {'actor': a, 'item': box, 'shade': green}, phase='actual',
                epistemic=Epistemic.REPORTED, execute=False, identity='ev4')
    return k, a, b, c, box, blue


class BindingContractTests(unittest.TestCase):
    def test_optional_probe_never_defeats_hard_core(self):
        k, a, b, c, box, blue = _read_kernel()
        core = (('event', '?e', 'read'), ('role', '?e', 'item', box),
                ('role', '?e', 'actor', '?answer'))
        probe = ('soft', 'role', '?e', 'shade', blue)
        rows = {r.value: dict(r.coverage) for r in k.solve_partial(QueryPlan(('?answer',), core, soft=(probe,)))}
        self.assertIn(a, rows)
        self.assertIn(b, rows)
        self.assertNotIn(c, rows)  # hard core filtered the book event
        self.assertEqual(rows[a][probe], 'satisfied')
        self.assertEqual(rows[b][probe], 'unknown')  # absent evidence degrades, never drops

    def test_core_plus_probes_is_narrower_than_core_alone(self):
        from cemm_sapiens.frontier import _coverage_key
        k, a, b, c, box, blue = _read_kernel()
        probe = ('soft', 'role', '?e', 'shade', blue)
        plan = QueryPlan(('?answer',), (('event', '?e', 'read'), ('role', '?e', 'item', box),
                                        ('role', '?e', 'actor', '?answer')), soft=(probe,))
        rec = None
        for row in k.solve_partial(plan):
            cov = tuple(row.coverage or ())
            if cov and all(s == 'satisfied' for _t, s in cov):
                rec = {'row': row, 'cov': cov, 'key': _coverage_key(cov)}
                break
        self.assertIsNotNone(rec)
        promoted = _promoted_hard_plan(k, type('FP', (), {
            'plan': plan, 'ev_var': '?ev'}), rec['row'])
        core_rows = {r.value for r in k.solve(QueryPlan(('?answer',), plan.constraints))}
        promoted_rows = {r.value for r in k.solve(promoted)}
        self.assertEqual(promoted_rows, {a})
        self.assertGreater(len(core_rows), len(promoted_rows))

    def test_passive_missing_agent_never_uses_bearer(self):
        d = Sapiens().read('The west gate was opened.').decide('Who opened the west gate?')
        self.assertIsNone(d.value)
        self.assertNotIn('gate', str(d.alternatives).lower())
        d2 = Sapiens().read('The west gate was opened by Ahmed Musa.').decide('Who opened the west gate?')
        self.assertIn('ahmed musa', str(d2.value).lower())

    def test_temporal_marker_keeps_relation_not_particle(self):
        s = Sapiens()
        s.read('Amara Nwosu repaired three radios in 2011.')
        from cemm_sapiens.questions import Compiler
        plans = list(Compiler(s.current).compile(
            'How many radios did Amara Nwosu repair in 2011?'))
        self.assertTrue(plans)
        self.assertTrue(all(not any(len(t) == 4 and t[2] == 'particle'
                                    for t in r.plan.constraints) for r in plans))
        d = s.decide('How many radios did Amara Nwosu repair in 2011?')
        self.assertEqual(str(d.value), '3')
        d2 = s.decide('How many radios did Amara Nwosu repair in 2010?')
        self.assertIsNone(d2.value)

    def test_person_request_ranks_person_evidence_and_blocks_strict(self):
        # Legacy contract: no personhood assumption without taught selection
        # (kept). Frontier ranking + strict admission use positive evidence.
        from cemm_sapiens.frontier import _person_requested
        f = Sapiens(frontier=True).read('Maya entered the car. The idea entered the car.')
        self.assertTrue(_person_requested(f.current, 'Who entered the car?'))
        df = f.comprehend('Who entered the car?')
        self.assertEqual(str(df.value).casefold(), 'maya', (df.status, df.value, df.alternatives))
        only = Sapiens(frontier=True).read('The idea entered the car.')
        d = only.comprehend('Who entered the car?')
        self.assertNotEqual(d.status, 'supported', (d.status, d.value))
        # Tag-free custom language declares no person category: no gating.
        s = Sapiens(unified=True)
        self.assertFalse(_person_requested(s.current, 'kem va mova sok'))

    def test_frontier_partial_binding_exposes_core_and_probes(self):
        s = Sapiens(frontier=True).read('Lena bought three baskets at the market.')
        d = s.comprehend('What did Lena buy?')
        self.assertTrue(d.program, 'core hard program')
        self.assertTrue(d.probes, 'soft probe conditions')
        self.assertTrue(all(p[0] == 'soft' for p in d.probes))


if __name__ == '__main__':
    unittest.main()
