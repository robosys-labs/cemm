"""Additional foundation proofs. Independent exhaustive oracle uses integer weights."""
from dataclasses import replace
from itertools import product
from math import inf, log, prod
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cemm_lightsaber.algebra import Effect, Force, Frame, Guard, Hole, Schema, Term
from cemm_lightsaber.graph import Graph
from cemm_lightsaber.solve import Factor, Solver
from cemm_lightsaber.source import Address, legacy_path
from cemm_lightsaber.validation import validate

A = Address('d', 1, 0, 0, 8)


def root(tx, key, a=A, **extra):
    return tx.observe(root=key, path=(a.document,), family='origin', address=a,
                      payload=(key, 1), **extra)


def edge(tx, key, value='v', path=('p',), **frame):
    return tx.assert_edge(owner='u', path=path, value=value, address=A,
                          context='c', requires=(key,), **frame)


def read(g, path=('p',), **kw):
    s = g.snapshot()
    q = s.request('u', path, 'c', **kw)
    ans = s.solve(q)
    return validate(s, q, ans, ans.best_binding())


class Revision(unittest.TestCase):
    def test_duplicate_and_clock(self):
        self.assertEqual(legacy_path(r'd:sub\/field/e'), ('d', 'sub/field', 'e'))
        g = Graph()
        for _ in range(100):
            with g.transaction() as tx:
                root(tx, '1', event_time=8, observed_at=9)
                tx.derive('2', requires=('1',))
        self.assertEqual(g.revision, 1)
        for k in range(3, 12):
            with g.transaction() as tx:
                root(tx, str(k), observed_at=100*k)
                tx.derive('join'+str(k), requires=('2', str(k)))
            self.assertEqual(g.families('join'+str(k)), {'origin'})
        before = g.snapshot()
        for fn in (lambda tx: root(tx, '1', event_time=8, observed_at=10),
                   lambda tx: root(tx, 'a', reliability=float('nan')),
                   lambda tx: root(tx, 'a', reliability=True),
                   lambda tx: tx.derive('cycle', requires=('cycle',)),
                   lambda tx: tx.observe(path=('e',), root='a', family='f', address=A, payload=()),
                   lambda tx: root(tx, 'a', a=replace(A, revision=0))):
            with self.assertRaises(ValueError), g.transaction() as tx:
                fn(tx)
            self.assertIs(before, g.snapshot())
        with g.transaction() as tx:
            root(tx, 'next', a=replace(A, revision=2))
        self.assertFalse(g.active('join3'))
        with g.transaction() as tx:
            root(tx, '1', event_time=8, observed_at=9)
        self.assertFalse(g.active('1'))

    def test_rollback_and_registration(self):
        g = Graph()
        before = g.snapshot()
        with self.assertRaises(ZeroDivisionError):
            g.register('failure', lambda s: 1/0)
        with self.assertRaises(RuntimeError), g.transaction() as tx:
            root(tx, '1')
            with g.transaction():
                pass
        self.assertIs(g.snapshot(), before)
        g.register('state', lambda s: {'n': [len(s.terms)]})
        with self.assertRaises(TypeError):
            g.view('state')['n'][0] = 3
        with g.transaction() as tx:
            tx.subscribe(('u', 'p'), 'job')
        with self.assertRaises(RuntimeError):
            tx.wake(('u', 'p'))
        with self.assertRaises(RuntimeError), g.transaction(revision=0):
            pass
        before = g.snapshot()
        with self.assertRaises(ValueError), g.transaction() as tx:
            edge(tx, root(tx, '1'))
            tx.derive('bad', requires=('missing',))
        self.assertIs(g.snapshot(), before)
        with g.transaction() as tx:
            edge(tx, root(tx, '1'))
        self.assertEqual(g.snapshot().queue, ('job',))
        self.assertFalse(g.snapshot().missing)
        self.assertEqual(g.snapshot().queue, Graph.replay(g.journal()).snapshot().queue)

    def test_durable_batch_torn_tail_corruption_and_fsync(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'journal'
            g = Graph(path)
            with g.transaction() as tx:
                edge(tx, root(tx, '1'))
                tx.add_factor(Factor(('x',), {(0,): -inf, (1,): 0}), requires=('1',))
            before = path.read_bytes()
            with patch('os.fsync', side_effect=OSError('disk')), self.assertRaises(OSError):
                g.withdraw(('d',))
            self.assertEqual(before, path.read_bytes())
            self.assertTrue(g.active('1'))
            path.write_bytes(before + b'partial')
            restored = Graph(path)
            self.assertEqual(g.semantic_snapshot(), restored.semantic_snapshot())
            self.assertEqual(next(restored.snapshot().factors()).evidence, ('1',))
            self.assertEqual(before, path.read_bytes())
            restored.withdraw(('d',))
            self.assertFalse(list(Graph(path).snapshot().factors()))
            path.write_bytes(b'!' + before[1:])
            with self.assertRaises(ValueError):
                Graph(path)

    def test_surviving_inputs_every_revision(self):
        g = Graph()
        live = set()
        for key in ('1', '2', '3', '-2', '-1', '-3'):
            def add(tx, k):
                root(tx, k)
                tx.derive(k+'c', requires=(k,))
                edge(tx, k+'c')
                tx.add_term(Term('v', 'concept'), requires=(k+'c',))
            with g.transaction() as tx:
                if key[0] == '-':
                    live.remove(key[1:])
                    tx.retract(key[1:])
                else:
                    live.add(key)
                    add(tx, key)
            ref = Graph()
            with ref.transaction() as tx:
                for k in sorted(live):
                    add(tx, k)
            self.assertEqual(g.semantic_snapshot(), ref.semantic_snapshot())
            self.assertEqual(g.semantic_snapshot(), Graph.replay(g.journal()).semantic_snapshot())
            self.assertEqual(read(g).active_roots, live)
        self.assertFalse(read(g).binding)

    def test_last_provider_reopens_live_watch_only(self):
        g = Graph()
        with g.transaction() as tx:
            tx.add_term(Term('job', 'goal'), requires=(root(tx, '1'),))
            tx.watch(('u', 'p'), 'job')
        initial = g.semantic_snapshot()
        with g.transaction() as tx:
            edge(tx, root(tx, '2'))
            edge(tx, root(tx, '3'))
        self.assertFalse(g.snapshot().missing)
        with g.transaction() as tx:
            tx.retract('2')
        self.assertFalse(g.snapshot().missing)
        with g.transaction() as tx:
            tx.retract('3')
        self.assertEqual(g.semantic_snapshot(), initial)
        with g.transaction() as tx:
            tx.retract('1')
        self.assertFalse(g.snapshot().missing)
        self.assertFalse(Graph.replay(g.journal()).snapshot().watches)

    def test_correction_is_one_revision(self):
        g = Graph()
        with g.transaction() as tx:
            edge(tx, root(tx, '1'))
        with g.transaction() as tx:
            key = tx.correct('1', path=('d',), family='origin', root='2', address=A,
                             payload='changed')
            edge(tx, key, 'w')
        self.assertEqual(2, g.revision)
        self.assertEqual(read(Graph.replay(g.journal())).active_roots, {'2'})
        self.assertEqual(read(g).binding.value, 'w')


class Native(unittest.TestCase):
    def test_partial_operator_and_force_round_trip(self):
        g = Graph()
        with g.transaction() as tx:
            root(tx, '1')
            edge(tx, '1', Hole('governor', (), 'predicate'), ('governor',))
            edge(tx, '1')
            forces = (Force(modality='duty'), Force(quotation='q'), Force(phase='complete'))
            for i, f in enumerate(forces):
                tx.add_term(Term(str(i), 'proposition', A, frame=Frame('u', 'c', f)),
                            requires=('1',))
                edge(tx, '1', i, force=f)
        g = Graph.replay(g.journal())
        for i, f in enumerate(forces):
            self.assertEqual(read(g, force=f).binding.value, i)
        self.assertEqual(read(g).binding.value, 'v')
        self.assertEqual(read(g, givens=((('governor',), 'r'),)).open_dependencies,
                         (('governor',),))
        self.assertIsNone(read(g, ('governor',)).binding)
        with self.assertRaises(ValueError):
            read(g, ())

    def test_conflict_cannot_be_hidden_by_weight_or_another_occurrence(self):
        g = Graph()
        with g.transaction() as tx:
            edge(tx, root(tx, '1'))
            edge(tx, root(tx, '2', reliability=.001), force=Force(-1))
            for i, arg in enumerate((dict(branch='b'), dict(occurrence='v'),
                                     dict(time=5), dict(world='z'), dict(direction=-1))):
                edge(tx, root(tx, 'k'+str(i)), 'x', ('g',), **arg)
        v = read(g, givens=((('g',), 'x'),))
        self.assertEqual(v.active_roots, {'1'})
        self.assertEqual(v.opposing_roots, {'2'})
        self.assertEqual(v.open_dependencies, (('g',),))
        self.assertEqual(read(g, force=Force(-1)).active_roots, {'2'})

    def test_same_revision_different_graph_and_forgery(self):
        g = Graph()
        with g.transaction() as tx:
            edge(tx, root(tx, '1'))
        s = g.snapshot()
        q = s.request('u', ('p',), 'c')
        ans = s.solve(q)
        forged = replace(ans.best_binding(), value='fake')
        with self.assertRaises(ValueError):
            validate(s, q, replace(ans, bindings=(forged,)), forged)
        with self.assertRaises(ValueError):
            validate(Graph.replay(g.journal()).snapshot(), q, ans, ans.best_binding())
        copy = Graph.replay(g.journal())
        copy.withdraw(('d',))
        self.assertIsNone(read(copy).binding)
        self.assertEqual(read(g).binding.value, 'v')

    def test_guarded_swap_is_simultaneous(self):
        schema = Schema('s', ('x', 'y'), (Guard('x', 'equal', 1),),
                        (Effect('x', 'write', 'y'), Effect('y', 'write', 'x')))
        self.assertEqual(schema.simulate({'x': 1, 'y': 2}), (('x', 2), ('y', 1)))
        with self.assertRaises(ValueError):
            schema.simulate({'x': 3, 'y': 2})


class Oracle(unittest.TestCase):
    def test_exhaustive(self):
        rng = Random(42)
        for i in range(256):
            keys = tuple('abcde'[:rng.randint(1, 5)])
            d = {v: tuple(range(rng.randint(2, 3))) for v in keys}
            obs = {} if i % 3 else {keys[0]: 1}
            rows, factors = [], []
            for _ in range(rng.randint(1, 7)):
                scope = tuple(rng.sample(keys, rng.randint(1, min(len(keys), 3))))
                table = {t: rng.randrange(5) for t in product(*(d[x] for x in scope))
                         if rng.random() > .25}
                default = rng.choice((0, 2))
                rows.append((scope, table, default))
                factors.append(Factor(scope, {t: log(w) if w else -inf for t,w in table.items()},
                                      default=log(default) if default else -inf))
            s = Solver(keep=i%4).solve(d, factors, observed=obs, query=keys)
            weights = {}
            for row in product(*d.values()):
                a = dict(zip(keys, row))
                weights[row] = int(obs.items() <= a.items()) * prod(
                    t.get(tuple(a[v] for v in vs), default) for vs,t,default in rows)
            z = sum(weights.values())
            if z:
                for row, w in weights.items():
                    self.assertAlmostEqual(s.mass(keys, row), w/z, delta=1e-12)
            else:
                self.assertEqual(s.state_for(keys), 'infeasible')

    def test_min_fill_vs_enumeration(self):
        d = {str(i): (0, 1) for i in range(10)}
        fs = [Factor((str(i), str(i+1)), {(0,0):log(3), (1,1):log(2)}, default=0.)
              for i in range(9)]
        q = ('0', '9')
        limited = Solver(limit=64).solve(d, fs, query=q)
        self.assertEqual(limited.state_for(q), 'bounded')
        # Eight buckets of eight rows, plus the four-row final join.
        s = Solver(limit=68).solve(d, fs, query=q)
        self.assertEqual(s.component_of('0').method, 'elimination')
        ref = Solver().solve(d, fs, query=q)
        for row in product((0,1), repeat=2):
            self.assertAlmostEqual(s.mass(q, row), ref.mass(q, row), delta=1e-12)

    def test_malformed_sparse_and_bounded(self):
        s = Solver(limit=1)
        with self.assertRaises(ValueError):
            s.solve({'x': (1,1)}, [])
        with self.assertRaises(ValueError):
            s.solve({'x': (1,)}, [Factor(('y',), {(1,):0})])
        with self.assertRaises(ValueError):
            Factor(('x',), {(0,1): 0})
        d = {'x': (0,1), 'y': (0,1)}
        f = Factor(('x','y'), {(1,1): -inf}, default=0.)
        sol = s.solve(d, [f], query=('x','y'))
        self.assertTrue(sol.component_of('x').frontier)
        self.assertFalse(sol.agrees(('x',)))
        with self.assertRaises(ValueError):
            sol.mass(('x',), (1,))
        full = Solver().solve(d, [f], observed={'y':1}, query=('x',))
        self.assertEqual(full.mass(('x',), (0,)), 1.)
        self.assertTrue(full.agrees(('x',)))
