import unittest

from cemm_lightsaber.algebra import Term, Schema, Guard, Effect, Construction, Hole, Force
from cemm_lightsaber.source import Address
from cemm_lightsaber.graph import Graph

A = Address('d', 1, 0, 0, 12)


class Algebra(unittest.TestCase):
    def test_immutable_and_local(self):
        t = Term('a', 'individual', A, labels=(('M', 1.), ('M123', 1.)))
        self.assertEqual(t.label(), 'M123')
        hash(t)
        with self.assertRaises(AttributeError):
            t.identity = 'b'
        self.assertEqual(A.child('owner').span(2, 5).path, ('owner',))
        with self.assertRaises(ValueError):
            A.span(1, 13)

    def test_schema_and_port_shapes(self):
        with self.assertRaises(ValueError):
            Guard('', 'present')
        with self.assertRaises(ValueError):
            Schema('s', ('arg',), effects=(Effect('unbound', 'write'),))
        s = Schema('s', ('arg',))
        for pat, ports in [((), ()), (('v',), (('arg', 1),)),
                          (('v',), (('ghost', 0),)), (('v',), (('arg', 0), ('arg', 0)))]:
            with self.subTest(pat=pat, ports=ports), self.assertRaises(ValueError):
                Construction('c', pat, s, ports)
        for args in [('', ()), ('role', [])]:
            with self.assertRaises(ValueError):
                Hole(*args)
        self.assertEqual(Hole('predicate', ()).domain, ())
        with self.assertRaises(ValueError):
            Force(polarity=2)
        with self.assertRaises(ValueError):
            Force(modality='')

    def test_unowned_proposition_cannot_commit(self):
        g = Graph()
        with self.assertRaises(ValueError):
            with g.transaction() as tx:
                tx.add_term(Term('p', 'proposition'), requires=())
        self.assertEqual(g.revision, 0)


def rows(view):
    return {k: t.label() for k, t in view.terms.items()}


def put(tx, name, path=('d',), family='f'):
    a = Address(path[0], 1, 0, 0, 12)
    e = tx.observe(path=path, family=family, root=name, address=a, payload=name)
    tx.add_term(Term(name, 'individual', a), requires=(e,))
    return e


class Atomicity(unittest.TestCase):
    def test_commit_and_read_only(self):
        g = Graph()
        g.register('names', rows)
        old = g.revision
        with g.transaction() as tx:
            put(tx, 'M')
        self.assertEqual(g.revision, old + 1)
        self.assertEqual(dict(g.view('names')), {'M': 'M'})
        with self.assertRaises(TypeError):
            g.terms['X'] = g.terms['M']
        self.assertFalse(hasattr(g, 'add_term'))

    def test_body_failure_preserves_original_error_and_every_view(self):
        g = Graph()
        g.register('names', rows)
        before = g.snapshot()
        with self.assertRaisesRegex(RuntimeError, 'original'):
            with g.transaction() as tx:
                put(tx, 'M')
                tx.rebuild('names')
                raise RuntimeError('original')
        self.assertEqual(before, g.snapshot())
        self.assertEqual(dict(g.view('names')), {})

    def test_registration_inside_transaction_forbidden(self):
        g = Graph()
        before = g.snapshot()
        with self.assertRaises(RuntimeError):
            with g.transaction():
                g.register('x', rows)
        self.assertEqual(before, g.snapshot())
        g.register('x', rows)

    def test_builder_failure_on_withdraw_and_restart(self):
        g = Graph()
        with g.transaction() as tx:
            root = put(tx, 'M')
        def fail_when_empty(view):
            if not view.terms:
                raise ArithmeticError('projection')
            return rows(view)
        g.register('names', fail_when_empty)
        before = g.snapshot()
        with self.assertRaises(ArithmeticError):
            g.withdraw(('d',))
        self.assertEqual(before, g.snapshot())
        self.assertTrue(g.active(root))
        replay = Graph.replay(g.journal(), builders={'names': fail_when_empty})
        self.assertEqual(g.semantic_snapshot(), replay.semantic_snapshot())

    def test_invalid_record_consumes_nothing(self):
        g = Graph()
        before = g.snapshot()
        with self.assertRaises(ValueError):
            with g.transaction() as tx:
                tx.observe(path=('d',), family='f', root='m', address=A,
                           payload='v', reliability=1.5)
        self.assertEqual(g.snapshot(), before)


class Provenance(unittest.TestCase):
    def test_lineage_and_source_withdrawal(self):
        g = Graph()
        with g.transaction() as tx:
            a = put(tx, 'M', ('d', 'sub'))
            b = tx.derive('copy', requires=(a,))
            c = tx.derive('copy2', requires=(b,))
            u = put(tx, 'U', ('dd',), 'independent')
        self.assertEqual(g.roots(c), g.roots(a))
        self.assertEqual(g.families(c), frozenset({'f'}))
        g.withdraw(('d',))
        self.assertFalse(any(g.active(e) for e in [a, b, c]))
        self.assertTrue(g.active(u))
        before = g.snapshot()
        g.withdraw(('d',))
        self.assertEqual(g.snapshot(), before)
        with self.assertRaises(ValueError):
            with g.transaction() as tx:
                tx.derive('ghost', requires=(a,))
        with self.assertRaises(ValueError):
            with g.transaction() as tx:
                tx.add_term(Term('ghost', 'individual', A), requires=(a,))

    def test_alternative_derivations(self):
        g = Graph()
        with g.transaction() as tx:
            a = put(tx, 'A')
            b = put(tx, 'B', ('e',), 'second')
            tx.add_term(Term('both', 'concept', A), requires=(a, b))
            tx.add_term(Term('either', 'concept'), requires=(a,))
            tx.justify('either', requires=(b,))
        g.withdraw(('d',))
        self.assertIn('either', g.terms)
        self.assertNotIn('both', g.terms)
        g.withdraw(('e',))
        self.assertNotIn('either', g.terms)
