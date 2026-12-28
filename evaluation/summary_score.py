"""Deterministic content-unit (Pyramid-style) summary quality scorer.

Unlike verify_summary (deterministic self-replay provenance), this scores whether
predeclared salient ideas are retained while penalizing inclusion of non-salient detail.
"""
import string


def _norm(text):
    t = str(text or '').lower()
    t = ''.join(' ' if ch in string.punctuation else ch for ch in t)
    words = [w for w in t.split() if w not in ('a', 'an', 'the')]
    return words


def _coverage(pred_words, gold_words):
    """Fraction of an anchor's words present (with multiplicity) in the summary.

    Pyramid-style unit credit is about retaining the idea, so it is measured
    as anchor recall within the summary; precision is enforced at unit level
    by penalizing matched non-salient units, not by diluting every anchor
    with the whole summary length.
    """
    if not gold_words:
        return 0.0
    common = {}
    for w in pred_words:
        common[w] = common.get(w, 0) + 1
    overlap = 0
    for w in gold_words:
        if common.get(w, 0) > 0:
            common[w] -= 1
            overlap += 1
    return overlap / len(gold_words)


def content_unit_scores(summary, units, source_word_count, cap_ratio=0.45):
    s_words = _norm(summary)
    summary_len = len(str(summary or '').split())
    within_cap = summary_len <= float(source_word_count) * float(cap_ratio)
    matched_sal = 0
    matched_total = 0
    total_sal = 0
    matched_ids = []
    for u in units:
        if u.get('salient'):
            total_sal += 1
        thr = float(u.get('threshold', 0.6))
        best = max((_coverage(s_words, _norm(a)) for a in u.get('anchors', ())), default=0.0)
        if best >= thr:
            matched_total += 1
            matched_ids.append(u['id'])
            if u.get('salient'):
                matched_sal += 1
    precision = matched_sal / matched_total if matched_total else 0.0
    recall = matched_sal / total_sal if total_sal else 0.0
    f1 = 2.0 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    if not within_cap:
        f1 = 0.0
    return {
        'precision': round(precision, 4), 'recall': round(recall, 4),
        'f1': round(f1, 4), 'within_cap': within_cap,
        'matched_salient': matched_sal, 'matched_total': matched_total,
        'total_salient': total_sal, 'summary_words': summary_len,
        'source_words': int(source_word_count), 'matched_ids': matched_ids,
    }
