"""Soft token matching for cemm-ember: morphology and character similarity.

Deliberately lexicon-free: a small set of generic English suffix rules plus
character n-gram overlap. This is the matching layer proposition scoring uses
when an option/question paraphrases passage wording (the dominant failure
class in the MCTest/SQuAD breakdown) — exact-token equality was the ceiling.
"""
from collections import Counter

_CACHE = {}


def stem(word):
    if word in _CACHE:
        return _CACHE[word]
    w = word.lower()
    if w.endswith("'s"):
        w = w[:-2]
    # Ordered suffix stripping; conservative (only for longer words).
    for suf, rep in (('ies', 'y'), ('ied', 'y')):
        if w.endswith(suf) and len(w) > 4:
            w = w[:-len(suf)] + rep
            break
    else:
        if w.endswith('sses'):
            w = w[:-2]
        elif w.endswith('es') and len(w) > 4 and w[-3] in 'sxzo':
            w = w[:-2]
        elif w.endswith('s') and not w.endswith('ss') and len(w) > 3:
            w = w[:-1]
        for suf in ('ing', 'edly', 'edly', 'ed', 'ly'):
            if w.endswith(suf) and len(w) - len(suf) >= 3:
                w = w[:-len(suf)]
                if len(w) >= 2 and w[-1] == w[-2] and w[-1] not in 'aeiou':
                    w = w[:-1]
                break
        for suf in ('est', 'er'):
            if w.endswith(suf) and len(w) - len(suf) >= 3:
                w = w[:-len(suf)]
                if len(w) >= 2 and w[-1] == w[-2] and w[-1] not in 'aeiou':
                    w = w[:-1]
                break
        if w.endswith('e') and len(w) > 4:
            w = w[:-1]
    _CACHE[word] = w
    return w


def stem_tokens(tokens):
    return [stem(t) for t in tokens]


def char_ngrams(word, n=3):
    w = f'#{word}#'
    return {w[i:i + n] for i in range(len(w) - n + 1)} if len(w) >= n else {w}


def char_f1(a_tokens, b_tokens):
    def grams(toks):
        c = Counter()
        for t in toks:
            for g in char_ngrams(t):
                c[g] += 1
        return c
    A, B = grams(a_tokens), grams(b_tokens)
    if not A or not B:
        return 0.0
    inter = sum((A & B).values())
    if not inter:
        return 0.0
    p, r = inter / sum(B.values()), inter / sum(A.values())
    return 2 * p * r / (p + r) if (p + r) else 0.0
