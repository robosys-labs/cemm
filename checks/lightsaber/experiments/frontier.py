"""An independent, finite synthesis experiment. Run with Python 3.11+.

Inputs are aligned graph slots. No text parser, questions, training data or
production imports. A program expresses one write, never an authorized effect.
"""
from dataclasses import dataclass
from hashlib import sha256
from itertools import product
import json
import unittest


@dataclass(frozen=True)
class Input:
    # Two typed input sequences. The index in objects is a possible antecedent.
    arguments: tuple[str, ...]
    objects: tuple[str, ...]
    before: tuple[str, ...]


@dataclass(frozen=True)
class Language:
    version: int
    constructors: tuple[str, ...]
    signature: tuple[int, int]


LANG = Language(1, ('arg', 'ref', 'read', 'write'), (2, 2))
X = Input(('a', 'b'), ('u', 'v'), ('a', 'c'))
Y = Input(('d', 'e'), ('w', 'z'), ('f', 'g'))
NEW = Input(('h', 'i'), ('s', 't'), ('j', 'k'))


def grammar_id(language):
    shape = (language.version, language.constructors, language.signature)
    return sha256(json.dumps(shape, separators=(',', ':')).encode()).hexdigest()


def generate(language):
    """Construct typed syntax from observed slots only. No outcome argument."""
    na, nr = language.signature
    refs = [('ref', i) for i in range(nr)]
    values = [('arg', i) for i in range(na)]
    # Extend typed references by a projection, including a preserving write.
    values.extend(('read', ref) for ref in refs)
    for value, target in product(values, refs):
        yield ('write', target, value)


def encode(tree, language):
    """Prefix grammar with frozen per-version order, arity and reference widths."""
    op, *children = tree
    width = max(1, (len(language.constructors) - 1).bit_length())
    prefix = format(language.constructors.index(op), f'0{width}b')
    if op in ('arg', 'ref'):
        n = language.signature[0 if op == 'arg' else 1]
        if not 0 <= children[0] < n:
            raise ValueError('outside recorded environment')
        return prefix + format(children[0], f'0{max(1, (n - 1).bit_length())}b')
    return prefix + ''.join(encode(child, language) for child in children)


def expand(limit, language=LANG, resume=None):
    if limit < 1:
        raise ValueError('positive work limit required')
    identity = grammar_id(language)
    if resume is not None and resume[0] != identity:
        raise ValueError('incompatible constructor manifest')
    start = 0 if resume is None else resume[1]
    # This tiny experiment sorts the entire syntax set. The cap counts proposals
    # delivered. It is not a bound on production synthesis work or memory.
    terms = sorted(generate(language), key=lambda x: (len(encode(x, language)),
                                                       encode(x, language)))
    stop = min(start + limit, len(terms))
    return terms[start:stop], (identity, stop) if stop < len(terms) else None


def predict(expr, scene):
    op, *args = expr
    if op == 'arg':
        return scene.arguments[args[0]]
    if op == 'ref':
        return args[0]
    if op == 'read':
        return scene.before[predict(args[0], scene)]
    if op == 'write':
        out = list(scene.before)
        out[predict(args[0], scene)] = predict(args[1], scene)
        return tuple(out)
    raise ValueError(op)


def compatible(frontier, lessons):
    return [h for h in frontier if all(
        all(predict(h, scene)[i] == value for i, value in observed.items())
        for scene, observed in lessons)]


def demonstration():
    terms, cursor = expand(3)
    print('registry', grammar_id(LANG), LANG)
    print('first batch', len(terms), 'pending', cursor is not None)
    while cursor:
        more, cursor = expand(3, resume=cursor)
        terms.extend(more)
    for index, h in enumerate(terms):
        print(index, encode(h, LANG), h, 'predicts', predict(h, X))
    print('Frontier frozen. Reveal observations only now.')
    first = (X, {0: 'a', 1: 'c'})
    second = (Y, {0: 'd'})
    for label, lessons in [('D1', [first]), ('D1+D2', [first, second]),
                           ('withdraw D2', [first])]:
        remaining = compatible(terms, lessons)
        print(label, 'ids', [terms.index(h) for h in remaining],
              'new projections', sorted({predict(h, NEW) for h in remaining}))


class Synthesis(unittest.TestCase):
    def test_before_feedback_and_restart(self):
        whole, end = expand(100)
        self.assertIsNone(end)
        self.assertEqual(len(set(whole)), 8)
        self.assertEqual({h[1][1] for h in whole}, {0, 1})
        self.assertTrue(all(any(h[1] == ref and h[2] == ('read', ref) for h in whole)
                            for ref in (('ref', 0), ('ref', 1))))
        first, cursor = expand(3)
        self.assertIsNotNone(cursor)
        remaining, end = expand(8, resume=json.loads(json.dumps(cursor)))
        self.assertEqual(first + remaining, whole)
        self.assertIsNone(end)
        self.assertEqual(len({encode(h, LANG) for h in whole}), 8)

    def test_ambiguity_discrimination_transfer_and_withdrawal(self):
        terms, _ = expand(100)
        a = (X, {0: 'a', 1: 'c'})
        b = (Y, {0: 'd'})
        ambiguous = compatible(terms, [a])
        self.assertEqual(len(ambiguous), 3)
        self.assertEqual(compatible(terms, [a] * 100), ambiguous)
        self.assertEqual({predict(h, NEW) for h in ambiguous}, {('h', 'k'), ('j', 'k')})
        learned = compatible(terms, [a, b])
        self.assertEqual(len(learned), 1)
        self.assertEqual(predict(learned[0], NEW), ('h', 'k'))
        self.assertEqual(compatible(terms, [b, a]), learned)
        self.assertEqual(compatible(terms, [a]), ambiguous)
        self.assertEqual(compatible(terms, [a, (Y, {0: 'e'})]), [])

    def test_manifest_mismatch_fails_explicitly(self):
        first, cursor = expand(2)
        for modified in [Language(1, LANG.constructors[::-1], (2, 2)),
                         Language(2, LANG.constructors + ('other',), (2, 2)),
                         Language(1, LANG.constructors, (3, 2))]:
            with self.assertRaises(ValueError):
                expand(2, modified, cursor)


if __name__ == '__main__':
    demonstration()
    unittest.main()
