"""Independent arithmetic controls. No CEMM imports or implementation."""
from collections import defaultdict
from itertools import product
from math import isclose, log, exp, fsum


def close(a, b):
    assert isclose(a, b, rel_tol=0, abs_tol=1e-12), (a, b)


def mass(worlds, key, value):
    total = fsum(w for assignment, w in worlds)
    return fsum(w for a, w in worlds if a[key] == value) / total

if __name__ == '__main__':
    xy = [((x, y), (2, 1)[x]*((1, 9), (8, 2))[x][y]) for x, y in product((0, 1), repeat=2)]
    assert [w for _, w in xy] == [2, 18, 8, 2]
    close(mass(xy, 1, 0), 1 / 3)
    for desired, rows in [(.5, [(0, 0), (1, 1)]), (0, [(0, 1), (1, 0)])]:
        dist = [(pair, 1) for pair in rows]
        close(mass(dist, 0, 1), .5)
        close(mass(dist, 1, 1), .5)
        close(sum(pair == (1, 1) for pair in rows) / len(rows), desired)
    worlds = [(('A' if i<32 else 'B', i), 1 if i<32 else .75) for i in range(128)]
    close(mass(worlds, 0, 'B'), 72 / 104)
    assert all(a[0] == 'A' for a, w in worlds[: 32])
    print('Joint table, correlation contrast and 128-world example verified.')

    # A factor of three in favor of H1. Two distinct trials from one family
    # replace that family's mean. A correction replaces the original trial.
    def belief(observations, prior_odds=1.):
        groups = defaultdict(dict)
        for fam, root, ratio in observations:
            groups[fam][root] = log(ratio)
        # Two hypotheses only. Equal likelihoods have ratio one.
        # Filter *after* replacement, since a correction may erase a contrast.
        rows = [[x for x in d.values() if x != 0.] for d in groups.values()]
        odds = prior_odds * exp(fsum(fsum(r) / len(r) for r in rows if r))
        return odds / (1 + odds)
    first = ('f', 'i', 3)
    later = ('f', 'j', 3)
    independent = ('g', 'k', 3)
    contrary = ('f', 'j', 1 / 3)
    close(belief([first]*100), .75)
    close(belief([first, later]), .75)
    close(belief([first, later, independent]), .9)
    close(belief([first, later, contrary]), .5)
    close(belief([first, contrary]), .5)
    close(belief([first]), .75)
    # Two eligible trials within f and one within g. Each family weighs one.
    means = [(1 + 0) / 2, 1.]
    a = 1 + sum(means)
    b = 1 + len(means)-sum(means)
    close(a, 2.5)
    close(b, 1.5)
    close(a / (a + b), .625)
    print('Family dependence, correction, withdrawal and Beta arithmetic verified.')
    neutral = [('f', str(i), 1.) for i in range(100)]
    close(belief(neutral, prior_odds=7), 7 / 8)
    close(belief([first] + neutral), .75)
    close(belief([first, ('f', 'i', 1.)]), .5)
    close(belief([first] + neutral + [independent]), .9)
    print('Constant likelihood excluded from both sum and count. Prior odds preserved.')
