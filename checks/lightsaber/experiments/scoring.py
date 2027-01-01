"""Offline scoring examples, downstream of independent binding replay.

Each proof is a connected component of one replayed binding in one world.
The upstream evaluator issues no proof for a mixed world, stale link, unresolved
hard dependency or a contradicted assertion. Never consume a caller status flag.
"""
from dataclasses import dataclass, replace
from fractions import Fraction
import unittest


@dataclass(frozen=True)
class Proof:
    revision: int
    value: str
    path: str
    # Per material obligation, the original active roots reached by replay.
    witnesses: tuple[tuple[str, frozenset[str]], ...]
    gaps: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Case:
    revision: int
    roots: frozenset[str]
    material: frozenset[str]
    target: str
    # Empty acceptable set denotes a foil, not an excluded item.
    acceptable: frozenset[str]
    answer: str | None
    proofs: tuple[Proof, ...]


def grounded(item):
    if item.answer is None or not item.material:
        return False
    for proof in item.proofs:
        if (proof.revision != item.revision or proof.value != item.answer
                or proof.path != item.target or proof.gaps):
            continue
        covered = {k for k, roots in proof.witnesses if roots and roots <= item.roots}
        if item.material <= covered:
            return True
    return False


def ratio(num, den):
    return Fraction(num, den) if den else None


def metrics(data):
    d = [x for x in data if x.acceptable]
    f = [x for x in data if not x.acceptable]
    answered = [x for x in d if x.answer is not None]
    bound = [x for x in answered if grounded(x)]
    correct = [x for x in bound if x.answer in x.acceptable]
    return (ratio(len(answered), len(d)), ratio(len(correct), len(d)),
            ratio(len(correct), len(bound)),
            ratio(sum(x.answer is not None for x in f), len(f)))


class OfflineScoring(unittest.TestCase):
    def setUp(self):
        self.p = Proof(3, 'v', 'p', (('a', frozenset({'r1'})),
                                     ('b', frozenset({'r2'}))))
        self.x = Case(3, frozenset({'r1', 'r2'}), frozenset({'a', 'b'}),
                      'p', frozenset({'v'}), 'v', (self.p,))

    def test_never_join_partial_records(self):
        left = replace(self.p, witnesses=self.p.witnesses[:1])
        right = replace(self.p, witnesses=self.p.witnesses[1:])
        self.assertFalse(grounded(replace(self.x, proofs=(left, right))))

    def test_root_and_binding_checks(self):
        self.assertTrue(grounded(self.x))
        for case in (replace(self.x, roots=frozenset({'r1'})),
                     replace(self.x, target='q'), replace(self.x, material=frozenset()),
                     replace(self.x, answer='other'), replace(self.x, revision=4),
                     replace(self.x, proofs=(replace(self.p, gaps=frozenset({'u'})),))):
            self.assertFalse(grounded(case))

    def test_distinct_denominators(self):
        wrong = replace(self.x, acceptable=frozenset({'w'}))
        guess = replace(self.x, proofs=())
        empty = replace(self.x, answer=None, proofs=())
        foil = replace(self.x, acceptable=frozenset())
        self.assertTrue(grounded(wrong))
        self.assertFalse(grounded(guess))
        self.assertEqual(metrics([self.x, wrong, guess, empty, foil]),
                         (Fraction(3, 4), Fraction(1, 4), Fraction(1, 2), 1))
        self.assertEqual(metrics([empty]), (0, 0, None, None))


if __name__ == '__main__':
    unittest.main()
