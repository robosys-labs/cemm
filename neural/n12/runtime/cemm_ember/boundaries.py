"""Learned phrase-boundary detection (the substrate way, no hardcoded grammar).

A span boundary is licensed by participation in learned structure, mirroring
the old nucleus's nominal-boundary discipline:

1. **Recurring spans** — token sequences that recur across the passage are
   constituents (learned from repetition, not capitalisation or a lexicon).
2. **Frame slots** — a span whose left/right context recurs with *different*
   fillers in other sentences is a slot in a learned frame; its edges are
   boundaries even if the filler itself occurs once. This is the same
   mechanism by which grammar form boundaries are detected in surface
   learning: literals fixed, slots varying.

Boundaries are source-owned spans of the passage's own sentences. Nothing
about English orthography, parts of speech, or a word list is assumed.
"""
from collections import Counter, defaultdict


def train_boundary_model(sentences, *, min_count=4, top_func=150):
    """Learn a frozen boundary model from a training corpus.

    Returns {'phrases': {(tok,...)}, 'funcs': {tok}} where funcs are the
    highest-document-frequency tokens (function-like tokens learned from
    statistics, not a hardcoded list) and phrases are n-grams recurring at
    least `min_count` times in the corpus.
    """
    df = Counter()
    gc = Counter()
    for toks in sentences:
        for w in set(toks):
            df[w] += 1
        for n in (2, 3, 4):
            for g in _ngrams(toks, n):
                gc[g] += 1
    funcs = {w for w, _ in df.most_common(top_func)}
    phrases = {g for g, c in gc.items() if c >= min_count}
    return {'phrases': phrases, 'funcs': funcs}


def corpus_spans(toks, model):
    """Spans for one tokenised sentence from a learned boundary model:
    longest learned-phrase matches, plus maximal content runs (tokens not in
    the learned function set) of length 1..4."""
    phrases, funcs = model['phrases'], model['funcs']
    chosen = []
    for n in (4, 3, 2):
        for i in range(len(toks) - n + 1):
            if tuple(toks[i:i + n]) in phrases and \
                    all(i + n <= x or i >= y for x, y in chosen):
                chosen.append((i, i + n))
    # Maximal content runs outside chosen spans.
    run_start = None
    for i in range(len(toks) + 1):
        is_content = i < len(toks) and toks[i] not in funcs and \
            all(i + 1 <= x or i >= y for x, y in chosen)
        if is_content and run_start is None:
            run_start = i
        elif not is_content and run_start is not None:
            a = run_start
            while a < i:
                b = min(i, a + 4)
                chosen.append((a, b))
                a = b
            run_start = None
    return sorted(chosen)


def _ngrams(toks, n):
    return [tuple(toks[i:i + n]) for i in range(len(toks) - n + 1)]


def learn_spans(sentences):
    """sentences: list[list[str]] (already tokenised, lowercased).

    Returns per-sentence list of (start, end) learned constituent spans.
    """
    counts = Counter()
    for toks in sentences:
        for n in (2, 3, 4):
            for g in _ngrams(toks, n):
                counts[g] += 1
        for w in set(toks):
            counts[(w,)] += 1
    repeated = {g for g, c in counts.items() if c >= 2}

    # Frame slots: spans (len 1..3) grouped by (prev_token, next_token);
    # a group with >=2 distinct fillers licenses slot boundaries.
    slot_groups = defaultdict(set)
    occurrences = []  # (sent_idx, start, end, text)
    for si, toks in enumerate(sentences):
        for n in (1, 2, 3):
            for i in range(len(toks) - n + 1):
                span = tuple(toks[i:i + n])
                prev = toks[i - 1] if i > 0 else '^'
                nxt = toks[i + n] if i + n < len(toks) else '$'
                slot_groups[(prev, nxt)].add(span)
                occurrences.append((si, i, i + n, span, prev, nxt))
    licensed_slots = set()
    for ctx, fillers in slot_groups.items():
        if len(fillers) >= 2:
            for f in fillers:
                licensed_slots.add((ctx, f))

    out = []
    for si, toks in enumerate(sentences):
        candidates = []
        # Repeated multi-word spans first (longest preferred).
        spans_here = []
        for n in (4, 3, 2):
            for i in range(len(toks) - n + 1):
                g = tuple(toks[i:i + n])
                if g in repeated:
                    spans_here.append((i, i + n))
        chosen = []
        for a, b in sorted(spans_here, key=lambda s: (-(s[1] - s[0]), s[0])):
            if all(b <= x or a >= y for x, y in chosen):
                chosen.append((a, b))
        # Frame-slot spans not already covered.
        for (sj, a, b, span, prev, nxt) in occurrences:
            if sj != si:
                continue
            if ((prev, nxt), span) in licensed_slots:
                if all(b <= x or a >= y for x, y in chosen):
                    chosen.append((a, b))
        # Single recurring tokens (repeated names/topics) not covered.
        for i, w in enumerate(toks):
            if (w,) in repeated and all(i + 1 <= x or i >= y for x, y in chosen):
                chosen.append((i, i + 1))
        out.append(sorted(chosen))
    return out
