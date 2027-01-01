"""Before-feedback controls. No learned ranker is imported."""
from dataclasses import replace
from itertools import permutations
import json
from pathlib import Path
import unittest

from cemm_lightsaber.engine import align, read
from cemm_lightsaber.graph import Graph
from cemm_lightsaber.source import Address
from cemm_lightsaber.situation import LANGUAGE, Site, propose

DATA = json.loads(Path(__file__).with_name('episodes.json').read_text())
A = Address('src', 1, 0, 0, 1)


def scene(args, refs, prior):
    return Site((), 'r', tuple(args), tuple(refs), tuple(prior), A)


def surface(text, order, rename):
    lines = [row.split() for row in text.splitlines()]
    lines[3] = [lines[3][j] for j in order]
    return '\n'.join(' '.join(map(rename, row)) for row in lines)


class Discovery(unittest.TestCase):
    def test_behaviors_and_resumption(self):
        s = Graph().snapshot()
        x, y, new = scene('ab','uv','ac'), scene('de','wz','fg'), scene('hi','st','jk')
        page = propose(s, x, 3)
        cursor = page.cursor
        progs = list(page.programs)
        while page.cursor:
            page = propose(s, x, 3, page.cursor)
            progs.extend(page.programs)
        self.assertEqual(tuple(progs), propose(s, x, 8).programs)
        self.assertEqual({p.code for p in progs}, {(t, r, a) for r in (True, False)
                         for t in (0, 1) for a in (0, 1)})
        self.assertEqual(len({p.apply(new) for p in progs}), 7)
        first = [p for p in progs if p.apply(x) == x.before]
        both = [p for p in first if p.apply(y)[0] == 'd']
        self.assertEqual([len(progs), len(first), len(both)], [8, 3, 1])
        self.assertEqual(both[0].apply(new), ('h', 'k'))
        self.assertEqual({p.apply(new) for p in first}, {('h','k'), ('j','k')})
        self.assertEqual(first, [p for p in propose(s, x, 8).programs if p.apply(x)==x.before])
        for invalid in (dict(registry=replace(LANGUAGE, version=2)),
                        dict(registry=replace(LANGUAGE, constructors=LANGUAGE.constructors[::-1]))):
            with self.assertRaises(ValueError):
                propose(s, x, 3, cursor, **invalid)
        with self.assertRaises(ValueError):
            propose(s, y, 3, cursor)

    def test_text_frozen_before_hidden_suffix(self):
        s = Graph().snapshot()
        patterns = align(DATA['SEED'])
        prefix = DATA['D1'].rsplit('\n', 1)[0]
        def pages(t):
            return read(s, patterns, t, Address('x',1,0,0,len(t))).pages
        self.assertTrue(pages(prefix))
        for key in ('D1', 'BACKWARDS', 'IRRELEVANT'):
            self.assertEqual(pages(prefix), pages(DATA[key]))
        self.assertTrue(all(p.cursor is None for _, p in pages(prefix)))

    def test_order_and_opaque_replacement(self):
        s = Graph().snapshot()
        vocab = {}
        def rename(x):
            return vocab.setdefault(x, 'u'+str(len(vocab)))
        patterns = align([(' '.join(map(rename, t.split())), (r,rename(k),rename(v)))
                          for t,(r,k,v) in DATA['SEED']])
        for order in permutations(range(len(DATA['Q'].splitlines()[-1].split()))):
            t = surface(DATA['Q'], order, rename)
            e = read(s, patterns, t, Address('x', 1, 0, 0, len(t)))
            self.assertTrue(e.fragment.unresolved)
            self.assertEqual(len(e.fragment.spans), 3)
            self.assertEqual(len(e.pages), 3)
            for site, page in e.pages:
                self.assertTrue(set(map(rename, DATA['NAMES'][:2])) <=
                                {row[0] for row in page.predictions})
                self.assertIn(site.before, page.predictions)
                self.assertIsNone(page.cursor)
                self.assertEqual(t[site.address.start:site.address.end], t.splitlines()[-1])
