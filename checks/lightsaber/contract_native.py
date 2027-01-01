"""Plan 1A. These checks must run without any language reader or learning module."""
import unittest

from cemm_lightsaber.graph import Graph
from cemm_lightsaber.source import Address
from cemm_lightsaber.validation import Validation, validate


class NativeValidation(unittest.TestCase):
    def test_no_caller_authority(self):
        with self.assertRaises(TypeError):
            validate(answer='X', groups=('a', 'b'), covered=True, replayed=True)

    def test_obligation_paths_and_stale_solution(self):
        g = Graph()
        a = Address('d', 1, 0, 0, 3)
        with g.transaction() as tx:
            root = tx.observe(path=('d',), family='f', root='r', address=a,
                              payload=('e', 'p', 'x'))
            tx.assert_edge(owner='e', path=('p',), value='x', address=a,
                           context='local', requires=(root,))
        snap = g.snapshot()
        req = snap.request(owner='e', path=('p',), context='local')
        solution = snap.solve(req)
        binding = solution.best_binding()
        self.assertIsNotNone(binding)
        record = validate(snap, req, solution, binding)
        self.assertIsInstance(record, Validation)
        self.assertEqual(record.revision, snap.revision)
        self.assertEqual(record.answer_path, ('p',))
        self.assertEqual(record.active_roots, frozenset({'r'}))
        self.assertTrue(record.obligations_with_witnesses)
        self.assertEqual(snap, g.snapshot())
        g.withdraw(('d',))
        with self.assertRaises(ValueError):
            validate(g.snapshot(), req, solution, binding)
        self.assertEqual(validate(snap, req, solution, binding), record)

    def test_disconnected_material_constraint_stays_visible(self):
        g = Graph()
        with g.transaction() as tx:
            for i, (owner, path, value) in enumerate([('u', 'p', 'x'), ('v', 'q', 'y')]):
                a = Address('d', 1, i, 0, 3)
                event = tx.observe(path=('d',), family='f', root=f'r{i}',
                                   address=a, payload=(owner, path, value))
                tx.assert_edge(owner=owner, path=(path,), value=value, address=a,
                               context='local', requires=(event,))
        snap = g.snapshot()
        req = snap.request(owner='u', path=('p',), context='local',
                           givens=((('q',), 'y'),))
        sol = snap.solve(req)
        record = validate(snap, req, sol, sol.best_binding())
        self.assertIn(('q',), record.open_dependencies)
        self.assertNotIn('r1', record.active_roots)
