"""Finite experiment only. No production imports. Python 3.11+."""
from itertools import permutations
from math import prod, fsum


def ground(examples):
    patterns = []
    for utterance, (r, k, v) in examples:
        i, j = utterance.index(k), utterance.index(v)
        pattern = tuple(None if n in (i, j) else t for n, t in enumerate(utterance))
        patterns.append((pattern, r, i, j))
    return patterns


def observe(patterns, tokens):
    matches = [(r, tokens[i], tokens[j]) for p, r, i, j in patterns
               if len(tokens) == len(p)
               and all(a is None or a == b for a, b in zip(p, tokens))]
    if len(matches)>1:
        raise ValueError("ambiguous seed frame outside this experiment")
    return matches[0] if matches else None


def episode(patterns, text):
    before, observed, action = {}, {}, None
    for line in text.splitlines():
        tokens = line.split()
        fact = observe(patterns, tokens)
        if fact is None:
            if action is not None:
                raise ValueError("multiple gaps outside this experiment")
            known = set(before.values()) | {k for _, k in before}
            shape = tuple(None if t in known else t for t in tokens)
            slots = {i: t for i, t in enumerate(tokens) if t in known}
            action = (shape, slots)
        else:
            r, k, v = fact
            (before if action is None else observed)[r, k] = v
    if action is None:
        raise ValueError("no gap")
    shape, slots = action
    # Generate expressions from the pre-state and the unexplained span alone.
    table = {}
    for (r, k), old in before.items():
        for i, t in slots.items():
            if t == k:
                table[shape, r, i] = (k, {**slots, None: old})
    return table, observed


def fit(patterns, documents, noise):
    # One episode per root. Repackaging a root supplies no new observation.
    statistics, seen = {}, {}
    for root, text in documents:
        if root in seen:
            if text != seen[root]:
                raise ValueError("revision required")
            continue
        seen[root] = text
        table, observed = episode(patterns, text)
        for site, (key, choices) in table.items():
            _, r, _ = site
            if (r, key) not in observed:
                continue
            y = observed[r, key]
            if y not in choices.values():
                raise ValueError("unexplained outcome requires proposal expansion")
            m = len(set(choices.values()))
            likelihood = {expr: (1-noise)*(value == y) + noise / m
                          for expr, value in choices.items()}
            statistics.setdefault(site, {})[root] = likelihood
    return statistics


def project(patterns, statistics, prefix, relation, key):
    table, observed = episode(patterns, prefix)
    assert not observed
    sites = [s for s, (k, _) in table.items() if k == key and s[1] == relation]
    if len(sites)!=1 or sites[0] not in statistics:
        return {}
    site = sites[0]
    weights = {}
    for expr, value in table[site][1].items():
        w = prod(row[expr] for row in statistics[site].values())
        weights[value] = weights.get(value, 0) + w
    total = fsum(weights.values())
    return {v: w / total for v, w in weights.items() if w} if total else {}

# The fixture supplies a structural query. Never load it in the runtime.
def experiment(data, order, rename, noise):
    def lines(field):
        rows = [row.split() for row in data[field].splitlines()]
        event = rows[3]
        rows[3] = [event[i] for i in order]
        return '\n'.join(' '.join(map(rename, row)) for row in rows)

    patterns = ground([(list(map(rename, s.split())), (r, rename(k), rename(v)))
                       for s, (r, k, v) in data['SEED']])
    fresh = lines('Q')
    first, second, previous = map(rename, data['NAMES'])

    def read(docs, relation, prefix=fresh):
        return project(patterns, fit(patterns, docs, noise), prefix, relation, rename(data['KEY']))

    one = [(1, lines('D1'))]
    both = one + [(2, lines('D2'))]
    assert read([], 'H') == read(one, 'O') == {}
    h = read(one, 'H')
    assert h[second] > .5
    assert h == read(one * 100, 'H') == read(both, 'H')
    assert read(both, 'O') == read(both[: : -1], 'O')
    assert read(both, 'O', lines('DIFFERENT')) == {}
    a = read(one + [(2, lines('ALT'))], 'O')
    b = read(both, 'O')
    assert a[first] == a[previous]
    assert b[previous] > .5
    assert read(one + [(2, lines('REVERSED'))], 'O')[second] > .5
    assert read(both[: -1], 'O') == {}
    assert read([(1, lines('BACKWARDS'))], 'H')[first] > .5
    assert read([(1, lines('IRRELEVANT'))], 'H') == {}
    if noise == 0:
        assert h == {second: 1} and b == {previous: 1}
        assert a == {first: .5, previous: .5}
    return h, a, b


if __name__ == '__main__':
    import json
    from pathlib import Path

    data = json.loads((Path(__file__).resolve().parents[1] / 'episodes.json').read_text(
        encoding='utf8'))
    for error in (0, .1):
        print(error, experiment(data, range(6), str, error))
        vocabulary = {}

        def opaque(t):
            return vocabulary.setdefault(t, 'v' + str(len(vocabulary)))

        for ordering in permutations(range(6)):
            experiment(data, ordering, opaque, error)
    print("720 consistent token orders x 2 noise settings checked")
